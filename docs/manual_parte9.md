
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
