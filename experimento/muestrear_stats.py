# -*- coding: utf-8 -*-
"""Muestrea CPU y memoria de los contenedores de la aplicación con `docker stats` (para la sobrecarga, OE4)."""
import argparse
import csv
import json
import subprocess
import time

ap = argparse.ArgumentParser(); ap.add_argument("--salida", required=True); ap.add_argument("--segundos", type=int, default=720); ap.add_argument("--cada", type=int, default=5)
ap.add_argument("--contenedores", default="cuentas,transferencias")
a = ap.parse_args()
nombres = a.contenedores.split(",")
fin = time.time() + a.segundos
with open(a.salida, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["ts", "contenedor", "cpu_pct", "mem_mb"])
    while time.time() < fin:
        out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{json .}}"], capture_output=True, text=True).stdout
        ts = time.time()
        for linea in out.splitlines():
            try:
                j = json.loads(linea)
            except json.JSONDecodeError:
                continue
            nombre = j.get("Name", "")
            if any(n in nombre for n in nombres):
                cpu = float(j["CPUPerc"].rstrip("%") or 0)
                mem_txt = j["MemUsage"].split("/")[0].strip()
                mult = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "kB": 1 / 1000, "MB": 1, "GB": 1000}
                mem = next((float(mem_txt[:-len(u)]) * m for u, m in mult.items() if mem_txt.endswith(u)), 0.0)
                w.writerow([f"{ts:.0f}", nombre, cpu, f"{mem:.1f}"])
        f.flush(); time.sleep(a.cada)
