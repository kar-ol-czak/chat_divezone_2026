═══ CHAT-T-201 · INTEGRATION · KROK 7 ═══

# CHAT-T-201: pakiet danych dla panelu ekspertów (Chat-159)

Instancja: CC integration. Data: 2026-12-01. Baza zlecenia: commit 0e73ed0, praca na main zgodnej z origin/main (HEAD 2797a1b, git fetch 2026-12-01).
Wykonane KROK 0 do KROK 7. Tylko odczyt baz. Na serwer nic nie wysłano, jedyne połączenie SSH to odczyt sum md5 plików.
raport: _reports/CHAT-T-201_pakiet-panelu.md

## 0. Najważniejsze

- Pakiet (zanonimizowany, poza repo): `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/pakiet/`. 63 pliki: `README.md`, `pomiary.md`, 19 CSV, `metrics.json`, `rozmowy/` (40 rozmów + indeks).
- Do repo: ten raport i 19 zagregowanych CSV w `_reports/CHAT-T-201/` (wersja `05_kategorie_problemow.csv` bez cytatów z notatek).
- Test anonimizacji całego pakietu: 0 e-maili, 0 telefonów, 0 numerów zamówień, 0 UUID, 0 kodów pocztowych, 0 parametrów URL, 0 nazw infrastruktury. Trafienia fałszywe opisane w sekcji 7.
- Płatne API: klasyfikacja intencji `claude-haiku-4-5` 0,149 USD (limit 3 USD). Poza tym tylko `count_tokens`.
- Znalezisko poboczne do decyzji Karola (sekcja 8.1): przykład referencji zamówienia w instrukcji systemowej (`AODMYANNV`) jest referencją realnego zamówienia.

## 1. KROK 0: odczyt i zgodność z produkcją

