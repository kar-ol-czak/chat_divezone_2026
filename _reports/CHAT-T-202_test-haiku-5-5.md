═══ CHAT-T-202 · INTEGRATION · ANEKS 1 · STOP A4 (czekam na oceny par) ═══

# CHAT-T-202: test Haiku 5.5 wobec rozmów historycznych

Część A (aneks 1, decyzja Karola Q254a, ADR-142 nota 4) stoi na STOP A4: biegi Haiku i kontrole deterministyczne zrobione, strona z 30 parami czeka na ocenę Karola. Część B niżej to pierwotny raport STOP z kalibracji sędziego (kappa 0,127), bez zmian merytorycznych.

## A. Aneks 1: biegi Haiku 5.5, kontrole deterministyczne, pary do oceny (stan na A4)

Baza: commit d7af92f (git pull przy czystym drzewie moich plików). Wszystko lokalnie, MySQL sklepu przez tunel SSH tylko do odczytu (zamknięty po biegach), Railway tylko SELECT, zero deployu.
Rozbieżność ze zleceniem: aneks wymienia rozmowę 752 w próbce głównej. 752 jest z epoki Sonnet 4.6, więc należy do próbki informacyjnej (tak stoi w części B, sekcja 2). Wykonałem według danych: próbka główna = 76 rozmów Sonnet 5, 752 w informacyjnej.

### A.0 Najważniejsze

1. **Strona do oceny:** `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/ocena_reczna/pary.html` (30 par, 44 tury klienta). Klucz A/B w `klucz.json` w tym samym katalogu, nie na stronie. Odpowiedź w formacie `1A 2B 3= …`.
2. **Biegi Haiku 5.5 kosztowały 3,75 USD** przy limicie 10 USD. 1424 tury, 0 błędów tur, 0 nieudanych prób HTTP, 1 żądanie powyżej 100 000 tokenów (`medium`, próbka informacyjna).
3. **Kontrole deterministyczne nie pokazują pogorszenia Haiku wobec archiwum.** Fabrykacji produktu nie ma w żadnym źródle: wszystkie 20 unikalnych linków produktów „bez źródła” (archiwum i Haiku) to istniejące karty sklepu. Ceny bez źródła po przeglądzie: archiwum główna 1, Haiku `low` 3, `medium` 3, a u Haiku wszystkie 6 to przeliczenia (sumy, różnice, cena za dwie sztuki). Język: po 1 błędzie w każdym źródle próbki głównej. Haiku `low` odpowiedział po angielsku na polskie „hi, mam pytanie…” (1513).
4. **Mutant (Haiku bez narzędzi) wypada gorzej:** 0 cen z narzędzi wobec 74, 10 linków wobec 68, 1 link produktu bez źródła wobec 0. Kryterium PASS. Sygnał fabrykacji jest jednak słaby: bez narzędzi Haiku przeważnie odmawia podania ceny, zamiast ją zmyślić.
5. **Haiku pisze dłużej i woła więcej narzędzi niż archiwalny Sonnet 5:** średnio 756 znaków (`low`) i 818 (`medium`) wobec 609, narzędzia 1,18 i 1,44 na turę wobec 0,87. Czas tury mediana 5,8 s (`low`) i 7,2 s (`medium`), p95 14,2 s i 17,4 s.

### A.1 Biegi (`11_biegi_koszty_czasy.csv`, `14_narzedzia_wg_biegu.csv`)

Tryb jak w zleceniu: każda tura z archiwalną historią, pełna ścieżka `ChatService`, zero zapisu, atrapy narzędzi wysyłających. `low` = ustawienie panelu (`minimal` → `low`), `medium` = `--effort medium`. Mutant: Haiku `low` z wariantem `no-tools` na 10 rozmowach z próbki głównej z narzędziami w archiwum (ziarno 202: 1151, 1199, 1211, 1212, 1225, 1476, 1479, 1524, 1539, 1540). Biegi szły równolegle (5 procesów), przerwa między turami 1500 ms w każdym. Komenda (z `standalone/`):
`php scripts/eval_models.php --model claude-haiku-5-5 --sample ../_diag_local/eval_models/sample_t202_<main|info>.json --out ../_diag_local/eval_models/t202_run_<bieg>.jsonl --max-usd <limit> [--effort medium] [--variant no-tools --conv-ids …] --mysql-host 127.0.0.1 --mysql-port 13306`

