"""
eval_stats.py — statystyka ewaluacji modeli (CHAT-T-197, ADR-142 noty 1 i 2).

Jednostka analizy = ROZMOWA (werdykt Karola jest jeden na rozmowę, UNIQUE(conversation_id)).
Wszystkie przedziały bootstrapowe losują ROZMOWY ze zwracaniem (klaster = rozmowa),
z jawnym ziarnem. Margines niegorszości: -3 pkt proc. (Q240b).
"""
from __future__ import annotations

import math
import random

MARGIN = -0.03


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (centre - half, centre + half)


def confusion(pairs: list[tuple[int, int]]) -> dict:
    """pairs = (prawda, sędzia), 1 = poprawna/ok, 0 = problem."""
    tp = sum(1 for t, j in pairs if t == 1 and j == 1)
    tn = sum(1 for t, j in pairs if t == 0 and j == 0)
    fp = sum(1 for t, j in pairs if t == 0 and j == 1)  # Karol: problem, sędzia: ok
    fn = sum(1 for t, j in pairs if t == 1 and j == 0)  # Karol: ok, sędzia: problem
    return {"ok_ok": tp, "problem_problem": tn, "problem_ocenione_ok": fp, "ok_ocenione_problem": fn, "n": len(pairs)}


def cohen_kappa(pairs: list[tuple[int, int]]) -> float:
    n = len(pairs)
    if n == 0:
        return float("nan")
    po = sum(1 for t, j in pairs if t == j) / n
    pt = sum(t for t, _ in pairs) / n
    pj = sum(j for _, j in pairs) / n
    pe = pt * pj + (1 - pt) * (1 - pj)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def bootstrap(stat, units: list, B: int, seed: int) -> tuple[float, float]:
    """Percentylowy 95% CI statystyki stat(lista jednostek) z losowaniem jednostek ze zwracaniem."""
    rng = random.Random(seed)
    n = len(units)
    vals = []
    for _ in range(B):
        draw = [units[rng.randrange(n)] for _ in range(n)]
        v = stat(draw)
        if not (isinstance(v, float) and math.isnan(v)):
            vals.append(v)
    vals.sort()
    if not vals:
        return (float("nan"), float("nan"))
    return (vals[int(0.025 * (len(vals) - 1))], vals[int(0.975 * (len(vals) - 1))])


def paired_difference(baseline: dict, candidate: dict, B: int = 10000, seed: int = 197) -> dict:
    """baseline/candidate: {conversation_id: 0|1}. Różnica kandydat - linia bazowa, sparowana po rozmowie."""
    common = sorted(set(baseline) & set(candidate))
    pairs = [(baseline[c], candidate[c]) for c in common]
    n = len(pairs)
    diff = (sum(c for _, c in pairs) - sum(b for b, _ in pairs)) / n if n else float("nan")
    lo, hi = bootstrap(lambda d: (sum(c for _, c in d) - sum(b for b, _ in d)) / len(d), pairs, B, seed)
    return {
        "n": n,
        "baseline_rate": sum(b for b, _ in pairs) / n if n else float("nan"),
        "candidate_rate": sum(c for _, c in pairs) / n if n else float("nan"),
        "diff": diff, "ci95": (lo, hi),
        "discordant": sum(1 for b, c in pairs if b != c),
        "verdict": classify(lo, hi),
        "missing_in_candidate": sorted(set(baseline) - set(candidate)),
        "missing_in_baseline": sorted(set(candidate) - set(baseline)),
        "B": B, "seed": seed,
    }


def classify(lo: float, hi: float, margin: float = MARGIN) -> str:
    """ADR-142 nota 2: trzy wyniki."""
    if lo > margin:
        return "niegorszy"
    if hi < margin:
        return "gorszy"
    return "nierozstrzygajacy"


def expected_halfwidth(discordance: float, n: int) -> float:
    """
    Oczekiwana połowa szerokości 95% CI różnicy sparowanej, gdy kandydat zmienia werdykty
    rozmów tak często jak drugi przebieg linii bazowej (d = odsetek rozmów niezgodnych).
    Var(różnicy na rozmowę) ≈ d - delta², przy delta ≈ 0: d. Połowa szerokości ≈ 1,96·sqrt(d/n).
    """
    return 1.959964 * math.sqrt(discordance / n) if n else float("nan")


def selftest() -> list[str]:
    f = []
    if abs(cohen_kappa([(1, 1), (0, 0), (1, 1), (0, 0)]) - 1.0) > 1e-9:
        f.append("kappa idealna != 1")
    if abs(cohen_kappa([(1, 0), (0, 1), (1, 0), (0, 1)]) + 1.0) > 1e-9:
        f.append("kappa odwrotna != -1")
    lo, hi = wilson_ci(50, 100)
    if not (0.40 < lo < 0.41 and 0.59 < hi < 0.60):
        f.append(f"wilson 50/100: {lo},{hi}")
    same = {i: i % 2 for i in range(200)}
    r = paired_difference(same, dict(same), B=2000, seed=1)
    if r["diff"] != 0 or r["ci95"] != (0.0, 0.0) or r["verdict"] != "niegorszy":
        f.append(f"identyczne przebiegi: {r['diff']} {r['ci95']} {r['verdict']}")
    worse = {i: 0 for i in range(200)}
    r2 = paired_difference({i: 1 for i in range(200)}, worse, B=2000, seed=1)
    if r2["verdict"] != "gorszy":
        f.append(f"kandydat zawsze gorszy: {r2['verdict']}")
    if classify(-0.05, 0.01) != "nierozstrzygajacy":
        f.append("klasyfikacja przedziału obejmującego -3")
    if abs(expected_halfwidth(0.15, 214) - 0.0519) > 0.0005:
        f.append(f"halfwidth: {expected_halfwidth(0.15, 214)}")
    return f
