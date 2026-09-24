# -*- coding: utf-8 -*-
"""Microservicio 'transferencias': orquesta una transferencia consultando y actualizando 'cuentas'."""
import logging
import os
import sys
import time

sys.path.insert(0, "/app")
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from common import fallas, telemetria

SERVICIO = "transferencias"
meter = telemetria.configurar(SERVICIO)
metricas = telemetria.Metricas(meter, SERVICIO)
log = logging.getLogger(SERVICIO)
app = FastAPI(title="transferencias")

CUENTAS_URL = os.getenv("CUENTAS_URL", "http://cuentas:8000")
CUENTAS_URL_ROTA = "http://cuentas-inexistente:9"   # destino inalcanzable para la falla 'dependencia'


class Transferencia(BaseModel):
    origen: str
    destino: str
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


def base_cuentas() -> str:
    return CUENTAS_URL_ROTA if fallas.dependencia_rota() else CUENTAS_URL


@app.get("/salud")
def salud():
    return {"servicio": SERVICIO, "estado": "ok", "falla": fallas.ESTADO["tipo"]}


@app.post("/transferencias")
async def transferir(t: Transferencia):
    base = base_cuentas()
    async with httpx.AsyncClient(timeout=3.0) as cli:
        try:
            r = await cli.get(f"{base}/cuentas/{t.origen}")
            if r.status_code >= 500:
                log.error("cuentas respondio %s al consultar %s", r.status_code, t.origen)
                raise HTTPException(502, "error en servicio cuentas")
            if r.status_code == 404:
                raise HTTPException(404, "cuenta origen no existe")
            if r.json()["saldo"] < t.monto:
                log.error("transferencia rechazada por saldo origen=%s monto=%.2f", t.origen, t.monto)
                raise HTTPException(409, "saldo insuficiente")
            d = await cli.post(f"{base}/cuentas/{t.origen}/debitar", json={"monto": t.monto})
            if d.status_code != 200:
                log.error("debito fallo codigo=%s origen=%s", d.status_code, t.origen)
                raise HTTPException(502, "no se pudo debitar")
            a = await cli.post(f"{base}/cuentas/{t.destino}/acreditar", json={"monto": t.monto})
            if a.status_code != 200:
                log.error("credito fallo codigo=%s destino=%s; se revierte el debito", a.status_code, t.destino)
                await cli.post(f"{base}/cuentas/{t.origen}/acreditar", json={"monto": t.monto})
                raise HTTPException(502, "no se pudo acreditar")
        except httpx.HTTPError as e:
            log.error("error de conexion con cuentas (%s): %s", base, e.__class__.__name__)
            raise HTTPException(503, "servicio cuentas no disponible")
    log.info("transferencia ok origen=%s destino=%s monto=%.2f", t.origen, t.destino, t.monto)
    return {"estado": "ok", "origen": t.origen, "destino": t.destino, "monto": t.monto}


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
