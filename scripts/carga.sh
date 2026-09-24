#!/usr/bin/env bash
# Carga de fondo para el experimento (se deja corriendo en otra terminal). Uso: scripts/carga.sh [tasa] [duracion]
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile carga run --rm -e TASA="${1:-50}" -e DURACION="${2:-60m}" k6 run /scripts/carga.js
