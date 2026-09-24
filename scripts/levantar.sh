#!/usr/bin/env bash
# Levanta la pila completa. Uso: scripts/levantar.sh [0|1]   (1 = con OpenTelemetry, 0 = sin, para sobrecarga)
set -euo pipefail
cd "$(dirname "$0")/.."
export OTEL_ENABLED="${1:-1}"
docker compose up -d --build
echo "Esperando servicios..."
for i in $(seq 1 30); do
  if curl -sf localhost:8001/salud >/dev/null && curl -sf localhost:8002/salud >/dev/null; then break; fi; sleep 2
done
curl -s localhost:8001/salud; echo; curl -s localhost:8002/salud; echo
echo "Grafana: http://localhost:3000  Prometheus: http://localhost:9090  Alertmanager: http://localhost:9093"
