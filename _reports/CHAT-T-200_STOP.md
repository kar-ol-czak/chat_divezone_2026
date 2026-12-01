═══ CHAT-T-200 · BACKEND · STOP (KROK 4) ═══

raport: _reports/CHAT-T-200_STOP.md

# CHAT-T-200: wyszukiwanie bez OpenAI, raport STOP (KROK 0 do KROK 4)

Data: 2026-12-01. Karta: Chat - 156. Baza pomiarów: HEAD `03f6ab8` plus zmiany robocze opisane niżej. Nic nie poszło na serwer czatu i nic nie zapisano w Railway ani w MySQL sklepu. Czekam na „deployuj”.

## 0. Streszczenie

- `search_products` przy błędzie embeddingu nie rzuca już wyjątku. Pomija 3 tory semantyczne i zwraca wyniki z FTS i trigramu, scalone tym samym `mergeRRF`. Flagi: `search_debug.embedding_failed`, `embedding_error` (np. `ClientException http=429`), `search_mode=lexical_fallback`.
- `get_expert_knowledge` przy błędzie embeddingu przechodzi na FTS liczony w locie na `encyclopedia_chunks` (bez migracji). Pusty wynik w tym trybie mówi modelowi wprost, że wyszukiwanie jest chwilowo niedostępne, a nie że wiedzy brak.
- Każdy błąd embeddingu: wpis `[EMBED-DOWN]` w error_log, a przy pierwszym błędzie epizodu mail na adres z `protect_cost_alert_email` (ten sam co DbHealthAlert). Kolejny mail najwcześniej po 6 h. Stan w istniejącej tabeli `divechat_db_alerts` (`db_target='openai_embed'`), bez migracji.
- Przy sprawnym OpenAI wynik jest identyczny: 10/10 realnych zapytań, ta sama kolejność, te same `rrf_score`, te same liczności torów.
- Testy: fallback 36/36, alert 23/23, mutanty 3/3 wypadają FAIL zgodnie z oczekiwaniem.

## 1. KROK 0: stan repo i odczyt

