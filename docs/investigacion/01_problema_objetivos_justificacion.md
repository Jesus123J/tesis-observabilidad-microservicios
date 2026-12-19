# Problema, objetivos y justificación

## Problema de investigación

La digitalización de los servicios financieros ha acelerado la migración de los sistemas bancarios desde arquitecturas monolíticas hacia microservicios. Aunque este modelo aporta escalabilidad y despliegues independientes, incrementa la cantidad de componentes y dependencias que intervienen en una transacción, de modo que una falla originada en un servicio puede propagarse hacia otros y dificultar la determinación de su causa. En los sistemas bancarios basados en microservicios, la generación independiente y fragmentada de logs, métricas y trazas distribuidas dificulta la correlación de los eventos asociados a una falla, lo que incrementa la complejidad y el tiempo requerido para identificar el microservicio responsable y clasificar el tipo de falla durante el proceso de diagnóstico (Karumuri et al., 2021; Faseeha et al., 2025). El costo de este problema es tangible: las interrupciones de alto impacto pueden representar en promedio USD 1,8 millones por hora para las organizaciones financieras (New Relic, 2026) y, en el Perú, Indecopi (2025) sancionó a un banco con 44,8 UIT tras un incidente operativo que provocó pagos duplicados y visualización de saldos erróneos.

A partir de esta situación se formula la pregunta general de investigación:

¿En qué medida la integración de logs, métricas y trazas distribuidas, mediante un mecanismo de observabilidad avanzada, mejora la eficiencia del diagnóstico de fallas, entendida como el tiempo requerido para detectar la falla, localizar el microservicio responsable, clasificar el tipo de falla y la precisión de localización, en una arquitectura de microservicios del sector bancario, Lima 2026?

### Preguntas específicas

PE1. ¿En qué medida la integración de logs, métricas y trazas distribuidas reduce el tiempo de detección de una falla, frente al análisis independiente de cada señal, en una arquitectura de microservicios del sector bancario?

PE2. ¿En qué medida la integración de logs, métricas y trazas distribuidas reduce el tiempo de localización del microservicio responsable de una falla, frente al análisis independiente de cada señal?

PE3. ¿En qué medida el análisis correlacionado de logs, métricas y trazas distribuidas mejora el tiempo total de diagnóstico y la precisión de localización de una falla, en comparación con el análisis independiente de cada señal?

PE4. ¿Qué sobrecarga de rendimiento, en términos de CPU, memoria, latencia y throughput, introduce el mecanismo de observabilidad avanzada en los microservicios instrumentados?

## Objetivos

### Objetivo general

Determinar en qué medida la integración de logs, métricas y trazas distribuidas, mediante un mecanismo de observabilidad avanzada, mejora la eficiencia del diagnóstico de fallas, medida a través del tiempo de detección, el tiempo de localización, el tiempo total de diagnóstico y la precisión de localización, sin degradar significativamente el rendimiento del sistema, en una arquitectura de microservicios del sector bancario, Lima 2026.

### Objetivos específicos

OE1. Determinar en qué medida la integración de logs, métricas y trazas distribuidas reduce el tiempo de detección de una falla, frente al análisis independiente de cada señal, en una arquitectura de microservicios del sector bancario.

OE2. Determinar en qué medida la integración de logs, métricas y trazas distribuidas reduce el tiempo de localización del microservicio responsable de una falla, frente al análisis independiente de cada señal.

OE3. Comparar el tiempo total de diagnóstico y la precisión de localización de fallas entre el análisis independiente de logs, métricas y trazas distribuidas y su análisis correlacionado.

OE4. Cuantificar la sobrecarga de rendimiento (CPU, memoria, latencia y throughput) que introduce el mecanismo de observabilidad avanzada en los microservicios instrumentados.

## Justificación

Justificación práctica y económica. Las entidades financieras necesitan mantener sus sistemas disponibles y reducir los tiempos de diagnóstico ante posibles fallos debido al impacto económico y operativo que estos pueden generar. Por ello esta investigación busca demostrar cómo la correlación de logs métricas y trazas puede mejorar la detección de problemas y facilitar la identificación de los servicios afectados mediante un diseño experimental reproducible que permita comparar ambos enfoques.
