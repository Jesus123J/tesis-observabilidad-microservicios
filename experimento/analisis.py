# -*- coding: utf-8 -*-
"""
Calcula los indicadores de la Tabla 1 (TD, TL, TTD, PL, A@k) por condición y contrasta H1–H3 con el plan
estadístico de la tesis: Shapiro-Wilk, t pareada o Wilcoxon, d de Cohen / δ de Cliff, reducción relativa con IC 95 %
bootstrap, McNemar para la precisión y análisis estratificado por tipo de falla con corrección de Holm.
Uso: python3 analisis.py --entrada resultados/resultados.csv --salida resultados/informe_analisis.md
"""
import argparse
import math

import numpy as np
import pandas as pd
from scipy import stats


def cliff_delta(x, y):
    x, y = np.asarray(x), np.asarray(y)
    mayor = sum((xi > y).sum() for xi in x); menor = sum((xi < y).sum() for xi in x)
    return (mayor - menor) / (len(x) * len(y))


def bootstrap_reduccion(a, b, n=5000, semilla=2026):
    """Reducción relativa media (A→B) en % con IC 95 % por bootstrap pareado."""
    rng = np.random.default_rng(semilla); a, b = np.asarray(a), np.asarray(b); idx = np.arange(len(a)); vals = []
    for _ in range(n):
        s = rng.choice(idx, len(idx), replace=True)
        if a[s].mean() > 0:
            vals.append(100 * (a[s].mean() - b[s].mean()) / a[s].mean())
    return (100 * (a.mean() - b.mean()) / a.mean(), np.percentile(vals, 2.5), np.percentile(vals, 97.5))


def contraste_pareado(a, b):
    d = np.asarray(a) - np.asarray(b)
    if len(d) < 3:
        return {"n": len(d), "prueba": "insuficiente", "p": float("nan")}
    normal = stats.shapiro(d).pvalue > 0.05 if len(d) <= 5000 else True
    if normal:
        t = stats.ttest_rel(a, b, alternative="greater"); prueba, p = "t pareada (unilateral)", t.pvalue
        efecto = d.mean() / d.std(ddof=1) if d.std(ddof=1) > 0 else float("nan"); nombre = "d_z de Cohen"
    else:
        wz = stats.wilcoxon(a, b, alternative="greater", zero_method="wilcox"); prueba, p = "Wilcoxon (unilateral)", wz.pvalue
        efecto = cliff_delta(a, b); nombre = "δ de Cliff"
    return {"n": len(d), "prueba": prueba, "p": p, "normal": normal, "efecto": efecto, "nombre_efecto": nombre}


def mcnemar(a, b):
    """a, b: vectores 0/1 pareados (acierto A, acierto B). Prueba exacta binomial sobre discordantes."""
    a, b = np.asarray(a), np.asarray(b); n01 = int(((a == 0) & (b == 1)).sum()); n10 = int(((a == 1) & (b == 0)).sum())
    if n01 + n10 == 0:
        return {"n01": n01, "n10": n10, "p": 1.0}
    return {"n01": n01, "n10": n10, "p": stats.binomtest(min(n01, n10), n01 + n10, 0.5).pvalue}


