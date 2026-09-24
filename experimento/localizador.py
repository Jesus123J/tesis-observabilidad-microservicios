# -*- coding: utf-8 -*-
"""
Procedimientos deterministas de localización (t2) y diagnóstico (t3). Ninguno depende de un analista humano.

Condición A (independiente): consulta Prometheus, Loki y Tempo por separado, SIN unir por trace_id, y decide
por votación con prioridad fija métricas > logs > trazas. Representa el flujo con herramientas en silos.

Condición B (correlacionada): parte del trace_id de la evidencia, recupera la traza completa en Tempo, identifica
el span más profundo con error o mayor latencia, adjunta los logs de ese trace_id y emite el servicio responsable.

Ambas devuelven un ranking de servicios (para A@1, A@3) y un tipo de falla clasificado con las MISMAS reglas.
"""
import re
import time
from typing import Dict, List, Optional, Tuple

import requests
from config import SERVICIOS, TIMEOUT_LOCALIZACION_S, UMBRAL_LATENCIA_MS, URL

# ---------------------------------------------------------------- consultas
def prom(consulta: str, t: Optional[float] = None) -> Dict[str, float]:
    p = {"query": consulta}
    if t:
        p["time"] = t
    r = requests.get(f"{URL['prometheus']}/api/v1/query", params=p, timeout=10).json()
    out = {}
    for s in r.get("data", {}).get("result", []):
        lab = s["metric"]
        svc = lab.get("service_name") or lab.get("service") or lab.get("servicio") or lab.get("server") or "?"
        try:
            v = float(s["value"][1])
        except (ValueError, KeyError):
            continue
        if v == v:  # descarta NaN
            out[svc] = max(out.get(svc, 0.0), v)
    return out


def loki(consulta: str, desde: float, hasta: float, limite: int = 200) -> List[dict]:
    r = requests.get(f"{URL['loki']}/loki/api/v1/query_range",
                     params={"query": consulta, "start": int(desde * 1e9), "end": int(hasta * 1e9), "limit": limite, "direction": "forward"},
                     timeout=10).json()
    filas = []
    for s in r.get("data", {}).get("result", []):
        for ts, linea in s.get("values", []):
            filas.append({"ts": int(ts) / 1e9, "linea": linea, "labels": s.get("stream", {})})
    return sorted(filas, key=lambda x: x["ts"])


def tempo_buscar(traceql: str, desde: float, hasta: float, limite: int = 20) -> List[dict]:
    r = requests.get(f"{URL['tempo']}/api/search", params={"q": traceql, "start": int(desde), "end": int(hasta) + 1, "limit": limite}, timeout=10).json()
    tr = r.get("traces", [])
    return sorted(tr, key=lambda t: int(t.get("startTimeUnixNano", 0)))


def tempo_traza(trace_id: str) -> List[dict]:
    """Devuelve los spans de la traza con servicio, padre, duración, estado, atributos y profundidad."""
    r = requests.get(f"{URL['tempo']}/api/traces/{trace_id}", timeout=10)
    if r.status_code != 200:
        return []
    spans = []
    for b in r.json().get("batches", []):
        svc = "?"
        for a in b.get("resource", {}).get("attributes", []):
            if a.get("key") == "service.name":
                svc = a["value"].get("stringValue", "?")
        for ss in b.get("scopeSpans", []):
            for sp in ss.get("spans", []):
                attrs = {a["key"]: list(a.get("value", {}).values())[0] if a.get("value") else None for a in sp.get("attributes", [])}
                spans.append({
                    "id": sp.get("spanId"), "padre": sp.get("parentSpanId", ""), "servicio": svc, "nombre": sp.get("name", ""),
                    "kind": sp.get("kind", 0),
                    "inicio": int(sp.get("startTimeUnixNano", 0)), "fin": int(sp.get("endTimeUnixNano", 0)),
                    "error": (sp.get("status", {}).get("code") == 2) or (str(sp.get("status", {}).get("code")) == "STATUS_CODE_ERROR"),
                    "attrs": attrs,
                })
    por_id = {s["id"]: s for s in spans}
    for s in spans:
        d, p = 0, s["padre"]
        while p and p in por_id:
            d += 1
            p = por_id[p]["padre"]
        s["profundidad"] = d
        s["duracion_ms"] = (s["fin"] - s["inicio"]) / 1e6
    return spans