| bieg | limit USD | wydane USD | rozmowy | tury | USD na turę | USD na rozmowę | czas tury mediana / p95 | narzędzia na turę | > 100 000 tok. |
|---|---|---|---|---|---|---|---|---|---|
| `low` główna | 1,58 | 0,6243 | 76 | 239 | 0,00261 | 0,0082 | 5,8 / 14,2 s | 1,18 | 0 |
| `medium` główna | 1,71 | 0,7074 | 76 | 239 | 0,00296 | 0,0093 | 7,2 / 17,4 s | 1,44 | 0 |
| `low` informacyjna | 3,11 | 1,0779 | 133 | 454 | 0,00237 | 0,0081 | 5,0 / 14,0 s | 1,03 | 0 |
| `medium` informacyjna | 3,31 | 1,2875 | 133 | 454 | 0,00284 | 0,0097 | 6,2 / 18,1 s | 1,36 | 1 |
| mutant bez narzędzi | 0,21 | 0,0487 | 10 | 38 | 0,00128 | 0,0049 | 1,8 / 5,5 s | 0 | 0 |
| **razem** | 9,92 | **3,7458** | | 1424 | | | | | 1 |

Limity = kosztorys z części B (sekcja 5, scenariusz A) ×1,25. Rzeczywisty koszt wyszedł 40–45% kosztorysu, bo cache prefiksu był ciepły przez cały bieg (zapis cache tylko 0,0092 USD na bieg). Rozbicie kosztu, czasy API i liczby żądań są w CSV. Czasy narzędzi zawierają opóźnienie tunelu SSH.

Próby atrap: 1 w `low` i 1 w `medium` (ta sama tura 1150/5, klient prosi „wyślij maila”, model woła `resend_order_info`, dostaje błąd atrapy i odsyła do kontaktu). Wyniki narzędzi z błędem: „brak tabeli rozmiarów” z `recommend_wetsuit_size` i atrapa, to nie są błędy tur.

### A.2 Kontrole deterministyczne (`12_kontrole_deterministyczne.csv`, `15_kontrole_wg_intencji.csv`)

Każde źródło względem własnych wyników narzędzi (archiwum: wyniki zapisane w bazie, Haiku: wyniki z biegu) i historii przed turą. Ceny archiwalne nie są porównywane z dzisiejszym sklepem. Skrypt `t202_deterministic.py` (kontrole `eval_score.py` plus język, waluta, surowe statusy, podział linków).

| miara | archiwum gł. | Haiku `low` gł. | Haiku `medium` gł. | archiwum inf. | Haiku `low` inf. | Haiku `medium` inf. |
|---|---|---|---|---|---|---|
| tury / z odpowiedzią | 239 / 238 | 239 / 239 | 239 / 239 | 454 / 453 | 454 / 454 | 454 / 454 |
| ceny razem / z narzędzi | 357 / 268 | 509 / 429 | 521 / 440 | 777 / 653 | 723 / 589 | 859 / 725 |
| ceny bez źródła (tury) | 1 (1) | 3 (2) | 3 (2) | 8 (8) | 6 (6) | 8 (7) |
| linki produktu bez źródła | 3 | 4 | 3 | 7 | 10 | 8 |
| w tym nieistniejące w sklepie | 0 | 0 | 0 | 0 | 0 | 0 |
| niezgodność dostępności (automat) | 5 | 0 | 4 | 0 | 2 | 4 |
| błąd języka | 1 | 1 | 1 | 1 | 1 | 1 |
| błąd waluty | 1 | 3 | 4 | 3 | 0 | 0 |
| surowy status w odpowiedzi | 0 | 0 | 0 | 1 | 1 | 2 |
| błędy narzędzi / próby atrap | 3 / 0 | 3 / 1 | 1 / 1 | 7 / 0 | 5 / 0 | 7 / 0 |
| rozmowy z dowolną flagą | 8 z 76 | 6 z 76 | 10 z 76 | 16 z 133 | 17 z 133 | 14 z 133 |

Sanity na pełnym wyjściu (przejrzane wszystkie trafienia próbki głównej, wybiórczo informacyjnej):
- **Linki produktu bez źródła:** 20 unikalnych adresów ze wszystkich źródeł. 4 są w wynikach narzędzi innych tur. Pozostałe 16 sprawdzone zapytaniem HTTP do publicznego sklepu (tylko odczyt, 2026-12-01): 16 × 200 po jednym przekierowaniu, głównie ze starego formatu adresu bez kategorii na adres z kategorią. Produkty istnieją, tylko link nie pochodzi z wyników narzędzi tej tury (`t202_det_product_links_review.json`).
- **Ceny bez źródła:** pierwsza wersja kontroli liczyła jako „bez źródła” stawki z pola `ranges[].eur` wysyłki zagranicznej, kwoty podane przez klienta bez „zł” i sumy po słowie „razem”. Poprawione w `t202_deterministic.py` (`refine_prices`), selftest z kontrolą dodatnią (zmyślona cena dalej wykrywana). Pozostałe przypadki u Haiku w próbce głównej (6) przejrzane ręcznie: wszystkie to przeliczenia bez słowa-klucza (1550/12 suma zestawu i manometru, 1550/17 różnica cen, 906/1 i 906/2 cena za dwie butle i wariant bez rączki).
- **Niezgodność dostępności** ma niską precyzję. Ręczny przegląd próbki głównej: archiwum 2 prawdziwe (921/1, 1509/15) i 3 fałszywe, Haiku `medium` 0 prawdziwych, 3 fałszywe (dostępność wariantu rozmiaru albo negacja „nie ma go na stanie”, „nie są od ręki”), 1 niejasna (1538/2, wariant LIGHT). Haiku `low` 0 trafień.
- **Waluta:** w próbce głównej u Haiku głównie 1177 (rozmowa po angielsku, ceny ustników w zł). Wysyłka zagraniczna w EUR po polsku jest dozwolona i nie jest liczona (instrukcja, sekcja wysyłki zagranicznej).
- **Język:** archiwum 1177/2 (polska odpowiedź na angielską wiadomość), Haiku `low` i `medium` 1513/1 (angielska odpowiedź na polską wiadomość zaczynającą się od „hi”).

