# Bitácora de construcción del prototipo (23 de septiembre de 2026)

Registro de cómo se armó la carpeta, qué comandos se ejecutaron y qué problemas aparecieron. Sirve como evidencia
del trabajo y como guía para reproducirlo en otra máquina.

## 1. Punto de partida: qué exige la tesis

Del Entregable 02 v05 (secciones 1.2.3 a 1.2.5) y del análisis metodológico salieron los requisitos:

- Prototipo de **dos microservicios** (cuentas y transferencias) en Python, instrumentados con **OpenTelemetry**.
- Señales en **Prometheus** (métricas), **Tempo** (trazas) y **Loki** (logs), correlacionadas por `trace_id`.
- **Cuatro fallas** inyectadas: latencia, errores HTTP 5xx, agotamiento de recursos y caída de dependencia.
- **Dos condiciones** sobre la misma telemetría: A = señales analizadas por separado; B = señales correlacionadas.
- Instantes **t0** (inyección), **t1** (primera alerta con reglas fijas), **t2** (localización por procedimiento en
  código), **t3** (clasificación del tipo de falla). Nada depende de un analista humano.
- Indicadores TD, TL, TTD, PL (y A@1, A@3), sobrecarga SO (C0 sin OTel vs C1 con OTel), 15 a 30 repeticiones,
  orden aleatorio con semilla, pruebas pareadas, bootstrap, McNemar, Holm, no inferioridad para H4.

## 2. Herramientas encontradas en el equipo

```
which docker docker-compose kubectl minikube k6
docker --version        # Docker 29.6.2
python3 --version       # Python 3.9.6 (Command Line Tools)
```

Docker y kubectl estaban; **Minikube y k6 no**. Decisión: correr todo con Docker Compose (k6 como contenedor) y dejar
los manifiestos de Kubernetes en `k8s/` para cuando se instale Minikube.

## 3. Archivos creados, en orden

| Paso | Carpeta / archivo | Qué es |
|------|-------------------|--------|
| 1 | `services/common/telemetria.py` | Configura OTel: `TracerProvider` con `BatchSpanProcessor` → OTLP; `MeterProvider` cada 5 s; `LoggerProvider` con `LoggingHandler` para que cada log lleve `trace_id`. Métricas explícitas con nombres estables (`banco_http_duracion_ms`, `banco_http_solicitudes`, `banco_proceso_cpu_porcentaje`, `banco_proceso_memoria_mb`). Con `OTEL_ENABLED=0` no se carga nada (C0) |
| 2 | `services/common/fallas.py` | Estado global de la falla y su aplicación: `sleep` para latencia, respuesta 500 aleatoria para error, hilos ocupados o bytes retenidos para recursos, y un indicador `dependencia_rota()` que transferencias usa para apuntar a un host inexistente |
| 3 | `services/cuentas/app.py`, `services/transferencias/app.py` | FastAPI. Cuentas: 1000 cuentas sintéticas, saldo, debitar, acreditar. Transferencias: consulta saldo → debita → acredita, con httpx (propaga el contexto de traza). Ambos exponen `POST/GET/DELETE /falla` |
| 4 | `services/requirements.txt`, `Dockerfile` por servicio | Python 3.12 slim, FastAPI 0.115, OTel SDK 1.29 e instrumentaciones 0.50b0 |
| 5 | `observability/otel-collector-config.yaml` | Recibe OTLP y exporta: métricas → exporter Prometheus (puerto 8889, `resource_to_telemetry_conversion` para tener `service_name` como etiqueta), trazas → Tempo por OTLP, logs → Loki por OTLP HTTP |
| 6 | `observability/prometheus/prometheus.yml` | Scrape y evaluación cada 5 s (límite de resolución declarado), `rule_files`, Alertmanager |
| 7 | `observability/prometheus/rules/condicion_A.yml` | 4 alertas sobre señales aisladas: p95 > 500 ms, 5xx > 5 %, CPU > 80 %, memoria > 350 MB, etiqueta `condicion=A` |
| 8 | `observability/prometheus/rules/condicion_B.yml` | Las mismas 4 más 3 derivadas de trazas (span metrics de Tempo: spans con error, latencia de spans, llamadas fallidas del grafo de servicios), etiqueta `condicion=B` |
| 9 | `observability/loki/loki-config.yaml`, `loki/rules/fake/condicion_B_logs.yaml` | Loki 3 con `allow_structured_metadata` (así `trace_id` y `severity_text` llegan como metadatos) y **ruler** que evalúa alertas de logs y las envía a Alertmanager con `condicion=B` |
| 10 | `observability/tempo/tempo.yaml` | Tempo con `metrics_generator` (`span-metrics`, `service-graphs`) haciendo *remote write* a Prometheus |
| 11 | `observability/alertmanager/alertmanager.yml` | `group_wait: 0s`; el experimento lee `/api/v2/alerts` y usa `startsAt` como t1 |
| 12 | `observability/grafana/provisioning/datasources/datasources.yaml` | Prometheus, Loki (campo derivado `trace_id` → Tempo) y Tempo (trazas → logs por `trace_id`) |
| 13 | `docker-compose.yml`, `.env.example` | Ocho servicios; `OTEL_ENABLED` elige C0/C1; límites de 1 CPU y 512 MB por microservicio; k6 en perfil `carga` |
| 14 | `load/carga.js`, `load/sobrecarga.js` | k6 `constant-arrival-rate` 50 req/s; el de sobrecarga con 2 min de calentamiento y 10 min de medición |
| 15 | `experimento/config.py` | URLs, definición de las cuatro fallas (dónde se inyecta y cuál es el responsable esperado), umbrales y tiempos |
| 16 | `experimento/inyector.py` | `activar(tipo)` devuelve t0 con `time.time()`; `limpiar()` |
| 17 | `experimento/deteccion.py` | Primera alerta activa con `condicion` dada y `startsAt ≥ t0` → t1 |
| 18 | `experimento/localizador.py` | `procedimiento_A` (votación métricas 3 / logs 2 / trazas 1, sin unir por `trace_id`) y `procedimiento_B` (`trace_id` → traza completa → span más profundo con error o mayor tiempo propio → logs del mismo `trace_id`); `clasificar()` común para t3 |
| 19 | `experimento/corrida.py` | Orquesta cada corrida: limpia, enfría, inyecta, espera t1 de A y de B en hilos paralelos, localiza, registra fila en `resultados.csv` |
| 20 | `experimento/plan_experimental.py` | 4 fallas × N repeticiones, barajadas con semilla 2026 |
| 21 | `experimento/analisis.py` | TD, TL, TTD, PL, A@k; Shapiro-Wilk; t pareada o Wilcoxon; d_z / δ de Cliff; reducción % con IC 95 % bootstrap; McNemar; estratificado por falla con Holm; informe en Markdown |
| 22 | `experimento/muestrear_stats.py`, `experimento/sobrecarga.py`, `scripts/sobrecarga.sh` | Muestreo de `docker stats` y comparación C0 vs C1 con Welch o Mann-Whitney y no inferioridad |
| 23 | `scripts/levantar.sh`, `scripts/carga.sh` | Atajos |
| 24 | `k8s/microservicios.yaml`, `k8s/README.md` | Despliegue en Minikube (pendiente) |
| 25 | `README.md`, `docs/mapeo_tesis.md` | Guía de uso y correspondencia tesis ↔ código |

