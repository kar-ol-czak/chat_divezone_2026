#!/usr/bin/env python3
"""
t202_sample.py — próbki CHAT-T-202 (test Haiku 5.5 wobec rozmów historycznych). TYLKO ODCZYT.

Świeży zrzut rozmów z werdyktem recenzenta, podział według epoki modelu (`model_used`):
  sample_t202_main.json  próbka główna: epoka claude-sonnet-5
  sample_t202_info.json  próbka informacyjna: epoka claude-sonnet-4-6
Pliki w _diag_local/eval_models/ (w .gitignore, zawierają rozmowy). Format zgodny z
eval_build_sample.py (conversation_id, stratum = werdykt, messages), plus pola intent i intent_src.

Wykluczenia (pierwsza pasująca reguła, powód w pliku pod "rejected"):
  reguły eval_build_sample.reject_reason (pusta, testowa, bez_asystenta) oraz
  testowa_notatka — notatka recenzji z "[test " albo "nie klient" jako osobnym słowem,
  albo zaczynająca się od "test bota" (reguła T3 z CHAT-T-201). Granica słowa jest
  poprawką wobec CHAT-T-201: tam "proszenie klienta" (rozmowa 752) wpadało jako test.

Intencja pierwszego pytania: wynik CHAT-T-201 (conv_aux.json). Brak etykiety: klasyfikacja
claude-haiku-4-5 tym samym promptem co t201_intents.py, twardy limit 0,50 USD.

Uzycie: python3.14 t202_sample.py [--robocze <katalog z conv_aux.json>]
Wyjście na stdout: liczności (bez treści rozmów).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone

from _conn import connect, load_env
from eval_build_sample import as_record, reject_reason
from eval_redact import redact_text
from t201_intents import CATS, SYSTEM as INTENT_SYSTEM

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "eval_models"))
DEFAULT_ROBOCZE = "/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/_robocze"
EPOCHS = {"claude-sonnet-5": "sample_t202_main.json", "claude-sonnet-4-6": "sample_t202_info.json"}
HAIKU45 = "claude-haiku-4-5"
HAIKU45_LIMIT_USD = 0.50
P_IN, P_OUT = 1.0, 5.0  # Haiku 4.5, USD/MTok (platform.claude.com/docs/en/about-claude/pricing)
TEST_NOTE_RE = re.compile(r"\[test |\bnie klient", re.IGNORECASE)


def note_is_test(note: str | None) -> bool:
    note = note or ""
    return bool(TEST_NOTE_RE.search(note) or re.match(r"\s*test bota", note, re.IGNORECASE))


def first_user_text(messages: list) -> str:
    for m in messages:
        if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str) and m["content"].strip():
            return m["content"]
    return ""


def classify_missing(texts: dict[int, str]) -> tuple[dict[int, str], dict]:
    """Haiku 4.5, jedna partia, rezerwacja kosztu przed wysłaniem."""
    if not texts:
        return {}, {"requests": 0, "spent_usd": 0.0}
    user = "\n".join(f"[{cid}] " + redact_text(t.replace("\n", " "))[:500] for cid, t in sorted(texts.items()))
    max_tokens = 300
    reserve = (len(INTENT_SYSTEM) + len(user)) / 1.5 * P_IN / 1e6 + max_tokens * P_OUT / 1e6
    if reserve > HAIKU45_LIMIT_USD:
        raise SystemExit(f"STOP: rezerwacja {reserve:.4f} USD > limit {HAIKU45_LIMIT_USD}")
    body = {"model": HAIKU45, "max_tokens": max_tokens, "system": INTENT_SYSTEM,
            "messages": [{"role": "user", "content": user}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"x-api-key": load_env()["ANTHROPIC_API_KEY"],
                                          "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        resp = json.load(r)
    u = resp["usage"]
    spent = u["input_tokens"] * P_IN / 1e6 + u["output_tokens"] * P_OUT / 1e6
    text = "".join(b.get("text", "") for b in resp["content"] if b["type"] == "text")
    parsed = json.loads(text[text.find("{"): text.rfind("}") + 1])
    out = {}
    for cid in texts:
        cat = parsed.get(str(cid))
        out[cid] = cat if cat in CATS else "nieskl_blad_modelu"
    return out, {"requests": 1, "spent_usd": round(spent, 6), "input_tokens": u["input_tokens"], "output_tokens": u["output_tokens"]}


def dump(name: str, payload: dict) -> str:
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, default=str)
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()[:16]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--robocze", default=DEFAULT_ROBOCZE)
    args = ap.parse_args()
    aux = json.load(open(os.path.join(args.robocze, "conv_aux.json"), encoding="utf-8"))

    conn = connect()
    conn.autocommit = False
    cur = conn.cursor()
    built_at = datetime.now(timezone.utc).isoformat()
    cur.execute("""
        SELECT r.verdict, r.note, cv.id, cv.started_at, cv.model_used, cv.messages
        FROM divechat_conversation_review r
        JOIN divechat_conversations cv ON cv.id = r.conversation_id
        WHERE r.verdict IN ('ok', 'problem_rozwiazany', 'problem_do_rozwiazania')
        ORDER BY cv.id
    """)
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    conn.rollback()
    conn.close()

    all_counts = Counter((r["model_used"], r["verdict"]) for r in rows)
    per_epoch: dict[str, dict] = {e: {"accepted": [], "rejected": []} for e in EPOCHS}
    other = []
    for row in rows:
        epoch = row["model_used"]
        reason = reject_reason(row["messages"] or []) or ("testowa_notatka" if note_is_test(row["note"]) else None)
        if epoch not in EPOCHS:
            other.append({"conversation_id": row["id"], "model_used": epoch, "stratum": row["verdict"], "reason": reason or "inna_epoka"})
            continue
        if reason:
            per_epoch[epoch]["rejected"].append({"conversation_id": row["id"], "stratum": row["verdict"], "reason": reason})
            continue
        rec = as_record(row, row["verdict"])
        a = aux.get(str(row["id"]))
        if a and a.get("intent"):
            rec["intent"], rec["intent_src"] = a["intent"], "t201_" + a.get("intent_src", "?")
        else:
            rec["intent"], rec["intent_src"] = None, None
        per_epoch[epoch]["accepted"].append(rec)

    missing = {c["conversation_id"]: first_user_text(c["messages"])
               for e in EPOCHS for c in per_epoch[e]["accepted"] if c["intent"] is None}
    labels, haiku_stats = classify_missing(missing)
    for e in EPOCHS:
        for c in per_epoch[e]["accepted"]:
            if c["intent"] is None:
                c["intent"], c["intent_src"] = labels[c["conversation_id"]], "t202_model_haiku45"

    summary = {"built_at": built_at, "verdicts_all": {f"{k[0]}|{k[1]}": v for k, v in sorted(all_counts.items(), key=str)},
               "other_epochs": other, "haiku45_missing_intents": {**haiku_stats, "labels": labels}}
    for epoch, name in EPOCHS.items():
        acc, rej = per_epoch[epoch]["accepted"], per_epoch[epoch]["rejected"]
        sha = dump(name, {"kind": "t202_" + ("main" if name.endswith("main.json") else "info"), "epoch": epoch,
                          "built_at": built_at, "source": "divechat_conversation_review.verdict + model_used",
                          "conversations": acc, "rejected": rej})
        summary[name] = {"sha256_16": sha, "conversations": len(acc), "user_turns": sum(c["user_turns"] for c in acc),
                         "per_stratum": dict(Counter(c["stratum"] for c in acc)),
                         "per_intent": dict(Counter(c["intent"] for c in acc)),
                         "intent_src": dict(Counter(c["intent_src"] for c in acc)),
                         "window": [min(c["started_at"] for c in acc)[:10], max(c["started_at"] for c in acc)[:10]],
                         "rejected": rej}
    print(json.dumps(summary, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
