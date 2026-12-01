#!/usr/bin/env python3
"""
eval_build_sample.py — próbki do ewaluacji modeli czatu (CHAT-T-197, KROK 5). TYLKO ODCZYT.

Buduje trzy pliki w _diag_local/eval_models/ (katalog w .gitignore, pliki zawierają rozmowy):
  sample_main.json            próbka główna: WSZYSTKIE rozmowy z werdyktem Karola
                              ok / problem_rozwiazany / problem_do_rozwiazania, warstwa = werdykt
  sample_continuous.json      15 najdłuższych (liczba tur klienta) z próbki głównej (Q242a)
  sample_generalization.json  40 losowych rozmów bez recenzji z ostatnich 30 dni ruchu
                              (ziarno w pliku), ocenia je tylko sędzia i kontrole deterministyczne

Odrzucenia (z powodem, w każdym pliku pod "rejected"):
  pusta        — brak tury klienta z treścią tekstową
  testowa      — tura klienta z markerem [REPLAY] na początku albo "[test" w treści
  bez_asystenta — w archiwum nie ma ŻADNEJ wiadomości asystenta (awaria backendu przed
                   modelem, model_used NULL; werdykt dotyczy braku kontynuacji, nie treści).
                   Rozmowa z samymi wywołaniami narzędzi bez tekstu (pętla wyczerpana, np. 720)
                   ZOSTAJE — to wada modelu, którą ewaluacja ma mierzyć.

Okno "ostatnich 30 dni ruchu": koniec = started_at ostatniej nieodrzuconej rozmowy sprzed
--traffic-end-before (domyślnie 2026-11-30, bo czat był wyłączony od ok. 2026-11-18 do
włączenia CHAT-T-199 2026-12-01), początek = koniec - 30 dni.

Uzycie (python z psycopg2, np. python3.14):
    python3.14 eval_build_sample.py [--seed 197] [--traffic-end-before 2026-11-30]
Wyjscie na stdout: liczności per warstwa, odrzucone z powodem, okna dat (bez treści rozmów).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone

from _conn import connect

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "eval_models"))
STRATA = ("ok", "problem_rozwiazany", "problem_do_rozwiazania")


def user_texts(messages: list) -> list[str]:
    return [m["content"] for m in messages
            if isinstance(m, dict) and m.get("role") == "user"
            and isinstance(m.get("content"), str) and m["content"].strip()]


def has_assistant(messages: list) -> bool:
    return any(isinstance(m, dict) and m.get("role") == "assistant" for m in messages)


def reject_reason(messages: list) -> str | None:
    texts = user_texts(messages)
    if not texts:
        return "pusta"
    if any(t.lstrip().upper().startswith("[REPLAY]") or "[test" in t.lower() for t in texts):
        return "testowa"
    if not has_assistant(messages):
        return "bez_asystenta"
    return None


def as_record(row: dict, stratum: str | None) -> dict:
    msgs = row["messages"] or []
    return {
        "conversation_id": row["id"],
        "stratum": stratum,
        "started_at": row["started_at"].isoformat(),
        "model_used": row["model_used"],
        "user_turns": len(user_texts(msgs)),
        "messages": msgs,
    }


def dump(name: str, payload: dict) -> str:
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, default=str)
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=197)
    ap.add_argument("--traffic-end-before", default="2026-11-30")
    ap.add_argument("--continuous-n", type=int, default=15)
    ap.add_argument("--generalization-n", type=int, default=40)
    args = ap.parse_args()

    conn = connect()
    conn.autocommit = False  # i tak tylko SELECT; transakcja zostanie wycofana
    cur = conn.cursor()
    built_at = datetime.now(timezone.utc).isoformat()

    # --- próbka główna ---
    cur.execute("""
        SELECT r.verdict, cv.id, cv.started_at, cv.model_used, cv.messages
        FROM divechat_conversation_review r
        JOIN divechat_conversations cv ON cv.id = r.conversation_id
        WHERE r.verdict IN ('ok', 'problem_rozwiazany', 'problem_do_rozwiazania')
        ORDER BY cv.id
    """)
    cols = [d[0] for d in cur.description]
    main_rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    accepted, rejected = [], []
    for row in main_rows:
        reason = reject_reason(row["messages"] or [])
        if reason:
            rejected.append({"conversation_id": row["id"], "stratum": row["verdict"], "reason": reason})
        else:
            accepted.append(as_record(row, row["verdict"]))

    main_meta = {
        "kind": "main", "built_at": built_at, "source": "divechat_conversation_review.verdict",
        "window": [min(c["started_at"] for c in accepted)[:10], max(c["started_at"] for c in accepted)[:10]],
    }
    sha_main = dump("sample_main.json", {**main_meta, "conversations": accepted, "rejected": rejected})

    # --- tryb ciągły: 15 najdłuższych ---
    longest = sorted(accepted, key=lambda c: (-c["user_turns"], c["conversation_id"]))[: args.continuous_n]
    sha_cont = dump("sample_continuous.json", {
        "kind": "continuous", "built_at": built_at, "rule": f"{args.continuous_n} najdłuższych (tury klienta) z sample_main",
        "conversations": longest, "rejected": [],
    })

    # --- próbka uogólnienia ---
    cur.execute("""
        SELECT cv.id, cv.started_at, cv.model_used, cv.messages
        FROM divechat_conversations cv
        WHERE cv.started_at < %s
          AND NOT EXISTS (SELECT 1 FROM divechat_conversation_review r
                          WHERE r.conversation_id = cv.id AND r.verdict IS NOT NULL)
        ORDER BY cv.started_at DESC
        LIMIT 3000
    """, (args.traffic_end_before,))
    cols = [d[0] for d in cur.description]
    recent = [dict(zip(cols, r)) for r in cur.fetchall()]
    real = [r for r in recent if reject_reason(r["messages"] or []) is None]
    end = max(r["started_at"] for r in real)
    start = end - timedelta(days=30)
    in_window = [r for r in recent if start <= r["started_at"] <= end]
    gen_rejected = [{"conversation_id": r["id"], "stratum": None, "reason": reject_reason(r["messages"] or [])}
                    for r in in_window if reject_reason(r["messages"] or []) is not None]
    pool = sorted((r for r in in_window if reject_reason(r["messages"] or []) is None), key=lambda r: r["id"])
    rng = random.Random(args.seed)
    picked = sorted(rng.sample(pool, min(args.generalization_n, len(pool))), key=lambda r: r["id"])
    sha_gen = dump("sample_generalization.json", {
        "kind": "generalization", "built_at": built_at, "seed": args.seed,
        "window": [start.isoformat(), end.isoformat()], "pool_size": len(pool),
        "conversations": [as_record(r, None) for r in picked], "rejected": gen_rejected,
    })

    # --- ruch miesięczny do przeliczenia kosztu (to samo okno 30 dni) ---
    cur.execute("""
        SELECT count(*) AS conversations,
               coalesce(sum((SELECT count(*) FROM jsonb_array_elements(cv.messages) m
                             WHERE m->>'role' = 'user')), 0) AS user_turns
        FROM divechat_conversations cv
        WHERE cv.started_at BETWEEN %s AND %s
    """, (start, end))
    traffic = cur.fetchone()
    conn.rollback()
    conn.close()

    def counts(items, key="stratum"):
        out: dict = {}
        for it in items:
            out[it[key] or "-"] = out.get(it[key] or "-", 0) + 1
        return out

    summary = {
        "main": {"sha256_16": sha_main, "window": main_meta["window"], "accepted_per_stratum": counts(accepted),
                 "turns_per_stratum": {s: sum(c["user_turns"] for c in accepted if c["stratum"] == s) for s in STRATA},
                 "rejected": rejected},
        "continuous": {"sha256_16": sha_cont, "conversation_ids": [c["conversation_id"] for c in longest],
                       "user_turns": [c["user_turns"] for c in longest]},
        "generalization": {"sha256_16": sha_gen, "seed": args.seed, "window": [start.isoformat(), end.isoformat()],
                           "pool_size": len(pool), "picked": len(picked),
                           "user_turns": sum(len(user_texts(r["messages"] or [])) for r in picked),
                           "rejected_in_window": counts(gen_rejected, "reason")},
        "traffic_30d_window_all_conversations": {"conversations": traffic[0], "user_turns": int(traffic[1])},
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
