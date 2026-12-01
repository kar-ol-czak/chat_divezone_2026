═══ CHAT-T-202 · ANEKS 1 · INTEGRATION · ślepa ocena parami przez Karola zamiast sędziego LLM ═══

Autor: architekt. Data: 2026-12-01. Decyzja Karola Q254a. ADR-142 nota 4. Aneks do `CHAT-T-202_INTEGRATION_test-haiku-5-5-wobec-historii.md`, zastępuje w nim KROK 3 (sędzia) i KROK 6 (statystyka sędziego). Reszta zlecenia obowiązuje (lokalnie, zero zapisów do produkcji, zero deployu). Aneks ma 6 kroków (A0 do A5).

## A0 — odczyt
Raport `_reports/CHAT-T-202_test-haiku-5-5.md`, ADR-142 nota 4.

## A1 — biegi Haiku 5.5
Haiku 5.5 effort `low` i `medium` na próbce głównej (76 rozmów Sonnet 5, w tym rozmowa 752 wg raportu) i informacyjnej (Sonnet 4.6), tryb jak w zleceniu. Mutant: Haiku `low` bez narzędzi, 10 rozmów. Limit łączny 10 USD, `--max-usd` na każdy bieg.

## A2 — kontrole deterministyczne
Dla kandydatów i archiwum, każde względem własnych wyników narzędzi: fabrykacja produktu, cena, dostępność, błędy narzędzi, próby atrap, język i waluta, linki spoza wyników narzędzi. Mutant MUSI wypaść gorzej, inaczej STOP.

## A3 — pary do oceny przez Karola
- 30 rozmów z próbki głównej, warstwowo: około 20 z werdyktem `ok`, około 10 z problemem, przekrój intencji, preferuj rozmowy do 3 tur klienta (czas czytania). Kandydat: Haiku `low` (odpowiada ustawieniu z panelu `minimal`).
- Jedna strona HTML (jeden plik, bez zewnętrznych zasobów), czytelna na telefonie: `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/ocena_reczna/pary.html`. Dla każdej rozmowy: numer pary (1–30), wiadomości klienta i pod każdą odpowiedź A i odpowiedź B. Przypisanie A/B losowe per para (ziarno zapisane), klucz w osobnym pliku `klucz.json` w tym samym katalogu, NIE na stronie.
- Bez informacji, który model, bez werdyktu i notatki Karola, bez kosztów. Dane osobowe usunięte (`eval_redact.py`).
- Krótka instrukcja na górze strony: ocena per para „A”, „B” albo „=” (remis), opcjonalnie uwaga. Odpowiedź Karol poda w czacie w formacie `1A 2B 3= ...`. Uwaga na stronie: ceny i dostępność w odpowiedziach mogą się różnić, bo jedna odpowiedź jest sprzed tygodni lub miesięcy.

## A4 — STOP
Zatrzymaj się z raportem: koszty biegów, wyniki kontroli deterministycznych, ścieżka `pary.html`. Czekasz na oceny Karola (przekaże je architekt przez `--resume`).

## A5 — po ocenach Karola
Odkoduj kluczem. Raport: liczba par wygranych przez Haiku, archiwum i remisów, z podziałem na werdykt i intencję, 95% przedział ufności dla udziału „Haiku nie gorszy” (wygrane + remisy) metodą Wilsona. Uzupełnij raport `_reports/CHAT-T-202_test-haiku-5-5.md` o wszystkie pomiary z KROK 7 zlecenia (koszty, czasy, zachowanie Haiku, przykłady, przeliczenie miesięczne dla obu wariantów). Commit i push jak w KROK 8.

═══ CHAT-T-202 · ANEKS 1 · INTEGRATION · ślepa ocena parami przez Karola zamiast sędziego LLM ═══
