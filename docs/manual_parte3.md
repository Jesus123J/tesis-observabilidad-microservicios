
---

## 6. Loki: los logs

### 6.1 Qué es y cómo le llegan los logs

Loki guarda las líneas de log de los servicios. A diferencia de Elasticsearch, **no indexa el texto completo**, solo unas pocas etiquetas (aquí `service_name`), y guarda el resto comprimido. Por eso es barato y por eso las consultas empiezan siempre por un **selector de etiquetas** entre llaves.

Los logs llegan así: el programa escribe con `logging.info(...)` o `logging.error(...)`; el `LoggingHandler` de OpenTelemetry captura cada línea y le adjunta el `trace_id` y el `span_id` de la solicitud en curso; el collector la reenvía a Loki por OTLP. Loki guarda `trace_id`, `span_id` y `severity_text` como **metadatos estructurados**: no son etiquetas de índice, pero se pueden filtrar.

Loki no tiene pantalla propia; se consulta desde Grafana → Explore → Loki.

### 6.2 LogQL en diez minutos

| Quiero… | Escribo | Notas |
|---------|---------|-------|
| Todos los logs de un servicio | `{service_name="cuentas"}` | El selector es obligatorio |
| De cualquier servicio | `{service_name=~".+"}` | Expresión regular "al menos un carácter" |
| Solo las líneas que contienen un texto | `{service_name="transferencias"} \|= "error de conexion"` | `\|=` contiene; `!=` no contiene; `\|~` expresión regular |
| Solo nivel ERROR | `{service_name=~".+"} \| severity_text=~"ERROR\|Error"` | Filtro sobre metadato estructurado |
| Los logs de una traza | `{service_name=~".+"} \| trace_id="139eb14d…"` | La consulta central de la correlación |
| Contar errores por minuto y servicio | `sum by (service_name) (count_over_time({service_name=~".+"} \| severity_text=~"ERROR\|Error" [1m]))` | Convierte logs en una métrica; así funcionan las alertas de logs |

### 6.3 Leer un log en Grafana

![Logs de error en Loki](img/g12_loki_errores.png)

*Qué ves:* durante la falla de error. Arriba, el histograma: cuántas líneas por intervalo, en rojo las de error. Abajo, cada línea con la hora y el mensaje. Los mensajes dicen exactamente qué pasó: `falla inyectada: respuesta 500 forzada en /cuentas/C0053` en cuentas, y `cuentas respondio 500 al consultar C0053` en transferencias. Nota que **los dos mensajes son de la misma solicitud**: cuentas falló y transferencias lo registró. Sin `trace_id` no habría forma de saberlo.

Al desplegar una línea (clic en `>`) aparecen:

- **Labels**: `service_name`, `service_namespace`, `deployment_environment`.
- **Structured metadata**: `severity_text`, `trace_id`, `span_id`, `severity_number`.
- Junto a `trace_id`, el botón que abre la traza en Tempo.

![Logs de una sola traza](img/g16_logs_de_la_traza.png)

*Qué ves:* la consulta `{service_name=~".+"} | trace_id="…"`: únicamente las líneas de esa solicitud, de los dos servicios, en orden. Es la "historia completa" de una transferencia que falló.

### 6.4 Convertir logs en métricas

![Errores por minuto a partir de logs](img/g13_loki_metricas.png)

*Qué ves:* `count_over_time` dibuja cuántas líneas de error hubo por minuto y por servicio. Esto es lo que evalúa el **ruler** de Loki para la alerta `LogsError_B`. Es una señal derivada de logs, y es la que más rápido detectó la falla de dependencia en las pruebas (4 segundos antes que la métrica de 5xx).

### 6.5 El ruler: alertas desde logs

Las reglas están en `observability/loki/rules/fake/condicion_B_logs.yaml` (la carpeta se llama `fake` porque es el nombre del "inquilino" único cuando Loki corre sin autenticación):

```yaml
- alert: LogsConexion_B
  expr: sum by (service_name) (count_over_time({service_name=~".+"} |= "error de conexion" [30s])) > 2
  for: 10s
  labels: {condicion: B, senal: logs, tipo_sugerido: dependencia}
```

