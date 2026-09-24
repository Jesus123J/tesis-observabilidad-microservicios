# -*- coding: utf-8 -*-
"""
Ejecuta el plan: por cada corrida inyecta la falla (t0), espera la detección de A y de B (t1), lanza los dos
procedimientos de localización sobre la MISMA telemetría (diseño pareado) y registra t2, t3, ranking y tipo.
Uso:  python3 corrida.py --plan resultados/plan.csv --salida resultados/resultados.csv [--desde 1] [--hasta 8]
Requiere la pila levantada y la carga de fondo corriendo (scripts/carga.sh).
"""
import argparse
import csv
import json
import os
import threading
import time

import deteccion
import inyector
import localizador
from config import DURACION_FALLA_S, ENFRIAMIENTO_S, FALLAS, TIMEOUT_DETECCION_S

COLUMNAS = ["corrida", "tipo_falla", "repeticion", "responsable", "t0", "t1_A", "t1_B", "alerta_A", "alerta_B",
            "t2_A", "t2_B", "t3_A", "t3_B", "ranking_A", "ranking_B", "tipo_A", "tipo_B", "acierto_A", "acierto_B",
            "acierto_tipo_A", "acierto_tipo_B", "trace_id_B", "evidencia_A", "evidencia_B"]


def ejecutar(fila: dict) -> dict:
    tipo, responsable = fila["tipo_falla"], fila["responsable"]
    inyector.limpiar()
    if not deteccion.sin_alertas_activas(ENFRIAMIENTO_S + 120):
        print("  aviso: quedaban alertas activas al iniciar la corrida")
    time.sleep(ENFRIAMIENTO_S)
    t0 = inyector.activar(tipo)
    print(f"  t0={t0:.1f} falla={tipo} en {FALLAS[tipo]['inyectar_en']}")
    res = {"A": None, "B": None}

    def rama(cond):
        det = deteccion.esperar_deteccion(cond, t0, TIMEOUT_DETECCION_S)
        res[cond] = {"det": det, "loc": {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}}
        t1 = det[0] if det else None
        try:
            loc = (localizador.procedimiento_A if cond == "A" else localizador.procedimiento_B)(t0, t1 or time.time())
        except Exception as e:                      # se registra el fallo del procedimiento sin perder la detección
            loc = {"ranking": [], "t2": None, "t3": None, "tipo": "error_procedimiento", "evidencia": {"excepcion": repr(e)}}
        res[cond]["loc"] = loc

    hilos = [threading.Thread(target=rama, args=(c,)) for c in ("A", "B")]
    for h in hilos: h.start()
    for h in hilos: h.join(timeout=DURACION_FALLA_S + TIMEOUT_DETECCION_S)
    inyector.limpiar()

    salida = {"corrida": fila["corrida"], "tipo_falla": tipo, "repeticion": fila["repeticion"], "responsable": responsable, "t0": t0}
    for c in ("A", "B"):
        r = res[c] or {"det": None, "loc": {"ranking": [], "t2": None, "t3": None, "tipo": "sin_evidencia", "evidencia": {}}}
        det, loc = r["det"], r["loc"]
        salida[f"t1_{c}"] = det[0] if det else ""
        salida[f"alerta_{c}"] = det[1] if det else ""
        salida[f"t2_{c}"] = loc["t2"] or ""
        salida[f"t3_{c}"] = loc["t3"] or ""
        salida[f"ranking_{c}"] = "|".join(loc["ranking"])
        salida[f"tipo_{c}"] = loc["tipo"]
        salida[f"acierto_{c}"] = int(bool(loc["ranking"]) and loc["ranking"][0] == responsable)
        salida[f"acierto_tipo_{c}"] = int(loc["tipo"] == tipo)
        salida[f"evidencia_{c}"] = json.dumps(loc.get("evidencia", {}), ensure_ascii=False)
    salida["trace_id_B"] = (res["B"] or {}).get("loc", {}).get("trace_id", "") or ""
    return salida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="resultados/plan.csv")
    ap.add_argument("--salida", default="resultados/resultados.csv")
    ap.add_argument("--desde", type=int, default=1)
    ap.add_argument("--hasta", type=int, default=10 ** 6)
    a = ap.parse_args()
    plan = [f for f in csv.DictReader(open(a.plan)) if a.desde <= int(f["corrida"]) <= a.hasta]
    nuevo = not os.path.exists(a.salida)
    with open(a.salida, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        for fila in plan:
            print(f"corrida {fila['corrida']}/{len(plan)} [{fila['tipo_falla']}]")
            r = ejecutar(fila)
            w.writerow(r); f.flush()
            td = lambda c: (float(r[f"t1_{c}"]) - r["t0"]) if r[f"t1_{c}"] != "" else None
            print(f"  TD_A={td('A')} TD_B={td('B')} rankA={r['ranking_A']} rankB={r['ranking_B']} tipoA={r['tipo_A']} tipoB={r['tipo_B']}")
    inyector.limpiar()


if __name__ == "__main__":
    main()
