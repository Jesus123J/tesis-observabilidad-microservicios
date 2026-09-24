
---

## 9. Guía práctica: saltó una alerta, ¿de dónde viene?

Este capítulo es el que hay que tener a mano. Cuatro casos reales, con el mismo orden de pasos.

### 9.0 El orden de pasos, siempre el mismo

1. **Tablero** (Grafana): mira la tabla de alertas activas. Anota `alertname`, `condicion` y `senal`. Mira qué panel está fuera de umbral.
2. **Logs de error** (mismo tablero, fila 3): lee el primer mensaje de error. Casi siempre dice literalmente qué pasó.
3. **Traza**: desde el log, clic en el `trace_id`. Busca el span en rojo más profundo. Ese servicio es el responsable.
4. **Confirma con los recursos**: si no hay rojo pero hay lentitud, mira CPU y memoria del servicio señalado.
5. **Lee el diagnóstico del notificador** en `resultados/notificaciones.log` (o en tu correo) y compáralo con lo que dedujiste.
6. **Actúa**: en el prototipo, `curl -X DELETE localhost:800X/falla`; en un sistema real, reiniciar, escalar o corregir el servicio señalado.

### 9.1 Caso "error": cuentas devuelve 500

![Tablero durante la falla de error](img/g11_tablero_error.png)

*Qué ves:* el panel de errores 5xx sube para los dos servicios; el de spans con error sube para transferencias; la tabla de alertas muestra `ErroresHTTP_A`, `ErroresHTTP_B`, `SpansConError_B`, `LogsError_B` y `LlamadasFallidas_B`; en logs, líneas "falla inyectada: respuesta 500 forzada" (cuentas) y "cuentas respondio 500" (transferencias).

*Cómo se llega al origen:* el log de transferencias ya nombra a cuentas. La traza lo confirma: el span rojo más profundo es `cuentas GET /cuentas/{id_cuenta}` con `http.status_code = 500`.

*Diagnóstico del notificador:* "Servicio responsable: cuentas. Tipo de falla: error."

### 9.2 Caso "dependencia": transferencias no encuentra a cuentas

![Tablero durante la caída de dependencia](img/g17_tablero_dependencia.png)

*Qué ves:* errores 5xx al 100 % **solo en transferencias**; cuentas se ve perfectamente sano (porque nadie le llega). Alertas `LogsConexion_B` y `LogsError_B` primero, `ErroresHTTP_A` unos segundos después. Logs: `error de conexion con cuentas (http://cuentas-inexistente:9): ConnectError`.

![Logs de la caída de dependencia](img/g19_logs_dependencia.png)

*Cómo se llega al origen:* aquí está la diferencia entre las dos condiciones. Mirando solo métricas, el único servicio con problemas es transferencias, y ahí apunta el análisis en silos (en la corrida de prueba, la condición A señaló `transferencias`). La traza muestra un span cliente en rojo hacia `cuentas-inexistente:9` **sin span servidor de cuentas**: la llamada nunca llegó. Conclusión: el responsable es cuentas (está caído o inalcanzable) y el tipo es dependencia. La condición B lo dijo bien.

### 9.3 Caso "latencia": cuentas responde 1,5 s tarde

![Tablero durante la falla de latencia](img/g21_tablero_latencia.png)

*Qué ves:* el p95 se dispara en los dos servicios (transferencias hereda la espera). Sin errores, sin logs de error. Alertas `LatenciaAlta_A`, `LatenciaAlta_B` y `LatenciaSpans_B`.

*Cómo se llega al origen:* no hay logs de error y las métricas culpan a los dos. Hay que abrir una traza lenta (`{ duration > 1s }`): el span de cuentas ocupa casi toda la barra. En la corrida de prueba, A señaló transferencias (mayor p95 absoluto) y B señaló cuentas (mayor tiempo propio).

### 9.4 Caso "recursos": cuentas satura la CPU

![Tablero durante la falla de recursos](img/g23_tablero_recursos.png)

*Qué ves:* la CPU de cuentas cruza el 80 %; con el tiempo aparecen timeouts en transferencias y algo de latencia. Alertas `CpuAlta_A` y `CpuAlta_B`.

![CPU en Prometheus](img/g24_cpu_prom.png)

*Cómo se llega al origen:* aquí la métrica de recursos es directa y las dos condiciones aciertan. La trampa está en el **tipo**: los timeouts que provoca la saturación generan logs "error de conexion… ReadTimeout" que parecen una caída de dependencia. Por eso el clasificador mira primero CPU y memoria, y solo llama "dependencia" a los errores de conexión reales (`ConnectError`, host inexistente), nunca a un timeout.

### 9.5 Resumen de pistas

