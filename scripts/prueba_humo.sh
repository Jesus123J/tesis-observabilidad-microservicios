#!/usr/bin/env bash
# Prueba de humo de toda la pila: inyecta una falla de error y verifica alertas A y B, logs con trace_id y trazas.
# Devuelve 0 si todo pasa. Uso: scripts/prueba_humo.sh
set -uo pipefail
cd "$(dirname "$0")/.."
PY=python3; command -v /Library/Developer/CommandLineTools/usr/bin/python3 >/dev/null && PY=/Library/Developer/CommandLineTools/usr/bin/python3
fallos=0; ok(){ echo "  [OK]   $1"; }; ko(){ echo "  [FALLA] $1"; fallos=$((fallos+1)); }
echo "1) salud de los servicios"
curl -sf -m 5 localhost:8001/salud >/dev/null && ok "cuentas" || ko "cuentas no responde"
curl -sf -m 5 localhost:8002/salud >/dev/null && ok "transferencias" || ko "transferencias no responde"
echo "2) reglas cargadas"
R=$(curl -s localhost:9090/api/v1/rules | $PY -c "import json,sys; print(sum(len(g['rules']) for g in json.load(sys.stdin)['data']['groups']))")
[ "${R:-0}" -ge 11 ] && ok "Prometheus: $R reglas" || ko "Prometheus: $R reglas (esperadas 11)"
curl -s localhost:3100/loki/api/v1/rules | grep -q LogsError_B && ok "Loki ruler: LogsError_B" || ko "Loki ruler sin reglas"
echo "3) tráfico y falla de error en cuentas"
curl -s -X DELETE localhost:8001/falla >/dev/null; curl -s -X DELETE localhost:8002/falla >/dev/null
T0=$(date +%s)
curl -s -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}' >/dev/null
for i in $(seq 1 240); do curl -s -o /dev/null -m 3 -X POST localhost:8002/transferencias -H 'Content-Type: application/json' -d "{\"origen\":\"C$(printf %04d $((RANDOM%1000+1)))\",\"destino\":\"C0002\",\"monto\":5}"; sleep 0.25; done
A=$(curl -s 'localhost:9093/api/v2/alerts?active=true' | $PY -c "import json,sys; a=json.load(sys.stdin); print(len([x for x in a if x['labels'].get('condicion')=='A']), len([x for x in a if x['labels'].get('condicion')=='B']))")
set -- $A; [ "${1:-0}" -ge 1 ] && ok "alertas condición A activas: $1" || ko "sin alertas A"; [ "${2:-0}" -ge 1 ] && ok "alertas condición B activas: $2" || ko "sin alertas B"
L=$(curl -s -G localhost:3100/loki/api/v1/query_range --data-urlencode 'query={service_name=~".+"} | severity_text=~"ERROR|Error"' --data-urlencode "start=$((T0*1000000000))" --data-urlencode "limit=20" | $PY -c "import json,sys; r=json.load(sys.stdin)['data']['result']; print(sum(1 for s in r if s['stream'].get('trace_id')))")
[ "${L:-0}" -ge 1 ] && ok "logs de error con trace_id en Loki: $L flujos" || ko "Loki sin logs con trace_id"
T=$(curl -s -G localhost:3200/api/search --data-urlencode 'q={ status = error }' --data-urlencode "start=$T0" --data-urlencode "end=$(date +%s)" --data-urlencode "limit=5" | $PY -c "import json,sys; print(len(json.load(sys.stdin).get('traces',[])))")
[ "${T:-0}" -ge 1 ] && ok "trazas con error en Tempo: $T" || ko "Tempo sin trazas con error"
curl -s -X DELETE localhost:8001/falla >/dev/null
echo "4) notificador"
sleep 5; grep -q "DIAGNÓSTICO" resultados/notificaciones.log 2>/dev/null && ok "notificación registrada en resultados/notificaciones.log" || ko "sin notificación (¿notificador levantado?)"
echo; [ $fallos -eq 0 ] && echo "PRUEBA DE HUMO: PASA" || echo "PRUEBA DE HUMO: $fallos fallas"; exit $fallos
