═══ CHAT-T-203 · BACKEND + MODUŁ PS · Analityka, Atrybucja, CTR zachęty: okres „Cały czas” i własny zakres dat ═══

# CHAT-T-203 — panel modułu pokazuje najwyżej 90 dni, a czat działa dłużej

Autor: architekt. Data: 2026-12-11. Karta: Chat - 163. Zgłoszenie Karola 2026-12-11. Zlecenie ma 10 kroków (KROK 0 do KROK 9). Dwa światy wdrożeniowe: najpierw backend chat.divezone.pl, potem moduł w newtmp2.

## 1. Stan (pomiary architekta, repo 8ec65cf, 2026-12-11)

- `check_deploy.py`: md5 lokal = produkcja dla `modules/divezone_chat/controllers/admin/AdminDivezoneChatController.php`, `standalone/src/Admin/CostAnalytics.php`, `standalone/src/Controller/AdminAnalyticsController.php`, `standalone/src/Controller/AdminNudgeCtrController.php`.
- CTR zachęty: moduł woła `/api/admin/nudge-ctr?days=`, backend `AdminNudgeCtrController` (clamp 365, filtr `e.created_at > NOW() - N days` na `divechat_nudge_events`).
- Moduł, `AdminDivezoneChatController.php`: whitelist `array(7, 30, 90)` z domyślnym 30 w `renderAnalyticsSection`, `renderAttributionSection`, `renderNudgeCtrSection` oraz pętle opcji w `renderAnalyticsFilters`, `renderAttributionFilters`, `renderNudgeCtrFilters`. Wartość spoza listy po cichu wraca do 30.
- Atrybucja liczy w module, bez backendu: zapytanie MySQL na `divechat_order_attribution` + `orders`, warunek `o.date_add >= DATE_SUB(NOW(), INTERVAL N DAY)`. Dane od 2026-07-15 (CHAT-T-146), więc 90 dni już nie obejmuje całości.
- Analityka woła backend: `/api/admin/cost/trend?period=&days=`, `/api/admin/cost/by-model?days=`, `/api/admin/conversations/top?limit=10&days=`, plus `/api/admin/cost/kpi` bez okresu. Routing w `standalone/config/routes.php` kieruje je do `AdminAnalyticsController` (nie do `AdminController`).
- `AdminAnalyticsController`: `days = max(1, min(365, days))`. `CostAnalytics`: filtr `created_at >= NOW() - (N || ' days')::interval` w `trend` i `byModel` (tabela `divechat_message_usage`), `started_at >= ...` w `topConversations` (`divechat_conversations`).

## 2. Cel

W zakładkach **Analityka**, **Atrybucja** i **CTR zachęty** (decyzja Karola Q255a, 2026-12-11) wybór okresu ma opcje: 7, 30, 90 dni (jak dziś), **Cały czas**, **Własny zakres** (data od, data do). Domyślnie nadal 30 dni.

### 2.1 Kontrakt backendu (rozszerzenie, zgodne wstecz)

