# Hipótesis

Hipótesis general Frente al análisis aislado de señales, integrar logs, métricas y trazas mediante observabilidad avanzada acelera la detección, localización y diagnóstico de incidentes y aumenta la exactitud de localización, manteniendo sin deterioro significativo el desempeño del sistema.

H1. Aplicar análisis correlacionado (condición B) reduce de manera significativa el tiempo de detección (TD) respecto al enfoque independiente (condición A)

H2. El tiempo de localización (TL) del microservicio responsable es significativamente menor con el análisis correlacionado.

H3. El análisis correlacionado reduce significativamente el tiempo total de diagnóstico (TTD) y aumenta la precisión de localización (PL).

H4 (hipótesis de límite, no inferioridad). La sobrecarga del mecanismo de observabilidad no supera el umbral fijado a priori de 10 % en CPU y memoria, 10 % en latencia p95 y 5 % de reducción de throughput (Hammad et al., 2025); se contrasta como no inferioridad entre la configuración sin instrumentar (C0) y la instrumentada (C1).
