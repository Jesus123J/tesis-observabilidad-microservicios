# Anexo: fuentes de investigación (abril a diciembre de 2026)

Literatura reciente sobre observabilidad y localización de causa raíz en microservicios, y qué aporta a la tesis.

**Cómo leerlo.** El mes es el de **publicación de la fuente** (primera versión en arXiv o fecha de Crossref), no el de
consulta. La búsqueda se hizo el **19 de diciembre de 2026**. Se revisaron el título, los autores y el **resumen**; antes
de citar una fuente en la tesis hay que leer el texto completo. Salvo que se indique otra cosa, son **preprints de
arXiv** y no se comprobó si pasaron revisión por pares. Referencias completas en [`referencias.bib`](referencias.bib).

## 1. Búsqueda

| Base | Consulta | Filtro |
|------|----------|--------|
| arXiv (API) | `(microservice OR microservices) AND ("root cause" OR observability OR OpenTelemetry OR "fault localization" OR "distributed tracing")`, en el resumen | enviados del 2026-04-01 al 2026-12-31 |
| Crossref (API) | `microservices observability root cause analysis OpenTelemetry` | publicados del 2026-04-01 al 2026-12-31; primeros 40 resultados |

Selección intencional, por relación con las variables, las hipótesis o las amenazas a la validez de la tesis. No es una
revisión sistemática. Diciembre solo cubre hasta la fecha de búsqueda.

## 2. Fuentes por mes

