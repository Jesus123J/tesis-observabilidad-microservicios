# Metodología

### Tipo, enfoque, nivel y diseño

La investigación es de tipo aplicada, con enfoque cuantitativo y nivel explicativo (Hernández-Sampieri y Mendoza, 2018). El diseño es experimental, de medidas repetidas (pareado) con bloques por tipo de falla: la variable independiente, el tipo de análisis de señales (condición A: análisis independiente; condición B: análisis correlacionado), se manipula deliberadamente y ambas condiciones se aplican sobre la misma telemetría de cada corrida, por lo que cada corrida aporta un par de mediciones (A, B). El experimento es in silico, con asignación aleatoria del orden de las unidades experimentales y control de variables extrañas (Wohlin et al., 2012).

### Población y muestra

La población es el conjunto de fallas inyectables en el prototipo de dos microservicios bancarios (cuentas y transferencias) bajo una carga constante de 50 solicitudes por segundo; es teóricamente infinita y se delimita a cuatro tipos de falla representativos de los benchmarks de localización de causa raíz y de la ingeniería del caos. La unidad de análisis es la corrida de inyección de falla.

**Tabla 1. Tipos de falla inyectados**

| Tipo de falla | Cómo se inyecta | Servicio responsable esperado |
|---|---|---|
| Latencia | Retardo de 1500 ms por solicitud en cuentas | cuentas |
| Errores HTTP 5xx | 50 % de respuestas 500 en cuentas | cuentas |
| Agotamiento de recursos | 4 hilos que saturan la CPU en cuentas | cuentas |
| Caída de dependencia | transferencias pierde conectividad con cuentas | cuentas |

La muestra se fijó en 15 corridas por tipo de falla (60 en total), cantidad suficiente según el cálculo de potencia. La justificación es por potencia estadística: para una prueba t pareada unilateral con tamaño de efecto grande (d = 0,8 a 1,0), α = 0,05 y potencia 0,80 se requieren entre 10 y 15 pares (Cohen, 1988). Para la sobrecarga (H4) se definieron 10 corridas de 10 minutos por configuración (C0 sin instrumentar, C1 instrumentada), intercaladas.

### Muestreo

La selección de los tipos de falla es no probabilística, intencional, con base en la literatura citada, lo que se declara como límite de validez externa. Los pilotos v1 a v3 se descartaron por saturación de DNS y el piloto v4 fue válido; ninguna corrida del plan de 60 se descartó como calentamiento.

### Variables e indicadores

**Tabla 2. Indicadores de eficiencia del diagnóstico y de sobrecarga**

| Indicador | Definición operacional | Unidad | OE |
|---|---|---|---|
| Tiempo de detección (TD) | t1 − t0: desde la inyección de la falla hasta su detección por la primera alerta | s | OE1 |
| Tiempo de localización (TL) | t2 − t1: desde la detección hasta identificar el microservicio responsable | s | OE2 |
| Tiempo total de diagnóstico (TTD) | t3 − t0: desde la inyección hasta la clasificación del tipo de falla | s | OE3 |
| Precisión de localización (PL) | Casos en que el microservicio señalado coincide con el inyectado, sobre el total de inyecciones; se reporta también como A@1 y A@3 | % | OE3 |
| Sobrecarga de observabilidad (SO) | Diferencia de CPU, memoria, latencia p95 y throughput entre el prototipo sin instrumentar (C0) y el instrumentado (C1), bajo la misma carga | %, MB, ms, req/s | OE4 |

### Técnicas e instrumentos

**Tabla 3. Técnico recolección de datos**

| Técnica | Instrumento | Qué registra |
|---|---|---|
| Observación experimental automatizada | corrida.py con inyector.py, deteccion.py y localizador.py | t0, t1, t2, t3 por condición, servicio señalado, ranking y tipo de falla clasificado |
| Ficha de registro | resultados.csv (una fila por corrida) | Todas las variables observadas y la evidencia usada por cada procedimiento |
| Medición de rendimiento | k6 (sobrecarga.js) y docker stats (muestrear_stats.py) | Latencia p95, throughput, CPU y memoria en C0 y C1 |
| Análisis estadístico | analisis.py y sobrecarga.py | Descriptivos, contrastes, tamaño del efecto e intervalos de confianza |

El control experimental se apoya en reglas y procedimientos fijos antes de iniciar, una única referencia horaria desde el host, control de versiones y captura automatizada de datos sin digitación manual.

### Protocolo de ejecución

1. Arranque: Desplegar los contenedores, validar el estado de los servicios, cargar las reglas A y B en Prometheus y Loki, y sostener 50 solicitudes por segundo con k6.
2. Calibración inicial: Provocar cada falla de forma manual para verificar alertas en Alertmanager, trace_id en Loki y errores en Tempo; luego fijar los umbrales sin cambios.
3. Aleatorización: Definir la secuencia de pruebas usando la semilla 2026.
4. Ejecución por corrida: Restablecer el estado, esperar la línea base, inyectar la falla (t0), registrar las primeras alertas de A y B (t1), ejecutar en paralelo la localización de ambos modos (t2, t3), retirar la falla y guardar la fila de métricas.
5. Procesamiento de métricas: Calcular TD, TL, TTD, PL, A@1 y A@3 para evaluar H1 a H3.
6. Prueba de sobrecarga: Alternar diez veces entre C0 y C1 a fin de contrastar H4.
7. Archivo de evidencias: Guardar con sello de fecha el plan, los resultados, las salidas de k6 y docker stats, y el reporte final.

### Tratamiento estadístico

La elección de pruebas se define según Shapiro-Wilk: t pareada o Wilcoxon de rangos con signo (unilaterales) para TD, TL y TTD; McNemar exacto para precisión de localización; d de Cohen o δ de Cliff para tamaño del efecto; cambio porcentual A→B con intervalos bootstrap al 95 %; ajuste de Holm en análisis por tipo de falla; y Welch o Mann-Whitney bajo no inferioridad para H4. Se validan H1 a H3 con p<0,05 unilateral e intervalo de reducción que excluya el cero, y se valida H4 si el límite superior del intervalo queda bajo el umbral fijado.

### Aspectos éticos y limitaciones

La investigación se lleva a cabo únicamente sobre un modelo de prueba con información totalmente artificial, sin participación de personas ni datos privados, saldos o movimientos bancarios de clientes reales, respondiendo a las exigencias de reserva de las plataformas bancarias en operación. Como limitaciones se declaran: prototipo de dos servicios en una sola máquina, cuatro tipos de falla, un patrón de carga y resolución de detección de 5 segundos (intervalo de scrape), por lo que el traslado de las conclusiones a plataformas bancarias reales de mayor tamaño debe asumirse con prudencia.
