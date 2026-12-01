#!/usr/bin/env python3
"""
t201_analyze.py — pomiary do pakietu panelu ekspertów (CHAT-T-201, KROK 1-3 i 5, reguły KROK 4).

Wejście (katalog roboczy): raw.json (t201_extract.py), prompt_tokens.json (t201_prompt_sections.py),
calibration.json (t201_calibrate.py), intents_model.json (t201_intents.py, opcjonalnie).
Wyjście: katalog CSV + metrics.json. Bez połączeń z bazą i bez płatnych wywołań.

Źródła:
- tury i długości tekstów: messages (jsonb) w rozmowie — to samo źródło co panel recenzji i historia modelu,
- czasy: wiersze wiadomości z created_at (dual-write), UTC,
- tokeny i liczba żądań: wiersz zużycia na każde żądanie do API, powiązany z wiadomością asystenta (message_id).
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, date

W3M = (date(2026, 8, 19), date(2026, 11, 18))  # ostatnie 3 miesiące przed wyłączeniem czatu
RESTART = date(2026, 12, 1)

# Cennik Anthropic, USD/MTok, platform.claude.com/docs/en/about-claude/pricing, odczyt 2026-12-01
# (wejście, wyjście, odczyt cache, zapis cache 5 min)
PRICES = {
    "claude-sonnet-5": (2.0, 10.0, 0.20, 2.50),
    "claude-sonnet-4-6": (3.0, 15.0, 0.30, 3.75),
    "claude-haiku-4-5": (1.0, 5.0, 0.10, 1.25),
    "claude-opus-4-7": (5.0, 25.0, 0.50, 6.25),
}

ORDER_TOOLS = {"check_order_status", "resend_order_info"}
SIZE_TOOLS = {"recommend_wetsuit_size", "find_wetsuits_by_measurements"}
SHIP_TOOLS = {"get_shipping_info", "get_international_shipping"}
PRODUCT_TOOLS = {"search_products", "get_product_details", "get_product_combinations",
                 "get_curated_recommendations", "get_popular_products"}


def P(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s[:26].replace("+00:00", "").replace("+00", ""))


def pct(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    v = sorted(vals)
    if len(v) == 1:
        return v[0]
    k = (len(v) - 1) * q
    f = math.floor(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def dist(vals: list[float]) -> dict:
    if not vals:
        return {"n": 0, "srednia": None, "mediana": None, "p75": None, "p95": None, "maks": None}
    return {"n": len(vals), "srednia": round(sum(vals) / len(vals), 2), "mediana": round(pct(vals, .5), 2),
            "p75": round(pct(vals, .75), 2), "p95": round(pct(vals, .95), 2), "maks": round(max(vals), 2)}


def test_reason(conv: dict, review: dict | None) -> str | None:
    texts = [m.get("content") or "" for m in conv["messages"] if m.get("role") == "user"]
    texts = [t for t in texts if isinstance(t, str)]
    for t in texts:
        tl = t.lower()
        if t.lstrip().upper().startswith("[REPLAY]"):
            return "T1_replay"
        if "[test" in tl or "[eval" in tl:
            return "T2_znacznik_w_tresci"
    note = (review or {}).get("note") or ""
    if re.search(r"\[test |nie klient", note, re.I) or re.match(r"\s*test bota", note, re.I):
        return "T3_znacznik_w_recenzji"
    if texts and re.fullmatch(r"\s*test\w*\W*", texts[0], re.I):
        return "T4_pierwsza_wiadomosc_test"
    return None


def epoch_of(model: str | None) -> str:
    return model or "brak_modelu"


def window_of(d: date) -> str:
    if W3M[0] <= d <= W3M[1]:
        return "3m"
    if d >= RESTART:
        return "po_wznowieniu"
    return "poza_3m"


def cost_usd(model: str, inp: int, out: int, cr: int, cw: int) -> tuple | None:
    p = PRICES.get(model)
    if not p:
        return None
    return (inp * p[0] / 1e6, out * p[1] / 1e6, cr * p[2] / 1e6, cw * p[3] / 1e6)


def write_csv(path: str, rows: list[dict]) -> None:
    if not rows:
        open(path, "w").close()
        return
    cols = list(rows[0].keys())
    for r in rows[1:]:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> int:
    work, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    raw = json.load(open(os.path.join(work, "raw.json"), encoding="utf-8"))
    ptok = json.load(open(os.path.join(work, "prompt_tokens.json"), encoding="utf-8"))
    cal = json.load(open(os.path.join(work, "calibration.json"), encoding="utf-8"))
    intents_path = os.path.join(work, "intents_model.json")
    intents_model = json.load(open(intents_path, encoding="utf-8")) if os.path.exists(intents_path) else {}

    cpt = {g: v["chars_per_token"] for g, v in cal["groups"].items() if v["chars_per_token"]}
    tool_cpt_all = sum(v["chars"] for g, v in cal["groups"].items() if g.startswith("tool:")) / \
        sum(v["tokens"] for g, v in cal["groups"].items() if g.startswith("tool:"))

    def tool_tokens(name: str, chars: int) -> float:
        return chars / cpt.get("tool:" + name, tool_cpt_all)

    reviews = {r["conversation_id"]: r for r in raw["reviews"]}
    metrics: dict = {"extracted_at": raw["extracted_at"], "okno_3m": [str(W3M[0]), str(W3M[1])]}

    # ---------- klasyfikacja rozmów ----------
    convs = {}
    excl = Counter()
    excl_ids = defaultdict(list)
    for c in raw["conversations"]:
        rv = reviews.get(c["id"])
        reason = test_reason(c, rv)
        users = [m for m in c["messages"] if m.get("role") == "user" and (m.get("content") or "").strip()]
        has_asst = any(m.get("role") == "assistant" and (m.get("content") or "").strip() for m in c["messages"])
        if reason:
            excl[reason] += 1
            excl_ids[reason].append(c["id"])
            continue
        if not users:
            excl["pusta_bez_wiadomosci_klienta"] += 1
            continue
        if not has_asst:
            excl["bez_odpowiedzi_bota"] += 1
            continue
        c["_start"] = P(c["started_at"])
        c["_epoch"] = epoch_of(c["model_used"])
        c["_window"] = window_of(c["_start"].date())
        convs[c["id"]] = c
    metrics["wykluczenia"] = dict(excl)
    metrics["rozmowy_wszystkie"] = len(raw["conversations"])
    metrics["rozmowy_wlaczone"] = len(convs)
    write_csv(os.path.join(out, "00_wykluczenia.csv"),
              [{"regula": k, "liczba_rozmow": v} for k, v in sorted(excl.items())] +
              [{"regula": "WLACZONE_do_analizy", "liczba_rozmow": len(convs)}])

    # ---------- tury z jsonb ----------
    turns_by_conv: dict[int, list[dict]] = {}
    for cid, c in convs.items():
        turns: list[dict] = []
        cur = None
        for m in c["messages"]:
            role = m.get("role")
            if role == "user":
                cur = {"user": m.get("content") or "", "assistant_texts": [], "tools": [], "tool_results": []}
                turns.append(cur)
            elif cur is None:
                continue
            elif role == "assistant":
                if (m.get("content") or "").strip():
                    cur["assistant_texts"].append(m["content"])
                for tc in m.get("tool_calls") or []:
                    if isinstance(tc, dict):
                        cur["tools"].append(tc.get("name") or (tc.get("function") or {}).get("name") or "?")
            elif role == "tool_result":
                cur["tool_results"].append({"name": m.get("name"), "content": m.get("content") or ""})
        turns_by_conv[cid] = turns
        c["_turns"] = len(turns)

    # ---------- KROK 1: kształt ruchu ----------
    groups = defaultdict(list)  # klucz (wymiar, wartość) → lista rozmów
    for cid, c in convs.items():
        groups[("wszystkie", "cala_historia")].append(cid)
        groups[("epoka", c["_epoch"])].append(cid)
        groups[("okno", c["_window"])].append(cid)
        if c["_window"] == "3m":
            groups[("okno_3m_epoka", c["_epoch"])].append(cid)

    def shape_row(key, ids):
        tl = [convs[i]["_turns"] for i in ids]
        uc = [len(t["user"]) for i in ids for t in turns_by_conv[i]]
        ac = [len(t["assistant_texts"][-1]) for i in ids for t in turns_by_conv[i] if t["assistant_texts"]]
        one = sum(1 for x in tl if x == 1)
        row = {"wymiar": key[0], "wartosc": key[1], "rozmowy": len(ids),
               "od": min(convs[i]["_start"] for i in ids).date(), "do": max(convs[i]["_start"] for i in ids).date(),
               "tury_klienta": sum(tl), "odsetek_jednoturowych": round(one / len(ids), 4)}
        for nm, vals in (("tury_na_rozmowe", tl), ("znaki_klient", uc), ("znaki_bot_odpowiedz", ac)):
            for k, v in dist(vals).items():
                if k != "n":
                    row[f"{nm}_{k}"] = v
        return row

    shape = [shape_row(k, v) for k, v in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))]
    write_csv(os.path.join(out, "01_ksztalt_ruchu.csv"), shape)

    weekly = Counter()
    for c in convs.values():
        iso = c["_start"].isocalendar()
        weekly[(f"{iso[0]}-W{iso[1]:02d}", c["_epoch"])] += 1
    wk_rows = defaultdict(dict)
    for (wk, ep), n in weekly.items():
        wk_rows[wk][ep] = n
    write_csv(os.path.join(out, "01_rozmowy_na_tydzien.csv"),
              [{"tydzien_iso": wk, "razem": sum(v.values()), **v} for wk, v in sorted(wk_rows.items())])

    # ---------- czasy i żądania z wierszy wiadomości ----------
    rows_by_conv = defaultdict(list)
    for m in raw["messages"]:
        if m["conversation_id"] in convs:
            rows_by_conv[m["conversation_id"]].append(m)
    msg_turn: dict[int, tuple[int, int]] = {}  # message id → (conv, nr tury wg wierszy)
    turn_meta: dict[tuple[int, int], dict] = {}
    gaps_user = defaultdict(list)
    for cid, rows in rows_by_conv.items():
        rows.sort(key=lambda r: (r["created_at"], r["id"]))
        tno = -1
        prev_user_t = None
        for r in rows:
            t = P(r["created_at"])
            if r["role"] == "user":
                tno += 1
                turn_meta[(cid, tno)] = {"user_t": t, "last_t": t, "tool_rows": []}
                if prev_user_t is not None:
                    gaps_user[cid].append((t - prev_user_t).total_seconds())
                prev_user_t = t
            elif tno >= 0:
                tm = turn_meta[(cid, tno)]
                if r["role"] == "assistant":
                    tm["last_t"] = t
                elif r["role"] == "tool":
                    nm = (r["tool_calls"] or [{}])[0].get("name") if isinstance(r["tool_calls"], list) else None
                    tm["tool_rows"].append({"t": t, "name": nm, "content": r["content"] or ""})
            msg_turn[r["id"]] = (cid, tno)

    # odstęp między turami klienta
    gap_rows = []
    for key, ids in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        g = [x for i in ids for x in gaps_user.get(i, [])]
        row = {"wymiar": key[0], "wartosc": key[1], "odstepy_n": len(g)}
        for k, v in dist(g).items():
            if k != "n":
                row[f"odstep_s_{k}"] = v
        for lo, hi, nm in ((0, 60, "do_1min"), (60, 300, "1_5min"), (300, 3600, "5_60min"), (3600, 1e12, "pow_1h")):
            row[f"odsetek_{nm}"] = round(sum(1 for x in g if lo <= x < hi) / len(g), 4) if g else None
        gap_rows.append(row)
    write_csv(os.path.join(out, "01_odstep_miedzy_turami.csv"), gap_rows)

    # ---------- żądania API ----------
    usage = [u for u in raw["usage"] if u["conversation_id"] in convs]
    all_usage_sorted = sorted(raw["usage"], key=lambda u: u["created_at"])
    prev_global: dict[int, float] = {}
    last_t = None
    last_claude_t = None
    for u in all_usage_sorted:
        t = P(u["created_at"])
        if u["model_id"].startswith("claude"):
            prev_global[u["id"]] = (t - last_claude_t).total_seconds() if last_claude_t else None
            last_claude_t = t
        last_t = t
    req_by_turn = defaultdict(list)
    prev_in_conv: dict[int, float | None] = {}
    last_in_conv: dict[int, datetime] = {}
    for u in sorted(usage, key=lambda u: u["created_at"]):
        t = P(u["created_at"])
        cid = u["conversation_id"]
        prev_in_conv[u["id"]] = (t - last_in_conv[cid]).total_seconds() if cid in last_in_conv else None
        last_in_conv[cid] = t
        key = msg_turn.get(u["message_id"])
        if key:
            req_by_turn[key].append(u)

    req_rows = []
    turn_records = []  # na odpowiedź (turę)
    for key, reqs in req_by_turn.items():
        reqs.sort(key=lambda u: u["created_at"])
        cid, tno = key
        tm = turn_meta.get(key, {})
        model = reqs[-1]["model_id"]
        tot = {"in": 0, "out": 0, "cr": 0, "cw": 0}
        costs = [0.0, 0.0, 0.0, 0.0]
        has_cost = True
        for i, u in enumerate(reqs):
            inp, outp = u["input_tokens"] or 0, u["output_tokens"] or 0
            cr, cw = u["cache_read_tokens"] or 0, u["cache_creation_tokens"] or 0
            tot["in"] += inp; tot["out"] += outp; tot["cr"] += cr; tot["cw"] += cw
            cu = cost_usd(u["model_id"], inp, outp, cr, cw)
            if cu is None:
                has_cost = False
            else:
                costs = [a + b for a, b in zip(costs, cu)]
            # wyniki narzędzi tej tury, które istniały przed tym żądaniem
            t_req = P(u["created_at"])
            tr_chars = [(r["name"], len(r["content"])) for r in tm.get("tool_rows", []) if r["t"] < t_req]
            tr_tok = sum(tool_tokens(n or "?", ch) for n, ch in tr_chars)
            req_rows.append({
                "req_id": u["id"], "conv": cid, "tura": tno, "iteracja": i, "model": u["model_id"],
                "data": t_req.date(), "okno": window_of(t_req.date()), "input": inp, "output": outp,
                "cache_read": cr, "cache_write": cw, "prompt": inp + cr + cw, "latency_ms": u["latency_ms"],
                "odstep_global_s": prev_global.get(u["id"]), "odstep_w_rozmowie_s": prev_in_conv.get(u["id"]),
                "wyniki_narzedzi_tury_tok_est": round(tr_tok), "narzedzia_w_odpowiedzi": len(u["tool_calls"] or []),
                "koszt_usd": round(sum(cu), 6) if cu else None,
            })
        resp_s = (tm["last_t"] - tm["user_t"]).total_seconds() if tm.get("user_t") else None
        turn_records.append({
            "conv": cid, "tura": tno, "model": model, "data": P(reqs[0]["created_at"]).date(),
            "zadania": len(reqs), "input": tot["in"], "output": tot["out"], "cache_read": tot["cr"],
            "cache_write": tot["cw"], "koszt_usd": round(sum(costs), 6) if has_cost else None,
            "koszt_input": costs[0], "koszt_output": costs[1], "koszt_cache_read": costs[2], "koszt_cache_write": costs[3],
            "czas_odpowiedzi_s": resp_s, "czas_ai_ms": sum(u["latency_ms"] or 0 for u in reqs),
            "narzedzia": [n for u in reqs for n in [(tc or {}).get("name") for tc in (u["tool_calls"] or [])] if n],
        })
    for tr in turn_records:
        tr["okno"] = window_of(tr["data"])

    # ---------- KROK 2: koszt i tokeny wg modelu (na żądanie) ----------
    def agg_requests(rows):
        n = len(rows)
        if not n:
            return None
        s = lambda k: sum(r[k] for r in rows)
        cr_any = sum(1 for r in rows if r["cache_read"] > 0)
        cw_any = sum(1 for r in rows if r["cache_write"] > 0)
        none = sum(1 for r in rows if r["cache_read"] == 0 and r["cache_write"] == 0)
        costs = [cost_usd(r["model"], r["input"], r["output"], r["cache_read"], r["cache_write"]) for r in rows]
        priced = [c for c in costs if c]
        row = {"zadania": n, "input_suma": s("input"), "output_suma": s("output"), "cache_read_suma": s("cache_read"),
               "cache_write_suma": s("cache_write"),
               "odsetek_z_odczytem_cache": round(cr_any / n, 4), "odsetek_z_zapisem_cache": round(cw_any / n, 4),
               "odsetek_bez_cache": round(none / n, 4),
               "zadania_prompt_pow_100k": sum(1 for r in rows if r["prompt"] > 100000)}
        for nm, k in (("prompt", "prompt"), ("input_niecache", "input"), ("output", "output"), ("latency_ms", "latency_ms")):
            d = dist([r[k] for r in rows if r[k] is not None])
            row[f"{nm}_mediana"] = d["mediana"]; row[f"{nm}_p95"] = d["p95"]; row[f"{nm}_maks"] = d["maks"]
            row[f"{nm}_srednia"] = d["srednia"]
        if priced and len(priced) == n:
            tot = [sum(c[i] for c in priced) for i in range(4)]
            row.update({"koszt_usd": round(sum(tot), 2), "koszt_input_usd": round(tot[0], 2),
                        "koszt_output_usd": round(tot[1], 2), "koszt_cache_read_usd": round(tot[2], 2),
                        "koszt_cache_write_usd": round(tot[3], 2)})
        return row

    tok_rows = []
    for model in sorted({r["model"] for r in req_rows}):
        for win in ("cala_historia", "3m", "poza_3m", "po_wznowieniu"):
            rows = [r for r in req_rows if r["model"] == model and (win == "cala_historia" or r["okno"] == win)]
            a = agg_requests(rows)
            if a:
                tok_rows.append({"model": model, "okno": win, "od": min(r["data"] for r in rows),
                                 "do": max(r["data"] for r in rows), **a})
    write_csv(os.path.join(out, "02_tokeny_i_koszt_na_zadanie.csv"), tok_rows)

    # koszt miesięczny (miesiąc żądania, UTC)
    mon = defaultdict(list)
    for r in req_rows:
        mon[(r["model"], str(r["data"])[:7])].append(r)
    mon_rows = []
    for (model, m), rows in sorted(mon.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        a = agg_requests(rows)
        days = len({r["data"] for r in rows})
        mon_rows.append({"miesiac": m, "model": model, "dni_z_ruchem": days, "zadania": a["zadania"],
                         "rozmowy": len({r["conv"] for r in rows}),
                         **{k: a.get(k) for k in ("koszt_usd", "koszt_input_usd", "koszt_output_usd",
                                                  "koszt_cache_read_usd", "koszt_cache_write_usd",
                                                  "odsetek_z_zapisem_cache")}})
    write_csv(os.path.join(out, "02_koszt_miesieczny.csv"), mon_rows)

    # skład promptu na żądanie (Sonnet 5 — obecny model)
    s5 = [r for r in req_rows if r["model"] == "claude-sonnet-5"]
    fixed_tools = ptok["tools_total_tokens"]
    fixed_static = ptok["static_tokens"]
    comp = []
    for nm, rows in (("sonnet5_wszystkie", s5), ("sonnet5_3m", [r for r in s5 if r["okno"] == "3m"]),
                     ("sonnet5_iteracja_0", [r for r in s5 if r["iteracja"] == 0]),
                     ("sonnet5_iteracja_1plus", [r for r in s5 if r["iteracja"] > 0])):
        if not rows:
            continue
        prefix = [r["cache_read"] + r["cache_write"] for r in rows if r["cache_read"] + r["cache_write"] > 0]
        tr = [r["wyniki_narzedzi_tury_tok_est"] for r in rows]
        hist = [max(r["input"] - r["wyniki_narzedzi_tury_tok_est"] - 60, 0) for r in rows]
        comp.append({"grupa": nm, "zadania": len(rows),
                     "narzedzia_definicje_tok_pomiar": fixed_tools, "instrukcja_stala_tok_pomiar": fixed_static,
                     "prefiks_cache_tok_mediana": pct(prefix, .5), "prefiks_cache_tok_p95": pct(prefix, .95),
                     "input_niecache_tok_mediana": pct([r["input"] for r in rows], .5),
                     "input_niecache_tok_srednia": round(sum(r["input"] for r in rows) / len(rows)),
                     "input_niecache_tok_p95": pct([r["input"] for r in rows], .95),
                     "w_tym_wyniki_narzedzi_tury_tok_srednia_est": round(sum(tr) / len(rows)),
                     "w_tym_wyniki_narzedzi_tury_tok_p95_est": round(pct(tr, .95)),
                     "w_tym_historia_i_wiadomosc_tok_srednia_est": round(sum(hist) / len(rows)),
                     "w_tym_historia_i_wiadomosc_tok_p95_est": round(pct(hist, .95)),
                     "output_tok_srednia": round(sum(r["output"] for r in rows) / len(rows)),
                     "output_tok_mediana": pct([r["output"] for r in rows], .5)})
    comp = [{k: (round(v) if isinstance(v, float) else v) for k, v in row.items()} for row in comp]
    write_csv(os.path.join(out, "02_sklad_promptu_na_zadanie.csv"), comp)

    # cache wg odstępu
    cache_rows = []
    buckets = ((None, None, "brak_poprzedniego"), (0, 60, "0-1min"), (60, 300, "1-5min"), (300, 600, "5-10min"),
               (600, 3600, "10-60min"), (3600, 1e12, "pow_1h"))
    for model in ("claude-sonnet-5", "claude-sonnet-4-6"):
        for kind in ("odstep_global_s", "odstep_w_rozmowie_s"):
            rows = [r for r in req_rows if r["model"] == model]
            for lo, hi, nm in buckets:
                if lo is None:
                    sel = [r for r in rows if r[kind] is None]
                else:
                    sel = [r for r in rows if r[kind] is not None and lo <= r[kind] < hi]
                if not sel:
                    continue
                cache_rows.append({"model": model, "odstep_od": "poprzedniego zadania Claude (dowolna rozmowa)"
                                   if kind == "odstep_global_s" else "poprzedniego zadania w tej rozmowie",
                                   "przedzial": nm, "zadania": len(sel),
                                   "odsetek_z_zapisem_cache": round(sum(1 for r in sel if r["cache_write"] > 0) / len(sel), 4),
                                   "odsetek_z_odczytem_cache": round(sum(1 for r in sel if r["cache_read"] > 0) / len(sel), 4),
                                   "cache_write_tok_srednia": round(sum(r["cache_write"] for r in sel) / len(sel)),
                                   "koszt_zapisu_cache_usd_suma": round(sum(r["cache_write"] for r in sel) * PRICES[model][3] / 1e6, 2)})
    write_csv(os.path.join(out, "02_cache_wg_odstepu.csv"), cache_rows)

    # koszt na odpowiedź i na rozmowę, czasy odpowiedzi
    conv_cost = defaultdict(float)
    conv_has_cost = defaultdict(lambda: True)
    for tr in turn_records:
        if tr["koszt_usd"] is None:
            conv_has_cost[tr["conv"]] = False
        else:
            conv_cost[tr["conv"]] += tr["koszt_usd"]
    cost_rows = []
    for model in sorted({t["model"] for t in turn_records}):
        for win in ("cala_historia", "3m"):
            trs = [t for t in turn_records if t["model"] == model and (win == "cala_historia" or t["okno"] == win)]
            if not trs:
                continue
            cids = sorted({t["conv"] for t in trs})
            row = {"model_ostatniego_zadania": model, "okno": win, "odpowiedzi": len(trs), "rozmowy": len(cids)}
            d = dist([t["zadania"] for t in trs])
            row.update({"zadania_na_odpowiedz_srednia": d["srednia"], "zadania_na_odpowiedz_mediana": d["mediana"],
                        "zadania_na_odpowiedz_p95": d["p95"], "zadania_na_odpowiedz_maks": d["maks"]})
            for n_ in (1, 2, 3, 4, 5):
                row[f"odsetek_odpowiedzi_{n_}_zadan"] = round(sum(1 for t in trs if t["zadania"] == n_) / len(trs), 4)
            row["odsetek_odpowiedzi_6plus_zadan"] = round(sum(1 for t in trs if t["zadania"] >= 6) / len(trs), 4)
            if all(t["koszt_usd"] is not None for t in trs):
                d = dist([t["koszt_usd"] for t in trs])
                row.update({f"koszt_odp_usd_{k}": round(v, 4) for k, v in d.items() if k != "n"})
                cc = [conv_cost[c] for c in cids if conv_has_cost[c]]
                d = dist(cc)
                row.update({f"koszt_rozmowy_usd_{k}": round(v, 4) for k, v in d.items() if k != "n"})
                row["koszt_suma_usd"] = round(sum(t["koszt_usd"] for t in trs), 2)
            rt = [t["czas_odpowiedzi_s"] for t in trs if t["czas_odpowiedzi_s"] is not None]
            ai = [t["czas_ai_ms"] / 1000 for t in trs]
            row.update({"czas_odpowiedzi_s_mediana": round(pct(rt, .5), 2) if rt else None,
                        "czas_odpowiedzi_s_p95": round(pct(rt, .95), 2) if rt else None,
                        "czas_modelu_s_mediana": round(pct(ai, .5), 2), "czas_modelu_s_p95": round(pct(ai, .95), 2)})
            cost_rows.append(row)
    write_csv(os.path.join(out, "02_koszt_i_czas_na_odpowiedz.csv"), cost_rows)

    # eskalacje: model inny niż główny w obrębie rozmowy / modele typu opus
    esc = Counter(u["model_id"] for u in usage if "opus" in u["model_id"])
    metrics["eskalacje"] = {"zadania_z_modelem_opus": sum(esc.values()), "modele": dict(esc)}

    # ---------- KROK 3: narzędzia ----------
    tool_rows = []
    tool_calls_all = []
    for cid, turns in turns_by_conv.items():
        c = convs[cid]
        for i, t in enumerate(turns):
            for nm in t["tools"]:
                tool_calls_all.append((c["_epoch"], c["_window"], nm))
    tr_all = []  # wyniki narzędzi (jsonb)
    for cid, turns in turns_by_conv.items():
        c = convs[cid]
        for t in turns:
            for r in t["tool_results"]:
                content = r["content"] if isinstance(r["content"], str) else json.dumps(r["content"], ensure_ascii=False)
                err_tech = bool(re.match(r'\s*\{"error":\s*"B[łl][ąa]d narz[ęe]dzia', content))
                err_any = bool(re.match(r'\s*\{"error"', content))
                tr_all.append({"epoch": c["_epoch"], "window": c["_window"], "name": r["name"], "chars": len(content),
                               "err_tech": err_tech, "err_biz": err_any and not err_tech})
    for scope, filt in (("cala_historia", lambda e, w: True), ("3m", lambda e, w: w == "3m"),
                        ("sonnet5", lambda e, w: e == "claude-sonnet-5")):
        calls = Counter(nm for e, w, nm in tool_calls_all if filt(e, w))
        tot_calls = sum(calls.values())
        for nm, n in calls.most_common():
            res = [r for r in tr_all if r["name"] == nm and filt(r["epoch"], r["window"])]
            toks = [tool_tokens(nm, r["chars"]) for r in res]
            tool_rows.append({"zakres": scope, "narzedzie": nm, "wywolania": n, "udzial": round(n / tot_calls, 4),
                              "wyniki_n": len(res),
                              "bledy_techniczne": sum(r["err_tech"] for r in res),
                              "bledy_merytoryczne_brak_danych": sum(r["err_biz"] for r in res),
                              "odsetek_bledow_technicznych": round(sum(r["err_tech"] for r in res) / len(res), 4) if res else None,
                              "odsetek_bledow_merytorycznych": round(sum(r["err_biz"] for r in res) / len(res), 4) if res else None,
                              "wynik_tok_est_mediana": round(pct(toks, .5)) if toks else None,
                              "wynik_tok_est_p95": round(pct(toks, .95)) if toks else None,
                              "wynik_tok_est_maks": round(max(toks)) if toks else None,
                              "znaki_na_token_kalibracja": round(cpt.get("tool:" + nm, tool_cpt_all), 3)})
    write_csv(os.path.join(out, "03_narzedzia.csv"), tool_rows)

    seq_rows = []
    per_answer = []
    for scope, filt in (("cala_historia", lambda c: True), ("3m", lambda c: c["_window"] == "3m"),
                        ("sonnet5", lambda c: c["_epoch"] == "claude-sonnet-5")):
        seqs = Counter()
        n_turns = 0
        no_tool = 0
        calls_per = []
        for cid, turns in turns_by_conv.items():
            c = convs[cid]
            if not filt(c):
                continue
            for t in turns:
                n_turns += 1
                calls_per.append(len(t["tools"]))
                if not t["tools"]:
                    no_tool += 1
                    continue
                seqs[" > ".join(t["tools"])] += 1
        d = dist(calls_per)
        per_answer.append({"zakres": scope, "odpowiedzi": n_turns, "odsetek_bez_narzedzi": round(no_tool / n_turns, 4),
                           "wywolan_na_odpowiedz_srednia": d["srednia"], "mediana": d["mediana"], "p95": d["p95"],
                           "maks": d["maks"],
                           **{f"odsetek_{k}_wywolan": round(sum(1 for x in calls_per if x == k) / n_turns, 4) for k in range(0, 5)},
                           "odsetek_5plus_wywolan": round(sum(1 for x in calls_per if x >= 5) / n_turns, 4)})
        for s, n in seqs.most_common(25):
            seq_rows.append({"zakres": scope, "sekwencja_w_odpowiedzi": s, "odpowiedzi": n,
                             "udzial_wsrod_odpowiedzi_z_narzedziem": round(n / (n_turns - no_tool), 4)})
    write_csv(os.path.join(out, "03_wywolania_na_odpowiedz.csv"), per_answer)
    write_csv(os.path.join(out, "03_sekwencje_narzedzi.csv"), seq_rows)

    # knowledge_gap
    kg_rows = []
    for key, ids in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        diags = [d for i in ids for d in (convs[i]["search_diagnostics"] or []) if isinstance(d, dict)]
        sp = [d for d in diags if d.get("tool") == "search_products"]
        ek = [d for d in diags if d.get("tool") == "get_expert_knowledge"]
        kg_rows.append({"wymiar": key[0], "wartosc": key[1], "rozmowy": len(ids),
                        "odsetek_rozmow_flaga_knowledge_gap": round(sum(1 for i in ids if convs[i]["knowledge_gap"]) / len(ids), 4),
                        "search_products_diagnostyki": len(sp),
                        "search_products_zero_wynikow": sum(1 for d in sp if d.get("result_count") == 0),
                        "get_expert_knowledge_diagnostyki": len(ek),
                        "get_expert_knowledge_luka": sum(1 for d in ek if d.get("knowledge_gap"))})
    write_csv(os.path.join(out, "03_knowledge_gap.csv"), kg_rows)

    # ---------- KROK 4: intencje (reguły + wynik modelu) ----------
    intent_rule = {}
    for cid, turns in turns_by_conv.items():
        tools = set(turns[0]["tools"]) if turns else set()
        if tools & ORDER_TOOLS:
            intent_rule[cid] = ("status_zamowienia", "regula_narzedzia")
        elif tools & SIZE_TOOLS:
            intent_rule[cid] = ("rozmiar", "regula_narzedzia")
        elif tools & SHIP_TOOLS and not tools & PRODUCT_TOOLS:
            intent_rule[cid] = ("wysylka_zwroty_platnosci", "regula_narzedzia")
        elif "get_shop_schedule" in tools and not tools & PRODUCT_TOOLS:
            intent_rule[cid] = ("sklep_kontakt_serwis", "regula_narzedzia")
        elif "get_expert_knowledge" in tools and not tools & PRODUCT_TOOLS:
            intent_rule[cid] = ("wiedza_nurkowa", "regula_narzedzia")
        else:
            m = intents_model.get(str(cid))
            intent_rule[cid] = (m, "model_haiku") if m else ("nieskl", "brak")
    for cid, (it, src) in intent_rule.items():
        convs[cid]["_intent"] = it
        convs[cid]["_intent_src"] = src
    intent_rows = []
    for it in sorted({v[0] for v in intent_rule.values()}):
        ids = [i for i in convs if convs[i]["_intent"] == it]
        ids3 = [i for i in ids if convs[i]["_window"] == "3m"]
        priced = [conv_cost[i] for i in ids if conv_has_cost[i] and i in conv_cost]
        priced_s5 = [conv_cost[i] for i in ids if convs[i]["_epoch"] == "claude-sonnet-5" and conv_has_cost[i] and i in conv_cost]
        intent_rows.append({"intencja": it, "rozmowy": len(ids), "udzial": round(len(ids) / len(convs), 4),
                            "z_reguly_narzedzi": sum(1 for i in ids if convs[i]["_intent_src"] == "regula_narzedzia"),
                            "z_modelu": sum(1 for i in ids if convs[i]["_intent_src"] == "model_haiku"),
                            "rozmowy_3m": len(ids3), "udzial_3m": round(len(ids3) / max(1, sum(1 for i in convs if convs[i]["_window"] == "3m")), 4),
                            "tury_srednia": round(sum(convs[i]["_turns"] for i in ids) / len(ids), 2),
                            "rozmowy_sonnet5_z_kosztem": len(priced_s5),
                            "koszt_rozmowy_sonnet5_usd_srednia": round(sum(priced_s5) / len(priced_s5), 4) if priced_s5 else None,
                            "koszt_rozmowy_sonnet5_usd_mediana": round(pct(priced_s5, .5), 4) if priced_s5 else None,
                            "koszt_suma_usd_wszystkie_modele_claude": round(sum(priced), 2)})
    write_csv(os.path.join(out, "04_intencje.csv"), intent_rows)

    # ---------- KROK 5: werdykty ----------
    vrows = []
    def vcount(ids, human_only=False):
        c = Counter()
        for i in ids:
            r = reviews.get(i)
            if r and r["verdict"] and (not human_only or r.get("set_by_user")):
                c[r["verdict"]] += 1
        return c
    def vrow(dim, val, ids):
        c_all = vcount(ids)
        c_h = vcount(ids, True)
        n = sum(c_all.values())
        prob = c_all["problem_do_rozwiazania"] + c_all["problem_rozwiazany"]
        return {"wymiar": dim, "wartosc": val, "rozmowy": len(ids), "z_werdyktem": n,
                "ok": c_all["ok"], "problem_do_rozwiazania": c_all["problem_do_rozwiazania"],
                "problem_rozwiazany": c_all["problem_rozwiazany"],
                "odsetek_problem_wsrod_ocenionych": round(prob / n, 4) if n else None,
                "z_werdyktem_ustawionym_przez_recenzenta": sum(c_h.values()),
                "ok_recenzent": c_h["ok"],
                "problem_recenzent": c_h["problem_do_rozwiazania"] + c_h["problem_rozwiazany"]}
    vrows.append(vrow("wszystkie", "cala_historia", list(convs)))
    for ep in sorted({c["_epoch"] for c in convs.values()}):
        vrows.append(vrow("epoka", ep, [i for i in convs if convs[i]["_epoch"] == ep]))
    for w in ("3m", "poza_3m", "po_wznowieniu"):
        vrows.append(vrow("okno", w, [i for i in convs if convs[i]["_window"] == w]))
    for it in sorted({c["_intent"] for c in convs.values()}):
        vrows.append(vrow("intencja", it, [i for i in convs if convs[i]["_intent"] == it]))
    for lo, hi, nm in ((1, 1, "1"), (2, 2, "2"), (3, 4, "3-4"), (5, 9, "5-9"), (10, 10 ** 6, "10+")):
        vrows.append(vrow("tury_klienta", nm, [i for i in convs if lo <= convs[i]["_turns"] <= hi]))
    for t in (True, False):
        vrows.append(vrow("klient_zalogowany", str(t), [i for i in convs if bool(convs[i]["logged_in"]) == t]))
    write_csv(os.path.join(out, "05_werdykty.csv"), vrows)
    metrics["recenzje_na_rozmowach_wykluczonych"] = sum(1 for cid in reviews if cid not in convs)

    # zapis pomocniczy dla próbki i intencji
    aux = {str(cid): {"intent": c["_intent"], "intent_src": c["_intent_src"], "epoch": c["_epoch"],
                      "window": c["_window"], "turns": c["_turns"], "started": c["_start"].isoformat(),
                      "cost_usd": round(conv_cost[cid], 4) if conv_has_cost[cid] and cid in conv_cost else None,
                      "verdict": (reviews.get(cid) or {}).get("verdict")}
           for cid, c in convs.items()}
    json.dump(aux, open(os.path.join(work, "conv_aux.json"), "w", encoding="utf-8"), ensure_ascii=False)
    first_msgs = {str(cid): (turns_by_conv[cid][0]["user"] if turns_by_conv[cid] else "") for cid in convs
                  if intent_rule[cid][1] in ("brak", "model_haiku")}
    json.dump(first_msgs, open(os.path.join(work, "first_msgs_unclassified.json"), "w", encoding="utf-8"), ensure_ascii=False)
    metrics["intencje_do_modelu"] = len(first_msgs)
    json.dump(metrics, open(os.path.join(out, "metrics.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    print(json.dumps(metrics, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