# ---------------------------------------------------------------- clasificación común (t3)
def clasificar(evidencia: dict) -> str:
    """Reglas idénticas para A y B, en orden de especificidad:
    1) recursos: CPU o memoria del servicio por encima del umbral de alerta.
    2) dependencia: fallo de CONEXIÓN (ConnectError, host inexistente, conexión rechazada); un timeout no cuenta,
       porque también lo produce un servicio saturado o lento.
    3) error: respuestas HTTP 5xx distintas de 503.
    4) latencia: duración por encima del umbral sin errores.
    evidencia: {'mensajes': [...], 'codigo': int|None, 'latencia_ms': float|None, 'cpu': float|None, 'mem': float|None, 'conexion': bool}"""
    texto = " ".join(str(m) for m in evidencia.get("mensajes", [])).lower()
    if (evidencia.get("cpu") or 0) > 80 or (evidencia.get("mem") or 0) > 350:
        return "recursos"
    if evidencia.get("conexion") or "connecterror" in texto or "inexistente" in texto or "connection refused" in texto or "name or service not known" in texto:
        return "dependencia"
    cod = evidencia.get("codigo")
    if cod and 500 <= int(cod) < 600 and int(cod) != 503:
        return "error"
    if "falla inyectada: respuesta 5" in texto or "respondio 5" in texto:
        return "error"
    if (evidencia.get("latencia_ms") or 0) > UMBRAL_LATENCIA_MS:
        return "latencia"
    if "timeout" in texto or "readtimeout" in texto:
        return "latencia"
    return "desconocido"


def _recursos(t: float) -> Tuple[Dict[str, float], Dict[str, float]]:
    return prom("banco_proceso_cpu_porcentaje", t), prom("banco_proceso_memoria_mb", t)


# ---------------------------------------------------------------- CONDICIÓN A
def procedimiento_A(t0: float, inicio: float) -> dict:
    """Silos: cada backend vota por un servicio; sin unir por trace_id. Reintenta hasta tener evidencia."""
    fin = time.time() + TIMEOUT_LOCALIZACION_S
    while True:
        ahora = time.time()
        votos: Dict[str, float] = {}
        evidencia = {"mensajes": [], "codigo": None, "latencia_ms": None, "cpu": None, "mem": None, "conexion": False}
        # 1) Métricas: servicio con mayor p95 y mayor tasa 5xx (agregado por servicio)
        p95 = prom("histogram_quantile(0.95, sum by (le, service_name) (rate(banco_http_duracion_ms_bucket[30s])))", ahora)
        err = prom('sum by (service_name) (rate(banco_http_solicitudes_total{codigo=~"5.."}[30s])) / sum by (service_name) (rate(banco_http_solicitudes_total[30s]))', ahora)
        cpu, mem = _recursos(ahora)
        cand_m = None
        if p95 and max(p95.values()) > UMBRAL_LATENCIA_MS:
            cand_m = max(p95, key=p95.get); evidencia["latencia_ms"] = p95[cand_m]
        if err and max(err.values()) > 0.05:
            cand_m = max(err, key=err.get); evidencia["codigo"] = 500
        if cpu and max(cpu.values()) > 80:
            cand_m = max(cpu, key=cpu.get); evidencia["cpu"] = cpu[cand_m]
        if mem and max(mem.values()) > 350:
            cand_m = max(mem, key=mem.get); evidencia["mem"] = mem[cand_m]
        if cand_m:
            votos[cand_m] = votos.get(cand_m, 0) + 3          # prioridad: métricas
        # 2) Logs: servicio del primer log de error posterior a t0 (sin trace_id)
        filas = loki('{service_name=~".+"} | severity_text=~"ERROR|Error|error"', t0, ahora, 50)
        if filas:
            svc_l = filas[0]["labels"].get("service_name", "?")
            votos[svc_l] = votos.get(svc_l, 0) + 2
            evidencia["mensajes"] += [f["linea"] for f in filas[:5]]
        # 3) Trazas: servicio raíz de la primera traza con error (lo que ve un buscador de trazas sin correlación)
        trazas = tempo_buscar("{ status = error }", t0, ahora, 10) or tempo_buscar("{ duration > %dms }" % UMBRAL_LATENCIA_MS, t0, ahora, 10)
        if trazas:
            svc_t = trazas[0].get("rootServiceName", "?")
            votos[svc_t] = votos.get(svc_t, 0) + 1
        if votos:
            ranking = [s for s, _ in sorted(votos.items(), key=lambda kv: -kv[1])]
            t2 = time.time()
            tipo = clasificar(evidencia)
            t3 = time.time()
            return {"ranking": ranking, "t2": t2, "t3": t3, "tipo": tipo, "evidencia": {k: v for k, v in evidencia.items() if k != "mensajes"}}
        if time.time() > fin:
            return {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}
        time.sleep(2)


