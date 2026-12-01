#!/usr/bin/env python3
"""
t201_prompt_sections.py — podział instrukcji systemowej na sekcje i liczenie tokenów (CHAT-T-201, KROK 2).

Wejście: JSON z buildStatic()/buildVolatile() i definicjami narzędzi (zrzut dump_prompt.php).
Sekcja = linia nagłówka WIELKIMI LITERAMI zakończona dwukropkiem, poprzedzona pustą linią
(podnagłówki bez pustej linii i krótkie etykiety typu "POLSKI:", "ZASADA:" doklejane do sekcji nadrzędnej).
Tokeny: count_tokens (bezpłatne), metoda prefiksów skumulowanych: sekcja k = tokeny(sekcje 1..k) - tokeny(1..k-1),
więc suma sekcji = tokeny całej instrukcji. Narzędzia: metoda krańcowa = tokeny(wszystkie) - tokeny(wszystkie bez X).
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request

from _conn import load_env

MODEL = "claude-sonnet-5"
HDR = re.compile(r"^([A-ZĄĆĘŁŃÓŚŹŻ0-9][A-ZĄĆĘŁŃÓŚŹŻ0-9 /,\-—–\"'+.&_]{3,})(\s*\(.*?\))?\s*:")
SUBLABELS = {"POLSKI", "ANGIELSKI", "KRYTYCZNE", "NIE PISZ", "ZASADA", "GRANICA", "PRAWIDŁOWO", "DOBRZE",
             "ZAKAZANE", "KIEDY UŻYWAĆ", "ROZGRANICZENIE", "ZASADY"}


def split_sections(text: str) -> list[tuple[str, str]]:
    lines = text.split("\n")
    out: list[list] = [["(wstęp: rola bota)", []]]
    for i, line in enumerate(lines):
        s = line.strip()
        m = HDR.match(s)
        prev_blank = i == 0 or lines[i - 1].strip() == ""
        if m and prev_blank and m.group(1).strip() not in SUBLABELS and not re.match(r"^\d+\.|^[A-Z]\.\d", s):
            out.append([s.split(":")[0][:90], []])
        out[-1][1].append(line)
    return [(h, "\n".join(b)) for h, b in out]


def count_tokens(key: str, system: list | None, tools: list | None, msg: str = "x") -> int:
    body = {"model": MODEL, "messages": [{"role": "user", "content": msg}]}
    if system:
        body["system"] = system
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages/count_tokens",
        data=json.dumps(body).encode(),
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)["input_tokens"]
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 4:
                time.sleep(5 * (attempt + 1))
                continue
            raise RuntimeError(f"count_tokens HTTP {e.code}: {e.read()[:300]!r}") from None
    raise RuntimeError("count_tokens: wyczerpane próby")


def main() -> int:
    src, out = sys.argv[1], sys.argv[2]
    d = json.load(open(src, encoding="utf-8"))
    key = load_env()["ANTHROPIC_API_KEY"]
    secs = split_sections(d["static"])
    base_msg = count_tokens(key, None, None)
    res = {"model": MODEL, "message_only": base_msg, "sections": [], "tools": []}
    prev = base_msg
    acc = []
    for h, body in secs:
        acc.append(body)
        t = count_tokens(key, [{"type": "text", "text": "\n".join(acc)}], None)
        res["sections"].append({"header": h, "chars": len(body), "tokens": t - prev})
        prev = t
    static_t = prev - base_msg
    sys_blocks = [{"type": "text", "text": d["static"]}, {"type": "text", "text": d["volatile"]}]
    full_sys = count_tokens(key, sys_blocks, None)
    full = count_tokens(key, sys_blocks, d["tools"])
    res.update({"static_tokens": static_t, "static_chars": len(d["static"]), "volatile_chars": len(d["volatile"]),
                "system_both_blocks_tokens": full_sys - base_msg, "full_request_tokens": full,
                "tools_total_tokens": full - full_sys})
    for t in d["tools"]:
        rest = [x for x in d["tools"] if x["name"] != t["name"]]
        n = count_tokens(key, sys_blocks, rest)
        res["tools"].append({"name": t["name"], "desc_chars": len(t["description"]),
                             "schema_chars": len(json.dumps(t["input_schema"], ensure_ascii=False)),
                             "marginal_tokens": full - n})
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"sekcje={len(secs)} static={static_t} full={full} tools={full - full_sys}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
