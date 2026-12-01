#!/usr/bin/env python3
"""
t201_calibrate.py — kalibracja znaki→tokeny (CHAT-T-201, KROK 2/3). Tylko count_tokens (bezpłatne).

Próbka: do 15 wyników każdego narzędzia (role=tool), 40 wiadomości klienta, 40 odpowiedzi bota,
losowana z jawnym ziarnem z surowego zrzutu t201_extract.py. Tokeny treści = count(treść) - count("x") + 1.
Wynik: współczynnik znaków na token (suma znaków / suma tokenów) per kategoria.
"""
from __future__ import annotations

import json
import random
import sys

from t201_prompt_sections import count_tokens
from _conn import load_env


def main() -> int:
    raw, out = sys.argv[1], sys.argv[2]
    d = json.load(open(raw, encoding="utf-8"))
    key = load_env()["ANTHROPIC_API_KEY"]
    rnd = random.Random(201)
    base = count_tokens(key, None, None, "x")
    groups: dict[str, list[str]] = {}
    for m in d["messages"]:
        c = m["content"] or ""
        if not c.strip():
            continue
        if m["role"] == "tool":
            name = (m["tool_calls"] or [{}])[0].get("name", "?") if isinstance(m["tool_calls"], list) else "?"
            groups.setdefault("tool:" + name, []).append(c)
        elif m["role"] == "user":
            groups.setdefault("user", []).append(c)
        elif m["role"] == "assistant":
            groups.setdefault("assistant", []).append(c)
    res = {"model": "claude-sonnet-5", "base_x": base, "groups": {}}
    for g, items in sorted(groups.items()):
        n = 40 if g in ("user", "assistant") else 15
        sample = rnd.sample(items, min(n, len(items)))
        ch = tk = 0
        for s in sample:
            t = count_tokens(key, None, None, s) - base + 1
            ch += len(s)
            tk += t
        res["groups"][g] = {"n_sample": len(sample), "n_all": len(items), "chars": ch, "tokens": tk,
                            "chars_per_token": round(ch / tk, 3) if tk else None}
        print(g, res["groups"][g])
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
