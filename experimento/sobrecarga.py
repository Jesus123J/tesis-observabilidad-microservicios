# -*- coding: utf-8 -*-
"""
Compara C0 (sin OpenTelemetry) y C1 (con OpenTelemetry) bajo la misma carga de k6: Δ CPU, Δ memoria, Δ latencia p95,
Δ throughput, con Welch o Mann-Whitney, IC 95 % bootstrap y contraste de no inferioridad frente al umbral de H4.
Uso: python3 sobrecarga.py --carpeta resultados/sobrecarga
"""
import argparse
import glob
import json
import os
import re

import numpy as np
import pandas as pd
from scipy import stats

UMBRAL = {"cpu_pct": 10, "mem_mb": 10, "p95_ms": 10, "throughput_rps": -5}   # % (H4)


def leer(carpeta, conf):
    filas = []
    for k6 in sorted(glob.glob(os.path.join(carpeta, f"k6_{conf}_*.json"))):
        n = re.search(r"_(\d+)\.json$", k6).group(1); j = json.load(open(k6))["metrics"]
        p95 = j["http_req_duration"]["values"].get("p(95)") or j["http_req_duration"].get("p(95)")
        rps = j["http_reqs"]["values"].get("rate") if "values" in j["http_reqs"] else j["http_reqs"].get("rate")
        st = os.path.join(carpeta, f"stats_{conf}_{n}.csv")
        cpu = mem = np.nan
        if os.path.exists(st):
            s = pd.read_csv(st); s = s[s["ts"] > s["ts"].min() + 120]          # descarta calentamiento
            cpu, mem = s["cpu_pct"].mean(), s["mem_mb"].mean()
        filas.append({"conf": conf, "corrida": int(n), "p95_ms": p95, "throughput_rps": rps, "cpu_pct": cpu, "mem_mb": mem})
    return pd.DataFrame(filas)


def ic_delta(a, b, n=5000):
    rng = np.random.default_rng(2026); v = []
    for _ in range(n):
        x = rng.choice(a, len(a)); y = rng.choice(b, len(b)); v.append(100 * (y.mean() - x.mean()) / x.mean())
    return np.percentile(v, 2.5), np.percentile(v, 97.5)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--carpeta", default="resultados/sobrecarga"); a = ap.parse_args()
    c0, c1 = leer(a.carpeta, "C0"), leer(a.carpeta, "C1")
    print(f"corridas C0={len(c0)} C1={len(c1)}")
    print("| Indicador | media C0 | media C1 | Δ % [IC 95 %] | prueba | p | umbral H4 | no inferioridad |\n|---|---|---|---|---|---|---|---|")
    for ind in ["cpu_pct", "mem_mb", "p95_ms", "throughput_rps"]:
        x, y = c0[ind].dropna().values, c1[ind].dropna().values
        if len(x) < 2 or len(y) < 2:
            print(f"| {ind} | insuficiente |"); continue
        normal = stats.shapiro(x).pvalue > 0.05 and stats.shapiro(y).pvalue > 0.05 if len(x) >= 3 and len(y) >= 3 else False
        if normal:
            p = stats.ttest_ind(x, y, equal_var=False).pvalue; prueba = "Welch"
        else:
            p = stats.mannwhitneyu(x, y).pvalue; prueba = "Mann-Whitney"
        d = 100 * (y.mean() - x.mean()) / x.mean(); lo, hi = ic_delta(x, y)
        u = UMBRAL[ind]
        ok = (hi <= u) if ind != "throughput_rps" else (lo >= u)
        print(f"| {ind} | {x.mean():.2f} | {y.mean():.2f} | {d:+.1f} [{lo:+.1f}, {hi:+.1f}] | {prueba} | {p:.4f} | {u:+d} % | {'sí' if ok else 'no'} |")


if __name__ == "__main__":
    main()
