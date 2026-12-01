═══ CHAT-T-200 · BACKEND · wyszukiwanie produktów bez OpenAI (fallback FTS + trigram) + migracja cennika 044 ═══

# CHAT-T-200 — błąd embeddingu zapytania nie może wyłączać wyszukiwania produktów

Autor: architekt. Data: 2026-12-01. Karta: Chat - 156. Decyzje Karola: Q247a (fallback), Q245b (wgrać teraz tylko migrację 044 z CHAT-T-197). Zlecenie ma 9 kroków (KROK 0 do KROK 8).

## 1. Stan (pomiary architekta, repo 418a10f)

- 2026-12-01 konto OpenAI bez środków → `EmbeddingService::getEmbedding` rzuca wyjątek (429). Rozmowa klienta 1832: dwa wywołania `search_products` zakończone błędem narzędzia. Karol doładował konto 2026-12-01 ok. 17:30.
- `standalone/src/Tools/ProductSearch.php`: embedding zapytania liczony na początku `execute` (wywołanie `getEmbedding($query)`), potem `runTracksAndMerge` uruchamia 5 torów: 3 semantyczne (`embedding_name`, `embedding_desc`, `embedding_jargon`), `searchFullText` (FTS, `ts_rank`) i `searchTrigram`, łączone `mergeRRF`. Wyjątek z embeddingu przerywa całe narzędzie, choć FTS i trigram nie potrzebują OpenAI.
- `standalone/src/Tools/ExpertKnowledge.php`: tylko tor wektorowy na `encyclopedia_chunks`, brak toru leksykalnego.
- Czat jest włączony dla wszystkich (CHAT-T-199). Zmiana działa od razu na klientach.
- W repo leżą zmiany CHAT-T-197 (commity 5708be7, 418a10f), NIEWDROŻONE. Z nich wgrywasz tylko migrację `sql/044_model_pricing_2026_12.sql` (cennik w bazie, bez kodu).

## 2. Cel

1. `search_products` przy błędzie embeddingu zwraca wyniki z torów FTS + trigram (scalone tym samym `mergeRRF`), z jawną flagą w `search_debug` (np. `embedding_failed: true`, powód bez sekretów).
2. Degradacja jest GŁOŚNA (zasada „awaria głośna”): wpis w logu przy każdym zdarzeniu plus mail alertu do adresu, którego używa istniejący mechanizm alertów (`protect_cost_alert_email` / `DIVECHAT_COST_ALERT_EMAIL`, wzorzec `DbHealthAlert` albo `CostGuard`), z limitem jednego maila na epizod i przypomnieniem nie częściej niż co 6 h. Bez nowego adresu na sztywno.
3. `get_expert_knowledge` przy błędzie embeddingu: zbadaj w KROK 1, czy `encyclopedia_chunks` ma kolumnę lub indeks pozwalający na wyszukiwanie leksykalne bez migracji. Jeśli tak, fallback leksykalny z flagą. Jeśli wymaga migracji, NIE robisz jej: zwracasz ustrukturyzowaną informację „wyszukiwanie wiedzy chwilowo niedostępne” (bot nie może udawać, że baza nic nie zawiera) i opisujesz opcję w raporcie.
4. Migracja cennika 044 wykonana na Railway.

## 3. Czego NIE ruszasz

