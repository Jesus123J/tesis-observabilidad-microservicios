#!/usr/bin/env bash
# Toma capturas de pantalla de todas las herramientas (para el manual) inyectando fallas reales.
# Requiere la pila levantada y Google Chrome. Salida: docs/img/*.png
set -uo pipefail
cd "$(dirname "$0")/.."
IMG="docs/img"; mkdir -p "$IMG"
CH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PY=/Library/Developer/CommandLineTools/usr/bin/python3; command -v $PY >/dev/null || PY=python3
G="http://localhost:3000"; P="http://localhost:9090"; AM="http://localhost:9093"
shot() { # shot <archivo> <url> [alto]
  local f="$1" u="$2" h="${3:-1000}"; local ud="/tmp/chrome-cap-$$-$RANDOM"
  # Chrome escribe la captura y luego no termina (Grafana mantiene conexiones abiertas): se corta a los 45 s.
  perl -e 'alarm 45; exec @ARGV' "$CH" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$ud" --window-size=1400,$h --virtual-time-budget=20000 --screenshot="$IMG/$f.png" "$u" >/dev/null 2>&1
  rm -rf "$ud"; echo "  captura $f ($(stat -f%z "$IMG/$f.png" 2>/dev/null) bytes)"
}
enc() { $PY -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "$1"; }
explore() { # explore <archivo> <datasource> <json de queries> [alto]
  local panes; panes=$(enc "{\"a\":{\"datasource\":\"$2\",\"queries\":$3,\"range\":{\"from\":\"now-15m\",\"to\":\"now\"}}}")
  shot "$1" "$G/explore?schemaVersion=1&orgId=1&panes=$panes" "${4:-1000}"
}
trafico() { (for i in $(seq 1 "$1"); do curl -s -o /dev/null -m 3 -X POST localhost:8002/transferencias -H 'Content-Type: application/json' -d "{\"origen\":\"C$(printf %04d $((RANDOM%1000+1)))\",\"destino\":\"C0002\",\"monto\":5}"; sleep 0.25; done) >/dev/null 2>&1 & }
limpiar() { curl -s -X DELETE localhost:8001/falla >/dev/null; curl -s -X DELETE localhost:8002/falla >/dev/null; }
falla() { curl -s -X POST "localhost:$1/falla" -H 'Content-Type: application/json' -d "$2" >/dev/null; }
tid() { curl -s -G localhost:3200/api/search --data-urlencode "q=$1" --data-urlencode "start=$2" --data-urlencode "end=$(date +%s)" --data-urlencode "limit=1" | $PY -c "import json,sys; t=json.load(sys.stdin).get('traces',[]); print(t[0]['traceID'] if t else '')"; }

echo "== 1. Estado normal (sin falla)"; limpiar; trafico 300; sleep 40
shot g01_home "$G/?orgId=1"
shot g02_dashboards "$G/dashboards"
shot g03_tablero_normal "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-15m&to=now" 1900
shot g04_explore_vacio "$G/explore"
explore g05_explore_prom prometheus '[{"refId":"A","expr":"sum by (service_name) (rate(banco_http_solicitudes_total[1m]))"}]'
explore g06_explore_prom_p95 prometheus '[{"refId":"A","expr":"histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[1m])))"}]'
explore g07_explore_loki_todo loki '[{"refId":"A","expr":"{service_name=\"transferencias\"}"}]'
explore g08_explore_tempo_search tempo '[{"refId":"A","queryType":"traceql","query":"{ resource.service.name = \"transferencias\" }","limit":20}]'
explore g09_service_graph tempo '[{"refId":"A","queryType":"serviceMap"}]'
shot g10_alerting "$G/alerting/list?view=list"
shot p01_graph "$P/graph?g0.expr=sum%20by%20(service_name)%20(rate(banco_http_solicitudes_total%5B1m%5D))&g0.tab=0&g0.range_input=15m"
shot p02_table "$P/graph?g0.expr=banco_proceso_memoria_mb&g0.tab=1"
shot p03_alerts_normal "$P/alerts"
shot p04_rules "$P/rules" 1400
shot p05_targets "$P/targets"
shot p06_config "$P/config" 1200
shot p07_tsdb "$P/tsdb-status"
shot a01_alertmanager_vacio "$AM/#/alerts"
shot a02_alertmanager_status "$AM/#/status" 1400

