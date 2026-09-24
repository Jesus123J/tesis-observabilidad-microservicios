# -*- coding: utf-8 -*-
"""
Inyección controlada de fallas dentro del microservicio (cuatro tipos definidos en la tesis, sección 1.2.3):
  latencia     -> retardo artificial en cada solicitud (ms)
  error        -> proporción de respuestas HTTP 500
  recursos     -> agotamiento de CPU (hilos ocupados) o de memoria (MB retenidos)
  dependencia  -> sólo en 'transferencias': el servicio 'cuentas' deja de ser alcanzable
El estado se controla por HTTP (POST/GET/DELETE /falla) desde experimento/inyector.py.
"""
import asyncio
import logging
import random
import threading
import time
from typing import Any, Dict

log = logging.getLogger("fallas")

ESTADO: Dict[str, Any] = {"tipo": None, "parametros": {}, "desde": None}
_hilos = []
_memoria = []
_detener = threading.Event()


def _quemar_cpu():
    while not _detener.is_set():
        x = 0
        for i in range(20000):
            x += i * i


def activar(tipo: str, parametros: Dict[str, Any]):
    limpiar()
    ESTADO.update({"tipo": tipo, "parametros": parametros, "desde": time.time()})
    if tipo == "recursos":
        if parametros.get("modo", "cpu") == "cpu":
            _detener.clear()
            for _ in range(int(parametros.get("hilos", 4))):
                t = threading.Thread(target=_quemar_cpu, daemon=True)
                t.start()
                _hilos.append(t)
        else:
            mb = int(parametros.get("mb", 300))
            _memoria.append(bytearray(mb * 1024 * 1024))
    log.warning("falla activada tipo=%s parametros=%s", tipo, parametros)


def limpiar():
    _detener.set()
    _hilos.clear()
    _memoria.clear()
    ESTADO.update({"tipo": None, "parametros": {}, "desde": None})


async def aplicar_en_solicitud():
    """Se invoca desde el middleware de cada servicio. Devuelve un código HTTP a forzar o None."""
    tipo = ESTADO["tipo"]
    p = ESTADO["parametros"]
    if tipo == "latencia":
        await asyncio.sleep(int(p.get("ms", 1500)) / 1000.0)
    elif tipo == "error":
        if random.random() < float(p.get("proporcion", 0.5)):
            return 500
    return None


def dependencia_rota() -> bool:
    return ESTADO["tipo"] == "dependencia"
