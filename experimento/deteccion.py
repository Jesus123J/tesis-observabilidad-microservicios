# -*- coding: utf-8 -*-
"""t1 = instante en que Alertmanager registra la primera alerta activa de la condición (A o B) posterior a t0."""
import time
import re
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

import requests
from config import URL


def _epoch(rfc3339: str) -> float:
    """Convierte el startsAt de Alertmanager (RFC 3339, con 'Z' y hasta 9 decimales) a época Unix. Python 3.9 no lo hace solo."""
    m = re.match(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|[+-]\d{2}:\d{2})$", rfc3339.strip())
    if not m:
        raise ValueError("fecha no reconocida: " + rfc3339)
    base, frac, tz = m.groups()
    dt = datetime.strptime(base, "%Y-%m-%dT%H:%M:%S").replace(microsecond=int((frac or "0")[:6].ljust(6, "0")))
    desfase = 0 if tz == "Z" else (1 if tz[0] == "+" else -1) * (int(tz[1:3]) * 3600 + int(tz[4:6]) * 60)
    return (dt - timedelta(seconds=desfase)).replace(tzinfo=timezone.utc).timestamp()


def alertas_activas():
    r = requests.get(f"{URL['alertmanager']}/api/v2/alerts", params={"active": "true", "silenced": "false"}, timeout=5)
    r.raise_for_status()
    return r.json()


def primera_alerta(condicion: str, t0: float) -> Optional[Tuple[float, str, str]]:
    """Devuelve (t1, nombre_alerta, tipo_sugerido) de la alerta más temprana con startsAt >= t0 - 1 s."""
    mejor = None
    for a in alertas_activas():
        lab = a.get("labels", {})
        if lab.get("condicion") != condicion:
            continue
        t1 = _epoch(a["startsAt"])
        if t1 < t0 - 1:
            continue
        if mejor is None or t1 < mejor[0]:
            mejor = (t1, lab.get("alertname", ""), lab.get("tipo_sugerido", ""))
    return mejor


def esperar_deteccion(condicion: str, t0: float, timeout: float):
    fin = time.time() + timeout
    while time.time() < fin:
        res = primera_alerta(condicion, t0)
        if res:
            return res
        time.sleep(1)
    return None


def sin_alertas_activas(timeout: float = 120) -> bool:
    fin = time.time() + timeout
    while time.time() < fin:
        if not alertas_activas():
            return True
        time.sleep(3)
    return False
