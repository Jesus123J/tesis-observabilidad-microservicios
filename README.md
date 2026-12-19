# Prototipo experimental: observabilidad avanzada para el diagnóstico de fallas en microservicios bancarios

Implementación del diseño experimental de la tesis *Integración de observabilidad avanzada para el diagnóstico
eficiente de fallas en microservicios del sector bancario, Lima 2026* (UTP). Todo lo que aquí se mide corresponde a un
indicador, una hipótesis o una amenaza a la validez declarados en el Entregable 02 (secciones 1.2.3 a 1.2.5).

## 1. Qué hay

```
prototipo-observabilidad/
├── services/                 dos microservicios FastAPI: cuentas y transferencias (Python 3.12)
│   ├── common/telemetria.py  OpenTelemetry: trazas, métricas y logs con trace_id (OTEL_ENABLED=0 los apaga → C0)
│   └── common/fallas.py      inyección controlada: latencia, error, recursos, dependencia
├── observability/            collector OTLP, Prometheus (+reglas A y B), Alertmanager, Loki (+ruler), Tempo (+span metrics), Grafana
├── load/                     k6: carga de fondo (carga.js) y medición de sobrecarga (sobrecarga.js)
├── experimento/              inyector, detección (t1), localización A y B (t2, t3), corridas, análisis, sobrecarga
├── scripts/                  levantar.sh, carga.sh, sobrecarga.sh
├── k8s/                      manifiestos para Minikube (opcional; la pila corre primero en Docker Compose)
├── docs/mapeo_tesis.md       correspondencia indicador → código
├── docs/investigacion/      texto de la investigación por temas, con resultados y fechas
├── docs/anexo_fuentes.md     fuentes de investigación de abril a diciembre de 2026 (referencias.bib)
└── resultados/               plan.csv, resultados.csv, informe_analisis.md, sobrecarga/
```

## 2. Arquitectura y flujo de una corrida

```
 k6 (50 req/s) ──> transferencias ──HTTP──> cuentas
                        │  OTLP (trazas, métricas, logs)  │
                        └────────> otel-collector <────────┘
                                   │        │        │
                              Tempo     Prometheus   Loki
                     (span metrics ──> remote write ──┘)   (ruler ──> Alertmanager)
                                        │ reglas A / B  ──> Alertmanager  <── experimento/deteccion.py (t1)
                                        └──────────────────────────────────── experimento/localizador.py (t2, t3)
```

Una corrida (`experimento/corrida.py`):

| Instante | Quién lo produce | Cómo |
|----------|------------------|------|
| **t0** inyección | `inyector.py` | `POST /falla` en el servicio objetivo; se registra `time.time()` en el mismo reloj que todo lo demás |
| **t1** detección | Alertmanager | `startsAt` de la primera alerta activa con etiqueta `condicion=A` o `condicion=B`. Reglas fijadas antes del experimento, idénticas en umbrales |
| **t2** localización | `localizador.py` | Procedimiento determinista A (silos, votación) o B (trace_id → traza → span responsable → logs) |
| **t3** diagnóstico | `localizador.py` | Clasificación del tipo de falla con las mismas reglas para A y B |

Las dos condiciones se evalúan **sobre la misma telemetría** (diseño pareado): las reglas A y B están cargadas a la vez
con etiquetas distintas, y los dos procedimientos de localización corren en paralelo tras su propia detección.
Ningún paso depende de un analista humano; la unidad experimental es la corrida.

## 3. Puesta en marcha

Requisitos: Docker Desktop y Python 3.9+ en el host (`pip3 install -r experimento/requirements.txt`).

```bash
cp .env.example .env
scripts/levantar.sh 1            # C1: pila completa con OpenTelemetry
# en otra terminal, carga de fondo durante todo el experimento:
scripts/carga.sh 50 60m
```

Comprobaciones antes de medir (una sola vez):

1. Grafana en http://localhost:3000: Explore → Tempo → `{ status = error }` tras forzar una falla a mano
   (`curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.5}}'`).
   Debe verse la traza y, desde ella, los logs con el mismo `trace_id`.
2. Prometheus en http://localhost:9090/alerts: deben listarse las reglas `*_A` y `*_B`. Tras la falla anterior,
   `ErroresHTTP_A`, `ErroresHTTP_B`, `SpansConError_B` y `LogsError_B` pasan a *firing* en menos de 30 s.
3. `curl -X DELETE localhost:8001/falla` para limpiar.

## 4. Experimento principal (H1, H2, H3)

```bash
cd experimento
python3 plan_experimental.py --repeticiones 15 --semilla 2026     # 4 fallas × 15 = 60 corridas, orden aleatorio
python3 corrida.py --plan ../resultados/plan.csv --salida ../resultados/resultados.csv
python3 analisis.py --entrada ../resultados/resultados.csv --salida ../resultados/informe_analisis.md
```

