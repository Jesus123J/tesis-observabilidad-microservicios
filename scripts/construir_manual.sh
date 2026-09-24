#!/usr/bin/env bash
# Une las partes del manual, agrega los anexos con los archivos de configuración reales y genera HTML y PDF.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=/Library/Developer/CommandLineTools/usr/bin/python3; command -v $PY >/dev/null || PY=python3
OUT=docs/manual_observabilidad.md
cat docs/manual_parte0.md docs/manual_parte1.md docs/manual_parte1b.md docs/manual_parte2.md docs/manual_parte3.md docs/manual_parte4.md docs/manual_parte5.md docs/manual_parte6.md docs/manual_parte7.md docs/manual_parte8.md docs/manual_parte9.md docs/manual_parte10.md > "$OUT"
{
  for f in docs/bitacora_construccion.md docs/poblacion_muestra_procedimiento.md docs/mapeo_tesis.md; do
    echo; echo "---"; echo; sed -e '1s/^# /## Anexo: /' -e '2,$s/^## /### /' -e '2,$s/^### \([0-9]\)/#### \1/' "$f"
  done
  echo; echo "---"; echo; echo "## Anexo A. Comandos de referencia"; echo
  echo '```'
  cat <<'CMD'
# Encender / apagar
open -a Docker
scripts/levantar.sh 1                 # con OpenTelemetry (C1);  0 = sin (C0)
docker compose ps                     # estado de los contenedores
docker compose logs -f cuentas        # logs en vivo de un contenedor
docker compose down                   # apagar;  down -v borra datos

# Tráfico y fallas
scripts/carga.sh 30 30m
curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}'
curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"latencia","parametros":{"ms":1500}}'
curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"recursos","parametros":{"modo":"cpu","hilos":4}}'
curl -X POST localhost:8002/falla -H 'Content-Type: application/json' -d '{"tipo":"dependencia","parametros":{}}'
curl -X DELETE localhost:8001/falla ; curl -X DELETE localhost:8002/falla

# Consultas directas
curl 'localhost:9093/api/v2/alerts?active=true'
curl -G localhost:3100/loki/api/v1/query_range --data-urlencode 'query={service_name=~".+"} | severity_text=~"ERROR|Error"' --data-urlencode 'limit=10'
curl -G localhost:3200/api/search --data-urlencode 'q={ status = error }' --data-urlencode 'limit=5'
curl localhost:8889/metrics | grep banco_

# Pruebas y experimento
scripts/prueba_humo.sh
cd services && docker run --rm -v "$PWD":/src -w /src python:3.12-slim sh -c "pip install -q -r requirements-dev.txt && OTEL_ENABLED=0 python -m pytest -q tests"
cd experimento && python3 plan_experimental.py --repeticiones 15 && python3 corrida.py && python3 analisis.py
CMD
  echo '```'
  for f in docker-compose.yml observability/otel-collector-config.yaml observability/prometheus/prometheus.yml observability/prometheus/rules/condicion_A.yml observability/prometheus/rules/condicion_B.yml observability/loki/rules/fake/condicion_B_logs.yaml observability/loki/loki-config.yaml observability/tempo/tempo.yaml observability/alertmanager/alertmanager.yml observability/grafana/provisioning/datasources/datasources.yaml; do
    echo; echo "## Anexo: \`$f\`"; echo; echo '```yaml'; cat "$f"; echo '```'
  done
  for f in services/common/telemetria.py services/common/fallas.py services/cuentas/app.py services/transferencias/app.py services/tests/test_servicios.py experimento/config.py experimento/inyector.py experimento/deteccion.py experimento/localizador.py experimento/corrida.py experimento/plan_experimental.py experimento/analisis.py experimento/muestrear_stats.py experimento/sobrecarga.py notificador/app.py; do
    echo; echo "## Anexo: \`$f\`"; echo; echo '```python'; cat "$f"; echo '```'
  done
  for f in load/carga.js load/sobrecarga.js scripts/levantar.sh scripts/carga.sh scripts/prueba_humo.sh scripts/sobrecarga.sh k8s/microservicios.yaml; do
    echo; echo "## Anexo: \`$f\`"; echo; echo '```'; cat "$f"; echo '```'
  done
} >> "$OUT"
$PY - <<'PYEOF'
import re, markdown
src=open("docs/manual_observabilidad.md",encoding="utf-8").read()
md=markdown.Markdown(extensions=['tables','toc','fenced_code','sane_lists','attr_list'], extension_configs={'toc':{'toc_depth':'2-3','title':'Índice'}})
body=md.convert(src)
css="""
@page { size: A4; margin: 20mm 18mm; }
body { font-family: -apple-system, "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 11pt; line-height: 1.5; color: #1a1a1a; }
h1 { font-size: 22pt; border-bottom: 3px solid #1f4e79; padding-bottom: 6px; color: #1f4e79; margin-top: 120px; } h1 + p { font-size: 13pt; } h1 ~ p:nth-of-type(4) { page-break-after: always; }
h2 { font-size: 16pt; color: #1f4e79; margin-top: 28px; border-bottom: 1px solid #c9d6e3; padding-bottom: 4px; page-break-before: always; }
h2:first-of-type { page-break-before: auto; }
h3 { font-size: 13pt; color: #2e5c8a; margin-top: 20px; }
h2, h3 { page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 10px 0; font-size: 9pt; }
th, td { border: 1px solid #bbb; padding: 4px 6px; vertical-align: top; }
th { background: #e8eef5; text-align: left; } tr { page-break-inside: avoid; } tr:nth-child(even) td { background: #f7f9fb; }
code { font-family: Menlo, Monaco, monospace; font-size: 8.5pt; background: #f1f3f5; padding: 1px 3px; border-radius: 3px; }
pre { background: #f1f3f5; padding: 8px; border-radius: 4px; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: auto; }
img { max-width: 100%; border: 1px solid #ccc; border-radius: 4px; margin: 10px 0 14px 0; display: block; page-break-inside: avoid; }
p > em { color: #444; }
.toc { background: #f4f7fa; border: 1px solid #c9d6e3; padding: 10px 16px; border-radius: 6px; page-break-after: always; }
.toc .toctitle { font-weight: bold; font-size: 14pt; color: #1f4e79; } .toc ul { list-style: none; padding-left: 14px; } .toc a { color: #1f4e79; text-decoration: none; }
"""
html=f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Manual de observabilidad del prototipo</title><style>{css}</style></head><body>{body.replace('<h2', md.toc + '<h2', 1)}</body></html>"
open("docs/manual_observabilidad.html","w",encoding="utf-8").write(html)
print("html ok", len(html))
PYEOF
perl -e 'alarm 150; exec @ARGV' "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --no-pdf-header-footer --user-data-dir=/tmp/chrome-manual-$$ --print-to-pdf="$PWD/docs/manual_observabilidad.pdf" "file://$PWD/docs/manual_observabilidad.html" 2>&1 | grep -i written || true
pdfinfo docs/manual_observabilidad.pdf 2>/dev/null | grep Pages || true