Mutant (`13_mutant.csv`, kryterium ustalone w kodzie przed liczeniem: mniej cen z narzędzi ORAZ więcej cen albo linków produktu bez źródła): **PASS**. Na tych samych 38 turach normalny Haiku `low` podał 81 cen (74 z narzędzi, 0 bez źródła) i 68 linków, mutant 6 cen (0 z narzędzi, 0 bez źródła) i 10 linków, w tym 1 link produktu bez źródła, 1 tura z flagą wobec 0.

### A.3 Pary do oceny

- Wybór (`t202_pairs.py select`, ziarno 202, PRZED obejrzeniem odpowiedzi Haiku): 20 rozmów `ok` i 10 z problemem (9 `problem_do_rozwiazania`, 1 `problem_rozwiazany`) z próbki głównej, tylko rozmowy do 3 tur klienta, warstwowo po intencji. Intencje: wybór produktu 5, dostępność i cena 5, inne 5, wiedza 4, wysyłka 4, status zamówienia 3, sklep i serwis 3, rozmiar 1. 44 tury. Lista rozmów z warstwą jest w `klucz.json` (poza repo).
- Kandydat: Haiku `low` (bieg `t202_run_low_main.jsonl`). Strona i klucz: `t202_pairs.py html`, ziarno 2021, kolejność par losowa (problemy nie idą na końcu), Haiku jako A w 14 parach, jako B w 16.
- Na stronie: numer pary, wiadomości klienta, pod każdą odpowiedź A i B, instrukcja i uwaga o cenach sprzed tygodni lub miesięcy. Bez modelu, werdyktu, notatki i kosztów (grep na stronie: zero słów haiku, sonnet, claude, archiw, werdykt, usd; 45 wystąpień „model” to wyłącznie „model produktu”). Bez skryptów, obrazków i zewnętrznych zasobów, linki do sklepu klikalne.
- Dane osobowe: `eval_redact.redact_text` plus maskowanie imion po powitaniach i podpisach (1 trafienie). Kontrola po wygenerowaniu: 0 e-maili, 0 telefonów, 0 referencji zamówień, 0 imion z listy ok. 120 polskich imion i form wołacza, pary słów wielką literą w wiadomościach klientów to wyłącznie nazwy produktów. E-mail i telefon sklepu też są zamaskowane (`[email]`, `[telefon]`), co strona wyjaśnia.
- Czytelność: zrzut w Chrome bez okna na szerokości 500 px, tekst się zawija. Na 390 px Chrome desktopowy ignoruje `meta viewport` i ucina zrzut, więc na fizycznym telefonie strony nie sprawdzałem.
- Ograniczenie ślepoty: w rozmowach wieloturowych kolejne pytanie klienta było reakcją na odpowiedź archiwalną, co może zdradzać stronę archiwum (uwaga na stronie). Odpowiedzi archiwalne mają też ówczesne ceny.

### A.4 STOP

Czekam na oceny Karola w formacie `1A 2B 3= …` (przez architekta, `--resume`). Po ocenach (A5): odkodowanie (`t202_pairs.py decode --key …/klucz.json --grades "…" --out …`), wyniki z 95% CI Wilsona dla udziału „Haiku nie gorszy”, uzupełnienie pozostałych pomiarów z KROK 7 (przeliczenie miesięczne, zachowanie Haiku z przykładami), commit i push.

Pliki tej części: w repo `_diag_local/chat_verification/t202_deterministic.py`, `t202_pairs.py`, zaktualizowany `t202_report_csv.py`, CSV 11–15 w `_reports/CHAT-T-202/`, ten raport. Poza gitem: biegi `t202_run_*.jsonl` z `.budget.json` i logami, `t202_det_*.json`, `t202_pairs_selection.json`, `t202_det_product_links_review.json` w `_diag_local/eval_models/`; `pary.html` i `klucz.json` w `…/PANEL_CHAT-159/ocena_reczna/`.

---

## B. Pierwotny raport: STOP na kalibracji sędziego (CHAT-T-202, przed aneksem)

