# Matriz de objetivos, actividades y entregables

**Tabla 10. Matriz objetivo, actividades, entregable, evidencia**

| Objetivo | Actividades | Entregable | Evidencia |
|---|---|---|---|
| OE1 — Medir la detección de fallas | Configurar reglas de alerta A y B con umbrales congelados; inyectar cada falla y registrar t0 y t1 | Registro de tiempos de detección (TD = t1 − t0) | condicion_A.yml, condicion_B.yml, deteccion.py; columnas t0, t1_A, t1_B de resultados.csv |
| OE2 — Medir la localización | Implementar el procedimiento A (votación de señales) y el B (correlación por trace_id); registrar t2 | Registro de tiempos de localización (TL = t2 − t1) y del servicio señalado | localizador.py; columnas t2, ranking y acierto por condición |
| OE3 — Comparar condiciones | Ejecutar el plan pareado de 60 corridas con orden aleatorio (semilla 2026); contrastar TD, TL, TTD y precisión | Informe comparativo con H1, H2 y H3 | plan.csv, corrida.py, analisis.py, informe_analisis.md |
| OE4 — Medir recursos y rendimiento | Ejecutar 10 pares intercalados C0 (sin OTEL) y C1 (con OTEL) bajo la misma carga; muestrear CPU/memoria y exportar p95/throughput | Informe de sobrecarga con H4 | ejecutar_sobrecarga.ps1, muestrear_stats.py, sobrecarga.js, sobrecarga.py (ejecución pendiente) |
