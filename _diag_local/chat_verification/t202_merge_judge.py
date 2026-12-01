#!/usr/bin/env python3
"""
t202_merge_judge.py — scalenie ocen sędziego z równoległych procesów (CHAT-T-202, KROK 3). Bez API.

eval_score.py judge jest sekwencyjny (~75 s na rozmowę z gpt-5.5), więc ocenę dzielimy na
rozłączne partie (--conv-ids) i osobny przebieg powtórek (te same rozmowy, które wylosowałby
eval_score.py: random.Random(seed).sample(sorted(ids), round(n * 0.1))). Powtórki dostają
repeat = 1, reszta zostaje jak jest. Duplikat (rozmowa, repeat) albo brak rozmowy = błąd głośny.

Uzycie: python3.14 t202_merge_judge.py --sample S --out OUT --main A.jsonl [B.jsonl ...] --repeat R.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys


def records(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--main", nargs="+", required=True)
    ap.add_argument("--repeat")
    args = ap.parse_args()
    ids = {c["conversation_id"] for c in json.load(open(args.sample, encoding="utf-8"))["conversations"]}

    headers, merged, seen = [], [], set()
    sources = [(p, 0) for p in args.main] + ([(args.repeat, 1)] if args.repeat else [])
    for path, rep in sources:
        for r in records(path):
            if r.get("type") == "judge_header":
                headers.append({"file": path.rsplit("/", 1)[-1], **r})
                continue
            if r.get("type") != "judgement":
                continue
            r["repeat"] = rep
            key = (r["conversation_id"], rep)
            if key in seen:
                raise SystemExit(f"duplikat oceny {key} w {path}")
            seen.add(key)
            merged.append(r)
    missing = sorted(ids - {c for c, rep in seen if rep == 0})
    if missing:
        raise SystemExit(f"brak oceny rozmów: {missing}")
    judges = {json.dumps(h["judge"], sort_keys=True) for h in headers}
    if len(judges) != 1:
        raise SystemExit(f"różne konfiguracje sędziego w plikach: {judges}")
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"type": "judge_header", "merged_from": headers, "judge": headers[0]["judge"],
                             "repeat_ids": sorted(c for c, rep in seen if rep == 1)}, ensure_ascii=False) + "\n")
        for r in sorted(merged, key=lambda r: (r["repeat"], r["conversation_id"])):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    errors = [r["conversation_id"] for r in merged if r.get("error")]
    print(json.dumps({"judgements": len(merged), "repeat": sum(1 for _, rep in seen if rep == 1),
                      "errors": errors, "cost_usd": round(sum(r.get("cost_usd", 0) for r in merged), 4)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