| Si ves… | Probablemente es… | Confírmalo en… |
|---------|-------------------|----------------|
| 5xx en los dos servicios y logs "respondio 500" | error en el servicio llamado | span rojo más profundo en la traza |
| 5xx solo en el que llama, logs "ConnectError" | dependencia caída | span cliente rojo sin hijo |
| p95 alto sin errores | latencia en el servicio con mayor tiempo propio | barra más larga en la traza |
| CPU o memoria sobre el umbral | recursos | panel de CPU/memoria del servicio |
| Timeouts con CPU alta | recursos, no dependencia | CPU primero, mensaje después |

---

## 10. El notificador: que el aviso te llegue

### 10.1 Cómo funciona

1. Prometheus o Loki disparan una alerta con `condicion="B"`.
2. Alertmanager la envía por webhook a `http://notificador:8080/alerta`.
3. El notificador ejecuta el **mismo procedimiento B del experimento** (`localizador.procedimiento_B`) sobre los últimos dos minutos de telemetría.
4. Arma el mensaje y lo entrega por tres canales: siempre al archivo `resultados/notificaciones.log`; por correo si hay SMTP configurado; por Telegram si hay bot configurado. Evita repetir el mismo diagnóstico en menos de dos minutos.

Mensaje real generado durante las pruebas:

```
DIAGNÓSTICO AUTOMÁTICO  2026-09-23 23:15:01
Alerta que lo disparó: LogsConexion_B (señal: logs)
Servicio responsable: cuentas   (ranking: cuentas > transferencias)
Tipo de falla: dependencia
trace_id: be5d4c4598c369c5408e85754838d18e
Evidencia: {"codigo": null, "latencia_ms": 9.47, "cpu": 0.6, "mem": 90.6, "conexion": true}
Ver tablero: http://localhost:3000/d/prototipo-observabilidad
Ver traza: http://localhost:3000/explore?...  (enlace directo a la traza)
```

### 10.2 Configurar el correo con Gmail, paso a paso

Gmail no acepta la contraseña normal desde programas. Hay que crear una **contraseña de aplicación**:

