# Verificación del prototipo

Antes de la ejecución experimental se verificó la construcción del prototipo. La verificación responde a la pregunta ¿el prototipo está bien construido y la telemetría llega?», mientras que la validación (Anexo A) responde a si el experimento sostiene las hipótesis. Resultados de la verificación al 26/11/2026:

**Tabla 9. Matriz de criterios de aceptación y su verificación**

| Módulo / entregable | Criterio verificable | Resultado |
|---|---|---|
| Plataforma de observabilidad | docker compose config sin errores; 11 reglas cargadas en Prometheus; regla LogsError_B en Loki; flujo servicio → colector → backends → Alertmanager → notificador | Cumplido: prueba de humo PASA (prueba_humo_2026-11-26.log) |
| Correlación de señales | Logs con trace_id; Loki lo resuelve como campo derivado; Tempo permite ir de la traza a los logs del mismo trace_id | Cumplido: 20 flujos de log con trace_id y 5 trazas con error correlacionadas |
| Inyección de fallas | Los cuatro tipos de falla se activan y limpian por API; t0 queda registrado; tras la limpieza el servicio vuelve a responder 200 | Cumplido: 503 en 0,03–0,08 s con falla y 200 en 0,06–0,08 s tras limpiar |
| Detección | Toda corrida válida tiene t1_A y t1_B no vacíos, con inicio de alerta posterior a t0 | Cumplido: 60/60 corridas |
| Localización y clasificación | Toda corrida registra ranking, tipo clasificado y campos de acierto por condición | Cumplido: 60/60 corridas |
| Pruebas unitarias | Suite de pruebas del código experimental | Cumplido: 6 pruebas passed |
| Sobrecarga (H4) | 10 pares C0/C1 con calentamiento descartado | Pendiente: 0 de 10 pares (ver Anexo A) |

Como evidencia complementaria se conservan 48 capturas de pantalla de Grafana, Prometheus y Alertmanager (tableros en operación normal y bajo cada tipo de falla, exploración de métricas, logs y trazas correlacionadas, grafo de servicios y alertas activas), los registros de ejecución (piloto, prueba de humo y ejecución completa) y los archivos plan.csv y resultados.csv.

### Evidencia gráfica (capturas reales del entorno Docker Compose)

Las siguientes capturas provienen de la pila ejecutada exclusivamente con Docker Compose (Prometheus, Grafana, Tempo, Loki y Alertmanager).

Figura 1. Tablero de Grafana en línea base, sin falla activa.

Figura 2. Tablero durante la falla de errores HTTP 5xx en cuentas.

Figura 3. Tablero durante la caída de la dependencia transferencias → cuentas.

Figura 4. Tablero durante la falla de latencia en cuentas.

Figura 5. Tablero durante la falla de agotamiento de recursos.

Figura 6. Traza con error en Grafana Tempo utilizada por la condición B.

Figura 7. Logs de la misma traza correlacionados por trace_id en Loki.

Figura 8. Grafo de servicios con la dependencia fallida.

Figura 9. Alertas A y B activas en Alertmanager durante la dependencia.