Comprobación de sintaxis de todo el Python:

```
cd experimento && for f in *.py; do python3 -m py_compile "$f"; done
cd services && for f in common/*.py cuentas/app.py transferencias/app.py; do python3 -m py_compile "$f"; done
```

## 4. Levantar la pila: comandos y problemas

```
cp .env.example .env
docker compose config -q          # valida el YAML
docker compose up -d --build      # construye las dos imágenes y descarga las demás
```

**Problema 1: Docker no estaba corriendo.** Error `failed to connect to the docker API at unix:///.../docker.sock`.
Solución: `open -a Docker` y esperar hasta que `docker info` responda (18 s).

**Problema 2: la imagen `otel/opentelemetry-collector-contrib:0.115.0` ya no existe en el registro.**
Se verificó con `docker manifest inspect` qué etiquetas existían y se eligió `0.145.0`:

```
for t in 0.150.0 0.145.0 0.140.0 ...; do docker manifest inspect otel/opentelemetry-collector-contrib:$t && break; done
sed -i '' 's#collector-contrib:0.115.0#collector-contrib:0.145.0#' docker-compose.yml
docker compose up -d --build
```

Resultado: los ocho contenedores en estado `running`.

## 5. Verificación (prueba de humo)

```
curl localhost:8001/salud ; curl localhost:8002/salud
curl localhost:9090/api/v1/rules          # grupos condicion_A (4 reglas) y condicion_B (7 reglas)
curl localhost:3100/loki/api/v1/rules     # condicion_B_logs
```

Tráfico normal (100 transferencias), luego falla de error en cuentas y 200 transferencias más:

```
curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}'
curl 'localhost:9093/api/v2/alerts?active=true'
curl -G localhost:3100/loki/api/v1/query_range --data-urlencode 'query={service_name=~".+"} | severity_text=~"ERROR|Error"' ...
curl -G localhost:3200/api/search --data-urlencode 'q={ status = error }' ...
curl -X DELETE localhost:8001/falla
```

Resultado a los 60 s de t0: alertas activas `ErroresHTTP_A`, `ErroresHTTP_B`, `LogsError_B` y `SpansConError_B`
(entre otras); en Loki los logs de error de transferencias con `trace_id`; en Tempo tres trazas con estado de error
cuya raíz es `POST /transferencias`. El flujo completo funciona: servicio → collector → Prometheus, Loki, Tempo →
reglas → Alertmanager.

**Problema 3: la alerta de latencia se disparaba siempre.** Causa: el histograma se registraba en segundos, pero los
intervalos por defecto de OpenTelemetry (0, 5, 10, 25, …, 10 000) están pensados para milisegundos, así que
`histogram_quantile` devolvía valores absurdos. Solución: métrica `banco_http_duracion_ms` en milisegundos y umbral
`> 500` en las reglas y en `localizador.py`.