1. Entra a https://myaccount.google.com → **Seguridad**.
2. Activa la **verificación en dos pasos** si no está activa.
3. Busca **Contraseñas de aplicaciones** (o entra a https://myaccount.google.com/apppasswords). Escribe un nombre ("prototipo") y pulsa Crear. Copia las 16 letras.
4. En la carpeta del prototipo, edita `.env`:
   ```
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=tu-correo@gmail.com
   SMTP_PASS=las16letras
   CORREO_DESTINO=tu-correo@gmail.com
   ```
5. `docker compose up -d notificador`.
6. Comprueba: `curl localhost:8080/salud` debe decir `"correo": true`.
7. Provoca una falla: `curl -X POST localhost:8001/falla -H 'Content-Type: application/json' -d '{"tipo":"error","parametros":{"proporcion":0.6}}'` con tráfico activo. En menos de un minuto llega el correo. Limpia con `curl -X DELETE localhost:8001/falla`.

Si no llega: `docker compose logs notificador` muestra la razón (contraseña, puerto bloqueado por la red del banco, etc.).

### 10.3 Configurar Telegram

1. En Telegram, habla con **@BotFather**, `/newbot`, sigue las preguntas y copia el **token**.
2. Habla con **@userinfobot** para obtener tu **chat id** (un número).
3. Escríbele cualquier cosa a tu bot nuevo (si no, no puede enviarte mensajes).
4. En `.env`: `TELEGRAM_TOKEN=…` y `TELEGRAM_CHAT_ID=…`, luego `docker compose up -d notificador`.

---

## 11. Ejecutar el experimento de la tesis

### 11.1 Una corrida, paso a paso, y dónde mirar mientras corre

```
cd experimento
python3 plan_experimental.py --repeticiones 15 --semilla 2026      # genera resultados/plan.csv
python3 corrida.py --plan ../resultados/plan.csv --salida ../resultados/resultados.csv
```

Mientras corre, la terminal imprime por corrida: `t0`, la falla, y al final `TD_A`, `TD_B`, los rankings y los tipos. En Grafana se ve la falla aparecer y desaparecer cada 4 o 5 minutos. **No toques nada** durante una corrida válida: ni fallas manuales, ni silencios, ni reinicios.

### 11.2 Leer el CSV

Cada fila es una corrida. Columnas clave:

| Columna | Significado |
|---------|-------------|
| `t0` | época Unix de la inyección |
| `t1_A`, `t1_B` | `startsAt` de la primera alerta de cada condición (vacío si no detectó en 180 s) |
| `t2_A`, `t2_B` | cuándo cada procedimiento emitió el servicio |
| `t3_A`, `t3_B` | cuándo emitió el tipo de falla |
| `ranking_A`, `ranking_B` | servicios en orden de sospecha, separados por `\|` |
| `acierto_A`, `acierto_B` | 1 si el primero del ranking es el responsable real |
| `tipo_A`, `tipo_B`, `acierto_tipo_*` | tipo clasificado y si coincide con el inyectado |
| `evidencia_*` | JSON con lo que vio cada procedimiento |

### 11.3 El informe

```
python3 analisis.py --entrada ../resultados/resultados.csv --salida ../resultados/informe_analisis.md
```

Produce: descriptivos por indicador y condición; contrastes por hipótesis (prueba, p, tamaño del efecto, reducción relativa con intervalo del 95 %); McNemar para la precisión; A@1 y A@3; análisis por tipo de falla con corrección de Holm. La sección "Lectura" del informe dice cómo decidir cada hipótesis.

Resultado de la corrida de prueba de 4 fallas (solo ilustrativo, n = 1 por tipo):

| Indicador | A | B |
|-----------|---|---|
| Tiempo de detección medio | 21,2 s | 19,8 s |
| Precisión de localización | 25 % | 100 % |
| A@1 / A@3 | 25 / 50 % | 100 / 100 % |

### 11.4 La sobrecarga

```
for n in 1 2 3 4 5 6 7 8 9 10; do scripts/sobrecarga.sh C0 $n; scripts/sobrecarga.sh C1 $n; done
python3 experimento/sobrecarga.py --carpeta resultados/sobrecarga
```

Cada llamada levanta los servicios con o sin OpenTelemetry, muestrea CPU y memoria con `docker stats` y corre k6 12 minutos. El script final compara C0 y C1 con Welch o Mann-Whitney y decide la no inferioridad frente al umbral de H4.

---

## 12. Problemas frecuentes

| Problema | Causa | Solución |
|----------|-------|----------|
| El tablero muestra "No data" en todo | Sin tráfico o rango de tiempo incorrecto | `scripts/carga.sh`; rango "Last 15 minutes" |
| Alertas nunca pasan de Pending | La condición se cumple a ratos, menos de 10 s seguidos | Es correcto: el `for` filtra picos; aumenta la proporción de la falla o baja `for` solo para pruebas |
| Los logs no tienen `trace_id` | El log se escribe fuera de un span (por ejemplo, al arrancar) | Normal para logs de arranque; en solicitudes debe estar |
| Tempo no muestra spans de cuentas | La propagación no funciona: `HTTPXClientInstrumentor` no instrumentado | Revisar `instrumentar_app` al final de `app.py` |
| `LatenciaAlta` siempre disparada | Histograma en segundos con cubos en ms (error corregido el 23/09) | Métrica `banco_http_duracion_ms` |
| El experimento no detecta nada (`TD=None`) | Alertmanager sin alertas, o parser de fecha | Ver `curl localhost:9093/api/v2/alerts`; el parser está corregido |
| `docker compose up` falla por una imagen inexistente | Etiqueta retirada del registro | `docker manifest inspect imagen:tag` y ajustar `docker-compose.yml` |
| El notificador no envía correo | SMTP mal configurado o red que bloquea el 587 | `docker compose logs notificador` |
| Grafana pide contraseña | Se desactivó el acceso anónimo | admin / admin, o restaurar `GF_AUTH_ANONYMOUS_ENABLED` en compose |

---

## 13. Glosario

- **Alerta**: regla que se evalúa periódicamente y cambia a "firing" cuando su condición se cumple durante el tiempo `for`.
- **A@k**: porcentaje de corridas en las que el servicio correcto está entre los k primeros del ranking.
- **Collector**: proceso que recibe telemetría OTLP y la reenvía a los almacenes.
- **Condición A / B**: análisis independiente / correlacionado de las señales (variable independiente de la tesis).
- **Contador, gauge, histograma**: tipos de métrica: solo sube / sube y baja / distribución en cubos.
- **Correlación**: unir señales distintas de la misma solicitud, aquí por `trace_id`.
- **Firing / Pending / Inactive**: estados de una alerta.
- **LogQL / PromQL / TraceQL**: lenguajes de consulta de Loki, Prometheus y Tempo.
- **Metrics-generator**: componente de Tempo que crea métricas a partir de trazas.
- **OTLP**: protocolo de OpenTelemetry para enviar señales.
- **p95**: valor que deja por debajo al 95 % de las observaciones.
- **Rate**: tasa por segundo de un contador en una ventana.
- **Ruler**: componente de Loki (o Prometheus) que evalúa reglas de alerta.
- **Scrape**: acción de Prometheus de ir a leer métricas a un destino.
- **Span**: una operación dentro de una traza, con inicio, fin, servicio y estado.
- **Structured metadata**: campos de un log que Loki guarda sin indexar pero permite filtrar (`trace_id`, `severity_text`).
- **t0, t1, t2, t3**: inyección, detección, localización, diagnóstico.
- **TD, TL, TTD, PL, SO**: tiempo de detección, de localización, total de diagnóstico, precisión de localización, sobrecarga.
- **trace_id**: identificador de 32 hexadecimales que comparten todos los spans y logs de una solicitud.
- **Webhook**: llamada HTTP que un sistema hace a otro cuando ocurre un evento (Alertmanager → notificador).