Se lee igual que una regla de Prometheus; la diferencia es que la expresión es LogQL. Loki las evalúa cada 5 s y envía las que disparan a Alertmanager. Para agregar una: editar el archivo y `docker compose restart loki`. Comprobar con `curl localhost:3100/loki/api/v1/rules`.

### 6.6 Consultar Loki sin Grafana

Desde la terminal:

```
curl -G localhost:3100/loki/api/v1/query_range \
  --data-urlencode 'query={service_name=~".+"} | severity_text=~"ERROR|Error"' \
  --data-urlencode 'start=1790203000000000000' --data-urlencode 'limit=20'
```

Devuelve JSON con `streams` (etiquetas y metadatos) y `values` (pares de marca de tiempo en nanosegundos y línea). Así es como lo lee `experimento/localizador.py`.

---

## 7. Tempo: las trazas

### 7.1 Qué es una traza

Cuando llega una solicitud a transferencias, OpenTelemetry crea una **traza** con un identificador único de 32 caracteres hexadecimales (`trace_id`). Cada paso dentro de esa solicitud es un **span**: "POST /transferencias" es el span raíz; "GET /cuentas/{id}" que transferencias hace como cliente es un span hijo; el "GET /cuentas/{id}" que cuentas atiende como servidor es hijo del anterior. Cada span tiene inicio, fin, servicio, nombre, estado (OK o error) y atributos (código HTTP, URL…).

Cuando transferencias llama a cuentas, envía el `trace_id` en un encabezado HTTP (`traceparent`); por eso los spans de los dos servicios se unen en la misma traza. Eso se llama **propagación de contexto**.

### 7.2 Leer el diagrama de una traza

![Traza con error](img/g15_traza_error.png)

*Qué ves, de arriba abajo:*

1. **Cabecera**: servicio raíz y operación (`transferencias: POST /transferencias`), duración total, hora de inicio, número de spans.
2. **Minimapa**: la traza completa en miniatura; se puede arrastrar para acercar.
3. **Árbol de spans** (izquierda): la jerarquía. La sangría indica quién llamó a quién. Un **círculo rojo con signo de admiración** marca los spans en estado de error.
4. **Línea de tiempo** (derecha): una barra por span, colocada donde ocurrió y con su duración. Colores distintos por servicio (azul transferencias, amarillo cuentas).
5. **Icono de logs** a la derecha de cada span: abre Loki filtrado por ese `trace_id`.

En esta traza de la falla de error: el span de cuentas `GET /cuentas/{id_cuenta}` está en rojo (devolvió 500); el span cliente de transferencias que lo llamó también está en rojo, y el raíz también. Leyendo de abajo hacia arriba, **el span en error más profundo es el de cuentas**: ese es el responsable. Esa lectura es exactamente lo que hace el procedimiento B en código.

Al hacer clic en un span se despliegan sus **atributos**: `http.status_code`, `http.url`, `http.method`, `net.peer.name`… y los eventos (excepciones) si los hay.

![Traza con la dependencia caída](img/g18_traza_dependencia.png)

*Qué ves:* con la dependencia caída la traza es distinta: solo hay spans de transferencias. El span cliente `GET` está en rojo y **no tiene ningún hijo de cuentas**, porque cuentas nunca recibió la llamada. En sus atributos la URL apunta a `cuentas-inexistente:9`. Eso es lo que permite al procedimiento B decir "el responsable es cuentas, y el tipo de falla es dependencia": un span cliente con error, sin span servidor del otro lado.

![Traza con latencia](img/g22_traza_latencia.png)

*Qué ves:* con la falla de latencia no hay rojo: nada falló. Pero la barra del span de cuentas ocupa casi toda la duración total (1,5 s de 1,5 s). El procedimiento B calcula el **tiempo propio** de cada span (su duración menos la de sus hijos) y el mayor es el de cuentas. El análisis en silos, en cambio, ve un p95 alto en *ambos* servicios y elige el más alto, que es transferencias porque suma la espera: por eso se equivoca.

### 7.3 TraceQL en cinco líneas

| Quiero… | Escribo |
|---------|---------|
| Trazas con algún error | `{ status = error }` |
| Trazas lentas | `{ duration > 1s }` |
| Trazas que pasan por un servicio | `{ resource.service.name = "cuentas" }` |
| Spans de cuentas con error | `{ resource.service.name = "cuentas" && status = error }` |
| Una traza concreta | pegar el `trace_id` en la caja |