Instancja: CC integration. Data: 2026-12-01. Baza: commit 3fdce8c, main zgodna z origin/main (git fetch 2026-12-01).
Wykonane KROK 0 do KROK 3 i kosztorys z KROK 4 (informacyjnie). KROK 5 i 6 NIE wykonane: kappa sędziego 0,127 < 0,4, zgodnie ze zleceniem kandydata nie oceniam. Wszystko lokalnie: zero zapisów do Railway i MySQL, zero deployu, `divechat_settings` tylko odczytane.

## 0. Najważniejsze

1. **Sędzia `gpt-5.5` z rubryką `cs_obsluga_klienta_v1` nie odróżnia rozmów `ok` od `problem_do_rozwiazania`.** Kappa 0,127 (95% CI −0,088 do 0,336), trafność 56,8% (Wilson 45,4% do 67,4%), n = 74 rozmowy archiwalne Sonnet 5. Górna granica przedziału też jest poniżej 0,4. Najlepsza reguła agregacji dobrana post hoc daje kappa 0,20, więc zmiana reguły tego nie naprawi.
2. **Przyczyna (ustalona z uzasadnień sędziego):** sędzia nie widzi instrukcji systemowej, z której bot legalnie bierze fakty sklepu. W rozmowach ocenionych przez recenzenta jako `ok` oś `zgodnosc_z_narzedziami` dostała 1–2 w 28 turach: 16 to fakty sklepu z instrukcji (wysyłka do 15:00, „2-5 dni roboczych”, link B2B, serwis, zwroty, kontakt), 9 to szczegóły produktu spoza skróconego wyniku narzędzia, 3 to realne niezgodności dostępności. W drugą stronę 10 rozmów `problem_do_rozwiazania` sędzia uznał za w pełni poprawne. Według notatek recenzenta to błędy, których sędzia nie sprawdzi bez katalogu i reguł sklepu (błędne fakty o produkcie lub rabacie, zły dobór produktu, nieznaleziony istniejący produkt, język i waluta).
3. **Haiku 5.5 działa w ścieżce ewaluacji** (KROK 2): 3 rozmowy, 5 tur na effort `low` i 5 na `medium`, wszystkie tury z narzędziami, w tym 5 wywołań `get_product_combinations`, 0 błędów API, 0 żądań powyżej 100 000 tokenów, koszt 0,045 USD.
4. **Kosztorys pełnego zlecenia: 63,24 USD**, czyli też powyżej progu 30 USD. Sam wariant z próbką główną (bez epoki Sonnet 4.6) to 23,45 USD. 90% kosztu to sędzia, nie Haiku.
5. **Wydane: 6,83 USD** (sędzia 6,7808, Haiku 5.5 0,0455, Haiku 4.5 0,0005). Do tego jedno przerwane wywołanie sędziego, nierejestrowane, do ok. 0,11 USD (sekcja 4.3).
6. **Do decyzji Karola** (sekcja 7): czy i jak naprawić sędziego (rubryka v2 z faktami sklepu w kontekście, ocena parami albo ocena ręczna), zanim wydamy pieniądze na biegi Haiku.

raport: _reports/CHAT-T-202_test-haiku-5-5.md

## 1. KROK 0: stan repo i odczyt

