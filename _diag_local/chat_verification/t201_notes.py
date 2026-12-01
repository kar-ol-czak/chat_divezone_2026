#!/usr/bin/env python3
"""
t201_notes.py — kategorie problemów z notatek recenzentów (CHAT-T-201, KROK 5). Bez wywołań API.

Notatki z rozmów włączonych do analizy (conv_aux.json), bez znaczników testów.
Notatki automatyczne ([AUTO]) liczone osobno. Kategorie: reguły słów kluczowych, notatka może mieć kilka
kategorii. Dopisy zamykające ("ZAMKNIETE...", "[architekt ...]", "[zamkniete przez Claude ...]") odcinane
przed klasyfikacją, żeby opis naprawy nie zmieniał kategorii problemu. Cytaty: redact_text, maks. 140 znaków.
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict

from eval_redact import redact_text

CATS = [
    ("przerwana_rozmowa_brak_odpowiedzi", r"nie posz[łl]a dalej|dalszego ci[ąa]gu|nie kontynuowa[łl]|niepoci[ąa]gni[ęe]t|urwana|brak informacji, nale"),
    ("jezyk_i_waluta", r"angiel|niemieck|po polsku|j[ęe]zyk|\beuro\b|\beur\b|z[łl]ot[óo]wk|/en\b"),
    ("brak_linku_b2b_serwis", r"b2b|instruktor|stron[aęy] serwis|cennn?ik serwisu|link d"),
    ("wysylka_odbior_kraje", r"paczkomat|wysy[łl]k|wysy[łl]am|dostaw|kurier|\bdpd\b|inpost|unii europejskiej|szwajcari|hiszpani"),
    ("niewlasciwy_dobor_produktu", r"polec|sugeru|propon|bud[żz]et|zestaw|premium|popularn|w pierwszej kolejno|trudnodost|zasypa|torb|maresy"),
    ("nie_znalazl_istniejacego_produktu", r"nie odnalaz|nie znalaz|wyst[ęe]puje jak najbardziej|mamy suche|mamy divevolk|zapewne pyta[łl] o|bateri|nie da[łl] rady zaproponowa"),
    ("warianty_rozmiary_kolory", r"rozmiar|kolor|kombinac|wariant|w koszyku widzi"),
    ("bledne_fakty_specyfikacja_rabat", r"rabat|transmiter|r[óo][żz]ne produkty|monolit|gwint|dotykow|nie ma transmitera|ma obs[łl]ug|zwyk[łl]y w[ąa][żz]|nie powinien by[ćc] uznawany|odzie[żz] termo|w[ąa][żz] pasuje|snorklel|kontekstu"),
    ("dostepnosc_magazyn", r"dost[ęe]pno|magazyn|na zam[óo]wienie|nastanie|na stanie|z p[óo][łl]ki"),
    ("procesy_sklepu_platnosci", r"p[łl]atno|raty|anulowan|divemaster|montujemy|odbi[óo]r osobisty|dane sprzeda"),
    ("forma_ton_dlugosc", r"frustrac|za grubo|wyk[łl]ad|rozpisa[łl]|do klikni[ęe]cia|aktualn[ąa] cen[ęe]|wait, that|przeformu[łl]owan|najwa[żz]niejszy test|doprecyzowa[ćc] intencj"),
    ("bledne_zrozumienie_pytania", r"pytanie chyba|chbya|przypisa[łl]|nie zrozumia[łl]|za[łl]o[żz]y[łl]|na wyrost|chyba pyta[łl]"),
    ("braki_danych_w_sklepie", r"wymiary na stronie|w opisie|w opisach|lista modeli|mie[ćc] rozmiar[óo]wk"),
    ("pomysl_nowa_funkcja", r"pomys[łl]|czy mamy opcj[ęe]|zastanowi[ćc] si[ęe], czy bot|kod[óo]w r[oa]batow|chipy|napisa[ćc] maila"),
]
CUT = re.compile(r"\s*(\|?\s*ZAMKNI[EĘ]TE|\[architekt|\[zamkniete przez|\[nota Claude|\[doprecyzowanie).*$", re.I | re.S)


def main() -> int:
    work, out = sys.argv[1], sys.argv[2]
    raw = json.load(open(os.path.join(work, "raw.json"), encoding="utf-8"))
    aux = json.load(open(os.path.join(work, "conv_aux.json"), encoding="utf-8"))
    counts = defaultdict(Counter)
    quotes = defaultdict(list)
    auto = Counter()
    n_human = 0
    uncats = []
    for r in raw["reviews"]:
        cid = str(r["conversation_id"])
        note = (r["note"] or "").strip()
        if cid not in aux or not note:
            continue
        note = re.sub(r"^\[zamkniete zbiorczo [0-9-]+\]\s*", "", note)
        if "[AUTO]" in note:
            auto[re.sub(r"\s+", " ", note.replace("[AUTO]", "")).strip()[:120]] += 1
            continue
        n_human += 1
        core = CUT.sub("", note).strip() or note
        low = core.lower()
        hit = [name for name, rx in CATS if re.search(rx, low)]
        if not hit:
            hit = ["inne"]
            uncats.append(core[:200])
        v = r["verdict"] or "brak_werdyktu"
        for h in hit:
            counts[h][v] += 1
            counts[h]["_razem"] += 1
            counts[h]["_intent:" + aux[cid]["intent"]] += 1
            if len(core) > 25:
                quotes[h].append((len(hit), redact_text(re.sub(r"\s+", " ", core))[:140]))
    # cytaty: najpierw notatki z jedną kategorią (najbardziej reprezentatywne)
    quotes = {k: [q for _, q in sorted(v, key=lambda x: x[0])] for k, v in quotes.items()}
    rows = []
    for name in [c[0] for c in CATS] + ["inne"]:
        c = counts.get(name)
        if not c:
            continue
        top_int = sorted(((k[8:], v) for k, v in c.items() if k.startswith("_intent:")), key=lambda x: -x[1])[:3]
        rows.append({"kategoria": name, "notatki": c["_razem"], "problem_do_rozwiazania": c["problem_do_rozwiazania"],
                     "problem_rozwiazany": c["problem_rozwiazany"], "ok": c["ok"], "brak_werdyktu": c["brak_werdyktu"],
                     "najczestsze_intencje": "; ".join(f"{k} {v}" for k, v in top_int),
                     "cytat_1": quotes[name][0] if quotes[name] else "",
                     "cytat_2": quotes[name][1] if len(quotes[name]) > 1 else ""})
    with open(os.path.join(out, "05_kategorie_problemow.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(out, "05_notatki_automatyczne.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["tresc_notatki_automatycznej", "rozmowy"])
        for k, v in auto.most_common():
            w.writerow([k, v])
    print("notatki recenzentow:", n_human, "automatyczne:", sum(auto.values()))
    for u in uncats:
        print("INNE:", u)
    return 0


if __name__ == "__main__":
    sys.exit(main())
