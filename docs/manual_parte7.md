
---

## 19. Instalar el prototipo desde cero en otra computadora

Para que cualquiera del equipo lo levante en su máquina (Mac o Windows) sin ayuda.

### 19.1 Requisitos

| Necesitas | Dónde | Comprobación |
|-----------|-------|--------------|
| Docker Desktop | https://www.docker.com/products/docker-desktop/ | `docker --version` y `docker compose version` |
| Python 3.9 o superior | Mac: viene con las Command Line Tools (`xcode-select --install`); Windows: https://www.python.org | `python3 --version` |
| Google Chrome | solo para regenerar las capturas del manual | — |
| 8 GB de RAM y 10 GB de disco libres | — | Docker Desktop → Settings → Resources: asignar al menos 4 CPU y 6 GB |

En Windows, Docker Desktop necesita WSL 2 activado; el instalador lo pide. Los scripts `.sh` se ejecutan desde la terminal de WSL (Ubuntu) o desde Git Bash.

### 19.2 Copiar la carpeta

Copia `prototipo-observabilidad` completa (con sus subcarpetas) a la nueva máquina. No hace falta la carpeta `resultados/` ni `docs/img/`. Si se usa Git:

```
git init && git add . && git commit -m "prototipo de observabilidad"
```

### 19.3 Primer arranque

```
cd prototipo-observabilidad
cp .env.example .env
docker compose config -q            # si no imprime nada, el YAML está bien
scripts/levantar.sh 1
```

La primera vez descarga unas 1,5 GB de imágenes y construye las dos de los servicios: entre 3 y 10 minutos según la conexión. Las siguientes veces tarda menos de un minuto.

### 19.4 Verificación

```
scripts/prueba_humo.sh
```

Debe terminar con `PRUEBA DE HUMO: PASA`. Si falla algún punto, la sección 12 de este manual dice qué revisar.

### 19.5 Dependencias del experimento en el host

```
python3 -m pip install --user -r experimento/requirements.txt
```

Instala `requests`, `pandas`, `numpy` y `scipy`. En Windows, si `python3` no existe, usa `py -3`.

### 19.6 Qué NO copiar entre máquinas

- `.env` con contraseñas (cada uno pone las suyas).
- `resultados/` de otra persona: se mezclarían corridas de máquinas distintas. Cada experimento válido se hace en una sola máquina, documentando CPU, memoria y versión de Docker.

---

## 20. Minikube paso a paso (lo que la tesis declara como orquestador)

La tesis menciona Minikube. El prototipo corre primero en Docker Compose porque es más simple de depurar; llevarlo a Minikube es el paso siguiente y no cambia ni el código ni las reglas. Guía mínima:

### 20.1 Instalar

```
brew install minikube helm            # Mac (con Homebrew). En Windows: choco install minikube kubernetes-helm
minikube start --cpus 4 --memory 8192 --driver docker
kubectl get nodes                     # debe listar un nodo Ready
```

### 20.2 Construir las imágenes dentro de Minikube

```
eval $(minikube docker-env)           # apunta docker al daemon de Minikube
docker build -t prototipo/cuentas:latest -f services/cuentas/Dockerfile services
docker build -t prototipo/transferencias:latest -f services/transferencias/Dockerfile services
```

### 20.3 Instalar la pila de observabilidad con Helm

```
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
helm install prom prometheus-community/kube-prometheus-stack
helm install loki grafana/loki --set deploymentMode=SingleBinary --set loki.commonConfig.replication_factor=1
helm install tempo grafana/tempo
helm install otel open-telemetry/opentelemetry-collector --set mode=deployment --set image.repository=otel/opentelemetry-collector-contrib
```

Cada chart acepta un archivo de valores; el contenido de `observability/*.yaml` de este prototipo es la referencia para configurarlos (receptores OTLP, exporters, metrics-generator, ruler).

### 20.4 Desplegar los microservicios

```
kubectl apply -f k8s/microservicios.yaml
kubectl get pods                      # cuentas y transferencias en Running
minikube service transferencias --url # dirección para k6 y para el experimento
```

