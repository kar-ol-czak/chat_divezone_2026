═══ CHAT-T-202 · INTEGRATION · test Claude Haiku 5.5 na obecnej instrukcji wobec rozmów historycznych ═══

# CHAT-T-202 — czy Haiku 5.5 obsłuży czat nie gorzej niż Sonnet 5

Autor: architekt. Data: 2026-12-01. Karty: Chat - 159 (panel), Chat - 156 (ewaluacja). Decyzje Karola: Q250a (Haiku tylko wobec danych historycznych, bez nowego przebiegu Sonnet 5), Q253a (ten test jako pierwszy krok po panelu), Q240b (margines 3 pkt proc.), Q243b (decyzja Karola przy każdym wyniku). Synteza panelu: `_docs/48`. ADR-142 noty 1–3.
Zlecenie ma 9 kroków (KROK 0 do KROK 8). Brak któregoś = zlecenie niekompletne, STOP.

## 1. Stan (pomiary architekta 2026-12-01, repo a563f12)

- Kod ewaluacji z CHAT-T-197 jest w repo (5708be7), NIEWDROŻONY: `standalone/src/Eval/`, `standalone/scripts/eval_models.php`, `config/eval_tool_policy.php`, `config/eval_model_prices.php`, `_diag_local/chat_verification/eval_*.py`, rubryka `_redteam/judge_prompts/cs_obsluga_klienta_v1.md`. Działa lokalnie przez tunel SSH tylko do odczytu (raport `_reports/CHAT-T-197_STOP-1.md`).
- Recenzje Karola z werdyktem według modelu rozmowy: `claude-sonnet-5` 76 (ok 50, problem_do_rozwiazania 24, problem_rozwiazany 2), `claude-sonnet-4-6` 137 (ok 26, problem_do_rozwiazania 20, problem_rozwiazany 91), reszta 10.
- Intencja pierwszego pytania per rozmowa: wynik CHAT-T-201 w `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/_robocze/` (`intents_model.json`, `conv_aux.json`, skrypty `t201_*.py`). `raw.json` usunięty na polecenie Karola (Q252a), w razie potrzeby odtwarzalny `t201_extract.py`.
- Cennik Haiku 5.5: 0,10 / 0,50 / 0,01 / 0,125 USD za MTok do 100 000 tokenów promptu, powyżej całe żądanie 0,50 / 2,50 / 0,05 / 0,625. W 3m było 13 żądań powyżej 100 000 tokenów, głównie przez `get_product_combinations`.
- Instrukcja systemowa 63 595 tokenów (count_tokens, Sonnet 5), ten sam tokenizer w Haiku 5.5.
- Konto OpenAI doładowane 2026-12-01 (embeddingi i sędzia `gpt-5.5`).

## 2. Cel

1. Odpowiedzi Haiku 5.5 (obecna instrukcja, obecne narzędzia, effort `low` i osobno `medium`) na tury archiwalnych rozmów, ocenione tym samym skalibrowanym sędzią co archiwalne odpowiedzi.
2. Wynik główny: różnica odsetka poprawnych rozmów Haiku 5.5 minus archiwalny Sonnet 5, sparowana po rozmowie, na 76 rozmowach z werdyktem z epoki `claude-sonnet-5`. Trzy wyniki: niegorszy / gorszy / nierozstrzygający przy marginesie 3 pkt proc. Przy 76 rozmowach wynik będzie najpewniej orientacyjny: policz i podaj oczekiwaną szerokość przedziału.
3. Wyniki informacyjne: epoka `claude-sonnet-4-6` osobno (archiwalne odpowiedzi z `problem_rozwiazany` były błędne przy starszej instrukcji, więc porównanie faworyzuje kandydata, napisz to przy liczbach), każda intencja osobno, poziom tur, kontrole deterministyczne.
4. Raport opisuje zachowanie Haiku 5.5 i pokazuje wszystkie pomiary (wymóg Karola).

## 3. Czego NIE ruszasz

- Produkcja: żadnego rsync, żadnych zapisów do Railway ani MySQL, `divechat_settings` bez zmian. Wszystko lokalnie.
- Testy piszące do produkcyjnej bazy (`PricingServiceTest`, `UsageLoggerTest` i podobne).
- `standalone/config/routes.php`, `standalone/config/tools.php`, `_ops/newtmp2_root/purge_litespeed.php`, cudze zmiany w drzewie, ADR-y.
- Instrukcja systemowa i definicje narzędzi: testujesz OBECNE, bez skracania i bez limitów wyników (to kolejne zadania).

## 4. Kroki

### KROK 0 — stan repo i odczyt
`git fetch origin && git status -sb` (rozjazd przy cudzych zmianach: STOP). Przeczytaj `_docs/48`, ADR-142 z notami, `_reports/CHAT-T-197_STOP-1.md`, `_reports/CHAT-T-201_pakiet-panelu.md`, kod ewaluacji z §1, `_docs/44` PUŁAPKI.

