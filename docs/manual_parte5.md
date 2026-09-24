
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
