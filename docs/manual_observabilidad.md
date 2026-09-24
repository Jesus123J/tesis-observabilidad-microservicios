# Manual de observabilidad del prototipo

**Integración de observabilidad avanzada para el diagnóstico eficiente de fallas en microservicios del sector bancario, Lima 2026**

Universidad Tecnológica del Perú · Facultad de Ingeniería · Ingeniería de Software · Taller de Investigación

Autores: Thiago Jesús Gutiérrez De La Torre · Erika Maricarmen Hora Campos
Asesor: Mg. Ing. Santiago Salomón Aliaga Pinedo

Versión 1.0 · 23 de septiembre de 2026 · Documento de uso del prototipo experimental (Docker Compose, OpenTelemetry, Prometheus, Alertmanager, Loki, Tempo, Grafana)

---

## Cómo usar este manual

Este manual acompaña a la carpeta `prototipo-observabilidad`. Está pensado para tres lecturas distintas:

| Si quieres… | Lee |
|-------------|-----|
| Levantar el sistema y ver algo en 15 minutos | Capítulos 1 y 3, y la práctica 3 del capítulo 16 |
| Entender cada herramienta y qué significa cada pantalla | Capítulos 3 a 8 |
| Saber de dónde vino un error cuando salta una alerta | Capítulo 9 (guía práctica) y 10 (notificador) |
| Ejecutar y leer el experimento de la tesis | Capítulos 11, 22 y 23, más el anexo de población y muestra |
| Preparar la sustentación | Secciones 18.4, 18.5, capítulos 21 y 26 |
| Instalarlo en otra máquina o en Minikube | Capítulos 19 y 20 |

**Convenciones.** Los comandos van en bloques de código y se ejecutan desde la carpeta `prototipo-observabilidad` salvo que se indique otra cosa. Las rutas de archivos van en `tipo máquina`. Debajo de cada captura hay un párrafo en cursiva que empieza con *Qué ves* y explica los elementos de la pantalla. Las direcciones `localhost` corresponden a la máquina donde corre Docker.

**Qué contiene la carpeta** (mapa rápido):

```
prototipo-observabilidad/
├── services/         código de los microservicios (cuentas, transferencias) e instrumentación
├── observability/    configuración de collector, Prometheus, reglas, Alertmanager, Loki, Tempo, Grafana
├── experimento/      inyector, detección, localización A y B, corridas, análisis, sobrecarga
├── notificador/      diagnóstico automático y avisos
├── load/             scripts de carga k6
├── scripts/          levantar, carga, prueba de humo, sobrecarga, capturas, construir este manual
├── k8s/              manifiestos para Minikube
├── docs/             este manual, bitácora, mapeo con la tesis, población y muestra, imágenes
└── resultados/       plan, CSV de corridas, informes, notificaciones
```
# Manual de observabilidad del prototipo: dónde ver, qué tocar y qué significa cada cosa

Prototipo experimental de la tesis *Integración de observabilidad avanzada para el diagnóstico eficiente de fallas en microservicios del sector bancario, Lima 2026* (Universidad Tecnológica del Perú). Versión del manual: 23 de septiembre de 2026. Todas las capturas de este documento se tomaron del prototipo en funcionamiento, con las fallas inyectadas que se indican en cada caso.

---

## 1. Antes de empezar

### 1.1 Qué es este sistema

Es un "banco de juguete" que sirve para estudiar cómo se detecta y se localiza una falla. Tiene dos programas (microservicios) que se hablan entre sí:

- **cuentas**: guarda 1 000 cuentas con su saldo y permite consultar, debitar y acreditar.
- **transferencias**: recibe una orden de transferencia y, para cumplirla, llama tres veces a cuentas (consulta el saldo, debita al origen, acredita al destino).

Alrededor de ellos hay siete herramientas que los observan. Ninguna es un invento del prototipo: son las mismas que usan los bancos y las empresas de tecnología en producción, en su versión de código abierto.

| Herramienta | Para qué sirve, en una frase | Dónde se abre |
|-------------|------------------------------|---------------|
| **Grafana** | La pantalla donde se ve todo: gráficos, logs, trazas y alertas | http://localhost:3000 |
| **Prometheus** | Guarda las **métricas** (números que cambian en el tiempo: solicitudes por segundo, latencia, CPU) y evalúa las reglas de alerta | http://localhost:9090 |
| **Alertmanager** | Recibe las alertas de Prometheus y de Loki, las agrupa y las reparte (al experimento y al notificador) | http://localhost:9093 |
| **Loki** | Guarda los **logs** (las líneas de texto que escriben los programas) | Sin pantalla propia; se consulta desde Grafana |
| **Tempo** | Guarda las **trazas** (el recorrido completo de cada solicitud entre servicios) | Sin pantalla propia; se consulta desde Grafana |
| **OpenTelemetry Collector** | El "cartero": recibe las tres señales de los servicios y las entrega a Prometheus, Loki y Tempo | Sin pantalla; http://localhost:8889/metrics muestra lo que exporta |
| **Notificador** | Cuando salta una alerta, hace el diagnóstico y avisa por correo, Telegram o archivo | http://localhost:8080/salud |

### 1.2 Cómo se conectan

```
   k6 (carga)  ──►  transferencias  ──HTTP──►  cuentas
                          │                        │
                          └── OTLP (métricas, logs, trazas) ──►  otel-collector
                                                                   │      │      │
                                                             Prometheus  Loki  Tempo
                                                                   │      │      ▲
                                             reglas A y B ─────────┘      │      │ span metrics
                                             reglas de logs ──────────────┘      │
                                                                   ▼
                                                             Alertmanager  ──►  notificador ──► correo / Telegram / archivo
                                                                   │
                                                             experimento (t1)
```

Lo importante de este dibujo: **las tres señales salen del mismo programa y viajan juntas**, y todas llevan el mismo identificador de traza (`trace_id`). Eso es lo que permite después ir de un log a su traza y de una traza a sus logs.

### 1.3 Encender y apagar

1. Abre **Docker Desktop** (icono de la ballena). Espera a que diga "Engine running".
2. Abre una terminal y entra a la carpeta del prototipo:
   ```
   cd ~/Desktop/me/Tesis/prototipo-observabilidad
   scripts/levantar.sh 1
   ```
   El `1` significa "con OpenTelemetry". Tarda entre 20 segundos y 2 minutos. Al final imprime las direcciones.
3. Para generar tráfico (sin tráfico no hay nada que ver): en otra terminal, `scripts/carga.sh 30 30m` (30 solicitudes por segundo durante 30 minutos).
4. Para apagar: `docker compose down`. Para apagar y borrar los datos guardados: `docker compose down -v`.

### 1.4 Si algo no responde

| Síntoma | Causa habitual | Qué hacer |
|---------|----------------|-----------|
| `docker: command not found` o error de `docker.sock` | Docker Desktop cerrado | Abrir Docker Desktop y esperar |
| Grafana abre pero los paneles dicen "No data" | No hay tráfico, o el rango de tiempo es viejo | Lanzar `scripts/carga.sh`; arriba a la derecha elegir "Last 15 minutes" |
| Un contenedor aparece como "Exited" | Error de configuración | `docker compose logs <nombre>` y leer la última línea |
| Prometheus no muestra métricas `banco_*` | Los servicios arrancaron con `OTEL_ENABLED=0` | Revisar `.env` y `docker compose up -d --build cuentas transferencias` |

---

## 2. Conceptos que hay que tener claros

### 2.1 Las tres señales

Todo lo que se puede saber de un sistema en producción llega por tres caminos. Piensa en un hospital:

| Señal | Qué es | Ejemplo en el prototipo | Para qué sirve mejor |
|-------|--------|-------------------------|----------------------|
| **Métrica** | Un número medido cada cierto tiempo | "transferencias atiende 30 solicitudes por segundo con p95 de 18 ms" | Ver tendencias y disparar alertas. No dice *por qué* |
| **Log** | Una línea de texto que el programa escribe cuando pasa algo | `error de conexion con cuentas (http://cuentas-inexistente:9): ConnectError` | Saber *qué* pasó exactamente. Pero cada servicio escribe el suyo, sin relación entre sí |
| **Traza** | El recorrido de una sola solicitud por todos los servicios, con el tiempo que tardó cada paso | "POST /transferencias tardó 12 ms: 3,6 ms en GET cuentas, 0,7 ms dentro de cuentas…" | Saber *dónde* se rompió o se demoró. Es la única señal que cruza servicios |

### 2.2 Monitoreo y observabilidad no son lo mismo

- **Monitoreo**: mirar cada señal por separado contra un umbral. "Si la latencia pasa de 500 ms, avisa." Funciona para saber *que* algo va mal.
- **Observabilidad**: poder explicar *por qué* el sistema está como está, uniendo las señales. En este prototipo la unión se hace con el `trace_id`: cada log lleva el identificador de la traza dentro de la cual se escribió, y cada traza permite recuperar sus logs.

En la tesis, **observabilidad avanzada** significa exactamente eso: correlación conjunta de logs, métricas y trazas.

### 2.3 Las dos condiciones del experimento

| Condición | Cómo detecta | Cómo localiza |
|-----------|--------------|---------------|
| **A (independiente)** | Alertas sobre una sola señal cada una: p95, tasa de 5xx, CPU, memoria | Consulta Prometheus, Loki y Tempo por separado y vota; no puede unir por `trace_id` |
| **B (correlacionada)** | Las mismas más alertas sobre señales derivadas: spans con error (de trazas), logs de error (de Loki) | Toma el `trace_id`, abre la traza completa, busca el span que falló y lee sus logs |

Las dos ven la **misma telemetría**; la diferencia es únicamente si pueden unirla o no.

### 2.4 Los cuatro instantes

- **t0**: se inyecta la falla.
- **t1**: se dispara la primera alerta (Alertmanager lo registra en `startsAt`).
- **t2**: el procedimiento dice qué servicio es el responsable.
- **t3**: el procedimiento dice qué tipo de falla es.

De ahí salen los indicadores de la tesis: tiempo de detección (t1 − t0), de localización (t2 − t1), total de diagnóstico (t3 − t0) y precisión (si el servicio señalado es el correcto).

### 2.5 Las cuatro fallas

| Falla | Qué hace | Cómo se ve | Servicio responsable real |
|-------|----------|------------|---------------------------|
| **latencia** | cuentas tarda 1,5 s de más en cada respuesta | sube el p95 de ambos servicios | cuentas |
| **error** | cuentas responde HTTP 500 en la mitad de las solicitudes | sube la tasa de 5xx; logs "falla inyectada: respuesta 500" | cuentas |
| **recursos** | cuentas satura la CPU con 4 hilos | sube la CPU de cuentas; luego timeouts en transferencias | cuentas |
| **dependencia** | transferencias ya no encuentra a cuentas | transferencias responde 503; logs "error de conexion… ConnectError" | cuentas (la dependencia caída) |

Fíjate en que en las cuatro el responsable es `cuentas`, pero en dos de ellas (latencia y dependencia) **el síntoma aparece en `transferencias`**. Esa es la trampa que el análisis en silos no resuelve y el correlacionado sí.

---

## 3. Grafana: la pantalla de todo

### 3.1 Entrar

Abre http://localhost:3000. No pide usuario ni contraseña (acceso anónimo con rol de administrador, solo para el prototipo).

![Pantalla de inicio de Grafana](img/g01_home.png)

*Qué ves:* la página de inicio. A la izquierda, el menú lateral (se despliega con las tres rayas). Las entradas que vas a usar son tres: **Dashboards** (tableros), **Explore** (consultas libres) y **Alerting** (alertas).

### 3.2 Los tableros

Menú → **Dashboards**. Aparece la lista.

![Lista de tableros](img/g02_dashboards.png)

*Qué ves:* el tablero "Prototipo: observabilidad avanzada (tesis)", etiquetado `tesis`. Se crea solo cada vez que se levanta la pila porque está provisionado desde un archivo (`observability/grafana/provisioning/dashboards/prototipo.json`). Si lo editas desde la pantalla, los cambios se pierden al reiniciar; para cambios permanentes edita el JSON.

### 3.3 El tablero, panel por panel

Haz clic en el tablero. Arriba a la derecha están los dos controles que vas a tocar siempre:

- **Rango de tiempo** ("Last 15 minutes"): qué ventana se muestra. Si no ves nada, casi siempre es porque el rango es viejo o muy grande.
- **Refresh** ("5s"): cada cuánto se actualiza solo.

![Tablero completo en estado normal](img/g03_tablero_normal.png)

*Qué ves, fila por fila:*

**Fila 1: "Señales por servicio (condición A)"**

| Panel | Qué mide | Cómo se lee | Cuándo preocuparse |
|-------|----------|-------------|--------------------|
| Tráfico: solicitudes por segundo | Cuántas peticiones HTTP atiende cada servicio por segundo | Dos líneas: verde `cuentas`, amarilla `transferencias`. Cuentas siempre va más alto porque cada transferencia genera tres llamadas a cuentas | Si cae a cero de golpe, el servicio está caído o sin tráfico |
| Latencia p95 | El tiempo que tarda el 95 % de las respuestas más rápidas (es decir, solo el 5 % tarda más) | En milisegundos. La línea roja horizontal es el umbral de alerta (500 ms) | Cuando cruza la línea roja durante 10 s salta `LatenciaAlta` |
| Errores HTTP 5xx | Porcentaje de respuestas con código 500 a 599 | Umbral rojo en 5 % | Cualquier subida sostenida |
| CPU del proceso | Uso de CPU del proceso de cada servicio | Umbral rojo en 80 % | La falla "recursos" lo lleva por encima |
| Memoria del proceso | Memoria RSS en MB | Umbral rojo en 350 MB | Fugas de memoria |
| Spans con error por segundo | Cuántos spans (pasos de una traza) terminaron en error, por servicio | Esta métrica **no la escribe el programa**: la calcula Tempo a partir de las trazas. Es una señal derivada, solo la ve la condición B | Cualquier valor mayor que 0 |

**Fila 2: "Detección: alertas activas"**

Una tabla con las alertas que están **disparadas en este momento**. Cada fila trae `alertname`, `condicion` (A o B), `senal` (métricas, logs o trazas), `tipo_sugerido` y el servicio. Cuando no hay ninguna falla dice "No data", y es correcto.

**Fila 3: "Correlación (condición B)"**

- **Logs de error**: las líneas con nivel ERROR de los dos servicios, las más recientes arriba. Cada línea se puede desplegar (clic en `>`) para ver sus campos; entre ellos `trace_id`, que es un enlace a la traza.
- **Trazas con error**: la lista de trazas que Tempo encontró con `{ status = error }`: identificador, hora de inicio, servicio raíz, nombre y duración. Clic en el identificador abre la traza.
- **Grafo de servicios**: el mapa `user → transferencias → cuentas`, con el tiempo medio de respuesta y las solicitudes por segundo en cada nodo. El borde se pinta de rojo en proporción a las llamadas fallidas.

### 3.4 Explore: hacer tus propias consultas

Menú → **Explore**. Es la herramienta más útil para investigar.

![Explore vacío](img/g04_explore_vacio.png)

*Qué ves y qué tocar:*

1. **Selector de fuente de datos** (arriba a la izquierda): elige Prometheus, Loki o Tempo. Cambia la forma del editor según la fuente.
2. **Editor de consulta**: escribe la consulta en el lenguaje de esa fuente (PromQL, LogQL o TraceQL; los tres se explican en sus capítulos).
3. **Rango de tiempo** (arriba a la derecha) y el botón azul **Run query** (o Mayús+Enter).
4. **Split**: divide la pantalla en dos para comparar, por ejemplo, métricas a la izquierda y logs a la derecha.

**Ejemplo con Prometheus.** Fuente: Prometheus; consulta:

```
sum by (service_name) (rate(banco_http_solicitudes_total[1m]))
```

![Explore con Prometheus](img/g05_explore_prom.png)

*Qué ves:* la misma gráfica del panel de tráfico. Abajo, en modo tabla, cada serie con su valor. La consulta significa: "toma el contador de solicitudes, calcula cuántas por segundo hubo en el último minuto y súmalas por servicio".

**Ejemplo de percentil.** Consulta:

```
histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[1m])))
```

![Explore con percentil 95](img/g06_explore_prom_p95.png)

*Qué ves:* el p95 en milisegundos por servicio. `le` son los "cubos" del histograma (menor o igual que 5 ms, 10 ms, 25 ms…); `histogram_quantile` interpola el valor del percentil a partir de ellos.

**Ejemplo con Loki.** Fuente: Loki; consulta `{service_name="transferencias"}`.

![Explore con Loki](img/g07_explore_loki_todo.png)

*Qué ves:* arriba, un histograma de cuántos logs por segundo; abajo, las líneas. Colores en el borde izquierdo: rojo = ERROR, verde = INFO. Clic en una línea la despliega y muestra sus **campos**: `service_name`, `severity_text`, `trace_id`, `span_id`. Al lado de `trace_id` hay un botón que abre la traza en Tempo.

**Ejemplo con Tempo.** Fuente: Tempo; pestaña **TraceQL**; consulta `{ resource.service.name = "transferencias" }`.

![Búsqueda de trazas en Tempo](img/g08_explore_tempo_search.png)

*Qué ves:* la tabla de trazas que cumplen la condición. Cada fila: identificador, hora, servicio raíz, operación, duración. Clic en el identificador abre la traza en el panel derecho.

**Grafo de servicios.** Fuente: Tempo; pestaña **Service Graph**.

![Grafo de servicios](img/g09_service_graph.png)

*Qué ves:* los nodos y las flechas de llamada. El número de arriba es el tiempo medio de respuesta y el de abajo las solicitudes por segundo. El anillo del nodo se rellena de rojo en proporción a las llamadas fallidas.

### 3.5 La página de alertas de Grafana

Menú → **Alerting** → **Alert rules**.

![Alertas en Grafana](img/g10_alerting.png)

*Qué ves:* Grafana lista las reglas que viven en Prometheus y en Loki ("Data source-managed"), agrupadas por grupo (`condicion_A`, `condicion_B`, `condicion_B_logs`), con su estado: Normal, Pending o Firing. No hace falta crear reglas aquí; las reglas están en archivos para que sean versionables y "congeladas" antes del experimento.

### 3.6 De un log a la traza y de la traza a los logs

Este es el movimiento central de la observabilidad, y conviene practicarlo:

1. En Explore con Loki, busca errores: `{service_name=~".+"} | severity_text=~"ERROR|Error"`.
2. Despliega una línea. Junto al campo `trace_id` pulsa el icono de "ver traza".
3. Se abre la traza en Tempo (panel derecho). En el diagrama, los spans con un círculo rojo son los que fallaron.
4. Sobre cualquier span, pulsa el icono de "logs" (a la derecha del nombre): vuelve a Loki con el filtro `trace_id="…"` y muestra **solo** las líneas de esa solicitud, de los dos servicios.

Con eso, en cuatro clics, pasas de "hay errores" a "esta solicitud falló en este servicio por esta razón".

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

---

## 9. Guía práctica: saltó una alerta, ¿de dónde viene?

Este capítulo es el que hay que tener a mano. Cuatro casos reales, con el mismo orden de pasos.

### 9.0 El orden de pasos, siempre el mismo

1. **Tablero** (Grafana): mira la tabla de alertas activas. Anota `alertname`, `condicion` y `senal`. Mira qué panel está fuera de umbral.
2. **Logs de error** (mismo tablero, fila 3): lee el primer mensaje de error. Casi siempre dice literalmente qué pasó.
3. **Traza**: desde el log, clic en el `trace_id`. Busca el span en rojo más profundo. Ese servicio es el responsable.
4. **Confirma con los recursos**: si no hay rojo pero hay lentitud, mira CPU y memoria del servicio señalado.
5. **Lee el diagnóstico del notificador** en `resultados/notificaciones.log` (o en tu correo) y compáralo con lo que dedujiste.
6. **Actúa**: en el prototipo, `curl -X DELETE localhost:800X/falla`; en un sistema real, reiniciar, escalar o corregir el servicio señalado.

### 9.1 Caso "error": cuentas devuelve 500

![Tablero durante la falla de error](img/g11_tablero_error.png)

*Qué ves:* el panel de errores 5xx sube para los dos servicios; el de spans con error sube para transferencias; la tabla de alertas muestra `ErroresHTTP_A`, `ErroresHTTP_B`, `SpansConError_B`, `LogsError_B` y `LlamadasFallidas_B`; en logs, líneas "falla inyectada: respuesta 500 forzada" (cuentas) y "cuentas respondio 500" (transferencias).

*Cómo se llega al origen:* el log de transferencias ya nombra a cuentas. La traza lo confirma: el span rojo más profundo es `cuentas GET /cuentas/{id_cuenta}` con `http.status_code = 500`.

*Diagnóstico del notificador:* "Servicio responsable: cuentas. Tipo de falla: error."

### 9.2 Caso "dependencia": transferencias no encuentra a cuentas

![Tablero durante la caída de dependencia](img/g17_tablero_dependencia.png)

*Qué ves:* errores 5xx al 100 % **solo en transferencias**; cuentas se ve perfectamente sano (porque nadie le llega). Alertas `LogsConexion_B` y `LogsError_B` primero, `ErroresHTTP_A` unos segundos después. Logs: `error de conexion con cuentas (http://cuentas-inexistente:9): ConnectError`.

![Logs de la caída de dependencia](img/g19_logs_dependencia.png)

*Cómo se llega al origen:* aquí está la diferencia entre las dos condiciones. Mirando solo métricas, el único servicio con problemas es transferencias, y ahí apunta el análisis en silos (en la corrida de prueba, la condición A señaló `transferencias`). La traza muestra un span cliente en rojo hacia `cuentas-inexistente:9` **sin span servidor de cuentas**: la llamada nunca llegó. Conclusión: el responsable es cuentas (está caído o inalcanzable) y el tipo es dependencia. La condición B lo dijo bien.

