#!/usr/bin/env python3
"""t201_prompt_csv.py — tabele sekcji instrukcji i definicji narzędzi (CHAT-T-201, KROK 2). Bez API.

Opis sekcji = nagłówek + początek pierwszej linii treści (do 160 znaków, maskowane e-mail i telefon sklepu),
nie streszczenie autorskie.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys

from eval_redact import EMAIL, PHONE, _phone_repl
from t201_prompt_sections import split_sections


def main() -> int:
    work, out = sys.argv[1], sys.argv[2]
    d = json.load(open(os.path.join(work, "prompt_tools.json"), encoding="utf-8"))
    t = json.load(open(os.path.join(work, "prompt_tokens.json"), encoding="utf-8"))
    secs = split_sections(d["static"])
    assert len(secs) == len(t["sections"])
    tot = sum(s["tokens"] for s in t["sections"])
    with open(os.path.join(out, "02_instrukcja_sekcje.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["nr", "sekcja_naglowek", "znaki", "tokeny", "udzial_tokenow", "poczatek_tresci"])
        for i, ((h, body), m) in enumerate(zip(secs, t["sections"]), 1):
            lines = [x.strip() for x in body.split("\n") if x.strip()]
            first = lines[1] if len(lines) > 1 and h != "(wstęp: rola bota)" else (lines[0] if lines else "")
            first = PHONE.sub(_phone_repl, EMAIL.sub("[email_sklepu]", first)).replace("[telefon]", "[telefon_sklepu]")
            # referencja zamówienia użyta w instrukcji jako przykład należy do realnego zamówienia
            first = re.sub(r"\bAODMYANNV\b", "[ref_zamowienia]", first)
            w.writerow([i, h, m["chars"], m["tokens"], round(m["tokens"] / tot, 4), first[:160]])
    with open(os.path.join(out, "02_narzedzia_definicje.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["narzedzie", "znaki_opisu", "znaki_schematu_json", "tokeny_krancowe", "poczatek_opisu"])
        desc = {x["name"]: x["description"] for x in d["tools"]}
        for m in sorted(t["tools"], key=lambda x: -x["marginal_tokens"]):
            w.writerow([m["name"], m["desc_chars"], m["schema_chars"], m["marginal_tokens"],
                        re.split(r"(?<=[.!?])\s", desc[m["name"]])[0][:160]])
        w.writerow(["(narzut systemowy użycia narzędzi)", "", "", t["tools_total_tokens"] - sum(x["marginal_tokens"] for x in t["tools"]), ""])
        w.writerow(["RAZEM", "", "", t["tools_total_tokens"], ""])
    print("sekcje", len(secs), "tokeny", tot)
    return 0


if __name__ == "__main__":
    sys.exit(main())