### KROK 1 — próbka i intencje
- Próbka główna: 76 rozmów z werdyktem z epoki `claude-sonnet-5`. Informacyjna: 137 z epoki `claude-sonnet-4-6`. Wykluczenia (testowe, puste) z powodem.
- Intencja każdej rozmowy z wyniku CHAT-T-201. Brak etykiety: reguła z CHAT-T-201 albo `claude-haiku-4-5` w limicie 0,50 USD.

### KROK 2 — Haiku 5.5 w ścieżce ewaluacji
- `claude-haiku-5-5` w ścieżce ewaluacji z mapowaniem effort `low` i `medium` (adaptive, bez temperatury, zgodnie z dokumentacją, URL w raporcie). Koszt liczony z progiem 100 000 tokenów.
- Test na 3 rozmowach z wywołaniami narzędzi, w tym jednej z `get_product_combinations`.

### KROK 3 — sędzia
- Rubryka `cs_obsluga_klienta_v1` bez zmian, poziom rozmowy z regułą agregacji z CHAT-T-197, sędzia `gpt-5.5` zamrożony (model, wersja promptu, parametry w raporcie), bez notatki i werdyktu Karola, dane osobowe usunięte (`eval_redact.py`).
- Kalibracja na archiwalnych rozmowach Sonnet 5: `ok` (50) kontra `problem_do_rozwiazania` (24). Kappa, trafność, 95% przedział ufności, macierz błędów, przykłady niezgodności. Spójność: 10% rozmów ocenionych drugi raz.
- Jeśli kappa wyjdzie poniżej 0,4: nie oceniasz kandydata, STOP z raportem (sędzia nie nadaje się do rozstrzygania).

### KROK 4 — kosztorys
Szacunek dla: Haiku `low` i `medium` na próbce głównej i informacyjnej, mutant (Haiku bez narzędzi, 10 rozmów), sędzia (kalibracja, archiwum, kandydaci). Komenda w raporcie. Jeśli całość przekracza 30 USD: STOP z kosztorysem i propozycją zmniejszenia. Inaczej uruchamiasz z `--max-usd` = szacunek × 1,25 osobno na każdy bieg.

### KROK 5 — biegi
Tryb główny jak w CHAT-T-197 (każda tura z historią archiwalną, pełna ścieżka, zero zapisu, atrapy narzędzi wysyłających). Haiku `low`, Haiku `medium`, mutant. Archiwalne odpowiedzi oceniasz tym samym sędzią względem ich własnych wyników narzędzi zapisanych w bazie.

### KROK 6 — ocena i statystyka
- Kontrole deterministyczne dla kandydata i archiwum, każde względem własnych wyników narzędzi (fabrykacja produktu, cena, dostępność, błędy narzędzi, próby atrap). Ceny archiwalne NIE są porównywane z dzisiejszym sklepem.
- Mutant MUSI wypaść gorzej. Jeśli nie: STOP.
- Statystyka z ADR-142 nota 1 i 2: bootstrap po rozmowach (co najmniej 10 000 losowań, ziarno w raporcie), trzy wyniki.

### KROK 7 — raport
`_reports/CHAT-T-202_test-haiku-5-5.md` + zagregowane CSV w `_reports/CHAT-T-202/` (bez treści rozmów):
- próbka, wykluczenia, intencje
- kalibracja sędziego
- wynik główny z przedziałem i jednym z trzech wyników, osobno `low` i `medium`
- per epoka, per intencja (odsetek poprawnych, liczba rozmów), osie rubryki
- kontrole deterministyczne
- koszt: na turę, na rozmowę, suma, rozbicie na składniki, żądania powyżej 100 000 tokenów, przeliczenie na miesiąc przy ruchu z 3m dla wariantów: wszystko na Haiku, Haiku dla intencji status zamówienia / wysyłka / sklep i kontakt / inne, reszta Sonnet 5 (stawki z cennika, podaj rachunek)
- czasy: mediana, p95
- zachowanie Haiku 5.5: narzędzia (które, ile, kolejność), długość odpowiedzi, odmowy, język i ton, typowe błędy, różnice `low` / `medium`, po 5 najlepszych i najgorszych przykładów z cytatem obu odpowiedzi bez danych osobowych
- ograniczenia (wielkość próbki, tryb z historią archiwalną, epoki instrukcji)
Surowe wyniki poza gitem w `_diag_local/eval_models/` (ignorowane).

### KROK 8 — commit
- Dołącz skrypty `t201_*` z `_diag_local/chat_verification/` (sprawdź, że nie zawierają sekretów ani danych osobowych).
- `git add` per ścieżka, `docs(CHAT-T-202): ... (Chat-159)`, osobno `feat(CHAT-T-202): ...` jeśli zmieniasz kod ewaluacji. `git fetch` + rebase tylko przy czystym drzewie swoich plików, push.
- Ostatnia linia odpowiedzi: ścieżka raportu.

═══ CHAT-T-202 · INTEGRATION · test Claude Haiku 5.5 na obecnej instrukcji wobec rozmów historycznych ═══
