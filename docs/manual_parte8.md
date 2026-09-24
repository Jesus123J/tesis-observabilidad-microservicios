
---

## 22. Leer resultados reales: la corrida de prueba y el reporte de k6

### 22.1 El CSV de la corrida de prueba (4 fallas, 1 repetición cada una)

Estos son datos reales tomados el 23 de septiembre de 2026 con la pila descrita en este manual. Con una sola repetición por tipo no permiten contrastar hipótesis, pero sí muestran cómo se lee cada fila.

| Corrida | Falla | TD A (s) | TD B (s) | TL A (s) | TL B (s) | Servicio A | Servicio B | Tipo A | Tipo B |
|---|---|---|---|---|---|---|---|---|---|
| 1 | dependencia | 16.9 | 17.6 | 0.3 | 0.6 | transferencias ✗ | cuentas ✓ | dependencia | dependencia |
| 2 | error | 21.6 | 17.3 | 0.7 | 0.9 | transferencias ✗ | cuentas ✓ | error | error |
| 3 | latencia | 22.9 | 24.9 | 0.3 | 0.4 | transferencias ✗ | cuentas ✓ | latencia | latencia |
| 4 | recursos | 23.5 | 19.3 | 0.8 | 0.1 | cuentas ✓ | cuentas ✓ | dependencia | dependencia |

*Cómo leerlo:* TD es el tiempo hasta la primera alerta; TL, desde la alerta hasta que el procedimiento nombró un servicio. En dependencia y latencia la condición A se equivocó de servicio (culpó a transferencias, donde se veía el síntoma) y la B acertó (cuentas). En recursos ambas acertaron el servicio; el tipo se clasificó como "dependencia" en esa corrida, error que motivó la corrección del clasificador descrita en la sección 9.4 (ahora prioriza CPU y memoria). Los tiempos de detección están entre 17 y 25 s, coherentes con evaluación cada 5 s más `for: 10s` más el retardo de exportación.

### 22.2 El informe generado por `analisis.py` sobre ese CSV

Reproducido tal cual lo escribe el script (los contrastes aparecen como "insuficiente" porque hay menos de 3 pares por indicador; con 15 repeticiones por falla se llenan).

#### Informe de análisis (4 corridas, 4 tipos de falla)

Diseño pareado: cada corrida aporta una medición A y una B sobre la misma telemetría.

##### 1. Descriptivos por condición

| Indicador | Condición | n | media | mediana | DE | mín | máx |
|---|---|---|---|---|---|---|---|
| TD (s) | A | 4 | 21.23 | 22.25 | 3.01 | 16.88 | 23.53 |
| TD (s) | B | 4 | 19.76 | 18.43 | 3.53 | 17.29 | 24.91 |
| TL (s) | A | 4 | 0.54 | 0.51 | 0.26 | 0.31 | 0.84 |
| TL (s) | B | 4 | 0.49 | 0.48 | 0.35 | 0.09 | 0.91 |
| TTD (s) | A | 4 | 21.76 | 22.76 | 3.18 | 17.18 | 24.36 |
| TTD (s) | B | 4 | 20.26 | 18.78 | 3.40 | 18.19 | 25.29 |
| PL (%) | A | 4 | 25.0 | | | | |
| A@1 / A@3 (%) | A | 4 | 25.0 / 50.0 | | | | |
| Acierto de tipo de falla (%) | A | 4 | 75.0 | | | | |
| PL (%) | B | 4 | 100.0 | | | | |
| A@1 / A@3 (%) | B | 4 | 100.0 / 100.0 | | | | |
| Acierto de tipo de falla (%) | B | 4 | 75.0 | | | | |

Detecciones no logradas (timeout): A=0, B=0; localizaciones sin evidencia: A=0, B=0.

##### 2. Contrastes de hipótesis (global)

