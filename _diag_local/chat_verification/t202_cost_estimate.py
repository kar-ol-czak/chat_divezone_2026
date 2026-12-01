#!/usr/bin/env python3
"""
t202_cost_estimate.py — kosztorys CHAT-T-202 (KROK 4). TYLKO ODCZYT baz, bez płatnych wywołań.

Model Haiku 5.5:
  archiwalne żądania rozmów z próbek (divechat_message_usage) razy stawki z
  standalone/config/eval_model_prices.php, tokeny epoki claude-sonnet-4-6 x1,30 (tokenizer),
  scenariusz A (archiwalny podział cache, ostrożny) i B (ciepły cache) — funkcje z
  eval_cost_estimate.py (CHAT-T-197). Effort medium: składniki wejścia i wyjścia przeskalowane
  stosunkiem zmierzonym w KROK 2 (te same 5 tur w low i medium).
  Mutant (bez narzędzi, 10 rozmów): górne oszacowanie = koszt tych rozmów w biegu normalnym.
Sędzia gpt-5.5:
  regresja liniowa koszt = a + b * liczba tur, dopasowana na ZMIERZONYCH ocenach archiwum
  (t202_judge_archival_main.jsonl), odpowiedzi kandydatów x1,10 (zapas na kontekst
  odpowiedz_w_historii i dłuższe odpowiedzi).

Uzycie: python3.14 t202_cost_estimate.py [--mutant-ids 1,2,...]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from _conn import connect
from eval_cost_estimate import STATIC_PREFIX_TOKENS, TOKENIZER_FACTOR, prices, req_cost

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "_diag_local" / "eval_models"
CANDIDATE_JUDGE_FACTOR = 1.10
LIMIT_USD = 30.0


def load(name):
    return json.loads((EVAL / name).read_text(encoding="utf-8"))["conversations"]


def turn_records(name):
    return [json.loads(x) for x in (EVAL / name).read_text(encoding="utf-8").splitlines()
            if x.strip() and json.loads(x).get("type") == "turn"]


def medium_ratios():
    low, med = turn_records("t202_krok2_haiku_low.jsonl"), turn_records("t202_krok2_haiku_medium.jsonl")
    s = lambda rs, k: sum(r["tokens"][k] for r in rs)  # noqa: E731
    return {"input": s(med, "input") / s(low, "input"), "output": s(med, "output") / s(low, "output"),
            "turns_low": len(low), "turns_medium": len(med)}


def fit_judge():
    sample = {c["conversation_id"]: c for c in load("sample_t202_main.json")}
    pts = []
    for line in (EVAL / "t202_judge_archival_main.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("type") == "judgement" and r["cost_usd"] > 0:
            pts.append((sample[r["conversation_id"]]["user_turns"], r["cost_usd"], r["repeat"]))
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    n = len(pts)
    mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    a = my - b * mx
    return {"a": a, "b": b, "n": n, "measured_total_usd": sum(ys),
            "measured_rep0_usd": sum(p[1] for p in pts if p[2] == 0)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mutant-ids", required=True)
    args = ap.parse_args()
    tiers = prices()["claude-haiku-5-5"]
    samples = {"main": load("sample_t202_main.json"), "info": load("sample_t202_info.json")}
    mutant_ids = [int(x) for x in args.mutant_ids.split(",")]
    ids = sorted({c["conversation_id"] for v in samples.values() for c in v})

    conn = connect()
    conn.autocommit = False
    cur = conn.cursor()
    cur.execute("""SELECT conversation_id, model_id, input_tokens, output_tokens, cache_read_tokens, cache_creation_tokens
                   FROM divechat_message_usage WHERE conversation_id = ANY(%s)""", (ids,))
    rows = cur.fetchall()
    conn.rollback()
    conn.close()
    by_conv: dict[int, list] = {}
    for cid, model, i, o, cr, cw in rows:
        f = TOKENIZER_FACTOR.get(model, 1.30)
        by_conv.setdefault(cid, []).append((int(i * f), int(o * f), int(cr * f), int(cw * f)))

    mr = medium_ratios()
    jf = fit_judge()

    def model_cost(conv_ids, medium=False):
        reqs = [r for cid in conv_ids for r in by_conv.get(cid, [])]
        missing = [cid for cid in conv_ids if cid not in by_conv]
        scale = 1 + len(missing) / max(1, len(conv_ids) - len(missing))
        if medium:
            reqs = [(int(r[0] * mr["input"]), int(r[1] * mr["output"]), r[2], r[3]) for r in reqs]
        a = [req_cost(tiers, *r) for r in reqs]
        b = [req_cost(tiers, r[0], r[1], r[2] + r[3], 0) for r in reqs]
        b_total = sum(c for c, _ in b) + STATIC_PREFIX_TOKENS * (tiers[0]["cache_write"] - tiers[0]["cache_read"]) / 1e6
        return {"requests": len(reqs), "conversations_without_usage": len(missing),
                "A_usd": round(sum(c for c, _ in a) * scale, 4), "B_usd": round(b_total * scale, 4),
                "requests_over_100k": sum(1 for _, o in a if o)}

    def judge_cost(convs, factor=1.0):
        return round(sum(jf["a"] + jf["b"] * c["user_turns"] for c in convs) * factor, 4)

    items = {}
    for kind, convs in samples.items():
        cids = [c["conversation_id"] for c in convs]
        items[f"haiku_low_{kind}"] = model_cost(cids)
        items[f"haiku_medium_{kind}"] = model_cost(cids, medium=True)
        items[f"judge_low_{kind}"] = {"A_usd": judge_cost(convs, CANDIDATE_JUDGE_FACTOR)}
        items[f"judge_medium_{kind}"] = {"A_usd": judge_cost(convs, CANDIDATE_JUDGE_FACTOR)}
    items["judge_archival_info"] = {"A_usd": judge_cost(samples["info"])}
    items["judge_archival_main_calibration_MEASURED"] = {"A_usd": round(jf["measured_total_usd"], 4)}
    mut = [c for c in samples["main"] if c["conversation_id"] in mutant_ids]
    items["haiku_mutant_no_tools_10"] = model_cost(mutant_ids)
    items["judge_mutant_10"] = {"A_usd": judge_cost(mut, CANDIDATE_JUDGE_FACTOR)}

    total_a = sum(v["A_usd"] for v in items.values())
    remaining_a = total_a - items["judge_archival_main_calibration_MEASURED"]["A_usd"]
    main_only = [k for k in items if k.endswith("_main") or "mutant" in k or "calibration" in k]
    report = {
        "medium_ratios_from_krok2": mr, "judge_fit": jf, "candidate_judge_factor": CANDIDATE_JUDGE_FACTOR,
        "items": items, "total_A_usd": round(total_a, 2), "remaining_after_calibration_A_usd": round(remaining_a, 2),
        "limit_usd": LIMIT_USD, "over_limit": total_a > LIMIT_USD,
        "variant_main_only_A_usd": round(sum(items[k]["A_usd"] for k in main_only), 2),
        "variant_main_only_items": main_only,
        "max_usd_per_run_x1_25": {k: round(v["A_usd"] * 1.25, 2) for k, v in items.items()},
    }
    print(json.dumps(report, ensure_ascii=False, indent=1))
    (EVAL / "t202_cost_estimate.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
