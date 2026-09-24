
---

## 4. Prometheus: las métricas y las reglas de alerta

### 4.1 Qué es y cómo le llegan los datos

Prometheus es una base de datos de **series de tiempo**: guarda pares (instante, valor) para cada métrica y cada combinación de etiquetas. No le envían los datos: **él los va a buscar** ("scrape") cada 5 segundos a las direcciones que tiene configuradas. En el prototipo va a buscar dos:

- `otel-collector:8889`: donde el collector expone las métricas que le mandaron los servicios.
- `localhost:9090`: él mismo.

Además **recibe** por *remote write* las métricas que Tempo calcula a partir de las trazas (span metrics y grafo de servicios).

Ese intervalo de 5 segundos es importante para la tesis: es la **resolución mínima** con la que se puede detectar algo. Una diferencia de tiempo de detección menor que 5 s no es interpretable.

### 4.2 La pantalla Graph

Abre http://localhost:9090. Es la pestaña **Graph**.

![Prometheus, pestaña Graph](img/p01_graph.png)

*Qué ves y qué tocar:*

1. **Caja de consulta**: escribe PromQL y pulsa **Execute** (o Enter).
2. Pestañas **Table** y **Graph**: Table muestra el último valor de cada serie con todas sus etiquetas; Graph dibuja la evolución.
3. En Graph, el control de rango ("15m", "1h") y los botones `+`/`−` para acercar.
4. **Add Panel** permite tener varias consultas a la vez.

En la captura la consulta es la tasa de solicitudes por servicio.

![Prometheus, pestaña Table](img/p02_table.png)

*Qué ves:* la vista Table de `banco_proceso_memoria_mb`. Cada fila es una **serie**: el nombre de la métrica y, entre llaves, sus etiquetas (`service_name`, `servicio`, `job`, `instance`…) y a la derecha el valor actual. Esta vista es la mejor para descubrir qué etiquetas tiene una métrica.

### 4.3 PromQL en diez minutos

PromQL es el lenguaje de consulta. Lo que necesitas:

| Quiero… | Escribo | Qué devuelve |
|---------|---------|--------------|
| Ver una métrica tal cual | `banco_proceso_cpu_porcentaje` | Una serie por servicio |
| Filtrar por etiqueta | `banco_http_solicitudes_total{service_name="cuentas"}` | Solo cuentas |
| Filtrar con expresión regular | `banco_http_solicitudes_total{codigo=~"5.."}` | Solo códigos 500–599 |
| Convertir un contador en "por segundo" | `rate(banco_http_solicitudes_total[1m])` | Velocidad media en el último minuto |
| Sumar series por una etiqueta | `sum by (service_name) (rate(…[1m]))` | Una serie por servicio |
| Un porcentaje | `100 * sum by (s) (rate(errores[1m])) / sum by (s) (rate(total[1m]))` | División serie a serie |
| Un percentil de un histograma | `histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[1m])))` | p95 por servicio |

Tres reglas prácticas:

- Los contadores (`_total`) siempre suben; nunca los mires "crudos", usa `rate`.
- La ventana `[1m]` suaviza; `[30s]` reacciona antes pero es más ruidosa. Las reglas del prototipo usan `[30s]`.
- `by (etiqueta)` conserva esa etiqueta y agrupa el resto.

### 4.4 Las métricas del prototipo

| Métrica | Tipo | Quién la produce | Significado |
|---------|------|------------------|-------------|
| `banco_http_solicitudes_total{service_name, ruta, codigo}` | contador | el código del servicio (`telemetria.py`) | Solicitudes atendidas por ruta y código HTTP |
| `banco_http_duracion_ms_bucket / _sum / _count` | histograma | ídem | Duración de cada solicitud en ms, en cubos |
| `banco_proceso_cpu_porcentaje` | gauge | ídem (psutil) | CPU del proceso |
| `banco_proceso_memoria_mb` | gauge | ídem | Memoria RSS |
| `traces_spanmetrics_calls_total{service, span_name, status_code}` | contador | **Tempo** (metrics-generator) | Spans por servicio, operación y estado; `status_code="STATUS_CODE_ERROR"` son los fallidos |
| `traces_spanmetrics_latency_bucket` | histograma | Tempo | Duración de los spans |
| `traces_service_graph_request_total / _failed_total{client, server}` | contador | Tempo | Llamadas entre servicios y cuántas fallaron |
| `ALERTS{alertname, alertstate}` | gauge | Prometheus | Estado de cada alerta (pending / firing); es lo que usa la tabla del tablero |