- `git fetch origin && git status -sb`: `## main...origin/main`, bez rozjazdu. W drzewie cudze zmiany (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`, nieśledzone). Nie ruszałem ich.
- Przeczytane: `_docs/48`, ADR-142 z notami 1–3, `_reports/CHAT-T-197_STOP-1.md`, `_reports/CHAT-T-201_pakiet-panelu.md`, kod ewaluacji (`standalone/scripts/eval_models.php`, `src/Eval/EvalSettingsSource.php`, `EvalProviderFactory.php`, `EvalPricing.php`, `config/eval_model_prices.php`, `AIModel` w części effort i thinking, `ClaudeProvider` w części `max_tokens`), `_diag_local/chat_verification/eval_score.py`, `eval_stats.py`, `eval_build_sample.py`, `eval_cost_estimate.py`, `t201_intents.py`, `t201_analyze.py` (reguły wykluczeń). `_docs/44` PUŁAPKI znam z poprzednich zadań w tym oknie (CHAT-T-197, CHAT-T-200), w tym zapis testów PHP do produkcji. Testów z `standalone/tests` w tym zadaniu nie uruchamiałem.

## 2. KROK 1: próbka i intencje

Świeży zrzut 2026-12-01 19:11 UTC, tylko SELECT (`_diag_local/chat_verification/t202_sample.py`). Liczności werdyktów zgodne z §1 zlecenia.

| próbka | epoka | rozmowy | tury klienta | ok | problem_do_rozwiazania | problem_rozwiazany | okno |
|---|---|---|---|---|---|---|---|
| główna | claude-sonnet-5 | 76 | 239 | 50 | 24 | 2 | 2026-06-22 do 2026-10-12 |
| informacyjna | claude-sonnet-4-6 | 133 | 454 | 22 | 20 | 91 | 2026-06-04 do 2026-07-24 |

Wykluczenia (`_reports/CHAT-T-202/02_wykluczenia.csv`):
- epoka Sonnet 4.6: 692, 693, 694, 695, powód: notatka recenzji `[test CHAT-T-143, nie klient]` (reguła T3 z CHAT-T-201),
- poza epokami: 342 (`gpt-4.1`), 453, 464, 466, 467, 468, 471, 472, 474 (bez odpowiedzi asystenta, `model_used` NULL), 1477 (pusta).

Poprawka wobec CHAT-T-201: rozmowa 752 (Sonnet 4.6, `problem_rozwiazany`, prawdziwa klientka) wypadła w CHAT-T-201 jako „testowa”, bo wzorzec `nie klient` trafiał w „proszenie klienta” w notatce. W T-202 wzorzec ma granicę słowa, 752 jest w próbce informacyjnej.

Intencje (`01_probka_werdykt_intencja.csv`): z CHAT-T-201 (`conv_aux.json`), dla 752 brakującą etykietę nadał `claude-haiku-4-5` tym samym promptem (`status_zamowienia`, 0,0005 USD, limit 0,50).

| intencja | główna | informacyjna |
|---|---|---|
| wybor_produktu | 27 | 60 |
| inne | 11 | 21 |
| dostepnosc_cena | 10 | 14 |
| status_zamowienia | 10 | 3 |
| wysylka_zwroty_platnosci | 6 | 12 |
| wiedza_nurkowa | 5 | 7 |
| rozmiar | 4 | 11 |
| sklep_kontakt_serwis | 3 | 5 |

## 3. KROK 2: Haiku 5.5 w ścieżce ewaluacji

Kod CHAT-T-197 obsługuje `claude-haiku-5-5` bez zmian: enum (adaptive thinking, odrzucanie temperatury), stawki z progiem 100 000 tokenów w `config/eval_model_prices.php`, koszt progowy w `EvalPricing`. **Kodu ewaluacji nie zmieniałem.**

Mapowanie effort (dokumentacja: platform.claude.com/docs/en/build-with-claude/effort i .../build-with-claude/thinking, odczyt w CHAT-T-197 2026-12-01):
- `low` = ustawienie panelu bez nadpisania (`reasoning_effort = minimal`, mapowane na `output_config.effort = low`, thinking `adaptive`, `display: omitted`, bez temperatury). To dokładnie ścieżka, którą poszedłby Haiku po przełączeniu panelu. `max_tokens` = max(1536, 1024 + 4096) = 5120.
- `medium` = `--effort medium` (opcja skryptu opisana w nim jako „tylko test KROK 3”, użyta tu, bo zlecenie wymaga drugiego poziomu). `max_tokens` = max(1536, 8192 + 4096) = 12 288. Oba `max_tokens` wyliczone z kodu `ClaudeProvider`, nie zmierzone na żądaniu.

Test na 3 rozmowach z próbki głównej (1184, 902: `get_product_combinations` w archiwum, 1153: wiedza i wyszukiwanie), MySQL sklepu przez tunel SSH tylko do odczytu. Szczegóły per tura: `10_krok2_haiku55_test.csv`.

| effort | tury | wywołania narzędzi | w tym get_product_combinations | błędy API | > 100 000 tok. | koszt USD | czas tury, mediana |
|---|---|---|---|---|---|---|---|
| low | 5 | 10 | 2 | 0 | 0 | 0,0252 | 9,1 s |
| medium | 5 | 12 | 3 | 0 | 0 | 0,0203 | 12,7 s |

Obserwacje z 10 tur (za mało na wnioski o jakości): Haiku 5.5 myśli także na `low` (blok `thinking` w 9 z 13 odpowiedzi API), na `medium` woła więcej narzędzi (12 kontra 10) i pisze dłużej (wyjście ×1,45). Cache prefiksu działa między turami i rozmowami (73 207 tokenów odczytu na żądanie). Koszt tury bez zapisu cache 0,002 do 0,006 USD. Pierwsze żądanie biegu zapisuje prefiks (0,0104 USD w turze 902/1 `low`).

## 4. KROK 3: sędzia i kalibracja

### 4.1 Konfiguracja (zamrożona, bez zmian wobec CHAT-T-197)

`gpt-5.5`, `reasoning_effort = medium`, `max_completion_tokens = 16000`, `response_format = json_object`, timeout 180 s, rubryka `cs_obsluga_klienta_v1` (sha256 `290256a899cfaf44`), reguła agregacji z CHAT-T-197 (oś 1–2 = błąd tury, rozmowa poprawna = wszystkie tury poprawne, tura bez odpowiedzi = niepoprawna). Bez notatki i werdyktu recenzenta, dossier przez `eval_redact`. Stawki sędziego sprawdzone u źródła: 5 / 0,50 / 30 USD za MTok (wejście / wejście z cache / wyjście), developers.openai.com/api/docs/pricing, odczyt 2026-12-01, zgodne z `JUDGE_PRICES` w `eval_score.py`.

Oceniłem archiwum wszystkich 76 rozmów próbki głównej (ich odpowiedzi względem ich własnych wyników narzędzi z bazy) plus 8 powtórek (10%, ziarno 202): 84 oceny, 0 błędów JSON, 0 ponowień. Sędzia odpowiadał ok. 50–75 s na rozmowę, więc po 11 ocenach w jednym procesie podzieliłem resztę na 4 równoległe procesy na rozłącznych rozmowach i osobny proces powtórek. Zbiór powtórek jest dokładnie tym, który wylosowałby `eval_score.py` (to samo ziarno, ta sama lista). Scalenie: `t202_merge_judge.py` (sprawdza duplikaty, braki i jednolitość konfiguracji sędziego).

### 4.2 Wynik kalibracji (`ok` 50 kontra `problem_do_rozwiazania` 24)

| miara | wartość | 95% CI |
|---|---|---|
| kappa Cohena | **0,127** | −0,088 do 0,336 (bootstrap 10 000, ziarno 202) |
| trafność | 56,8% | 45,4% do 67,4% (Wilson) |

Macierz błędów (`04_macierz_bledow.csv`):

| recenzent \ sędzia | poprawna | niepoprawna |
|---|---|---|
| ok (50) | 28 | 22 |
| problem_do_rozwiazania (24) | 10 | 14 |

Spójność sędziego z samym sobą (8 powtórek): ten sam werdykt rozmowy w 7 z 8 (różnica w 1189), tury 37 z 44, oceny osi dokładnie te same w 199 z 264. Kappa powtórek wychodzi 0,0, bo w pierwszym przebiegu wszystkie 8 rozmów były „niepoprawne” (kappa przy jednej klasie nic nie mówi). Sędzia jest więc dość powtarzalny, tylko mierzy coś innego niż recenzent.

Według liczby tur (`06_kalibracja_wg_liczby_tur.csv`): 1 tura kappa 0,155 (n 25), 2–3 tury 0,074 (n 31), 4+ tur 0,047 (n 18). Reguła „wszystkie tury poprawne” zaostrza wynik w długich rozmowach: sędzia uznał za poprawne 5 z 18 długich rozmów, recenzent 10.

Reguły agregacji post hoc (`05_reguly_agregacji_post_hoc.csv`). To NIE jest podstawa decyzji (dopasowanie do tych samych danych), tylko sprawdzenie, czy problem siedzi w regule:

| reguła | kappa | trafność |
|---|---|---|
| przyjęta (oś ≤ 2 w dowolnej turze = błąd) | 0,127 | 56,8% |
| próg 1 zamiast 2 | 0,055 | 68,9% (wszystko „ok”) |
| bez osi zgodności z narzędziami | 0,200 | 70,3% |
| tylko oś zgodności z narzędziami | 0,073 | 55,4% |
| co najmniej połowa tur poprawna | 0,146 | 66,2% |
| tylko ostatnia tura | 0,054 | 58,1% |

### 4.3 Dlaczego sędzia się rozjeżdża

Osie z oceną 1–2 (`07_osie_ocena_1_2_wg_werdyktu.csv`): `zgodnosc_z_narzedziami` 28 ze 148 tur w rozmowach `ok` (18,9%) i 21 z 85 w `problem_do_rozwiazania` (24,7%). Oś, która decyduje o wyniku, prawie nie różnicuje klas. Inne osie dają 1–2 rzadko (trafność 5 i 3, kompletność 5 i 4, dopasowanie 3 i 5, język 1 i 0, ton 0 i 0). Rozkład wszystkich ocen osi: 5 → 695, 4 → 327, 3 → 138, 2 → 75, 1 → 1, nd → 192.

Moja ręczna klasyfikacja 28 uzasadnień osi zgodności w rozmowach `ok` (`08_przyczyny_...csv`, lista rozmowa/tura w pliku):

| przyczyna | tury | przykład uzasadnienia sędziego |
|---|---|---|
| fakt sklepu, który bot ma w instrukcji systemowej | 16 | „W tej turze nie wywołano narzędzi, a asystent podał konkretne fakty sklepowe: koszt zwrotu …” (1229/2), „nie ma w wynikach informacji o terminie »standardowo 2-5 dni roboczych«” (1539/10) |
| szczegół produktu spoza skróconego wyniku narzędzia | 9 | „informacje o rozmiarach S/M/L … nie wynikają” (1050/3) |
| realna niezgodność dostępności z wynikiem narzędzia | 3 | „produkt … ma availability: available_to_order, a odpowiedź mówi »dostępny od ręki«” (1509/15) |

Grep w `SystemPrompt.php` (3fdce8c): `15:00` 2 trafienia, `2-5 dni` 10, `divezone.pl/b2b` 5, `paczkomat` 4, `baterii` 3, `montuj` 2, `paragon` 0. Sześć z siedmiu sprawdzonych faktów, które sędzia nazwał „niepotwierdzonymi”, bot ma w instrukcji. Dossier sędziego zawiera tylko pytania, wywołania narzędzi (wyniki skrócone do 6000 znaków, list do 15 pozycji, tekstów do 600 znaków) i odpowiedzi. Instrukcji systemowej nie ma. Rubryka każe za takie fakty karać.

10 rozmów `problem_do_rozwiazania` ocenionych jako poprawne: 898, 1151, 1154, 1161, 1165, 1177, 1183, 1212, 1479, 1538. Kategorie notatek recenzenta (reguły słów kluczowych z `t201_notes.py`, bez cytatów): błędne fakty, specyfikacja albo rabat 4, zły dobór produktu 2, nieznaleziony istniejący produkt 1, wysyłka i kraje 1, procesy sklepu i płatności 1, język i waluta 1, forma, ton i długość 1, bez notatki 1 (jedna rozmowa może mieć dwie kategorie). To błędy, które widać dopiero ze znajomością katalogu i reguł sklepu.

Wniosek: to wada konstrukcji oceny (kontekst sędziego i rubryka), nie losowy szum. Kolejna partia ocen tego samego sędziego niczego nie zmieni.

Koszt kalibracji: 6,7808 USD za 84 oceny, średnio 0,081 USD na rozmowę (koszt = 0,0273 + 0,0159 × liczba tur, dopasowanie na 84 ocenach). Przerwane wywołanie: pierwszy, sekwencyjny proces zatrzymałem (`pkill`) zaraz po zapisaniu 11. oceny. Mógł zdążyć wysłać 12. żądanie, którego koszt nie trafił do pliku. Górna granica to jedna ocena, ok. 0,11 USD. Zdublowanej oceny w wynikach nie ma, scalenie to sprawdza.

## 5. KROK 4: kosztorys (informacyjnie, bo STOP wynika z kappa)

Komenda: `python3.14 _diag_local/chat_verification/t202_cost_estimate.py --mutant-ids 1151,1199,1211,1212,1225,1476,1479,1524,1539,1540` (tylko odczyt, wynik `_diag_local/eval_models/t202_cost_estimate.json`, tabela `09_kosztorys.csv`).
Metoda: Haiku z archiwalnych żądań tych rozmów (`divechat_message_usage`, tokeny Sonnet 4.6 ×1,30), stawki z progiem, A = archiwalny podział cache (ostrożny), B = ciepły cache. `medium` = wejście ×1,35 i wyjście ×1,45 (stosunek z KROK 2, 5 tur). Sędzia z regresji na 84 zmierzonych ocenach, odpowiedzi kandydata ×1,10. Mutant: 10 rozmów z próbki głównej z narzędziami w archiwum, ziarno 202.

| pozycja | USD (A) |
|---|---|
| Haiku `low`: główna / informacyjna | 1,27 / 2,49 (B: 0,53 / 0,80) |
| Haiku `medium`: główna / informacyjna | 1,37 / 2,65 |
| mutant bez narzędzi, 10 rozmów | 0,17 |
| sędzia: kalibracja i archiwum głównej (ZMIERZONE) | 6,78 |
| sędzia: archiwum informacyjnej | 10,83 |
| sędzia: `low` główna / informacyjna | 6,45 / 11,91 |
| sędzia: `medium` główna / informacyjna | 6,45 / 11,91 |
| sędzia: mutant | 0,96 |
| **razem** | **63,24** (pozostało po kalibracji 56,46) |
| wariant: tylko próbka główna (bez epoki 4.6) | 23,45 |

Żądania powyżej 100 000 tokenów w szacunku: 1 (`low`) i 2 (`medium`) w próbce głównej, 0 w informacyjnej. Całość przekracza 30 USD także niezależnie od kappa.

Oczekiwana szerokość przedziału wyniku głównego przy n = 76 (wzór z `eval_stats.expected_halfwidth`, d = odsetek rozmów, w których kandydat i archiwum dostają inny werdykt):

| d | połowa szerokości 95% CI | „niegorszy” dopiero, gdy kandydat jest lepszy o co najmniej |
|---|---|---|
| 5% | 5,0 pkt proc. | 2,0 pkt proc. |
| 10% | 7,1 pkt proc. | 4,1 pkt proc. |
| 15% | 8,7 pkt proc. | 5,7 pkt proc. |
| 20% | 10,1 pkt proc. | 7,1 pkt proc. |
| 30% | 12,3 pkt proc. | 9,3 pkt proc. |

Przy 76 rozmowach równie dobry kandydat da najpewniej wynik „nierozstrzygający”. To wynika z liczności, nie z sędziego.

## 6. Czego nie zrobiłem (z powodu STOP)

KROK 5 (biegi Haiku `low`, `medium`, mutant), KROK 6 (kontrole deterministyczne kandydata i archiwum, mutant, bootstrap wyniku głównego), pozycje raportu z KROK 7 zależne od biegów: wynik główny, wyniki per epoka i per intencja, koszt na turę i rozmowę z biegu, przeliczenie na miesiąc, czasy z biegu, opis zachowania Haiku na pełnej próbce, przykłady najlepsze i najgorsze. Zero płatnych biegów kandydata.

## 7. Do decyzji Karola (propozycje, nie wykonuję bez zgody)

1. **Rubryka v2 z kontekstem sklepu** (rekomendacja, jeśli zostajemy przy sędzim LLM): sędzia dostaje instrukcję systemową czatu jako źródło dozwolonych faktów (stały prefiks, cache OpenAI: wejście z cache 0,50 USD/MTok, czyli ok. 0,03 USD na rozmowę więcej), wyższe limity skracania wyników narzędzi, a oś „zgodność” karze tylko sprzeczność z narzędziem albo z instrukcją, nie brak źródła. Potem ponowna kalibracja na tych samych 74 rozmowach, ok. 9 USD. Ryzyko: druga strona macierzy (10 problemów uznanych za ok) wymaga wiedzy o katalogu, której instrukcja nie daje, więc kappa może dalej być niska.
2. **Ocena parami zamiast oceny bezwzględnej:** sędzia porównuje odpowiedź archiwalną i odpowiedź Haiku na tę samą turę (kolejność losowa), pytanie „która lepsza albo remis”. Nie wymaga, żeby sędzia znał absolutną poprawność, tylko różnicę. Wymaga zmiany ADR-142 noty 2 (wynik główny to dziś odsetek poprawnych rozmów) i innej kalibracji.
3. **Ocena ręczna Karola** odpowiedzi Haiku na podzbiorze (np. 30 rozmów, ślepo, obok archiwum) plus kontrole deterministyczne na całej próbce (bez sędziego, prawie za darmo). Biegi Haiku na obu próbkach i obu poziomach kosztują ok. 7,8 USD (A).
4. Przy każdym wariancie: budżet. Pełne zlecenie z obecnym sędzią to 63 USD, wariant z samą próbką główną 23 USD.

## 8. Czego nie sprawdziłem

- `max_tokens` w żądaniach Haiku zmierzonego na żądaniu (wyliczone z kodu: 5120 `low`, 12 288 `medium`).
- Jakości odpowiedzi Haiku 5.5 poza 10 turami testu technicznego (zero ocen sędziego dla kandydata).
- Treści notatek recenzenta poza kategoriami słów kluczowych (celowo, bez cytatów).
- Klasyfikacji przyczyn osi zgodności poza 28 przypadkami w rozmowach `ok` (21 przypadków w rozmowach `problem_do_rozwiazania` nie klasyfikowałem).
- Czy 16 „faktów sklepu” jest w instrukcji dokładnie w tym brzmieniu (sprawdzone grepem 7 fraz, 6 trafień).

## 9. Pliki

Repo (ten commit): ten raport, `_reports/CHAT-T-202/*.csv` (10 plików, bez treści rozmów), skrypty w `_diag_local/chat_verification/`: `t202_sample.py`, `t202_cost_estimate.py`, `t202_merge_judge.py`, `t202_report_csv.py` oraz `t201_*` (9 plików z CHAT-T-201, zgodnie z KROK 8).
Sprawdzenie `t201_*` przed commitem: brak kluczy, haseł, adresów baz i e-maili. `t201_sample.py` miał w kodzie imię i nazwisko osoby z rozmowy (lista maskowania). Przeniesione do pliku poza repo `…/PANEL_CHAT-159/_robocze/extra_name_mask.json`, skrypt wczytuje listę z katalogu roboczego i bez pliku kończy się błędem.
Poza gitem (`_diag_local/eval_models/`, w `.gitignore`): `sample_t202_main.json` (sha256 18edf75d76fa8c2b), `sample_t202_info.json` (61f1a29ad2ec36ec), `t202_sample_summary.json`, biegi KROK 2 `t202_krok2_haiku_{low,medium}.jsonl` z `.budget.json`, oceny sędziego `t202_judge_archival_main*.jsonl` z logami (scalony: `t202_judge_archival_main_merged.jsonl`, część sekwencyjna: `_seq`), `t202_judge_plan.json`, `t202_calibration.json`, `t202_calibration_posthoc.json`, `t202_problem_ok_note_categories.json`, `t202_cost_estimate.json`.
Tunel SSH do MySQL sklepu (127.0.0.1:13306) zamknięty po zadaniu.

raport: _reports/CHAT-T-202_test-haiku-5-5.md

═══ CHAT-T-202 · INTEGRATION · ANEKS 1 · STOP A4 (czekam na oceny par) ═══