- Endpointy `cost/trend`, `cost/by-model`, `conversations/top` (`AdminAnalyticsController` + `CostAnalytics`) oraz `nudge-ctr` (`AdminNudgeCtrController::handle` / `fetchMetrics`, filtr `e.created_at > NOW() - N days`, clamp 365) przyjmują dodatkowo `all=1` albo parę `from`, `to` w formacie `YYYY-MM-DD`.
- Pierwszeństwo: `all=1`, potem `from`/`to`, potem `days`. Wywołanie samym `days` działa i zwraca to samo co dziś (identyczny wynik przed i po zmianie).
- `all=1`: brak dolnej granicy daty.
- `from`/`to`: dni kalendarzowe w strefie Europe/Warsaw, oba końce włącznie, technicznie przedział półotwarty `[from 00:00 Warszawa, (to + 1 dzień) 00:00 Warszawa)`. Zakaz `<= 23:59:59`. Wymagane oba. Walidacja ścisła (data musi istnieć, `from <= to`). Błąd = HTTP 400 z komunikatem, nie cichy powrót do domyślnego okresu.
- Odpowiedź JSON: istniejące pola bez zmian (w tym `days` i `period` jako granularność trendu), plus NOWY obiekt `range` we wszystkich czterech endpointach i we wszystkich trybach: `{"mode": "days"|"all"|"custom", "days": int|null, "from": "YYYY-MM-DD"|null, "to": "YYYY-MM-DD"|null}`. Dla `mode=days` pole `days` wypełnione, `from`/`to` null. Dla `all` wszystkie trzy null. Dla `custom` `days` null. Kryterium „ta sama struktura co przed zmianą” oznacza: wszystkie dotychczasowe klucze i wartości identyczne, jedyna różnica to dodany `range`.
- `cost/kpi` bez zmian.
- Typy kolumn są RÓŻNE i warunek musi to obsłużyć jawnie: `divechat_conversations.started_at` to `TIMESTAMPTZ` (`sql/001_create_tables.sql`), `divechat_message_usage.created_at` według recenzji jest `TIMESTAMP` bez strefy (potwierdź pomiarem w KROK 1a, wraz ze strefą sesji Railway i tym, w jakiej strefie aplikacja faktycznie zapisuje `created_at`). Wspólny builder warunku ma dać granice dnia Warszawy dla obu typów niezależnie od ustawienia sesji.
- Kubełki trendu (`DATE(...)`, `DATE_TRUNC(...)` w `CostAnalytics::trend`) NIE zmieniasz, żeby tryb `days` dał identyczny wynik. W KROK 1a zmierz, czy `DATE(created_at)` różni się od dnia Warszawy (zależy od strefy zapisu). Jeśli tak: podaj w raporcie skalę (ile rekordów w ostatnich 90 dniach trafia do innego kubełka) jako znalezisko poboczne, do osobnej decyzji.
- Zgodność wsteczna `CostAnalytics`: stary `AdminController` (panel /admin, wygaszany) woła `trend($period, $days)`, `byModel($days)`, `topConversations($limit, $days)` na tej samej instancji (`routes.php`). Te wywołania mają dalej działać bez `TypeError` (zachowaj sygnatury albo dodaj nowe metody obok). Test w KROK 4.

### 2.2 Moduł PS

- Jeden selektor okresu we wszystkich trzech zakładkach: 7, 30, 90, „Cały czas”, „Własny zakres”. Przy „Własny zakres” dwa pola daty (od, do) i przycisk zastosowania. Parametry GET zostają czytelne w adresie (da się wkleić link do konkretnego okresu).
- Nazwy parametrów GET: `range_mode` = `days`|`all`|`custom`, `days` = 7|30|90 (tylko przy `range_mode=days`), `date_from`, `date_to` (tylko przy `custom`). NIE używasz nazwy `period` — w Analityce oznacza granularność `daily|weekly|monthly` i musi przetrwać zmianę okresu. Brak `range_mode` = zachowanie dzisiejsze (`days`, domyślnie 30), więc stare linki działają. Parametry nieużywane w danym trybie są ignorowane.
- Nieprawidłowy zakres (zła data, od > do, brak jednej z dat) = widoczny komunikat w panelu, nie cichy powrót do 30.
- Nagłówki sekcji, które dziś piszą „(N dni)”, pokazują faktyczny okres: „30 dni”, „cały czas”, „od 2026-08-01 do 2026-08-31”.
- Atrybucja: „Cały czas” = bez warunku daty. Zakres = przedział półotwarty jak w 2.1, w czasie, w jakim zapisuje się `orders.date_add`. `DATETIME` nie niesie strefy, a sesja `mysql.py` może różnić się od sesji `Db::getInstance()` sklepu, więc ustal to z czterech pomiarów i wpisz do raportu: (1) `@@global.time_zone`, `@@session.time_zone`, `@@system_time_zone`, `NOW()` przez `mysql.py`, (2) to samo z sesji PrestaShop na serwerze (`ea-php84`, bootstrap sklepu, tylko odczyt), (3) `date_default_timezone_get()` i konfiguracja `PS_TIMEZONE`, (4) jedno znane zamówienie: `date_add` porównane z czasem z innego źródła (np. log płatności albo mail potwierdzenia, jeśli dostępny bez zapisu). Do SQL trafia wyłącznie data po walidacji, sformatowana przez kod, nigdy surowy input.
- Analityka i CTR zachęty przekazują do backendu `all=1` albo `from`/`to` zgodnie z 2.1.
- Wspólna walidacja okresu dla trzech zakładek w jednym miejscu kontrolera (nie kopiuj logiki dwa razy).