### 9.3 Caso "latencia": cuentas responde 1,5 s tarde

![Tablero durante la falla de latencia](img/g21_tablero_latencia.png)

*Qué ves:* el p95 se dispara en los dos servicios (transferencias hereda la espera). Sin errores, sin logs de error. Alertas `LatenciaAlta_A`, `LatenciaAlta_B` y `LatenciaSpans_B`.

*Cómo se llega al origen:* no hay logs de error y las métricas culpan a los dos. Hay que abrir una traza lenta (`{ duration > 1s }`): el span de cuentas ocupa casi toda la barra. En la corrida de prueba, A señaló transferencias (mayor p95 absoluto) y B señaló cuentas (mayor tiempo propio).

### 9.4 Caso "recursos": cuentas satura la CPU

![Tablero durante la falla de recursos](img/g23_tablero_recursos.png)

*Qué ves:* la CPU de cuentas cruza el 80 %; con el tiempo aparecen timeouts en transferencias y algo de latencia. Alertas `CpuAlta_A` y `CpuAlta_B`.

![CPU en Prometheus](img/g24_cpu_prom.png)

*Cómo se llega al origen:* aquí la métrica de recursos es directa y las dos condiciones aciertan. La trampa está en el **tipo**: los timeouts que provoca la saturación generan logs "error de conexion… ReadTimeout" que parecen una caída de dependencia. Por eso el clasificador mira primero CPU y memoria, y solo llama "dependencia" a los errores de conexión reales (`ConnectError`, host inexistente), nunca a un timeout.

### 9.5 Resumen de pistas

| Si ves… | Probablemente es… | Confírmalo en… |
|---------|-------------------|----------------|
| 5xx en los dos servicios y logs "respondio 500" | error en el servicio llamado | span rojo más profundo en la traza |
| 5xx solo en el que llama, logs "ConnectError" | dependencia caída | span cliente rojo sin hijo |
| p95 alto sin errores | latencia en el servicio con mayor tiempo propio | barra más larga en la traza |
| CPU o memoria sobre el umbral | recursos | panel de CPU/memoria del servicio |
| Timeouts con CPU alta | recursos, no dependencia | CPU primero, mensaje después |

---

## 10. El notificador: que el aviso te llegue

### 10.1 Cómo funciona

1. Prometheus o Loki disparan una alerta con `condicion="B"`.
2. Alertmanager la envía por webhook a `http://notificador:8080/alerta`.
3. El notificador ejecuta el **mismo procedimiento B del experimento** (`localizador.procedimiento_B`) sobre los últimos dos minutos de telemetría.
4. Arma el mensaje y lo entrega por tres canales: siempre al archivo `resultados/notificaciones.log`; por correo si hay SMTP configurado; por Telegram si hay bot configurado. Evita repetir el mismo diagnóstico en menos de dos minutos.

Mensaje real generado durante las pruebas:

```
DIAGNÓSTICO AUTOMÁTICO  2026-09-23 23:15:01
Alerta que lo disparó: LogsConexion_B (señal: logs)
Servicio responsable: cuentas   (ranking: cuentas > transferencias)
Tipo de falla: dependencia
trace_id: be5d4c4598c369c5408e85754838d18e
Evidencia: {"codigo": null, "latencia_ms": 9.47, "cpu": 0.6, "mem": 90.6, "conexion": true}
Ver tablero: http://localhost:3000/d/prototipo-observabilidad
Ver traza: http://localhost:3000/explore?...  (enlace directo a la traza)
```

### 10.2 Configurar el correo con Gmail, paso a paso

Gmail no acepta la contraseña normal desde programas. Hay que crear una **contraseña de aplicación**:

