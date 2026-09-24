#!/usr/bin/env bash
# Una corrida de sobrecarga: levanta la pila en la configuración indicada, muestrea CPU/memoria y corre k6.
# Uso: scripts/sobrecarga.sh <C0|C1> <n_corrida>
set -euo pipefail
cd "$(dirname "$0")/.."
CONF="$1"; N="$2"; OTEL=1; [ "$CONF" = "C0" ] && OTEL=0
export OTEL_ENABLED=$OTEL
docker compose up -d --build cuentas transferencias
sleep 10
mkdir -p resultados/sobrecarga
python3 experimento/muestrear_stats.py --salida "resultados/sobrecarga/stats_${CONF}_${N}.csv" --segundos 720 &
PID=$!
docker compose --profile carga run --rm k6 run --summary-export "/resultados/sobrecarga/k6_${CONF}_${N}.json" /scripts/sobrecarga.js
wait $PID
echo "listo: resultados/sobrecarga/{k6,stats}_${CONF}_${N}.*"
