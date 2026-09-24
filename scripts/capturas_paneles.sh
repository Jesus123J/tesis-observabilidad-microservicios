#!/usr/bin/env bash
# Captura cada panel del tablero en grande (viewPanel) con la falla de error activa. Salida: docs/img/panel_*.png
set -uo pipefail
cd "$(dirname "$0")/.."
IMG="docs/img"; CH="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; G="http://localhost:3000"
shot() { local ud="/tmp/chrome-pan-$$-$RANDOM"; perl -e 'alarm 45; exec @ARGV' "$CH" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$ud" --window-size=1400,800 --virtual-time-budget=20000 --screenshot="$IMG/$1.png" "$2" >/dev/null 2>&1; rm -rf "$ud"; echo "  captura $1"; }
(for i in $(seq 1 900); do curl -s -o /dev/null -m 3 -X POST localhost:8002/transferencias -H 'Content-Type: application/json' -d "{\"origen\":\"C$(printf %04d $((RANDOM%1000+1)))\",\"destino\":\"C0002\",\"monto\":5}"; sleep 0.25; done) >/dev/null 2>&1 &
sleep 20; curl -s -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}' >/dev/null; sleep 50
for par in "2:trafico" "3:latencia" "4:errores" "5:cpu" "6:memoria" "7:spans_error" "9:alertas" "11:logs" "12:trazas" "13:grafo"; do
  id="${par%%:*}"; nombre="${par##*:}"
  shot "panel_${nombre}" "$G/d/prototipo-observabilidad/?orgId=1&kiosk&from=now-10m&to=now&viewPanel=$id"
done
curl -s -X DELETE localhost:8001/falla >/dev/null; echo "fin paneles"
