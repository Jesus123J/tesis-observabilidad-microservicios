# -*- coding: utf-8 -*-
"""Direcciones de la pila (Docker Compose local) y parámetros del experimento."""
import os

URL = {
    "cuentas": os.getenv("URL_CUENTAS", "http://localhost:8001"),
    "transferencias": os.getenv("URL_TRANSFERENCIAS", "http://localhost:8002"),
    "prometheus": os.getenv("URL_PROMETHEUS", "http://localhost:9090"),
    "alertmanager": os.getenv("URL_ALERTMANAGER", "http://localhost:9093"),
    "loki": os.getenv("URL_LOKI", "http://localhost:3100"),
    "tempo": os.getenv("URL_TEMPO", "http://localhost:3200"),
}
SERVICIOS = ["cuentas", "transferencias"]

# Fallas: tipo -> (servicio donde se inyecta, servicio responsable esperado, parámetros)
FALLAS = {
    "latencia":    {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"ms": 1500}},
    "error":       {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"proporcion": 0.5}},
    "recursos":    {"inyectar_en": "cuentas",        "responsable": "cuentas", "parametros": {"modo": "cpu", "hilos": 4}},
    "dependencia": {"inyectar_en": "transferencias", "responsable": "cuentas", "parametros": {}},
}
UMBRAL_LATENCIA_MS = 500          # mismo umbral que las reglas de alerta
TIMEOUT_DETECCION_S = 180
TIMEOUT_LOCALIZACION_S = 120
DURACION_FALLA_S = 150            # la falla permanece activa este tiempo como máximo
ENFRIAMIENTO_S = 90               # espera hasta volver a la línea base entre corridas
