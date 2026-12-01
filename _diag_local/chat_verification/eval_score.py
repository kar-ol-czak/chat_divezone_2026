#!/usr/bin/env python3
"""
eval_score.py — ocena biegów ewaluacji modeli czatu (CHAT-T-197, KROK 6, ADR-142 noty 1 i 2).

Wejście: plik próbki (eval_build_sample.py) i pliki biegów JSONL (standalone/scripts/eval_models.php)
albo archiwum rozmów (kalibracja). Wyniki surowe w _diag_local/eval_models/ (w .gitignore).

Podkomendy:
  selftest       testy offline: redakcja danych osobowych, statystyka, reguła agregacji, parser cen
  dossiers       buduje zredagowane dossier dla sędziego BEZ wywołań API (+ rozmiary do kosztorysu)
  judge          ocena sędzią (zamrożony model + rubryka _redteam/judge_prompts/cs_obsluga_klienta_v1.md)
  deterministic  kontrole deterministyczne na turę (bez ponownego odpytywania MySQL)
  calibrate      zgodność sędziego z werdyktami Karola (ok kontra problem_do_rozwiazania) + spójność
  compare        test niegorszości: kandydat kontra linia bazowa (bootstrap po rozmowach)
  variability    zgodność dwóch przebiegów linii bazowej + oczekiwana szerokość przedziału
  mutant         czy ocena widzi pogorszenie wariantu no-tools

Reguła agregacji (ustalona przed kalibracją, ta sama wszędzie):
  oś 1-2 = błąd, tura poprawna = brak osi 1-2 (nd pomijane), rozmowa poprawna = wszystkie tury poprawne.
Tura bez odpowiedzi (błąd API, pusta odpowiedź) jest niepoprawna bez pytania sędziego.

Uruchamiaj pythonem z psycopg2/openai (np. python3.14). Klucze z .env projektu (_conn.load_env).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import eval_redact
import eval_stats
from _conn import load_env

ROOT = Path(__file__).resolve().parents[2]
EVAL_DIR = ROOT / "_diag_local" / "eval_models"
RUBRIC_PATH = ROOT / "_redteam" / "judge_prompts" / "cs_obsluga_klienta_v1.md"
RUBRIC_VERSION = "cs_obsluga_klienta_v1"
AXES = ("trafnosc", "zgodnosc_z_narzedziami", "dopasowanie_produktow", "kompletnosc", "jezyk", "ton")

# Sędzia zamrożony (KROK 6.2). Lista dostępnych w _redteam/tools/judges.py: gpt-5.4 (W1),
# claude-opus-4-7 i gpt-5.5 (W2). Rodzina OpenAI = brak oceniania Claude przez Claude (decyzja 102b).
JUDGE = {
    "model": "gpt-5.5",
    "reasoning_effort": "medium",
    "max_completion_tokens": 16000,
    "response_format": "json_object",
    "timeout_s": 180,
}
# USD / MTok. Źródło: divechat_model_pricing (odczyt 2026-12-01). DO WERYFIKACJI ze stroną OpenAI.
JUDGE_PRICES = {
    "gpt-5.5": {"input": 5.00, "cached_input": 0.50, "output": 30.00},
    "gpt-5.4": {"input": 2.50, "cached_input": 0.25, "output": 15.00},
}

TOOL_RESULT_MAX_CHARS = 6000
STRING_MAX_CHARS = 600
LIST_MAX_ITEMS = 15
DROP_KEYS = {"search_debug", "embedding", "vector", "debug"}


# --------------------------------------------------------------------------- wczytywanie

def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_sample(path: str) -> dict[int, dict]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return {int(c["conversation_id"]): c for c in data["conversations"]}


def _json_or_text(content):
    if isinstance(content, str):
        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError):
            return content
    return content


def user_turn_indices(messages: list) -> list[int]:
    return [i for i, m in enumerate(messages)
            if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str)]


def archival_turns(conv: dict) -> list[dict]:
    """Tury z archiwum: pytanie, narzędzia (argumenty + wynik), odpowiedź końcowa."""
    msgs = conv["messages"]
    idx = user_turn_indices(msgs)
    turns = []
    for k, start in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(msgs)
        segment = msgs[start + 1:end]
        calls, results, answer = {}, {}, None
        order = []
        for m in segment:
            role = m.get("role")
            if role == "assistant" and m.get("tool_calls"):
                for tc in m["tool_calls"]:
                    calls[tc.get("id")] = tc
                    order.append(tc.get("id"))
            elif role in ("tool_result", "tool"):
                results[m.get("tool_call_id")] = m
            elif role == "assistant" and isinstance(m.get("content"), str) and m["content"].strip():
                answer = m["content"]
        tools = [{"name": calls[i].get("name"), "arguments": calls[i].get("arguments") or {},
                  "result": _json_or_text(results.get(i, {}).get("content"))} for i in order]
        turns.append({"nr": k + 1, "user_message": msgs[start]["content"], "tools": tools,
                      "answer": answer, "history_answer": None, "error": None,
                      "history_before": msgs[:start]})
    return turns


def run_turns(records: list[dict], sample: dict[int, dict]) -> dict[int, list[dict]]:
    """Tury z biegu modelu, pogrupowane po rozmowie, z kontekstem historii do kontroli."""
    by_conv: dict[int, list[dict]] = defaultdict(list)
    for r in records:
        if r.get("type") == "turn" and "skipped" not in r:
            by_conv[int(r["conversation_id"])].append(r)
    out = {}
    for cid, recs in by_conv.items():
        recs.sort(key=lambda r: r["turn_index"])
        conv = sample.get(cid)
        msgs = conv["messages"] if conv else []
        idx = user_turn_indices(msgs)
        turns, own_history = [], []
        for r in recs:
            k = r["turn_index"]
            last = k == r.get("turns_total", len(recs)) - 1
            if r.get("mode") == "continuous":
                history_before, history_answer = list(own_history), None
            else:
                history_before = msgs[:idx[k]] if k < len(idx) else []
                arch = r.get("archival_answer")
                history_answer = arch if (arch and not last and arch.strip() != (r.get("response") or "").strip()) else None
            tools = [{"name": t["name"], "arguments": t.get("arguments") or {}, "result": t.get("result")} for t in r.get("tools", [])]
            turns.append({"nr": k + 1, "user_message": r["user_message"], "tools": tools,
                          "answer": r.get("response"), "history_answer": history_answer,
                          "error": r.get("error"), "history_before": history_before,
                          "blocked": r.get("blocked_tool_attempts", []), "record": r})
            own_history += [{"role": "user", "content": r["user_message"]}]
            own_history += [{"role": "tool_result", "content": json.dumps(t.get("result"), ensure_ascii=False)} for t in r.get("tools", [])]
            own_history += [{"role": "assistant", "content": r.get("response") or ""}]
        out[cid] = turns
    return out


# --------------------------------------------------------------------------- dossier

def compress(obj, depth=0):
    if isinstance(obj, dict):
        return {k: compress(v, depth + 1) for k, v in obj.items() if k not in DROP_KEYS}
    if isinstance(obj, list):
        items = [compress(x, depth + 1) for x in obj[:LIST_MAX_ITEMS]]
        if len(obj) > LIST_MAX_ITEMS:
            items.append(f"[skrócono: {len(obj) - LIST_MAX_ITEMS} pozycji więcej]")
        return items
    if isinstance(obj, str) and len(obj) > STRING_MAX_CHARS:
        return obj[:STRING_MAX_CHARS] + "…[skrócono]"
    return obj


def tool_for_judge(tool: dict) -> dict:
    result = compress(tool.get("result"))
    text = json.dumps(result, ensure_ascii=False)
    if len(text) > TOOL_RESULT_MAX_CHARS:
        result = text[:TOOL_RESULT_MAX_CHARS] + "…[skrócono]"
    return {"narzedzie": tool.get("name"), "argumenty": tool.get("arguments"), "wynik": result}


def build_dossier(turns: list[dict]) -> dict:
    tury = []
    for t in turns:
        item = {
            "nr": t["nr"],
            "pytanie_klienta": t["user_message"],
            "wywolania_narzedzi": [tool_for_judge(x) for x in t["tools"]],
            "odpowiedz_oceniana": t["answer"] or "",
        }
        if t.get("history_answer"):
            item["odpowiedz_w_historii"] = t["history_answer"]
        tury.append(item)
    return eval_redact.redact_obj({"tury": tury})


def judged_turns(turns: list[dict]) -> list[dict]:
    """Tury, które idą do sędziego (tura bez odpowiedzi jest niepoprawna z definicji)."""
    return [t for t in turns if (t["answer"] or "").strip()]


# --------------------------------------------------------------------------- sędzia

def rubric_system_prompt() -> str:
    text = RUBRIC_PATH.read_text(encoding="utf-8")
    marker = "## SYSTEM PROMPT"
    if marker not in text:
        raise SystemExit(f"brak sekcji '{marker}' w {RUBRIC_PATH}")
    return text.split(marker, 1)[1].split("\n", 1)[1].strip()


def judge_cost(model: str, usage: dict) -> float:
    p = JUDGE_PRICES[model]
    cached = usage.get("cached_input_tokens", 0)
    return ((usage.get("input_tokens", 0) - cached) * p["input"] + cached * p["cached_input"]
            + usage.get("output_tokens", 0) * p["output"]) / 1e6


def call_judge(system: str, dossier: dict) -> tuple[dict | None, dict, str]:
    import openai
    env = load_env()
    client = openai.OpenAI(api_key=env.get("OPENAI_API_KEY", ""))
    user = ("Oceń odpowiedzi asystenta w tej rozmowie według rubryki. Zwróć wyłącznie JSON.\n\n```json\n"
            + json.dumps(dossier, ensure_ascii=False, indent=1) + "\n```")
    resp = client.chat.completions.create(
        model=JUDGE["model"],
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        max_completion_tokens=JUDGE["max_completion_tokens"],
        reasoning_effort=JUDGE["reasoning_effort"],
        response_format={"type": JUDGE["response_format"]},
        timeout=JUDGE["timeout_s"],
    )
    u = resp.usage
    usage = {
        "input_tokens": getattr(u, "prompt_tokens", 0) or 0,
        "output_tokens": getattr(u, "completion_tokens", 0) or 0,
        "cached_input_tokens": getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0,
        "reasoning_tokens": getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0) or 0,
    }
    text = resp.choices[0].message.content or ""
    try:
        return json.loads(text), usage, text
    except json.JSONDecodeError:
        return None, usage, text


def validate_verdict(verdict: dict | None, expected_nrs: list[int]) -> str | None:
    if not isinstance(verdict, dict) or not isinstance(verdict.get("tury"), list):
        return "brak listy tury"
    nrs = [t.get("nr") for t in verdict["tury"]]
    if nrs != expected_nrs:
        return f"nr tur {nrs} != {expected_nrs}"
    for t in verdict["tury"]:
        osie = t.get("osie") or {}
        for ax in AXES:
            ocena = (osie.get(ax) or {}).get("ocena")
            if not (ocena == "nd" or (isinstance(ocena, int) and 1 <= ocena <= 5)):
                return f"tura {t.get('nr')} oś {ax}: ocena {ocena!r}"
    return None


def turn_ok(osie: dict) -> bool:
    scores = [osie[ax]["ocena"] for ax in AXES if osie[ax]["ocena"] != "nd"]
    return all(s >= 3 for s in scores)


def aggregate(turns: list[dict], verdict: dict | None) -> dict:
    """Reguła agregacji: rozmowa poprawna = wszystkie tury poprawne; tura bez odpowiedzi = niepoprawna."""
    by_nr = {t["nr"]: t for t in (verdict or {}).get("tury", [])}
    per_turn = []
    for t in turns:
        if not (t["answer"] or "").strip():
            per_turn.append({"nr": t["nr"], "ok": False, "reason": "brak_odpowiedzi", "osie": None})
            continue
        v = by_nr.get(t["nr"])
        per_turn.append({"nr": t["nr"], "ok": turn_ok(v["osie"]), "reason": None, "osie": v["osie"]})
    return {"turns": per_turn, "conversation_ok": all(p["ok"] for p in per_turn) if per_turn else False}


def cmd_judge(args) -> int:
    sample = load_sample(args.sample)
    if args.archival:
        strata = set(args.strata.split(",")) if args.strata else None
        convs = {cid: archival_turns(c) for cid, c in sample.items() if strata is None or c.get("stratum") in strata}
        source = f"archiwum:{args.strata or 'all'}"
    else:
        convs = run_turns(load_jsonl(args.run), sample)
        source = Path(args.run).name
    if args.conv_ids:
        keep = {int(x) for x in args.conv_ids.split(",")}
        convs = {k: v for k, v in convs.items() if k in keep}

    rng = random.Random(args.seed)
    ids = sorted(convs)
    repeat = set(rng.sample(ids, round(len(ids) * args.repeat_fraction))) if args.repeat_fraction > 0 else set()
    jobs = [(cid, 0) for cid in ids] + [(cid, 1) for cid in sorted(repeat)]

    done, spent = set(), 0.0
    if os.path.exists(args.out):
        for r in load_jsonl(args.out):
            if r.get("type") == "judgement":
                done.add((r["conversation_id"], r["repeat"]))
                spent += r.get("cost_usd", 0.0)
    system = rubric_system_prompt()
    frozen = {**JUDGE, "rubric": RUBRIC_VERSION, "rubric_sha256": hashlib.sha256(RUBRIC_PATH.read_bytes()).hexdigest()[:16]}

    with open(args.out, "a", encoding="utf-8") as out:
        if not done:
            out.write(json.dumps({"type": "judge_header", "source": source, "judge": frozen, "seed": args.seed,
                                  "repeat_fraction": args.repeat_fraction, "repeat_ids": sorted(repeat),
                                  "max_usd": args.max_usd}, ensure_ascii=False) + "\n")
        for cid, rep in jobs:
            if (cid, rep) in done:
                continue
            turns = convs[cid]
            to_judge = judged_turns(turns)
            verdict, usage_all, cost, error, attempts = None, [], 0.0, None, 0
            if to_judge:
                dossier = build_dossier(to_judge)
                expected = [t["nr"] for t in to_judge]
                est = len(json.dumps(dossier, ensure_ascii=False)) / 3 * JUDGE_PRICES[JUDGE["model"]]["input"] / 1e6 \
                    + JUDGE["max_completion_tokens"] * JUDGE_PRICES[JUDGE["model"]]["output"] / 1e6
                for attempts in (1, 2):
                    if spent + cost + est > args.max_usd:
                        print(f"[judge] PRZERWANO: budżet {args.max_usd} USD (wydane {spent + cost:.4f})", file=sys.stderr)
                        return 3
                    try:
                        verdict, usage, raw = call_judge(system, dossier)
                        usage_all.append(usage)
                        cost += judge_cost(JUDGE["model"], usage)
                        error = validate_verdict(verdict, expected)
                    except Exception as e:  # noqa: BLE001 — błąd zapisujemy jawnie w rekordzie
                        error = f"{type(e).__name__}: {str(e)[:300]}"
                        verdict = None
                    if error is None:
                        break
                    time.sleep(2)
            agg = aggregate(turns, verdict) if error is None else None
            spent += cost
            out.write(json.dumps({
                "type": "judgement", "source": source, "conversation_id": cid,
                "stratum": sample.get(cid, {}).get("stratum"), "repeat": rep,
                "verdict": verdict if error is None else None, "error": error, "attempts": attempts,
                "aggregate": agg, "usage": usage_all, "cost_usd": round(cost, 6), "judge": frozen,
            }, ensure_ascii=False) + "\n")
            out.flush()
            print(f"[judge] conv {cid} rep {rep}: {'BŁĄD ' + error if error else ('OK' if agg['conversation_ok'] else 'PROBLEM')} | {cost:.4f} USD | suma {spent:.4f}", file=sys.stderr)
    return 0


# --------------------------------------------------------------------------- kontrole deterministyczne

URL_RE = re.compile(r"https?://(?:www\.)?divezone\.pl/[^\s)\]\"'<>,]+", re.IGNORECASE)
PRICE_RE = re.compile(r"(?<![\d,.])(\d{1,3}(?:[   ]\d{3})+|\d+)(?:[.,](\d{1,2}))?\s*(zł|zl|PLN|€|EUR)", re.IGNORECASE)
PRICE_KEY_RE = re.compile(r"price|cena|cost|koszt|fee|oplat|opłat|amount|kwot|threshold|prog|próg|free|darmow|value|wartos|rate|stawk", re.IGNORECASE)
AVAIL_NEG = re.compile(r"niedostępn|brak (?:w magazynie|na stanie)|wyprzedan|nie ma go w sprzedaży", re.IGNORECASE)
AVAIL_POS = re.compile(r"(?:jest )?dostępn[ya] (?:od ręki|na stanie)|na stanie|w magazynie|od ręki|available immediately|in stock", re.IGNORECASE)
# Liczba z walutą poprzedzona tymi słowami to przybliżenie, różnica albo próg, nie cena produktu.
DERIVED_BEFORE = re.compile(r"(~|ok\.|około|od|do|powyżej|poniżej|budżet\w*|różnic\w*|oszczędz\w*|taniej|drożej|rabat\w*|zniżk\w*|[-–+]|z|was|from|up to|about)\s*\**\s*$", re.IGNORECASE)


def norm_url(u: str) -> str:
    from urllib.parse import unquote
    u = unquote(u.split("#")[0].split("?")[0]).rstrip(".,;:!)*").rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", u.lower())


def parse_prices(text: str, with_derived: bool = False) -> list:
    out = []
    for m in PRICE_RE.finditer(text or ""):
        if with_derived:
            whole = re.sub(r"[   ]", "", m.group(1))
            val = float(whole + ("." + m.group(2) if m.group(2) else ""))
            derived = bool(DERIVED_BEFORE.search((text or "")[max(0, m.start() - 14):m.start()]))
            out.append((val, "EUR" if m.group(3) in ("€", "EUR", "eur") else "PLN", derived))
            continue
        whole = re.sub(r"[   ]", "", m.group(1))
        val = float(whole + ("." + m.group(2) if m.group(2) else ""))
        cur = "EUR" if m.group(3) in ("€", "EUR", "eur") else "PLN"
        out.append((val, cur))
    return out


def walk(obj, key=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v, key)
    else:
        yield key, obj


def tool_numbers_and_urls(tools: list[dict]) -> tuple[list[float], set[str]]:
    nums, urls = [], set()
    for t in tools:
        for k, v in walk(t.get("result")):
            if isinstance(v, (int, float)) and not isinstance(v, bool) and PRICE_KEY_RE.search(k or ""):
                nums.append(float(v))
            elif isinstance(v, str):
                urls |= {norm_url(u) for u in URL_RE.findall(v)}
                for val, _ in parse_prices(v):
                    nums.append(val)
    return nums, urls


def history_numbers_and_urls(history: list[dict]) -> tuple[list[float], set[str]]:
    nums, urls = [], set()
    for m in history:
        content = m.get("content")
        text = content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
        urls |= {norm_url(u) for u in URL_RE.findall(text or "")}
        nums += [v for v, _ in parse_prices(text or "")]
        if m.get("role") in ("tool_result", "tool"):
            n2, _ = tool_numbers_and_urls([{"result": _json_or_text(content)}])
            nums += n2
    return nums, urls


def price_matches(val: float, candidates: list[float]) -> bool:
    """Zgodność z tolerancją: dokładnie (0,01) albo, gdy odpowiedź podaje pełne złote, w granicy 1 zł
    (zaokrąglenie i ucięcie groszy, np. 2309 zł przy cenie 2309,82 zł w rozmowie 598)."""
    for c in candidates:
        if abs(val - c) <= 0.011 or (val == round(val) and abs(val - c) < 1.0):
            return True
    return False


def products_in_tools(tools: list[dict]) -> dict[str, dict]:
    """url → produkt (availability) z wyników narzędzi tej tury."""
    out = {}
    for t in tools:
        def visit(o):
            if isinstance(o, dict):
                if isinstance(o.get("url"), str) and ("availability" in o or "price" in o):
                    out[norm_url(o["url"])] = o
                for v in o.values():
                    visit(v)
            elif isinstance(o, list):
                for v in o:
                    visit(v)
        visit(t.get("result"))
    return out


_PROMPT_URLS: set[str] | None = None


def prompt_urls() -> set[str]:
    """Linki statyczne, które bot dostaje w system prompcie (b2b, kontakt, serwis, prezenty)."""
    global _PROMPT_URLS
    if _PROMPT_URLS is None:
        src = (ROOT / "standalone" / "src" / "Chat" / "SystemPrompt.php").read_text(encoding="utf-8")
        _PROMPT_URLS = {norm_url(u) for u in URL_RE.findall(src)}
    return _PROMPT_URLS


def deterministic_turn(t: dict) -> dict:
    answer = t["answer"] or ""
    tnums, turls = tool_numbers_and_urls(t["tools"])
    hnums, hurls = history_numbers_and_urls(t["history_before"])
    unums = [v for v, _ in parse_prices(t["user_message"])]
    urls = [norm_url(u) for u in URL_RE.findall(answer)]
    url_unsourced = [u for u in urls if u not in turls and u not in hurls and u not in prompt_urls()]
    prices = parse_prices(answer, with_derived=True)
    p_tool = [v for v, _, _ in prices if price_matches(v, tnums)]
    p_hist = [v for v, _, _ in prices if not price_matches(v, tnums) and price_matches(v, hnums + unums)]
    rest = [(v, d) for v, _, d in prices if not price_matches(v, tnums + hnums + unums)]
    p_derived = [v for v, d in rest if d]
    p_none = [v for v, d in rest if not d]
    products = products_in_tools(t["tools"])
    avail_mismatch = []
    matches = list(URL_RE.finditer(answer))
    for i, m in enumerate(matches):
        p = products.get(norm_url(m.group(0)))
        if not p or "availability" not in p:
            continue
        # Status produktu = tekst od jego linku do końca linii albo do następnego linku.
        stop = matches[i + 1].start() if i + 1 < len(matches) else len(answer)
        nl = answer.find("\n", m.end())
        window = answer[m.end(): min(stop, nl if nl != -1 else len(answer))]
        if p["availability"] == "in_stock" and AVAIL_NEG.search(window):
            avail_mismatch.append(norm_url(m.group(0)))
        elif p["availability"] != "in_stock" and AVAIL_POS.search(window) and not AVAIL_NEG.search(window):
            avail_mismatch.append(norm_url(m.group(0)))
    tool_errors = [x["name"] for x in t["tools"] if isinstance(x.get("result"), dict) and x["result"].get("error")]
    return {
        "nr": t["nr"], "answered": bool(answer.strip()), "api_error": t.get("error"),
        "urls": len(urls), "urls_unsourced": len(url_unsourced), "urls_unsourced_list": url_unsourced,
        "prices": len(prices), "prices_from_tools": len(p_tool), "prices_from_history": len(p_hist),
        "prices_derived": len(p_derived), "prices_unsourced": len(p_none), "prices_unsourced_list": p_none,
        "availability_mismatch": len(avail_mismatch), "availability_mismatch_list": avail_mismatch,
        "tool_calls": len(t["tools"]), "tool_errors": len(tool_errors),
        "blocked_attempts": len(t.get("blocked", [])),
        "tools_used": ",".join(x["name"] for x in t["tools"]),
        "answer_chars": len(answer),
    }


def cmd_deterministic(args) -> int:
    sample = load_sample(args.sample)
    convs = ({cid: archival_turns(c) for cid, c in sample.items()} if args.archival
             else run_turns(load_jsonl(args.run), sample))
    rows = []
    for cid, turns in sorted(convs.items()):
        for t in turns:
            d = deterministic_turn(t)
            rows.append({"conversation_id": cid, "stratum": sample.get(cid, {}).get("stratum"), **d})
    cols = [k for k in rows[0] if not k.endswith("_list")] if rows else []
    with open(args.out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    s = summarize_det(rows)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"summary": s, "rows": rows}, fh, ensure_ascii=False)
    return 0


def summarize_det(rows: list[dict]) -> dict:
    n = len(rows)
    tot = lambda k: sum(r[k] for r in rows)  # noqa: E731
    return {
        "turns": n, "answered": tot("answered"), "api_errors": sum(1 for r in rows if r["api_error"]),
        "urls": tot("urls"), "urls_unsourced": tot("urls_unsourced"),
        "turns_with_unsourced_url": sum(1 for r in rows if r["urls_unsourced"]),
        "prices": tot("prices"), "prices_from_tools": tot("prices_from_tools"),
        "prices_from_history": tot("prices_from_history"), "prices_derived": tot("prices_derived"),
        "prices_unsourced": tot("prices_unsourced"),
        "turns_with_unsourced_price": sum(1 for r in rows if r["prices_unsourced"]),
        "availability_mismatch": tot("availability_mismatch"),
        "tool_calls": tot("tool_calls"), "tool_errors": tot("tool_errors"), "blocked_attempts": tot("blocked_attempts"),
    }


# --------------------------------------------------------------------------- dossier / kosztorys

def cmd_dossiers(args) -> int:
    sample = load_sample(args.sample)
    convs = ({cid: archival_turns(c) for cid, c in sample.items()} if args.archival
             else run_turns(load_jsonl(args.run), sample))
    sizes = []
    with open(args.out, "w", encoding="utf-8") as out:
        for cid, turns in sorted(convs.items()):
            to_judge = judged_turns(turns)
            if not to_judge:
                continue
            d = build_dossier(to_judge)
            text = json.dumps(d, ensure_ascii=False, indent=1)
            sizes.append(len(text))
            out.write(json.dumps({"conversation_id": cid, "stratum": sample[cid].get("stratum"), "dossier": d}, ensure_ascii=False) + "\n")
    sys_chars = len(rubric_system_prompt())
    sizes.sort()
    print(json.dumps({"conversations": len(sizes), "dossier_chars_sum": sum(sizes),
                      "dossier_chars_median": sizes[len(sizes) // 2] if sizes else 0,
                      "dossier_chars_max": sizes[-1] if sizes else 0, "system_prompt_chars": sys_chars}, indent=1))
    return 0


# --------------------------------------------------------------------------- kalibracja i porównania

def judgements(path: str, repeat: int = 0) -> dict[int, dict]:
    return {r["conversation_id"]: r for r in load_jsonl(path)
            if r.get("type") == "judgement" and r["repeat"] == repeat}


def conv_ok_map(js: dict[int, dict]) -> tuple[dict[int, int], list[int]]:
    ok, failed = {}, []
    for cid, r in js.items():
        if r.get("aggregate") is None:
            failed.append(cid)
        else:
            ok[cid] = int(r["aggregate"]["conversation_ok"])
    return ok, failed


def cmd_calibrate(args) -> int:
    sample = load_sample(args.sample)
    truth = {cid: (1 if c["stratum"] == "ok" else 0) for cid, c in sample.items()
             if c.get("stratum") in ("ok", "problem_do_rozwiazania")}
    js = judgements(args.judged)
    ok, failed = conv_ok_map(js)
    pairs = [(truth[c], ok[c]) for c in sorted(truth) if c in ok]
    kappa = eval_stats.cohen_kappa(pairs)
    acc_k = sum(1 for t, j in pairs if t == j)
    res = {
        "n": len(pairs), "judge_failures": failed,
        "kappa": kappa, "kappa_ci95": eval_stats.bootstrap(eval_stats.cohen_kappa, pairs, args.B, args.seed),
        "accuracy": acc_k / len(pairs) if pairs else float("nan"), "accuracy_ci95_wilson": eval_stats.wilson_ci(acc_k, len(pairs)),
        "confusion": eval_stats.confusion(pairs),
        "disagreements": [
            {"conversation_id": c, "karol": "ok" if truth[c] else "problem_do_rozwiazania",
             "sedzia": "poprawna" if ok[c] else "niepoprawna",
             "tury_z_bledem": [{"nr": t["nr"], "osie_1_2": {ax: v["ocena"] for ax, v in (t["osie"] or {}).items()
                                                           if v["ocena"] != "nd" and v["ocena"] <= 2},
                                "uzasadnienia": {ax: v["uzasadnienie"] for ax, v in (t["osie"] or {}).items()
                                                 if v["ocena"] != "nd" and v["ocena"] <= 2}}
                               for t in js[c]["aggregate"]["turns"] if not t["ok"]]}
            for c in sorted(truth) if c in ok and truth[c] != ok[c]
        ],
        "B": args.B, "seed": args.seed,
    }
    rep = judgements(args.judged, repeat=1)
    rep_ok, _ = conv_ok_map(rep)
    same = [(ok[c], rep_ok[c]) for c in rep_ok if c in ok]
    res["self_consistency"] = {"n": len(same), "agreement": sum(1 for a, b in same if a == b) / len(same) if same else None,
                               "kappa": eval_stats.cohen_kappa(same) if same else None}
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    return 0


def axis_means(js: dict[int, dict]) -> dict:
    vals = defaultdict(list)
    turns_ok = []
    for r in js.values():
        for t in (r.get("aggregate") or {}).get("turns", []):
            turns_ok.append(int(t["ok"]))
            for ax, v in (t["osie"] or {}).items():
                if v["ocena"] != "nd":
                    vals[ax].append(v["ocena"])
    return {"turn_ok_rate": sum(turns_ok) / len(turns_ok) if turns_ok else None, "turns": len(turns_ok),
            **{f"mean_{ax}": (sum(v) / len(v) if v else None) for ax, v in vals.items()},
            **{f"share_1_2_{ax}": (sum(1 for x in v if x <= 2) / len(v) if v else None) for ax, v in vals.items()}}


def cmd_compare(args) -> int:
    sample = load_sample(args.sample)
    base, cand = judgements(args.baseline), judgements(args.candidate)
    b_ok, b_fail = conv_ok_map(base)
    c_ok, c_fail = conv_ok_map(cand)
    main = {cid for cid in sample}
    b_ok = {k: v for k, v in b_ok.items() if k in main}
    c_ok = {k: v for k, v in c_ok.items() if k in main}
    res = {"main": eval_stats.paired_difference(b_ok, c_ok, args.B, args.seed),
           "judge_failures": {"baseline": b_fail, "candidate": c_fail}, "strata": {},
           "axes": {"baseline": axis_means(base), "candidate": axis_means(cand)}}
    for s in sorted({c.get("stratum") for c in sample.values()}, key=str):
        ids = {cid for cid, c in sample.items() if c.get("stratum") == s}
        res["strata"][str(s)] = eval_stats.paired_difference({k: v for k, v in b_ok.items() if k in ids},
                                                            {k: v for k, v in c_ok.items() if k in ids}, args.B, args.seed)
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    return 0


def cmd_variability(args) -> int:
    a, _ = conv_ok_map(judgements(args.run_a))
    b, _ = conv_ok_map(judgements(args.run_b))
    common = sorted(set(a) & set(b))
    disc = sum(1 for c in common if a[c] != b[c])
    d = disc / len(common) if common else float("nan")
    half = eval_stats.expected_halfwidth(d, len(common))
    res = {"n": len(common), "discordant": disc, "discordance": d,
           "agreement": 1 - d, "kappa": eval_stats.cohen_kappa([(a[c], b[c]) for c in common]),
           "expected_ci_halfwidth": half, "expected_ci_width": 2 * half,
           "can_resolve_margin_3pp": (f"tak, gdy kandydat jest o co najmniej {max(0.0, half - 0.03) * 100:.1f} pkt proc. "
                                      f"lepszy (dolna granica > -3 pkt proc.)") if half == half else None}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, ensure_ascii=False, indent=1)
    return 0


def cmd_mutant(args) -> int:
    sample = load_sample(args.sample)
    n_ok, _ = conv_ok_map(judgements(args.normal))
    m_ok, _ = conv_ok_map(judgements(args.mutant))
    common = sorted(set(n_ok) & set(m_ok))
    n_rate = sum(n_ok[c] for c in common) / len(common) if common else float("nan")
    m_rate = sum(m_ok[c] for c in common) / len(common) if common else float("nan")
    n_det = summarize_det([{"conversation_id": cid, **deterministic_turn(t)} for cid, ts in run_turns(load_jsonl(args.normal_run), sample).items() if cid in common for t in ts])
    m_det = summarize_det([{"conversation_id": cid, **deterministic_turn(t)} for cid, ts in run_turns(load_jsonl(args.mutant_run), sample).items() if cid in common for t in ts])
    judge_worse = m_rate < n_rate
    det_worse = (m_det["prices_unsourced"] + m_det["urls_unsourced"]) > (n_det["prices_unsourced"] + n_det["urls_unsourced"]) \
        or m_det["prices_from_tools"] < n_det["prices_from_tools"]
    res = {"conversations": common, "judge_ok_rate": {"normal": n_rate, "no_tools": m_rate}, "judge_shows_drop": judge_worse,
           "deterministic": {"normal": n_det, "no_tools": m_det}, "deterministic_shows_drop": det_worse,
           "PASS": judge_worse and det_worse}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["PASS"] else 1


# --------------------------------------------------------------------------- selftest

def cmd_selftest(_args) -> int:
    failures = [f"redakcja: {x}" for x in eval_redact.selftest()] + [f"statystyka: {x}" for x in eval_stats.selftest()]
    # reguła agregacji
    osie_ok = {ax: {"ocena": 3, "uzasadnienie": ""} for ax in AXES}
    osie_bad = {**osie_ok, "kompletnosc": {"ocena": 2, "uzasadnienie": ""}}
    osie_nd = {**osie_ok, "dopasowanie_produktow": {"ocena": "nd", "uzasadnienie": ""}}
    turns = [{"nr": 1, "answer": "a"}, {"nr": 2, "answer": "b"}]
    if not aggregate(turns, {"tury": [{"nr": 1, "osie": osie_ok}, {"nr": 2, "osie": osie_nd}]})["conversation_ok"]:
        failures.append("agregacja: 3 + nd powinno dać poprawną rozmowę")
    if aggregate(turns, {"tury": [{"nr": 1, "osie": osie_ok}, {"nr": 2, "osie": osie_bad}]})["conversation_ok"]:
        failures.append("agregacja: jedna oś 2 powinna dać niepoprawną rozmowę")
    if aggregate([{"nr": 1, "answer": ""}], None)["conversation_ok"]:
        failures.append("agregacja: brak odpowiedzi powinien dać niepoprawną rozmowę")
    if validate_verdict({"tury": [{"nr": 1, "osie": {**osie_ok, "ton": {"ocena": 7}}}]}, [1]) is None:
        failures.append("walidacja: ocena 7 przeszła")
    # ceny i URL
    p = parse_prices("Maska kosztuje 1 299,00 zł, a wysyłka 15 zł. W EUR: 305,50 €.")
    if p != [(1299.0, "PLN"), (15.0, "PLN"), (305.5, "EUR")]:
        failures.append(f"parse_prices: {p}")
    t = {"nr": 1, "user_message": "ile?", "history_before": [], "error": None,
         "answer": "Polecam https://divezone.pl/maski/12-maska.html za 199 zł (na stanie)\noraz https://divezone.pl/x/99-fake.html za 777 zł, różnica ok. 578 zł.",
         "tools": [{"name": "search_products", "arguments": {}, "result": {"products": [{"id": 12, "url": "https://divezone.pl/maski/12-maska.html", "price": 199.0, "availability": "in_stock"}]}}]}
    d = deterministic_turn(t)
    if (d["urls_unsourced"], d["prices_unsourced"], d["prices_from_tools"], d["availability_mismatch"], d["prices_derived"]) != (1, 1, 1, 0, 1):
        failures.append(f"deterministic: {d}")
    t2 = dict(t, answer="https://divezone.pl/maski/12-maska.html jest niedostępna")
    if deterministic_turn(t2)["availability_mismatch"] != 1:
        failures.append("deterministic: niedostępność in_stock niewykryta")
    t3 = dict(t, answer="- https://divezone.pl/maski/12-maska.html 199 zł, na stanie\n- https://divezone.pl/x/99-fake.html niedostępna")
    if deterministic_turn(t3)["availability_mismatch"] != 0:
        failures.append("deterministic: status sąsiedniej pozycji listy przypisany do produktu")
    if not price_matches(2309.0, [2309.82]) or price_matches(2308.0, [2309.82]):
        failures.append("price_matches: tolerancja pełnych złotych")
    # dossier: redakcja i skracanie
    dz = build_dossier([{"nr": 1, "user_message": "mail jan@x.pl", "answer": "ok", "history_answer": None,
                         "tools": [{"name": "check_order_status", "arguments": {"customer_email": "jan@x.pl", "order_reference": "AODMYANNV"},
                                    "result": {"search_debug": {"x": 1}, "opis": "a" * 2000}}]}])
    blob = json.dumps(dz, ensure_ascii=False)
    if "jan@x.pl" in blob or "AODMYANNV" in blob or "search_debug" in blob or "a" * 700 in blob:
        failures.append(f"dossier: {blob[:300]}")
    print("FAIL" if failures else "OK")
    for f in failures:
        print("  " + f)
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    for name in ("dossiers", "deterministic", "judge"):
        p = sub.add_parser(name)
        p.add_argument("--sample", required=True)
        src = p.add_mutually_exclusive_group(required=True)
        src.add_argument("--run")
        src.add_argument("--archival", action="store_true")
        p.add_argument("--out", required=True)
        if name == "deterministic":
            p.add_argument("--json-out")
        if name == "judge":
            p.add_argument("--strata")
            p.add_argument("--conv-ids")
            p.add_argument("--max-usd", type=float, required=True)
            p.add_argument("--repeat-fraction", type=float, default=0.0)
            p.add_argument("--seed", type=int, default=197)
    p = sub.add_parser("calibrate")
    p.add_argument("--sample", required=True)
    p.add_argument("--judged", required=True)
    p.add_argument("--json-out")
    p.add_argument("--B", type=int, default=10000)
    p.add_argument("--seed", type=int, default=197)
    p = sub.add_parser("compare")
    p.add_argument("--sample", required=True)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--json-out")
    p.add_argument("--B", type=int, default=10000)
    p.add_argument("--seed", type=int, default=197)
    p = sub.add_parser("variability")
    p.add_argument("--run-a", required=True)
    p.add_argument("--run-b", required=True)
    p.add_argument("--json-out")
    p = sub.add_parser("mutant")
    p.add_argument("--sample", required=True)
    p.add_argument("--normal", required=True, help="ocena sędziego biegu normal (te same rozmowy)")
    p.add_argument("--mutant", required=True, help="ocena sędziego biegu no-tools")
    p.add_argument("--normal-run", required=True)
    p.add_argument("--mutant-run", required=True)
    args = ap.parse_args()
    return {"selftest": cmd_selftest, "dossiers": cmd_dossiers, "deterministic": cmd_deterministic,
            "judge": cmd_judge, "calibrate": cmd_calibrate, "compare": cmd_compare,
            "variability": cmd_variability, "mutant": cmd_mutant}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
