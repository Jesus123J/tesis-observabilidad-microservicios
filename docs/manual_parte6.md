
---

## 17. Referencia ampliada de consultas

### 17.1 PromQL

**Selectores.** `metrica{etiqueta="valor"}`; operadores `=`, `!=`, `=~` (regex), `!~`. Varias condiciones separadas por coma.

**Ventanas.** `metrica[5m]` devuelve todas las muestras de los últimos 5 minutos (un "range vector"); solo tiene sentido dentro de una función como `rate`, `increase`, `max_over_time`, `avg_over_time`.

**Funciones más usadas en el prototipo**

| Función | Qué hace | Ejemplo |
|---------|----------|---------|
| `rate(c[1m])` | velocidad media por segundo de un contador | `rate(banco_http_solicitudes_total[1m])` |
| `increase(c[5m])` | cuánto subió el contador en la ventana | `increase(banco_http_solicitudes_total{codigo="500"}[5m])` |
| `histogram_quantile(q, …)` | percentil a partir de cubos `_bucket` | ver §4.3 |
| `sum / avg / max by (etiquetas)` | agregación | `max by (service_name) (banco_proceso_cpu_porcentaje)` |
| `avg_over_time(g[5m])` | promedio de un gauge en la ventana | `avg_over_time(banco_proceso_memoria_mb[5m])` |
| `delta(g[5m])` | cambio de un gauge en la ventana | `delta(banco_proceso_memoria_mb[10m])` (fuga de memoria si crece siempre) |
| `absent(m)` | 1 si la métrica no existe | `absent(banco_http_solicitudes_total{service_name="cuentas"})` (servicio desaparecido) |
| `topk(k, …)` | las k series mayores | `topk(1, sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[1m])))` |

**Patrones útiles**

```
# Porcentaje de error por ruta
100 * sum by (service_name, ruta) (rate(banco_http_solicitudes_total{codigo=~"5.."}[1m]))
    / sum by (service_name, ruta) (rate(banco_http_solicitudes_total[1m]))

# Latencia media (no percentil)
sum by (service_name) (rate(banco_http_duracion_ms_sum[1m])) / sum by (service_name) (rate(banco_http_duracion_ms_count[1m]))

# Spans con error como fracción del total (señal derivada de trazas)
sum by (service) (rate(traces_spanmetrics_calls_total{status_code="STATUS_CODE_ERROR"}[1m]))
    / sum by (service) (rate(traces_spanmetrics_calls_total[1m]))

# Llamadas fallidas entre servicios (grafo)
sum by (client, server) (rate(traces_service_graph_request_failed_total[1m]))

# Estado de las alertas como métrica
ALERTS{alertstate="firing", condicion="B"}
```

**Errores frecuentes**

- Poner `rate` sobre un gauge: no tiene sentido; usa `delta` o el gauge directo.
- Olvidar `sum by (le, …)` antes de `histogram_quantile`: sin `le` no funciona.
- Comparar series con etiquetas distintas: la división falla si los conjuntos de etiquetas no coinciden; agrega `by` con las mismas etiquetas a ambos lados.

### 17.2 LogQL

**Estructura de una consulta:** `{selector} | filtros | parsers | filtros de campo`, y opcionalmente una función de agregación alrededor.

| Elemento | Ejemplo | Notas |
|----------|---------|-------|
| Selector | `{service_name="cuentas"}` | Obligatorio; solo etiquetas de índice |
| Filtro de línea | `\|= "texto"`, `!= "texto"`, `\|~ "regex"`, `!~ "regex"` | Se aplican sobre el texto de la línea |
| Filtro de metadato | `\| severity_text="ERROR"`, `\| trace_id="…"` | Sobre structured metadata |
| Parser | `\| logfmt`, `\| json`, `\| pattern "<_> id=<id> <_>"` | Extrae campos del texto |
| Filtro de campo tras parser | `\| pattern "… monto=<monto>" \| monto > 100` | Compara valores extraídos |
| Formato | `\| line_format "{{.service_name}}: {{__line__}}"` | Cambia cómo se ve la línea |
| Agregaciones | `count_over_time(…[1m])`, `rate(…[1m])`, `sum by (…)`, `topk` | Convierten logs en métricas |