# ---------------------------------------------------------------- CONDICIÓN B
def _servicio_destino(span: dict) -> Optional[str]:
    """En un span cliente con error, el responsable es el servicio destino (por URL o peer)."""
    url = str(span["attrs"].get("http.url") or span["attrs"].get("url.full") or span["attrs"].get("server.address") or "")
    for s in SERVICIOS:
        if s in url:
            return s
    return None


def procedimiento_B(t0: float, inicio: float) -> dict:
    """Correlación: trace_id -> traza completa -> span responsable -> logs del mismo trace_id."""
    fin = time.time() + TIMEOUT_LOCALIZACION_S
    while True:
        ahora = time.time()
        trace_id = None
        # Fuente del trace_id: logs de error con metadato trace_id, o búsqueda TraceQL
        filas = loki('{service_name=~".+"} | severity_text=~"ERROR|Error|error"', t0, ahora, 50)
        for f in filas:
            tid = f["labels"].get("trace_id") or f["labels"].get("traceid")
            if not tid:
                m = re.search(r"trace_id=([0-9a-f]{32})", f["linea"])
                tid = m.group(1) if m else None
            if tid and tid != "0" * 32:
                trace_id = tid; break
        if not trace_id:
            trazas = tempo_buscar("{ status = error }", t0, ahora, 10) or tempo_buscar("{ duration > %dms }" % UMBRAL_LATENCIA_MS, t0, ahora, 10)
            if trazas:
                trace_id = trazas[0]["traceID"]
        spans = tempo_traza(trace_id) if trace_id else []
        if spans:
            con_error = [s for s in spans if s["error"]]
            if con_error:
                # span más profundo con error; si es un span cliente, el responsable es el destino
                sp = sorted(con_error, key=lambda s: (-s["profundidad"], -s["duracion_ms"]))[0]
                destino = _servicio_destino(sp) if str(sp["kind"]) in ("3", "SPAN_KIND_CLIENT") else None
                responsable = destino or sp["servicio"]
                conexion = bool(destino) and not any(s["servicio"] == destino for s in spans) and "timeout" not in str(sp["attrs"]).lower()
            else:
                sp = sorted(spans, key=lambda s: (-s["duracion_ms"], -s["profundidad"]))[0]
                # con latencia, el responsable es el servicio cuyo span propio (excluyendo hijos) consume más tiempo
                propio = {}
                for s in spans:
                    hijos = sum(h["duracion_ms"] for h in spans if h["padre"] == s["id"])
                    propio[s["servicio"]] = max(propio.get(s["servicio"], 0), s["duracion_ms"] - hijos)
                responsable = max(propio, key=propio.get)
                conexion = False
            orden = sorted({s["servicio"] for s in spans} | ({responsable}), key=lambda v: (v != responsable, v))
            logs_traza = loki('{service_name=~".+"} | trace_id="%s"' % trace_id, t0 - 5, ahora, 50)
            cpu, mem = _recursos(ahora)
            evidencia = {
                "mensajes": [f["linea"] for f in logs_traza[:10]],
                "codigo": sp["attrs"].get("http.status_code") or sp["attrs"].get("http.response.status_code"),
                "latencia_ms": sp["duracion_ms"], "cpu": cpu.get(responsable), "mem": mem.get(responsable), "conexion": conexion,
            }
            t2 = time.time()
            tipo = clasificar(evidencia)
            t3 = time.time()
            return {"ranking": orden, "t2": t2, "t3": t3, "tipo": tipo, "trace_id": trace_id,
                    "evidencia": {k: v for k, v in evidencia.items() if k != "mensajes"}}
        if time.time() > fin:
            return {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "trace_id": trace_id, "evidencia": {}}
        time.sleep(2)