- `git fetch origin`: main = origin/main. Cudze zmiany w drzewie nietknięte (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`, nieśledzone).
- Przeczytane: `_docs/44` PUŁAPKI, `_docs/46` §2 do §4, `CLAUDE.md`, `SystemPrompt.php`, `ChatService.php`, `ClaudeProvider.php`, `config/tools.php`, `AIModel.php` (mapowanie effort, rezerwa myślenia), `_reports/CHAT-T-197_STOP-1.md`, `eval_redact.py`, `eval_build_sample.py`, ADR-138.
- Zgodność kodu z produkcją (md5 lokalne kontra serwer, 2026-12-01): `SystemPrompt.php` i 16 plików `src/Tools/*.php` identyczne z 0e73ed0. `ChatService.php` i `ClaudeProvider.php` na produkcji = wersja e4fe6d2 (sprzed niewdrożonego CHAT-T-197). Logika cache bez różnic między tymi wersjami (diff). Pomiary tokenów instrukcji i narzędzi zrobione na 0e73ed0 (git archive do katalogu tymczasowego), czyli na kodzie produkcyjnym. Zmiany CHAT-T-200 (c1f5e52) nie zmieniają opisów narzędzi (diff).
- Ustawienia panelu (odczyt `divechat_settings`): `model_primary = claude-sonnet-5`, `model_escalation = claude-opus-4-7`, `reasoning_effort = minimal`, `max_tokens = 1536`, temperatura 0,6.
- Z kodu produkcyjnego: `minimal` → `effort: low`, thinking adaptive, `display: omitted`, faktyczne `max_tokens` = max(1536, 1024 + 4096) = 5120. `model_escalation` wczytywany w `loadSettings`, nigdzie nieużywany (grep e4fe6d2). W danych 0 żądań Opus.

## 2. Zbiór danych i wykluczenia

Zrzut 2026-12-01 17:07:16 UTC (jedna transakcja tylko z SELECT, wycofana). Zapytania:

```sql
SELECT id, (ps_customer_id IS NOT NULL AND ps_customer_id > 0) AS logged_in, messages, tools_used,
       tokens_input, tokens_output, estimated_cost, started_at, updated_at, model_used,
       response_times, search_diagnostics, knowledge_gap, cache_read_tokens, cache_creation_tokens,
       (nudge_sid IS NOT NULL) AS has_nudge, (chip_path IS NOT NULL) AS has_chip
FROM divechat_conversations ORDER BY id;
SELECT id, conversation_id, role, content, tool_calls, created_at FROM divechat_messages ORDER BY conversation_id, id;
SELECT id, conversation_id, message_id, model_id, input_tokens, output_tokens, cache_read_tokens,
       cache_creation_tokens, cost_total_usd, created_at, latency_ms, tool_calls
FROM divechat_message_usage ORDER BY conversation_id, id;
SELECT conversation_id, status, verdict, note, created_at, updated_at, (updated_by IS NOT NULL) AS set_by_user
FROM divechat_conversation_review ORDER BY conversation_id;
```

Liczności: 1766 rozmów, 17 032 wiadomości, 8085 wierszy zużycia, 394 recenzje. Powiązanie zużycie → wiadomość: 8082 z 8082 wierszy z `message_id`. Strefy czasowe sprawdzone: trzy tabele w UTC (różnica zapis wiadomości → wiersz zużycia, mediana −0,19 s).

Reguła wykluczenia (kolejność, pierwsza pasująca):

| reguła | rozmowy |
|---|---|
| T1 wiadomość klienta zaczyna się od `[REPLAY]` | 37 |
| T2 w treści klienta `[test` albo `[eval` | 7 |
| T3 w notatce recenzji `[test `, „nie klient” albo notatka zaczyna się od „test bota” (reguła E) | 45 |
| T4 pierwsza wiadomość to samo „test…” | 0 |
| pusta (brak wiadomości klienta) | 36 |
| bez żadnej odpowiedzi bota | 17 |
| **włączone** | **1624** |

Rozmów architekta i CC bez znacznika `[REPLAY]`, `[test` albo reguły E nie da się odróżnić od klienckich. Na rozmowach wykluczonych są 62 recenzje.

## 3. Wyniki w skrócie (pełne tabele: `pomiary.md` w pakiecie, CSV)

Okno 3m = 2026-08-19 do 2026-11-18 (695 rozmów, 100% Sonnet 5).

- **Ruch (3m):** 2065 tur, 2,97 tury na rozmowę (mediana 2, p95 7), 35,7% rozmów jednoturowych, wiadomość klienta mediana 33 znaki, odpowiedź bota mediana 473 znaki. Od W28 do W46 od 36 do 77 rozmów tygodniowo.
- **Instrukcja:** 63 588 tokenów (zgodnie z pomiarem architekta 63 595, różnica 7 = minimalna wiadomość), 79 sekcji. Największa: dobór rozmiaru pianki 3983 (6,3%). Narzędzia: 9755 tokenów (14 narzędzi 9401 + narzut systemowy 354, zgodny z dokumentacją Anthropic). Stały narzut żądania 73 399.
- **Żądanie Sonnet 5 (cała epoka, 4510 żądań):** prompt mediana 75 467, p95 82 874, maks. 201 257, powyżej 100 000: 26. Prefiks w cache 73 275, część poza cache mediana 2259 (szacunek: wyniki narzędzi bieżącej tury średnio 1033, historia średnio 2600). Wyjście mediana 241.
- **Żądania na odpowiedź (Sonnet 5):** średnio 1,67, 49,4% jedno żądanie, 0,6% osiąga limit 5.
- **Cache (Sonnet 5):** 22,9% żądań zapisuje cache. Przy odstępie powyżej 5 min od poprzedniego żądania Claude z dowolnej rozmowy zapis w 92 do 99% żądań, poniżej 5 min około 0%.
- **Koszt (Sonnet 5, 2026-07-27 do 2026-12-01):** 285,65 USD, w tym zapis cache 188,79 (66,1%), odczyt cache 50,91, wejście 33,31, wyjście 12,64. Okno 3m: 221,62, zapis cache 67,0%. Miesięcznie od 65,81 (wrzesień) do 87,45 (sierpień). Rozmowa mediana 0,23, średnia 0,32, maks. 10,13. Odpowiedź mediana 0,06, p75 0,19.
- **Czas odpowiedzi (Sonnet 5, 3m):** mediana 7,35 s, p95 21,95 s (po stronie serwera).
- **Narzędzia (3m):** 1588 wywołań, `search_products` 56,9%, 50,4% odpowiedzi bez narzędzia. `recommend_wetsuit_size` zwraca „brak tabeli rozmiarów” w 44,8% wywołań. Pojedynczy wynik `get_product_combinations` do około 110 000 tokenów (szacunek, p95 9321). `knowledge_gap` 0,14% rozmów.
- **Intencje:** wybór produktu 37,7%, inne 15,4%, wiedza 10,5%, dostępność i cena 9,8%, status zamówienia 9,3%, rozmiar 6,2%, sklep i serwis 5,8%, wysyłka 5,4%.
- **Jakość:** 209 rozmów z werdyktem (153 ustawione przez recenzenta). Okno 3m: 64 ocenione, 41 ok, 23 problem (35,9%). Recenzje nie są próbą losową. 95 notatek recenzentów w 14 kategoriach, najliczniejsza „niewłaściwy dobór produktu” (26).

## 4. Metody

- Tokeny instrukcji: `count_tokens`, `claude-sonnet-5`, sekcje = nagłówki wielkimi literami poprzedzone pustą linią, metoda prefiksów skumulowanych (suma = całość). Narzędzia: metoda krańcowa.
- Kalibracja znaki → tokeny: `count_tokens` na próbce (ziarno 201) do 15 wyników każdego narzędzia, 40 wiadomości klienta, 40 odpowiedzi bota. Współczynniki od 1,72 do 2,19 znaku na token.
- Tura i długości: zapis rozmowy JSON (`messages`, źródło panelu i historii modelu). Czasy: `divechat_messages.created_at`. Żądania: `divechat_message_usage` przez `message_id` → tura.
- Cache według odstępu: odstęp od poprzedniego żądania Claude w całej bazie (prefiks wspólny dla wszystkich rozmów) i osobno w tej samej rozmowie.
- Koszt: stawki z platform.claude.com/docs/en/about-claude/pricing (odczyt 2026-12-01 przez WebFetch): Sonnet 5 2 / 10 / 0,20 / 2,50, Sonnet 4.6 3 / 15 / 0,30 / 3,75, Haiku 4.5 1 / 5 / 0,10 / 1,25, Opus 4.7 5 / 25 / 0,50 / 6,25. Nie z `divechat_model_pricing`.
- Intencje: reguła narzędzi pierwszej tury (145 rozmów), reszta Haiku 4.5 (1479, partie po 40, tekst po `redact_text` i obcięty do 500 znaków, twarda rezerwacja budżetu przed każdym żądaniem). Kontrola ręczna 30 losowych etykiet: zgodne z treścią, sporne przypadki graniczne (np. voucher jako „status zamówienia”).
- Kategorie notatek: reguły słów kluczowych, wieloetykietowe, dopisy zamykające („ZAMKNIETE…”, „[architekt…]”) odcinane przed klasyfikacją. Cytaty: najpierw notatki z jedną kategorią.

## 5. KROK 6: próbka 40 rozmów

5 na intencję, w intencji do 2 z problemem, do 2 z ok, reszta bez werdyktu, najpierw Sonnet 5 (36 Sonnet 5, 4 Sonnet 4.6), ziarno 201. Mapowanie R01..R40 → id rozmowy tylko w katalogu roboczym (`_robocze/sample_mapping.json`), nie w pakiecie. Anonimizacja: `redact_text`/`redact_obj` z `eval_redact.py` bez zmian w tym pliku, dodatkowo w `t201_sample.py`: adresy usług zewnętrznych, godziny zdarzeń (zostaje data), jedno nazwisko znalezione ręcznym przeglądem („Polecone od …”, R37).

## 6. Pliki

W repo (commit tego zadania): `_reports/CHAT-T-201_pakiet-panelu.md`, `_reports/CHAT-T-201/*.csv` (19).

Poza repo:
- `…/PANEL_CHAT-159/pakiet/`: pakiet dla panelu.
- `…/PANEL_CHAT-159/_robocze/`: surowy zrzut `raw.json` (72 MB, **zawiera dane osobowe**, nie jest częścią pakietu), wyniki `count_tokens`, kalibracji i intencji, mapowanie próbki. Do usunięcia albo zachowania decyzją Karola.

Skrypty (niezacommitowane, zlecenie mówi „do repo tylko CSV i raport”), w `_diag_local/chat_verification/`: `t201_dump_prompt.php`, `t201_prompt_sections.py`, `t201_extract.py`, `t201_calibrate.py`, `t201_analyze.py`, `t201_intents.py`, `t201_notes.py`, `t201_sample.py`, `t201_prompt_csv.py`. Odtworzenie pakietu wymaga tych plików. **Czeka na decyzję Karola:** dołączyć je do repo osobnym commitem czy zostawić lokalnie.

## 7. Test anonimizacji (KROK 6, cały pakiet, 63 pliki)

| wzorzec | trafienia | ocena |
|---|---|---|
| e-mail | 0 | |
| telefon 9 cyfr | 2 | fałszywe: sumy tokenów 254544462 i 197842500 w `02_tokeny_i_koszt_na_zadanie.csv` |
| telefon stacjonarny 2+7 | 0 | |
| referencja zamówienia (9 wielkich liter) | 31 | fałszywe: słowa z instrukcji (ABSOLUTNA, KRYTYCZNE, PIERWSZEJ, SKAFANDRA i 15 innych) |
| numer zamówienia w kontekście „zamówienie nr” | 0 | |
| kod pocztowy | 0 | |
| UUID | 0 | |
| ciąg 10+ cyfr (przesyłka) | 0 | |
| URL z parametrami | 0 | |
| infrastruktura (host bazy, ścieżki serwera, prefiksy tabel, klucze) | 0 | |
| lista 28 częstych imion i nazwisk | 2 | fałszywe: „marek” (dopełniacz od „marka”) |

Pierwszy przebieg testu wykrył `api.openai.com` w wyniku narzędzia (R05), nazwisko w R37 i referencję `AODMYANNV` w opisie sekcji instrukcji. Wszystkie trzy zamaskowane, test powtórzony z wynikiem jak w tabeli.
Ograniczenie: imię bez znacznika i spoza listy nie jest wykrywane automatycznie. Próbkę przejrzałem pod kątem par słów pisanych wielką literą (poza jednym nazwiskiem same marki, modele i kategorie).

## 8. Znaleziska poboczne (nie realizowane, do osobnych zadań)

1. **Instrukcja systemowa używa realnej referencji zamówienia jako przykładu.** `AODMYANNV` stoi w `SystemPrompt.php` w czterech miejscach (sekcje statusów zamówień, w tym przykład wywołania `check_order_status(order_reference="AODMYANNV", customer_email="jan@example.com")`). W danych rozmów wynik `check_order_status` dla tej referencji zwraca realne zamówienie (status „Wysłane”, data i kwota). Nie sprawdzałem, czy narzędzie zwróci dane bez zgodnego e-maila. Do decyzji Karola.
2. `model_escalation = claude-opus-4-7` w panelu nie działa (kod go nie czyta). Znane z CHAT-T-197, potwierdzone na kodzie produkcyjnym e4fe6d2.
3. `recommend_wetsuit_size` zwraca „Nie znaleziono tabeli rozmiarów” w 42,2% wywołań (cała historia, 49 ze 116).
4. W 80 rozmowach dziennik `divechat_messages` ma inną liczbę wiadomości klienta niż `messages` (znany błąd dual-write z pamięci projektu).

## 9. Czego nie sprawdziłem

- Treści bloków `thinking` (nie są zapisywane) i `stop_reason` (nie jest zapisywany), więc nie wiem, ile odpowiedzi ucięło `max_tokens`. Maksymalne zapisane wyjście to 1813 tokenów przy limicie 5120.
- Kosztów epok OpenAI (brak stawek z oficjalnego źródła w tym zadaniu).
- Opóźnień po stronie przeglądarki (strumieniowanie, sieć).
- Poprawności merytorycznej odpowiedzi poza werdyktami recenzentów.
- Rozmów spoza bazy czatu (mail, telefon).
- Liczby rozmów architekta i CC bez znaczników testowych.

═══ CHAT-T-201 · INTEGRATION · KROK 7 ═══
