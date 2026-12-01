#!/usr/bin/env python3
"""
eval_cost_estimate.py — kosztorys ewaluacji modeli (CHAT-T-197, KROK 7). TYLKO ODCZYT.

Koszt modelu: archiwalne żądania rozmów z próbki (divechat_message_usage, wiersz = jedno
wywołanie API) razy stawki z standalone/config/eval_model_prices.php. Tokeny z ery
claude-sonnet-4-6 i gpt-4.1 mnożone x1,30 (nowszy tokenizer Sonnet 5 / 5.5 / Haiku 5.5,
„approximately 30% more tokens", platform.claude.com/docs/en/about-claude/pricing).
Dwa scenariusze:
  A  archiwalny podział cache (ostrożny: w archiwum 5-minutowy cache często wygasał),
  B  ciepły cache (bieg sekwencyjny: zapis cache zamieniony na odczyt, jeden pełny zapis na bieg).
Próg Haiku 5.5: żądanie z promptem > 100 000 tokenów liczone w całości po stawce wyższej.

Koszt sędziego: rozmiar zredagowanych dossier (eval_score.py dossiers) / 3 znaki na token,
plus system prompt rubryki, plus założone wyjście (rozumowanie + 250 tokenów na turę).

Uzycie: python3.14 eval_cost_estimate.py [--judge-model gpt-5.5]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

from _conn import connect

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "_diag_local" / "eval_models"
TOKENIZER_FACTOR = {"claude-sonnet-5": 1.0, "claude-sonnet-4-6": 1.30, "gpt-4.1": 1.30}
JUDGE_PRICES = {"gpt-5.5": (5.00, 30.00), "gpt-5.4": (2.50, 15.00), "claude-opus-4-7": (5.00, 25.00)}
JUDGE_REASONING_TOKENS_PER_CONV = 1500
JUDGE_OUTPUT_TOKENS_PER_TURN = 250
STATIC_PREFIX_TOKENS = 62000  # narzędzia + stały blok systemowy (cache), mediana zapisu cache Sonnet 5


def prices() -> dict:
    """Stawki z standalone/config/eval_model_prices.php (zrzut przez php, jedno źródło prawdy)."""
    path = ROOT / "standalone" / "config" / "eval_model_prices.php"
    out = subprocess.run(["php", "-r", f"echo json_encode(require '{path}');"], capture_output=True, text=True, check=True)
    return {model: cfg["tiers"] for model, cfg in json.loads(out.stdout).items()}


def req_cost(tiers, inp, out, cr, cw):
    prompt = inp + cr + cw
    tier = next(t for t in tiers if t["max_prompt_tokens"] is None or prompt <= t["max_prompt_tokens"])
    return (inp * tier["input"] + out * tier["output"] + cr * tier["cache_read"] + cw * tier["cache_write"]) / 1e6, tier is not tiers[0]


def load_ids(name):
    data = json.loads((EVAL / name).read_text(encoding="utf-8"))
    return [int(c["conversation_id"]) for c in data["conversations"]]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge-model", default="gpt-5.5")
    args = ap.parse_args()
    P = prices()
    samples = {"main": load_ids("sample_main.json"), "continuous": load_ids("sample_continuous.json"),
               "generalization": load_ids("sample_generalization.json")}
    all_ids = sorted({i for v in samples.values() for i in v})

    conn = connect()
    cur = conn.cursor()
    cur.execute("""SELECT conversation_id, model_id, input_tokens, output_tokens, cache_read_tokens, cache_creation_tokens
                   FROM divechat_message_usage WHERE conversation_id = ANY(%s)""", (all_ids,))
    rows = cur.fetchall()
    conn.close()
    by_conv: dict[int, list] = {}
    for cid, model, i, o, cr, cw in rows:
        f = TOKENIZER_FACTOR.get(model, 1.30)
        by_conv.setdefault(cid, []).append((int(i * f), int(o * f), int(cr * f), int(cw * f)))

    report = {"usage_rows": len(rows), "conversations_with_usage": len(by_conv), "runs": {}}
    for kind, ids in samples.items():
        reqs = [r for cid in ids for r in by_conv.get(cid, [])]
        missing = [cid for cid in ids if cid not in by_conv]
        entry = {"conversations": len(ids), "requests": len(reqs), "conversations_without_usage_rows": len(missing),
                 "tokens": {k: sum(r[n] for r in reqs) for n, k in enumerate(("input", "output", "cache_read", "cache_write"))}}
        for model, tiers in P.items():
            a = [req_cost(tiers, *r) for r in reqs]
            # B: zapis cache -> odczyt (cache ciepły), plus jeden pełny zapis prefiksu na bieg
            b = [req_cost(tiers, r[0], r[1], r[2] + r[3], 0) for r in reqs]
            b_total = sum(c for c, _ in b) + STATIC_PREFIX_TOKENS * (tiers[0]["cache_write"] - tiers[0]["cache_read"]) / 1e6
            scale = 1 + len(missing) / max(1, len(ids) - len(missing))  # rozmowy bez wierszy usage: średnia
            entry[model] = {"A_archival_cache_usd": round(sum(c for c, _ in a) * scale, 2),
                            "B_warm_cache_usd": round(b_total * scale, 2),
                            "requests_over_100k": sum(1 for _, over in a if over)}
        report["runs"][kind] = entry

    # sędzia: rozmiary dossier archiwalnego (te same rozmowy, odpowiedzi kandydatów podobnej długości)
    sizes = {}
    for line in (EVAL / "dossiers_archival_main.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        sizes[r["conversation_id"]] = (len(json.dumps(r["dossier"], ensure_ascii=False, indent=1)), len(r["dossier"]["tury"]))
    sys_tokens = 4343 / 3
    pin, pout = JUDGE_PRICES[args.judge_model]

    def judge_usd(ids):
        tot = 0.0
        for cid in ids:
            chars, turns = sizes.get(cid, (sum(s for s, _ in sizes.values()) / len(sizes), 3))
            tot += (chars / 3 + sys_tokens) * pin / 1e6 + (JUDGE_REASONING_TOKENS_PER_CONV + JUDGE_OUTPUT_TOKENS_PER_TURN * turns) * pout / 1e6
        return tot

    main = samples["main"]
    data = json.loads((EVAL / "sample_main.json").read_text(encoding="utf-8"))
    calib = [int(c["conversation_id"]) for c in data["conversations"] if c["stratum"] in ("ok", "problem_do_rozwiazania")]
    report["judge"] = {"model": args.judge_model, "assumptions": {"chars_per_token": 3, "reasoning_tokens_per_conversation": JUDGE_REASONING_TOKENS_PER_CONV,
                                                                   "output_tokens_per_turn": JUDGE_OUTPUT_TOKENS_PER_TURN},
                       "full_main_sample_usd": round(judge_usd(main), 2),
                       "calibration_plus_10pct_usd": round(judge_usd(calib) * 1.10, 2),
                       "continuous_15_usd": round(judge_usd(samples["continuous"]), 2),
                       "generalization_40_usd": round(judge_usd(samples["generalization"]), 2),
                       "mutant_10plus10_usd": round(judge_usd(main[:10]) * 2, 2),
                       "calibration_conversations": len(calib)}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
