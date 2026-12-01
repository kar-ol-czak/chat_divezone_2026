═══ CHAT-T-201 · INTEGRATION · pakiet danych dla panelu ekspertów: optymalizacja kosztu i jakości czatu ═══

# CHAT-T-201 — pomiary z historii rozmów, zanonimizowany pakiet dla panelu

Autor: architekt. Data: 2026-12-01. Karta: Chat - 159. Decyzje Karola: Q248, Q249a, Q250a. ADR-142 nota 3. Zlecenie ma 8 kroków (KROK 0 do KROK 7).

## 1. Po co

Panel trzech ekspertów z różnych rodzin modeli oceni, czy czat działa optymalnie, i zaproponuje zmiany (stopniowanie modeli, instrukcja systemowa, cache, opisy narzędzi, wyszukiwanie). Panel dostaje WYŁĄCZNIE ten pakiet. Pakiet ma zawierać pomiary, nie wnioski. Interpretacje zostaw ekspertom.

## 2. Stan (pomiary architekta 2026-12-01, repo fa5df42)

- `SystemPrompt::buildStatic()`: 120 945 znaków, 63 595 tokenów (count_tokens, claude-sonnet-5). `buildVolatile()`: 74 znaki.
- `divechat_message_usage`, Sonnet 5, 30 dni: 573 wiersze, 141 rozmów, prompt na wiersz średnio 77 009, mediana 75 108, maks. 189 317 tokenów, wyjście średnio 262.
- 914 rozmów Sonnet 5 (2026-06-22 do 2026-11-18): wejście 16 882 517, wyjście 1 288 145, odczyt cache 258 295 941, zapis cache 76 796 997 tokenów.
- Panel ustawia: `model_primary = claude-sonnet-5`, `model_escalation = claude-opus-4-7`, `reasoning_effort = minimal`, `max_tokens = 1536`.
- Czat był wyłączony 2026-11-19 do 2026-12-01. Od 2026-12-01 włączony dla wszystkich.

## 3. Zasady

- Tylko odczyt baz (`sql.py`, `mysql.py` bez `--write`). NIE uruchamiasz testów, które piszą do produkcyjnej bazy (`PricingServiceTest`, `UsageLoggerTest`, patrz `_reports/CHAT-T-197_STOP-1.md`).
- Okno: cała historia z `divechat_conversations`, z podziałem na epoki modeli (`model_used`) i z wyróżnieniem ostatnich 3 miesięcy przed wyłączeniem (2026-08-19 do 2026-11-18). Każda liczba z oknem i zapytaniem.
- Bez rozmów testowych (`[REPLAY]`, `[test`, `[EVAL]`, rozmowy architekta i CC). Reguła wykluczenia i liczba wykluczonych w pakiecie.
- Dane osobowe: anonimizacja `_diag_local/chat_verification/eval_redact.py` (CHAT-T-197) rozszerzona w razie potrzeby. W pakiecie żadnych e-maili, telefonów, nazwisk, adresów, numerów zamówień i przesyłek, identyfikatorów klienta i sesji, parametrów URL. Bez ścieżek serwerowych, nazw hostów, sum kontrolnych, sekretów, nazw tabel z prefiksami produkcyjnymi tam, gdzie nie są potrzebne do zrozumienia.
- Płatne wywołania API: tylko `count_tokens` (bezpłatne) oraz klasyfikacja intencji z KROK 4 z twardym limitem 3 USD.

## 4. Kroki

### KROK 0 — odczyt
`git fetch origin && git status -sb`. Przeczytaj `_docs/44` PUŁAPKI, `_docs/46` §2-4, `CLAUDE.md`, `Chat/SystemPrompt.php`, `Chat/ChatService.php`, `AI/ClaudeProvider.php` (cache_control, pętla narzędzi, eskalacja), `config/tools.php` (tylko odczyt), `_reports/CHAT-T-197_STOP-1.md`, `eval_redact.py`.

### KROK 1 — kształt ruchu
Rozmowy na tydzień, tury użytkownika na rozmowę, znaki na wiadomość klienta i na odpowiedź bota (rozkłady: mediana, p75, p95, maks.), odstęp czasu między turami w rozmowie, odsetek rozmów jednoturowych.

### KROK 2 — skład promptu i koszt
- Instrukcja systemowa: lista sekcji (nagłówki albo logiczne bloki z `SystemPrompt.php`) z liczbą tokenów każdej (count_tokens) i jednym zdaniem, czego dotyczy.
- Opisy narzędzi: tokeny na narzędzie i razem (count_tokens z `tools`).
- Na żądanie do API: tokeny instrukcji, narzędzi, historii, wyników narzędzi, wyjścia (z danych albo rekonstrukcji, metoda opisana). Liczba żądań na odpowiedź (iteracje pętli narzędzi).
- Cache: jak ustawiony `cache_control` (z kodu), odsetek żądań z zapisem, a z odczytem, zależność od odstępu między turami (np. powyżej 5 minut), koszt w rozbiciu na wejście, wyjście, odczyt, zapis.
- Koszt na rozmowę i na odpowiedź według aktualnego cennika Anthropic (stawki z URL, nie z `divechat_model_pricing`), rozkład. Eskalacje: liczba, odsetek, koszt.
- Czasy odpowiedzi: mediana, p95.

### KROK 3 — narzędzia i wyszukiwanie
Częstość wywołań każdego narzędzia, liczba wywołań na odpowiedź, najczęstsze sekwencje, odsetek błędów narzędzi, wielkość wyników narzędzi w tokenach, odsetek odpowiedzi bez żadnego narzędzia, `knowledge_gap`.

### KROK 4 — intencje
Klasyfikacja pierwszego pytania klienta w każdej rozmowie (np. wybór produktu, rozmiar, dostępność lub cena, status zamówienia, wysyłka i zwroty, wiedza nurkowa, inne). Najpierw reguły na podstawie użytych narzędzi, model (`claude-haiku-4-5`) tylko dla niesklasyfikowanych, limit 3 USD. Rozkład intencji i koszt na intencję.

### KROK 5 — jakość
Werdykty Karola (`divechat_conversation_review`): rozkład, kategorie problemów z notatek (pogrupuj, zanonimizuj, cytaty krótkie), werdykt na intencję, werdykt na liczbę tur.

### KROK 6 — próbka rozmów
40 zanonimizowanych rozmów: przekrój intencji i werdyktów, z użytymi narzędziami i skróconymi wynikami narzędzi. Test anonimizacji: grep na wzorce e-maili, telefonów i numerów zamówień w całym pakiecie, wynik w raporcie.

### KROK 7 — pakiet, commit, raport
- Pakiet (zanonimizowany): `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/pakiet/` (poza repo): `README.md` (co jest w pakiecie, okna, metody, ograniczenia), `pomiary.md`, CSV z tabelami, `rozmowy/` (próbka).
- Do repo tylko zagregowane CSV i raport: `_reports/CHAT-T-201_pakiet-panelu.md` + `_reports/CHAT-T-201/*.csv`. Git: `git add` per ścieżka, `docs(CHAT-T-201): ... (Chat-159)`, push.
- Ostatnia linia odpowiedzi: ścieżka raportu.

═══ CHAT-T-201 · INTEGRATION · pakiet danych dla panelu ekspertów: optymalizacja kosztu i jakości czatu ═══