- Kod CHAT-T-197 poza migracją 044: `ChatService`, `ClaudeProvider`, `AIModel`, `src/Eval/`, skrypty ewaluacji. Nic z tego nie idzie na serwer.
- `standalone/config/routes.php`, `standalone/config/tools.php`, `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), cudze zmiany w drzewie.
- Wagi i logika `mergeRRF` przy działającym embeddingu: wynik przy sprawnym OpenAI ma być identyczny jak dziś.
- Testy, które piszą do produkcyjnej bazy (`PricingServiceTest`, `UsageLoggerTest` i podobne, patrz raport CHAT-T-197 STOP-1). Nie uruchamiasz ich.
- ADR-y.

## 4. Kroki

### KROK 0 — stan repo i odczyt
`git fetch origin && git status -sb` (przy rozjeździe z cudzymi zmianami w drzewie: STOP). Przeczytaj `ProductSearch.php`, `ExpertKnowledge.php`, `EmbeddingService.php`, `Usage/DbHealthAlert.php`, `Usage/CostGuard.php`, `_docs/44` PUŁAPKI, `CLAUDE.md` (mapa, Sentinel), `_reports/CHAT-T-197_STOP-1.md` (sekcja o testach piszących do bazy), `sql/044_*`.

### KROK 1 — rekonesans
a) Kto jeszcze woła `getEmbedding` (grep) i co się dzieje przy wyjątku w każdym miejscu.
b) `encyclopedia_chunks`: kolumny, indeksy (`sql.py`, tylko odczyt). Czy FTS albo trigram jest możliwy bez migracji.
c) Jak `searchFullText` i `searchTrigram` zachowują się dla pustego `expandedQuery` / krótkich zapytań.

### KROK 2 — implementacja
- `ProductSearch`: łapiesz wyjątek embeddingu, `runTracksAndMerge` dostaje brak wektora i pomija 3 tory semantyczne. Fallback kategorii T-017 działa także w trybie bez wektora.
- `ExpertKnowledge`: według KROK 1b i §2 pkt 3.
- Alert: według §2 pkt 2, idempotentny (stan w istniejącym mechanizmie albo w nowej tabeli tylko jeśli istniejąca się nie nadaje, wtedy STOP przed migracją).

### KROK 3 — testy (bez zapisu do produkcyjnej bazy)
- Testy jednostkowe z atrapą `EmbeddingService` rzucającą wyjątek: wynik niepusty dla zapytania z nazwą produktu (np. „czarny VDS smart”, nazwy wziąć z realnych danych tylko do odczytu), flaga ustawiona, alert wywołany raz na epizod.
- Mutant: bez łapania wyjątku test MA wypaść FAIL.
- Kontrola dodatnia: przy sprawnym embeddingu kolejność wyników dla 10 realnych zapytań identyczna jak przed zmianą (zapis przed i po, lokalnie, tylko odczyt baz).

### KROK 4 — STOP (ADR-089)
Pokaż Karolowi: diff, wyniki testów, listę DOKŁADNYCH plików do wysłania na chat.divezone.pl, treść migracji 044 i rollbacku, plan wycofania. Czekasz na „deployuj”.

### KROK 5 — po „deployuj”: wdrożenie
Backup `_deploy_bak/`, rsync wymienionych plików (port 5739, bez `--delete`), `check_deploy.py` dla każdego (md5, `php -l` ea-php84, `/api/health`). Deklaracja Sentinela: wypisz Karolowi gotowy blok `rebaseline.sh declared chat.divezone.pl` według `CLAUDE.md`, nie uruchamiasz go sam.

### KROK 6 — migracja 044
`sql.py --write --file sql/044_model_pricing_2026_12.sql`, SELECT kontrolny `divechat_model_pricing` przed i po. `divechat_settings` bez zmian (SELECT przed i po).

### KROK 7 — weryfikacja na produkcji
`replay.py -m "czy są czarne VDS smart?"`: wyniki produktów przy sprawnym OpenAI. Test trybu awaryjnego na produkcji NIE jest wymagany (nie psujemy klucza). Jeśli replay pokaże błąd: przywróć backup, STOP.

### KROK 8 — dokumentacja, commit, raport
`_docs/44` PUŁAPKI: (1) błąd embeddingu zapytania wyłączał całe `search_products` do CHAT-T-200, (2) `PricingServiceTest` i `UsageLoggerTest` piszą do produkcyjnej bazy Railway. `_docs/21` wpis NA GÓRZE. Git: `git add` per ścieżka, `fix(CHAT-T-200): ... (Chat-156)`, osobny `docs(CHAT-T-200): ...`, push. Raport `_reports/CHAT-T-200_wyszukiwanie-bez-openai.md`, jego ścieżka w ostatniej linii odpowiedzi.

═══ CHAT-T-200 · BACKEND · wyszukiwanie produktów bez OpenAI (fallback FTS + trigram) + migracja cennika 044 ═══
