# -*- coding: utf-8 -*-
"""Genera el plan de corridas: tipos de falla × repeticiones en orden aleatorio con semilla documentada (plan.csv)."""
import argparse
import csv
import random

from config import FALLAS

ap = argparse.ArgumentParser()
ap.add_argument("--repeticiones", type=int, default=15, help="mínimo 15 por celda, objetivo 30 (tesis, 1.2.3)")
ap.add_argument("--semilla", type=int, default=2026)
ap.add_argument("--salida", default="resultados/plan.csv")
a = ap.parse_args()

corridas = [(tipo, i + 1) for tipo in FALLAS for i in range(a.repeticiones)]
random.Random(a.semilla).shuffle(corridas)
with open(a.salida, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["corrida", "tipo_falla", "repeticion", "inyectar_en", "responsable"])
    for n, (tipo, rep) in enumerate(corridas, 1):
        w.writerow([n, tipo, rep, FALLAS[tipo]["inyectar_en"], FALLAS[tipo]["responsable"]])
print(f"plan de {len(corridas)} corridas escrito en {a.salida} (semilla {a.semilla})")