Cada corrida dura entre 3 y 6 minutos (enfriamiento 90 s + falla hasta 150 s + timeouts). 60 corridas ≈ 5 horas;
se puede fraccionar con `--desde/--hasta` y el CSV se va acumulando. `analisis.py` produce descriptivos, contrastes
pareados (t o Wilcoxon según Shapiro-Wilk), tamaño del efecto, reducción relativa con IC 95 % bootstrap, McNemar
para la precisión, A@1 y A@3, y el análisis estratificado por tipo de falla con corrección de Holm.

## 5. Sobrecarga (H4)

```bash
for n in 1 2 3 4 5 6 7 8 9 10; do scripts/sobrecarga.sh C0 $n; scripts/sobrecarga.sh C1 $n; done   # intercaladas
python3 experimento/sobrecarga.py --carpeta resultados/sobrecarga
```

Compara CPU, memoria, latencia p95 y throughput entre la pila sin instrumentar (C0) y con instrumentar (C1) bajo la
misma carga de k6 (50 req/s, 10 min, 2 min de calentamiento descartados), con Welch o Mann-Whitney, Δ % con IC 95 % y
el contraste de no inferioridad frente al umbral de H4 (10 % CPU y memoria, 10 % p95, 5 % throughput).

## 6. Decisiones que responden a las amenazas a la validez

- **Hombre de paja:** el procedimiento A no es trivial: usa las tres fuentes, con votación y prioridad documentadas;
  sólo se le niega la unión por `trace_id`. Revisarlo con un profesional externo antes de ejecutar.
- **Reloj único:** t0 a t3 se toman en el host que ejecuta `corrida.py`; t1 viene de Alertmanager, que corre en la
  misma máquina. Mantener NTP activo.
- **Resolución:** scrape y evaluación cada 5 s; diferencias de TD menores a 5 s no son interpretables.
- **Maduración:** enfriamiento hasta línea base y limpieza de alertas entre corridas; reiniciar los contenedores de
  la aplicación cada bloque de 15 corridas.
- **Congelar antes de medir:** reglas, umbrales, procedimientos y plan (semilla 2026) quedan versionados en esta
  carpeta antes de la primera corrida válida.

## 7. Limitaciones conocidas

- Prototipo de dos servicios en una sola máquina; no reproduce la escala de un core bancario (declarado en la tesis).
- Los nombres de métricas derivadas (`traces_spanmetrics_*`, `traces_service_graph_*`) y el ingreso OTLP de Loki
  dependen de las versiones fijadas en `docker-compose.yml`; si se cambian, revisar las reglas.
- k6 y Minikube no estaban instalados en el equipo de desarrollo: k6 corre como contenedor; Minikube queda como
  paso siguiente con `k8s/README.md`.

## 8. Pruebas y avisos automáticos

**Pruebas unitarias de los servicios** (sin Docker ni OpenTelemetry; 6 casos: salud, movimientos, saldo
insuficiente, cuenta inexistente, fallas de error y latencia, dependencia caída):

```bash
cd services && docker run --rm -v "$PWD":/src -w /src python:3.12-slim \
  sh -c "pip install -q -r requirements-dev.txt && OTEL_ENABLED=0 python -m pytest -q tests"
```

**Prueba de humo de toda la pila** (inyecta una falla de error y verifica alertas A y B, logs con `trace_id`, trazas
con error y la notificación; termina con `PRUEBA DE HUMO: PASA` o el número de fallas):

```bash
scripts/prueba_humo.sh
```

**Notificador de diagnóstico** (`notificador/`): Alertmanager envía por webhook cada alerta de la condición B; el
notificador ejecuta el mismo `procedimiento_B` del experimento y produce un mensaje con el servicio responsable, el
tipo de falla, el `trace_id`, la evidencia y los enlaces al tablero y a la traza. Siempre lo escribe en
`resultados/notificaciones.log`; si en `.env` se configuran `SMTP_*` y `CORREO_DESTINO` lo envía por correo (Gmail:
`smtp.gmail.com`, puerto 587 y una *contraseña de aplicación*), y si se configuran `TELEGRAM_TOKEN` y
`TELEGRAM_CHAT_ID` lo envía por Telegram. Tras cambiar `.env`: `docker compose up -d notificador`.

Ejemplo real de mensaje generado en la prueba de humo:

```
DIAGNÓSTICO AUTOMÁTICO  2026-09-23 23:11:41
Alerta que lo disparó: LogsError_B (señal: logs)
Servicio responsable: cuentas   (ranking: cuentas > transferencias)
Tipo de falla: error
trace_id: 3d8a912e33a9a12716acc01259299ff4
Ver tablero: http://localhost:3000/d/prototipo-observabilidad
```

**Tablero de Grafana** provisionado en `observability/grafana/provisioning/dashboards/prototipo.json`:
http://localhost:3000/d/prototipo-observabilidad (tráfico, latencia, errores, CPU, memoria, spans con error,
alertas activas, logs correlacionados, trazas con error y grafo de servicios).
