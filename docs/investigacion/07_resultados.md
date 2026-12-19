# Resultados del experimento principal

Entre el 26 y el 27 de noviembre de 2026 se completaron las 60 corridas del plan experimental (15 por tipo de falla), registradas en resultados.csv con diseño pareado: cada corrida aporta una medición de la condición A (análisis independiente) y una de la condición B (análisis correlacionado) sobre la misma telemetría. No hubo detecciones no logradas por timeout en ninguna condición; se registró una localización sin evidencia en la condición A. El procedimiento señala el servicio responsable y clasifica el tipo de falla; no identifica la causa raíz, que queda como trabajo futuro.

**Tabla 6. Descriptivos de los indicadores temporales por condición**

| Indicador | Condición | n | Media | Mediana | DE | Mín | Máx |
|---|---|---|---|---|---|---|---|
| TD (s) | A | 60 | 22,47 | 22,34 | 4,30 | 6,20 | 32,22 |
| TD (s) | B | 60 | 15,88 | 16,07 | 5,07 | 0,75 | 25,29 |
| TL (s) | A | 59 | 3,49 | 2,94 | 1,56 | 0,28 | 5,79 |
| TL (s) | B | 60 | 3,63 | 3,05 | 1,54 | 0,51 | 5,84 |
| TTD (s) | A | 59 | 26,04 | 25,89 | 4,11 | 8,42 | 35,80 |
| TTD (s) | B | 60 | 19,51 | 19,52 | 5,28 | 3,36 | 29,66 |

**Tabla 7. Precisión de localización y clasificación por condición**

| Indicador de precisión | Condición A | Condición B |
|---|---|---|
| Precisión de localización PL (%) | 23,3 (14/60) | 98,3 (59/60) |
| A@1 (%) | 23,3 | 98,3 |
| A@3 (%) | 50,0 | 100,0 |
| Acierto del tipo de falla (%) | 75,0 | 98,3 |

**Tabla 8. Contrastes de hipótesis (análisis global)**

| Hipótesis | Indicador | n pares | Prueba | p | Tamaño del efecto | Reducción A→B % [IC 95 %] | Decisión |
|---|---|---|---|---|---|---|---|
| H1 | TD | 60 | Wilcoxon (unilateral) | < 0,001 | δ de Cliff = 0,72 | 29,3 [23,5; 35,5] | Se acepta |
| H2 | TL | 59 | Wilcoxon (unilateral) | 0,9999 | δ de Cliff = −0,07 | −3,2 [−8,1; 0,0] | No se acepta |
| H3 | TTD | 59 | Wilcoxon (unilateral) | < 0,001 | δ de Cliff = 0,70 | 25,0 [19,7; 30,3] | Se acepta |
| H3 | PL | 60 | McNemar exacto (discordantes 0 vs. 45) | < 0,001 | Δ PL = 75,0 pp | — | Se acepta |

Al estratificar por tipo de falla aplicando la corrección de Holm para cuatro comparaciones, la condición B disminuyó de forma significativa el tiempo de detección en los cuatro casos: dependencia cayó 39,4 % ($p_{\text{Holm}} = 0,0001$), error 41,5 % ($p_{\text{Holm}} = 0,0001$), recursos 21,2 % ($p_{\text{Holm}} = 0,0001$) y latencia 14,6 % ($p_{\text{Holm}} = 0,0365$). El tiempo de diagnóstico también disminuyó de forma significativa entre un 11,8 % y un 36 %. Sin embargo, el tiempo necesario para localizar el fallo no presentó cambios entre ambos modos. Esto demuestra que la correlación de señales ayuda principalmente a detectar los problemas antes y reconocer con mayor precisión el servicio afectado, aunque no reduce el tiempo de localización. Además, el intervalo de medición de 5 segundos limita la precisión de los resultados.

Por otro lado, las diez pruebas planificadas no pudieron completarse debido al límite de tiempo del proceso de ejecución. Como resultado, no se obtuvieron datos válidos para evaluar el consumo de CPU y memoria ni la latencia y el rendimiento del sistema. Por esta razón, la hipótesis H4 queda pendiente de evaluación. El plan de reintento por pares de cerca de 12 minutos por par, repartidos en 2 minutos de calentamiento y 10 de captura se encuentra registrado en ESTADO_H4.txt.
