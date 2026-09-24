
### 3.7 Cada panel de cerca

Las capturas de esta sección se tomaron con la **falla de error activa** (cuentas devolviendo 500 en el 60 % de las solicitudes), para que cada panel muestre algo. Para ver un panel en grande en Grafana: pasa el ratón sobre su título → menú → **View** (o tecla `v`). Para volver, `Esc`.

**Tráfico: solicitudes por segundo**

![Panel de tráfico](img/panel_trafico.png)

*Qué ves:* la consulta `sum by (service_name) (rate(banco_http_solicitudes_total[1m]))`. Cuentas atiende unas tres veces más solicitudes que transferencias porque cada transferencia produce tres llamadas internas. Durante la falla de error el tráfico **no cambia**: el error no reduce las solicitudes, solo su resultado. Por eso este panel sirve para saber si hay carga, no si hay problemas.

*Qué tocar:* clic en una leyenda (`cuentas`) para aislar esa línea; clic y arrastrar sobre la gráfica para acercar un intervalo.

**Latencia p95**

![Panel de latencia p95](img/panel_latencia.png)

*Qué ves:* el percentil 95 en milisegundos y la línea roja del umbral de 500 ms. Con la falla de error la latencia se mantiene baja: responder con 500 es rápido. Eso confirma que error y latencia son fallas distintas con firmas distintas.

*Cómo se lee:* si la línea de un solo servicio sube, ese servicio es lento; si suben las dos, casi siempre el lento es el llamado (cuentas) y el que llama hereda la espera.

**Errores HTTP 5xx**

![Panel de errores 5xx](img/panel_errores.png)

*Qué ves:* el porcentaje de respuestas 5xx, con umbral en 5 %. Con la falla, cuentas ronda el 60 % (la proporción inyectada) y transferencias sube también, porque cada 500 de cuentas se convierte en un 502 de transferencias. Este panel es el que dispara `ErroresHTTP_A` y `ErroresHTTP_B`.

*Trampa:* las dos líneas suben; el panel no dice quién empezó. Para eso hay que ir a logs o trazas.

**CPU del proceso**

![Panel de CPU](img/panel_cpu.png)

*Qué ves:* uso de CPU de cada proceso. Con la falla de error se mantiene bajo (unos pocos por ciento). Sube solo con la falla de recursos o con mucha carga. Umbral: 80 %.

**Memoria del proceso**

![Panel de memoria](img/panel_memoria.png)

*Qué ves:* memoria residente en MB. Estable alrededor de 90 a 110 MB. Una línea que crece sin bajar indica fuga de memoria. Umbral: 350 MB, por debajo del límite de 512 MB del contenedor.

**Spans con error por segundo**

![Panel de spans con error](img/panel_spans_error.png)

*Qué ves:* cuántos spans terminaron en error, por servicio, según las **span metrics** que Tempo calcula a partir de las trazas. Es la primera señal derivada de la condición B. Aquí aparece transferencias porque su span cliente hacia cuentas queda marcado en error cuando recibe el 500; según la versión, también cuentas.

*Por qué importa:* esta métrica existe aunque el programa no registre ninguna métrica propia; nace de las trazas. Es un ejemplo de cómo correlacionar señales produce información nueva.

**Alertas en estado firing**

![Panel de alertas activas](img/panel_alertas.png)

*Qué ves:* una fila por alerta activa con `alertname`, `condicion`, `senal`, `tipo_sugerido` y el servicio. Durante la falla de error aparecen `ErroresHTTP_A` y `ErroresHTTP_B` para los dos servicios, `SpansConError_B`, `LogsError_B` y `LlamadasFallidas_B`. La columna `condicion` es la que separa lo que ve cada enfoque: todo lo que tiene A también lo tiene B, pero B tiene además las de `senal` = logs y trazas.

*Fuente:* la métrica `ALERTS{alertstate="firing"}` de Prometheus; las alertas del ruler de Loki también aparecen porque Loki las envía a Alertmanager, pero **no** están en `ALERTS` de Prometheus. Para ver absolutamente todas, la fuente completa es Alertmanager (capítulo 5).

**Logs de error**

![Panel de logs de error](img/panel_logs.png)

*Qué ves:* las líneas ERROR de los dos servicios, más recientes arriba, con la hora. Se leen en pares: "falla inyectada: respuesta 500 forzada en /cuentas/C0378" (cuentas) y "cuentas respondio 500 al consultar C0378" (transferencias), con el **mismo número de cuenta**: son la misma solicitud.

*Qué tocar:* clic en `>` despliega los campos; junto a `trace_id`, el botón que abre la traza.

**Trazas con error**

![Panel de trazas con error](img/panel_trazas.png)

*Qué ves:* la tabla de `{ status = error }`: identificador, hora de inicio, servicio raíz, nombre de la operación y duración. Todas tienen raíz `transferencias` (toda solicitud entra por ahí). Clic en el identificador abre la traza completa.

**Grafo de servicios**

![Panel del grafo de servicios](img/panel_grafo.png)

*Qué ves:* `user → transferencias → cuentas`. En cada nodo, tiempo medio de respuesta y solicitudes por segundo; el anillo se pinta de rojo con la fracción de llamadas fallidas. Durante la falla de error, los dos nodos muestran rojo porque los dos devuelven errores; durante la caída de dependencia solo transferencias, porque cuentas no recibe nada.