### 20.5 Reglas y tablero

- Las reglas de `observability/prometheus/rules/*.yml` se convierten en objetos `PrometheusRule` (mismo contenido dentro de `spec.groups`).
- El tablero `prototipo.json` se importa en Grafana desde Dashboards → New → Import.
- En `experimento/config.py` se cambian las URL por las que devuelva `minikube service --url` o un `kubectl port-forward`.

### 20.6 Qué cambia para la tesis

Nada en los indicadores ni en el diseño. Cambian tres cosas que conviene reportar: el orquestador (Kubernetes en lugar de Compose), la forma de medir CPU y memoria (`kubectl top pod` en lugar de `docker stats`) y la posibilidad de inyectar la caída de dependencia matando el pod de cuentas (`kubectl delete pod`), que es más realista que redirigir a un host inexistente.

---

## 21. Cuestionario de comprobación (20 preguntas con respuesta)

Para estudiar antes de la sustentación. Tapa la columna de la derecha y responde.

| # | Pregunta | Respuesta |
|---|----------|-----------|
| 1 | ¿Cuáles son las tres señales de observabilidad? | Métricas, logs y trazas |
| 2 | ¿Qué las une en este prototipo? | El `trace_id`, que viaja en los logs y en los spans de la misma solicitud |
| 3 | ¿Qué diferencia hay entre monitoreo y observabilidad? | Monitoreo: umbrales sobre señales aisladas. Observabilidad: explicar el estado interno correlacionando señales |
| 4 | ¿Qué herramienta guarda cada señal? | Prometheus (métricas), Loki (logs), Tempo (trazas) |
| 5 | ¿Cómo llegan los datos a esas herramientas? | Los servicios envían OTLP al collector y este los reparte; Prometheus además lee del collector cada 5 s |
| 6 | ¿Qué es un span? | Una operación dentro de una traza, con inicio, fin, servicio, nombre y estado |
| 7 | ¿Qué es el p95? | El valor por debajo del cual está el 95 % de las mediciones |
| 8 | ¿Por qué se usa `rate` con los contadores? | Porque el contador solo sube; `rate` da la velocidad por segundo |
| 9 | ¿Qué significa `for: 10s` en una regla? | La condición debe cumplirse 10 s seguidos antes de disparar |
| 10 | ¿Qué son Pending y Firing? | Condición cumplida pero sin llegar al `for` / alerta disparada |
| 11 | ¿Qué hace Alertmanager? | Recibe, agrupa, silencia y reparte las alertas de Prometheus y Loki |
| 12 | ¿Qué es el ruler de Loki? | El componente que evalúa reglas LogQL y produce alertas desde logs |
| 13 | ¿Qué son las span metrics? | Métricas que Tempo calcula a partir de las trazas (llamadas, errores, latencias por servicio) |
| 14 | ¿En qué se diferencian las condiciones A y B? | A analiza cada señal por separado sin unir por `trace_id`; B correlaciona por `trace_id` y usa señales derivadas |
| 15 | ¿Qué son t0, t1, t2 y t3? | Inyección, primera alerta, servicio localizado, tipo de falla clasificado |
| 16 | ¿Quién produce t2 y t3? | Un procedimiento en código, idéntico en cada corrida; nunca una persona |
| 17 | ¿Por qué la falla de dependencia engaña al análisis en silos? | Porque el síntoma (5xx) aparece en quien llama, y el servicio caído no genera ninguna señal |
| 18 | ¿Cómo distingue el clasificador recursos de dependencia? | Mira primero CPU y memoria; solo llama dependencia a errores de conexión reales, no a timeouts |
| 19 | ¿Cómo se mide la sobrecarga de instrumentar? | Misma carga de k6 con y sin OpenTelemetry (C1 vs C0): CPU, memoria, p95 y throughput |
| 20 | ¿Cuál es la resolución mínima de detección y por qué? | 5 s, porque Prometheus lee y evalúa cada 5 s |
