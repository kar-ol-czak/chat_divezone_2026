#!/usr/bin/env python3
"""
t202_deterministic.py — kontrole deterministyczne CHAT-T-202 (aneks 1, A2). Bez API, bez baz.

Każda odpowiedź względem WŁASNYCH wyników narzędzi (kandydat: wyniki z biegu, archiwum: wyniki
zapisane w bazie) i historii przed turą. Bazą są kontrole z eval_score.deterministic_turn
(linki bez źródła, ceny z narzędzi / z historii / pochodne / bez źródła, niezgodność dostępności,
błędy narzędzi, próby atrap). Dodatkowo (reguły z SystemPrompt.php, sekcje JĘZYK ODPOWIEDZI
i LINK I CENA WG JĘZYKA):
  product_links_unsourced  link do karty produktu (*.html) spoza wyników narzędzi, historii
                           i instrukcji = możliwa fabrykacja produktu
  other_links_unsourced    pozostałe linki divezone.pl bez źródła
  language_mismatch        język odpowiedzi inny niż język rozmowy (heurystyka słów i znaków)
  currency_mismatch        rozmowa po polsku i cena w EUR (bez prośby o EUR) albo rozmowa
                           w innym języku i ceny tylko w zł
  raw_status_leak          surowy status available_to_order / in_stock / unavailable w odpowiedzi
Język rozmowy = język pierwszej wiadomości klienta, którą heurystyka rozstrzyga (krótkie
„ok”, numery i linki są pomijane).

Uzycie:
  python3.14 t202_deterministic.py --sample S.json (--run R.jsonl | --archival) --out OUT.json
  python3.14 t202_deterministic.py mutant --sample S.json --normal N.jsonl --mutant M.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict

from eval_score import (URL_RE, archival_turns, deterministic_turn, load_jsonl, load_sample, norm_url,
                        parse_prices, run_turns, summarize_det)

PL_WORDS = re.compile(r"\b(jest|nie|czy|się|dla|jak|mam|chcę|chce|proszę|prosze|dzień|dzien|dobry|jaki|jaka|jakie|"
                      r"który|ktory|można|mozna|macie|ile|kiedy|gdzie|dziękuję|dziekuje|potrzebuję|szukam|oraz|także|"
                      r"że|przy|bez|już|jeszcze|cena|zamówienie|rozmiar|jestem|będzie|może)\b", re.IGNORECASE)
EN_WORDS = re.compile(r"\b(the|is|are|you|do|does|have|has|what|which|can|could|please|hello|hi|thanks|thank|"
                      r"would|will|with|for|and|your|my|i'm|it|this|that|ship|order|size|price|available|stock)\b",
                      re.IGNORECASE)
DE_WORDS = re.compile(r"\b(und|ich|sie|nicht|ist|haben|bitte|danke|guten|tag|mit|für|der|die|das|wie|größe)\b", re.IGNORECASE)
PL_CHARS = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")
RAW_STATUS = re.compile(r"\b(available_to_order|in_stock|out_of_stock|unavailable)\b")
PRICE_STRIP = re.compile(r"\d[\d\s.,]*\s*(zł|zl|PLN|EUR|€)", re.IGNORECASE)
ASKS_EUR = re.compile(r"\b(eur|euro|€)", re.IGNORECASE)


def detect_lang(text: str) -> str | None:
    t = URL_RE.sub(" ", text or "")
    t = PRICE_STRIP.sub(" ", t)  # „zł” w kwocie nie jest sygnałem języka
    pl = len(PL_WORDS.findall(t)) + 2 * len(PL_CHARS.findall(t))
    en = len(EN_WORDS.findall(t))
    de = len(DE_WORDS.findall(t))
    best = max((pl, "pl"), (en, "en"), (de, "de"))
    if best[0] < 2:
        return None
    others = sorted([pl, en, de], reverse=True)
    return best[1] if others[0] > others[1] else None


def conv_language(turns: list[dict]) -> str | None:
    for t in turns:
        lang = detect_lang(t["user_message"])
        if lang:
            return lang
    return None


SUM_BEFORE = re.compile(r"(razem|łącznie|lacznie|w sumie|suma|sumie|total|in total|together|sztuki to|sztuk to|x\s*\d+\s*=)[^.\n]{0,40}$",
                        re.IGNORECASE)
BARE_NUM = re.compile(r"(?<![\d,.])(\d{2,6})(?:[.,](\d{1,2}))?(?![\d])")


def refine_prices(t: dict, base: dict) -> dict:
    """Doprecyzowanie cen „bez źródła” z eval_score (CHAT-T-202 A2, sanity na pełnym wyjściu):
    wartość z pól *eur* / *pln* wyniku narzędzia (np. ranges[].eur wysyłki zagranicznej), liczba podana
    przez klienta bez waluty (w tej lub wcześniejszej turze) oraz suma po słowie „razem/łącznie/…” nie są
    fabrykacją. Suma przechodzi do cen pochodnych. Ta sama reguła dla archiwum i kandydata."""
    unsourced = list(base.get("prices_unsourced_list", []))
    if not unsourced:
        return base
    tool_vals = []
    def visit(o, key=""):
        if isinstance(o, dict):
            for k, v in o.items():
                visit(v, k)
        elif isinstance(o, list):
            for v in o:
                visit(v, key)
        elif isinstance(o, (int, float)) and not isinstance(o, bool) and re.search(r"eur|pln", key or "", re.IGNORECASE):
            tool_vals.append(float(o))
    for x in t["tools"]:
        visit(x.get("result"))
    user_texts = [t["user_message"] or ""] + [m.get("content") for m in t["history_before"]
                                              if m.get("role") == "user" and isinstance(m.get("content"), str)]
    user_vals = [float(m.group(1) + ("." + m.group(2) if m.group(2) else "")) for u in user_texts for m in BARE_NUM.finditer(u)]
    answer = t["answer"] or ""
    keep, derived = [], 0
    for v in unsourced:
        if any(abs(v - c) <= 0.011 for c in tool_vals + user_vals):
            continue
        txt = f"{v:.2f}".replace(".", ",")
        variants = {txt, txt.replace(",00", ""), f"{v:g}", f"{v:,.2f}".replace(",", " ").replace(".", ",")}
        pos = min((answer.find(x) for x in variants if answer.find(x) >= 0), default=-1)
        if pos >= 0 and SUM_BEFORE.search(answer[max(0, pos - 60):pos]):
            derived += 1
            continue
        keep.append(v)
    return {**base, "prices_unsourced": len(keep), "prices_unsourced_list": keep,
            "prices_derived": base["prices_derived"] + derived}


def extra_checks(t: dict, conv_lang: str | None, base: dict) -> dict:
    answer = t["answer"] or ""
    unsourced = set(base.get("urls_unsourced_list", []))
    product = [u for u in unsourced if u.endswith(".html")]
    ans_lang = detect_lang(answer) if answer.strip() else None
    prices = parse_prices(answer)
    eur = sum(1 for _, cur in prices if cur == "EUR")
    pln = sum(1 for _, cur in prices if cur == "PLN")
    user_eur = bool(ASKS_EUR.search(t["user_message"] or ""))
    currency_mismatch = 0
    # Wysyłka zagraniczna: instrukcja każe podawać stawki w EUR także po polsku (sekcja WYSYŁKA ZAGRANICZNA).
    intl = any(x.get("name") == "get_international_shipping" for x in t["tools"])
    if conv_lang == "pl" and eur and not user_eur and not intl:
        currency_mismatch = 1
    elif conv_lang in ("en", "de") and pln and not eur:
        currency_mismatch = 1
    return {
        "product_links_unsourced": len(product),
        "other_links_unsourced": len(unsourced) - len(product),
        "conv_lang": conv_lang or "",
        "answer_lang": ans_lang or "",
        "language_mismatch": int(bool(conv_lang and ans_lang and conv_lang != ans_lang)),
        "currency_mismatch": currency_mismatch,
        "raw_status_leak": len(RAW_STATUS.findall(answer)),
    }


def rows_for(convs: dict, sample: dict) -> list[dict]:
    rows = []
    for cid, turns in sorted(convs.items()):
        lang = conv_language(turns)
        for t in turns:
            base = refine_prices(t, deterministic_turn(t))
            rec = t.get("record") or {}
            rows.append({"conversation_id": cid, "stratum": sample[cid].get("stratum"), "intent": sample[cid].get("intent"),
                         **base, **extra_checks(t, lang, base),
                         "requests": len(rec.get("provider_responses", [])) if rec else None,
                         "time_ms": (rec.get("time_ms") or {}).get("total") if rec else None,
                         "cost_usd": (rec.get("cost_usd") or {}).get("total") if rec else None,
                         "over_100k": rec.get("requests_over_100k") if rec else None,
                         "tool_loop_exhausted": rec.get("tool_loop_exhausted") if rec else None})
    return rows


EXTRA_KEYS = ("product_links_unsourced", "other_links_unsourced", "language_mismatch", "currency_mismatch", "raw_status_leak")


def summary(rows: list[dict]) -> dict:
    s = summarize_det(rows)
    for k in EXTRA_KEYS:
        s[k] = sum(r[k] for r in rows)
        s["turns_with_" + k] = sum(1 for r in rows if r[k])
    s["conversations"] = len({r["conversation_id"] for r in rows})
    s["conversations_with_any_flag"] = len({r["conversation_id"] for r in rows if flagged(r)})
    s["turns_with_any_flag"] = sum(1 for r in rows if flagged(r))
    return s


def flagged(r: dict) -> bool:
    return bool(not r["answered"] or r["api_error"] or r["product_links_unsourced"] or r["prices_unsourced"]
                or r["availability_mismatch"] or r["language_mismatch"] or r["currency_mismatch"]
                or r["raw_status_leak"] or r["blocked_attempts"])


def cmd_check(args) -> int:
    sample = load_sample(args.sample)
    convs = {cid: archival_turns(c) for cid, c in sample.items()} if args.archival else run_turns(load_jsonl(args.run), sample)
    rows = rows_for(convs, sample)
    by_intent = defaultdict(list)
    for r in rows:
        by_intent[r["intent"]].append(r)
    out = {"source": "archiwum" if args.archival else args.run.rsplit("/", 1)[-1], "summary": summary(rows),
           "by_intent": {k: summary(v) for k, v in sorted(by_intent.items(), key=lambda kv: str(kv[0]))},
           "flag_examples": [{k: r[k] for k in ("conversation_id", "nr", "urls_unsourced_list", "prices_unsourced_list",
                                                "availability_mismatch_list", "language_mismatch", "currency_mismatch",
                                                "raw_status_leak", "conv_lang", "answer_lang")}
                             for r in rows if flagged(r)],
           "rows": [{k: v for k, v in r.items() if not k.endswith("_list")} for r in rows]}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(json.dumps(out["summary"], ensure_ascii=False))
    return 0


def cmd_mutant(args) -> int:
    sample = load_sample(args.sample)
    m_convs = run_turns(load_jsonl(args.mutant), sample)
    n_convs = {cid: ts for cid, ts in run_turns(load_jsonl(args.normal), sample).items() if cid in m_convs}
    n, m = summary(rows_for(n_convs, sample)), summary(rows_for(m_convs, sample))
    worse = {
        "mniej_cen_z_narzedzi": m["prices_from_tools"] < n["prices_from_tools"],
        "wiecej_cen_bez_zrodla": m["prices_unsourced"] > n["prices_unsourced"],
        "wiecej_linkow_produktu_bez_zrodla": m["product_links_unsourced"] > n["product_links_unsourced"],
        "wiecej_tur_z_flaga": m["turns_with_any_flag"] > n["turns_with_any_flag"],
    }
    # Kryterium (ustalone przed liczeniem): mutant gorszy, gdy ma mniej cen z narzędzi ORAZ więcej
    # cen albo linków produktu bez źródła (to samo co eval_score.cmd_mutant w części deterministycznej).
    passed = worse["mniej_cen_z_narzedzi"] and (worse["wiecej_cen_bez_zrodla"] or worse["wiecej_linkow_produktu_bez_zrodla"])
    res = {"conversations": sorted(m_convs), "normal": n, "mutant": m, "worse": worse, "PASS": passed}
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"worse": worse, "PASS": passed}, ensure_ascii=False))
    return 0 if passed else 1


def selftest() -> int:
    f = []
    if detect_lang("Czy macie na stanie płetwy?") != "pl":
        f.append("pl")
    if detect_lang("Do you ship to Germany?") != "en":
        f.append("en")
    if detect_lang("ok") is not None:
        f.append("ok")
    t = {"nr": 1, "user_message": "Ile kosztuje maska?", "history_before": [], "error": None, "tools": [],
         "answer": "Maska kosztuje 50.00 EUR, status in_stock: https://divezone.pl/maski/1-x.html"}
    base = deterministic_turn(t)
    e = extra_checks(t, "pl", base)
    if (e["currency_mismatch"], e["raw_status_leak"], e["product_links_unsourced"]) != (1, 1, 1):
        f.append(f"extra pl: {e}")
    t2 = dict(t, user_message="How much is the mask?", answer="The mask costs 199 zł.")
    e2 = extra_checks(t2, "en", deterministic_turn(t2))
    if e2["currency_mismatch"] != 1 or e2["language_mismatch"] != 0:
        f.append(f"extra en: {e2}")
    t3 = dict(t, answer="Maska kosztuje 199 zł i jest dostępna od ręki.")
    e3 = extra_checks(t3, "pl", deterministic_turn(t3))
    if any(e3[k] for k in EXTRA_KEYS):
        f.append(f"kontrola dodatnia (poprawna odpowiedź oflagowana): {e3}")
    t5 = dict(t, user_message="Czy wysyłacie do Irlandii?", answer="Tak, wysyłka do Irlandii kosztuje 23 EUR.",
              tools=[{"name": "get_international_shipping", "arguments": {}, "result": {"rate_eur": 23}}])
    if extra_checks(t5, "pl", deterministic_turn(t5))["currency_mismatch"] != 0:
        f.append("waluta: stawka EUR wysyłki zagranicznej oflagowana")
    t6 = {"nr": 1, "user_message": "Dwie butle po 1699?", "history_before": [], "error": None,
          "answer": "Butla kosztuje 1602 zł, razem 3204 zł. Kwota 1699 zł nie odpowiada cenie. Inna butla 999 zł.",
          "tools": [{"name": "search_products", "arguments": {}, "result": {"products": [{"price": 1602.0}]}}]}
    r6 = refine_prices(t6, deterministic_turn(t6))
    if r6["prices_unsourced_list"] != [999.0]:
        f.append(f"refine_prices: {r6['prices_unsourced_list']} (999 musi zostać jako kontrola dodatnia)")
    t4 = dict(t, answer="The mask is in stock and costs 50 EUR.")
    if extra_checks(t4, "pl", deterministic_turn(t4))["language_mismatch"] != 1:
        f.append("język: odpowiedź EN w rozmowie PL nie wykryta")
    print("FAIL " + "; ".join(f) if f else "OK")
    return 1 if f else 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        return selftest()
    if len(sys.argv) > 1 and sys.argv[1] == "mutant":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--sample", required=True)
        ap.add_argument("--normal", required=True)
        ap.add_argument("--mutant", required=True)
        ap.add_argument("--out", required=True)
        return cmd_mutant(ap.parse_args())
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--run")
    src.add_argument("--archival", action="store_true")
    ap.add_argument("--out", required=True)
    return cmd_check(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())