**Consultas listas para el prototipo**

```
# Transferencias rechazadas por saldo, extrayendo el monto
{service_name="transferencias"} |= "rechazada por saldo" | pattern "<_> origen=<origen> monto=<monto>" | monto > 100

# Errores por servicio y por minuto (base de LogsError_B)
sum by (service_name) (count_over_time({service_name=~".+"} | severity_text=~"ERROR|Error" [1m]))

# Solo errores de conexión (base de LogsConexion_B)
{service_name="transferencias"} |= "error de conexion"

# Todo lo de una traza, en orden
{service_name=~".+"} | trace_id="139eb14d02d42cd3e707f71aca43dace"

# Cuántas líneas por nivel
sum by (severity_text) (count_over_time({service_name=~".+"}[5m]))
```

### 17.3 TraceQL

Las consultas van entre llaves y describen spans; Tempo devuelve las trazas que contienen al menos un span que cumple.

| Quiero… | Escribo |
|---------|---------|
| Spans con error | `{ status = error }` |
| Duración de la traza mayor que | `{ traceDuration > 1s }` |
| Duración de un span mayor que | `{ duration > 500ms }` |
| Por servicio | `{ resource.service.name = "cuentas" }` |
| Por operación | `{ name = "POST /transferencias" }` |
| Por atributo HTTP | `{ span.http.status_code = 500 }` |
| Combinaciones | `{ resource.service.name = "cuentas" && status = error }` |
| Relación padre-hijo | `{ resource.service.name = "transferencias" } >> { resource.service.name = "cuentas" && status = error }` (una traza donde transferencias llama a cuentas y cuentas falla) |
| Contar spans | `{ status = error } \| count() > 2` |

### 17.4 Consultar por API (para scripts)

```
# Prometheus: valor instantáneo
curl -G localhost:9090/api/v1/query --data-urlencode 'query=up'
# Prometheus: serie en el tiempo
curl -G localhost:9090/api/v1/query_range --data-urlencode 'query=banco_proceso_cpu_porcentaje' --data-urlencode 'start=…' --data-urlencode 'end=…' --data-urlencode 'step=5'
# Alertmanager: alertas activas
curl 'localhost:9093/api/v2/alerts?active=true'
# Loki: rango
curl -G localhost:3100/loki/api/v1/query_range --data-urlencode 'query={service_name="cuentas"}' --data-urlencode 'limit=5'
# Tempo: búsqueda y traza
curl -G localhost:3200/api/search --data-urlencode 'q={ status = error }' --data-urlencode 'limit=3'
curl localhost:3200/api/traces/<trace_id>
```

---

## 18. Diseño de alertas y runbooks

### 18.1 Cómo se eligió cada umbral

| Alerta | Umbral | Por qué |
|--------|--------|---------|
| Latencia p95 | 500 ms | El p95 normal del prototipo está entre 5 y 30 ms; la falla inyecta 1 500 ms. 500 ms deja margen ante picos de carga y es un valor habitual de objetivo de servicio en canales digitales |
| Errores 5xx | 5 % | En condiciones normales la tasa es 0 %; la falla inyecta 50 %. 5 % evita disparar por un 500 aislado |
| CPU | 80 % del proceso | Por encima, el servicio empieza a encolar y aparecen timeouts |
| Memoria | 350 MB | El límite del contenedor es 512 MB; 350 MB da tiempo a reaccionar antes de que Docker lo mate |
| Spans con error | 0,2 por segundo | Cualquier valor sostenido es anormal; 0,2 evita un span aislado |
| Logs de error | más de 2 en 30 s | Idem |
| `for` | 10 s | Dos evaluaciones consecutivas (cada 5 s) antes de disparar: filtra picos de una sola muestra sin retrasar demasiado la detección |

Regla general: el umbral debe estar claramente por encima del ruido normal y claramente por debajo de la falla que se quiere detectar. Con esos dos datos, cualquiera puede justificar el número.

### 18.2 Fatiga de alertas

Si todo alerta, nadie mira. Tres medidas que aplica el prototipo:

- **Agrupación** (`group_by` en Alertmanager): una sola notificación por alerta y condición aunque afecte a varios servicios.
- **`repeat_interval: 1h`**: no repite una alerta activa cada minuto.
- **`for`**: evita alertas por picos aislados.