def a_at_k(rankings, responsable, k):
    ok = 0; n = 0
    for r, resp in zip(rankings, responsable):
        n += 1; ok += int(resp in [x for x in str(r).split("|") if x][:k])
    return 100 * ok / n if n else float("nan")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--entrada", default="resultados/resultados.csv"); ap.add_argument("--salida", default="resultados/informe_analisis.md")
    a = ap.parse_args()
    df = pd.read_csv(a.entrada)
    for c in ["t0", "t1_A", "t1_B", "t2_A", "t2_B", "t3_A", "t3_B"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("A", "B"):
        df[f"TD_{c}"] = df[f"t1_{c}"] - df["t0"]; df[f"TL_{c}"] = df[f"t2_{c}"] - df[f"t1_{c}"]; df[f"TTD_{c}"] = df[f"t3_{c}"] - df["t0"]
    L = [f"# Informe de análisis ({len(df)} corridas, {df['tipo_falla'].nunique()} tipos de falla)\n"]
    L.append("Diseño pareado: cada corrida aporta una medición A y una B sobre la misma telemetría.\n")
    L.append("## 1. Descriptivos por condición\n\n| Indicador | Condición | n | media | mediana | DE | mín | máx |\n|---|---|---|---|---|---|---|---|")
    for ind in ["TD", "TL", "TTD"]:
        for c in ("A", "B"):
            s = df[f"{ind}_{c}"].dropna()
            L.append(f"| {ind} (s) | {c} | {len(s)} | {s.mean():.2f} | {s.median():.2f} | {s.std(ddof=1):.2f} | {s.min():.2f} | {s.max():.2f} |" if len(s) else f"| {ind} | {c} | 0 | | | | | |")
    for c in ("A", "B"):
        L.append(f"| PL (%) | {c} | {len(df)} | {100 * df[f'acierto_{c}'].mean():.1f} | | | | |")
        L.append(f"| A@1 / A@3 (%) | {c} | {len(df)} | {a_at_k(df[f'ranking_{c}'], df['responsable'], 1):.1f} / {a_at_k(df[f'ranking_{c}'], df['responsable'], 3):.1f} | | | | |")
        L.append(f"| Acierto de tipo de falla (%) | {c} | {len(df)} | {100 * df[f'acierto_tipo_{c}'].mean():.1f} | | | | |")
    L.append(f"\nDetecciones no logradas (timeout): A={int(df['TD_A'].isna().sum())}, B={int(df['TD_B'].isna().sum())}; localizaciones sin evidencia: A={int(df['t2_A'].isna().sum())}, B={int(df['t2_B'].isna().sum())}.\n")
    L.append("## 2. Contrastes de hipótesis (global)\n\n| Hipótesis | Indicador | n pares | Prueba | p | Efecto | Reducción A→B % [IC 95 %] |\n|---|---|---|---|---|---|---|")
    hip = {"H1": "TD", "H2": "TL", "H3": "TTD"}
    for h, ind in hip.items():
        par = df[[f"{ind}_A", f"{ind}_B"]].dropna()
        if len(par) >= 3:
            r = contraste_pareado(par[f"{ind}_A"], par[f"{ind}_B"]); red = bootstrap_reduccion(par[f"{ind}_A"], par[f"{ind}_B"])
            L.append(f"| {h} | {ind} | {r['n']} | {r['prueba']} | {r['p']:.4f} | {r['nombre_efecto']} = {r['efecto']:.2f} | {red[0]:.1f} [{red[1]:.1f}, {red[2]:.1f}] |")
        else:
            L.append(f"| {h} | {ind} | {len(par)} | insuficiente | | | |")
    m = mcnemar(df["acierto_A"], df["acierto_B"])
    L.append(f"| H3 | PL | {len(df)} | McNemar exacto (discordantes A→B: {m['n10']} vs B→A: {m['n01']}) | {m['p']:.4f} | Δ PL = {100 * (df['acierto_B'].mean() - df['acierto_A'].mean()):.1f} pp | |")
    L.append("\n## 3. Análisis estratificado por tipo de falla (corrección de Holm por 4 comparaciones)\n")
    for ind in ["TD", "TL", "TTD"]:
        L.append(f"\n### {ind}\n\n| Tipo de falla | n | media A | media B | Prueba | p | p (Holm) | Reducción % |\n|---|---|---|---|---|---|---|---|")
        filas = []
        for tipo, g in df.groupby("tipo_falla"):
            par = g[[f"{ind}_A", f"{ind}_B"]].dropna()
            if len(par) >= 3:
                r = contraste_pareado(par[f"{ind}_A"], par[f"{ind}_B"]); red = bootstrap_reduccion(par[f"{ind}_A"], par[f"{ind}_B"])
                filas.append([tipo, len(par), par[f"{ind}_A"].mean(), par[f"{ind}_B"].mean(), r["prueba"], r["p"], red[0]])
            else:
                filas.append([tipo, len(par), float("nan"), float("nan"), "insuficiente", float("nan"), float("nan")])
        ps = [f[5] for f in filas if not math.isnan(f[5])]
        if ps:
            orden = np.argsort(ps); ajust = [None] * len(ps); m_ = len(ps); prev = 0
            for rank, i in enumerate(orden):
                ajust[i] = min(1.0, max(prev, ps[i] * (m_ - rank))); prev = ajust[i]
            it = iter(ajust)
            for f in filas:
                f.append(next(it) if not math.isnan(f[5]) else float("nan"))
        else:
            for f in filas: f.append(float("nan"))
        for f in filas:
            L.append(f"| {f[0]} | {f[1]} | {f[2]:.2f} | {f[3]:.2f} | {f[4]} | {f[5]:.4f} | {f[7]:.4f} | {f[6]:.1f} |")
    L.append("\n## 4. Lectura\n\n- H1–H3 se aceptan si p < 0,05 en la prueba unilateral y el IC 95 % de la reducción no incluye 0.\n- Reportar siempre el tamaño del efecto y la reducción relativa: es lo que responde \"en qué medida\".\n- La resolución de scrape (5 s) es el límite inferior de TD; diferencias menores no son interpretables.\n")
    open(a.salida, "w", encoding="utf-8").write("\n".join(L)); print("\n".join(L[:14])); print(f"\n... informe completo en {a.salida}")


if __name__ == "__main__":
    main()