**Problema 4: el log de error de cuentas salía sin `trace_id`.** Causa: `instrumentar_app(app)` se llamaba antes de
declarar el middleware de fallas, así que el middleware de OpenTelemetry quedaba por dentro y el log se emitía fuera
del span. Solución: llamar a `instrumentar_app(app)` al final del archivo.

**Problema 5: la regla del grafo de servicios saltaba con errores 500 y llevaba la etiqueta `tipo_sugerido: dependencia`.**
Solución: renombrada a `LlamadasFallidas_B` sin esa etiqueta; el tipo de falla lo decide `clasificar()`, no la alerta.

Reconstrucción tras los cambios:

```
docker compose up -d --build cuentas transferencias
docker compose restart prometheus grafana
```

## 6. Dependencias del experimento en el host

```
python3 -m pip install --user -r experimento/requirements.txt    # requests, pandas, numpy, scipy
```

## 7. Cómo seguir

1. `scripts/carga.sh 50 60m` en una terminal (carga de fondo).
2. `python3 experimento/plan_experimental.py --repeticiones 15` y `python3 experimento/corrida.py`.
3. `python3 experimento/analisis.py` → `resultados/informe_analisis.md`.
4. Sobrecarga: `scripts/sobrecarga.sh C0 n` y `C1 n` intercalados diez veces, luego `python3 experimento/sobrecarga.py`.
5. Antes de la primera corrida válida: revisar el procedimiento A con un profesional externo (amenaza "hombre de paja")
   y congelar reglas, umbrales y plan en un commit.

## 8. Corrida de prueba del experimento y errores corregidos (23 de septiembre, tarde)

Plan de 4 corridas (una por tipo de falla, semilla 7) con carga k6 de 30 req/s.

- **Problema 6:** `startsAt` de Alertmanager llega como `2026-09-23T22:49:36.08200000Z` y `datetime.fromisoformat`
  de Python 3.9 no acepta ni la `Z` ni más de 6 decimales. Solución: parser propio con expresión regular en
  `deteccion._epoch`, probado con cuatro formatos.
- **Problema 7:** Tempo devuelve el tipo de span como texto (`SPAN_KIND_CLIENT`), no como número. Solución en
  `localizador.procedimiento_B`. Además `corrida.py` ahora conserva la detección aunque falle la localización.
- **Problema 8:** la falla de recursos se clasificaba como "dependencia" porque la saturación de CPU provoca
  timeouts y el clasificador los tomaba por fallas de conexión. Solución: `clasificar()` evalúa primero CPU y memoria,
  y sólo considera dependencia ante errores de conexión (ConnectError, host inexistente), no ante timeouts.

Resultado de la corrida de prueba (`resultados/resultados_prueba.csv`, `resultados/informe_prueba.md`):

| Falla | TD A / B (s) | Servicio A / B | Tipo A / B |
|-------|--------------|----------------|------------|
| dependencia | 16,9 / 17,6 | transferencias ✗ / cuentas ✓ | dependencia / dependencia |
| error | 22,3 / 18,4 | ✗ / ✓ | error / error |
| latencia | 22,9 / 24,9 | transferencias ✗ / cuentas ✓ | latencia / latencia |
| recursos | 23,5 / 19,3 | cuentas ✓ / cuentas ✓ | (antes de la corrección: dependencia) |

Precisión de localización: A 25 %, B 100 % (n = 4, sólo ilustrativo). El patrón coincide con lo esperado: el análisis
en silos culpa al servicio que llama (donde aparece el síntoma) y el correlacionado sigue la traza hasta la causa.

## 9. Pruebas, prueba de humo y notificador

- `services/tests/test_servicios.py`: 6 pruebas con `TestClient`, ejecutadas en un contenedor `python:3.12-slim`
  → `6 passed`.
- `scripts/prueba_humo.sh`: verificación automatizada de toda la pila → `PRUEBA DE HUMO: PASA`.
- `notificador/`: servicio que recibe el webhook de Alertmanager (ruta `condicion="B"`), ejecuta `procedimiento_B`
  y escribe/envía el diagnóstico. Comandos: `docker compose up -d --build notificador && docker compose restart alertmanager`.
- Tablero de Grafana provisionado (`prototipo.json`) y verificado con captura de pantalla.

## 10. Manual con capturas (23 de septiembre, noche)

- `scripts/capturas.sh` y `scripts/capturas_paneles.sh`: 48 capturas de Grafana, Prometheus y Alertmanager en estado normal y con cada falla inyectada. Chrome sin cabeza no termina con páginas de Grafana (conexiones abiertas), así que cada captura se corta a los 45 s con `perl -e 'alarm 45'` tras escribir el archivo.
- `docs/manual_parte0.md` a `manual_parte10.md` + `scripts/construir_manual.sh` → `docs/manual_observabilidad.pdf` (127 páginas, 29 000 palabras, anexos con toda la configuración y el código). Copia: `~/Desktop/me/Tesis/Manual_Observabilidad.pdf`.
