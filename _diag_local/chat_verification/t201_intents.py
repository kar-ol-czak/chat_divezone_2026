#!/usr/bin/env python3
"""
t201_intents.py — klasyfikacja intencji pierwszego pytania klienta modelem (CHAT-T-201, KROK 4).

Tylko rozmowy, których nie sklasyfikowała reguła narzędzi (t201_analyze.py → first_msgs_unclassified.json).
Treść przed wysłaniem: anonimizacja eval_redact.redact_text + obcięcie do 500 znaków.
Model claude-haiku-4-5, partie po 40 pytań, odpowiedź JSON {id: kategoria}.
TWARDY LIMIT 3 USD: przed każdym żądaniem rezerwacja kosztu maksymalnego (wejście szacowane z zapasem
+ pełne max_tokens), przerwanie, jeśli suma wydana + rezerwacja przekroczy limit. Stawki Haiku 4.5:
1 USD/MTok wejście, 5 USD/MTok wyjście (platform.claude.com/docs/en/about-claude/pricing, 2026-12-01).
Stan (koszt, tokeny, wyniki) zapisywany po każdej partii do intents_model.json + intents_state.json.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request

from _conn import load_env
from eval_redact import redact_text

MODEL = "claude-haiku-4-5"
LIMIT_USD = 3.0
P_IN, P_OUT = 1.0, 5.0
BATCH = 40
MAX_TOKENS = 1500
CATS = {
    "wybor_produktu": "doradztwo lub szukanie produktu (jaki sprzęt, polecenie, porównanie, konkretny model, akcesoria, zestaw)",
    "rozmiar": "dobór rozmiaru, tabela rozmiarów, wymiary ciała",
    "dostepnosc_cena": "czy produkt jest dostępny / na stanie / kiedy będzie, ile kosztuje, rabat, promocja",
    "status_zamowienia": "status, numer lub zmiana złożonego zamówienia, płatność za zamówienie, faktura do zamówienia",
    "wysylka_zwroty_platnosci": "koszty i czas wysyłki, kraje, zwroty, reklamacje, formy płatności ogólnie",
    "wiedza_nurkowa": "pytanie merytoryczne o nurkowanie lub działanie sprzętu, bez zamiaru zakupu",
    "sklep_kontakt_serwis": "godziny, adres, kontakt, odbiór osobisty, serwis sprzętu, współpraca B2B, kursy",
    "inne": "powitanie bez treści, niezrozumiałe, poza tematem, test",
}
SYSTEM = ("Klasyfikujesz PIERWSZĄ wiadomość klienta czatu sklepu nurkowego do jednej kategorii. Kategorie:\n"
          + "\n".join(f"- {k}: {v}" for k, v in CATS.items())
          + "\nOdpowiedz WYŁĄCZNIE obiektem JSON {\"<id>\": \"<kategoria>\", ...} dla wszystkich podanych id.")


def call(key: str, user: str) -> dict:
    body = {"model": MODEL, "max_tokens": MAX_TOKENS, "system": SYSTEM,
            "messages": [{"role": "user", "content": user}]}
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                                          "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main() -> int:
    work = sys.argv[1]
    msgs = json.load(open(os.path.join(work, "first_msgs_unclassified.json"), encoding="utf-8"))
    out_p = os.path.join(work, "intents_model.json")
    st_p = os.path.join(work, "intents_state.json")
    res = json.load(open(out_p, encoding="utf-8")) if os.path.exists(out_p) else {}
    st = json.load(open(st_p, encoding="utf-8")) if os.path.exists(st_p) else \
        {"spent_usd": 0.0, "in_tok": 0, "out_tok": 0, "requests": 0, "invalid": 0}
    key = load_env()["ANTHROPIC_API_KEY"]
    todo = [cid for cid in sorted(msgs, key=int) if cid not in res]
    for i in range(0, len(todo), BATCH):
        part = todo[i:i + BATCH]
        lines = [f"[{cid}] " + redact_text((msgs[cid] or "").replace("\n", " "))[:500] for cid in part]
        user = "\n".join(lines)
        reserve = (len(SYSTEM) + len(user)) / 1.5 * P_IN / 1e6 + MAX_TOKENS * P_OUT / 1e6
        if st["spent_usd"] + reserve > LIMIT_USD:
            print(f"STOP: limit {LIMIT_USD} USD (wydane {st['spent_usd']:.4f}, rezerwacja {reserve:.4f})")
            break
        r = call(key, user)
        u = r["usage"]
        st["in_tok"] += u["input_tokens"]
        st["out_tok"] += u["output_tokens"]
        st["requests"] += 1
        st["spent_usd"] += u["input_tokens"] * P_IN / 1e6 + u["output_tokens"] * P_OUT / 1e6
        text = "".join(b.get("text", "") for b in r["content"] if b["type"] == "text")
        text = text[text.find("{"): text.rfind("}") + 1]
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = {}
        for cid in part:
            cat = parsed.get(cid) or parsed.get(str(cid))
            if cat in CATS:
                res[cid] = cat
            else:
                st["invalid"] += 1
                res[cid] = "nieskl_blad_modelu"
        json.dump(res, open(out_p, "w", encoding="utf-8"), ensure_ascii=False)
        json.dump(st, open(st_p, "w", encoding="utf-8"), indent=1)
        print(f"partia {i // BATCH + 1}: {len(part)} szt., wydane {st['spent_usd']:.4f} USD")
    print(json.dumps(st))
    return 0


if __name__ == "__main__":
    sys.exit(main())
