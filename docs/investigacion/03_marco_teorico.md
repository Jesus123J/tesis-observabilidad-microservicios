# Marco teórico

### Manejo de la Arquitectura

Los sistemas de microservicios independientes e interconectados permiten escalar sus componentes de manera individual y ofrecen una mayor flexibilidad en comparación con las arquitecturas monolíticas. Sin embargo, esta distribución también incrementa la complejidad del sistema, ya que cada servicio y sus dependencias pueden introducir nuevos puntos de fallo. En el sector bancario, este riesgo adquiere mayor relevancia debido a que la continuidad operativa es fundamental. Por ello, resulta indispensable garantizar una alta disponibilidad y mantener la trazabilidad completa de cada operación, incluso cuando se producen fallos en alguno de los servicios.

### Monitoreo del umbral a la observabilidad multimodal

La observabilidad se define como la capacidad de comprender el estado interno de un sistema mediante la información que proporciona al exterior lo cual se utiliza tres fuentes principales de información. Las métricas permiten analizar valores a lo largo del tiempo, como la latencia y la cantidad de errores. Los logs registran los eventos que ocurren durante la ejecución del sistema y las trazas distribuidas permiten conocer el recorrido de una petición a través de los diferentes servicios (Beyer et al., 2016; Karumuri et al., 2021). A diferencia del monitoreo tradicional, que se centra en detectar anomalías mediante umbrales establecidos, la observabilidad permite obtener una visión más completa del funcionamiento del sistema al relacionar la información de estas tres fuentes.

### Trazabilidad unificada con OpenTelemetry y trace_id

OpenTelemetry ofrece un marco común para instrumentar aplicaciones y capturar métricas, logs y trazas bajo un mismo estándar. Su pieza articuladora es el identificador de traza (trace_id), que viaja entre servicios y se vincula con los registros de cada operación; gracias a ello, un analista puede pasar de un pico en una métrica a las trazas correspondientes y, desde allí, ubicar los logs exactos de la transacción afectada. instrumentación añade una sobrecarga medible de CPU, memoria y latencia, por lo que debe cuantificarse bajo niveles de carga controlados.

### Plataforma de observabilidad: Prometheus, Loki, Tempo y Grafana

En el prototipo se uso una pila de herramientas abiertas Prometheus se encarga de guardar las metricas y de revisar reglas de alerta Grafana Loki guarda los logs y tambien permite obtener metricas desde ellos Grafana Tempo almacena las trazas y puede generar metricas con su propio generador Alertmanager maneja las alertas Grafana muestra todo en un mismo lugar y permite relacionar una traza con los logs que comparten el mismo trace_id, Esta pila cumple funciones parecidas a las descritas en estudios previos como Espinosa Luna y otros 2025 y Redrovan Reyes y Ulloa Amaya 2026 sin pagar licencias.

### Diagnóstico de fallas e indicadores de eficiencia

El diagnostico se organiza en momentos que se pueden medir t0 es cuando se inyecta la falla, t1 cuando se detecta con la primera alerta, t2 cuando se ubica el microservicio responsable, t3 cuando se clasifica el tipo de falla Con estos tiempos se calculan los indicadores tiempo de deteccion TD igual a t1 menos t0, tiempo de localizacion TL igual a t2 menos t1, tiempo total de diagnostico TTD igual a t3 menos t0, precision de localizacion PL con las variantes A en 1 y A en 3 segun Pham y otros 2025 sobrecarga de observabilidad SO que compara CPU memoria latencia p95 y throughput entre el prototipo sin instrumentar y el instrumentado con la misma carga.

### Marco Scrum

El prototipo se desarrollo con el marco agil Scrum Schwaber y Sutherland 2020 usando sprints de dos semanas primero los microservicios base luego la contenerizacion y el despliegue despues la instrumentacion y la plataforma de observabilidad al final el inyector de fallas junto con la generacion de carga y la validación Al cerrar cada sprint se revisa el avance y se ajusta el backlog, El resultado final es el banco de pruebas donde se ejecuta el experimento.
