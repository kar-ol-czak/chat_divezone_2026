═══ CHAT-T-197 · BACKEND · STOP-1 ═══

# CHAT-T-197 (zlecenie wersja 3): STOP-1, przed wdrożeniem

raport: _reports/CHAT-T-197_STOP-1.md
Baza: commit e4fe6d2, gałąź main zgodna z origin/main (git fetch 2026-12-01). Instancja: CC backend. Data: 2026-12-01.
Wykonane KROK 0 do KROK 7. Na serwer nic nie wysłano. Panel (`divechat_settings`) nietknięty. Czekam na „deployuj”.

## 0. Najpierw dwie sprawy, które wymagają Karola teraz

### 0.1 PILNE, produkcja: wyszukiwanie produktów nie działa od włączenia czatu dla wszystkich

Konto OpenAI używane przez czat nie ma środków. Każde wywołanie embeddingu kończy się `429 insufficient_quota` („You have no credits remaining”). Na tym kluczu stoją narzędzia `search_products` i `get_expert_knowledge` (EmbeddingService, `OPENAI_API_KEY`).

Dowody (tylko odczyt):
- Klucz `OPENAI_API_KEY` lokalny i produkcyjny jest ten sam (porównanie md5 wartości, wartości nie wypisano).
- Ostatnie udane wyszukiwanie w bazie: rozmowa 1822, 2026-11-18 13:13 UTC.
- Pierwsze z błędem braku środków: rozmowa 1831, 2026-12-01 08:54 UTC (`[REPLAY]`).
- Rozmowa klienta 1832, 2026-12-01 15:22 UTC („czy są czarne VDS smart?”): oba `search_products` zwróciły ten błąd. Czat jest włączony dla wszystkich od 13:24 (CHAT-T-199).
- Moje biegi KROK 3 (od 15:53 UTC) dostały ten sam błąd przy każdym wyszukiwaniu.

Skutek: klienci dostają odpowiedzi bez danych z wyszukiwarki. Naprawa leży poza tym zleceniem (doładowanie konta OpenAI albo zmiana klucza). Nic nie zmieniałem.
Ten sam brak środków blokuje ewaluację: bez embeddingów narzędzia wyszukiwania w ewaluacji zwracają błąd, a sędzia `gpt-5.5` (OpenAI) nie odpowiada. Etapu A nie da się rzetelnie wykonać, dopóki konto nie ma środków.

### 0.2 Mój błąd: dwa testy zapisały do produkcyjnej bazy Railway

Myliłem się. Twierdziłem, że uruchamiam testy jednostkowe bez bazy. Dwa z nich (`standalone/tests/PricingServiceTest.php`, `standalone/tests/UsageLoggerTest.php`) łączą się z bazą z lokalnego `.env`, czyli z produkcyjną Railway, i zapisują. Uruchomiłem je ok. 15:42 UTC (PricingServiceTest dwa razy).

Co zapisały i stan po sprawdzeniu:
- PricingServiceTest: `UPDATE divechat_model_pricing` dla `claude-haiku-4-5` (wejście 1,00 na 1,50 i z powrotem na 1,00). Stawki po teście: 1,00 / 5,00 / 0,10 / 1,25, czyli jak przed. Zmieniło się `updated_at` (poprzedniej wartości nie da się odtworzyć). Haiku 4.5 nie jest używany przez czat.
- UsageLoggerTest: `INSERT` testowej rozmowy (id 1834) z wierszami zużycia, potem `DELETE`. Sprawdzone: rozmowy 1834, jej wierszy w `divechat_message_usage`, `divechat_messages` i recenzji nie ma. Zużyty numer z sekwencji.

Więcej tych testów nie uruchamiałem. Pozostałe uruchomione testy nie mają połączeń z bazą (sprawdzone grepem na `getInstance` i `Config::load`). Pułapkę zapisałem w pamięci sesji i dopiszę do `_docs/44` PUŁAPKI w KROK 11.

## 1. KROK 0: stan repo i odczyt

