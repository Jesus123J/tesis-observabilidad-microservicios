# Correspondencia entre la tesis y el código

| Elemento de la tesis | Dónde está en el prototipo |
|----------------------|----------------------------|
| Prototipo de dos microservicios (cuentas, transferencias) en Python | `services/cuentas/app.py`, `services/transferencias/app.py` |
| Instrumentación con OpenTelemetry, BatchSpanProcessor, muestreo declarado | `services/common/telemetria.py` |
| Correlación por identificadores de traza compartidos | logs con `trace_id` (`LoggingHandler` OTLP); Loki `derivedFields`; Tempo `tracesToLogsV2` |
| Métricas en Prometheus, trazas en Tempo, logs en Loki | `observability/otel-collector-config.yaml` |
| Cuatro tipos de falla: latencia, HTTP 5xx, agotamiento de recursos, caída de dependencia | `services/common/fallas.py`, `experimento/config.py` (`FALLAS`) |
| Condición A: análisis independiente de las señales | `observability/prometheus/rules/condicion_A.yml`; `localizador.procedimiento_A` |
| Condición B: análisis correlacionado (métricas derivadas de trazas y logs, unión por trace_id) | `rules/condicion_B.yml`, `loki/rules/fake/condicion_B_logs.yaml`, Tempo `metrics_generator`; `localizador.procedimiento_B` |
| t0 inyección | `inyector.activar` |
| t1 detección = primera alerta con reglas fijadas a priori | `deteccion.primera_alerta` (`startsAt` de Alertmanager) |
| t2 localización por procedimiento determinista | `localizador.procedimiento_A/B` → `t2` |
| t3 diagnóstico = clasificación del tipo de falla | `localizador.clasificar` → `t3` |
| TD = t1 − t0, TL = t2 − t1, TTD = t3 − t0 | `analisis.py` |
| PL (% de acierto), A@1, A@3 | `analisis.py` (`acierto_*`, `a_at_k`) |
| Sobrecarga SO: CPU, memoria, p95, throughput; C0 vs C1 | `scripts/sobrecarga.sh`, `experimento/muestrear_stats.py`, `experimento/sobrecarga.py` |
| Mínimo 15 repeticiones por condición, objetivo 30; orden aleatorio con semilla | `plan_experimental.py --repeticiones --semilla` |
| Diseño pareado sobre la misma telemetría | `corrida.py` (ramas A y B en paralelo) |
| Shapiro-Wilk; t pareada o Wilcoxon; d de Cohen / δ de Cliff; reducción % con IC 95 % bootstrap; McNemar; Holm | `analisis.py` |
| Welch / Mann-Whitney y no inferioridad para H4 | `sobrecarga.py` |
| Carga con k6 constant-arrival-rate 50 req/s, 10 min, 2 min de calentamiento | `load/carga.js`, `load/sobrecarga.js` |
| Latencia HTTP en ms (`banco_http_duracion_ms`) con umbral 500 ms |  reglas A/B y `localizador.py` |
| Resolución de scrape 5 s como límite de TD | `observability/prometheus/prometheus.yml` |
| Minikube | `k8s/` (paso siguiente) |
