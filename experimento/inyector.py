# -*- coding: utf-8 -*-
"""Activa y limpia fallas en los microservicios. t0 es el instante de activación registrado aquí (un solo reloj)."""
import time
import requests
from config import FALLAS, SERVICIOS, URL


def activar(tipo: str) -> float:
    f = FALLAS[tipo]
    t0 = time.time()
    r = requests.post(f"{URL[f['inyectar_en']]}/falla", json={"tipo": tipo, "parametros": f["parametros"]}, timeout=5)
    r.raise_for_status()
    return t0


def limpiar():
    for s in SERVICIOS:
        try:
            requests.delete(f"{URL[s]}/falla", timeout=5)
        except requests.RequestException:
            pass


def estado():
    return {s: requests.get(f"{URL[s]}/falla", timeout=5).json() for s in SERVICIOS}