- `git fetch origin`, `git status -sb`: `main...origin/main`, bez rozjazdu. W drzewie cudze zmiany wymienione w zleceniu (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php` z CHAT-T-090, nieśledzone pliki Chip). Nietknięte.
- Przeczytane: `ProductSearch.php`, `ExpertKnowledge.php`, `AI/EmbeddingService.php` (zlecenie podaje bez katalogu, plik leży w `src/AI/`), `Usage/DbHealthAlert.php`, `Usage/CostGuard.php`, `_docs/44` PUŁAPKI, `CLAUDE.md`, `_reports/CHAT-T-197_STOP-1.md` (sekcja o testach piszących do bazy), `sql/044_*` i rollback, dodatkowo `ChatService::executeTool` i `buildSearchDiagnostic`, `config/tools.php`, `public/index.php`, `PostgresConnection`, `SettingsStore`, `sql/024`.

## 2. KROK 1: rekonesans

### 1a. Kto woła `getEmbedding`

Tylko dwa miejsca w `standalone/src` (grep `getEmbedding|EmbeddingService`, HEAD 03f6ab8):
- `ProductSearch::execute`, wywołanie na początku ścieżki RRF. Ścieżka `sort=price_asc|price_desc` (`searchByPrice`) embeddingu nie używa i błąd jej nie dotyczył.
- `ExpertKnowledge::execute`.
Przy wyjątku oba narzędzia rzucały w górę do `ChatService::executeTool`, który łapie `\Throwable`, woła `DbHealthAlert::maybeAlert` (ten ignoruje nie-PDO, więc żadnego alertu nie było) i zwraca modelowi `['error' => 'Błąd narzędzia ...: <komunikat Guzzle>']`. Czyli dotąd awaria OpenAI była cicha: bez maila, tylko błąd narzędzia w rozmowie.
Instancje `EmbeddingService`: `public/index.php` (produkcja) oraz `scripts/eval_models.php` (ewaluacja T-197, przez produkcyjny `config/tools.php`).

### 1b. `encyclopedia_chunks`

Odczyt `sql.py` (bez `--write`, ROLLBACK), 2026-12-01:
- kolumny: `id, concept_key, concept_number, name_pl, name_en, chunk_type, content, embedding, metadata, created_at, updated_at`. Brak kolumny `tsvector`.
- indeksy: `encyclopedia_chunks_pkey (id)`, `idx_enc_concept_type UNIQUE (concept_key, chunk_type)`, `idx_enc_concept`, `idx_enc_type`. Brak indeksu GIN ani trigramowego.
- 530 wierszy, 106 haseł, średnio 1007 znaków treści. Rozszerzenia: `unaccent 1.1`, `pg_trgm 1.6`, konfiguracja `diving_simple` istnieje.
- FTS bez migracji JEST możliwy: `to_tsvector` liczony w locie na 530 wierszach, `EXPLAIN ANALYZE` 99 ms wykonania (13 ms planowania). Jakość z wagą A dla `name_pl` i D dla treści: dla 6 zapytań próbnych właściwe hasło na pozycji 1 w 5 z 6 („latarka nurkowa” → LATARKA_NURKOWA, „automat oddechowy” → AUTOMAT_ODDECHOWY, „komputer nurkowy” → KOMPUTER_NURKOWY, „skafander suchy” → SUCHY_SKAFANDER, „balast jacket skrzydło” → JACKET). Bez wag słowo „nurkowy” wypychało LOGBOOK na górę.

**Interpretacja do potwierdzenia przez Karola.** §2 pkt 3 pyta, czy tabela ma „kolumnę lub indeks”. Nie ma ani jednego, ani drugiego. KROK 1b pyta szerzej, czy FTS jest możliwy bez migracji, i tu odpowiedź brzmi tak. Wdrożyłem fallback leksykalny w locie, bo kryterium rozstrzygające w §2 pkt 3 to „wymaga migracji” i ten wariant migracji nie wymaga. Jeśli Karol chce wyłącznie komunikatu „chwilowo niedostępne”, zmiana to usunięcie zapytania w `searchLexical` (gałąź pustego wyniku już istnieje). Opcja na przyszłość z migracją: kolumna `GENERATED ALWAYS AS (...) STORED` z tym samym wyrażeniem plus indeks GIN. Przy 530 wierszach nie ma takiej potrzeby.

### 1c. FTS i trigram dla pustych i krótkich zapytań

- `SynonymExpander::expandForFts('')` zwraca `''`, a `runTracksAndMerge` przy pustym `expandedQuery` w ogóle nie odpala FTS. Zapytanie jednowyrazowe daje pojedynczy term, wielowyrazowe łączy termy przez `&` (wszystkie muszą wystąpić). Błąd składni `to_tsquery` łapie `PDOException` i ponawia `plainto_tsquery`.
- Trigram: `similarity(product_name, q) > 0.15 OR similarity(brand_name, q) > 0.25`. Dla pustego `q` podobieństwo 0, wynik pusty. Krótkie zapytanie (np. „VDS”) ma niskie podobieństwo do długich nazw, więc trafia głównie przez `brand_name` albo wcale. Przy `exact_keywords` trigram dostaje je zamiast `query`.
- Wniosek: dla pustego zapytania tryb awaryjny zwraca 0 produktów z jawnym komunikatem (przypadek 4 testu). Przy sprawnym OpenAI puste zapytanie nadal kończy się błędem embeddingu (400) i teraz też trybem awaryjnym zamiast błędu narzędzia. Tego przypadku nie zmieniałem osobno.

## 3. KROK 2: implementacja

### Pliki

| plik | zmiana |
|---|---|
| `standalone/src/AI/EmbeddingService.php` | `getEmbedding` w `try`: przy błędzie `error_log('[EMBED-DOWN] ...')`, wywołanie opcjonalnego `$onFailure`, potem ten sam wyjątek dalej. Odpowiedź 200 bez wektora rzuca jawny `UnexpectedValueException` (dotąd byłby TypeError z typu zwracanego). Nowe statyczne `describeFailure()` i `httpStatus()`. Konstruktor `(?\Closure $onFailure = null, ?Client $http = null)`, wywołanie bez argumentów działa jak dotąd |
| `standalone/src/Tools/ProductSearch.php` | łapie wyjątek embeddingu, `$vectorStr = null`, `runTracksAndMerge(?string)` pomija 3 tory semantyczne. Fallback kategorii T-017 i navigational miss T-020 działają bez zmian, bo powtarzają `runTracksAndMerge`. Klucze trybu awaryjnego dokładane WYŁĄCZNIE przy błędzie |
| `standalone/src/Tools/ExpertKnowledge.php` | łapie wyjątek embeddingu i woła `searchLexical` (FTS w locie, te same filtry `chunk_types` i `concept_key`, LIMIT 5). Publiczne statyczne `buildLexicalTsQuery` |
| `standalone/src/Usage/EmbeddingFailureAlert.php` | NOWA klasa: dedup w `divechat_db_alerts` i mail |
| `standalone/public/index.php` | `$db` przeniesione wyżej, `new EmbeddingService($embeddingFailureAlert->maybeAlert(...))` |

`mergeRRF`, wagi, `RRF_K`, `TRACK_LIMIT`, `buildFilters` bez zmian. `config/tools.php`, `routes.php`, `ChatService`, `ClaudeProvider`, `AIModel`, `src/Eval/` nietknięte.

### Dlaczego alert wpięty w `EmbeddingService` z `index.php`, a nie w narzędziach

`config/tools.php` jest na liście „nie ruszasz”, więc narzędzia nie mogą dostać alertu przez konstruktor. Gdyby tworzyły go same, ewaluacja T-197 (`scripts/eval_models.php` ładuje produkcyjny `config/tools.php`, a `config/eval_tool_policy.php` klasyfikuje `search_products` jako `read`) przy awarii OpenAI pisałaby do `divechat_db_alerts` i wysyłała maile. Teraz callback dostaje tylko `EmbeddingService` z `public/index.php`. Ewaluacja tworzy `new EmbeddingService()` bez callbacku, więc pisze wyłącznie do error_log. Koszt: o dwa pliki więcej we wdrożeniu (`EmbeddingService.php`, `index.php`).

### Reguła alertu (do akceptacji)

- Każdy błąd: `[EMBED-DOWN] <opis>` w error_log z `EmbeddingService`, plus `[EMBED-FALLBACK] tool=... mode=...` z narzędzia.
- Mail tylko, gdy dla `openai_embed` nie ma wpisu z ostatnich 6 h (`NOT EXISTS ... created_at > NOW() - 6 h`). Wyścig równoległych workerów rozstrzyga `UNIQUE (alert_window, db_target)` z oknem 6 h i `ON CONFLICT DO NOTHING`.
- Skutek: pierwszy błąd epizodu wysyła mail, przy trwającej awarii przypomnienie najwcześniej po 6 h. Nowy epizod rozpoczęty w ciągu 6 h od poprzedniego maila NIE dostaje osobnego maila (traktowany jak ciąg dalszy), zostaje tylko log. Mail o powrocie nie jest wysyłany (zlecenie go nie wymaga, wykrycie powrotu wymagałoby zapisu przy każdym udanym embeddingu).
- Adres: `protect_cost_alert_email` z panelu (na Railway ustawiony, 23 znaki, odczyt 2026-12-01), potem `.env` `DIVECHAT_COST_ALERT_EMAIL` (na serwerze ustawiony, odczyt 2026-12-01). Bez adresu na sztywno: brak obu = `error_log` i `mail_ok = FALSE`. DbHealthAlert ma w tym miejscu adres awaryjny wpisany w kod, tu go celowo nie ma.
- `divechat_db_alerts` na Railway: brak CHECK na `db_target` (odczyt `pg_constraint`), dotąd 1 wiersz w historii (`mysql`, 2026-06-07). Nikt poza `DbHealthAlert` tej tabeli nie czyta (grep repo). Komentarz kolumny w bazie mówi „mysql lub pgsql”, nowa wartość jest poza nim, opisana w klasie.
- Granica: dwa żądania w tej samej milisekundzie po obu stronach granicy okna 6 h mogą dać dwa maile. Uznaję za pomijalne.

### Co widzi model w trybie awaryjnym (do akceptacji)

Zlecenie wymaga flagi w `search_debug`, a `ChatService` wycina `search_debug` przed wysłaniem wyniku do modelu. Żeby bot nie mówił klientowi „nie mamy” przy pustym wyniku awaryjnym, dodałem pola widoczne dla modelu, WYŁĄCZNIE przy błędzie embeddingu:
- `search_products`: `search_mode: lexical_fallback` i `notice` przy wynikach, a przy pustym wyniku komunikat „...brak wyniku NIE oznacza, że sklep nie ma takiego produktu”.
- `get_expert_knowledge`: `search_mode`, `notice`, przy pustym wyniku `unavailable: true` i komunikat „To NIE znaczy, że encyklopedia nie ma wiedzy na ten temat”.
Jeśli Karol woli bez nich, to usunięcie kilku linii.

### Skutki uboczne, o których trzeba wiedzieć

- `knowledge_gap` dla `get_expert_knowledge` w trybie awaryjnym będzie `true`. Wynik nie ma pola `similarity` (FTS to nie cosine, a `_docs/44` zapisuje, że w tym narzędziu `similarity` to prawdziwy cosine), a `ChatService::buildSearchDiagnostic` liczy wtedy maksimum 0 < 0,5. `ChatService` jest na liście „nie ruszasz”. Fałszywy alarm w panelu tylko w czasie awarii, flaga `search_debug.embedding_failed` go odróżnia.
- `EmbeddingService` przy 429 nadal czeka 2 s i ponawia, a timeout to 15 s. W czasie awarii każde wyszukiwanie traci więc co najmniej ok. 2 s (przy timeoucie sieci do 15 s). Nie zmieniałem, poza zakresem.

## 4. KROK 3: testy

Żaden test nie zapisuje w Railway ani w MySQL sklepu. Testów `PricingServiceTest` i `UsageLoggerTest` nie uruchamiałem.

### Środowisko testów

- Railway PG: odczyt z lokalnego `.env` (trasa bezpośrednia działa z sieci Karola, odczyty `sql.py` przeszły).
- MySQL sklepu: lokalny `.env` ma `DB_HOST=localhost`, baza istnieje tylko na serwerze. Testy z enrichmentem szły przez tunel SSH tylko do odczytu (`-L 127.0.0.1:13306:127.0.0.1:3306`, użytkownik `divezone_chat_reader`). Tunel zamknięty po testach.
- Test alertu NIE szedł na Railway: lokalny PostgreSQL 14, baza `t200_test` z DDL `sql/024`, w niej tabela tymczasowa. Baza usunięta po teście (`dropdb`). Odtworzenie: `createdb -h /tmp t200_test && psql -h /tmp -d t200_test -f sql/024_db_health_alerts.sql`.

### Wyniki

| test | wynik | komenda (z `standalone/`) |
|---|---|---|
| `tests/Tools/EmbeddingFallbackTest.php` (atrapa OpenAI 429 insufficient_quota) | **36 OK, 0 FAIL** | `DB_HOST=127.0.0.1 DB_PORT=13306 php -d variables_order=EGPCS tests/Tools/EmbeddingFallbackTest.php` |
| mutant `ProductSearch` (`catch (\Throwable)` → `catch (\DivisionByZeroError)`) | **FAIL zgodnie z planem**: 4 przypadki, exit 1, `ClientException` ucieka z narzędzia | jak wyżej plus `T200_MUTANT_PS=/tmp/t200/ProductSearch_mutant.php` |
| mutant `ExpertKnowledge` (to samo) | **FAIL zgodnie z planem**: 4 przypadki, exit 1 | `T200_MUTANT_EK=...` |
| `tests/EmbeddingFailureAlertTest.php` (lokalny PG) | **23 OK, 0 FAIL** | `DIVECHAT_COST_ALERT_EMAIL=alert-test@example.com DATABASE_URL='postgresql://karol@localhost:5432/t200_test?sslmode=disable' php -d variables_order=EGPCS tests/EmbeddingFailureAlertTest.php` |
| mutant alertu (warunek 6 h odwrócony, `NOW() - INTERVAL` → `NOW() + INTERVAL`) | **FAIL zgodnie z planem**: przypadek 4 (2 asercje), exit 1 | `T200_MUTANT_ALERT=...` |
| kontrola dodatnia `tests/Tools/t200_parity.php` | **10/10 IDENTYCZNE** | `fetch`, `run`, `diff` (nagłówek pliku) |
| regresja `tests/Tools/AvailableForOrderFilterTest.php` | 37 passed, 0 failed | bez baz |
| regresja `tests/ExpertKnowledgeTest.php` (realne OpenAI, ścieżka sprawna) | 13 passed, 0 failed | odczyt PG |
| smoke lokalny front controllera `GET /api/health` (`php -S`, tunel) | `{"status":"ok","postgres":true,"mysql":true}` | potwierdza, że nowe wpięcie w `index.php` się składa |

Co sprawdza `EmbeddingFallbackTest` (wybrane): argumenty z rozmowy 1832 (`VDS Smart`, navigational, `exact_keywords`) dają niepusty wynik z 4599 „System VDS Smart (zestaw)”, tory `name/desc/jargon` = 0, `embedding_error = ClientException http=429`, callback awarii 1 raz na wywołanie. „czarny VDS smart” (przykład ze zlecenia) też zwraca 4599. Fallback T-017: kategoria „Płetwy” daje `category_fallback = true` i 4599. Zapytanie bez trafień: 0 produktów i komunikat „NIE oznacza”. Encyklopedia: „jaki automat oddechowy wybrać” → pierwszy AUTOMAT_ODDECHOWY, brak pola `similarity`, filtr `concept_key` i `chunk_types` respektowany, puste trafienie i puste zapytanie dają `unavailable = true`. `buildLexicalTsQuery` dla wejścia z apostrofem i `DROP TABLE` daje same prefiksy liter.

Co sprawdza `EmbeddingFailureAlertTest`: pierwszy błąd → 1 mail i 1 wiersz (`driver_code 429`, token w excerpcie i treści zredagowany), kolejne 2 błędy → bez maila, wpis sprzed 7 h → przypomnienie, wpis sprzed 5 h w innym oknie → bez maila (odstęp 6 h trzyma się także przez granicę okna), wpis celu `pgsql` nie blokuje, `mail()` false → `mail_ok = FALSE`, brak tabeli → false bez wyjątku, brak adresu → bez maila i `mail_ok = FALSE`, zła nazwa tabeli → wyjątek w konstruktorze.

Kontrola dodatnia, szczegóły: 10 zapytań to co 11. pozycja (indeksy 0, 11, ..., 99) z listy 110 unikalnych argumentów `search_products` z sortowaniem relevance z rozmów z ostatnich 30 dni (`divechat_conversations.messages`, odczyt 2026-12-01). Wektory zapytań zamrożone jednym odczytem z OpenAI, żeby porównanie mierzyło kod, a nie szum embeddingów. Stan przed: dwa przebiegi na HEAD, 10/10 identyczne między sobą (16:45 UTC). Stan po: 10/10 identyczne ze stanem przed (16:47 UTC): ta sama lista id, nazwy, `similarity` (rrf_score), liczności 5 torów, `category_fallback`, brak klucza `embedding_failed`. Pliki: `_reports/CHAT-T-200_parity_queries.json`, `_parity_before.json`, `_parity_after.json`.

Pierwsza wersja przypadku 6 (filtr `concept_key`) dała FAIL. Przyczyną był dobór zapytania testowego („jak wybrać”), nie kod: żaden chunk LATARKA_NURKOWA nie zawiera „wybra” (sprawdzone `sql.py`), więc pusty wynik był poprawny. Zapytanie zmienione na „latarka nurkowa”, opis zostawiony w teście.

### Czego NIE sprawdziłem

- Ścieżki maila na serwerze (`mail()` z chat.divezone.pl). Test używa atrapy. Pierwszy realny mail pójdzie przy pierwszej realnej awarii OpenAI, zlecenie nie przewiduje psucia klucza na produkcji.
- SQL alertu na Railway (tylko na lokalnym PG 14, ta sama definicja tabeli z `sql/024`, potwierdzona brakiem CHECK na Railway). Railway to PG 18.
- Zachowania przy timeoucie sieci OpenAI (15 s). Test pokrywa 429 i odpowiedź 200 bez wektora.
- Jakości FTS encyklopedii poza 6 zapytaniami próbnymi z KROK 1b i 3 zapytaniami testu.
- PHP 8.4: lokalnie jest 8.5.11. `php -l` na `ea-php84` zrobię na serwerze w KROK 5 (`check_deploy.py`). W kodzie brak składni nowszej niż 8.1.

## 5. KROK 4: co idzie na serwer

### Dokładne pliki (świat 1, backend, `~/public_html/chat.divezone.pl/`)

| repo | serwer | md5 lokalnie (nowa wersja) |
|---|---|---|
| `standalone/src/AI/EmbeddingService.php` | `src/AI/EmbeddingService.php` | `efeeffc4262bb6a9b51b1d912d504a8f` |
| `standalone/src/Usage/EmbeddingFailureAlert.php` | `src/Usage/EmbeddingFailureAlert.php` (NOWY) | `03185e7183ea07a4d61bc10569f8b388` |
| `standalone/src/Tools/ProductSearch.php` | `src/Tools/ProductSearch.php` | `a654faf21bf5688e92aa4ac17fcfdde5` |
| `standalone/src/Tools/ExpertKnowledge.php` | `src/Tools/ExpertKnowledge.php` | `fc49385b75181fc0d8bc324514c2780c` |
| `standalone/public/index.php` | `public/index.php` | `678b4d2607ef1dbbc0a89666ce5aa7ae` |

Baza zmian czysta: md5 na produkcji = HEAD `03f6ab8` dla `ProductSearch.php` (`ef32bb1e...`), `ExpertKnowledge.php` (`38209da2...`), `EmbeddingService.php` (`b736105b...`), `public/index.php` (`19d4cadc...`), `config/tools.php` (`f90625cb...`). Odczyt 2026-12-01 ok. 16:52 UTC. Diff tych plików względem produkcji: `_reports/CHAT-T-200_STOP_produkcja.diff`.

Zależność od kodu T-197 sprawdzona: nowa klasa używa `SettingsStore::get`. `SettingsStore` na produkcji (`ca2d9eca...`) = wersja sprzed T-197 (`5708be7^`), metoda `get` ta sama. Nie wdrażam niczego z T-197 poza migracją 044.

Autoload: na serwerze `DiveChat\` mapowane PSR-4 na `src/`, `autoload_real.php` bez `setClassMapAuthoritative` (odczyt 2026-12-01). Nowa klasa załaduje się bez `composer dump-autoload`, więc pliki vendora się nie zmieniają i nie trafiają do deklaracji Sentinela.

Testy (`tests/...`) na serwer nie idą.

### Kolejność wdrożenia (każdy krok zgodny wstecz)

1. Backup 5 ścieżek do `_deploy_bak/CHAT-T-200_<znacznik>/` (nowy plik: zapis, że go nie było).
2. rsync `EmbeddingService.php` + `EmbeddingFailureAlert.php`. Stary `index.php` woła `new EmbeddingService()` bez argumentów, działa.
3. rsync `ProductSearch.php` + `ExpertKnowledge.php` (używają `EmbeddingService::describeFailure`, już jest).
4. rsync `public/index.php` (używa nowej klasy i nowego konstruktora, już są).
Po każdym kroku `/api/health`. Port 5739, bez `--delete`. Na końcu `check_deploy.py` dla każdego pliku (md5, `php -l` ea-php84, smoke) i `--grep CHAT-T-200`.

### Migracja 044 (KROK 6, po kodzie)

Treść: `sql/044_model_pricing_2026_12.sql` (bez zmian od T-197):
- `UPDATE divechat_model_pricing` dla `claude-sonnet-5`: 2.00 / 10.00 / 0.20 / 2.50 (było 3.00 / 15.00 / 0.30 / 3.75).
- `INSERT` `claude-sonnet-5-5` (2.00 / 10.00 / 0.10 / 2.50) i `claude-haiku-5-5` (0.10 / 0.50 / 0.01 / 0.125), `is_active = true`.
Rollback: `sql/044_model_pricing_2026_12_rollback.sql`, przywraca stawki Sonnet 5 i usuwa oba wiersze. Dokładna odwrotność poza `updated_at`.
Kontrola: SELECT `divechat_model_pricing` i `divechat_settings` (`model_primary`, `model_escalation`) przed i po.

**Ostrzeżenie do 044 bez kodu T-197.** Nagłówek 044 mówi „PO rsync kodu (enum zna nowe modele)”, a Q245b wgrywa ją bez kodu. Produkcyjny `AIModel` nie zna `claude-sonnet-5-5` ani `claude-haiku-5-5`. `AIProviderFactory` (wersja produkcyjna) przy modelu spoza enuma pisze ostrzeżenie do logu i bierze model z `.env`. Czyli: dopóki kod T-197 nie jest wdrożony, **nie wybieraj w panelu Sonnet 5.5 ani Haiku 5.5**, bo czat po cichu użyje innego modelu niż pokazuje panel. Sama migracja nie zmienia `divechat_settings`, model produkcyjny zostaje `claude-sonnet-5`, a od chwili migracji koszty Sonnet 5 liczą się stawką 2/10.

### Plan wycofania

- Kod: przywrócenie 4 plików z `_deploy_bak/CHAT-T-200_<znacznik>/` (rsync z backupu, md5 = wartości „produkcja” z tabeli wyżej), nowy plik `EmbeddingFailureAlert.php` do kwarantanny przez `mv` (stary `index.php` go nie używa). Potem `/api/health` i deklaracja Sentinela przywróconych plików.
- Kolejność wycofania odwrotna: najpierw `public/index.php`, potem narzędzia, na końcu `EmbeddingService.php`.
- Wiersze `openai_embed` w `divechat_db_alerts` mogą zostać, nikt ich nie czyta.
- 044: plik rollback jak wyżej, po sprawdzeniu, że panel nie wskazuje nowych modeli.
- Kryterium wycofania: `/api/health` ≠ 200 po którymkolwiek kroku albo `replay.py` z KROK 7 bez produktów przy sprawnym OpenAI.

### Deklaracja Sentinela (podgląd, właściwy blok po wdrożeniu)

Drzewo `chat.divezone.pl`, 5 plików PHP, bez vendora:
```
printf '%s\n' \
  /home/divezone/public_html/chat.divezone.pl/src/AI/EmbeddingService.php \
  /home/divezone/public_html/chat.divezone.pl/src/Usage/EmbeddingFailureAlert.php \
  /home/divezone/public_html/chat.divezone.pl/src/Tools/ProductSearch.php \
  /home/divezone/public_html/chat.divezone.pl/src/Tools/ExpertKnowledge.php \
  /home/divezone/public_html/chat.divezone.pl/public/index.php \
  > /dev/shm/decl_chat.txt
~/security/rebaseline.sh declared chat.divezone.pl --files /dev/shm/decl_chat.txt
# → zapyta [tak/NIE], wpisz: tak
```

## 6. Do decyzji Karola

1. „deployuj”: KROK 5 (kod), KROK 6 (044), KROK 7 (replay), KROK 8 (docs, commit, raport końcowy).
2. Akceptacja fallbacku leksykalnego encyklopedii w locie (§2 pkt 3, punkt 1b wyżej) albo zawężenie do samego komunikatu „chwilowo niedostępne”.
3. Akceptacja pól widocznych dla modelu w trybie awaryjnym (`notice`, `search_mode`, komunikaty pustego wyniku).
4. Akceptacja reguły epizodu: nowy epizod w ciągu 6 h od maila bez osobnego maila, brak maila o powrocie.

## 7. Repo

- Kod i testy: `c1f5e52` `fix(CHAT-T-200): ...` (8 plików, kontrola `git show --stat`, drzewo 903 pliki). Rodzic `0e73ed0`: w trakcie biegu architekt dodał `fa5df42` (ADR-142 nota 3) i `0e73ed0` (zlecenie CHAT-T-201), żaden nie dotyka plików T-200.
- Ten raport, diff produkcyjny i pliki kontroli dodatniej: osobny commit `docs(CHAT-T-200): ...`, hash w odpowiedzi konsolowej.
- `_docs/44` i `_docs/21` dopiszę w KROK 8 zgodnie ze zleceniem.

raport: _reports/CHAT-T-200_STOP.md
═══ CHAT-T-200 · BACKEND · STOP (KROK 4) ═══