### 18.3 Runbook de cada alerta

Un runbook es "qué hacer cuando salta". Para el prototipo:

| Alerta | Primer lugar donde mirar | Causa probable | Acción |
|--------|--------------------------|----------------|--------|
| `LatenciaAlta_*`, `LatenciaSpans_B` | Explore → Tempo `{ duration > 500ms }`; abrir una traza; barra más larga | Servicio lento o dependencia lenta | Revisar recursos del servicio con mayor tiempo propio; escalar o corregir |
| `ErroresHTTP_*`, `SpansConError_B` | Logs de error; traza con error; span rojo más profundo | Excepción o respuesta 5xx en el servicio más profundo | Leer el mensaje del log; corregir o reiniciar ese servicio |
| `LogsConexion_B` | Logs `error de conexion`; traza sin spans del destino | Dependencia caída o DNS/red | Revisar que el servicio destino esté arriba (`docker compose ps`) y la conectividad |
| `LlamadasFallidas_B` | Grafo de servicios (borde rojo) | Cualquier fallo entre dos servicios | Es un resumen; seguir con las alertas anteriores |
| `CpuAlta_*` | Panel de CPU; `docker stats` | Bucle, carga excesiva o hilos descontrolados | Escalar, limitar carga, revisar el código |
| `MemoriaAlta_*` | Panel de memoria; `delta(banco_proceso_memoria_mb[10m])` | Fuga de memoria | Reiniciar el servicio y buscar la fuga |

### 18.4 Guion de demostración para la sustentación (10 minutos)

1. **Minuto 0–1.** Tablero en estado normal. Explica las tres señales con los paneles (tráfico, latencia, errores, y "spans con error" como señal derivada).
2. **Minuto 1–2.** Inyecta la caída de dependencia desde la terminal (comando preparado). Di la hora.
3. **Minuto 2–3.** Ve a Prometheus → Alerts: muestra Pending → Firing. Señala que `LogsConexion_B` (Loki) disparó antes que `ErroresHTTP_A`.
4. **Minuto 3–5.** Vuelve al tablero: errores solo en transferencias, cuentas "sano". Pregunta al jurado: ¿quién falló? Luego abre un log, salta a la traza, muestra el span cliente rojo sin hijo hacia `cuentas-inexistente`. Respuesta: cuentas.
5. **Minuto 5–6.** Muestra `resultados/notificaciones.log` (o el correo): el diagnóstico automático dijo cuentas / dependencia en 13 segundos.
6. **Minuto 6–8.** Abre `resultados/informe_analisis.md`: descriptivos, precisión A vs B, contrastes. Explica t0…t3.
7. **Minuto 8–9.** Limpia la falla; muestra cómo vuelve todo a la normalidad.
8. **Minuto 9–10.** Limitaciones (dos servicios, una máquina, cuatro fallas) y trabajo futuro (Minikube, más fallas, validación con profesionales).

Ten todo abierto en pestañas antes de empezar y la carga corriendo desde 5 minutos antes.

### 18.5 Preguntas que suele hacer un jurado y dónde está la respuesta

| Pregunta | Respuesta corta | Dónde ampliar |
|----------|-----------------|---------------|
| ¿Quién decide qué servicio falló? | Un procedimiento en código, no una persona | §15.6 y `docs/poblacion_muestra_procedimiento.md` |
| ¿No está el procedimiento A diseñado para perder? | Usa las tres fuentes con votación documentada; solo se le niega la unión por `trace_id`; se incluyen fallas donde A acierta (recursos) | §2.3, §9.4 |
| ¿Por qué esos umbrales? | Por encima del ruido, por debajo de la falla | §18.1 |
| ¿Cuánto cuesta instrumentar? | Se mide: C0 vs C1 con la misma carga | §11.4 |
| ¿Esto sirve en un banco real? | Es un escenario inspirado en flujos bancarios; misma pila que usan bancos; la generalización es trabajo futuro | README §7 |
| ¿Cuántas corridas y por qué? | 15 a 30 por falla, por potencia estadística | `docs/poblacion_muestra_procedimiento.md` §3 |