![Búsqueda de trazas con error](img/g14_tempo_errores.png)

*Qué ves:* la tabla de resultados de `{ status = error }` durante la falla. Todas tienen raíz `transferencias` porque toda solicitud entra por ahí; para saber dónde falló hay que abrir la traza. Ese es el límite del análisis en silos: viendo solo esta tabla, cualquiera diría "transferencias".

### 7.4 El grafo de servicios y las span metrics

Tempo no solo guarda trazas: con el **metrics-generator** activado (en `tempo.yaml`, `processors: [service-graphs, span-metrics]`) calcula métricas a partir de ellas y las escribe en Prometheus. Son las series `traces_spanmetrics_*` y `traces_service_graph_*` que usan tres alertas de la condición B y el panel del grafo.

![Grafo de servicios durante la falla](img/g20_service_graph_falla.png)

*Qué ves:* el mismo mapa de servicios, con el anillo de transferencias en rojo por las llamadas fallidas hacia cuentas.

### 7.5 Consultar Tempo sin Grafana

```
curl -G localhost:3200/api/search --data-urlencode 'q={ status = error }' \
  --data-urlencode 'start=1790203000' --data-urlencode 'end=1790203600' --data-urlencode 'limit=5'
curl localhost:3200/api/traces/139eb14d02d42cd3e707f71aca43dace
```

La primera devuelve la lista de trazas (id, servicio raíz, duración); la segunda, la traza completa en JSON con todos los spans y atributos. `localizador.py` usa las dos.

---

## 8. OpenTelemetry: de dónde sale todo

### 8.1 Qué es

OpenTelemetry (OTel) es el estándar abierto para producir las tres señales desde el código. Tiene dos partes en el prototipo:

- El **SDK** dentro de cada servicio (`services/common/telemetria.py`): crea las trazas, las métricas y captura los logs, y los exporta por el protocolo OTLP.
- El **Collector** (contenedor `otel-collector`): recibe OTLP de los dos servicios y reparte cada señal a su destino.

### 8.2 Qué hace el código

```python
# Trazas: cada solicitud HTTP se convierte en un span; BatchSpanProcessor las envía en lotes.
tp = TracerProvider(resource=recurso)
tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True)))

# Métricas: se exportan cada 5 s (misma resolución que Prometheus).
lector = PeriodicExportingMetricReader(OTLPMetricExporter(endpoint=endpoint, insecure=True), export_interval_millis=5000)

# Logs: el LoggingHandler intercepta logging.* y adjunta trace_id y span_id a cada registro.
logging.getLogger().addHandler(LoggingHandler(level=logging.INFO, logger_provider=lp))

# Instrumentación automática: FastAPI (servidor) y httpx (cliente) crean spans y propagan el contexto.
FastAPIInstrumentor.instrument_app(app)
HTTPXClientInstrumentor().instrument()
```

El `resource` lleva `service.name` (cuentas o transferencias): es la etiqueta que después aparece en las tres herramientas como `service_name`.

Con la variable `OTEL_ENABLED=0` nada de esto se carga: el servicio corre "a ciegas". Es la configuración **C0** con la que se mide la sobrecarga (H4): misma carga, con y sin instrumentación.

### 8.3 El collector

`observability/otel-collector-config.yaml` define tres tuberías (*pipelines*):

```
receivers: otlp (grpc 4317, http 4318)
  traces  → batch → otlp/tempo
  metrics → batch → prometheus (expone en :8889 para que Prometheus lo lea)
  logs    → batch → otlphttp/loki
```

Si quieres ver en crudo lo que exporta: http://localhost:8889/metrics (texto plano con todas las métricas `banco_*`).

### 8.4 Cómo saber si la instrumentación funciona

1. `curl localhost:8889/metrics | grep banco_http` debe listar series.
2. En Grafana → Explore → Loki, cualquier línea desplegada debe tener `trace_id` distinto de ceros.
3. En Tempo, `{ resource.service.name = "cuentas" }` debe devolver trazas con spans de **los dos** servicios (si solo hay de uno, la propagación de contexto no funciona).
