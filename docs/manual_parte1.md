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
