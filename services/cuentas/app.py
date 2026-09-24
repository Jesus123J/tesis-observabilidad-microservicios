# -*- coding: utf-8 -*-
"""Microservicio 'cuentas': saldos y movimientos de cuentas bancarias sintéticas."""
import logging
import random
import sys
import time

sys.path.insert(0, "/app")
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from common import fallas, telemetria

SERVICIO = "cuentas"
meter = telemetria.configurar(SERVICIO)
metricas = telemetria.Metricas(meter, SERVICIO)
log = logging.getLogger(SERVICIO)
app = FastAPI(title="cuentas")

random.seed(7)
CUENTAS = {f"C{n:04d}": {"titular": f"Cliente {n}", "saldo": round(random.uniform(500, 20000), 2)} for n in range(1, 1001)}


class Monto(BaseModel):
    monto: float


class Falla(BaseModel):
    tipo: str
    parametros: dict = {}


@app.middleware("http")
async def middleware(request: Request, call_next):
    inicio = time.perf_counter()
    ruta = request.url.path
    forzado = None
    if not ruta.startswith("/falla") and ruta != "/salud":
        forzado = await fallas.aplicar_en_solicitud()
    if forzado:
        log.error("falla inyectada: respuesta %s forzada en %s", forzado, ruta)
        resp = JSONResponse({"error": "falla interna simulada"}, status_code=forzado)
    else:
        resp = await call_next(request)
    metricas.registrar(ruta.split("/")[1] if "/" in ruta else ruta, resp.status_code, time.perf_counter() - inicio)
    return resp


@app.get("/salud")
def salud():
    return {"servicio": SERVICIO, "estado": "ok", "falla": fallas.ESTADO["tipo"]}


@app.get("/cuentas/{id_cuenta}")
def obtener(id_cuenta: str):
    c = CUENTAS.get(id_cuenta)
    if not c:
        log.error("cuenta no encontrada id=%s", id_cuenta)
        raise HTTPException(404, "cuenta no encontrada")
    log.info("consulta de saldo id=%s", id_cuenta)
    return {"id": id_cuenta, **c}


@app.post("/cuentas/{id_cuenta}/debitar")
def debitar(id_cuenta: str, m: Monto):
    c = CUENTAS.get(id_cuenta)
    if not c:
        raise HTTPException(404, "cuenta no encontrada")
    if c["saldo"] < m.monto:
        log.error("saldo insuficiente id=%s saldo=%.2f monto=%.2f", id_cuenta, c["saldo"], m.monto)
        raise HTTPException(409, "saldo insuficiente")
    c["saldo"] = round(c["saldo"] - m.monto, 2)
    log.info("debito id=%s monto=%.2f", id_cuenta, m.monto)
    return {"id": id_cuenta, "saldo": c["saldo"]}


@app.post("/cuentas/{id_cuenta}/acreditar")
def acreditar(id_cuenta: str, m: Monto):
    c = CUENTAS.get(id_cuenta)
    if not c:
        raise HTTPException(404, "cuenta no encontrada")
    c["saldo"] = round(c["saldo"] + m.monto, 2)
    log.info("credito id=%s monto=%.2f", id_cuenta, m.monto)
    return {"id": id_cuenta, "saldo": c["saldo"]}


@app.post("/falla")
def activar_falla(f: Falla):
    fallas.activar(f.tipo, f.parametros)
    return fallas.ESTADO


@app.get("/falla")
def estado_falla():
    return fallas.ESTADO


@app.delete("/falla")
def limpiar_falla():
    fallas.limpiar()
    return fallas.ESTADO


# Se instrumenta al final para que el middleware de OpenTelemetry quede por fuera del middleware de fallas
# y los logs emitidos allí lleven trace_id.
telemetria.instrumentar_app(app)