echo "== 2. Falla ERROR en cuentas"; T0=$(date +%s); falla 8001 '{"tipo":"error","parametros":{"proporcion":0.6}}'; trafico 400; sleep 60
shot g11_tablero_error "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-10m&to=now" 1900
shot p08_alerts_error "$P/alerts"
shot a03_alertmanager_error "$AM/#/alerts"
explore g12_loki_errores loki '[{"refId":"A","expr":"{service_name=~\".+\"} | severity_text=~\"ERROR|Error\""}]'
explore g13_loki_metricas loki '[{"refId":"A","expr":"sum by (service_name) (count_over_time({service_name=~\".+\"} | severity_text=~\"ERROR|Error\" [1m]))"}]'
explore g14_tempo_errores tempo '[{"refId":"A","queryType":"traceql","query":"{ status = error }","limit":20}]'
TID=$(tid "{ status = error }" "$T0"); echo "  trace_id error: $TID"
explore g15_traza_error tempo "[{\"refId\":\"A\",\"queryType\":\"traceql\",\"query\":\"$TID\"}]"
explore g16_logs_de_la_traza loki "[{\"refId\":\"A\",\"expr\":\"{service_name=~\\\".+\\\"} | trace_id=\\\"$TID\\\"\"}]"
shot p09_graph_5xx "$P/graph?g0.expr=sum%20by%20(service_name)%20(rate(banco_http_solicitudes_total%7Bcodigo%3D~%225..%22%7D%5B1m%5D))&g0.tab=0&g0.range_input=15m"
limpiar; sleep 60

echo "== 3. Falla DEPENDENCIA"; T0=$(date +%s); falla 8002 '{"tipo":"dependencia","parametros":{}}'; trafico 400; sleep 60
shot g17_tablero_dependencia "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-10m&to=now" 1900
shot a04_alertmanager_dependencia "$AM/#/alerts"
TID=$(tid "{ status = error }" "$T0"); echo "  trace_id dependencia: $TID"
explore g18_traza_dependencia tempo "[{\"refId\":\"A\",\"queryType\":\"traceql\",\"query\":\"$TID\"}]"
explore g19_logs_dependencia loki '[{"refId":"A","expr":"{service_name=\"transferencias\"} |= \"error de conexion\""}]'
explore g20_service_graph_falla tempo '[{"refId":"A","queryType":"serviceMap"}]'
limpiar; sleep 60

echo "== 4. Falla LATENCIA"; T0=$(date +%s); falla 8001 '{"tipo":"latencia","parametros":{"ms":1500}}'; trafico 300; sleep 60
shot g21_tablero_latencia "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-10m&to=now" 1900
TID=$(tid "{ duration > 1s }" "$T0"); echo "  trace_id latencia: $TID"
explore g22_traza_latencia tempo "[{\"refId\":\"A\",\"queryType\":\"traceql\",\"query\":\"$TID\"}]"
shot p10_alerts_latencia "$P/alerts"
limpiar; sleep 60

echo "== 5. Falla RECURSOS"; falla 8001 '{"tipo":"recursos","parametros":{"modo":"cpu","hilos":4}}'; trafico 300; sleep 60
shot g23_tablero_recursos "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-10m&to=now" 1900
explore g24_cpu_prom prometheus '[{"refId":"A","expr":"banco_proceso_cpu_porcentaje"}]'
limpiar
echo "== fin: $(ls $IMG/*.png | wc -l) imágenes en $IMG"
