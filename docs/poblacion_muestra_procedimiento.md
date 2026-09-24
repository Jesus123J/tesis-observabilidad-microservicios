# Población, muestra, muestreo, técnicas e instrumentos (texto base para el capítulo de metodología)

Este apartado responde a lo que la UTP pide en el esquema de metodología y lo traduce a un experimento con
prototipo, donde no hay personas encuestadas: la unidad de análisis es la **corrida de inyección de falla**.

## 1. Tipo, enfoque y diseño

- **Tipo:** aplicada. **Enfoque:** cuantitativo. **Nivel:** explicativo.
- **Diseño:** experimental, de medidas repetidas (pareado) con bloques por tipo de falla. La variable independiente,
  tipo de análisis de señales (A: independiente; B: correlacionado), se manipula deliberadamente; las dos condiciones
  se aplican sobre la **misma telemetría** de cada corrida, por lo que cada corrida aporta un par de mediciones (A, B).
- El experimento es *in silico*: manipulación deliberada, unidades experimentales asignadas en orden aleatorio y
  control de variables extrañas (Wohlin et al., 2012).

## 2. Población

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

## 3. Muestra

**Corridas de inyección.** Tamaño mínimo: **15 corridas por tipo de falla** (60 en total); objetivo: 30 por tipo
(120). Justificación por potencia estadística: para una prueba t pareada unilateral con tamaño de efecto grande
(d = 0,8 a 1,0), α = 0,05 y potencia 0,80 se requieren entre 10 y 15 pares (Cohen, 1988). Como cada corrida aporta
un par A–B, 15 por celda cubre el análisis global y el estratificado por tipo de falla. Para la sobrecarga (H4) se
usan **10 corridas** de 10 minutos por configuración (C0 sin instrumentar, C1 instrumentada), intercaladas.

## 4. Muestreo

- **Selección de los tipos de falla:** no probabilística, **intencional** (por criterio), con base en la literatura
  citada. Se declara como límite de validez externa.
- **Asignación del orden de las corridas:** **aleatoria**, mediante permutación con semilla documentada (`2026`),
  generada por `experimento/plan_experimental.py`. Esto controla efectos de orden, maduración y deriva del sistema.
- **Condición experimental:** no se asigna al azar porque ambas condiciones se aplican a la misma corrida (diseño
  pareado); la aleatorización actúa sobre el orden de las fallas.
- **Corridas de calentamiento:** las 2 primeras de cada bloque se descartan.

## 5. Técnicas e instrumentos

| Técnica | Instrumento | Qué registra | Validez y confiabilidad |
|---------|-------------|--------------|--------------------------|
| Observación experimental automatizada | `experimento/corrida.py` con `inyector.py`, `deteccion.py`, `localizador.py` | t0, t1, t2, t3 por condición, servicio señalado, ranking, tipo de falla clasificado | Reglas de alerta y procedimientos congelados antes del experimento; un solo reloj (host); código versionado y público en la carpeta del prototipo |
| Ficha de registro | `resultados/resultados.csv` (una fila por corrida) | Todas las variables observadas y la evidencia usada por cada procedimiento | Generada por el instrumento, sin transcripción manual |
| Medición de rendimiento | k6 (`load/sobrecarga.js`) y `docker stats` (`muestrear_stats.py`) | Latencia p95, throughput, CPU y memoria en C0 y C1 | Misma carga, mismo host, calentamiento descartado |
| Análisis estadístico | `experimento/analisis.py`, `experimento/sobrecarga.py` | Descriptivos, contrastes, tamaño del efecto, intervalos de confianza | Pruebas elegidas según normalidad (Shapiro-Wilk); corrección de Holm en comparaciones múltiples |

## 6. Procedimiento (así se prueba)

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

## 7. Cómo se presentan e interpretan los resultados

- Tabla de descriptivos por indicador y condición (n, media, mediana, desviación, mínimo, máximo).
- Tabla de contrastes por hipótesis: prueba usada, p, tamaño del efecto y **reducción relativa A→B con IC 95 %**,
  que es lo que responde "en qué medida".
- Tabla estratificada por tipo de falla con p ajustado por Holm.
- Para H4, Δ % con IC 95 % frente al umbral de no inferioridad (10 % CPU y memoria, 10 % p95, 5 % throughput).
- Criterio de decisión: H1 a H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no
  incluye cero; H4 se acepta si el límite superior del IC queda por debajo del umbral.

## 8. Limitaciones que deben declararse

Prototipo de dos servicios en una sola máquina; cuatro tipos de falla; un patrón de carga; resolución de detección
de 5 s; el procedimiento A es una representación documentada del análisis en silos y fue revisado por un profesional
externo (indicar nombre y fecha cuando se haga).