1. Entra a https://myaccount.google.com → **Seguridad**.
2. Activa la **verificación en dos pasos** si no está activa.
3. Busca **Contraseñas de aplicaciones** (o entra a https://myaccount.google.com/apppasswords). Escribe un nombre ("prototipo") y pulsa Crear. Copia las 16 letras.
4. En la carpeta del prototipo, edita `.env`:
   ```
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=tu-correo@gmail.com
   SMTP_PASS=las16letras
   CORREO_DESTINO=tu-correo@gmail.com
   ```
5. `docker compose up -d notificador`.
6. Comprueba: `curl localhost:8080/salud` debe decir `"correo": true`.
7. Provoca una falla: `curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}'` con tráfico activo. En menos de un minuto llega el correo. Limpia con `curl -X DELETE localhost:8001/falla`.

Si no llega: `docker compose logs notificador` muestra la razón (contraseña, puerto bloqueado por la red del banco, etc.).

### 10.3 Configurar Telegram

1. En Telegram, habla con **@BotFather**, `/newbot`, sigue las preguntas y copia el **token**.
2. Habla con **@userinfobot** para obtener tu **chat id** (un número).
3. Escríbele cualquier cosa a tu bot nuevo (si no, no puede enviarte mensajes).
4. En `.env`: `TELEGRAM_TOKEN=…` y `TELEGRAM_CHAT_ID=…`, luego `docker compose up -d notificador`.

---

## 11. Ejecutar el experimento de la tesis

### 11.1 Una corrida, paso a paso, y dónde mirar mientras corre

```
cd experimento
python3 plan_experimental.py --repeticiones 15 --semilla 2026      # genera resultados/plan.csv
python3 corrida.py --plan ../resultados/plan.csv --salida ../resultados/resultados.csv
```

Mientras corre, la terminal imprime por corrida: `t0`, la falla, y al final `TD_A`, `TD_B`, los rankings y los tipos. En Grafana se ve la falla aparecer y desaparecer cada 4 o 5 minutos. **No toques nada** durante una corrida válida: ni fallas manuales, ni silencios, ni reinicios.

### 11.2 Leer el CSV

Cada fila es una corrida. Columnas clave:

| Columna | Significado |
|---------|-------------|
| `t0` | época Unix de la inyección |
| `t1_A`, `t1_B` | `startsAt` de la primera alerta de cada condición (vacío si no detectó en 180 s) |
| `t2_A`, `t2_B` | cuándo cada procedimiento emitió el servicio |
| `t3_A`, `t3_B` | cuándo emitió el tipo de falla |
| `ranking_A`, `ranking_B` | servicios en orden de sospecha, separados por `\|` |
| `acierto_A`, `acierto_B` | 1 si el primero del ranking es el responsable real |
| `tipo_A`, `tipo_B`, `acierto_tipo_*` | tipo clasificado y si coincide con el inyectado |
| `evidencia_*` | JSON con lo que vio cada procedimiento |

### 11.3 El informe

```
python3 analisis.py --entrada ../resultados/resultados.csv --salida ../resultados/informe_analisis.md
```

Produce: descriptivos por indicador y condición; contrastes por hipótesis (prueba, p, tamaño del efecto, reducción relativa con intervalo del 95 %); McNemar para la precisión; A@1 y A@3; análisis por tipo de falla con corrección de Holm. La sección "Lectura" del informe dice cómo decidir cada hipótesis.

Resultado de la corrida de prueba de 4 fallas (solo ilustrativo, n = 1 por tipo):

| Indicador | A | B |
|-----------|---|---|
| Tiempo de detección medio | 21,2 s | 19,8 s |
| Precisión de localización | 25 % | 100 % |
| A@1 / A@3 | 25 / 50 % | 100 / 100 % |

### 11.4 La sobrecarga

```
for n in 1 2 3 4 5 6 7 8 9 10; do scripts/sobrecarga.sh C0 $n; scripts/sobrecarga.sh C1 $n; done
python3 experimento/sobrecarga.py --carpeta resultados/sobrecarga
```

Cada llamada levanta los servicios con o sin OpenTelemetry, muestrea CPU y memoria con `docker stats` y corre k6 12 minutos. El script final compara C0 y C1 con Welch o Mann-Whitney y decide la no inferioridad frente al umbral de H4.

---

## 12. Problemas frecuentes

| Problema | Causa | Solución |
|----------|-------|----------|
| El tablero muestra "No data" en todo | Sin tráfico o rango de tiempo incorrecto | `scripts/carga.sh`; rango "Last 15 minutes" |
| Alertas nunca pasan de Pending | La condición se cumple a ratos, menos de 10 s seguidos | Es correcto: el `for` filtra picos; aumenta la proporción de la falla o baja `for` solo para pruebas |
| Los logs no tienen `trace_id` | El log se escribe fuera de un span (por ejemplo, al arrancar) | Normal para logs de arranque; en solicitudes debe estar |
| Tempo no muestra spans de cuentas | La propagación no funciona: `HTTPXClientInstrumentor` no instrumentado | Revisar `instrumentar_app` al final de `app.py` |
| `LatenciaAlta` siempre disparada | Histograma en segundos con cubos en ms (error corregido el 23/09) | Métrica `banco_http_duracion_ms` |
| El experimento no detecta nada (`TD=None`) | Alertmanager sin alertas, o parser de fecha | Ver `curl localhost:9093/api/v2/alerts`; el parser está corregido |
| `docker compose up` falla por una imagen inexistente | Etiqueta retirada del registro | `docker manifest inspect imagen:tag` y ajustar `docker-compose.yml` |
| El notificador no envía correo | SMTP mal configurado o red que bloquea el 587 | `docker compose logs notificador` |
| Grafana pide contraseña | Se desactivó el acceso anónimo | admin / admin, o restaurar `GF_AUTH_ANONYMOUS_ENABLED` en compose |

---

## 13. Glosario

- **Alerta**: regla que se evalúa periódicamente y cambia a "firing" cuando su condición se cumple durante el tiempo `for`.
- **A@k**: porcentaje de corridas en las que el servicio correcto está entre los k primeros del ranking.
- **Collector**: proceso que recibe telemetría OTLP y la reenvía a los almacenes.
- **Condición A / B**: análisis independiente / correlacionado de las señales (variable independiente de la tesis).
- **Contador, gauge, histograma**: tipos de métrica: solo sube / sube y baja / distribución en cubos.
- **Correlación**: unir señales distintas de la misma solicitud, aquí por `trace_id`.
- **Firing / Pending / Inactive**: estados de una alerta.
- **LogQL / PromQL / TraceQL**: lenguajes de consulta de Loki, Prometheus y Tempo.
- **Metrics-generator**: componente de Tempo que crea métricas a partir de trazas.
- **OTLP**: protocolo de OpenTelemetry para enviar señales.
- **p95**: valor que deja por debajo al 95 % de las observaciones.
- **Rate**: tasa por segundo de un contador en una ventana.
- **Ruler**: componente de Loki (o Prometheus) que evalúa reglas de alerta.
- **Scrape**: acción de Prometheus de ir a leer métricas a un destino.
- **Span**: una operación dentro de una traza, con inicio, fin, servicio y estado.
- **Structured metadata**: campos de un log que Loki guarda sin indexar pero permite filtrar (`trace_id`, `severity_text`).
- **t0, t1, t2, t3**: inyección, detección, localización, diagnóstico.
- **TD, TL, TTD, PL, SO**: tiempo de detección, de localización, total de diagnóstico, precisión de localización, sobrecarga.
- **trace_id**: identificador de 32 hexadecimales que comparten todos los spans y logs de una solicitud.
- **Webhook**: llamada HTTP que un sistema hace a otro cuando ocurre un evento (Alertmanager → notificador).

---

## 14. La pila contenedor por contenedor

Todo corre en Docker con `docker-compose.yml`. Cada bloque de ese archivo es un contenedor. Esta tabla dice qué hace cada uno, cómo se llama, qué puerto expone en tu máquina y cómo mirar sus logs.

| Contenedor | Imagen | Puerto local | Qué hace | Logs |
|------------|--------|--------------|----------|------|
| `cuentas` | construida de `services/cuentas/Dockerfile` | 8001 | Microservicio de cuentas | `docker compose logs -f cuentas` |
| `transferencias` | construida de `services/transferencias/Dockerfile` | 8002 | Microservicio de transferencias | `docker compose logs -f transferencias` |
| `otel-collector` | `otel/opentelemetry-collector-contrib:0.145.0` | 4317 (OTLP gRPC), 4318 (OTLP HTTP), 8889 (métricas para Prometheus) | Recibe y reparte la telemetría | `docker compose logs otel-collector` |
| `prometheus` | `prom/prometheus:v2.55.0` | 9090 | Métricas y reglas | `docker compose logs prometheus` |
| `alertmanager` | `prom/alertmanager:v0.27.0` | 9093 | Reparto de alertas | `docker compose logs alertmanager` |
| `loki` | `grafana/loki:3.3.2` | 3100 | Logs y ruler | `docker compose logs loki` |
| `tempo` | `grafana/tempo:2.6.1` | 3200 | Trazas y metrics-generator | `docker compose logs tempo` |
| `grafana` | `grafana/grafana:11.3.1` | 3000 | Pantalla | `docker compose logs grafana` |
| `notificador` | construida de `notificador/Dockerfile` | 8080 | Diagnóstico y avisos | `docker compose logs -f notificador` |
| `k6` | `grafana/k6:0.55.0` | ninguno | Generador de carga; solo con `--profile carga` | sale por pantalla |

### 14.1 Comandos que vas a usar

```
docker compose ps                         # quién está corriendo y desde cuándo
docker compose logs --tail 50 loki        # últimas 50 líneas de un contenedor
docker compose restart prometheus         # recargar tras cambiar reglas
docker compose up -d --build cuentas      # reconstruir un servicio tras cambiar su código
docker compose exec cuentas sh            # entrar dentro del contenedor
docker stats                              # CPU y memoria de todos en vivo (lo usa la medición de sobrecarga)
docker compose down                       # apagar todo
docker compose down -v                    # apagar y borrar los datos de Loki y Tempo
```

### 14.2 Dónde vive cada configuración

| Quiero cambiar… | Archivo | Después ejecuto |
|-----------------|---------|-----------------|
| Una regla de alerta de métricas | `observability/prometheus/rules/condicion_A.yml` o `_B.yml` | `docker compose restart prometheus` |
| Una regla de alerta de logs | `observability/loki/rules/fake/condicion_B_logs.yaml` | `docker compose restart loki` |
| Cada cuánto se leen las métricas | `observability/prometheus/prometheus.yml` (`scrape_interval`) | `docker compose restart prometheus` |
| A quién se envían las alertas | `observability/alertmanager/alertmanager.yml` | `docker compose restart alertmanager` |
| El tablero | `observability/grafana/provisioning/dashboards/prototipo.json` | `docker compose restart grafana` |
| El código de un servicio | `services/cuentas/app.py`, `services/transferencias/app.py` | `docker compose up -d --build cuentas transferencias` |
| Umbrales del experimento | `experimento/config.py` | nada; se lee al ejecutar |
| Correo o Telegram del notificador | `.env` | `docker compose up -d notificador` |
| Con o sin OpenTelemetry | `.env` (`OTEL_ENABLED`) | `docker compose up -d --build cuentas transferencias` |

### 14.3 Límites de recursos

Los dos microservicios tienen un tope de 1 CPU y 512 MB (`deploy.resources.limits` en el compose). Es a propósito: con un tope, la falla de recursos satura de verdad y la memoria tiene un techo contra el que comparar. Si tu máquina tiene poca memoria, el resto de contenedores (sobre todo Prometheus y Tempo) pueden necesitar 2 GB entre todos.

---

## 15. Recorrido por el código

No hace falta leer todo el código para usar el prototipo, pero sí conviene saber qué hace cada archivo para poder defenderlo. Los archivos completos están en los anexos; aquí va la explicación.

### 15.1 `services/common/telemetria.py`: la instrumentación

- `configurar(nombre_servicio)`: si `OTEL_ENABLED` es `0`, solo configura `logging` normal y devuelve `None`. Si es `1`, crea los tres proveedores (trazas, métricas, logs) apuntando al collector y devuelve un `meter` para crear métricas.
- `instrumentar_app(app)`: activa la instrumentación automática de FastAPI y httpx. **Se llama al final de `app.py`** para que el middleware de OpenTelemetry quede por fuera del middleware de fallas; así los logs que se escriben dentro del middleware llevan `trace_id`.
- Clase `Metricas`: crea las cuatro métricas con nombres estables y el método `registrar(ruta, codigo, segundos)` que llama el middleware en cada solicitud. La duración se registra en **milisegundos** porque los cubos por defecto del histograma de OpenTelemetry (0, 5, 10, 25, 50, 75, 100, 250, 500, 750, 1000, 2500, 5000, 7500, 10000) están pensados para esa unidad.

### 15.2 `services/common/fallas.py`: las fallas

Un diccionario global `ESTADO` guarda la falla activa. `activar(tipo, parametros)` la enciende: para `recursos` lanza hilos que consumen CPU o reserva memoria; `limpiar()` la apaga. `aplicar_en_solicitud()` la ejecuta en cada petición: duerme si es latencia, devuelve 500 con la probabilidad indicada si es error. `dependencia_rota()` solo lo consulta transferencias para decidir a qué host llamar.

### 15.3 `services/cuentas/app.py` y `services/transferencias/app.py`

Los dos comparten la estructura: un middleware que mide la duración y aplica la falla, endpoints de negocio, endpoints `/falla`, y al final `instrumentar_app(app)`. Transferencias llama a cuentas con `httpx.AsyncClient`; la instrumentación de httpx añade el encabezado `traceparent` a cada llamada, y así la traza continúa en cuentas. Cada `log.error(...)` que ves en el código es exactamente el mensaje que después aparece en Loki.

### 15.4 `experimento/config.py`

Las direcciones (desde el host son `localhost:puerto`; el notificador, que corre dentro de Docker, las recibe por variables de entorno con los nombres de los contenedores), la tabla `FALLAS` (dónde se inyecta cada una y quién es el responsable esperado), el umbral de latencia y los tiempos de espera.

### 15.5 `experimento/inyector.py` y `deteccion.py`

`activar(tipo)` hace el `POST /falla` y devuelve `time.time()`: ese es t0. `deteccion.primera_alerta(condicion, t0)` consulta Alertmanager y devuelve la alerta con el `startsAt` más temprano posterior a t0 para esa condición: ese es t1. La función `_epoch` traduce la fecha RFC 3339 que devuelve Alertmanager (con `Z` y hasta nueve decimales) a época Unix, porque Python 3.9 no la acepta directamente.

### 15.6 `experimento/localizador.py`: el corazón

- Funciones de consulta: `prom(consulta)`, `loki(consulta, desde, hasta)`, `tempo_buscar(traceql, …)`, `tempo_traza(trace_id)`. Esta última convierte el JSON de Tempo en una lista de spans con servicio, padre, duración, estado, atributos y profundidad.
- `clasificar(evidencia)`: las reglas de tipo de falla, en orden de especificidad: recursos → dependencia → error → latencia. Es la misma para las dos condiciones; lo único que cambia es la evidencia que cada procedimiento le entrega.
- `procedimiento_A(t0)`: métricas (¿qué servicio tiene mayor p95, tasa de 5xx, CPU o memoria fuera de umbral? 3 votos), logs (servicio del primer log de error, 2 votos), trazas (servicio raíz de la primera traza con error, 1 voto). Suma votos y ordena. Nunca une por `trace_id`.
- `procedimiento_B(t0)`: busca un `trace_id` (en los metadatos del primer log de error o con TraceQL), baja la traza completa, elige el span en error más profundo (o el de mayor tiempo propio si no hay error), y si es un span cliente hacia otro servicio que no tiene spans en la traza, el responsable es ese destino y la falla es de dependencia. Luego trae los logs de ese `trace_id` y clasifica.

Los dos devuelven `ranking`, `t2`, `t3`, `tipo` y `evidencia`.

### 15.7 `experimento/corrida.py`

Por cada fila del plan: limpia fallas, espera a que no haya alertas activas y a la línea base, inyecta (t0), lanza dos hilos, uno por condición, que esperan su detección y ejecutan su procedimiento, retira la falla y escribe la fila del CSV. Si un procedimiento lanza una excepción, la corrida guarda igual la detección y anota `error_procedimiento`.

### 15.8 `experimento/analisis.py` y `sobrecarga.py`

`analisis.py` calcula los indicadores y aplica el plan estadístico de la tesis (sección 4 del análisis metodológico): Shapiro-Wilk sobre las diferencias, t pareada o Wilcoxon, `d_z` o δ de Cliff, reducción relativa con intervalo bootstrap, McNemar para la precisión, Holm por tipo de falla. `sobrecarga.py` compara C0 y C1 con Welch o Mann-Whitney y decide la no inferioridad frente al umbral de H4.

### 15.9 `notificador/app.py`

Un servidor FastAPI con dos rutas: `POST /alerta` (recibe el webhook de Alertmanager, lanza `diagnosticar` en un hilo) y `GET /salud`. `diagnosticar` ejecuta `procedimiento_B` sobre los últimos dos minutos, arma el texto y lo entrega por archivo, correo y Telegram. Reutiliza el mismo `localizador.py` del experimento, copiado en la imagen al construirla, para que el diagnóstico del aviso sea idéntico al del experimento.

---

## 16. Prácticas guiadas

Cada práctica tiene un objetivo, los pasos y el resultado que debes ver. Hazlas en orden la primera vez; después sirven como repaso. Antes de empezar: pila levantada y `scripts/carga.sh 30 30m` corriendo en otra terminal.

### Práctica 1. Reconocer el tráfico normal

1. Grafana → tablero. Rango "Last 15 minutes".
2. Observa el panel de tráfico: cuentas debe ir aproximadamente al triple que transferencias (tres llamadas por transferencia).
3. Observa el p95: valores de 5 a 30 ms.

*Resultado esperado:* dos líneas estables, tabla de alertas en "No data".

### Práctica 2. Leer una métrica en Prometheus

1. Prometheus → Graph. Escribe `banco_http_solicitudes_total` y Execute, pestaña Table.
2. Cuenta cuántas series hay y qué etiquetas tienen (`service_name`, `ruta`, `codigo`).
3. Cambia a `rate(banco_http_solicitudes_total[1m])` y luego a `sum by (service_name) (rate(banco_http_solicitudes_total[1m]))`. Mira cómo el número de series baja de muchas a dos.

*Resultado esperado:* entender que `rate` convierte un contador en velocidad y `sum by` agrupa.

### Práctica 3. Provocar un error y verlo llegar

1. Terminal: `curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}'`.
2. Cronometra. Mira Prometheus → Alerts: `ErroresHTTP_A` pasa a Pending (amarillo) y en 10 s a Firing (rojo).
3. Alertmanager: aparece el grupo `ErroresHTTP_A / condicion=A` y, poco después, los de B.
4. Grafana → tablero: la tabla de alertas se llena; el panel de 5xx sube.
5. Limpia: `curl -X DELETE localhost:8001/falla`. Observa cuánto tarda en volver todo a verde.

*Resultado esperado:* entre 15 y 25 segundos desde el curl hasta Firing. Esa cifra es el "tiempo de detección" de la tesis.

### Práctica 4. Del síntoma al culpable con logs

1. Con la falla de error activa, Grafana → Explore → Loki: `{service_name=~".+"} | severity_text=~"ERROR|Error"`.
2. Encuentra dos líneas seguidas: una de cuentas ("falla inyectada: respuesta 500") y una de transferencias ("cuentas respondio 500").
3. Despliega la de transferencias y copia su `trace_id`.
4. Cambia la consulta a `{service_name=~".+"} | trace_id="<lo copiado>"`.

*Resultado esperado:* solo las líneas de esa solicitud, de los dos servicios. Has correlacionado logs.

### Práctica 5. Del log a la traza

1. En la línea anterior, pulsa el icono junto a `trace_id` ("ver traza").
2. En el diagrama, identifica el span en rojo más profundo. ¿De qué servicio es?
3. Haz clic en ese span y lee `http.status_code`.

*Resultado esperado:* el span más profundo en rojo es de cuentas con código 500. Ese es el responsable, aunque la alerta también se disparó en transferencias.

### Práctica 6. La dependencia caída y por qué engaña

1. Limpia la falla anterior. Inyecta `{"tipo":"dependencia","parametros":{}}` en el puerto **8002**.
2. Mira el tablero: ¿qué servicio muestra errores? Solo transferencias. ¿Cuál está "sano"? cuentas.
3. Abre una traza con error. Cuenta los spans: no hay ninguno de cuentas. Mira la URL del span cliente en rojo.
4. Lee `resultados/notificaciones.log` (última entrada).

*Resultado esperado:* las métricas apuntan a transferencias; la traza y el notificador apuntan a cuentas con tipo "dependencia". Esta práctica es la demostración central de la tesis.

### Práctica 7. Latencia sin errores

1. Limpia. Inyecta `{"tipo":"latencia","parametros":{"ms":1500}}` en el 8001.
2. Explore → Tempo → TraceQL: `{ duration > 1s }`. Abre una traza.
3. Compara la duración total con la barra del span de cuentas.

*Resultado esperado:* el span de cuentas ocupa casi toda la traza; no hay rojo; alertas `LatenciaAlta_*` y `LatenciaSpans_B`.

### Práctica 8. Recursos

1. Limpia. Inyecta `{"tipo":"recursos","parametros":{"modo":"cpu","hilos":4}}` en el 8001.
2. Tablero: panel de CPU de cuentas por encima del 80 %. Espera un minuto: aparecen timeouts en transferencias.
3. Explore → Loki: `{service_name="transferencias"} |= "Timeout"`.

*Resultado esperado:* alertas `CpuAlta_*`; el notificador clasifica "recursos" (no "dependencia") gracias a la regla de prioridad del clasificador.

### Práctica 9. Crear tu propia alerta

Objetivo: alertar cuando transferencias atienda menos de 5 solicitudes por segundo (tráfico caído).

1. Prueba la expresión en Prometheus: `sum by (service_name) (rate(banco_http_solicitudes_total{service_name="transferencias"}[1m])) < 5`.
2. Agrega al final de `condicion_A.yml`:
   ```yaml
   - alert: TraficoCaido_A
     expr: sum by (service_name) (rate(banco_http_solicitudes_total{service_name="transferencias"}[1m])) < 5
     for: 30s
     labels: {condicion: A, senal: metricas, tipo_sugerido: dependencia}
     annotations: {resumen: "transferencias por debajo de 5 req/s"}
   ```
3. `docker compose restart prometheus`. Verifica en Status → Rules.
4. Detén la carga (Ctrl+C en la terminal de k6) y espera 30 s.

*Resultado esperado:* la alerta nueva en Firing. Vuelve a lanzar la carga y quítala del archivo si no la quieres en el experimento.

### Práctica 10. Silenciar

1. Con una alerta activa, Alertmanager → Silence en esa alerta. Duración 5 minutos, comentario "prueba".
2. Observa que sigue en la lista pero marcada como silenciada, y que el notificador no vuelve a avisar.
3. Expira el silencio (botón Expire).

### Práctica 11. Convertir logs en una métrica y alertar

1. Explore → Loki: `sum by (service_name) (count_over_time({service_name=~".+"} | severity_text=~"ERROR|Error" [1m]))`.
2. Inyecta la falla de error; mira la gráfica subir.
3. Compárala con la regla `LogsError_B` en `condicion_B_logs.yaml`: es la misma expresión con `[30s]` y `> 2`.

### Práctica 12. Una corrida del experimento de principio a fin

1. `cd experimento && python3 plan_experimental.py --repeticiones 1 --semilla 7 --salida ../resultados/plan_prueba.csv`.
2. `python3 corrida.py --plan ../resultados/plan_prueba.csv --salida ../resultados/mi_prueba.csv`. Mientras corre, mira el tablero: verás las cuatro fallas aparecer y desaparecer.
3. `python3 analisis.py --entrada ../resultados/mi_prueba.csv --salida ../resultados/mi_informe.md` y abre el informe.

*Resultado esperado:* cuatro filas en el CSV con t0…t3 para A y B, y un informe con descriptivos (los contrastes dirán "insuficiente" porque n = 1 por tipo; eso es correcto).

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

---

## 19. Instalar el prototipo desde cero en otra computadora

Para que cualquiera del equipo lo levante en su máquina (Mac o Windows) sin ayuda.

### 19.1 Requisitos

| Necesitas | Dónde | Comprobación |
|-----------|-------|--------------|
| Docker Desktop | https://www.docker.com/products/docker-desktop/ | `docker --version` y `docker compose version` |
| Python 3.9 o superior | Mac: viene con las Command Line Tools (`xcode-select --install`); Windows: https://www.python.org | `python3 --version` |
| Google Chrome | solo para regenerar las capturas del manual | — |
| 8 GB de RAM y 10 GB de disco libres | — | Docker Desktop → Settings → Resources: asignar al menos 4 CPU y 6 GB |

En Windows, Docker Desktop necesita WSL 2 activado; el instalador lo pide. Los scripts `.sh` se ejecutan desde la terminal de WSL (Ubuntu) o desde Git Bash.

### 19.2 Copiar la carpeta

Copia `prototipo-observabilidad` completa (con sus subcarpetas) a la nueva máquina. No hace falta la carpeta `resultados/` ni `docs/img/`. Si se usa Git:

```
git init && git add . && git commit -m "prototipo de observabilidad"
```

### 19.3 Primer arranque

```
cd prototipo-observabilidad
cp .env.example .env
docker compose config -q            # si no imprime nada, el YAML está bien
scripts/levantar.sh 1
```

La primera vez descarga unas 1,5 GB de imágenes y construye las dos de los servicios: entre 3 y 10 minutos según la conexión. Las siguientes veces tarda menos de un minuto.

### 19.4 Verificación

```
scripts/prueba_humo.sh
```

Debe terminar con `PRUEBA DE HUMO: PASA`. Si falla algún punto, la sección 12 de este manual dice qué revisar.

### 19.5 Dependencias del experimento en el host

```
python3 -m pip install --user -r experimento/requirements.txt
```

Instala `requests`, `pandas`, `numpy` y `scipy`. En Windows, si `python3` no existe, usa `py -3`.

### 19.6 Qué NO copiar entre máquinas

- `.env` con contraseñas (cada uno pone las suyas).
- `resultados/` de otra persona: se mezclarían corridas de máquinas distintas. Cada experimento válido se hace en una sola máquina, documentando CPU, memoria y versión de Docker.

---

## 20. Minikube paso a paso (lo que la tesis declara como orquestador)

La tesis menciona Minikube. El prototipo corre primero en Docker Compose porque es más simple de depurar; llevarlo a Minikube es el paso siguiente y no cambia ni el código ni las reglas. Guía mínima:

### 20.1 Instalar

```
brew install minikube helm            # Mac (con Homebrew). En Windows: choco install minikube kubernetes-helm
minikube start --cpus 4 --memory 8192 --driver docker
kubectl get nodes                     # debe listar un nodo Ready
```

### 20.2 Construir las imágenes dentro de Minikube

```
eval $(minikube docker-env)           # apunta docker al daemon de Minikube
docker build -t prototipo/cuentas:latest -f services/cuentas/Dockerfile services
docker build -t prototipo/transferencias:latest -f services/transferencias/Dockerfile services
```

### 20.3 Instalar la pila de observabilidad con Helm

```
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
helm install prom prometheus-community/kube-prometheus-stack
helm install loki grafana/loki --set deploymentMode=SingleBinary --set loki.commonConfig.replication_factor=1
helm install tempo grafana/tempo
helm install otel open-telemetry/opentelemetry-collector --set mode=deployment --set image.repository=otel/opentelemetry-collector-contrib
```

Cada chart acepta un archivo de valores; el contenido de `observability/*.yaml` de este prototipo es la referencia para configurarlos (receptores OTLP, exporters, metrics-generator, ruler).

### 20.4 Desplegar los microservicios

```
kubectl apply -f k8s/microservicios.yaml
kubectl get pods                      # cuentas y transferencias en Running
minikube service transferencias --url # dirección para k6 y para el experimento
```

### 20.5 Reglas y tablero

- Las reglas de `observability/prometheus/rules/*.yml` se convierten en objetos `PrometheusRule` (mismo contenido dentro de `spec.groups`).
- El tablero `prototipo.json` se importa en Grafana desde Dashboards → New → Import.
- En `experimento/config.py` se cambian las URL por las que devuelva `minikube service --url` o un `kubectl port-forward`.

### 20.6 Qué cambia para la tesis

Nada en los indicadores ni en el diseño. Cambian tres cosas que conviene reportar: el orquestador (Kubernetes en lugar de Compose), la forma de medir CPU y memoria (`kubectl top pod` en lugar de `docker stats`) y la posibilidad de inyectar la caída de dependencia matando el pod de cuentas (`kubectl delete pod`), que es más realista que redirigir a un host inexistente.

---

## 21. Cuestionario de comprobación (20 preguntas con respuesta)

Para estudiar antes de la sustentación. Tapa la columna de la derecha y responde.

| # | Pregunta | Respuesta |
|---|----------|-----------|
| 1 | ¿Cuáles son las tres señales de observabilidad? | Métricas, logs y trazas |
| 2 | ¿Qué las une en este prototipo? | El `trace_id`, que viaja en los logs y en los spans de la misma solicitud |
| 3 | ¿Qué diferencia hay entre monitoreo y observabilidad? | Monitoreo: umbrales sobre señales aisladas. Observabilidad: explicar el estado interno correlacionando señales |
| 4 | ¿Qué herramienta guarda cada señal? | Prometheus (métricas), Loki (logs), Tempo (trazas) |
| 5 | ¿Cómo llegan los datos a esas herramientas? | Los servicios envían OTLP al collector y este los reparte; Prometheus además lee del collector cada 5 s |
| 6 | ¿Qué es un span? | Una operación dentro de una traza, con inicio, fin, servicio, nombre y estado |
| 7 | ¿Qué es el p95? | El valor por debajo del cual está el 95 % de las mediciones |
| 8 | ¿Por qué se usa `rate` con los contadores? | Porque el contador solo sube; `rate` da la velocidad por segundo |
| 9 | ¿Qué significa `for: 10s` en una regla? | La condición debe cumplirse 10 s seguidos antes de disparar |
| 10 | ¿Qué son Pending y Firing? | Condición cumplida pero sin llegar al `for` / alerta disparada |
| 11 | ¿Qué hace Alertmanager? | Recibe, agrupa, silencia y reparte las alertas de Prometheus y Loki |
| 12 | ¿Qué es el ruler de Loki? | El componente que evalúa reglas LogQL y produce alertas desde logs |
| 13 | ¿Qué son las span metrics? | Métricas que Tempo calcula a partir de las trazas (llamadas, errores, latencias por servicio) |
| 14 | ¿En qué se diferencian las condiciones A y B? | A analiza cada señal por separado sin unir por `trace_id`; B correlaciona por `trace_id` y usa señales derivadas |
| 15 | ¿Qué son t0, t1, t2 y t3? | Inyección, primera alerta, servicio localizado, tipo de falla clasificado |
| 16 | ¿Quién produce t2 y t3? | Un procedimiento en código, idéntico en cada corrida; nunca una persona |
| 17 | ¿Por qué la falla de dependencia engaña al análisis en silos? | Porque el síntoma (5xx) aparece en quien llama, y el servicio caído no genera ninguna señal |
| 18 | ¿Cómo distingue el clasificador recursos de dependencia? | Mira primero CPU y memoria; solo llama dependencia a errores de conexión reales, no a timeouts |
| 19 | ¿Cómo se mide la sobrecarga de instrumentar? | Misma carga de k6 con y sin OpenTelemetry (C1 vs C0): CPU, memoria, p95 y throughput |
| 20 | ¿Cuál es la resolución mínima de detección y por qué? | 5 s, porque Prometheus lee y evalúa cada 5 s |

---

## 22. Leer resultados reales: la corrida de prueba y el reporte de k6

### 22.1 El CSV de la corrida de prueba (4 fallas, 1 repetición cada una)

Estos son datos reales tomados el 23 de septiembre de 2026 con la pila descrita en este manual. Con una sola repetición por tipo no permiten contrastar hipótesis, pero sí muestran cómo se lee cada fila.

| Corrida | Falla | TD A (s) | TD B (s) | TL A (s) | TL B (s) | Servicio A | Servicio B | Tipo A | Tipo B |
|---|---|---|---|---|---|---|---|---|---|
| 1 | dependencia | 16.9 | 17.6 | 0.3 | 0.6 | transferencias ✗ | cuentas ✓ | dependencia | dependencia |
| 2 | error | 21.6 | 17.3 | 0.7 | 0.9 | transferencias ✗ | cuentas ✓ | error | error |
| 3 | latencia | 22.9 | 24.9 | 0.3 | 0.4 | transferencias ✗ | cuentas ✓ | latencia | latencia |
| 4 | recursos | 23.5 | 19.3 | 0.8 | 0.1 | cuentas ✓ | cuentas ✓ | dependencia | dependencia |

*Cómo leerlo:* TD es el tiempo hasta la primera alerta; TL, desde la alerta hasta que el procedimiento nombró un servicio. En dependencia y latencia la condición A se equivocó de servicio (culpó a transferencias, donde se veía el síntoma) y la B acertó (cuentas). En recursos ambas acertaron el servicio; el tipo se clasificó como "dependencia" en esa corrida, error que motivó la corrección del clasificador descrita en la sección 9.4 (ahora prioriza CPU y memoria). Los tiempos de detección están entre 17 y 25 s, coherentes con evaluación cada 5 s más `for: 10s` más el retardo de exportación.

### 22.2 El informe generado por `analisis.py` sobre ese CSV

Reproducido tal cual lo escribe el script (los contrastes aparecen como "insuficiente" porque hay menos de 3 pares por indicador; con 15 repeticiones por falla se llenan).

#### Informe de análisis (4 corridas, 4 tipos de falla)

Diseño pareado: cada corrida aporta una medición A y una B sobre la misma telemetría.

##### 1. Descriptivos por condición

| Indicador | Condición | n | media | mediana | DE | mín | máx |
|---|---|---|---|---|---|---|---|
| TD (s) | A | 4 | 21.23 | 22.25 | 3.01 | 16.88 | 23.53 |
| TD (s) | B | 4 | 19.76 | 18.43 | 3.53 | 17.29 | 24.91 |
| TL (s) | A | 4 | 0.54 | 0.51 | 0.26 | 0.31 | 0.84 |
| TL (s) | B | 4 | 0.49 | 0.48 | 0.35 | 0.09 | 0.91 |
| TTD (s) | A | 4 | 21.76 | 22.76 | 3.18 | 17.18 | 24.36 |
| TTD (s) | B | 4 | 20.26 | 18.78 | 3.40 | 18.19 | 25.29 |
| PL (%) | A | 4 | 25.0 | | | | |
| A@1 / A@3 (%) | A | 4 | 25.0 / 50.0 | | | | |
| Acierto de tipo de falla (%) | A | 4 | 75.0 | | | | |
| PL (%) | B | 4 | 100.0 | | | | |
| A@1 / A@3 (%) | B | 4 | 100.0 / 100.0 | | | | |
| Acierto de tipo de falla (%) | B | 4 | 75.0 | | | | |

Detecciones no logradas (timeout): A=0, B=0; localizaciones sin evidencia: A=0, B=0.

##### 2. Contrastes de hipótesis (global)

| Hipótesis | Indicador | n pares | Prueba | p | Efecto | Reducción A→B % [IC 95 %] |
|---|---|---|---|---|---|---|
| H1 | TD | 4 | t pareada (unilateral) | 0.2198 | d_z de Cohen = 0.44 | 6.9 [-6.8, 19.0] |
| H2 | TL | 4 | t pareada (unilateral) | 0.4304 | d_z de Cohen = 0.10 | 8.5 [-69.5, 69.6] |
| H3 | TTD | 4 | t pareada (unilateral) | 0.2279 | d_z de Cohen = 0.43 | 6.9 [-7.5, 19.4] |
| H3 | PL | 4 | McNemar exacto (discordantes A→B: 0 vs B→A: 3) | 0.2500 | Δ PL = 75.0 pp | |

##### 3. Análisis estratificado por tipo de falla (corrección de Holm por 4 comparaciones)


###### TD

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

###### TL

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

###### TTD

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

##### 4. Lectura

- H1–H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no incluye 0.
- Reportar siempre el tamaño del efecto y la reducción relativa: es lo que responde "en qué medida".
- La resolución de scrape (5 s) es el límite inferior de TD; diferencias menores no son interpretables.


### 22.3 Leer el resumen de k6

Al terminar, k6 imprime un resumen. Este es el de la carga de fondo usada durante las capturas (30 solicitudes por segundo):

```
              * transferencias: 30.00 iterations/s for 20m0s (maxVUs: 20-200, gracefulStop: 30s)
running (00m01.0s), 000/020 VUs, 30 complete and 0 interrupted iterations
running (00m02.0s), 000/020 VUs, 60 complete and 0 interrupted iterations
running (00m03.0s), 001/020 VUs, 90 complete and 0 interrupted iterations
running (00m04.0s), 000/020 VUs, 120 complete and 0 interrupted iterations
running (00m05.0s), 000/020 VUs, 150 complete and 0 interrupted iterations
running (00m06.0s), 000/020 VUs, 180 complete and 0 interrupted iterations
running (00m07.0s), 001/020 VUs, 210 complete and 0 interrupted iterations
running (00m08.0s), 000/020 VUs, 240 complete and 0 interrupted iterations
running (00m09.0s), 001/020 VUs, 270 complete and 0 interrupted iterations
running (00m10.0s), 000/020 VUs, 300 complete and 0 interrupted iterations
running (00m11.0s), 000/020 VUs, 330 complete and 0 interrupted iterations
running (00m12.0s), 000/020 VUs, 360 complete and 0 interrupted iterations
running (00m13.0s), 000/020 VUs, 390 complete and 0 interrupted iterations
```

*Qué significa cada línea:*

| Línea | Significado | Qué mirar |
|-------|-------------|-----------|
| `checks` | porcentaje de comprobaciones que pasaron (`respuesta recibida`) | debe ser 100 %; si baja, hubo timeouts |
| `http_req_duration` | tiempo de cada solicitud: media, mínimo, mediana, máximo, p90 y p95 | el p95 es el que compara la tesis |
| `http_req_failed` | fracción de solicitudes con error HTTP | con fallas inyectadas sube; en estado normal debe ser 0 % |
| `http_reqs` | total de solicitudes y **tasa por segundo** (throughput) | debe coincidir con la tasa pedida (30 o 50) |
| `iterations` | ejecuciones del script; aquí una por solicitud | ídem |
| `vus` / `vus_max` | usuarios virtuales usados | si llega a `maxVUs`, k6 no pudo sostener la tasa: el sistema está saturado |
| `data_received` / `data_sent` | bytes | informativo |

Para la medición de sobrecarga (H4), `scripts/sobrecarga.sh` guarda este mismo resumen en JSON (`--summary-export`) y `sobrecarga.py` toma de ahí `p(95)` y `rate`.

---

## 23. Estadística para leer el informe sin ser estadístico

El informe de `analisis.py` usa media docena de pruebas. Esta sección explica qué responde cada una y cómo leer su resultado, sin fórmulas.

### 23.1 Por qué "pareado"

Cada corrida produce dos mediciones sobre la misma falla: la de A y la de B. Comparar A contra B corrida por corrida (pareado) elimina la variación entre corridas (una falla más "ruidosa" que otra afecta a las dos por igual). Por eso el informe habla de "n pares" y de "diferencias".

### 23.2 Las pruebas, una por una

| Prueba | Pregunta que responde | Cómo se lee | En el informe |
|--------|-----------------------|-------------|---------------|
| **Shapiro-Wilk** | ¿Las diferencias A − B se distribuyen de forma normal (campana)? | p > 0,05: se asume normal → t pareada. p ≤ 0,05: no → Wilcoxon | Columna "Prueba" dice cuál se usó |
| **t pareada (unilateral)** | ¿La media de A es mayor que la de B? | p < 0,05: sí, con 95 % de confianza | Columna "p" |
| **Wilcoxon de rangos con signo** | Lo mismo, sin suponer normalidad (compara medianas de las diferencias) | Igual lectura de p | Ídem |
| **d_z de Cohen** | ¿Cuán grande es la diferencia, en unidades de desviación? | 0,2 pequeño, 0,5 mediano, 0,8 grande | Columna "Efecto" |
| **δ de Cliff** | Lo mismo para pruebas no paramétricas: probabilidad de que un valor de A supere a uno de B, menos lo contrario | 0,15 pequeño, 0,33 mediano, 0,47 grande; 1 = siempre | Ídem |
| **Reducción relativa con IC 95 % bootstrap** | ¿En qué porcentaje bajó el tiempo de A a B, y entre qué valores está con 95 % de confianza? | Si el intervalo no incluye 0, la mejora es sólida. Es la cifra que responde "en qué medida" | Última columna |
| **McNemar exacto** | Para la precisión (acierto sí/no): ¿B acierta en más corridas que A? | Cuenta las corridas discordantes (A acierta y B no; B acierta y A no) y ve si el desbalance es casual | Fila "PL" |
| **A@1, A@3** | ¿En qué porcentaje de corridas el servicio correcto está primero / entre los tres primeros del ranking? | Comparable con RCAEval y Eadro | Sección 1 del informe |
| **Corrección de Holm** | Al comparar cuatro tipos de falla por separado se hacen cuatro pruebas; alguna puede salir "significativa" por azar. Holm ajusta los p para evitarlo | Usar la columna "p (Holm)", no "p" | Sección 3 del informe |
| **Welch / Mann-Whitney** (sobrecarga) | ¿C0 y C1 difieren? (no pareado: son corridas distintas) | Igual lectura de p | `sobrecarga.py` |
| **No inferioridad** (H4) | ¿La sobrecarga se mantiene por debajo del umbral aceptado? | El límite superior del IC 95 % del Δ % debe quedar por debajo del umbral | `sobrecarga.py`, columna "no inferioridad" |

### 23.3 Cómo decidir cada hipótesis

- **H1, H2, H3 (tiempos):** se aceptan si p < 0,05 en la prueba unilateral **y** el intervalo de la reducción no incluye 0. Si solo una de las dos cosas se cumple, se reporta como evidencia parcial.
- **H3 (precisión):** McNemar con p < 0,05 y Δ PL positivo.
- **H4 (sobrecarga):** "sí" en la columna de no inferioridad para los cuatro indicadores; si uno falla, se reporta como costo del mecanismo y se discute.

### 23.4 Errores de interpretación que conviene evitar

- Un p grande no demuestra que no haya diferencia; solo que no se pudo demostrar con esas corridas. Con n pequeño casi todo sale "no significativo".
- Un p pequeño con efecto minúsculo no es una mejora útil: siempre mirar el tamaño del efecto y la reducción relativa.
- Diferencias de tiempo de detección menores que 5 s están dentro de la resolución de Prometheus y no se interpretan.

---

## 24. Glosario inglés–español de la interfaz

Las pantallas están en inglés. Esta tabla traduce lo que vas a leer.

| En pantalla | Herramienta | Significado |
|-------------|-------------|-------------|
| Dashboards | Grafana | Tableros |
| Explore | Grafana | Consultas libres sobre una fuente de datos |
| Data source | Grafana | Fuente de datos (Prometheus, Loki, Tempo) |
| Panel / View panel | Grafana | Cada gráfico del tablero / verlo en grande |
| Time range / Last 15 minutes | Grafana | Rango de tiempo mostrado |
| Refresh | Grafana | Actualización automática |
| Split | Grafana Explore | Dividir la pantalla en dos consultas |
| Run query | Grafana | Ejecutar la consulta |
| Legend | Grafana | Leyenda (clic para aislar una serie) |
| Threshold | Grafana | Umbral (la línea roja) |
| No data | Grafana | Sin datos en ese rango |
| Alerting → Alert rules | Grafana | Reglas de alerta |
| Data source-managed | Grafana Alerting | Reglas que viven en Prometheus/Loki, no en Grafana |
| Normal / Pending / Firing | Prometheus, Grafana | Inactiva / a punto de disparar / disparada |
| Inactive | Prometheus | Inactiva |
| Graph / Table | Prometheus | Gráfico / tabla de valores instantáneos |
| Execute | Prometheus | Ejecutar |
| Status → Targets | Prometheus | Destinos de scrape |
| Status → Rules | Prometheus | Reglas cargadas |
| Status → Configuration | Prometheus | Configuración en uso |
| TSDB status | Prometheus | Estado de la base de series |
| Scrape / scrape_interval | Prometheus | Lectura periódica / su intervalo |
| Evaluation interval | Prometheus | Cada cuánto se evalúan las reglas |
| Alerts / Silences / Status | Alertmanager | Alertas / silencios / estado |
| Receiver | Alertmanager | Receptor (a quién se envía) |
| Group / group_by / group_wait | Alertmanager | Agrupar / por qué etiquetas / cuánto esperar antes de enviar |
| Matcher | Alertmanager | Condición sobre etiquetas para enrutar o silenciar |
| Expire | Alertmanager | Terminar un silencio |
| Stream / Labels | Loki | Flujo de logs / etiquetas de índice |
| Structured metadata | Loki | Metadatos no indexados (`trace_id`, `severity_text`) |
| Line filter | Loki | Filtro sobre el texto (`\|=`) |
| Ruler | Loki | Evaluador de reglas de alerta |
| Trace / Span | Tempo | Traza / paso de la traza |
| Root service / Root trace name | Tempo | Servicio y operación de entrada |
| Service Graph | Tempo | Grafo de servicios |
| TraceQL | Tempo | Lenguaje de búsqueda de trazas |
| Span metrics / metrics-generator | Tempo | Métricas derivadas de trazas / componente que las calcula |
| Attributes / Events | Tempo | Atributos y eventos (excepciones) de un span |
| Resource | OpenTelemetry | Identidad del servicio (service.name…) |
| Exporter / Receiver / Pipeline | OTel Collector | Exportador / receptor / tubería |
| Sampling | OpenTelemetry | Muestreo (fracción de trazas que se guardan; aquí 100 %) |
| Instrumentation | OpenTelemetry | Instrumentación (código que produce las señales) |
| VUs / iterations / thresholds | k6 | Usuarios virtuales / repeticiones / umbrales de la prueba de carga |
| constant-arrival-rate | k6 | Tasa constante de solicitudes por segundo |
| Summary export | k6 | Guardar el resumen en JSON |

---

## 25. Seguridad y buenas prácticas del entorno

El prototipo prioriza la simplicidad para el experimento; antes de mostrarlo fuera del equipo o de dejarlo encendido en una red compartida, conviene saber qué está abierto.

| Aspecto | Estado en el prototipo | Recomendación fuera del laboratorio |
|---------|------------------------|--------------------------------------|
| Acceso a Grafana | Anónimo con rol Admin | Desactivar `GF_AUTH_ANONYMOUS_ENABLED` y crear usuarios |
| Puertos | Todos publicados en `localhost` (3000, 9090, 9093, 3100, 3200, 8001, 8002, 8080) | Publicar solo Grafana; el resto solo en la red interna de Docker |
| Endpoints `/falla` | Sin autenticación | Existen solo para el experimento; eliminarlos o protegerlos en cualquier despliegue real |
| Credenciales | En `.env`, fuera de Git (`.gitignore`) | Nunca en el compose ni en capturas de pantalla |
| Datos | Sintéticos: cuentas y saldos generados con semilla fija | No cargar datos reales de clientes bajo ninguna circunstancia |
| Retención | Prometheus 2 días; Loki y Tempo en volúmenes locales | `docker compose down -v` para limpiar al terminar |
| Contraseña de aplicación de Gmail | Da acceso a enviar correo desde tu cuenta | Revocarla en https://myaccount.google.com/apppasswords al terminar la tesis |

---

## 26. Lista de verificación antes de una corrida válida y antes de la sustentación

### 26.1 Antes de la primera corrida válida del experimento

- [ ] Docker Desktop con al menos 4 CPU y 6 GB asignados; ninguna otra aplicación pesada abierta.
- [ ] `scripts/prueba_humo.sh` → PASA.
- [ ] Reglas, umbrales y `experimento/config.py` congelados en un commit (`git tag corrida-valida-1`).
- [ ] Procedimiento A revisado por un profesional externo (anotar nombre y fecha en la bitácora).
- [ ] Reloj del sistema sincronizado (Ajustes → Fecha y hora → automático).
- [ ] Carga de fondo iniciada 5 minutos antes: `scripts/carga.sh 50 300m`.
- [ ] `plan.csv` generado con `--repeticiones 15 --semilla 2026` y guardado.
- [ ] Nadie toca Grafana, fallas ni silencios durante la corrida.
- [ ] Al terminar cada bloque de 15 corridas: `docker compose restart cuentas transferencias` y 3 minutos de espera.
- [ ] Copia de `resultados/` con fecha al finalizar.

### 26.2 Antes de la sustentación

- [ ] Pila levantada 15 minutos antes, carga corriendo, tablero abierto en "Last 15 minutes".
- [ ] Pestañas abiertas: tablero, Prometheus → Alerts, Alertmanager, Explore, `resultados/informe_analisis.md`.
- [ ] Comandos de inyección y limpieza copiados en un archivo de texto.
- [ ] Guion de 10 minutos (sección 18.4) ensayado dos veces con cronómetro.
- [ ] Respuestas de la sección 18.5 y el cuestionario del capítulo 21 repasados.
- [ ] Plan B si falla la red o Docker: capturas de este manual y el PDF del informe.

---

## 27. Cronograma sugerido para terminar el experimento

| Semana | Actividad | Entregable |
|--------|-----------|------------|
| 1 | Revisión externa del procedimiento A; ajuste de umbrales si hace falta; congelar | Commit etiquetado; nota en la bitácora |
| 2 | 60 corridas (4 fallas × 15) en dos sesiones de 3 horas | `resultados/resultados.csv` |
| 3 | 20 corridas de sobrecarga (10 C0 + 10 C1, intercaladas) | `resultados/sobrecarga/` |
| 3 | `analisis.py` y `sobrecarga.py`; lectura con la sección 23 | `informe_analisis.md`, tabla de H4 |
| 4 | Redacción de resultados y discusión con las tablas del informe; amenazas a la validez | Capítulo de resultados |
| 5 | Si hay tiempo: subir a 30 repeticiones por falla; ensayo de la demostración | Versión final |

---

## 28. Cómo extender el prototipo

Tres ampliaciones que un jurado puede pedir o que el equipo puede necesitar, con los pasos exactos.

### 28.1 Agregar un tercer microservicio (por ejemplo, `clientes`)

1. Copia `services/cuentas` a `services/clientes`; en `app.py` cambia `SERVICIO = "clientes"` y los endpoints de negocio.
2. Copia el bloque `cuentas:` del `docker-compose.yml` como `clientes:` con puerto `8003:8000` y `dockerfile: clientes/Dockerfile`.
3. En `transferencias/app.py`, llama a `http://clientes:8000/...` con el mismo `httpx.AsyncClient` (la traza se propaga sola).
4. Agrega `"clientes"` a `SERVICIOS` en `experimento/config.py`. Las reglas no cambian: usan `by (service_name)`.
5. `docker compose up -d --build clientes transferencias`. Comprueba en el grafo de servicios que aparece el nodo nuevo.

Las alertas, el tablero y los procedimientos de localización funcionan sin cambios porque agrupan por `service_name`.

### 28.2 Agregar un tipo de falla nuevo (por ejemplo, `memoria` como tipo propio)

1. En `services/common/fallas.py`, la rama `recursos` ya acepta `"modo": "memoria"`. Para tratarla como tipo aparte, añade en `activar` un `elif tipo == "memoria": _memoria.append(bytearray(mb * 1024 * 1024))`.
2. En `experimento/config.py`, añade a `FALLAS`: `"memoria": {"inyectar_en": "cuentas", "responsable": "cuentas", "parametros": {"mb": 380}}`.
3. En `localizador.clasificar`, decide cómo se distingue de `recursos` (por ejemplo, devolver `"memoria"` si `mem > 350` y `cpu < 80`).
4. Regenera el plan: ahora serán 5 fallas × repeticiones. Actualiza la Tabla 1 de la tesis y el análisis por tipo (Holm pasa a 5 comparaciones automáticamente).

### 28.3 Cambiar el muestreo de trazas (para producción)

El prototipo guarda el 100 % de las trazas, adecuado para el experimento pero caro en producción. Para muestrear el 10 %:

```python
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
tp = TracerProvider(resource=recurso, sampler=TraceIdRatioBased(0.1))
```

Consecuencia que hay que declarar: con muestreo, la condición B podría no tener la traza de una falla concreta; la práctica habitual es muestrear siempre las trazas con error (*tail-based sampling* en el collector, procesador `tail_sampling`). Es un buen tema de trabajo futuro.

### 28.4 Cambiar la resolución de detección

En `observability/prometheus/prometheus.yml`, `scrape_interval` y `evaluation_interval` a `2s`, y en `telemetria.py`, `export_interval_millis=2000`. Baja el límite de resolución de 5 s a 2 s a costa de más carga en Prometheus. Si se cambia, hay que cambiarlo **antes** de las corridas válidas y reportarlo.

### 28.5 Conectar un sistema real en lugar del prototipo

Cualquier servicio instrumentado con OpenTelemetry que envíe OTLP a `localhost:4317` aparece automáticamente en Prometheus, Loki, Tempo y el tablero. Solo hay que: (1) que use el mismo `service.name` en el `resource`; (2) que exponga métricas con los nombres `banco_*` o adaptar las reglas; (3) que sus logs pasen por el `LoggingHandler` de OTel para llevar `trace_id`. Los endpoints `/falla` no son necesarios: las fallas reales las produce el sistema.

---

## 29. Qué muestra el prototipo de cada antecedente de la tesis

Relación entre lo que se ve en pantalla y los trabajos citados en el Entregable 02, útil para la discusión de resultados.

| Antecedente | Qué aportó a la tesis | Dónde se ve en el prototipo |
|-------------|-----------------------|-----------------------------|
| Liu et al. (2024), LMGD: logs + métricas | Combinar dos señales mejora la detección | Panel de errores (métrica) y panel de logs mostrando la misma falla; la condición B usa ambas |
| Lee et al. (2023), Eadro: tres señales, HR@1 0,99 | La correlación conjunta localiza mejor; se evalúa en precisión, no en tiempo | El procedimiento B (traza → span → logs) y las columnas A@1/A@3 del informe; TD y TL son el aporte que Eadro no mide |
| Colarusso et al. (2024), pipeline de trazas | Las trazas revelan interacciones y cuellos de botella | El diagrama de traza (§7.2) y el grafo de servicios |
| Hammad et al. (2025), sobrecarga de instrumentación | Instrumentar cuesta CPU, memoria y latencia | Configuraciones C0/C1 y `sobrecarga.py` (H4) |
| Fauziah y Surantha (2026), banca monolito → microservicios | Más componentes que observar | Dos servicios en lugar de uno; tres llamadas internas por transferencia visibles en el panel de tráfico |
| Espinosa-Luna et al. (2025), Prometheus + Loki + IA | Misma pila, diagnóstico automático, tiempos de aviso | El notificador (§10) mide también cuánto tarda el aviso |
| Risco Ganoza y Molina Icaza (2023), DevSecOps en banco | Monitoreo como etapa del ciclo en la banca peruana | La pila completa como parte del despliegue; pruebas unitarias y de humo (§8 del README) |
| Cruz Arocutipa (2025), Kubernetes + Prometheus + caos | Inyección controlada de fallas como método | `fallas.py` y el plan aleatorio; capítulo 20 para Minikube |
| Olano Garces et al. (2025), tiempo de atención de incidentes | El tiempo como medida de eficiencia | TD, TL y TTD |
| Solano Condor (2025), gestión de incidentes con cifras | Indicadores pre/post con diseño experimental | Diseño pareado A/B y el informe estadístico |
| Indecopi (2025), sanción por falla y aviso tardío | Cinco horas entre identificar la causa y comunicar | El notificador avisa en segundos con el servicio responsable: es la respuesta técnica a ese caso |

---

## Anexo: Bitácora de construcción del prototipo (23 de septiembre de 2026)

Registro de cómo se armó la carpeta, qué comandos se ejecutaron y qué problemas aparecieron. Sirve como evidencia
del trabajo y como guía para reproducirlo en otra máquina.

#### 1. Punto de partida: qué exige la tesis

Del Entregable 02 v05 (secciones 1.2.3 a 1.2.5) y del análisis metodológico salieron los requisitos:

- Prototipo de **dos microservicios** (cuentas y transferencias) en Python, instrumentados con **OpenTelemetry**.
- Señales en **Prometheus** (métricas), **Tempo** (trazas) y **Loki** (logs), correlacionadas por `trace_id`.
- **Cuatro fallas** inyectadas: latencia, errores HTTP 5xx, agotamiento de recursos y caída de dependencia.
- **Dos condiciones** sobre la misma telemetría: A = señales analizadas por separado; B = señales correlacionadas.
- Instantes **t0** (inyección), **t1** (primera alerta con reglas fijas), **t2** (localización por procedimiento en
  código), **t3** (clasificación del tipo de falla). Nada depende de un analista humano.
- Indicadores TD, TL, TTD, PL (y A@1, A@3), sobrecarga SO (C0 sin OTel vs C1 con OTel), 15 a 30 repeticiones,
  orden aleatorio con semilla, pruebas pareadas, bootstrap, McNemar, Holm, no inferioridad para H4.

#### 2. Herramientas encontradas en el equipo

```
which docker docker-compose kubectl minikube k6
docker --version        # Docker 29.6.2
python3 --version       # Python 3.9.6 (Command Line Tools)
```

Docker y kubectl estaban; **Minikube y k6 no**. Decisión: correr todo con Docker Compose (k6 como contenedor) y dejar
los manifiestos de Kubernetes en `k8s/` para cuando se instale Minikube.

#### 3. Archivos creados, en orden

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

#### 4. Levantar la pila: comandos y problemas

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

#### 5. Verificación (prueba de humo)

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

#### 6. Dependencias del experimento en el host

```
python3 -m pip install --user -r experimento/requirements.txt    # requests, pandas, numpy, scipy
```

#### 7. Cómo seguir

1. `scripts/carga.sh 50 60m` en una terminal (carga de fondo).
2. `python3 experimento/plan_experimental.py --repeticiones 15` y `python3 experimento/corrida.py`.
3. `python3 experimento/analisis.py` → `resultados/informe_analisis.md`.
4. Sobrecarga: `scripts/sobrecarga.sh C0 n` y `C1 n` intercalados diez veces, luego `python3 experimento/sobrecarga.py`.
5. Antes de la primera corrida válida: revisar el procedimiento A con un profesional externo (amenaza "hombre de paja")
   y congelar reglas, umbrales y plan en un commit.

#### 8. Corrida de prueba del experimento y errores corregidos (23 de septiembre, tarde)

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

#### 9. Pruebas, prueba de humo y notificador

- `services/tests/test_servicios.py`: 6 pruebas con `TestClient`, ejecutadas en un contenedor `python:3.12-slim`
  → `6 passed`.
- `scripts/prueba_humo.sh`: verificación automatizada de toda la pila → `PRUEBA DE HUMO: PASA`.
- `notificador/`: servicio que recibe el webhook de Alertmanager (ruta `condicion="B"`), ejecuta `procedimiento_B`
  y escribe/envía el diagnóstico. Comandos: `docker compose up -d --build notificador && docker compose restart alertmanager`.
- Tablero de Grafana provisionado (`prototipo.json`) y verificado con captura de pantalla.

---

## Anexo: Población, muestra, muestreo, técnicas e instrumentos (texto base para el capítulo de metodología)

Este apartado responde a lo que la UTP pide en el esquema de metodología y lo traduce a un experimento con
prototipo, donde no hay personas encuestadas: la unidad de análisis es la **corrida de inyección de falla**.

#### 1. Tipo, enfoque y diseño

- **Tipo:** aplicada. **Enfoque:** cuantitativo. **Nivel:** explicativo.
- **Diseño:** experimental, de medidas repetidas (pareado) con bloques por tipo de falla. La variable independiente,
  tipo de análisis de señales (A: independiente; B: correlacionado), se manipula deliberadamente; las dos condiciones
  se aplican sobre la **misma telemetría** de cada corrida, por lo que cada corrida aporta un par de mediciones (A, B).
- El experimento es *in silico*: manipulación deliberada, unidades experimentales asignadas en orden aleatorio y
  control de variables extrañas (Wohlin et al., 2012).

#### 2. Población

Conjunto de **fallas inyectables** en el prototipo de dos microservicios bancarios (cuentas y transferencias)
bajo una carga constante de 50 solicitudes por segundo. Es una población teóricamente infinita: cada inyección es un
evento nuevo. Se delimita a **cuatro tipos de falla** representativos de los benchmarks de localización de causa raíz
(RCAEval, Eadro, Nezha) y de la ingeniería del caos:

| Tipo de falla | Cómo se inyecta | Servicio responsable esperado |
|---------------|-----------------|-------------------------------|
| Latencia | retardo de 1 500 ms por solicitud en cuentas | cuentas |
| Errores HTTP 5xx | 50 % de respuestas 500 en cuentas | cuentas |
| Agotamiento de recursos | 4 hilos que saturan la CPU en cuentas | cuentas |
| Caída de dependencia | transferencias pierde conectividad con cuentas | cuentas |

#### 3. Muestra

**Corridas de inyección.** Tamaño mínimo: **15 corridas por tipo de falla** (60 en total); objetivo: 30 por tipo
(120). Justificación por potencia estadística: para una prueba t pareada unilateral con tamaño de efecto grande
(d = 0,8 a 1,0), α = 0,05 y potencia 0,80 se requieren entre 10 y 15 pares (Cohen, 1988). Como cada corrida aporta
un par A–B, 15 por celda cubre el análisis global y el estratificado por tipo de falla. Para la sobrecarga (H4) se
usan **10 corridas** de 10 minutos por configuración (C0 sin instrumentar, C1 instrumentada), intercaladas.

#### 4. Muestreo

- **Selección de los tipos de falla:** no probabilística, **intencional** (por criterio), con base en la literatura
  citada. Se declara como límite de validez externa.
- **Asignación del orden de las corridas:** **aleatoria**, mediante permutación con semilla documentada (`2026`),
  generada por `experimento/plan_experimental.py`. Esto controla efectos de orden, maduración y deriva del sistema.
- **Condición experimental:** no se asigna al azar porque ambas condiciones se aplican a la misma corrida (diseño
  pareado); la aleatorización actúa sobre el orden de las fallas.
- **Corridas de calentamiento:** las 2 primeras de cada bloque se descartan.

#### 5. Técnicas e instrumentos

| Técnica | Instrumento | Qué registra | Validez y confiabilidad |
|---------|-------------|--------------|--------------------------|
| Observación experimental automatizada | `experimento/corrida.py` con `inyector.py`, `deteccion.py`, `localizador.py` | t0, t1, t2, t3 por condición, servicio señalado, ranking, tipo de falla clasificado | Reglas de alerta y procedimientos congelados antes del experimento; un solo reloj (host); código versionado y público en la carpeta del prototipo |
| Ficha de registro | `resultados/resultados.csv` (una fila por corrida) | Todas las variables observadas y la evidencia usada por cada procedimiento | Generada por el instrumento, sin transcripción manual |
| Medición de rendimiento | k6 (`load/sobrecarga.js`) y `docker stats` (`muestrear_stats.py`) | Latencia p95, throughput, CPU y memoria en C0 y C1 | Misma carga, mismo host, calentamiento descartado |
| Análisis estadístico | `experimento/analisis.py`, `experimento/sobrecarga.py` | Descriptivos, contrastes, tamaño del efecto, intervalos de confianza | Pruebas elegidas según normalidad (Shapiro-Wilk); corrección de Holm en comparaciones múltiples |

#### 6. Procedimiento (así se prueba)

1. **Preparación.** Levantar la pila (`scripts/levantar.sh 1`), verificar salud de los servicios y la carga de las
   reglas A y B en Prometheus y Loki. Iniciar la carga de fondo (`scripts/carga.sh 50 60m`).
2. **Calibración (una vez).** Forzar cada tipo de falla a mano y confirmar que la telemetría llega: alertas en
   Alertmanager, logs con `trace_id` en Loki, trazas con error en Tempo. Ajustar umbrales sólo en esta fase; después
   quedan congelados.
3. **Plan.** `plan_experimental.py --repeticiones 15 --semilla 2026` genera el orden aleatorio.
4. **Corridas.** `corrida.py` ejecuta cada una: limpia fallas, espera a que no haya alertas activas y a la línea
   base (90 s), inyecta la falla (t0), espera la primera alerta de A y de B (t1), lanza en paralelo los procedimientos
   de localización A y B (t2, t3), retira la falla y escribe la fila.
5. **Análisis.** `analisis.py` calcula TD, TL, TTD, PL, A@1 y A@3, y contrasta H1 a H3.
6. **Sobrecarga.** `scripts/sobrecarga.sh` alterna C0 y C1 diez veces; `sobrecarga.py` contrasta H4.
7. **Registro.** Se conservan `plan.csv`, `resultados.csv`, los JSON de k6, los CSV de `docker stats` y el
   informe generado, con fecha, como evidencia.

#### 7. Cómo se presentan e interpretan los resultados

- Tabla de descriptivos por indicador y condición (n, media, mediana, desviación, mínimo, máximo).
- Tabla de contrastes por hipótesis: prueba usada, p, tamaño del efecto y **reducción relativa A→B con IC 95 %**,
  que es lo que responde "en qué medida".
- Tabla estratificada por tipo de falla con p ajustado por Holm.
- Para H4, Δ % con IC 95 % frente al umbral de no inferioridad (10 % CPU y memoria, 10 % p95, 5 % throughput).
- Criterio de decisión: H1 a H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no
  incluye cero; H4 se acepta si el límite superior del IC queda por debajo del umbral.

#### 8. Limitaciones que deben declararse

Prototipo de dos servicios en una sola máquina; cuatro tipos de falla; un patrón de carga; resolución de detección
de 5 s; el procedimiento A es una representación documentada del análisis en silos y fue revisado por un profesional
externo (indicar nombre y fecha cuando se haga).

---

## Anexo: Correspondencia entre la tesis y el código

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

---

## Anexo A. Comandos de referencia

```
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
```

## Anexo: `docker-compose.yml`

```yaml
# Prototipo experimental de la tesis: 2 microservicios + pila de observabilidad + generador de carga.
# OTEL_ENABLED=1 -> configuración C1 (instrumentada).  OTEL_ENABLED=0 -> C0 (sin instrumentar, para la sobrecarga).
services:
  cuentas:
    build:
      context: ./services
      dockerfile: cuentas/Dockerfile
    environment:
      OTEL_ENABLED: ${OTEL_ENABLED:-1}
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
    ports: ["8001:8000"]
    deploy:
      resources:
        limits: {cpus: "1.0", memory: 512M}
    depends_on: [otel-collector]

  transferencias:
    build:
      context: ./services
      dockerfile: transferencias/Dockerfile
    environment:
      OTEL_ENABLED: ${OTEL_ENABLED:-1}
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      CUENTAS_URL: http://cuentas:8000
    ports: ["8002:8000"]
    deploy:
      resources:
        limits: {cpus: "1.0", memory: 512M}
    depends_on: [cuentas, otel-collector]

  otel-collector:
    image: otel/opentelemetry-collector-contrib:0.145.0
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes: ["./observability/otel-collector-config.yaml:/etc/otelcol/config.yaml:ro"]
    ports: ["4317:4317", "4318:4318", "8889:8889"]
    depends_on: [tempo, loki, prometheus]

  prometheus:
    image: prom/prometheus:v2.55.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --web.enable-remote-write-receiver        # recibe las span metrics de Tempo
      - --storage.tsdb.retention.time=2d
    volumes:
      - ./observability/prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./observability/prometheus/rules:/etc/prometheus/rules:ro
    ports: ["9090:9090"]

  alertmanager:
    image: prom/alertmanager:v0.27.0
    command: ["--config.file=/etc/alertmanager/alertmanager.yml"]
    volumes: ["./observability/alertmanager/alertmanager.yml:/etc/alertmanager/alertmanager.yml:ro"]
    ports: ["9093:9093"]

  loki:
    image: grafana/loki:3.3.2
    command: ["-config.file=/etc/loki/loki-config.yaml"]
    volumes:
      - ./observability/loki/loki-config.yaml:/etc/loki/loki-config.yaml:ro
      - ./observability/loki/rules:/loki/rules:ro
      - loki-datos:/loki
    ports: ["3100:3100"]

  tempo:
    image: grafana/tempo:2.6.1
    command: ["-config.file=/etc/tempo/tempo.yaml"]
    volumes:
      - ./observability/tempo/tempo.yaml:/etc/tempo/tempo.yaml:ro
      - tempo-datos:/var/tempo
    ports: ["3200:3200"]

  grafana:
    image: grafana/grafana:11.3.1
    environment:
      GF_AUTH_ANONYMOUS_ENABLED: "true"
      GF_AUTH_ANONYMOUS_ORG_ROLE: Admin
      GF_FEATURE_TOGGLES_ENABLE: traceqlEditor
    volumes: ["./observability/grafana/provisioning:/etc/grafana/provisioning:ro"]
    ports: ["3000:3000"]
    depends_on: [prometheus, loki, tempo]

  notificador:
    build:
      context: .
      dockerfile: notificador/Dockerfile
    environment:
      URL_PROMETHEUS: http://prometheus:9090
      URL_LOKI: http://loki:3100
      URL_TEMPO: http://tempo:3200
      URL_ALERTMANAGER: http://alertmanager:9093
      URL_CUENTAS: http://cuentas:8000
      URL_TRANSFERENCIAS: http://transferencias:8000
      GRAFANA_URL: http://localhost:3000
      SMTP_HOST: ${SMTP_HOST:-}
      SMTP_PORT: ${SMTP_PORT:-587}
      SMTP_USER: ${SMTP_USER:-}
      SMTP_PASS: ${SMTP_PASS:-}
      CORREO_DESTINO: ${CORREO_DESTINO:-}
      TELEGRAM_TOKEN: ${TELEGRAM_TOKEN:-}
      TELEGRAM_CHAT_ID: ${TELEGRAM_CHAT_ID:-}
    volumes: ["./resultados:/notificaciones"]
    ports: ["8080:8080"]
    depends_on: [prometheus, loki, tempo]

  k6:
    image: grafana/k6:0.55.0
    profiles: ["carga"]                # se lanza a demanda: docker compose --profile carga run --rm k6 run /scripts/carga.js
    volumes: ["./load:/scripts:ro", "./resultados:/resultados"]
    environment:
      URL_TRANSFERENCIAS: http://transferencias:8000
    depends_on: [transferencias]

volumes:
  loki-datos: {}
  tempo-datos: {}
```

## Anexo: `observability/otel-collector-config.yaml`

```yaml
# Collector: recibe OTLP de los microservicios y reparte trazas a Tempo, métricas a Prometheus y logs a Loki.
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 2s

exporters:
  prometheus:
    endpoint: 0.0.0.0:8889
    resource_to_telemetry_conversion:
      enabled: true          # service_name pasa a ser etiqueta de cada métrica
  otlp/tempo:
    endpoint: tempo:4317
    tls:
      insecure: true
  otlphttp/loki:
    endpoint: http://loki:3100/otlp
    tls:
      insecure: true
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/tempo]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [prometheus]
    logs:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlphttp/loki]
```

## Anexo: `observability/prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 5s        # resolución de detección declarada en la tesis (límite de TD)
  evaluation_interval: 5s

rule_files:
  - /etc/prometheus/rules/*.yml

alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]

scrape_configs:
  - job_name: otel-collector
    static_configs:
      - targets: ["otel-collector:8889"]
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
```

## Anexo: `observability/prometheus/rules/condicion_A.yml`

```yaml
# CONDICIÓN A: análisis independiente. Cada alerta mira UNA señal aislada (métricas de aplicación o de recursos),
# sin señales derivadas de trazas ni de logs. Umbrales idénticos a los de la condición B.
groups:
  - name: condicion_A
    rules:
      - alert: LatenciaAlta_A
        expr: histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[30s]))) > 500
        for: 10s
        labels: {condicion: A, senal: metricas, tipo_sugerido: latencia}
        annotations: {resumen: "p95 > 500 ms en {{ $labels.service_name }}"}
      - alert: ErroresHTTP_A
        expr: >
          sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[30s]))
            / sum by (service_name) (rate(banco_http_solicitudes_total[30s])) > 0.05
        for: 10s
        labels: {condicion: A, senal: metricas, tipo_sugerido: error}
        annotations: {resumen: "tasa de 5xx > 5 % en {{ $labels.service_name }}"}
      - alert: CpuAlta_A
        expr: banco_proceso_cpu_porcentaje > 80
        for: 10s
        labels: {condicion: A, senal: metricas, tipo_sugerido: recursos}
        annotations: {resumen: "CPU > 80 % en {{ $labels.service_name }}"}
      - alert: MemoriaAlta_A
        expr: banco_proceso_memoria_mb > 350
        for: 10s
        labels: {condicion: A, senal: metricas, tipo_sugerido: recursos}
        annotations: {resumen: "memoria > 350 MB en {{ $labels.service_name }}"}
```

## Anexo: `observability/prometheus/rules/condicion_B.yml`

```yaml
# CONDICIÓN B: análisis correlacionado. Incluye las mismas señales de A MÁS métricas derivadas de trazas
# (span metrics generadas por Tempo) unidas por servicio. Las alertas de logs viven en observability/loki/rules.
groups:
  - name: condicion_B
    rules:
      - alert: LatenciaAlta_B
        expr: histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[30s]))) > 500
        for: 10s
        labels: {condicion: B, senal: metricas, tipo_sugerido: latencia}
      - alert: ErroresHTTP_B
        expr: >
          sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[30s]))
            / sum by (service_name) (rate(banco_http_solicitudes_total[30s])) > 0.05
        for: 10s
        labels: {condicion: B, senal: metricas, tipo_sugerido: error}
      - alert: CpuAlta_B
        expr: banco_proceso_cpu_porcentaje > 80
        for: 10s
        labels: {condicion: B, senal: metricas, tipo_sugerido: recursos}
      - alert: MemoriaAlta_B
        expr: banco_proceso_memoria_mb > 350
        for: 10s
        labels: {condicion: B, senal: metricas, tipo_sugerido: recursos}
      # --- señales derivadas de trazas (metrics-generator de Tempo) ---
      - alert: SpansConError_B
        expr: sum by (service) (rate(traces_spanmetrics_calls_total{status_code="STATUS_CODE_ERROR"}[30s])) > 0.2
        for: 10s
        labels: {condicion: B, senal: trazas, tipo_sugerido: error}
        annotations: {resumen: "spans con error en {{ $labels.service }}"}
      - alert: LatenciaSpans_B
        expr: histogram_quantile(0.95, sum by (le, service) (rate(traces_spanmetrics_latency_bucket[30s]))) > 500
        for: 10s
        labels: {condicion: B, senal: trazas, tipo_sugerido: latencia}
      - alert: LlamadasFallidas_B
        expr: sum by (client, server) (rate(traces_service_graph_request_failed_total[30s])) > 0.2
        for: 10s
        labels: {condicion: B, senal: trazas}
        annotations: {resumen: "fallan llamadas {{ $labels.client }} -> {{ $labels.server }}"}
```

## Anexo: `observability/loki/rules/fake/condicion_B_logs.yaml`

```yaml
# Alertas de la condición B basadas en logs (ruler de Loki). Se unen a las de Prometheus por la etiqueta condicion=B.
groups:
  - name: condicion_B_logs
    interval: 5s
    rules:
      - alert: LogsError_B
        expr: sum by (service_name) (count_over_time({service_name=~".+"} | severity_text=~"ERROR|Error|error" [30s])) > 2
        for: 10s
        labels: {condicion: B, senal: logs, tipo_sugerido: error}
        annotations: {resumen: "logs de error en {{ $labels.service_name }}"}
      - alert: LogsConexion_B
        expr: sum by (service_name) (count_over_time({service_name=~".+"} |= "error de conexion" [30s])) > 2
        for: 10s
        labels: {condicion: B, senal: logs, tipo_sugerido: dependencia}
```

## Anexo: `observability/loki/loki-config.yaml`

```yaml
auth_enabled: false
server:
  http_listen_port: 3100
common:
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory
schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
limits_config:
  allow_structured_metadata: true      # trace_id y severity_text llegan como metadatos estructurados (OTLP)
  volume_enabled: true
  discover_log_levels: true
ruler:
  alertmanager_url: http://alertmanager:9093
  storage:
    type: local
    local:
      directory: /loki/rules
  rule_path: /tmp/loki-rules
  enable_api: true
  evaluation_interval: 5s
  poll_interval: 10s
  ring:
    kvstore:
      store: inmemory
```

## Anexo: `observability/tempo/tempo.yaml`

```yaml
server:
  http_listen_port: 3200
distributor:
  receivers:
    otlp:
      protocols:
        grpc:
          endpoint: 0.0.0.0:4317
ingester:
  max_block_duration: 5m
compactor:
  compaction:
    block_retention: 24h
storage:
  trace:
    backend: local
    local:
      path: /var/tempo/blocks
    wal:
      path: /var/tempo/wal
metrics_generator:
  registry:
    external_labels:
      source: tempo
  storage:
    path: /var/tempo/generator/wal
    remote_write:
      - url: http://prometheus:9090/api/v1/write
        send_exemplars: true
  traces_storage:
    path: /var/tempo/generator/traces
overrides:
  defaults:
    metrics_generator:
      processors: [service-graphs, span-metrics]   # métricas derivadas de trazas para la condición B
```

## Anexo: `observability/alertmanager/alertmanager.yml`

```yaml
# Alertmanager: el experimento lee /api/v2/alerts (startsAt = t1). Además, las alertas de la condición B se envían
# por webhook al notificador, que ejecuta el diagnóstico correlacionado y avisa por correo/Telegram/archivo.
global:
  resolve_timeout: 30s
route:
  receiver: registro
  group_by: ["alertname", "condicion"]
  group_wait: 0s
  group_interval: 5s
  repeat_interval: 1h
  routes:
    - receiver: notificador
      matchers: ['condicion="B"']
      continue: true
receivers:
  - name: registro
  - name: notificador
    webhook_configs:
      - url: http://notificador:8080/alerta
        send_resolved: false
```

## Anexo: `observability/grafana/provisioning/datasources/datasources.yaml`

```yaml
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    uid: prometheus
    url: http://prometheus:9090
    isDefault: true
  - name: Loki
    type: loki
    uid: loki
    url: http://loki:3100
    jsonData:
      derivedFields:
        - name: trace_id
          matcherType: label
          matcherRegex: trace_id
          datasourceUid: tempo
          url: "$${__value.raw}"
  - name: Tempo
    type: tempo
    uid: tempo
    url: http://tempo:3200
    jsonData:
      tracesToLogsV2:
        datasourceUid: loki
        filterByTraceID: true
        spanStartTimeShift: "-5m"
        spanEndTimeShift: "5m"
      tracesToMetrics:
        datasourceUid: prometheus
      serviceMap:
        datasourceUid: prometheus
```

## Anexo: `services/common/telemetria.py`

```python
# -*- coding: utf-8 -*-
"""
Configuración de OpenTelemetry (trazas, métricas y logs) para los microservicios del prototipo.
Con OTEL_ENABLED=0 el servicio corre SIN instrumentación (configuración C0 para medir la sobrecarga, OE4/H4).
"""
import logging
import os
import threading
import time

OTEL = os.getenv("OTEL_ENABLED", "1") == "1"
FORMATO_PLANO = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
FORMATO_OTEL = "%(asctime)s %(levelname)s [%(name)s] trace_id=%(otelTraceID)s span_id=%(otelSpanID)s %(message)s"


def configurar(nombre_servicio: str):
    """Inicializa proveedores OTLP hacia el collector. Devuelve el meter (o None si OTel está apagado)."""
    if not OTEL:
        logging.basicConfig(level=logging.INFO, format=FORMATO_PLANO)
        return None

    from opentelemetry import metrics, trace
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.logging import LoggingInstrumentor
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
    recurso = Resource.create({
        "service.name": nombre_servicio,
        "service.namespace": "banco",
        "deployment.environment": "prototipo",
    })

    # Trazas: BatchSpanProcessor (declarado en la tesis) y muestreo 100 % para el experimento.
    tp = TracerProvider(resource=recurso)
    tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True)))
    trace.set_tracer_provider(tp)

    # Métricas: exportación periódica cada 5 s (misma resolución que el scrape de Prometheus).
    lector = PeriodicExportingMetricReader(OTLPMetricExporter(endpoint=endpoint, insecure=True), export_interval_millis=5000)
    mp = MeterProvider(resource=recurso, metric_readers=[lector])
    metrics.set_meter_provider(mp)

    # Logs: el LoggingHandler adjunta trace_id y span_id a cada registro (correlación logs ↔ trazas).
    lp = LoggerProvider(resource=recurso)
    lp.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(endpoint=endpoint, insecure=True)))
    LoggingInstrumentor().instrument(set_logging_format=False)
    logging.basicConfig(level=logging.INFO, format=FORMATO_OTEL)
    logging.getLogger().addHandler(LoggingHandler(level=logging.INFO, logger_provider=lp))
    return metrics.get_meter(nombre_servicio)


def instrumentar_app(app):
    """Instrumentación automática de FastAPI (servidor) y httpx (cliente) para propagar el contexto de traza."""
    if not OTEL:
        return
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    FastAPIInstrumentor.instrument_app(app)
    HTTPXClientInstrumentor().instrument()


class Metricas:
    """Métricas explícitas con nombres estables para las reglas de alerta (no dependen de la versión de semconv)."""

    def __init__(self, meter, nombre_servicio: str):
        self.servicio = nombre_servicio
        self.activo = meter is not None
        if not self.activo:
            return
        import psutil
        self._proc = psutil.Process()
        self.duracion = meter.create_histogram("banco_http_duracion_ms", description="Duración de solicitudes HTTP (ms); los intervalos por defecto de OTel son en ms")
        self.solicitudes = meter.create_counter("banco_http_solicitudes", description="Solicitudes HTTP atendidas")
        meter.create_observable_gauge("banco_proceso_cpu_porcentaje", callbacks=[self._cpu], description="CPU del proceso (%)")
        meter.create_observable_gauge("banco_proceso_memoria_mb", callbacks=[self._mem], description="Memoria RSS del proceso (MB)")
        self._proc.cpu_percent(None)

    def _cpu(self, options):
        from opentelemetry.metrics import Observation
        yield Observation(self._proc.cpu_percent(None), {"servicio": self.servicio})

    def _mem(self, options):
        from opentelemetry.metrics import Observation
        yield Observation(self._proc.memory_info().rss / (1024 * 1024), {"servicio": self.servicio})

    def registrar(self, ruta: str, codigo: int, segundos: float):
        if not self.activo:
            return
        attrs = {"servicio": self.servicio, "ruta": ruta, "codigo": str(codigo)}
        self.duracion.record(segundos * 1000.0, attrs)
        self.solicitudes.add(1, attrs)
```

## Anexo: `services/common/fallas.py`

```python
# -*- coding: utf-8 -*-
"""
Inyección controlada de fallas dentro del microservicio (cuatro tipos definidos en la tesis, sección 1.2.3):
  latencia     -> retardo artificial en cada solicitud (ms)
  error        -> proporción de respuestas HTTP 500
  recursos     -> agotamiento de CPU (hilos ocupados) o de memoria (MB retenidos)
  dependencia  -> sólo en 'transferencias': el servicio 'cuentas' deja de ser alcanzable
El estado se controla por HTTP (POST/GET/DELETE /falla) desde experimento/inyector.py.
"""
import asyncio
import logging
import random
import threading
import time
from typing import Any, Dict

log = logging.getLogger("fallas")

ESTADO: Dict[str, Any] = {"tipo": None, "parametros": {}, "desde": None}
_hilos = []
_memoria = []
_detener = threading.Event()


def _quemar_cpu():
    while not _detener.is_set():
        x = 0
        for i in range(20000):
            x += i * i


def activar(tipo: str, parametros: Dict[str, Any]):
    limpiar()
    ESTADO.update({"tipo": tipo, "parametros": parametros, "desde": time.time()})
    if tipo == "recursos":
        if parametros.get("modo", "cpu") == "cpu":
            _detener.clear()
            for _ in range(int(parametros.get("hilos", 4))):
                t = threading.Thread(target=_quemar_cpu, daemon=True)
                t.start()
                _hilos.append(t)
        else:
            mb = int(parametros.get("mb", 300))
            _memoria.append(bytearray(mb * 1024 * 1024))
    log.warning("falla activada tipo=%s parametros=%s", tipo, parametros)


def limpiar():
    _detener.set()
    _hilos.clear()
    _memoria.clear()
    ESTADO.update({"tipo": None, "parametros": {}, "desde": None})


async def aplicar_en_solicitud():
    """Se invoca desde el middleware de cada servicio. Devuelve un código HTTP a forzar o None."""
    tipo = ESTADO["tipo"]
    p = ESTADO["parametros"]
    if tipo == "latencia":
        await asyncio.sleep(int(p.get("ms", 1500)) / 1000.0)
    elif tipo == "error":
        if random.random() < float(p.get("proporcion", 0.5)):
            return 500
    return None


def dependencia_rota() -> bool:
    return ESTADO["tipo"] == "dependencia"
```

## Anexo: `services/cuentas/app.py`

```python
# -*- coding: utf-8 -*-
"""Microservicio 'cuentas': saldos y movimientos de cuentas bancarias sintéticas."""
import logging
import random
import sys
import time

sys.path.insert(0, "/app")
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from common import fallas, telemetria

SERVICIO = "cuentas"
meter = telemetria.configurar(SERVICIO)
metricas = telemetria.Metricas(meter, SERVICIO)
log = logging.getLogger(SERVICIO)
app = FastAPI(title="cuentas")

random.seed(7)
CUENTAS = {f"C{n:04d}": {"titular": f"Cliente {n}", "saldo": round(random.uniform(500, 20000), 2)} for n in range(1, 1001)}


class Monto(BaseModel):
    monto: float


class Falla(BaseModel):
    tipo: str
    parametros: dict = {}


@app.middleware("http")
async def middleware(request: Request, call_next):
    inicio = time.perf_counter()
    ruta = request.url.path
    forzado = None
    if not ruta.startswith("/falla") and ruta != "/salud":
        forzado = await fallas.aplicar_en_solicitud()
    if forzado:
        log.error("falla inyectada: respuesta %s forzada en %s", forzado, ruta)
        resp = JSONResponse({"error": "falla interna simulada"}, status_code=forzado)
    else:
        resp = await call_next(request)
    metricas.registrar(ruta.split("/")[1] if "/" in ruta else ruta, resp.status_code, time.perf_counter() - inicio)
    return resp


@app.get("/salud")
def salud():
    return {"servicio": SERVICIO, "estado": "ok", "falla": fallas.ESTADO["tipo"]}


@app.get("/cuentas/{id_cuenta}")
def obtener(id_cuenta: str):
    c = CUENTAS.get(id_cuenta)
    if not c:
        log.error("cuenta no encontrada id=%s", id_cuenta)
        raise HTTPException(404, "cuenta no encontrada")
    log.info("consulta de saldo id=%s", id_cuenta)
    return {"id": id_cuenta, **c}


@app.post("/cuentas/{id_cuenta}/debitar")
def debitar(id_cuenta: str, m: Monto):
    c = CUENTAS.get(id_cuenta)
    if not c:
        raise HTTPException(404, "cuenta no encontrada")
    if c["saldo"] < m.monto:
        log.error("saldo insuficiente id=%s saldo=%.2f monto=%.2f", id_cuenta, c["saldo"], m.monto)
        raise HTTPException(409, "saldo insuficiente")
    c["saldo"] = round(c["saldo"] - m.monto, 2)
    log.info("debito id=%s monto=%.2f", id_cuenta, m.monto)
    return {"id": id_cuenta, "saldo": c["saldo"]}


@app.post("/cuentas/{id_cuenta}/acreditar")
def acreditar(id_cuenta: str, m: Monto):
    c = CUENTAS.get(id_cuenta)
    if not c:
        raise HTTPException(404, "cuenta no encontrada")
    c["saldo"] = round(c["saldo"] + m.monto, 2)
    log.info("credito id=%s monto=%.2f", id_cuenta, m.monto)
    return {"id": id_cuenta, "saldo": c["saldo"]}


@app.post("/falla")
def activar_falla(f: Falla):
    fallas.activar(f.tipo, f.parametros)
    return fallas.ESTADO


@app.get("/falla")
def estado_falla():
    return fallas.ESTADO


@app.delete("/falla")
def limpiar_falla():
    fallas.limpiar()
    return fallas.ESTADO


# Se instrumenta al final para que el middleware de OpenTelemetry quede por fuera del middleware de fallas
# y los logs emitidos allí lleven trace_id.
telemetria.instrumentar_app(app)
```

## Anexo: `services/transferencias/app.py`

```python
# -*- coding: utf-8 -*-
"""Microservicio 'transferencias': orquesta una transferencia consultando y actualizando 'cuentas'."""
import logging
import os
import sys
import time

sys.path.insert(0, "/app")
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from common import fallas, telemetria

SERVICIO = "transferencias"
meter = telemetria.configurar(SERVICIO)
metricas = telemetria.Metricas(meter, SERVICIO)
log = logging.getLogger(SERVICIO)
app = FastAPI(title="transferencias")

CUENTAS_URL = os.getenv("CUENTAS_URL", "http://cuentas:8000")
CUENTAS_URL_ROTA = "http://cuentas-inexistente:9"   # destino inalcanzable para la falla 'dependencia'


class Transferencia(BaseModel):
    origen: str
    destino: str
    monto: float


class Falla(BaseModel):
    tipo: str
    parametros: dict = {}


@app.middleware("http")
async def middleware(request: Request, call_next):
    inicio = time.perf_counter()
    ruta = request.url.path
    forzado = None
    if not ruta.startswith("/falla") and ruta != "/salud":
        forzado = await fallas.aplicar_en_solicitud()
    if forzado:
        log.error("falla inyectada: respuesta %s forzada en %s", forzado, ruta)
        resp = JSONResponse({"error": "falla interna simulada"}, status_code=forzado)
    else:
        resp = await call_next(request)
    metricas.registrar(ruta.split("/")[1] if "/" in ruta else ruta, resp.status_code, time.perf_counter() - inicio)
    return resp


def base_cuentas() -> str:
    return CUENTAS_URL_ROTA if fallas.dependencia_rota() else CUENTAS_URL


@app.get("/salud")
def salud():
    return {"servicio": SERVICIO, "estado": "ok", "falla": fallas.ESTADO["tipo"]}


@app.post("/transferencias")
async def transferir(t: Transferencia):
    base = base_cuentas()
    async with httpx.AsyncClient(timeout=3.0) as cli:
        try:
            r = await cli.get(f"{base}/cuentas/{t.origen}")
            if r.status_code >= 500:
                log.error("cuentas respondio %s al consultar %s", r.status_code, t.origen)
                raise HTTPException(502, "error en servicio cuentas")
            if r.status_code == 404:
                raise HTTPException(404, "cuenta origen no existe")
            if r.json()["saldo"] < t.monto:
                log.error("transferencia rechazada por saldo origen=%s monto=%.2f", t.origen, t.monto)
                raise HTTPException(409, "saldo insuficiente")
            d = await cli.post(f"{base}/cuentas/{t.origen}/debitar", json={"monto": t.monto})
            if d.status_code != 200:
                log.error("debito fallo codigo=%s origen=%s", d.status_code, t.origen)
                raise HTTPException(502, "no se pudo debitar")
            a = await cli.post(f"{base}/cuentas/{t.destino}/acreditar", json={"monto": t.monto})
            if a.status_code != 200:
                log.error("credito fallo codigo=%s destino=%s; se revierte el debito", a.status_code, t.destino)
                await cli.post(f"{base}/cuentas/{t.origen}/acreditar", json={"monto": t.monto})
                raise HTTPException(502, "no se pudo acreditar")
        except httpx.HTTPError as e:
            log.error("error de conexion con cuentas (%s): %s", base, e.__class__.__name__)
            raise HTTPException(503, "servicio cuentas no disponible")
    log.info("transferencia ok origen=%s destino=%s monto=%.2f", t.origen, t.destino, t.monto)
    return {"estado": "ok", "origen": t.origen, "destino": t.destino, "monto": t.monto}


@app.post("/falla")
def activar_falla(f: Falla):
    fallas.activar(f.tipo, f.parametros)
    return fallas.ESTADO


@app.get("/falla")
def estado_falla():
    return fallas.ESTADO


@app.delete("/falla")
def limpiar_falla():
    fallas.limpiar()
    return fallas.ESTADO


# Se instrumenta al final para que el middleware de OpenTelemetry quede por fuera del middleware de fallas
# y los logs emitidos allí lleven trace_id.
telemetria.instrumentar_app(app)
```

## Anexo: `services/tests/test_servicios.py`

```python
# -*- coding: utf-8 -*-
"""
Pruebas unitarias e integración ligera de los microservicios (sin OpenTelemetry, sin Docker).
Ejecutar desde la carpeta services/:   OTEL_ENABLED=0 python3 -m pytest -q tests
"""
import os
import sys

os.environ["OTEL_ENABLED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import importlib.util

from fastapi.testclient import TestClient


def cargar(nombre):
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), nombre, "app.py")
    spec = importlib.util.spec_from_file_location(f"app_{nombre}", ruta)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


cuentas = cargar("cuentas")
cli = TestClient(cuentas.app)


def test_salud():
    r = cli.get("/salud"); assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_consulta_y_movimientos():
    saldo = cli.get("/cuentas/C0001").json()["saldo"]
    assert cli.post("/cuentas/C0001/debitar", json={"monto": 10}).json()["saldo"] == round(saldo - 10, 2)
    assert cli.post("/cuentas/C0001/acreditar", json={"monto": 10}).json()["saldo"] == round(saldo, 2)


def test_saldo_insuficiente_y_cuenta_inexistente():
    assert cli.post("/cuentas/C0001/debitar", json={"monto": 10 ** 9}).status_code == 409
    assert cli.get("/cuentas/NOEXISTE").status_code == 404


def test_falla_error_fuerza_500_y_se_limpia():
    cli.post("/falla", json={"tipo": "error", "parametros": {"proporcion": 1.0}})
    assert cli.get("/cuentas/C0002").status_code == 500
    cli.delete("/falla")
    assert cli.get("/cuentas/C0002").status_code == 200


def test_falla_latencia_retrasa():
    import time
    cli.post("/falla", json={"tipo": "latencia", "parametros": {"ms": 300}})
    t = time.perf_counter(); cli.get("/cuentas/C0003"); dt = time.perf_counter() - t
    cli.delete("/falla")
    assert dt >= 0.3


def test_transferencias_dependencia_caida():
    """Con la dependencia rota, transferencias debe responder 503 y registrar el error de conexión."""
    trans = cargar("transferencias")
    c = TestClient(trans.app)
    c.post("/falla", json={"tipo": "dependencia", "parametros": {}})
    r = c.post("/transferencias", json={"origen": "C0001", "destino": "C0002", "monto": 5})
    c.delete("/falla")
    assert r.status_code == 503
```

## Anexo: `experimento/config.py`

```python
# -*- coding: utf-8 -*-
"""Direcciones de la pila (Docker Compose local) y parámetros del experimento."""
import os

URL = {
    "cuentas": os.getenv("URL_CUENTAS", "http://localhost:8001"),
    "transferencias": os.getenv("URL_TRANSFERENCIAS", "http://localhost:8002"),
    "prometheus": os.getenv("URL_PROMETHEUS", "http://localhost:9090"),
    "alertmanager": os.getenv("URL_ALERTMANAGER", "http://localhost:9093"),
    "loki": os.getenv("URL_LOKI", "http://localhost:3100"),
    "tempo": os.getenv("URL_TEMPO", "http://localhost:3200"),
}
SERVICIOS = ["cuentas", "transferencias"]

# Fallas: tipo -> (servicio donde se inyecta, servicio responsable esperado, parámetros)
FALLAS = {
    "latencia":    {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"ms": 1500}},
    "error":       {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"proporcion": 0.5}},
    "recursos":    {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"modo": "cpu", "hilos": 4}},
    "dependencia": {"inyectar_en": "transferencias", "responsable": "cuentas", "parametros": {}},
}
UMBRAL_LATENCIA_MS = 500          # mismo umbral que las reglas de alerta
TIMEOUT_DETECCION_S = 180
TIMEOUT_LOCALIZACION_S = 120
DURACION_FALLA_S = 150            # la falla permanece activa este tiempo como máximo
ENFRIAMIENTO_S = 90               # espera hasta volver a la línea base entre corridas
```

## Anexo: `experimento/inyector.py`

```python
# -*- coding: utf-8 -*-
"""Activa y limpia fallas en los microservicios. t0 es el instante de activación registrado aquí (un solo reloj)."""
import time
import requests
from config import FALLAS, SERVICIOS, URL


def activar(tipo: str) -> float:
    f = FALLAS[tipo]
    t0 = time.time()
    r = requests.post(f"{URL[f['inyectar_en']]}/falla", json={"tipo": tipo, "parametros": f["parametros"]}, timeout=5)
    r.raise_for_status()
    return t0


def limpiar():
    for s in SERVICIOS:
        try:
            requests.delete(f"{URL[s]}/falla", timeout=5)
        except requests.RequestException:
            pass


def estado():
    return {s: requests.get(f"{URL[s]}/falla", timeout=5).json() for s in SERVICIOS}
```

## Anexo: `experimento/deteccion.py`

```python
# -*- coding: utf-8 -*-
"""t1 = instante en que Alertmanager registra la primera alerta activa de la condición (A o B) posterior a t0."""
import time
import re
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import requests
from config import URL


def _epoch(rfc3339: str) -> float:
    """Convierte el startsAt de Alertmanager (RFC 3339, con 'Z' y hasta 9 decimales) a época Unix. Python 3.9 no lo hace solo."""
    m = re.match(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$", rfc3339.strip())
    if not m:
        raise ValueError("fecha no reconocida: " + rfc3339)
    base, frac, tz = m.groups()
    dt = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S").replace(microsecond=int((frac or "0")[:6].ljust(6, "0")))
    desfase = 0 if tz == "Z" else (1 if tz[0] == "+" else -1) * (int(tz[1:3]) * 3600 + int(tz[4:6]) * 60)
    return (dt - timedelta(seconds=desfase)).replace(tzinfo=timezone.utc).timestamp()


def alertas_activas():
    r = requests.get(f"{URL['alertmanager']}/api/v2/alerts", params={"active": "true", "silenced": "false"}, timeout=5)
    r.raise_for_status()
    return r.json()


def primera_alerta(condicion: str, t0: float) -> Optional[Tuple[float, str, str]]:
    """Devuelve (t1, nombre_alerta, tipo_sugerido) de la alerta más temprana con startsAt >= t0 - 1 s."""
    mejor = None
    for a in alertas_activas():
        lab = a.get("labels", {})
        if lab.get("condicion") != condicion:
            continue
        t1 = _epoch(a["startsAt"])
        if t1 < t0 - 1:
            continue
        if mejor is None or t1 < mejor[0]:
            mejor = (t1, lab.get("alertname", ""), lab.get("tipo_sugerido", ""))
    return mejor


def esperar_deteccion(condicion: str, t0: float, timeout: float):
    fin = time.time() + timeout
    while time.time() < fin:
        res = primera_alerta(condicion, t0)
        if res:
            return res
        time.sleep(1)
    return None


def sin_alertas_activas(timeout: float = 120) -> bool:
    fin = time.time() + timeout
    while time.time() < fin:
        if not alertas_activas():
            return True
        time.sleep(3)
    return False
```

## Anexo: `experimento/localizador.py`

```python
# -*- coding: utf-8 -*-
"""
Procedimientos deterministas de localización (t2) y diagnóstico (t3). Ninguno depende de un analista humano.

Condición A (independiente): consulta Prometheus, Loki y Tempo por separado, SIN unir por trace_id, y decide
por votación con prioridad fija métricas > logs > trazas. Representa el flujo con herramientas en silos.

Condición B (correlacionada): parte del trace_id de la evidencia, recupera la traza completa en Tempo, identifica
el span más profundo con error o mayor latencia, adjunta los logs de ese trace_id y emite el servicio responsable.

Ambas devuelven un ranking de servicios (para A@1, A@3) y un tipo de falla clasificado con las MISMAS reglas.
"""
import re
import time
from typing import Dict, List, Optional, Tuple

import requests
from config import SERVICIOS, TIMEOUT_LOCALIZACION_S, UMBRAL_LATENCIA_MS, URL

# ---------------------------------------------------------------- consultas
def prom(consulta: str, t: Optional[float] = None) -> Dict[str, float]:
    p = {"query": consulta}
    if t:
        p["time"] = t
    r = requests.get(f"{URL['prometheus']}/api/v1/query", params=p, timeout=10).json()
    out = {}
    for s in r.get("data", {}).get("result", []):
        lab = s["metric"]
        svc = lab.get("service_name") or lab.get("service") or lab.get("servicio") or lab.get("server") or "?"
        try:
            v = float(s["value"][1])
        except (ValueError, KeyError):
            continue
        if v == v:  # descarta NaN
            out[svc] = max(out.get(svc, 0.0), v)
    return out


def loki(consulta: str, desde: float, hasta: float, limite: int = 200) -> List[dict]:
    r = requests.get(f"{URL['loki']}/loki/api/v1/query_range",
                     params={"query": consulta, "start": int(desde * 1e9), "end": int(hasta * 1e9), "limit": limite, "direction": "forward"},
                     timeout=10).json()
    filas = []
    for s in r.get("data", {}).get("result", []):
        for ts, linea in s.get("values", []):
            filas.append({"ts": int(ts) / 1e9, "linea": linea, "labels": s.get("stream", {})})
    return sorted(filas, key=lambda x: x["ts"])


def tempo_buscar(traceql: str, desde: float, hasta: float, limite: int = 20) -> List[dict]:
    r = requests.get(f"{URL['tempo']}/api/search", params={"q": traceql, "start": int(desde), "end": int(hasta) + 1, "limit": limite}, timeout=10).json()
    tr = r.get("traces", [])
    return sorted(tr, key=lambda t: int(t.get("startTimeUnixNano", 0)))


def tempo_traza(trace_id: str) -> List[dict]:
    """Devuelve los spans de la traza con servicio, padre, duración, estado, atributos y profundidad."""
    r = requests.get(f"{URL['tempo']}/api/traces/{trace_id}", timeout=10)
    if r.status_code != 200:
        return []
    spans = []
    for b in r.json().get("batches", []):
        svc = "?"
        for a in b.get("resource", {}).get("attributes", []):
            if a.get("key") == "service.name":
                svc = a["value"].get("stringValue", "?")
        for ss in b.get("scopeSpans", []):
            for sp in ss.get("spans", []):
                attrs = {a["key"]: list(a.get("value", {}).values())[0] if a.get("value") else None for a in sp.get("attributes", [])}
                spans.append({
                    "id": sp.get("spanId"), "padre": sp.get("parentSpanId", ""), "servicio": svc, "nombre": sp.get("name", ""),
                    "kind": sp.get("kind", 0),
                    "inicio": int(sp.get("startTimeUnixNano", 0)), "fin": int(sp.get("endTimeUnixNano", 0)),
                    "error": (sp.get("status", {}).get("code") == 2) or (str(sp.get("status", {}).get("code")) == "STATUS_CODE_ERROR"),
                    "attrs": attrs,
                })
    por_id = {s["id"]: s for s in spans}
    for s in spans:
        d, p = 0, s["padre"]
        while p and p in por_id:
            d += 1
            p = por_id[p]["padre"]
        s["profundidad"] = d
        s["duracion_ms"] = (s["fin"] - s["inicio"]) / 1e6
    return spans


# ---------------------------------------------------------------- clasificación común (t3)
def clasificar(evidencia: dict) -> str:
    """Reglas idénticas para A y B, en orden de especificidad:
    1) recursos: CPU o memoria del servicio por encima del umbral de alerta.
    2) dependencia: fallo de CONEXIÓN (ConnectError, host inexistente, conexión rechazada); un timeout no cuenta,
       porque también lo produce un servicio saturado o lento.
    3) error: respuestas HTTP 5xx distintas de 503.
    4) latencia: duración por encima del umbral sin errores.
    evidencia: {'mensajes': [...], 'codigo': int|None, 'latencia_ms': float|None, 'cpu': float|None, 'mem': float|None, 'conexion': bool}"""
    texto = " ".join(str(m) for m in evidencia.get("mensajes", [])).lower()
    if (evidencia.get("cpu") or 0) > 80 or (evidencia.get("mem") or 0) > 350:
        return "recursos"
    if evidencia.get("conexion") or "connecterror" in texto or "inexistente" in texto or "connection refused" in texto or "name or service not known" in texto:
        return "dependencia"
    cod = evidencia.get("codigo")
    if cod and 500 <= int(cod) < 600 and int(cod) != 503:
        return "error"
    if "falla inyectada: respuesta 5" in texto or "respondio 5" in texto:
        return "error"
    if (evidencia.get("latencia_ms") or 0) > UMBRAL_LATENCIA_MS:
        return "latencia"
    if "timeout" in texto or "readtimeout" in texto:
        return "latencia"
    return "desconocido"


def _recursos(t: float) -> Tuple[Dict[str, float], Dict[str, float]]:
    return prom("banco_proceso_cpu_porcentaje", t), prom("banco_proceso_memoria_mb", t)


# ---------------------------------------------------------------- CONDICIÓN A
def procedimiento_A(t0: float, inicio: float) -> dict:
    """Silos: cada backend vota por un servicio; sin unir por trace_id. Reintenta hasta tener evidencia."""
    fin = time.time() + TIMEOUT_LOCALIZACION_S
    while True:
        ahora = time.time()
        votos: Dict[str, float] = {}
        evidencia = {"mensajes": [], "codigo": None, "latencia_ms": None, "cpu": None, "mem": None, "conexion": False}
        # 1) Métricas: servicio con mayor p95 y mayor tasa 5xx (agregado por servicio)
        p95 = prom("histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[30s])))", ahora)
        err = prom('sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[30s])) / sum by (service_name) (rate(banco_http_solicitudes_total[30s]))', ahora)
        cpu, mem = _recursos(ahora)
        cand_m = None
        if p95 and max(p95.values()) > UMBRAL_LATENCIA_MS:
            cand_m = max(p95, key=p95.get); evidencia["latencia_ms"] = p95[cand_m]
        if err and max(err.values()) > 0.05:
            cand_m = max(err, key=err.get); evidencia["codigo"] = 500
        if cpu and max(cpu.values()) > 80:
            cand_m = max(cpu, key=cpu.get); evidencia["cpu"] = cpu[cand_m]
        if mem and max(mem.values()) > 350:
            cand_m = max(mem, key=mem.get); evidencia["mem"] = mem[cand_m]
        if cand_m:
            votos[cand_m] = votos.get(cand_m, 0) + 3          # prioridad: métricas
        # 2) Logs: servicio del primer log de error posterior a t0 (sin trace_id)
        filas = loki('{service_name=~".+"} | severity_text=~"ERROR|Error|error"', t0, ahora, 50)
        if filas:
            svc_l = filas[0]["labels"].get("service_name", "?")
            votos[svc_l] = votos.get(svc_l, 0) + 2
            evidencia["mensajes"] += [f["linea"] for f in filas[:5]]
        # 3) Trazas: servicio raíz de la primera traza con error (lo que ve un buscador de trazas sin correlación)
        trazas = tempo_buscar("{ status = error }", t0, ahora, 10) or tempo_buscar("{ duration > %dms }" % UMBRAL_LATENCIA_MS, t0, ahora, 10)
        if trazas:
            svc_t = trazas[0].get("rootServiceName", "?")
            votos[svc_t] = votos.get(svc_t, 0) + 1
        if votos:
            ranking = [s for s, _ in sorted(votos.items(), key=lambda kv: -kv[1])]
            t2 = time.time()
            tipo = clasificar(evidencia)
            t3 = time.time()
            return {"ranking": ranking, "t2": t2, "t3": t3, "tipo": tipo, "evidencia": {k: v for k, v in evidencia.items() if k != "mensajes"}}
        if time.time() > fin:
            return {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}
        time.sleep(2)


# ---------------------------------------------------------------- CONDICIÓN B
def _servicio_destino(span: dict) -> Optional[str]:
    """En un span cliente con error, el responsable es el servicio destino (por URL o peer)."""
    url = str(span["attrs"].get("http.url") or span["attrs"].get("url.full") or span["attrs"].get("server.address") or "")
    for s in SERVICIOS:
        if s in url:
            return s
    return None


def procedimiento_B(t0: float, inicio: float) -> dict:
    """Correlación: trace_id -> traza completa -> span responsable -> logs del mismo trace_id."""
    fin = time.time() + TIMEOUT_LOCALIZACION_S
    while True:
        ahora = time.time()
        trace_id = None
        # Fuente del trace_id: logs de error con metadato trace_id, o búsqueda TraceQL
        filas = loki('{service_name=~".+"} | severity_text=~"ERROR|Error|error"', t0, ahora, 50)
        for f in filas:
            tid = f["labels"].get("trace_id") or f["labels"].get("traceid")
            if not tid:
                m = re.search(r"trace_id=([0-9a-f]{32})", f["linea"])
                tid = m.group(1) if m else None
            if tid and tid != "0" * 32:
                trace_id = tid; break
        if not trace_id:
            trazas = tempo_buscar("{ status = error }", t0, ahora, 10) or tempo_buscar("{ duration > %dms }" % UMBRAL_LATENCIA_MS, t0, ahora, 10)
            if trazas:
                trace_id = trazas[0]["traceID"]
        spans = tempo_traza(trace_id) if trace_id else []
        if spans:
            con_error = [s for s in spans if s["error"]]
            if con_error:
                # span más profundo con error; si es un span cliente, el responsable es el destino
                sp = sorted(con_error, key=lambda s: (-s["profundidad"], -s["duracion_ms"]))[0]
                destino = _servicio_destino(sp) if str(sp["kind"]) in ("3", "SPAN_KIND_CLIENT") else None
                responsable = destino or sp["servicio"]
                conexion = bool(destino) and not any(s["servicio"] == destino for s in spans) and "timeout" not in str(sp["attrs"]).lower()
            else:
                sp = sorted(spans, key=lambda s: (-s["duracion_ms"], -s["profundidad"]))[0]
                # con latencia, el responsable es el servicio cuyo span propio (excluyendo hijos) consume más tiempo
                propio = {}
                for s in spans:
                    hijos = sum(h["duracion_ms"] for h in spans if h["padre"] == s["id"])
                    propio[s["servicio"]] = max(propio.get(s["servicio"], 0), s["duracion_ms"] - hijos)
                responsable = max(propio, key=propio.get)
                conexion = False
            orden = sorted({s["servicio"] for s in spans} | ({responsable}), key=lambda v: (v != responsable, v))
            logs_traza = loki('{service_name=~".+"} | trace_id="%s"' % trace_id, t0 - 5, ahora, 50)
            cpu, mem = _recursos(ahora)
            evidencia = {
                "mensajes": [f["linea"] for f in logs_traza[:10]],
                "codigo": sp["attrs"].get("http.status_code") or sp["attrs"].get("http.response.status_code"),
                "latencia_ms": sp["duracion_ms"], "cpu": cpu.get(responsable), "mem": mem.get(responsable), "conexion": conexion,
            }
            t2 = time.time()
            tipo = clasificar(evidencia)
            t3 = time.time()
            return {"ranking": orden, "t2": t2, "t3": t3, "tipo": tipo, "trace_id": trace_id,
                    "evidencia": {k: v for k, v in evidencia.items() if k != "mensajes"}}
        if time.time() > fin:
            return {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "trace_id": trace_id, "evidencia": {}}
        time.sleep(2)
```

## Anexo: `experimento/corrida.py`

```python
# -*- coding: utf-8 -*-
"""
Ejecuta el plan: por cada corrida inyecta la falla (t0), espera la detección de A y de B (t1), lanza los dos
procedimientos de localización sobre la MISMA telemetría (diseño pareado) y registra t2, t3, ranking y tipo.
Uso:  python3 corrida.py --plan resultados/plan.csv --salida resultados/resultados.csv [--desde 1] [--hasta 8]
Requiere la pila levantada y la carga de fondo corriendo (scripts/carga.sh).
"""
import argparse
import csv
import json
import os
import threading
import time

import deteccion
import inyector
import localizador
from config import DURACION_FALLA_S, ENFRIAMIENTO_S, FALLAS, TIMEOUT_DETECCION_S

COLUMNAS = ["corrida", "tipo_falla", "repeticion", "responsable", "t0", "t1_A", "t1_B", "alerta_A", "alerta_B",
            "t2_A", "t2_B", "t3_A", "t3_B", "ranking_A", "ranking_B", "tipo_A", "tipo_B", "acierto_A", "acierto_B",
            "acierto_tipo_A", "acierto_tipo_B", "trace_id_B", "evidencia_A", "evidencia_B"]


def ejecutar(fila: dict) -> dict:
    tipo, responsable = fila["tipo_falla"], fila["responsable"]
    inyector.limpiar()
    if not deteccion.sin_alertas_activas(ENFRIAMIENTO_S + 120):
        print("  aviso: quedaban alertas activas al iniciar la corrida")
    time.sleep(ENFRIAMIENTO_S)
    t0 = inyector.activar(tipo)
    print(f"  t0={t0:.1f} falla={tipo} en {FALLAS[tipo]['inyectar_en']}")
    res = {"A": None, "B": None}

    def rama(cond):
        det = deteccion.esperar_deteccion(cond, t0, TIMEOUT_DETECCION_S)
        res[cond] = {"det": det, "loc": {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}}
        t1 = det[0] if det else None
        try:
            loc = (localizador.procedimiento_A if cond == "A" else localizador.procedimiento_B)(t0, t1 or time.time())
        except Exception as e:                      # se registra el fallo del procedimiento sin perder la detección
            loc = {"ranking": [], "t2": None, "t3": None, "tipo": "error_procedimiento", "evidencia": {"excepcion": repr(e)}}
        res[cond]["loc"] = loc

    hilos = [threading.Thread(target=rama, args=(c,)) for c in ("A", "B")]
    for h in hilos: h.start()
    for h in hilos: h.join(timeout=DURACION_FALLA_S + TIMEOUT_DETECCION_S)
    inyector.limpiar()

    salida = {"corrida": fila["corrida"], "tipo_falla": tipo, "repeticion": fila["repeticion"], "responsable": responsable, "t0": t0}
    for c in ("A", "B"):
        r = res[c] or {"det": None, "loc": {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}}
        det, loc = r["det"], r["loc"]
        salida[f"t1_{c}"] = det[0] if det else ""
        salida[f"alerta_{c}"] = det[1] if det else ""
        salida[f"t2_{c}"] = loc["t2"] or ""
        salida[f"t3_{c}"] = loc["t3"] or ""
        salida[f"ranking_{c}"] = "|".join(loc["ranking"])
        salida[f"tipo_{c}"] = loc["tipo"]
        salida[f"acierto_{c}"] = int(bool(loc["ranking"]) and loc["ranking"][0] == responsable)
        salida[f"acierto_tipo_{c}"] = int(loc["tipo"] == tipo)
        salida[f"evidencia_{c}"] = json.dumps(loc.get("evidencia", {}), ensure_ascii=False)
    salida["trace_id_B"] = (res["B"] or {}).get("loc", {}).get("trace_id", "") or ""
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="resultados/plan.csv")
    ap.add_argument("--salida", default="resultados/resultados.csv")
    ap.add_argument("--desde", type=int, default=1)
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    a = ap.parse_args()
    plan = [f for f in csv.DictReader(open(a.plan)) if a.desde <= int(f["corrida"]) <= a.hasta]
    nuevo = not os.path.exists(a.salida)
    with open(a.salida, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        for fila in plan:
            print(f"corrida {fila['corrida']}/{len(plan)} [{fila['tipo_falla']}]")
            r = ejecutar(fila)
            w.writerow(r); f.flush()
            td = lambda c: (float(r[f"t1_{c}"]) - r["t0"]) if r[f"t1_{c}"] != "" else None
            print(f"  TD_A={td('A')} TD_B={td('B')} rankA={r['ranking_A']} rankB={r['ranking_B']} tipoA={r['tipo_A']} tipoB={r['tipo_B']}")
    inyector.limpiar()


if __name__ == "__main__":
    main()
```

## Anexo: `experimento/plan_experimental.py`

```python
# -*- coding: utf-8 -*-
"""Genera el plan de corridas: tipos de falla × repeticiones en orden aleatorio con semilla documentada (plan.csv)."""
import argparse
import csv
import random

from config import FALLAS

ap = argparse.ArgumentParser()
ap.add_argument("--repeticiones", type=int, default=15, help="mínimo 15 por celda, objetivo 30 (tesis, 1.2.3)")
ap.add_argument("--semilla", type=int, default=2026)
ap.add_argument("--salida", default="resultados/plan.csv")
a = ap.parse_args()

corridas = [(tipo, i + 1) for tipo in FALLAS for i in range(a.repeticiones)]
random.Random(a.semilla).shuffle(corridas)
with open(a.salida, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["corrida", "tipo_falla", "repeticion", "inyectar_en", "responsable"])
    for n, (tipo, rep) in enumerate(corridas, 1):
        w.writerow([n, tipo, rep, FALLAS[tipo]["inyectar_en"], FALLAS[tipo]["responsable"]])
print(f"plan de {len(corridas)} corridas escrito en {a.salida} (semilla {a.semilla})")
```

## Anexo: `experimento/analisis.py`

```python
# -*- coding: utf-8 -*-
"""
Calcula los indicadores de la Tabla 1 (TD, TL, TTD, PL, A@k) por condición y contrasta H1–H3 con el plan
estadístico de la tesis: Shapiro-Wilk, t pareada o Wilcoxon, d de Cohen / δ de Cliff, reducción relativa con IC 95 %
bootstrap, McNemar para la precisión y análisis estratificado por tipo de falla con corrección de Holm.
Uso: python3 analisis.py --entrada resultados/resultados.csv --salida resultados/informe_analisis.md
"""
import argparse
import math

import numpy as np
import pandas as pd
from scipy import stats


def cliff_delta(x, y):
    x, y = np.asarray(x), np.asarray(y)
    mayor = sum((xi > y).sum() for xi in x); menor = sum((xi < y).sum() for xi in x)
    return (mayor - menor) / (len(x) * len(y))


def bootstrap_reduccion(a, b, n=5000, semilla=2026):
    """Reducción relativa media (A→B) en % con IC 95 % por bootstrap pareado."""
    rng = np.random.default_rng(semilla); a, b = np.asarray(a), np.asarray(b); idx = np.arange(len(a)); vals = []
    for _ in range(n):
        s = rng.choice(idx, len(idx), replace=True)
        if a[s].mean() > 0:
            vals.append(100 * (a[s].mean() - b[s].mean()) / a[s].mean())
    return (100 * (a.mean() - b.mean()) / a.mean(), np.percentile(vals, 2.5), np.percentile(vals, 97.5))


def contraste_pareado(a, b):
    d = np.asarray(a) - np.asarray(b)
    if len(d) < 3:
        return {"n": len(d), "prueba": "insuficiente", "p": float("nan")}
    normal = stats.shapiro(d).pvalue > 0.05 if len(d) <= 5000 else True
    if normal:
        t = stats.ttest_rel(a, b, alternative="greater"); prueba, p = "t pareada (unilateral)", t.pvalue
        efecto = d.mean() / d.std(ddof=1) if d.std(ddof=1) > 0 else float("nan"); nombre = "d_z de Cohen"
    else:
        wz = stats.wilcoxon(a, b, alternative="greater", zero_method="wilcox"); prueba, p = "Wilcoxon (unilateral)", wz.pvalue
        efecto = cliff_delta(a, b); nombre = "δ de Cliff"
    return {"n": len(d), "prueba": prueba, "p": p, "normal": normal, "efecto": efecto, "nombre_efecto": nombre}


def mcnemar(a, b):
    """a, b: vectores 0/1 pareados (acierto A, acierto B). Prueba exacta binomial sobre discordantes."""
    a, b = np.asarray(a), np.asarray(b); n01 = int(((a == 0) & (b == 1)).sum()); n10 = int(((a == 1) & (b == 0)).sum())
    if n01 + n10 == 0:
        return {"n01": n01, "n10": n10, "p": 1.0}
    return {"n01": n01, "n10": n10, "p": stats.binomtest(min(n01, n10), n01 + n10, 0.5).pvalue}


def a_at_k(rankings, responsable, k):
    ok = 0; n = 0
    for r, resp in zip(rankings, responsable):
        n += 1; ok += int(resp in [x for x in str(r).split("|") if x][:k])
    return 100 * ok / n if n else float("nan")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--entrada", default="resultados/resultados.csv"); ap.add_argument("--salida", default="resultados/informe_analisis.md")
    a = ap.parse_args()
    df = pd.read_csv(a.entrada)
    for c in ["t0", "t1_A", "t1_B", "t2_A", "t2_B", "t3_A", "t3_B"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("A", "B"):
        df[f"TD_{c}"] = df[f"t1_{c}"] - df["t0"]; df[f"TL_{c}"] = df[f"t2_{c}"] - df[f"t1_{c}"]; df[f"TTD_{c}"] = df[f"t3_{c}"] - df["t0"]
    L = [f"# Informe de análisis ({len(df)} corridas, {df['tipo_falla'].nunique()} tipos de falla)\n"]
    L.append("Diseño pareado: cada corrida aporta una medición A y una B sobre la misma telemetría.\n")
    L.append("## 1. Descriptivos por condición\n\n| Indicador | Condición | n | media | mediana | DE | mín | máx |\n|---|---|---|---|---|---|---|---|")
    for ind in ["TD", "TL", "TTD"]:
        for c in ("A", "B"):
            s = df[f"{ind}_{c}"].dropna()
            L.append(f"| {ind} (s) | {c} | {len(s)} | {s.mean():.2f} | {s.median():.2f} | {s.std(ddof=1):.2f} | {s.min():.2f} | {s.max():.2f} |" if len(s) else f"| {ind} | {c} | 0 | | | | | |")
    for c in ("A", "B"):
        L.append(f"| PL (%) | {c} | {len(df)} | {100 * df[f'acierto_{c}'].mean():.1f} | | | | |")
        L.append(f"| A@1 / A@3 (%) | {c} | {len(df)} | {a_at_k(df[f'ranking_{c}'], df['responsable'], 1):.1f} / {a_at_k(df[f'ranking_{c}'], df['responsable'], 3):.1f} | | | | |")
        L.append(f"| Acierto de tipo de falla (%) | {c} | {len(df)} | {100 * df[f'acierto_tipo_{c}'].mean():.1f} | | | | |")
    L.append(f"\nDetecciones no logradas (timeout): A={int(df['TD_A'].isna().sum())}, B={int(df['TD_B'].isna().sum())}; localizaciones sin evidencia: A={int(df['t2_A'].isna().sum())}, B={int(df['t2_B'].isna().sum())}.\n")
    L.append("## 2. Contrastes de hipótesis (global)\n\n| Hipótesis | Indicador | n pares | Prueba | p | Efecto | Reducción A→B % [IC 95 %] |\n|---|---|---|---|---|---|---|")
    hip = {"H1": "TD", "H2": "TL", "H3": "TTD"}
    for h, ind in hip.items():
        par = df[[f"{ind}_A", f"{ind}_B"]].dropna()
        if len(par) >= 3:
            r = contraste_pareado(par[f"{ind}_A"], par[f"{ind}_B"]); red = bootstrap_reduccion(par[f"{ind}_A"], par[f"{ind}_B"])
            L.append(f"| {h} | {ind} | {r['n']} | {r['prueba']} | {r['p']:.4f} | {r['nombre_efecto']} = {r['efecto']:.2f} | {red[0]:.1f} [{red[1]:.1f}, {red[2]:.1f}] |")
        else:
            L.append(f"| {h} | {ind} | {len(par)} | insuficiente | | | |")
    m = mcnemar(df["acierto_A"], df["acierto_B"])
    L.append(f"| H3 | PL | {len(df)} | McNemar exacto (discordantes A→B: {m['n10']} vs B→A: {m['n01']}) | {m['p']:.4f} | Δ PL = {100 * (df['acierto_B'].mean() - df['acierto_A'].mean()):.1f} pp | |")
    L.append("\n## 3. Análisis estratificado por tipo de falla (corrección de Holm por 4 comparaciones)\n")
    for ind in ["TD", "TL", "TTD"]:
        L.append(f"\n### {ind}\n\n| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |\n|---|---|---|---|---|---|---|---|")
        filas = []
        for tipo, g in df.groupby("tipo_falla"):
            par = g[[f"{ind}_A", f"{ind}_B"]].dropna()
            if len(par) >= 3:
                r = contraste_pareado(par[f"{ind}_A"], par[f"{ind}_B"]); red = bootstrap_reduccion(par[f"{ind}_A"], par[f"{ind}_B"])
                filas.append([tipo, len(par), par[f"{ind}_A"].mean(), par[f"{ind}_B"].mean(), r["prueba"], r["p"], red[0]])
            else:
                filas.append([tipo, len(par), float("nan"), float("nan"), "insuficiente", float("nan"), float("nan")])
        ps = [f[5] for f in filas if not math.isnan(f[5])]
        if ps:
            orden = np.argsort(ps); ajust = [None] * len(ps); m_ = len(ps); prev = 0
            for rank, i in enumerate(orden):
                ajust[i] = min(1.0, max(prev, ps[i] * (m_ - rank))); prev = ajust[i]
            it = iter(ajust)
            for f in filas:
                f.append(next(it) if not math.isnan(f[5]) else float("nan"))
        else:
            for f in filas: f.append(float("nan"))
        for f in filas:
            L.append(f"| {f[0]} | {f[1]} | {f[2]:.2f} | {f[3]:.2f} | {f[4]} | {f[5]:.4f} | {f[7]:.4f} | {f[6]:.1f} |")
    L.append("\n## 4. Lectura\n\n- H1–H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no incluye 0.\n- Reportar siempre el tamaño del efecto y la reducción relativa: es lo que responde \"en qué medida\".\n- La resolución de scrape (5 s) es el límite inferior de TD; diferencias menores no son interpretables.\n")
    open(a.salida, "w", encoding="utf-8").write("\n".join(L)); print("\n".join(L[:14])); print(f"\n... informe completo en {a.salida}")


if __name__ == "__main__":
    main()
```

## Anexo: `experimento/muestrear_stats.py`

```python
# -*- coding: utf-8 -*-
"""Muestrea CPU y memoria de los contenedores de la aplicación con `docker stats` (para la sobrecarga, OE4)."""
import argparse
import csv
import json
import subprocess
import time

ap = argparse.ArgumentParser(); ap.add_argument("--salida", required=True); ap.add_argument("--segundos", type=int, default=720); ap.add_argument("--cada", type=int, default=5)
ap.add_argument("--contenedores", default="cuentas,transferencias")
a = ap.parse_args()
nombres = a.contenedores.split(",")
fin = time.time() + a.segundos
with open(a.salida, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ts", "contenedor", "cpu_pct", "mem_mb"])
    while time.time() < fin:
        out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{json .}}"], capture_output=True, text=True).stdout
        ts = time.time()
        for linea in out.splitlines():
            try:
                j = json.loads(linea)
            except json.JSONDecodeError:
                continue
            nombre = j.get("Name", "")
            if any(n in nombre for n in nombres):
                cpu = float(j["CPUPerc"].rstrip("%") or 0)
                mem_txt = j["MemUsage"].split("/")[0].strip()
                mult = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "kB": 1 / 1000, "MB": 1, "GB": 1000}
                mem = next((float(mem_txt[:-len(u)]) * m for u, m in mult.items() if mem_txt.endswith(u)), 0.0)
                w.writerow([f"{ts:.0f}", nombre, cpu, f"{mem:.1f}"])
        f.flush(); time.sleep(a.cada)
```

## Anexo: `experimento/sobrecarga.py`

```python
# -*- coding: utf-8 -*-
"""
Compara C0 (sin OpenTelemetry) y C1 (con OpenTelemetry) bajo la misma carga de k6: Δ CPU, Δ memoria, Δ latencia p95,
Δ throughput, con Welch o Mann-Whitney, IC 95 % bootstrap y contraste de no inferioridad frente al umbral de H4.
Uso: python3 sobrecarga.py --carpeta resultados/sobrecarga
"""
import argparse
import glob
import json
import os
import re

import numpy as np
import pandas as pd
from scipy import stats

UMBRAL = {"cpu_pct": 10, "mem_mb": 10, "p95_ms": 10, "throughput_rps": -5}   # % (H4)


def leer(carpeta, conf):
    filas = []
    for k6 in sorted(glob.glob(os.path.join(carpeta, f"k6_{conf}_*.json"))):
        n = re.search(r"_(\d+)\.json$", k6).group(1); j = json.load(open(k6))["metrics"]
        p95 = j["http_req_duration"]["values"].get("p(95)") or j["http_req_duration"].get("p(95)")
        rps = j["http_reqs"]["values"].get("rate") if "values" in j["http_reqs"] else j["http_reqs"].get("rate")
        st = os.path.join(carpeta, f"stats_{conf}_{n}.csv")
        cpu = mem = np.nan
        if os.path.exists(st):
            s = pd.read_csv(st); s = s[s["ts"] > s["ts"].min() + 120]          # descarta calentamiento
            cpu, mem = s["cpu_pct"].mean(), s["mem_mb"].mean()
        filas.append({"conf": conf, "corrida": int(n), "p95_ms": p95, "throughput_rps": rps, "cpu_pct": cpu, "mem_mb": mem})
    return pd.DataFrame(filas)


def ic_delta(a, b, n=5000):
    rng = np.random.default_rng(2026); v = []
    for _ in range(n):
        x = rng.choice(a, len(a)); y = rng.choice(b, len(b)); v.append(100 * (y.mean() - x.mean()) / x.mean())
    return np.percentile(v, 2.5), np.percentile(v, 97.5)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--carpeta", default="resultados/sobrecarga"); a = ap.parse_args()
    c0, c1 = leer(a.carpeta, "C0"), leer(a.carpeta, "C1")
    print(f"corridas C0={len(c0)} C1={len(c1)}")
    print("| Indicador | media C0 | media C1 | Δ % [IC 95 %] | prueba | p | umbral H4 | no inferioridad |\n|---|---|---|---|---|---|---|---|")
    for ind in ["cpu_pct", "mem_mb", "p95_ms", "throughput_rps"]:
        x, y = c0[ind].dropna().values, c1[ind].dropna().values
        if len(x) < 2 or len(y) < 2:
            print(f"| {ind} | insuficiente |"); continue
        normal = stats.shapiro(x).pvalue > 0.05 and stats.shapiro(y).pvalue > 0.05 if len(x) >= 3 and len(y) >= 3 else False
        if normal:
            p = stats.ttest_ind(x, y, equal_var=False).pvalue; prueba = "Welch"
        else:
            p = stats.mannwhitneyu(x, y).pvalue; prueba = "Mann-Whitney"
        d = 100 * (y.mean() - x.mean()) / x.mean(); lo, hi = ic_delta(x, y)
        u = UMBRAL[ind]
        ok = (hi <= u) if ind != "throughput_rps" else (lo >= u)
        print(f"| {ind} | {x.mean():.2f} | {y.mean():.2f} | {d:+.1f} [{lo:+.1f}, {hi:+.1f}] | {prueba} | {p:.4f} | {u:+d} % | {'sí' if ok else 'no'} |")


if __name__ == "__main__":
    main()
```

## Anexo: `notificador/app.py`

```python
# -*- coding: utf-8 -*-
"""
Notificador de diagnóstico: recibe las alertas de Alertmanager (webhook), ejecuta el procedimiento correlacionado
de localización (condición B) y envía un mensaje con el servicio responsable, el tipo de falla, el trace_id y los
enlaces para revisarlo. Canales: correo (SMTP), Telegram y siempre el archivo /notificaciones/notificaciones.log.
Variables de entorno: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, CORREO_DESTINO, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID,
GRAFANA_URL (por defecto http://localhost:3000).
"""
import json
import logging
import os
import smtplib
import sys
import threading
import time
from datetime import datetime
from email.mime.text import MIMEText

import requests
from fastapi import FastAPI, Request

sys.path.insert(0, "/app")
import localizador   # copia de experimento/localizador.py (mismas reglas que el experimento)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("notificador")
app = FastAPI(title="notificador")
GRAFANA = os.getenv("GRAFANA_URL", "http://localhost:3000")
ARCHIVO = "/notificaciones/notificaciones.log"
_ultimo = {}           # evita repetir el mismo diagnóstico en menos de 2 minutos


def enviar_correo(asunto, cuerpo):
    host, user, pw, dest = os.getenv("SMTP_HOST"), os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"), os.getenv("CORREO_DESTINO")
    if not (host and user and pw and dest):
        return False
    msg = MIMEText(cuerpo, "plain", "utf-8"); msg["Subject"] = asunto; msg["From"] = user; msg["To"] = dest
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as s:
        s.starttls(); s.login(user, pw); s.sendmail(user, [dest], msg.as_string())
    return True


def enviar_telegram(cuerpo):
    tok, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return False
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", json={"chat_id": chat, "text": cuerpo}, timeout=15)
    return True


def diagnosticar(alerta):
    lab = alerta.get("labels", {})
    t0 = time.time() - 120           # ventana de evidencia: últimos 2 minutos
    loc = localizador.procedimiento_B(t0, time.time())
    resp = loc["ranking"][0] if loc["ranking"] else "no determinado"
    clave = (resp, loc["tipo"])
    if time.time() - _ultimo.get(clave, 0) < 120:
        return
    _ultimo[clave] = time.time()
    tid = loc.get("trace_id") or ""
    cuerpo = "\n".join([
        f"DIAGNÓSTICO AUTOMÁTICO  {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Alerta que lo disparó: {lab.get('alertname')} (señal: {lab.get('senal')})",
        f"Servicio responsable: {resp}   (ranking: {' > '.join(loc['ranking']) or '-'})",
        f"Tipo de falla: {loc['tipo']}",
        f"trace_id: {tid or '-'}",
        f"Evidencia: {json.dumps(loc.get('evidencia', {}), ensure_ascii=False)}",
        f"Ver tablero: {GRAFANA}/d/prototipo-observabilidad",
        f"Ver traza: {GRAFANA}/explore?schemaVersion=1&panes=%7B%22t%22:%7B%22datasource%22:%22tempo%22,%22queries%22:%5B%7B%22refId%22:%22A%22,%22queryType%22:%22traceql%22,%22query%22:%22{tid}%22%7D%5D%7D%7D" if tid else "",
    ])
    os.makedirs(os.path.dirname(ARCHIVO), exist_ok=True)
    with open(ARCHIVO, "a", encoding="utf-8") as f:
        f.write(cuerpo + "\n" + "-" * 70 + "\n")
    canales = []
    try:
        if enviar_correo(f"[Prototipo] Falla en {resp}: {loc['tipo']}", cuerpo): canales.append("correo")
    except Exception as e:
        log.error("correo falló: %s", e)
    try:
        if enviar_telegram(cuerpo): canales.append("telegram")
    except Exception as e:
        log.error("telegram falló: %s", e)
    log.info("diagnóstico enviado por %s: %s / %s", canales or ["archivo"], resp, loc["tipo"])


@app.post("/alerta")
async def alerta(req: Request):
    datos = await req.json()
    activas = [a for a in datos.get("alerts", []) if a.get("status") == "firing"]
    for a in activas[:1]:            # una alerta basta para lanzar el diagnóstico del grupo
        threading.Thread(target=diagnosticar, args=(a,), daemon=True).start()
    return {"recibidas": len(activas)}


@app.get("/salud")
def salud():
    return {"estado": "ok", "correo": bool(os.getenv("SMTP_HOST")), "telegram": bool(os.getenv("TELEGRAM_TOKEN"))}
```

## Anexo: `load/carga.js`

```
// Carga de fondo durante el experimento: tasa constante de transferencias (perfil declarado en la tesis).
import http from "k6/http";
import { check, sleep } from "k6";

const URL = __ENV.URL_TRANSFERENCIAS || "http://transferencias:8000";
const TASA = Number(__ENV.TASA || 50);          // solicitudes por segundo
const DURACION = __ENV.DURACION || "10m";

export const options = {
  scenarios: {
    transferencias: {
      executor: "constant-arrival-rate",
      rate: TASA, timeUnit: "1s", duration: DURACION,
      preAllocatedVUs: 20, maxVUs: 200,
    },
  },
  thresholds: { http_req_failed: ["rate<0.9"] },   // no aborta con fallas inyectadas; sólo informa
};

function cuenta() { return "C" + String(Math.floor(Math.random() * 1000) + 1).padStart(4, "0"); }

export default function () {
  const cuerpo = JSON.stringify({ origen: cuenta(), destino: cuenta(), monto: Math.round(Math.random() * 200 + 1) });
  const r = http.post(`${URL}/transferencias`, cuerpo, { headers: { "Content-Type": "application/json" } });
  check(r, { "respuesta recibida": (x) => x.status !== 0 });
}
```

## Anexo: `load/sobrecarga.js`

```
// Medición de sobrecarga (OE4/H4): misma carga en C0 (sin OTel) y C1 (con OTel). Descarta 2 min de calentamiento.
import http from "k6/http";

const URL = __ENV.URL_TRANSFERENCIAS || "http://transferencias:8000";
export const options = {
  scenarios: {
    calentamiento: { executor: "constant-arrival-rate", rate: 50, timeUnit: "1s", duration: "2m", preAllocatedVUs: 20, maxVUs: 200, tags: { fase: "calentamiento" } },
    medicion: { executor: "constant-arrival-rate", rate: 50, timeUnit: "1s", duration: "10m", startTime: "2m", preAllocatedVUs: 20, maxVUs: 200, tags: { fase: "medicion" } },
  },
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
};
function cuenta() { return "C" + String(Math.floor(Math.random() * 1000) + 1).padStart(4, "0"); }
export default function () {
  http.post(`${URL}/transferencias`, JSON.stringify({ origen: cuenta(), destino: cuenta(), monto: 10 }), { headers: { "Content-Type": "application/json" } });
}
```

## Anexo: `scripts/levantar.sh`

```
#!/usr/bin/env bash
# Levanta la pila completa. Uso: scripts/levantar.sh [0|1]   (1 = con OpenTelemetry, 0 = sin, para sobrecarga)
set -euo pipefail
cd "$(dirname "$0")/.."
export OTEL_ENABLED="${1:-1}"
docker compose up -d --build
echo "Esperando servicios..."
for i in $(seq 1 30); do
  if curl -sf localhost:8001/salud >/dev/null && curl -sf localhost:8002/salud >/dev/null; then break; fi; sleep 2
done
curl -s localhost:8001/salud; echo; curl -s localhost:8002/salud; echo
echo "Grafana: http://localhost:3000  Prometheus: http://localhost:9090  Alertmanager: http://localhost:9093"
```

## Anexo: `scripts/carga.sh`

```
#!/usr/bin/env bash
# Carga de fondo para el experimento (se deja corriendo en otra terminal). Uso: scripts/carga.sh [tasa] [duracion]
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile carga run --rm -e TASA="${1:-50}" -e DURACION="${2:-60m}" k6 run /scripts/carga.js
```

## Anexo: `scripts/prueba_humo.sh`

```
#!/usr/bin/env bash
# Prueba de humo de toda la pila: inyecta una falla de error y verifica alertas A y B, logs con trace_id y trazas.
# Devuelve 0 si todo pasa. Uso: scripts/prueba_humo.sh
set -uo pipefail
cd "$(dirname "$0")/.."
PY=python3; command -v /Library/Developer/CommandLineTools/usr/bin/python3 >/dev/null && PY=/Library/Developer/CommandLineTools/usr/bin/python3
fallos=0; ok(){ echo "  [OK]   $1"; }; ko(){ echo "  [FALLA] $1"; fallos=$((fallos+1)); }
echo "1) salud de los servicios"
curl -sf -m 5 localhost:8001/salud >/dev/null && ok "cuentas" || ko "cuentas no responde"
curl -sf -m 5 localhost:8002/salud >/dev/null && ok "transferencias" || ko "transferencias no responde"
echo "2) reglas cargadas"
R=$(curl -s localhost:9090/api/v1/rules | $PY -c "import json,sys; print(sum(len(g['rules']) for g in json.load(sys.stdin)['data']['groups']))")
[ "${R:-0}" -ge 11 ] && ok "Prometheus: $R reglas" || ko "Prometheus: $R reglas (esperadas 11)"
curl -s localhost:3100/loki/api/v1/rules | grep -q LogsError_B && ok "Loki ruler: LogsError_B" || ko "Loki ruler sin reglas"
echo "3) tráfico y falla de error en cuentas"
curl -s -X DELETE localhost:8001/falla >/dev/null; curl -s -X DELETE localhost:8002/falla >/dev/null
T0=$(date +%s)
curl -s -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}' >/dev/null
for i in $(seq 1 240); do curl -s -o /dev/null -m 3 -X POST localhost:8002/transferencias -H 'Content-Type: application/json' -d "{\"origen\":\"C$(printf %04d $((RANDOM%1000+1)))\",\"destino\":\"C0002\",\"monto\":5}"; sleep 0.25; done
A=$(curl -s 'localhost:9093/api/v2/alerts?active=true' | $PY -c "import json,sys; a=json.load(sys.stdin); print(len([x for x in a if x['labels'].get('condicion')=='A']), len([x for x in a if x['labels'].get('condicion')=='B']))")
set -- $A; [ "${1:-0}" -ge 1 ] && ok "alertas condición A activas: $1" || ko "sin alertas A"; [ "${2:-0}" -ge 1 ] && ok "alertas condición B activas: $2" || ko "sin alertas B"
L=$(curl -s -G localhost:3100/loki/api/v1/query_range --data-urlencode 'query={service_name=~".+"} | severity_text=~"ERROR|Error"' --data-urlencode "start=$((T0*1000000000))" --data-urlencode "limit=20" | $PY -c "import json,sys; r=json.load(sys.stdin)['data']['result']; print(sum(1 for s in r if s['stream'].get('trace_id')))")
[ "${L:-0}" -ge 1 ] && ok "logs de error con trace_id en Loki: $L flujos" || ko "Loki sin logs con trace_id"
T=$(curl -s -G localhost:3200/api/search --data-urlencode 'q={ status = error }' --data-urlencode "start=$T0" --data-urlencode "end=$(date +%s)" --data-urlencode "limit=5" | $PY -c "import json,sys; print(len(json.load(sys.stdin).get('traces',[])))")
[ "${T:-0}" -ge 1 ] && ok "trazas con error en Tempo: $T" || ko "Tempo sin trazas con error"
curl -s -X DELETE localhost:8001/falla >/dev/null
echo "4) notificador"
sleep 5; grep -q "DIAGNÓSTICO" resultados/notificaciones.log 2>/dev/null && ok "notificación registrada en resultados/notificaciones.log" || ko "sin notificación (¿notificador levantado?)"
echo; [ $fallos -eq 0 ] && echo "PRUEBA DE HUMO: PASA" || echo "PRUEBA DE HUMO: $fallos fallas"; exit $fallos
```

## Anexo: `scripts/sobrecarga.sh`

```
#!/usr/bin/env bash
# Una corrida de sobrecarga: levanta la pila en la configuración indicada, muestrea CPU/memoria y corre k6.
# Uso: scripts/sobrecarga.sh <C0|C1> <n_corrida>
set -euo pipefail
cd "$(dirname "$0")/.."
CONF="$1"; N="$2"; OTEL=1; [ "$CONF" = "C0" ] && OTEL=0
export OTEL_ENABLED=$OTEL
docker compose up -d --build cuentas transferencias
sleep 10
mkdir -p resultados/sobrecarga
python3 experimento/muestrear_stats.py --salida "resultados/sobrecarga/stats_${CONF}_${N}.csv" --segundos 720 &
PID=$!
docker compose --profile carga run --rm k6 run --summary-export "/resultados/sobrecarga/k6_${CONF}_${N}.json" /scripts/sobrecarga.js
wait $PID
echo "listo: resultados/sobrecarga/{k6,stats}_${CONF}_${N}.*"
```

## Anexo: `k8s/microservicios.yaml`

```
apiVersion: apps/v1
kind: Deployment
metadata: {name: cuentas}
spec:
  replicas: 1
  selector: {matchLabels: {app: cuentas}}
  template:
    metadata: {labels: {app: cuentas}}
    spec:
      containers:
        - name: cuentas
          image: prototipo/cuentas:latest
          imagePullPolicy: IfNotPresent
          env:
            - {name: OTEL_ENABLED, value: "1"}
            - {name: OTEL_EXPORTER_OTLP_ENDPOINT, value: "http://otel-opentelemetry-collector:4317"}
          ports: [{containerPort: 8000}]
          resources: {limits: {cpu: "1", memory: 512Mi}}
---
apiVersion: v1
kind: Service
metadata: {name: cuentas}
spec: {selector: {app: cuentas}, ports: [{port: 8000, targetPort: 8000}]}
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: transferencias}
spec:
  replicas: 1
  selector: {matchLabels: {app: transferencias}}
  template:
    metadata: {labels: {app: transferencias}}
    spec:
      containers:
        - name: transferencias
          image: prototipo/transferencias:latest
          imagePullPolicy: IfNotPresent
          env:
            - {name: OTEL_ENABLED, value: "1"}
            - {name: OTEL_EXPORTER_OTLP_ENDPOINT, value: "http://otel-opentelemetry-collector:4317"}
            - {name: CUENTAS_URL, value: "http://cuentas:8000"}
          ports: [{containerPort: 8000}]
          resources: {limits: {cpu: "1", memory: 512Mi}}
---
apiVersion: v1
kind: Service
metadata: {name: transferencias}
spec: {selector: {app: transferencias}, ports: [{port: 8000, targetPort: 8000}], type: NodePort}
```