### Abril

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Pham et al., *TORAI* ([2604.13522](https://arxiv.org/abs/2604.13522)) | Localiza la causa con varias fuentes de telemetría sin exigir el grafo de llamadas; trata los servicios sin trazas («puntos ciegos») | La condición B depende de que haya traza: es una limitación que conviene declarar |
| Yang et al., *Gleaner* ([2604.16810](https://arxiv.org/abs/2604.16810)) | Muestreo de trazas en línea; con 1 % de muestreo mejora la localización entre 42 % y 107 % frente al siguiente mejor muestreador | El prototipo muestrea el 100 %; sirve para discutir el paso a producción |
| Wang et al., *NexusRCL* ([2604.26670](https://arxiv.org/abs/2604.26670)) | La propagación de fallas es asimétrica y dominan las interacciones entre servicio y host | Falla por agotamiento de recursos; uso de A@k |

### Mayo

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Liu et al., *HyperODE RCA* ([2605.00351](https://arxiv.org/abs/2605.00351)) | Fusiona logs, trazas, métricas, entidades y eventos; supera a sus líneas base en Tianchi AIOps | Antecedente de la correlación de señales (condición B) |
| Naakka et al., *LATS-RCA* ([2605.03505](https://arxiv.org/abs/2605.03505)) | 91,3 % de acierto en el benchmark LO2, pero 65,1 % en incidentes reales de producción | Validez externa: un resultado de laboratorio no se traslada sin más a producción |

### Junio

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Pham, *Anomaly Detection and RCA for Microservice Systems* ([2606.09942](https://arxiv.org/abs/2606.09942)) | Tesis del autor principal de RCAEval; señala que detección y localización suelen estudiarse por separado | Marco teórico; justifica medir TD, TL y TTD en una misma corrida |
| Hu et al., auditoría de benchmarks ([2606.29159](https://arxiv.org/abs/2606.29159)) | Un promedio global puede ocultar inversiones entre subsistemas; de 23 artículos revisados, ninguno publica los resultados por caso | Respalda el análisis por tipo de falla y publicar `resultados.csv` |
| Cai et al., AIOps2025 y RCA100 ([2606.29193](https://arxiv.org/abs/2606.29193)) | Más de 500 casos etiquetados; separa localización, tipo de falla y razonamiento | Misma separación que t2 (dónde) y t3 (qué tipo) |

### Julio

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Gopal y Krishnan, OpenRCA ([2607.13548](https://arxiv.org/abs/2607.13548)) | Analiza los errores de un agente de causa raíz y audita la cadena de evidencia | Interés de guardar la evidencia usada por cada procedimiento |
| Tan et al., *SequenceFI* ([2607.20050](https://arxiv.org/abs/2607.20050)) | Inyección de fallas que controla el momento de activación; 450 ensayos válidos en cuatro benchmarks | Diseño de la inyección (t0) y sus límites |
| Batista et al., *Spanergy* ([2607.24902](https://arxiv.org/abs/2607.24902)) | Activar las trazas de OpenTelemetry aumentó un 59,1 % la energía total del experimento frente a no instrumentar | **H4**: indicio de que la sobrecarga puede ser alta. Mide energía, no CPU ni memoria: no es comparable directamente con el umbral del 10 % |

### Agosto

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Yakhin, principios con OpenTelemetry ([10.1186/s43067-026-00385-3](https://doi.org/10.1186/s43067-026-00385-3)), artículo de revista | Compara tres topologías de recolección: sidecar, gateway y gestionada | Justifica el uso de OTLP y de un collector central |
| Khan y Farea, *eIRWR* ([2608.08073](https://arxiv.org/abs/2608.08073)) | Las anomalías más fuertes suelen estar en las víctimas y no en el origen | Explica por qué puede fallar la condición A, que vota por el servicio con peor métrica |

### Septiembre

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Buljić, estudio controlado sobre RCAEval ([2609.27069](https://arxiv.org/abs/2609.27069)) | RCAEval inyecta fallas en solo cinco servicios por sistema; un método que no lee telemetría ubica al culpable entre los cinco primeros en el 99,7 % de los casos | **Amenaza directa a PL**: ver la sección 3 |
| Alves et al., *RADAR* ([2609.31292](https://arxiv.org/abs/2609.31292)) | Muestreo dinámico sobre OpenTelemetry; 99,0 % menos CPU y 97,4 % menos red que la recolección completa | H4 y trabajo futuro sobre muestreo |
| Muhammad et al., *Where RCA Fails* ([2609.36686](https://arxiv.org/abs/2609.36686)) | top@k mezcla no considerar la causa con ordenarla mal; en microservicios, lo primero está casi resuelto (98 a 100 %) | Interpretación de A@1 y A@3 |

### Octubre

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Fagbola, core bancario en microservicios ([2610.30212](https://arxiv.org/abs/2610.30212)) | Compara dos despliegues de una plataforma bancaria; de 16 fallas inyectadas, las comprobaciones detectaron 10, las pruebas de comportamiento 5 y una escapó | Antecedente del sector bancario con inyección de fallas |
| Bi et al., *Free to Look, Free to Reason* ([2610.35767](https://arxiv.org/abs/2610.35767)) | En 90 casos, agentes simples superan a agentes con pasos prescritos, que a veces se saltan la evidencia decisiva | Contrapunto al procedimiento fijo de la tesis, que se elige por reproducibilidad |

### Noviembre

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Duru et al., fintech con pérdida de telemetría ([10.58175/gjarr.2026.4.4.0091](https://doi.org/10.58175/gjarr.2026.4.4.0091)), artículo de revista | 85,6 % de acierto con un grafo frente a 42,0 % al elegir la mayor anomalía. Son **600 incidentes sintéticos** | Cercano al contraste entre A y B en el sector financiero; evaluar la calidad de la revista antes de citarlo |
| Lee et al., perfiles sin falla ([2611.02416](https://arxiv.org/abs/2611.02416)) | Usa el periodo sin fallas para separar el ruido habitual de la evidencia; 48,7 % de acierto en el conjunto *Bank* | Importancia de la línea base y del enfriamiento de 90 s |

### Diciembre

| Fuente | Qué aporta según su resumen | Relación con la tesis |
|--------|------------------------------|-----------------------|
| Li et al., *Object-Grounded Evidence Access* ([2612.24256](https://arxiv.org/abs/2612.24256)) | Seguir objetos entre fuentes de telemetría baja la mediana de 155,4 a 112,9 s en 91 incidentes; el aumento de aciertos (77 a 84) no es significativo (McNemar, p = 0,0654) | **La más cercana a H2 y H3**: correlacionar ahorra tiempo aunque el acierto cambie poco. También usa McNemar |
| Husom et al., *Harness Matters* ([2612.24182](https://arxiv.org/abs/2612.24182)) | 47 casos de RCAEval; el rendimiento depende también de cómo se accede a la telemetría | Apoya que el modo de análisis sea la variable independiente |

## 3. Qué implican para el diseño

1. **PL puede no discriminar.** En `experimento/config.py` las cuatro fallas tienen como responsable a `cuentas`.
   Responder siempre «cuentas» acertaría el 100 % sin mirar la telemetría, el mismo problema que Buljić describe en
   RCAEval. Se recomienda añadir fallas cuyo responsable sea `transferencias`, o declarar la limitación e informar ese
   acierto base junto a PL.
2. **A@3 equivale a A@2.** Con dos servicios el ranking tiene como máximo dos posiciones. No mide orden fino, sino si el
   responsable llegó a aparecer: en los [resultados](investigacion/07_resultados.md), 50,0 % en A y 100,0 % en B.
3. **H4 debe leerse con cautela.** El prototipo muestrea el 100 % de las trazas. Gleaner y RADAR indican que el muestreo
   cambia tanto el costo como la información disponible; el resultado valdrá solo para esa configuración.
4. **Publicar los resultados por corrida.** `.gitignore` excluye `resultados/*.csv`; al terminar el experimento conviene
   versionar `plan.csv` y `resultados.csv`, en línea con la recomendación de Hu et al.

Son propuestas: este anexo no modifica el código ni el diseño del experimento.

## 4. Fuentes base ya mencionadas en la tesis

Anteriores al periodo, citadas en [`poblacion_muestra_procedimiento.md`](poblacion_muestra_procedimiento.md) sin referencia completa.

| Fuente | DOI |
|--------|-----|
| RCAEval (Pham et al., 2025) | [10.1145/3701716.3715290](https://doi.org/10.1145/3701716.3715290) |
| Eadro (Lee et al., 2023) | [10.1109/ICSE48619.2023.00150](https://doi.org/10.1109/icse48619.2023.00150) |
| Nezha (Yu et al., 2023) | [10.1145/3611643.3616249](https://doi.org/10.1145/3611643.3616249) |
| Wohlin et al. (2012), *Experimentation in Software Engineering* | [10.1007/978-3-642-29044-2](https://doi.org/10.1007/978-3-642-29044-2) |
| Cohen (1988), *Statistical Power Analysis for the Behavioral Sciences* | [10.4324/9780203771587](https://doi.org/10.4324/9780203771587) (reedición digital de 2013) |
