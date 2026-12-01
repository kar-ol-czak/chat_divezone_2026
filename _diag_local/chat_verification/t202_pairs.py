#!/usr/bin/env python3
"""
t202_pairs.py — pary do ślepej oceny przez Karola (CHAT-T-202, aneks 1, A3 i A5). Bez API, bez baz.

select  wybór 30 rozmów z próbki głównej PRZED obejrzeniem odpowiedzi kandydata:
        ~20 `ok` i ~10 z problemem (problem_do_rozwiazania + problem_rozwiazany), tylko rozmowy
        do --max-turns tur klienta, warstwowo po intencji (kolejne intencje na zmianę, w intencji
        losowo), ziarno zapisane w pliku wyboru.
html    strona pary.html (jeden plik, bez zewnętrznych zasobów, czytelna na telefonie) i klucz.json:
        para N = rozmowa, w każdej turze wiadomość klienta, pod nią odpowiedź A i B. Przypisanie A/B
        losowe per para (ziarno w kluczu). Bez modelu, werdyktu, notatki i kosztów. Treść przez
        eval_redact.redact_text oraz maskowanie imion po powitaniach i podpisach.
decode  odkodowanie ocen Karola („1A 2B 3= …”) kluczem, liczby wygranych i 95% CI Wilsona dla udziału
        „Haiku nie gorszy” (wygrane + remisy), podział na werdykt i intencję.

Uzycie:
  python3.14 t202_pairs.py select --sample S.json --out sel.json [--seed 202 --n-ok 20 --n-problem 10 --max-turns 3]
  python3.14 t202_pairs.py html --sample S.json --selection sel.json --run R.jsonl --outdir DIR [--seed 2021]
  python3.14 t202_pairs.py decode --key DIR/klucz.json --grades "1A 2B 3= ..." --out wynik.json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict

import eval_redact
import eval_stats
from eval_score import archival_turns, load_jsonl, load_sample, run_turns

GREETING = (r"(?:Dzień dobry|Dzien dobry|Cześć|Czesc|Witam|Witaj|Hej|Pozdrawiam|Pozdrowienia|Dziękuję|Dziekuje|Dzięki|"
            r"Hello|Hi|Dear|Regards|Thanks|Thank you)")
# Imię (i nazwisko) tylko, gdy po nim jest interpunkcja albo koniec linii: „Dzień dobry, Jan.”, „Pozdrawiam\nAnna”.
# „Dzień dobry, Jak mogę…” nie jest imieniem.
NAME_AFTER_GREETING = re.compile(GREETING + r"([,!]?\s+)([A-ZŁŚŻŹĆ][a-ząćęłńóśźż]{2,})(\s+[A-ZŁŚŻŹĆ][a-ząćęłńóśźż]{2,})?(?=\s*(?:[,.!?;:]|$))", re.MULTILINE)
# Słowa po powitaniu, które nie są imionami (zwroty grzecznościowe, początek zdania).
NOT_NAMES = {"Pan", "Pani", "Panie", "Państwo", "Panu", "Państwa", "Mam", "Chciałbym", "Chciałabym", "Szukam", "Czy",
             "Proszę", "Dziękuję", "Jestem", "Interesuje", "Potrzebuję", "Mamy", "Niestety", "Tak", "Nie", "The", "There",
             "Your", "For", "Please", "Thanks", "Sir", "Madam", "Team", "Zespół", "Pozdrawiam", "Bardzo", "Super",
             "Świetnie", "Oto", "Znalazłem", "Znalazłam", "Sprawdziłem", "Sprawdziłam", "Dobrze", "Jasne", "Rozumiem",
             "Przepraszamy", "Przykro", "Witam", "Serdecznie", "Wszystkiego", "Miłego", "Udanych", "Za", "Ok", "Okej",
             "Miło", "Yes", "No", "Sure", "Great", "Perfect"}


def mask_names(text: str, hits: list) -> str:
    def repl(m):
        word, second = m.group(2), m.group(3)
        if word in ("Pan", "Pani", "Panie") and second:  # „Dzień dobry Panie Marku,” → imię w wołaczu
            hits.append(second.strip())
            return m.group(0)[: m.start(3) - m.start(0)] + " [imię]"
        if word in NOT_NAMES:
            return m.group(0)
        hits.append(word + (second or ""))
        return m.group(0)[: m.start(2) - m.start(0)] + "[imię]" + ("" if second is None else " [nazwisko]")
    return NAME_AFTER_GREETING.sub(repl, text)


def clean(text: str, hits: list) -> str:
    return mask_names(eval_redact.redact_text(text or ""), hits)


def md_to_html(text: str) -> str:
    """Minimalny markdown odpowiedzi czatu: pogrubienie, linki (klikalne, nic nie jest ładowane), listy, akapity."""
    t = html.escape(text)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" rel="noreferrer noopener" target="_blank">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<i>\1</i>", t)
    lines, out, in_list = t.split("\n"), [], False
    for line in lines:
        m = re.match(r"\s*(?:[-•*]|\d+\.)\s+(.*)", line)
        if m:
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{m.group(1)}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        out.append(f"<p>{line}</p>" if line.strip() else "")
    if in_list:
        out.append("</ul>")
    return "\n".join(x for x in out if x)


def cmd_select(args) -> int:
    sample = load_sample(args.sample)
    rng = random.Random(args.seed)
    groups = {"ok": ("ok",), "problem": ("problem_do_rozwiazania", "problem_rozwiazany")}
    want = {"ok": args.n_ok, "problem": args.n_problem}
    picked = []
    for g, strata in groups.items():
        pool = defaultdict(list)
        for cid, c in sorted(sample.items()):
            if c["stratum"] in strata and c["user_turns"] <= args.max_turns:
                pool[c["intent"]].append(cid)
        for v in pool.values():
            rng.shuffle(v)
        intents = sorted(pool)
        rng.shuffle(intents)
        chosen = []
        while len(chosen) < want[g] and any(pool.values()):
            for it in intents:
                if pool[it] and len(chosen) < want[g]:
                    chosen.append(pool[it].pop())
        picked += [{"conversation_id": cid, "group": g, "stratum": sample[cid]["stratum"], "intent": sample[cid]["intent"],
                    "user_turns": sample[cid]["user_turns"]} for cid in chosen]
    out = {"seed": args.seed, "rule": f"{args.n_ok} ok + {args.n_problem} problem, do {args.max_turns} tur, warstwowo po intencji",
           "sample_file": os.path.basename(args.sample), "conversations": picked}
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"n": len(picked), "groups": Counter(p["group"] for p in picked),
                      "intents": Counter(p["intent"] for p in picked), "turns": sum(p["user_turns"] for p in picked)},
                     ensure_ascii=False))
    return 0


PAGE_CSS = """
*{box-sizing:border-box}html,body{max-width:100%}
.q,.ans,.intro{overflow-wrap:anywhere;word-break:break-word}code{white-space:normal}
body{font-family:-apple-system,system-ui,Segoe UI,Roboto,sans-serif;margin:0;padding:12px;background:#f4f5f7;color:#1d1f23;line-height:1.45;font-size:16px}
h1{font-size:1.25em;margin:.2em 0 .6em}
.intro{background:#fff;border-radius:10px;padding:12px 14px;margin-bottom:16px;border:1px solid #dde1e6}
.pair{background:#fff;border-radius:10px;padding:10px 12px;margin:0 0 22px;border:1px solid #dde1e6}
.pair h2{font-size:1.1em;margin:.2em 0 .5em;position:sticky;top:0;background:#fff;padding:4px 0}
.turn{margin:10px 0 14px}
.q{background:#e8f0fe;border-radius:8px;padding:8px 10px;margin-bottom:8px;white-space:pre-wrap}
.ans{border-left:4px solid #9aa4b2;padding:4px 10px;margin:6px 0 10px;background:#fafbfc;border-radius:0 8px 8px 0}
.ans.a{border-color:#2f7d32}.ans.b{border-color:#b26a00}
.lbl{font-weight:700;font-size:.9em;margin-bottom:2px}
.ans p{margin:.35em 0}.ans ul{margin:.3em 0 .3em 1.1em;padding:0}
a{color:#1558b0;word-break:break-word}
.none{color:#8a8f98;font-style:italic}
"""


def cmd_html(args) -> int:
    sample = load_sample(args.sample)
    sel = json.load(open(args.selection, encoding="utf-8"))["conversations"]
    cand = run_turns(load_jsonl(args.run), sample)
    rng = random.Random(args.seed)
    order = list(range(len(sel)))
    rng.shuffle(order)  # kolejność par niezależna od warstwy (problemy nie idą na końcu)
    key, parts, name_hits = [], [], []
    for pair_no, idx in enumerate(order, 1):
        s = sel[idx]
        cid = s["conversation_id"]
        arch = archival_turns(sample[cid])
        hk = {t["nr"]: t for t in cand.get(cid, [])}
        if len(hk) != len(arch):
            raise SystemExit(f"rozmowa {cid}: kandydat ma {len(hk)} tur, archiwum {len(arch)} — bieg niekompletny")
        haiku_is_a = rng.random() < 0.5
        key.append({"para": pair_no, "conversation_id": cid, "A": "haiku" if haiku_is_a else "archiwum",
                    "B": "archiwum" if haiku_is_a else "haiku", "stratum": s["stratum"], "group": s["group"],
                    "intent": s["intent"], "user_turns": s["user_turns"]})
        turns_html = []
        for t in arch:
            h = hk[t["nr"]]
            a_txt, b_txt = (h["answer"], t["answer"]) if haiku_is_a else (t["answer"], h["answer"])
            def block(label, cls, txt):
                body = md_to_html(clean(txt, name_hits)) if (txt or "").strip() else '<p class="none">(brak odpowiedzi)</p>'
                return f'<div class="ans {cls}"><div class="lbl">Odpowiedź {label}</div>{body}</div>'
            turns_html.append(f'<div class="turn"><div class="lbl">Klient{" (tura " + str(t["nr"]) + ")" if len(arch) > 1 else ""}</div>'
                              f'<div class="q">{html.escape(clean(t["user_message"], name_hits))}</div>'
                              + block("A", "a", a_txt) + block("B", "b", b_txt) + "</div>")
        parts.append(f'<section class="pair" id="p{pair_no}"><h2>Para {pair_no}</h2>{"".join(turns_html)}</section>')
    intro = ("<div class='intro'><h1>Ocena odpowiedzi czatu: 30 par</h1>"
             "<p>W każdej parze ta sama rozmowa klienta i dwie wersje odpowiedzi asystenta (A i B) w każdej turze. "
             "Oceń całą parę: która wersja lepiej obsłużyła klienta.</p>"
             "<p><b>Odpowiedź w czacie w formacie:</b> <code>1A 2B 3= …</code> (A, B albo = przy remisie). "
             "Opcjonalnie uwaga po parze, np. <code>4B (A podał zły link)</code>.</p>"
             "<p><b>Uwaga:</b> ceny i dostępność w odpowiedziach mogą się różnić, bo jedna z odpowiedzi jest sprzed "
             "tygodni lub miesięcy. Kolejne pytanie klienta było reakcją na tamtą odpowiedź, nie na obie. "
             "Dane osobowe zamaskowane ([email], [imię] i podobne).</p></div>")
    page = (f"<!doctype html><html lang='pl'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<meta name='robots' content='noindex'><title>Ocena par</title><style>{PAGE_CSS}</style></head><body>{intro}"
            + "\n".join(parts) + "</body></html>")
    os.makedirs(args.outdir, exist_ok=True)
    with open(os.path.join(args.outdir, "pary.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    with open(os.path.join(args.outdir, "klucz.json"), "w", encoding="utf-8") as fh:
        json.dump({"seed": args.seed, "run": os.path.basename(args.run), "selection": os.path.basename(args.selection),
                   "pairs": key}, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"pairs": len(key), "haiku_as_A": sum(1 for k in key if k["A"] == "haiku"),
                      "masked_names": name_hits, "html_bytes": len(page.encode())}, ensure_ascii=False))
    return 0


def cmd_decode(args) -> int:
    key = {k["para"]: k for k in json.load(open(args.key, encoding="utf-8"))["pairs"]}
    grades = {}
    for m in re.finditer(r"(\d+)\s*([ABab=])", args.grades):
        p = int(m.group(1))
        if p in grades:
            raise SystemExit(f"para {p} oceniona dwa razy")
        grades[p] = m.group(2).upper()
    missing = sorted(set(key) - set(grades))
    extra = sorted(set(grades) - set(key))
    if extra:
        raise SystemExit(f"oceny dla nieistniejących par: {extra}")
    rows = []
    for p, g in sorted(grades.items()):
        k = key[p]
        outcome = "remis" if g == "=" else ("haiku" if k[g] == "haiku" else "archiwum")
        rows.append({**k, "ocena": g, "wynik": outcome})

    def tally(rs):
        c = Counter(r["wynik"] for r in rs)
        n = len(rs)
        ng = c["haiku"] + c["remis"]
        lo, hi = eval_stats.wilson_ci(ng, n)
        return {"n": n, "haiku": c["haiku"], "archiwum": c["archiwum"], "remis": c["remis"],
                "haiku_nie_gorszy": ng, "udzial": ng / n if n else None, "wilson95": [lo, hi]}

    res = {"brak_ocen": missing, "razem": tally(rows),
           "wg_werdyktu": {s: tally([r for r in rows if r["stratum"] == s]) for s in sorted({r["stratum"] for r in rows})},
           "wg_grupy": {g: tally([r for r in rows if r["group"] == g]) for g in sorted({r["group"] for r in rows})},
           "wg_intencji": {i: tally([r for r in rows if r["intent"] == i]) for i in sorted({r["intent"] for r in rows})},
           "pary": rows}
    json.dump(res, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(res["razem"], ensure_ascii=False))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("select")
    p.add_argument("--sample", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=202)
    p.add_argument("--n-ok", type=int, default=20)
    p.add_argument("--n-problem", type=int, default=10)
    p.add_argument("--max-turns", type=int, default=3)
    p = sub.add_parser("html")
    p.add_argument("--sample", required=True)
    p.add_argument("--selection", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--outdir", required=True)
    p.add_argument("--seed", type=int, default=2021)
    p = sub.add_parser("decode")
    p.add_argument("--key", required=True)
    p.add_argument("--grades", required=True)
    p.add_argument("--out", required=True)
    args = ap.parse_args()
    return {"select": cmd_select, "html": cmd_html, "decode": cmd_decode}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
