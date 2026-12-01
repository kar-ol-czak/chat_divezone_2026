#!/usr/bin/env python3
"""
t202_report_csv.py — zagregowane CSV do raportu CHAT-T-202 (bez treści rozmów). Bez API, bez baz.

Wejście: pliki z _diag_local/eval_models/ (próbki, kalibracja, analiza post hoc, kosztorys, biegi KROK 2).
Wyjście: _reports/CHAT-T-202/*.csv
Uzycie: python3.14 t202_report_csv.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "_diag_local" / "eval_models"
OUT = ROOT / "_reports" / "CHAT-T-202"

# Ręczna klasyfikacja 28 uzasadnień osi zgodnosc_z_narzedziami (ocena 1-2) w rozmowach `ok`
# (t202_calibration.json → disagreements). Klucz: (rozmowa, tura).
TOOL_AXIS_CAUSES = {
    "fakt_sklepu_z_instrukcji_systemowej": [(925, 2), (927, 1), (1224, 2), (1227, 1), (1229, 2), (1476, 1), (1509, 21),
                                            (1513, 2), (1523, 1), (1523, 2), (1531, 1), (1532, 2), (1535, 1), (1539, 10),
                                            (1542, 1), (1544, 1)],
    "szczegol_produktu_spoza_skroconego_wyniku": [(921, 2), (1050, 3), (1221, 2), (1467, 2), (1509, 28), (1509, 29),
                                                  (1525, 2), (1539, 7), (1539, 9)],
    "dostepnosc_niezgodna_z_wynikiem_narzedzia": [(1509, 15), (1509, 17), (1547, 5)],
}


def write(name, header, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


def load(name):
    return json.loads((EVAL / name).read_text(encoding="utf-8"))


def main() -> int:
    samples = {"glowna_sonnet5": load("sample_t202_main.json"), "informacyjna_sonnet46": load("sample_t202_info.json")}
    rows = []
    for kind, s in samples.items():
        c = Counter((x["stratum"], x["intent"]) for x in s["conversations"])
        t = Counter()
        for x in s["conversations"]:
            t[(x["stratum"], x["intent"])] += x["user_turns"]
        rows += [[kind, st, it, n, t[(st, it)]] for (st, it), n in sorted(c.items())]
    write("01_probka_werdykt_intencja.csv", ["probka", "werdykt", "intencja", "rozmowy", "tury_klienta"], rows)

    summ = load("t202_sample_summary.json")
    rej = [["informacyjna_sonnet46", r["conversation_id"], r["stratum"], r["reason"]] for r in summ["sample_t202_info.json"]["rejected"]]
    rej += [["inna_epoka_lub_brak_modelu", r["conversation_id"], r["stratum"], r["reason"]] for r in summ["other_epochs"]]
    write("02_wykluczenia.csv", ["grupa", "rozmowa", "werdykt", "powod"], rej)

    cal = load("t202_calibration.json")
    write("03_kalibracja.csv", ["miara", "wartosc", "ci95_dol", "ci95_gora"], [
        ["n_rozmow", cal["n"], "", ""],
        ["kappa", round(cal["kappa"], 4), round(cal["kappa_ci95"][0], 4), round(cal["kappa_ci95"][1], 4)],
        ["trafnosc", round(cal["accuracy"], 4), round(cal["accuracy_ci95_wilson"][0], 4), round(cal["accuracy_ci95_wilson"][1], 4)],
        ["spojnosc_powtorki_n", cal["self_consistency"]["n"], "", ""],
        ["spojnosc_powtorki_zgodnosc", cal["self_consistency"]["agreement"], "", ""],
        ["bootstrap_B", cal["B"], "", ""], ["ziarno", cal["seed"], "", ""],
    ])
    m = cal["confusion"]
    write("04_macierz_bledow.csv", ["werdykt_recenzenta", "sedzia_poprawna", "sedzia_niepoprawna"], [
        ["ok", m["ok_ok"], m["ok_ocenione_problem"]],
        ["problem_do_rozwiazania", m["problem_ocenione_ok"], m["problem_problem"]],
    ])
    ph = load("t202_calibration_posthoc.json")
    write("05_reguly_agregacji_post_hoc.csv", ["regula", "kappa", "trafnosc", "ok_ok", "ok_ocenione_problem", "problem_ocenione_ok", "problem_problem"],
          [[k, v["kappa"], v["trafnosc"], v["macierz"]["ok_ok"], v["macierz"]["ok_ocenione_problem"],
            v["macierz"]["problem_ocenione_ok"], v["macierz"]["problem_problem"]] for k, v in ph["posthoc"].items()])
    write("06_kalibracja_wg_liczby_tur.csv", ["tury_klienta", "n", "kappa", "trafnosc", "karol_ok", "sedzia_ok"],
          [[k, v["n"], v["kappa"], v["trafnosc"], v["karol_ok"], v["sedzia_ok"]] for k, v in ph["wg_liczby_tur"].items()])

    # osie z oceną 1-2 w turach, według werdyktu recenzenta
    judged = [json.loads(x) for x in (EVAL / "t202_judge_archival_main_merged.jsonl").read_text(encoding="utf-8").splitlines()][1:]
    strata = {c["conversation_id"]: c["stratum"] for c in samples["glowna_sonnet5"]["conversations"]}
    axc, turns_by = Counter(), Counter()
    for r in judged:
        if r["repeat"] != 0:
            continue
        for tu in r["aggregate"]["turns"]:
            turns_by[strata[r["conversation_id"]]] += 1
            for ax, v in (tu["osie"] or {}).items():
                if v["ocena"] != "nd" and v["ocena"] <= 2:
                    axc[(strata[r["conversation_id"]], ax)] += 1
    write("07_osie_ocena_1_2_wg_werdyktu.csv", ["werdykt_recenzenta", "os", "tury_z_ocena_1_2", "tury_ocenione_razem"],
          [[st, ax, n, turns_by[st]] for (st, ax), n in sorted(axc.items())])

    known = {k for v in TOOL_AXIS_CAUSES.values() for k in v}
    actual = {(d["conversation_id"], t["nr"]) for d in cal["disagreements"] if d["karol"] == "ok"
              for t in d["tury_z_bledem"] if "zgodnosc_z_narzedziami" in t["uzasadnienia"]}
    if known != actual:
        raise SystemExit(f"klasyfikacja przyczyn niezgodna z danymi: brak {sorted(actual - known)}, nadmiar {sorted(known - actual)}")
    write("08_przyczyny_zgodnosc_z_narzedziami_w_rozmowach_ok.csv", ["przyczyna", "tury", "rozmowa_tura"],
          [[k, len(v), " ".join(f"{c}/{t}" for c, t in v)] for k, v in TOOL_AXIS_CAUSES.items()])

    est = load("t202_cost_estimate.json")
    write("09_kosztorys.csv", ["pozycja", "A_usd", "B_usd", "zadania_powyzej_100k", "max_usd_x1_25"],
          [[k, v["A_usd"], v.get("B_usd", ""), v.get("requests_over_100k", ""), est["max_usd_per_run_x1_25"][k]]
           for k, v in est["items"].items()]
          + [["RAZEM", est["total_A_usd"], "", "", ""], ["wariant_tylko_probka_glowna", est["variant_main_only_A_usd"], "", "", ""]])

    rows = []
    for label in ("low", "medium"):
        for line in (EVAL / f"t202_krok2_haiku_{label}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("type") != "turn":
                continue
            rows.append([label, r["conversation_id"], r["turn_index"] + 1, " ".join(t["name"] for t in r["tools"]),
                         len(r["provider_responses"]), r["tokens"]["input"], r["tokens"]["output"], r["tokens"]["cache_read"],
                         r["tokens"]["cache_write"], r["requests_over_100k"], r["cost_usd"]["total"], r["time_ms"]["total"],
                         r["time_ms"]["api"], len(r["response"] or ""), r["error"] or "",
                         sum(1 for p in r["provider_responses"] if "thinking" in (p.get("content_types") or p.get("block_types") or []))])
    write("10_krok2_haiku55_test.csv", ["effort", "rozmowa", "tura", "narzedzia", "zadania_api", "wejscie", "wyjscie", "odczyt_cache",
                                         "zapis_cache", "zadania_powyzej_100k", "koszt_usd", "czas_ms", "czas_api_ms", "znaki_odpowiedzi",
                                         "blad", "odpowiedzi_z_blokiem_thinking"], rows)
    print(f"zapisano {len(list(OUT.glob('*.csv')))} plików CSV w {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
