#!/usr/bin/env python3
"""
t201_sample.py — próbka 40 zanonimizowanych rozmów dla panelu (CHAT-T-201, KROK 6). Bez wywołań API.

Dobór: 5 rozmów na każdą z 8 intencji, w intencji do 2 z werdyktem problemowym, do 2 z werdyktem ok,
reszta bez werdyktu; najpierw epoka claude-sonnet-5, braki uzupełniane z innych epok. Ziarno 201.
Rozmowy dłuższe niż 12 tur obcinane do 12 (jawna adnotacja). Anonimizacja: eval_redact.redact_text/redact_obj,
klucze argumentów narzędzi z PII maskowane, wyniki narzędzi skracane do 400 znaków, notatka recenzenta do 300.
Rozmowa w pakiecie ma numer R01..R40, bez identyfikatora z bazy i bez dokładnej daty (tylko miesiąc).
"""
from __future__ import annotations

import ast
import json
import os
import random
import re
import sys

from eval_redact import redact_obj, redact_text
from t201_notes import CUT

MAX_TURNS = 12
# Imiona i nazwiska bez znacznika, znalezione ręcznym przeglądem próbki. Dane osobowe, więc lista
# leży poza repo: <work>/extra_name_mask.json (lista wzorców regex), wczytywana w main().
EXTRA_NAME_MASK: list[str] = []


def tool_calls_of(m: dict) -> list[dict]:
    tc = m.get("tool_calls")
    if isinstance(tc, str):
        try:
            tc = ast.literal_eval(tc)
        except (ValueError, SyntaxError):
            tc = []
    return [t for t in (tc or []) if isinstance(t, dict)]


EXT_URL = re.compile(r"https?:(?:\\?/){2}(?!(?:www\.)?divezone\.pl)[^\s\"'`)\]]+")


def mask_extra(t: str) -> str:
    t = EXT_URL.sub("[adres_zewnetrzny]", t)
    t = re.sub(r"(\d{4}-\d{2}-\d{2})[ T]\d{2}:\d{2}:\d{2}(?:\.\d+)?", r"\1", t)  # bez godziny zdarzeń
    t = re.sub(r"api\.openai\.com", "[adres_zewnetrzny]", t)
    for pat in EXTRA_NAME_MASK:
        t = re.sub(pat, "[imie_nazwisko]", t)
    return t


def clean(t: str) -> str:
    return mask_extra(redact_text(t))


def render(n: int, cid: str, conv: dict, aux: dict, review: dict | None) -> str:
    a = aux[cid]
    lines = [f"# R{n:02d}", "",
             f"- intencja (pierwsze pytanie): {a['intent']} ({'reguła narzędzi' if a['intent_src'] == 'regula_narzedzia' else 'model'})",
             f"- werdykt recenzenta: {a['verdict'] or 'brak'}",
             f"- model: {a['epoch']}, miesiąc: {a['started'][:7]}, tury klienta: {a['turns']}",
             f"- koszt rozmowy (cennik Anthropic, USD): {a['cost_usd'] if a['cost_usd'] is not None else 'nie liczono (model OpenAI)'}"]
    note = ((review or {}).get("note") or "").strip()
    if note and "[AUTO]" not in note:
        note = re.sub(r"^\[zamkniete zbiorczo [0-9-]+\]\s*", "", note)
        lines.append(f"- notatka recenzenta (skrót): {clean(re.sub(r'\s+', ' ', CUT.sub('', note) or note))[:300]}")
    lines.append("")
    turn = 0
    for m in conv["messages"]:
        role = m.get("role")
        if role == "user":
            turn += 1
            if turn > MAX_TURNS:
                lines.append(f"_(rozmowa obcięta po {MAX_TURNS} turach z {a['turns']})_")
                break
            lines += [f"## Tura {turn}", "", "**Klient:** " + clean(m.get("content") or ""), ""]
        elif role == "assistant":
            for tc in tool_calls_of(m):
                args = json.dumps(redact_obj(tc.get("arguments") or {}), ensure_ascii=False)
                lines.append(f"- narzędzie `{tc.get('name')}` argumenty: `{mask_extra(args)[:300]}`")
            txt = m.get("content")
            if txt and txt != "None" and str(txt).strip():
                lines += ["", "**Bot:** " + clean(str(txt)), ""]
        elif role == "tool_result":
            c = m.get("content") or ""
            try:
                c = json.dumps(redact_obj(json.loads(c)), ensure_ascii=False)
            except (json.JSONDecodeError, TypeError):
                c = redact_text(str(c))
            short = mask_extra(c)[:400] + (f" … (skrócono, pełny wynik {len(c)} znaków)" if len(c) > 400 else "")
            lines.append(f"  - wynik `{m.get('name')}`: `{short}`")
    return "\n".join(lines) + "\n"


def main() -> int:
    work, out_dir = sys.argv[1], sys.argv[2]
    mask_path = os.path.join(work, "extra_name_mask.json")
    if not os.path.exists(mask_path):
        raise SystemExit(f"brak {mask_path} (lista wzorców imion i nazwisk do maskowania, może być [])")
    EXTRA_NAME_MASK.extend(json.load(open(mask_path, encoding="utf-8")))
    raw = json.load(open(os.path.join(work, "raw.json"), encoding="utf-8"))
    aux = json.load(open(os.path.join(work, "conv_aux.json"), encoding="utf-8"))
    convs = {str(c["id"]): c for c in raw["conversations"]}
    reviews = {str(r["conversation_id"]): r for r in raw["reviews"]}
    rnd = random.Random(201)
    chosen: list[str] = []
    for intent in sorted({a["intent"] for a in aux.values()}):
        pool = [c for c, a in aux.items() if a["intent"] == intent]
        def pick(pred, k):
            cand = [c for c in pool if pred(aux[c]) and c not in chosen]
            pref = [c for c in cand if aux[c]["epoch"] == "claude-sonnet-5"]
            rest = [c for c in cand if c not in pref]
            rnd.shuffle(pref); rnd.shuffle(rest)
            return (pref + rest)[:k]
        got = pick(lambda a: a["verdict"] in ("problem_do_rozwiazania", "problem_rozwiazany"), 2)
        got += pick(lambda a: a["verdict"] == "ok", 2)
        got += pick(lambda a: a["verdict"] is None, 5 - len(got))
        chosen += got
    os.makedirs(out_dir, exist_ok=True)
    index = ["# Próbka rozmów (40)", "", "| nr | intencja | werdykt | model | miesiąc | tury |", "|---|---|---|---|---|---|"]
    mapping = {}
    for n, cid in enumerate(chosen, 1):
        a = aux[cid]
        mapping[f"R{n:02d}"] = cid
        with open(os.path.join(out_dir, f"R{n:02d}.md"), "w", encoding="utf-8") as fh:
            fh.write(render(n, cid, convs[cid], aux, reviews.get(cid)))
        index.append(f"| R{n:02d} | {a['intent']} | {a['verdict'] or 'brak'} | {a['epoch']} | {a['started'][:7]} | {a['turns']} |")
    with open(os.path.join(out_dir, "INDEKS.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(index) + "\n")
    # mapowanie R→id tylko w katalogu roboczym (NIE w pakiecie)
    json.dump(mapping, open(os.path.join(work, "sample_mapping.json"), "w"), indent=1)
    print(len(chosen), "rozmów")
    return 0


if __name__ == "__main__":
    sys.exit(main())