### 4.5 La pantalla Alerts

Pestaña **Alerts** (http://localhost:9090/alerts).

![Prometheus Alerts en estado normal](img/p03_alerts_normal.png)

*Qué ves:* las reglas agrupadas por archivo y grupo. Cada una está en uno de tres estados:

- **Inactive** (verde): la condición no se cumple.
- **Pending** (amarillo): la condición se cumple pero todavía no durante el tiempo `for` (10 s en el prototipo). Sirve para evitar falsas alarmas por un pico aislado.
- **Firing** (rojo): lleva más de `for` cumpliéndose. En ese momento Prometheus la envía a Alertmanager, y ese instante es el `startsAt` que el experimento usa como t1.

Al desplegar una regla se ve su expresión, sus etiquetas (`condicion`, `senal`, `tipo_sugerido`) y, si está activa, las series que la disparan con su valor.

![Prometheus Alerts durante la falla de error](img/p08_alerts_error.png)

*Qué ves:* la misma pantalla con la falla de error activa. `ErroresHTTP_A` y `ErroresHTTP_B` en Firing, con una fila por servicio afectado (cuentas, que es quien falla, y transferencias, que recibe los 500 y responde 502). Las etiquetas muestran `condicion="A"` en una y `"B"` en otra: **la misma condición evaluada dos veces con etiqueta distinta**, para medir cada condición por separado sobre la misma telemetría.

![Prometheus Alerts durante la falla de latencia](img/p10_alerts_latencia.png)

*Qué ves:* con la falla de latencia, `LatenciaAlta_A` y `LatenciaAlta_B` (histograma propio) y `LatenciaSpans_B` (derivada de trazas) en Firing.

### 4.6 La pantalla Rules

Pestaña **Status → Rules** (http://localhost:9090/rules).

![Prometheus Rules](img/p04_rules.png)

*Qué ves:* todos los grupos de reglas con su expresión PromQL, el `for`, las etiquetas y la anotación, y a la derecha cuánto tardó la última evaluación. Es la forma más rápida de confirmar que los archivos de reglas se cargaron sin errores de sintaxis.

### 4.7 Cómo leer una regla

Esta es una regla del archivo `condicion_A.yml`:

```yaml
- alert: ErroresHTTP_A
  expr: >
    sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[30s]))
      / sum by (service_name) (rate(banco_http_solicitudes_total[30s])) > 0.05
  for: 10s
  labels: {condicion: A, senal: metricas, tipo_sugerido: error}
  annotations: {resumen: "tasa de 5xx > 5 % en {{ $labels.service_name }}"}
```

- `alert`: el nombre.
- `expr`: la condición. Aquí, "solicitudes 5xx por segundo dividido entre solicitudes totales, por servicio, mayor que 0,05".
- `for`: cuánto tiempo seguido debe cumplirse antes de disparar.
- `labels`: etiquetas que viajan con la alerta. `condicion` y `senal` son las que usa el experimento.
- `annotations`: texto para humanos; `{{ $labels.service_name }}` se reemplaza por el servicio.

### 4.8 Cómo agregar una regla nueva

1. Abre `observability/prometheus/rules/condicion_A.yml` (o `_B`).
2. Copia un bloque `- alert:` y cambia nombre, expresión y umbral. Prueba la expresión antes en la pestaña Graph.
3. Guarda y recarga Prometheus: `docker compose restart prometheus`.
4. Verifica en **Status → Rules** que aparece y que no hay un mensaje de error rojo arriba.

### 4.9 Targets y configuración

![Prometheus Targets](img/p05_targets.png)

*Qué ves:* la lista de sitios que Prometheus visita cada 5 s. Estado **UP** en verde. Si aparece **DOWN**, la columna Error dice por qué (normalmente el contenedor está caído).

![Prometheus Config](img/p06_config.png)

*Qué ves:* la configuración cargada (`prometheus.yml`), útil para confirmar el intervalo de scrape y la dirección de Alertmanager.

![Prometheus TSDB status](img/p07_tsdb.png)

*Qué ves:* estadísticas de la base de datos: cuántas series hay, qué métricas tienen más series, cuánto ocupa. Sirve para detectar métricas con demasiadas etiquetas.

### 4.10 Qué pasa con las métricas durante la falla de error

![Tasa de 5xx en Prometheus](img/p09_graph_5xx.png)

*Qué ves:* la consulta `sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[1m]))` durante la falla. Suben las dos líneas: cuentas porque devuelve 500 (la falla inyectada) y transferencias porque, al recibir un 500, responde 502. Con solo esta métrica **no se puede saber cuál de los dos es el origen**. Eso es lo que la condición A tiene que resolver votando, y la B resuelve mirando la traza.

---

## 5. Alertmanager: qué hace con las alertas

### 5.1 Qué es

Prometheus y Loki solo *evalúan*; el que **recibe, agrupa, silencia y reparte** las alertas es Alertmanager. En el prototipo hace dos cosas:

- Expone la lista de alertas activas por API (`/api/v2/alerts`), que el experimento consulta cada segundo para obtener t1.
- Envía las alertas con `condicion="B"` por webhook al notificador.

### 5.2 La pantalla

Abre http://localhost:9093.

![Alertmanager sin alertas](img/a01_alertmanager_vacio.png)

*Qué ves:* la pestaña **Alerts** vacía: no hay fallas. Arriba, **Silences** (para acallar alertas un tiempo), **Status** (configuración cargada) y el botón **New Silence**.

![Alertmanager con la falla de error](img/a03_alertmanager_error.png)

*Qué ves:* las alertas agrupadas por `alertname` y `condicion` (así lo pide la configuración `group_by`). A la izquierda de cada grupo, el **receptor** al que se envió: `registro` (no hace nada, solo deja la alerta disponible por API) y `notificador` (webhook). Al desplegar un grupo aparecen las alertas individuales con todas sus etiquetas, el `startsAt` y un botón para silenciar.

![Alertmanager con la falla de dependencia](img/a04_alertmanager_dependencia.png)

*Qué ves:* con la dependencia caída, además de `ErroresHTTP_*`, aparecen `LogsConexion_B` y `LogsError_B`, que **no vienen de Prometheus sino del ruler de Loki**. Alertmanager las junta todas en una sola lista.

![Alertmanager Status](img/a02_alertmanager_status.png)

*Qué ves:* la configuración en uso. Las partes importantes:

```yaml
route:
  receiver: registro
  group_by: ["alertname", "condicion"]
  group_wait: 0s          # no espera para agrupar: t1 debe ser inmediato
  routes:
    - receiver: notificador
      matchers: ['condicion="B"']
      continue: true      # sigue evaluando: la alerta también llega a 'registro'
receivers:
  - name: registro
  - name: notificador
    webhook_configs:
      - url: http://notificador:8080/alerta
```

### 5.3 Silenciar una alerta

Botón **Silence** en la alerta (o **New Silence** arriba): eliges las etiquetas que deben coincidir, la duración y un comentario. Durante ese tiempo la alerta sigue existiendo pero no se envía a los receptores. Útil durante mantenimientos. **No usar durante el experimento**, porque el experimento lee las alertas activas por API con el filtro `silenced=false`.

### 5.4 Cómo hacer que te llegue un correo

Hay dos formas. La que usa el prototipo es que el **notificador** envíe el correo con el diagnóstico completo (ver capítulo 10). La otra, más simple pero sin diagnóstico, es que Alertmanager envíe la alerta cruda: agrega en `alertmanager.yml`

```yaml
receivers:
  - name: correo
    email_configs:
      - to: tu-correo@gmail.com
        from: tu-correo@gmail.com
        smarthost: smtp.gmail.com:587
        auth_username: tu-correo@gmail.com
        auth_password: "contraseña de aplicación de 16 letras"
```

y una ruta `- receiver: correo` con `matchers: ['condicion="B"']`. Luego `docker compose restart alertmanager`.