| Hipótesis | Indicador | n pares | Prueba | p | Efecto | Reducción A→B % [IC 95 %] |
|---|---|---|---|---|---|---|
| H1 | TD | 4 | t pareada (unilateral) | 0.2198 | d_z de Cohen = 0.44 | 6.9 [-6.8, 19.0] |
| H2 | TL | 4 | t pareada (unilateral) | 0.4304 | d_z de Cohen = 0.10 | 8.5 [-69.5, 69.6] |
| H3 | TTD | 4 | t pareada (unilateral) | 0.2279 | d_z de Cohen = 0.43 | 6.9 [-7.5, 19.4] |
| H3 | PL | 4 | McNemar exacto (discordantes A→B: 0 vs B→A: 3) | 0.2500 | Δ PL = 75.0 pp | |

##### 3. Análisis estratificado por tipo de falla (corrección de Holm por 4 comparaciones)


###### TD

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

###### TL

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

###### TTD

| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |
|---|---|---|---|---|---|---|---|
| dependencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| error | 1 | nan | nan | insuficiente | nan | nan | nan |
| latencia | 1 | nan | nan | insuficiente | nan | nan | nan |
| recursos | 1 | nan | nan | insuficiente | nan | nan | nan |

##### 4. Lectura

- H1–H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no incluye 0.
- Reportar siempre el tamaño del efecto y la reducción relativa: es lo que responde "en qué medida".
- La resolución de scrape (5 s) es el límite inferior de TD; diferencias menores no son interpretables.


### 22.3 Leer el resumen de k6

Al terminar, k6 imprime un resumen. Este es el de la carga de fondo usada durante las capturas (30 solicitudes por segundo):

```
              * transferencias: 30.00 iterations/s for 20m0s (maxVUs: 20-200, gracefulStop: 30s)
running (00m01.0s), 000/020 VUs, 30 complete and 0 interrupted iterations
running (00m02.0s), 000/020 VUs, 60 complete and 0 interrupted iterations
running (00m03.0s), 001/020 VUs, 90 complete and 0 interrupted iterations
running (00m04.0s), 000/020 VUs, 120 complete and 0 interrupted iterations
running (00m05.0s), 000/020 VUs, 150 complete and 0 interrupted iterations
running (00m06.0s), 000/020 VUs, 180 complete and 0 interrupted iterations
running (00m07.0s), 001/020 VUs, 210 complete and 0 interrupted iterations
running (00m08.0s), 000/020 VUs, 240 complete and 0 interrupted iterations
running (00m09.0s), 001/020 VUs, 270 complete and 0 interrupted iterations
running (00m10.0s), 000/020 VUs, 300 complete and 0 interrupted iterations
running (00m11.0s), 000/020 VUs, 330 complete and 0 interrupted iterations
running (00m12.0s), 000/020 VUs, 360 complete and 0 interrupted iterations
running (00m13.0s), 000/020 VUs, 390 complete and 0 interrupted iterations
```

*Qué significa cada línea:*

| Línea | Significado | Qué mirar |
|-------|-------------|-----------|
| `checks` | porcentaje de comprobaciones que pasaron (`respuesta recibida`) | debe ser 100 %; si baja, hubo timeouts |
| `http_req_duration` | tiempo de cada solicitud: media, mínimo, mediana, máximo, p90 y p95 | el p95 es el que compara la tesis |
| `http_req_failed` | fracción de solicitudes con error HTTP | con fallas inyectadas sube; en estado normal debe ser 0 % |
| `http_reqs` | total de solicitudes y **tasa por segundo** (throughput) | debe coincidir con la tasa pedida (30 o 50) |
| `iterations` | ejecuciones del script; aquí una por solicitud | ídem |
| `vus` / `vus_max` | usuarios virtuales usados | si llega a `maxVUs`, k6 no pudo sostener la tasa: el sistema está saturado |
| `data_received` / `data_sent` | bytes | informativo |

Para la medición de sobrecarga (H4), `scripts/sobrecarga.sh` guarda este mismo resumen en JSON (`--summary-export`) y `sobrecarga.py` toma de ahí `p(95)` y `rate`.
