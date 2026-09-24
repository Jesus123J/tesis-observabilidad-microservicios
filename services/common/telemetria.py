# -*- coding: utf-8 -*-
"""
Configuración de OpenTelemetry (trazas, métricas y logs) para los microservicios del prototipo.
Con OTEL_ENABLED=0 el servicio corre SIN instrumentación (configuración C0 para medir la sobrecarga, OE4/H4).
"""
import logging
import os
import threading
import time

OTEL = os.getenv("OTEL_ENABLED", "1") == "1"
FORMATO_PLANO = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
FORMATO_OTEL = "%(asctime)s %(levelname)s [%(name)s] trace_id=%(otelTraceID)s span_id=%(otelSpanID)s %(message)s"


def configurar(nombre_servicio: str):
    """Inicializa proveedores OTLP hacia el collector. Devuelve el meter (o None si OTel está apagado)."""
    if not OTEL:
        logging.basicConfig(level=logging.INFO, format=FORMATO_PLANO)
        return None

    from opentelemetry import metrics, trace
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.logging import LoggingInstrumentor
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://otel-collector:4317")
    recurso = Resource.create({
        "service.name": nombre_servicio,
        "service.namespace": "banco",
        "deployment.environment": "prototipo",
    })

    # Trazas: BatchSpanProcessor (declarado en la tesis) y muestreo 100 % para el experimento.
    tp = TracerProvider(resource=recurso)
    tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True)))
    trace.set_tracer_provider(tp)

    # Métricas: exportación periódica cada 5 s (misma resolución que el scrape de Prometheus).
    lector = PeriodicExportingMetricReader(OTLPMetricExporter(endpoint=endpoint, insecure=True), export_interval_millis=5000)
    mp = MeterProvider(resource=recurso, metric_readers=[lector])
    metrics.set_meter_provider(mp)

    # Logs: el LoggingHandler adjunta trace_id y span_id a cada registro (correlación logs ↔ trazas).
    lp = LoggerProvider(resource=recurso)
    lp.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(endpoint=endpoint, insecure=True)))
    LoggingInstrumentor().instrument(set_logging_format=False)
    logging.basicConfig(level=logging.INFO, format=FORMATO_OTEL)
    logging.getLogger().addHandler(LoggingHandler(level=logging.INFO, logger_provider=lp))
    return metrics.get_meter(nombre_servicio)


def instrumentar_app(app):
    """Instrumentación automática de FastAPI (servidor) y httpx (cliente) para propagar el contexto de traza."""
    if not OTEL:
        return
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    FastAPIInstrumentor.instrument_app(app)
    HTTPXClientInstrumentor().instrument()


class Metricas:
    """Métricas explícitas con nombres estables para las reglas de alerta (no dependen de la versión de semconv)."""

    def __init__(self, meter, nombre_servicio: str):
        self.servicio = nombre_servicio
        self.activo = meter is not None
        if not self.activo:
            return
        import psutil
        self._proc = psutil.Process()
        self.duracion = meter.create_histogram("banco_http_duracion_ms", description="Duración de solicitudes HTTP (ms); los intervalos por defecto de OTel son en ms")
        self.solicitudes = meter.create_counter("banco_http_solicitudes", description="Solicitudes HTTP atendidas")
        meter.create_observable_gauge("banco_proceso_cpu_porcentaje", callbacks=[self._cpu], description="CPU del proceso (%)")
        meter.create_observable_gauge("banco_proceso_memoria_mb", callbacks=[self._mem], description="Memoria RSS del proceso (MB)")
        self._proc.cpu_percent(None)

    def _cpu(self, options):
        from opentelemetry.metrics import Observation
        yield Observation(self._proc.cpu_percent(None), {"servicio": self.servicio})

    def _mem(self, options):
        from opentelemetry.metrics import Observation
        yield Observation(self._proc.memory_info().rss / (1024 * 1024), {"servicio": self.servicio})

    def registrar(self, ruta: str, codigo: int, segundos: float):
        if not self.activo:
            return
        attrs = {"servicio": self.servicio, "ruta": ruta, "codigo": str(codigo)}
        self.duracion.record(segundos * 1000.0, attrs)
        self.solicitudes.add(1, attrs)
