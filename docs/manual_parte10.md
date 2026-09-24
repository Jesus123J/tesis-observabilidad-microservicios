
---

## 28. Cómo extender el prototipo

Tres ampliaciones que un jurado puede pedir o que el equipo puede necesitar, con los pasos exactos.

### 28.1 Agregar un tercer microservicio (por ejemplo, `clientes`)

1. Copia `services/cuentas` a `services/clientes`; en `app.py` cambia `SERVICIO = "clientes"` y los endpoints de negocio.
2. Copia el bloque `cuentas:` del `docker-compose.yml` como `clientes:` con puerto `8003:8000` y `dockerfile: clientes/Dockerfile`.
3. En `transferencias/app.py`, llama a `http://clientes:8000/...` con el mismo `httpx.AsyncClient` (la traza se propaga sola).
4. Agrega `"clientes"` a `SERVICIOS` en `experimento/config.py`. Las reglas no cambian: usan `by (service_name)`.
5. `docker compose up -d --build clientes transferencias`. Comprueba en el grafo de servicios que aparece el nodo nuevo.

Las alertas, el tablero y los procedimientos de localización funcionan sin cambios porque agrupan por `service_name`.

### 28.2 Agregar un tipo de falla nuevo (por ejemplo, `memoria` como tipo propio)

1. En `services/common/fallas.py`, la rama `recursos` ya acepta `"modo": "memoria"`. Para tratarla como tipo aparte, añade en `activar` un `elif tipo == "memoria": _memoria.append(bytearray(mb * 1024 * 1024))`.
2. En `experimento/config.py`, añade a `FALLAS`: `"memoria": {"inyectar_en": "cuentas", "responsable": "cuentas", "parametros": {"mb": 380}}`.
3. En `localizador.clasificar`, decide cómo se distingue de `recursos` (por ejemplo, devolver `"memoria"` si `mem > 350` y `cpu < 80`).
4. Regenera el plan: ahora serán 5 fallas × repeticiones. Actualiza la Tabla 1 de la tesis y el análisis por tipo (Holm pasa a 5 comparaciones automáticamente).

### 28.3 Cambiar el muestreo de trazas (para producción)

El prototipo guarda el 100 % de las trazas, adecuado para el experimento pero caro en producción. Para muestrear el 10 %:

```python
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased
tp = TracerProvider(resource=recurso, sampler=TraceIdRatioBased(0.1))
```

Consecuencia que hay que declarar: con muestreo, la condición B podría no tener la traza de una falla concreta; la práctica habitual es muestrear siempre las trazas con error (*tail-based sampling* en el collector, procesador `tail_sampling`). Es un buen tema de trabajo futuro.

### 28.4 Cambiar la resolución de detección

En `observability/prometheus/prometheus.yml`, `scrape_interval` y `evaluation_interval` a `2s`, y en `telemetria.py`, `export_interval_millis=2000`. Baja el límite de resolución de 5 s a 2 s a costa de más carga en Prometheus. Si se cambia, hay que cambiarlo **antes** de las corridas válidas y reportarlo.

### 28.5 Conectar un sistema real en lugar del prototipo

Cualquier servicio instrumentado con OpenTelemetry que envíe OTLP a `localhost:4317` aparece automáticamente en Prometheus, Loki, Tempo y el tablero. Solo hay que: (1) que use el mismo `service.name` en el `resource`; (2) que exponga métricas con los nombres `banco_*` o adaptar las reglas; (3) que sus logs pasen por el `LoggingHandler` de OTel para llevar `trace_id`. Los endpoints `/falla` no son necesarios: las fallas reales las produce el sistema.

---

## 29. Qué muestra el prototipo de cada antecedente de la tesis

Relación entre lo que se ve en pantalla y los trabajos citados en el Entregable 02, útil para la discusión de resultados.

| Antecedente | Qué aportó a la tesis | Dónde se ve en el prototipo |
|-------------|-----------------------|-----------------------------|
| Liu et al. (2024), LMGD: logs + métricas | Combinar dos señales mejora la detección | Panel de errores (métrica) y panel de logs mostrando la misma falla; la condición B usa ambas |
| Lee et al. (2023), Eadro: tres señales, HR@1 0,99 | La correlación conjunta localiza mejor; se evalúa en precisión, no en tiempo | El procedimiento B (traza → span → logs) y las columnas A@1/A@3 del informe; TD y TL son el aporte que Eadro no mide |
| Colarusso et al. (2024), pipeline de trazas | Las trazas revelan interacciones y cuellos de botella | El diagrama de traza (§7.2) y el grafo de servicios |
| Hammad et al. (2025), sobrecarga de instrumentación | Instrumentar cuesta CPU, memoria y latencia | Configuraciones C0/C1 y `sobrecarga.py` (H4) |
| Fauziah y Surantha (2026), banca monolito → microservicios | Más componentes que observar | Dos servicios en lugar de uno; tres llamadas internas por transferencia visibles en el panel de tráfico |
| Espinosa-Luna et al. (2025), Prometheus + Loki + IA | Misma pila, diagnóstico automático, tiempos de aviso | El notificador (§10) mide también cuánto tarda el aviso |
| Risco Ganoza y Molina Icaza (2023), DevSecOps en banco | Monitoreo como etapa del ciclo en la banca peruana | La pila completa como parte del despliegue; pruebas unitarias y de humo (§8 del README) |
| Cruz Arocutipa (2025), Kubernetes + Prometheus + caos | Inyección controlada de fallas como método | `fallas.py` y el plan aleatorio; capítulo 20 para Minikube |
| Olano Garces et al. (2025), tiempo de atención de incidentes | El tiempo como medida de eficiencia | TD, TL y TTD |
| Solano Condor (2025), gestión de incidentes con cifras | Indicadores pre/post con diseño experimental | Diseño pareado A/B y el informe estadístico |
| Indecopi (2025), sanción por falla y aviso tardío | Cinco horas entre identificar la causa y comunicar | El notificador avisa en segundos con el servicio responsable: es la respuesta técnica a ese caso |
