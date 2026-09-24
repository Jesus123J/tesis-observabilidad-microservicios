# -*- coding: utf-8 -*-
"""
Pruebas unitarias e integración ligera de los microservicios (sin OpenTelemetry, sin Docker).
Ejecutar desde la carpeta services/:   OTEL_ENABLED=0 python3 -m pytest -q tests
"""
import os
import sys

os.environ["OTEL_ENABLED"] = "0"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import importlib.util

from fastapi.testclient import TestClient


def cargar(nombre):
    ruta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), nombre, "app.py")
    spec = importlib.util.spec_from_file_location(f"app_{nombre}", ruta)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


cuentas = cargar("cuentas")
cli = TestClient(cuentas.app)


def test_salud():
    r = cli.get("/salud"); assert r.status_code == 200 and r.json()["estado"] == "ok"


def test_consulta_y_movimientos():
    saldo = cli.get("/cuentas/C0001").json()["saldo"]
    assert cli.post("/cuentas/C0001/debitar", json={"monto": 10}).json()["saldo"] == round(saldo - 10, 2)
    assert cli.post("/cuentas/C0001/acreditar", json={"monto": 10}).json()["saldo"] == round(saldo, 2)


def test_saldo_insuficiente_y_cuenta_inexistente():
    assert cli.post("/cuentas/C0001/debitar", json={"monto": 10 ** 9}).status_code == 409
    assert cli.get("/cuentas/NOEXISTE").status_code == 404


def test_falla_error_fuerza_500_y_se_limpia():
    cli.post("/falla", json={"tipo": "error", "parametros": {"proporcion": 1.0}})
    assert cli.get("/cuentas/C0002").status_code == 500
    cli.delete("/falla")
    assert cli.get("/cuentas/C0002").status_code == 200


def test_falla_latencia_retrasa():
    import time
    cli.post("/falla", json={"tipo": "latencia", "parametros": {"ms": 300}})
    t = time.perf_counter(); cli.get("/cuentas/C0003"); dt = time.perf_counter() - t
    cli.delete("/falla")
    assert dt >= 0.3


def test_transferencias_dependencia_caida():
    """Con la dependencia rota, transferencias debe responder 503 y registrar el error de conexión."""
    trans = cargar("transferencias")
    c = TestClient(trans.app)
    c.post("/falla", json={"tipo": "dependencia", "parametros": {}})
    r = c.post("/transferencias", json={"origen": "C0001", "destino": "C0002", "monto": 5})
    c.delete("/falla")
    assert r.status_code == 503