- `git fetch origin`: lokalna main = origin/main (e4fe6d2), nic do ściągnięcia. Cudze zmiany w drzewie nietknięte (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`, nieśledzone).
- Przeczytane: ADR-142 z notami 1 i 2, ADR-139, ADR-051 (nagłówki), `_docs/44` PUŁAPKI, `CLAUDE.md`, `AIModel`, `AIProviderFactory`, `ClaudeProvider`, `PricingService`, `ChatService`, `ConversationStore`, `UsageLogger`, `DbHealthAlert`, `SettingsStore`, `config/tools.php`, klasy `src/Tools/` (pod kątem skutków zewnętrznych), `MysqlProductEnrichmentService` (pola cen), `sql/043`, `_redteam/tools/judges.py`, `meta_eval.py`, recenzja Codex `codex_1.md` (katalog `Aplikacje/_CC_BIEGI_CHAT/`, poza repo).
- Rozjazd z `CLAUDE.md`: sekcja „DRYF config/tools.php” jest nieaktualna. Produkcyjny `config/tools.php` jest identyczny z repo (`diff` pusty, 2026-12-01). Rdzeń backendu też: md5 lokalnie = produkcja dla ChatService, ClaudeProvider, AIModel, AIProviderFactory, ConversationStore, UsageLogger, DbHealthAlert, ToolRegistry, public/index.php. Baza zmian jest czysta.

## 2. KROK 1: rekonesans (tylko odczyt)

### 1a. Klasyfikacja narzędzi z rejestru produkcyjnego (14)

| narzędzie | klasa | uzasadnienie z kodu |
|---|---|---|
| search_products | odczyt | ProductSearch: SELECT pgvector, embedding OpenAI (koszt, bez zmiany stanu), enrichment MySQL SELECT, EditorialPicksService tylko `getActiveBoosts` |
| get_product_details | odczyt | ProductDetails: enrichment MySQL SELECT |
| get_expert_knowledge | odczyt | ExpertKnowledge: embedding OpenAI + SELECT `encyclopedia_chunks` |
| check_order_status | odczyt | OrderStatus: trzy SELECT MySQL (zamówienie, historia statusu, przewoźnik) |
| **resend_order_info** | **skutek zewnętrzny** | ResendOrderInfo::execute: POST do modułu PS `resend_order_info`, który wysyła mail do klienta |
| get_shipping_info | odczyt | ShippingInfo: SELECT Railway + SELECT MySQL |
| get_international_shipping | odczyt | InternationalShipping: SELECT MySQL |
| get_shop_links | odczyt | GetShopLinks: SELECT Railway |
| get_shop_schedule | odczyt | ShopCalendar + DbOverrideProvider SELECT |
| get_curated_recommendations | odczyt | SELECT Railway + enrichment |
| get_popular_products | odczyt | SELECT MySQL `pr_orders` + enrichment |
| recommend_wetsuit_size | odczyt | SizeRecommender: SELECT MySQL `divezone_attr_*` |
| get_product_combinations | odczyt | SELECT MySQL |
| find_wetsuits_by_measurements | odczyt | SELECT MySQL + enrichment |

MySQL sklepu: `MysqlConnection::query` odrzuca wszystko poza SELECT/SHOW/DESCRIBE, użytkownik bazy ma tylko SELECT (opis w `mysql.py`). Zapis tej klasyfikacji: `standalone/config/eval_tool_policy.php`.

### 1b. Zapisy na ścieżce ChatService

| miejsce | zapis |
|---|---|
| ConversationStore::startOrResume | INSERT `divechat_conversations` (nowa sesja) albo UPDATE `chip_path` |
| ConversationStore::appendMessage | INSERT `divechat_messages`: user, assistant w każdej iteracji, tool przy każdym narzędziu |
| UsageLogger::logMessage | INSERT `divechat_message_usage` + UPDATE agregatów na `divechat_conversations` (tokeny, cache, `estimated_cost`) |
| ConversationStore::save | UPDATE `divechat_conversations`: messages, tools_used, model_used, response_times, dopisanie `search_diagnostics`, `knowledge_gap` (OR) |
| UsageLogger::getConversationCost | tylko SELECT (kurs USD z `divechat_exchange_rates`, `getUsdToPln` bez zapisu) |
| DbHealthAlert::maybeAlert (błąd narzędzia) | INSERT `divechat_db_alerts` + `mail()` |
| SettingsStore::getAll | SELECT + zapis pliku cache `var/cache` (lokalny plik, nie baza) |
| resend_order_info | mail do klienta (przez moduł PS) |
| CostGuard, RateLimiter | w `ChatController`, poza `ChatService`, ewaluacja ich nie woła |

`model_escalation` nie jest używany w kodzie ChatService (ładowany w `loadSettings`, nigdzie nie czytany). Eskalacji w ewaluacji nie ma czego mierzyć: pole `escalation` w wynikach ma wartość null z tym uzasadnieniem.

### 1c. Dokumentacja Anthropic (odczyt 2026-12-01)

| fakt | Sonnet 5.5 | Haiku 5.5 | źródło |
|---|---|---|---|
| ID | `claude-sonnet-5-5` | `claude-haiku-5-5` | platform.claude.com/docs/en/about-claude/models/overview |
| thinking | adaptive (domyślnie włączone), `enabled`+`budget_tokens` = 400 | to samo | platform.claude.com/docs/en/build-with-claude/thinking, tabela „Configuring thinking” |
| display domyślne | `omitted` (pusty `thinking` + `signature`) | to samo | jw., „Controlling thinking display” |
| bloki thinking w pętli narzędzi | odsyłać kompletne i niezmienione, także puste | to samo | jw., „Preserving thinking blocks”, oraz platform.claude.com/docs/en/models/sonnet-5-5/migration-guide |
| temperature, top_p, top_k | niedomyślne = 400 | to samo | jw., sekcja o sampling parameters |
| effort | low, medium, high, xhigh, max (bez `minimal`), domyślnie high | te same pięć, domyślnie medium | platform.claude.com/docs/en/build-with-claude/effort |
| cennik USD/MTok (wejście / wyjście / odczyt / zapis 5 min) | 2 / 10 / 0,10 / 2,50 | do 100 000 tok. promptu: 0,10 / 0,50 / 0,01 / 0,125, powyżej: 0,50 / 2,50 / 0,05 / 0,625 | platform.claude.com/docs/en/about-claude/pricing |
| Sonnet 5 | 2 / 10 / 0,20 / 2,50, stawka 2/10 standardowa od 1.09.2026 | | jw., przypis 3 |

Prompt Haiku 5.5 liczony jako wejście + odczyt + zapis cache, żądanie powyżej progu płaci w całości wyższe stawki (sekcja „Long context pricing”).
Mapowanie panelowego `minimal`: na `low` dla obu modeli (ta sama ścieżka co Sonnet 5, decyzja Q32a). Dokumentacja zaleca `low` albo `medium` do czatu.

### 1d. Tokeny promptu na żądanie, Sonnet 5

Zapytanie: `divechat_message_usage WHERE model_id = 'claude-sonnet-5'`, prompt = input + cache_read + cache_creation. Okno: 2026-07-27 18:05 do 2026-12-01 15:22 UTC, 4571 żądań.

| p50 | p90 | p99 | max | > 100 000 |
|---|---|---|---|---|
| 75 443 | 80 857 | 89 075 | 201 257 | 26 (0,57%) |

Sumy w tym oknie: wejście 16 783 287, wyjście 1 281 765, odczyt cache 257 851 788, zapis cache 76 605 496. Haiku 5.5 ma ten sam tokenizer, więc te liczby przenoszą się 1:1.

## 3. KROK 2: kod ewaluacyjny bez zmiany zachowania produkcji

- `ChatService` dostaje zależności przez interfejsy: `AIProviderFactoryInterface`, `ConversationStoreInterface`, `SettingsSourceInterface`, `UsageSinkInterface`, `DbFailureAlerterInterface`, oraz opcjonalny `ToolLoopObserver` (domyślnie null). Obecne klasy dostały tylko `implements`. `public/index.php` bez zmian, podaje te same obiekty co dotąd.
- Implementacje ewaluacyjne (`standalone/src/Eval/`): magazyn bez zapisu z archiwalną historią, kolektor zużycia z kosztem progowym, alert bez maila i zapisu, zamrożone ustawienia panelu z podmienionym wyłącznie `model_primary`, obserwator z argumentami i pełnymi wynikami narzędzi, fabryka providera z klientem HTTP liczącym próby i rezerwującym budżet.
- Rejestr ewaluacyjny budowany w skrypcie z produkcyjnego `config/tools.php`: narzędzia `read` jako te same instancje, `external_effect` jako atrapa z identyczną definicją (identyczny prompt), która zwraca jawny błąd i loguje próbę. Narzędzie bez klasyfikacji = błąd startu.

Testy (`php standalone/tests/Chat/ChatServiceEvalPathTest.php`, bez sieci i bez .env): **50 OK, 0 FAIL**. Obejmują: sekwencję zapisów ścieżki produkcyjnej (identyczną z kodem e4fe6d2), brak połączeń PG i MySQL na ścieżce ewaluacyjnej, bloki thinking 1:1, fail-closed rejestru, klasyfikację wszystkich 14 narzędzi z `src/Tools` i z `config/tools.php`, koszt progowy Haiku na granicy 100 000 i 100 001 tokenów, twardy budżet, kształt żądania nowych modeli.
Kontrola dodatnia: z wyłączonym przekazaniem bloków w ChatService test daje 3 FAIL (C1 do C3), po przywróceniu 50 OK (md5 pliku przed i po identyczne).
Regresja istniejących testów offline: SystemBlocksTest 20/0, ThinkingRequestTest 46/0, TrimHistoryTest 23/0, DbHealthAlertTest 32/0, ResendOrderInfoTest 26/0, ChatControllerChipPathTest 15/0.

## 4. KROK 3: poprawka bloków thinking (zmienia produkcję dla Sonnet 5)

- `ClaudeProvider` zachowuje surowe bloki odpowiedzi (`AIResponse::providerContent`, dekodowane jako obiekty, żeby pusty `input` narzędzia został `{}`), `ChatService` dokłada je do wiadomości asystenta w pętli, `ClaudeProvider` odsyła je 1:1 w tej samej kolejności. Przed zapisem rozmowy klucz jest usuwany, bloków thinking nie utrwalamy. Historia z bazy idzie jak dotąd (tekst + tool_use), co dokumentacja dopuszcza poza bieżącą turą narzędzi.
- Dodatkowo `AIResponse::stopReason` (diagnostyka ewaluacji, produkcja go nie czyta).

Test integracyjny na realnym API (`php standalone/tests/AI/thinking_loop_integration.php --mysql-port 13306`), ścieżka ewaluacyjna, syntetyczne pytania bez danych klientów, dwa biegi:

| bieg | effort | wynik |
|---|---|---|
| 1 | panel (`minimal`→`low`) | Sonnet 5 i Sonnet 5.5: w obu turach dwie kolejne iteracje z narzędziem, zero błędów API. **Zero bloków thinking** w 12 odpowiedziach. Mutant bez błędu. |
| 2 | `high` (opcja testowa `--effort`) | Bloki thinking obecne (Sonnet 5: 3, Sonnet 5.5: 2) i odesłane 1:1, zero błędów API. Mutant (Sonnet 5.5 bez odsyłania, 4 bloki thinking w biegu) też **bez błędu i bez ostrzeżenia API**. |

Wniosek, zgodnie ze zleceniem zgłaszam wprost: mutant NIE daje błędu ani ostrzeżenia API. Dokumentacja opisuje to zachowanie („Mid-turn conflicts degrade gracefully … silently disables thinking”, sekcja Thinking). Poprawka jest wymogiem dokumentacji, nie naprawą widocznego błędu. Przy obecnym `low` modele w pomiarze nie myślały w pętli, więc praktyczna zmiana na produkcji jest znikoma.
Ograniczenie testu: wszystkie `search_products` w obu biegach dostały `429` z OpenAI (sprawa 0.1). Modele i tak wywołały narzędzie dwa razy z rzędu (ponowienie po błędzie), więc mechanizm pętli został sprawdzony, ale nie na prawdziwych wynikach wyszukiwania. Po doładowaniu OpenAI powtórzę test (koszt ok. 0,6 USD).
Koszt API KROK 3: 0,99 USD (6 plików stanu budżetu w `_diag_local/eval_models/`).

## 5. KROK 4: enum, cennik, koszt progowy

- `AIModel`: `claude-sonnet-5-5`, `claude-haiku-5-5`, provider claude, tier primary, adaptive thinking, odrzucanie temperatury, `minimal`→`low`. Panel pokaże je dopiero po migracji 044 (`SettingsController::buildAvailableModels` pomija modele bez aktywnego cennika, sprawdzone w kodzie).
- `sql/044_model_pricing_2026_12.sql`: UPDATE `claude-sonnet-5` na 2 / 10 / 0,20 / 2,50, INSERT `claude-sonnet-5-5` (2 / 10 / 0,10 / 2,50) i `claude-haiku-5-5` (0,10 / 0,50 / 0,01 / 0,125, próg niski). URL i data w komentarzu. Rollback przywraca 3 / 15 / 0,30 / 3,75 (odczyt sprzed zmiany) i usuwa dwa wiersze, z ostrzeżeniem o panelu.
- Pliki 044 są celowo BEZ `BEGIN/COMMIT`: jawny `COMMIT` w pliku obszedłby strażnik `--write` w `sql.py` (bez flagi zmiany i tak zostałyby zatwierdzone).
- `PricingService` produkcji nie zna progów (jedna stawka na model). Bez zmiany, zgodnie ze zleceniem. Skutek po ewentualnym przełączeniu na Haiku: koszt żądań powyżej 100 000 tokenów raportowany 5x za nisko (w Sonnet 5: 0,57% żądań). Ewaluacja liczy próg sama (`config/eval_model_prices.php`, `EvalPricing`).

## 6. KROK 5: skrypt ewaluacji i próbki

`standalone/scripts/eval_models.php`: argumenty `--model --sample --out --max-usd --variant (normal|no-tools|strip-thinking) --mode (next-turn|continuous)`, do tego `--conv-ids --limit-conv --run-label --mysql-host --mysql-port --effort (tylko test KROK 3) --sleep-ms`. JSONL: nagłówek biegu (model, tryb, wariant, sha256 próbki, zamrożone ustawienia panelu, lista narzędzi z klasą, git HEAD) i rekord na turę (odpowiedź, narzędzia z argumentami i wynikami, odpowiedzi modelu z typami bloków i stop_reason, tokeny w czterech kategoriach, koszt z progiem, liczba żądań powyżej 100 000, czas całości, API i narzędzi, próby HTTP, ponowienia, próby atrap, alerty bazy, wyczerpanie pętli). Wznawialny, kody wyjścia 0/2/3/4.
Twardy budżet sprawdzony na prawdziwym skrypcie: limit 0,01 USD, rezerwacja 0,26 USD na pierwsze żądanie, przerwanie przed wysłaniem, kod 3, stan zapisany, zero prób HTTP.
Klucz Anthropic jest wspólny z produkcją (md5 lokalny = serwerowy), więc domyślna przerwa między turami 1500 ms.

Próbki (`_diag_local/chat_verification/eval_build_sample.py`, tylko odczyt, wyniki w `_diag_local/eval_models/`):

| próbka | rozmowy | tury klienta | okno | uwagi |
|---|---|---|---|---|
| główna | 214: ok 76, problem_rozwiazany 94, problem_do_rozwiazania 44 | 700: 219 / 356 / 125 | 2026-06-04 do 2026-10-12 | sha256 81ac714db27736c2 |
| tryb ciągły | 15 najdłuższych z głównej | 195 (29, 22, 21, 20, 14, 13, 12, 10, 9, 8, 8, 8, 7, 7, 7) | | id: 1509, 637, 598, 1550, 1539, 712, 441, 419, 361, 354, 416, 1199, 358, 360, 418 |
| uogólnienie | 40 z puli 226, ziarno 197 | 106 | 2026-10-19 13:13 do 2026-11-18 13:13 UTC | koniec okna = ostatnia realna rozmowa przed wyłączeniem czatu |

Odrzucone z próbki głównej (9, wszystkie `problem_do_rozwiazania`): 453, 464, 466, 467, 468, 471, 472, 474 (`bez_asystenta`: w archiwum tylko pytanie klienta, `model_used` NULL, awaria backendu przed modelem, notatki „dlaczego nie poszła rozmowa dalej”), 1477 (`pusta`). Markery testowe `[REPLAY]`/`[test`: zero w próbce recenzowanej. Rozmowa 720 (pętla narzędzi wyczerpana bez odpowiedzi) zostaje: to wada modelu.
Odrzucone w oknie uogólnienia: 6 pustych.
Ruch w oknie 30 dni (wszystkie rozmowy): 232 rozmowy, 611 tur klienta. Podstawa przeliczenia kosztu na miesiąc w raporcie A.

`.gitignore`: dopisane `/_diag_local/eval_models/`. Wynik `git check-ignore -v _diag_local/eval_models/test.jsonl`:
`.gitignore:148:/_diag_local/eval_models/	_diag_local/eval_models/test.jsonl`

## 7. KROK 6: ocena (kod gotowy, biegi w KROK 9)

`_diag_local/chat_verification/eval_score.py` z modułami `eval_redact.py` i `eval_stats.py`. Podkomendy: selftest, dossiers, judge, deterministic, calibrate, compare, variability, mutant. `selftest`: OK.

**Reguła agregacji, ustalona teraz, przed kalibracją** (ta sama w kalibracji i teście, liczy ją kod): oś 1 albo 2 = błąd, tura poprawna = żadna oceniona oś nie ma 1 ani 2 (`nd` pomijane), rozmowa poprawna = wszystkie tury poprawne. Tura bez odpowiedzi (błąd API, pusta) = niepoprawna bez sędziego.

**Rubryka:** nowy plik `_redteam/judge_prompts/cs_obsluga_klienta_v1.md`. Sześć osi na turę (trafność, zgodność z wynikami narzędzi, dopasowanie produktów, kompletność, język, ton), skala 1 do 5 albo `nd`, uzasadnienie przed oceną. Jedno wywołanie sędziego na rozmowę (wszystkie tury), sędzia nie wie, który model odpowiadał, nie dostaje notatki ani werdyktu Karola. W trybie następnej tury dossier zawiera też `odpowiedz_w_historii` (archiwalna odpowiedź, na którą klient reagował w kolejnej turze), oznaczoną „nie oceniaj”, pomijaną w ostatniej turze i gdy jest identyczna. To jedyne miejsce, w którym archiwalna odpowiedź trafia do sędziego, zgodnie ze zleceniem tylko w ocenie kandydatów.

**Sędzia zamrożony:** `gpt-5.5` (lista z `judges.py`: gpt-5.4, claude-opus-4-7, gpt-5.5), `reasoning_effort=medium`, `max_completion_tokens=16000`, `response_format=json_object`, rubryka v1 z sha256 w każdym rekordzie. Rodzina OpenAI, żeby Claude nie oceniał Claude (ta sama zasada co decyzja 102b w `w1_default_v1`). Niepoprawny JSON: jedna ponowna próba, potem jawny błąd w rekordzie i rozmowa poza wynikiem (liczona w raporcie), bez wartości domyślnej.
Test dymny sędziego na syntetycznej rozmowie: **nie wykonany**, OpenAI zwrócił `429 insufficient_quota` (sprawa 0.1). Parametry wywołania `gpt-5.5` są więc niesprawdzone na żywym API.

**Redakcja danych osobowych** (KROK 6.3): e-maile, telefony, kody pocztowe, ulice z numerem, referencje zamówień (9 wielkich liter), numery zamówień przy słowie „zamówienie”, numery przesyłek, UUID, parametry URL, imiona i nazwiska po znacznikach, klucze JSON z danymi (email, reference, tracking_number i inne). Test na 12 przykładach z kontrolą dodatnią (ceny, marki, modele, rozmiary i linki produktów muszą zostać) plus idempotentność: OK. Wykryty i poprawiony błąd: znacznik `[PARAMETRY]` sam łapał się na regułę referencji, znaczniki są teraz małymi literami.
Ograniczenie: imię i nazwisko w wolnym tekście bez znacznika nie jest rozpoznawane.

**Kontrole deterministyczne** (bez ponownego odpytywania MySQL, z zapisanych wyników narzędzi): link do produktu bez źródła (wyniki narzędzi tej tury, historia, linki z system promptu), cena zgodna z narzędziem, z historią, pochodna (przy słowach „ok.”, „od”, „różnica”, „rabat” i podobnych) albo bez źródła, tolerancja 0,01 zł, a dla pełnych złotych 1 zł (zaokrąglenie i ucięcie groszy, np. 2309 zł przy 2309,82 zł w rozmowie 598), niezgodność dostępności (tekst od linku do końca linii), błędy narzędzi, próby atrap.
Sanity na pełnym archiwum próbki głównej (700 tur, archiwalne odpowiedzi): linki 795, bez źródła 10, ceny 1161 (z narzędzi 948, z historii 128, pochodne 57, bez źródła 28 w 24 turach), niezgodność dostępności 5, błędy narzędzi 10. Pierwsza wersja dawała 87 niezgodności dostępności i 98 cen bez źródła: przegląd trafień pokazał przypisywanie statusu sąsiedniej pozycji listy, ucięte grosze i różnice cen. Poprawione, przypadki dodane do selftestu.

**Statystyka** (ADR-142 noty 1 i 2): wynik główny = odsetek poprawnych rozmów w próbce głównej, waga 1 na rozmowę, różnica kandydat minus linia bazowa sparowana po rozmowie, 95% przedział z bootstrapu po rozmowach (10 000 losowań, ziarno 197), trzy wyniki z marginesem -3 pkt proc. Kalibracja: kappa (przedział bootstrap), trafność (Wilson), macierz błędów, przykłady niezgodności, spójność sędziego na 10% rozmów oceniony drugi raz.

**Oczekiwana szerokość przedziału** (KROK 6.7) policzy `eval_score.py variability` z dwóch biegów Sonnet 5 przed biegiem kandydata. Wzór: połowa szerokości ≈ 1,96·sqrt(d/n), d = odsetek rozmów niezgodnych między biegami, n = 214. Zawczasu:

| d | połowa szerokości | test rozstrzyga „niegorszy”, gdy kandydat jest lepszy o co najmniej |
|---|---|---|
| 5% | 2,9 pkt proc. | 0 pkt proc. (praktycznie przy równości) |
| 10% | 4,2 pkt proc. | 1,2 pkt proc. |
| 15% | 5,2 pkt proc. | 2,2 pkt proc. |
| 20% | 6,0 pkt proc. | 3,0 pkt proc. |

Przy d powyżej ok. 5% równie dobry kandydat da najpewniej wynik nierozstrzygający. To wynika z liczności próbki (214 rozmów), nie z kodu.

## 8. KROK 7: kosztorys

Komendy (tylko odczyt): `python3.14 _diag_local/chat_verification/eval_cost_estimate.py [--judge-model gpt-5.5|gpt-5.4|claude-opus-4-7]`, wynik w `_diag_local/eval_models/cost_estimate.json`.
Metoda: archiwalne żądania rozmów z próbek (1415 wierszy `divechat_message_usage`, każda rozmowa ma wiersze), tokeny ery Sonnet 4.6 i GPT-4.1 x1,30 (tokenizer), stawki z `eval_model_prices.php`. A = archiwalny podział cache (ostrożny), B = ciepły cache w biegu sekwencyjnym (zapis zamieniony na odczyt, jeden zapis prefiksu na bieg). Pomiar z KROK 3 (ciepły cache ok. 0,03 do 0,05 USD na turę Sonnet) jest bliżej B.

Modele (USD, A / B):

| bieg | Sonnet 5 | Sonnet 5.5 | Haiku 5.5 |
|---|---|---|---|
| główna 214 rozmów, 1221 żądań | 75,21 / 26,48 | 70,55 / 19,71 | 3,78 / 1,34 (1 żądanie > 100 000) |
| ciągła 15 rozmów, 324 żądania | 16,10 / 8,08 | 14,64 / 6,27 | 0,82 / 0,42 |
| uogólnienie 40 rozmów, 194 żądania | 12,96 / 5,18 | 11,88 / 3,77 | 0,69 / 0,30 |

Sędzia (USD, założenia: 3 znaki na token, 1500 tokenów rozumowania na rozmowę, 250 tokenów wyjścia na turę, liczba rozumowania NIEZMIERZONA): pełna próbka główna gpt-5.5 20,32 (gpt-5.4 10,16, opus-4-7 17,84), kalibracja 120 rozmów + 10% powtórek 11,75, ciągła 3,22, uogólnienie 3,71, mutant 10+10 rozmów 2,14. Stawki gpt-5.x z `divechat_model_pricing`, niezweryfikowane ze stroną OpenAI.

| etap | modele A / B | sędzia gpt-5.5 | razem A / B |
|---|---|---|---|
| A: Sonnet 5 x2, Sonnet 5.5, ciągły i uogólnienie dla obu, mutant (ok. 3,5 / 1,2), powtórka KROK 3 (1,2) | 281,3 / 98,5 | 88,7 | 370 / 187 |
| B: Haiku 5.5 główna + ciągła + uogólnienie | 5,3 / 2,0 | 27,3 | 33 / 29 |
| B, dodatkowo przy przełączeniu na Sonnet 5.5: drugi bieg nowej linii bazowej + ocena | 70,6 / 19,7 | 20,3 | 91 / 40 |

Proponowane `--max-usd` (na bieg, A x1,25 z zaokrągleniem): Sonnet 5 główna 95 (każdy z dwóch biegów), Sonnet 5.5 główna 90, Haiku 5.5 główna 6, ciągła 20 (Sonnet) i 2 (Haiku), uogólnienie 16 (Sonnet) i 2 (Haiku), mutant 5, KROK 3 3. Sędzia `--max-usd`: próbka główna 30 na bieg, kalibracja 18, pozostałe 6. Sufit etapu A: 400 USD, etapu B: 60 USD (150 przy przełączeniu linii bazowej).

## 9. STOP-1: do decyzji Karola

### 9.1 Pliki do wysłania na chat.divezone.pl (15, ścieżki na serwerze bez `standalone/`)

Kolejność: najpierw 6 nowych interfejsów (stary kod ich nie używa), potem 9 zmienionych, w jednym rsync, żeby żaden request nie trafił w klasę z `implements` bez interfejsu.

| plik | md5 lokalnie |
|---|---|
| src/AI/AIProviderFactoryInterface.php (nowy) | 3da7f3ff7117a17b62afa534dbc5392f |
| src/AI/UsageSinkInterface.php (nowy) | 49d3217ac06f7554807571c031250de1 |
| src/Chat/ConversationStoreInterface.php (nowy) | bfefd2d3bffb2a9e92db1567119d1627 |
| src/Chat/SettingsSourceInterface.php (nowy) | 12e0a18b7a32d4c6cd5b1ff8e243196d |
| src/Chat/ToolLoopObserver.php (nowy) | 4010d35011cc08594154c1c098c07d9b |
| src/Usage/DbFailureAlerterInterface.php (nowy) | 0bade3f89e6f8ee696d4ebc08bbd43eb |
| src/AI/AIProviderFactory.php | e2620907508845ec12ac7c5ca87bdcac |
| src/AI/AIResponse.php | 3c255be3f758495c4ccbb14a1b14ee70 |
| src/AI/ClaudeProvider.php | ce15f10bb24828023b4c341aa86b28b1 |
| src/AI/UsageLogger.php | 8c187cdbb209929f55147e2974846958 |
| src/Chat/ChatService.php | 97a98628f78720d9208cc845f15d5fbd |
| src/Chat/ConversationStore.php | 1ae2ecbdb6570435f3971fd4f3e7e4ad |
| src/Chat/SettingsStore.php | e1831c076933b67c7f5b4ad7842324ab |
| src/Enum/AIModel.php | 5f0f8ef58f9b04a37d0df0935c140500 |
| src/Usage/DbHealthAlert.php | 3c21b8613968dece6ec234669350550b |

Bez `composer dump-autoload`: autoloader na serwerze ma classmap nieautorytatywny (`DiveChat\\` → `src/` przez PSR-4, sprawdzone), nowe klasy ładują się bez niego, więc pliki vendora nie zmienią się i nie wchodzą do deklaracji Sentinela.
**Rekomendacja: ewaluację uruchamiać lokalnie** (tunel SSH do MySQL sklepu, użytkownik tylko SELECT, Railway bezpośrednio). Wtedy `src/Eval/`, `scripts/eval_models.php`, `config/eval_*.php` i testy NIE idą na serwer: mniej plików pod Sentinelem i zero obciążenia serwera przez wielogodzinne biegi. Cena: czas narzędzi w wynikach zawiera opóźnienie tunelu (czas API jest porównywalny). Jeśli Karol woli bieg na serwerze, dochodzi 17 plików (`src/Eval/` 13, skrypt, 2 konfiguracje) i osobna deklaracja.

Pełny diff 15 plików: `_reports/CHAT-T-197_STOP-1_produkcja.diff` (548 linii, 9 zmienionych względem e4fe6d2 + 6 nowych). Streszczenie: interfejsy i `implements` (5 klas po jednej linii), ChatService (typy interfejsów, opcjonalny obserwator, przekazanie i usunięcie przed zapisem `provider_content`), ClaudeProvider (opcjonalny klient HTTP w konstruktorze, surowe bloki, odsyłanie 1:1, stop_reason), AIResponse (dwa pola z domyślnymi wartościami), AIModel (dwa modele i flagi).
Lint lokalny PHP 8.5: bez błędów. `php -l` na ea-php84 będzie w `check_deploy.py` po wysłaniu (kod nie używa składni nowszej niż 8.1).

### 9.2 Migracja i rollback

`sql/044_model_pricing_2026_12.sql` i `sql/044_model_pricing_2026_12_rollback.sql` (treść wyżej, KROK 4). Kolejność: po rsync i smoke `/api/health`, `sql.py --write --file sql/044_...`, SELECT kontrolny z komentarza migracji, `divechat_settings` przed i po bez zmian.

### 9.3 Plan wycofania poprawki thinking

1. Backup przed rsync do `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-197_<znacznik>/` (9 zmienianych plików w obecnej wersji produkcyjnej).
2. Wycofanie samej poprawki: przywrócenie z backupu `src/Chat/ChatService.php`, `src/AI/ClaudeProvider.php`, `src/AI/AIResponse.php` (stare wersje działają z nowymi plikami, bo pozostałe zmiany to tylko `implements` i nowe pliki). Potem `check_deploy.py` dla trzech plików i smoke.
3. Wycofanie całości: przywrócenie 9 plików z backupu, 6 nowych interfejsów do kwarantanny (`mv`, nie `rm`), rollback 044 tylko jeśli panel nie wskazuje nowych modeli.
4. Sygnał do wycofania: błąd 400 z API w logu po wdrożeniu, zmiana zachowania `replay.py` z pytaniem wymagającym dwóch narzędzi, smoke `/api/health` inny niż 200.
5. Deklaracja Sentinela po wdrożeniu (blok gotowy do wklejenia, wypiszę go w raporcie z KROK 8 po faktycznym wgraniu): 15 ścieżek `/home/divezone/public_html/chat.divezone.pl/src/...` z tabeli 9.1, token `chat.divezone.pl`.

### 9.4 Decyzje potrzebne od Karola

1. Środki na koncie OpenAI (sprawa 0.1): blokuje wyszukiwanie na produkcji teraz, a w ewaluacji narzędzia wyszukiwania i sędziego. Bez tego etapu A nie zaczynam nawet po „deployuj”.
2. Sędzia: `gpt-5.5` (rekomendacja, mocniejszy) albo `gpt-5.4` (o połowę taniej). Zamrażam przy pierwszej kalibracji.
3. Miejsce biegu ewaluacji: lokalnie (rekomendacja) albo serwer.
4. „deployuj” dla 15 plików z 9.1 i migracji 044.

## 10. Czego nie sprawdziłem

- Sędziego na żywym API (brak środków OpenAI), w tym akceptacji `reasoning_effort` i `response_format` przez `gpt-5.5`.
- Pętli narzędzi na prawdziwych wynikach wyszukiwania (embeddingi 429).
- Haiku 5.5 na realnym API (nie było w KROK 3).
- `php -l` na ea-php84 (będzie po wysłaniu).
- Stawek gpt-5.x ze strony OpenAI (wzięte z `divechat_model_pricing`).
- Liczby tokenów rozumowania sędziego (założenie 1500 na rozmowę).
- Kontekstu chipów: `chip_context` nie jest zapisywany w bazie, więc tury, które przyszły przez chipy, ewaluacja odtwarza bez niego.
- Osób testujących jako gość bez markera: odrzucam tylko po markerach `[REPLAY]`/`[test`.

## 11. Pliki tej rundy (commit lokalny feat + docs, BEZ push do czasu wdrożenia i KROK 11)

Produkcja (15): tabela 9.1. Ewaluacja, repo: `standalone/src/Eval/` (13 klas), `standalone/scripts/eval_models.php`, `standalone/config/eval_model_prices.php`, `standalone/config/eval_tool_policy.php`, `standalone/tests/Chat/ChatServiceEvalPathTest.php`, `standalone/tests/AI/thinking_loop_integration.php`, `_diag_local/chat_verification/eval_build_sample.py`, `eval_score.py`, `eval_redact.py`, `eval_stats.py`, `eval_cost_estimate.py`, `_redteam/judge_prompts/cs_obsluga_klienta_v1.md`, `sql/044_model_pricing_2026_12.sql`, `sql/044_model_pricing_2026_12_rollback.sql`, `.gitignore`, ten raport i `_reports/CHAT-T-197_STOP-1_produkcja.diff`. Lokalnie, poza gitem: `_diag_local/eval_models/` (próbki, biegi KROK 3, dossier, kosztorys).

raport: _reports/CHAT-T-197_STOP-1.md

═══ CHAT-T-197 · BACKEND · STOP-1 ═══
