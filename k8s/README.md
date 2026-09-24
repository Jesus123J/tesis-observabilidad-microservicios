# Despliegue en Minikube (opcional)

La tesis declara Minikube como orquestador. Para no bloquear el trabajo mientras se instala, el prototipo corre
primero con Docker Compose, que reproduce la misma topología (dos microservicios, collector, Prometheus, Tempo, Loki,
Grafana, Alertmanager). Los manifiestos de esta carpeta despliegan los dos microservicios; la pila de observabilidad
se instala con los charts oficiales de Helm:

```
minikube start --cpus 4 --memory 8192
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm install prom prometheus-community/kube-prometheus-stack
helm install loki grafana/loki --set deploymentMode=SingleBinary
helm install tempo grafana/tempo
helm install otel open-telemetry/opentelemetry-collector --set mode=deployment
kubectl apply -f k8s/
```

Las reglas de alerta de `observability/prometheus/rules` se cargan como `PrometheusRule` y los scripts de
`experimento/` funcionan igual apuntando a los servicios expuestos con `minikube service --url`.
