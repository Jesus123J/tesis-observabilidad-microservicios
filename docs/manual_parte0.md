# Manual de observabilidad del prototipo

**Integración de observabilidad avanzada para el diagnóstico eficiente de fallas en microservicios del sector bancario, Lima 2026**

Universidad Tecnológica del Perú · Facultad de Ingeniería · Ingeniería de Software · Taller de Investigación

Autores: Thiago Jesús Gutiérrez De La Torre · Erika Maricarmen Hora Campos
Asesor: Mg. Ing. Santiago Salomón Aliaga Pinedo

Versión 1.0 · 23 de septiembre de 2026 · Documento de uso del prototipo experimental (Docker Compose, OpenTelemetry, Prometheus, Alertmanager, Loki, Tempo, Grafana)

---

## Cómo usar este manual

Este manual acompaña a la carpeta `prototipo-observabilidad`. Está pensado para tres lecturas distintas:

| Si quieres… | Lee |
|-------------|-----|
| Levantar el sistema y ver algo en 15 minutos | Capítulos 1 y 3, y la práctica 3 del capítulo 16 |
| Entender cada herramienta y qué significa cada pantalla | Capítulos 3 a 8 |
| Saber de dónde vino un error cuando salta una alerta | Capítulo 9 (guía práctica) y 10 (notificador) |
| Ejecutar y leer el experimento de la tesis | Capítulos 11, 22 y 23, más el anexo de población y muestra |
| Preparar la sustentación | Secciones 18.4, 18.5, capítulos 21 y 26 |
| Instalarlo en otra máquina o en Minikube | Capítulos 19 y 20 |

**Convenciones.** Los comandos van en bloques de código y se ejecutan desde la carpeta `prototipo-observabilidad` salvo que se indique otra cosa. Las rutas de archivos van en `tipo máquina`. Debajo de cada captura hay un párrafo en cursiva que empieza con *Qué ves* y explica los elementos de la pantalla. Las direcciones `localhost` corresponden a la máquina donde corre Docker.

**Qué contiene la carpeta** (mapa rápido):

```
prototipo-observabilidad/
├── services/         código de los microservicios (cuentas, transferencias) e instrumentación
├── observability/    configuración de collector, Prometheus, reglas, Alertmanager, Loki, Tempo, Grafana
├── experimento/      inyector, detección, localización A y B, corridas, análisis, sobrecarga
├── notificador/      diagnóstico automático y avisos
├── load/             scripts de carga k6
├── scripts/          levantar, carga, prueba de humo, sobrecarga, capturas, construir este manual
├── k8s/              manifiestos para Minikube
├── docs/             este manual, bitácora, mapeo con la tesis, población y muestra, imágenes
└── resultados/       plan, CSV de corridas, informes, notificaciones
```