## 3. Czego NIE ruszasz

- `AdminController.php` w standalone (stary panel /admin, wygaszany ADR-070).
- `standalone/config/routes.php` (niezacommitowana zmiana innej sesji), `standalone/config/tools.php` (rozjazd R-5), `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `_docs/scripts/railway_monitor_guard.sh`, cudze zmiany w drzewie.
- Nowe trasy nie są potrzebne. Jeśli uznasz, że są: STOP.
- ADR-y (pisze architekt).
- Bez blanket-rsync `standalone/`: tylko pliki wymienione w STOP.

## 4. Kroki

### KROK 0 — stan repo i odczyt
`git fetch origin && git status -sb`. Cudze zmiany w plikach z zakresu: STOP. Przeczytaj `AdminDivezoneChatController.php` (sekcje Analityka, Atrybucja, CTR zachęty, `callBackend`), `AdminAnalyticsController.php`, `CostAnalytics.php`, `AdminNudgeCtrController.php`, fragment `routes.php` z trasami analityki (tylko odczyt), `_docs/44` PUŁAPKI, `CLAUDE.md` „Mapa infrastruktury i wdrożeń”, `_instances/frontend/tasks/CHAT-T-146_frontend_zakladka-atrybucja.md`.

### KROK 1 — pomiary przed zmianą (to jest też przebieg MUTANTA)
a) Typy `divechat_message_usage.created_at`, `divechat_conversations.started_at`, `divechat_nudge_events.created_at`, strefa sesji Railway (`sql.py`, tylko odczyt).
b) Strefa MySQL i `NOW()` (`mysql.py`).
c) Niezależne liczby referencyjne, policzone bez kodu panelu, osobno dla KAŻDEGO z czterech endpointów, dla trybów: całość, zakres 2026-11-01..2026-11-30, zakres przez zmianę czasu 2026-10-24..2026-10-26 (DST, 25 h w dobie 25.10), oraz jednodniowy 2026-10-25:
   - `by-model`: suma kosztu i liczba wiadomości per model z `divechat_message_usage`.
   - `trend`: liczba wiadomości i suma kosztu w całym okresie (kubełki według obecnej logiki, bo jej nie zmieniasz).
   - `conversations/top`: lista id rozmów z `divechat_conversations` po `started_at`, `estimated_cost > 0`, kolejność kosztu, limit 10.
   - `nudge-ctr`: liczba zdarzeń per (wariant, `ab_active`) z `divechat_nudge_events` po `created_at` (typ kolumny zmierz w KROK 1a jak pozostałe).
   - MySQL (Atrybucja): liczba zamówień i `SUM(total_paid)` dla tych samych trybów.
   Wszystkie pomiary z jednym utrwalonym czasem odniesienia (wpisz go do raportu), żeby dopisane rekordy dało się policzyć.
d) Obecna produkcja, wywołanie przez realny kanał serwerowy (ten sam podpis co `callBackend`): każdy z czterech endpointów z `all=1` oraz z `days=30`. Zapisz odpowiedzi. Oczekiwanie: dzisiejszy kod ignoruje `all=1` i liczy 30 dni, więc porównanie z referencją „całość” z 1c MA wypaść FAIL dla każdego z czterech. Endpoint, dla którego nie wypada FAIL, nie ma testu z mocą rozróżniającą: STOP.

### KROK 2 — implementacja backendu
Według 2.1. Wspólne rozwiązanie okresu dla czterech endpointów (jedno miejsce walidacji i budowy warunku), zapytania parametryzowane.

### KROK 3 — implementacja modułu
Według 2.2. Logikę rozwiązywania okresu (wejście GET → okres, etykieta, warunek SQL dla Atrybucji, parametry dla backendu) umieść tak, żeby dało się ją uruchomić i sprawdzić poza przeglądarką (np. osobna klasa w module bez zależności od kontekstu panelu). `php -l` lokalnie dla każdego zmienionego pliku.

### KROK 4 — testy lokalne
- Backend: testy jednostkowe walidacji (poprawne daty, 2026-02-30, 2026-13-01, `from > to`, tylko `from`, tylko `to`, `all=1` razem z `days`) i granic przedziału (rekord o 00:00:00 Warszawy dnia `from` wchodzi, rekord o 00:00:00 dnia po `to` nie wchodzi, rekord o 23:59:59.999 dnia `to` wchodzi), w tym dni 2026-03-29 i 2026-10-25. Test zgodności starych wywołań `trend($period, $days)`, `byModel($days)`, `topConversations($limit, $days)`. Testy NIE piszą do produkcyjnej bazy (patrz raport CHAT-T-197 STOP-1).
- Backend lokalnie na kopii zapytań tylko do odczytu: każdy z czterech endpointów dla trybów z KROK 1c = referencja z KROK 1c.
- Moduł: dla przypadków 30 dni, „Cały czas”, zakresy z KROK 1c wypisz pełne zapytanie Atrybucji, uruchom je przez `mysql.py`, porównaj liczbę wierszy i sumę `total_paid` z referencją. Zgodność co do grosza.
- Kontrola dodatnia (deterministyczna): dla `days=30` i `days=90` zapytanie Atrybucji sprzed zmiany i po zmianie, z `NOW()` podmienionym w obu na ten sam utrwalony czas, dają identyczny wynik. Analogicznie odpowiedzi czterech endpointów dla `days=30` przed i po: dotychczasowe klucze identyczne, różnica tylko dodany `range`.

### KROK 5 — recenzja krzyżowa
`/codex` na diff (oba światy). Uwagi recenzenta wpisz do raportu bez rozstrzygania tych, z którymi się nie zgadzasz.

### KROK 6 — STOP (ADR-089)
Pokaż Karolowi: diff, wyniki KROK 1 i 4, uwagi recenzji, listę DOKŁADNYCH plików osobno dla backendu i dla modułu, plan wycofania (backup `_deploy_bak/`). Czekasz na „deployuj”.

### KROK 7 — po „deployuj”: wdrożenie w kolejności
1. Backend chat.divezone.pl: backup, rsync wymienionych plików (port 5739, bez `--delete`), `check_deploy.py <plik> --grep CHAT-T-203` dla każdego. Deklaracja Sentinela: gotowy blok `rebaseline.sh declared chat.divezone.pl` według `CLAUDE.md` dla Karola, nie uruchamiasz go sam.
2. Dopiero po zielonym backendzie moduł newtmp2: backup, rsync (port 5739, `--exclude config_pl.xml`, bez `--delete`), `check_deploy.py` dla każdego pliku, czyszczenie `var/cache/prod` i LSCache według `CLAUDE.md`.
Stary moduł działa z nowym backendem (zgodność wstecz), więc ta kolejność nie zostawia okna awarii.

### KROK 8 — weryfikacja na produkcji
- Powtórz KROK 1d na nowym kodzie dla KAŻDEGO z czterech endpointów: `all=1` = referencja „całość” (dopuszczalna różnica tylko o rekordy dopisane po utrwalonym czasie odniesienia, policz je jawnie), zakresy z KROK 1c = referencja dokładnie, `days=30` dotychczasowe klucze jak przed zmianą plus `range`, `from=2026-13-01&to=2026-12-01` → 400, sam `from` → 400.
- Stary `AdminController`: jeśli `routes.php` ma jeszcze trasę do którejś z jego metod analityki, jedno jej wywołanie nie daje 500. Jeśli żadnej trasy nie ma, wpisz to do raportu (dowód: grep `routes.php`).
- Moduł: zapytania Atrybucji z KROK 4 uruchomione na produkcyjnym pliku dają to samo co lokalnie.
- Błąd na produkcji: przywróć backup, STOP.

### KROK 9 — dokumentacja, commit, raport
`_docs/44`: nowe parametry okresu i strefa dat, jeśli opisujesz tam endpointy analityki albo atrybucję. `_docs/21` wpis NA GÓRZE. Git: `git pull --rebase` przed commitem, `git status`, `git add` per ścieżka, `feat(CHAT-T-203): okres caly czas i zakres dat w Analityce, Atrybucji i CTR (Chat-163)`, osobny `docs(CHAT-T-203): ...`, `git push origin main`. Raport `_reports/CHAT-T-203_okres-caly-czas-i-zakres-dat.md`, jego ścieżka w ostatniej linii odpowiedzi.

═══ CHAT-T-203 · BACKEND + MODUŁ PS · Analityka, Atrybucja, CTR zachęty: okres „Cały czas” i własny zakres dat ═══
