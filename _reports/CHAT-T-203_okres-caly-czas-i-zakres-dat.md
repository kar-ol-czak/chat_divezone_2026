═══ CHAT-T-203 · backend · [KROK 6 / STOP] ═══

# CHAT-T-203: okres „Cały czas” i własny zakres dat w Analityce, Atrybucji i CTR zachęty. Raport cząstkowy na STOP (ADR-089)

Instancja: backend (CC). Data: 2026-12-11. Zlecenie: `_instances/backend/tasks/CHAT-T-203_BACKEND_okres-caly-czas-i-zakres-dat.md` (commit 51a1ac5, 10 kroków, kompletne).
Stan: KROK 0 do KROK 5 wykonane, **KROK 6 STOP. Czekam na „deployuj”.** Na produkcji nic nie zmieniłem.

Kod NIE jest zacommitowany (commit `feat(CHAT-T-203)` przewiduje KROK 9, po wdrożeniu). Ten commit obejmuje wyłącznie ten raport i plik recenzji Codex.

## 0. Stan repo (KROK 0)

- `git fetch origin && git status -sb`: `main...origin/main`, bez rozjazdu.
- Cudze niezacommitowane zmiany: `standalone/config/routes.php` (trasa `/api/chip-event`, CHAT-T-090), `_ops/newtmp2_root/purge_litespeed.php`, `_docs/scripts/railway_monitor_guard.sh`. Żadna nie dotyka tras analityki. Nie ruszałem ich.
- md5 produkcji = HEAD dla `CostAnalytics.php`, `AdminAnalyticsController.php`, `AdminNudgeCtrController.php` i modułowego `AdminDivezoneChatController.php` (pomiar 2026-12-11 ok. 09:20 UTC).
- Nowe trasy nie są potrzebne. `routes.php` niezmieniony.

## 1. Pomiary przed zmianą (KROK 1)

Utrwalony czas odniesienia **T0 = 2026-12-11 09:00:00 UTC = 10:00:00 Europe/Warsaw**. Skrypty i surowe wyniki: `_diag_local/t203/` (niezacommitowane: `ref_*.sql`, `ref_*.out`, `k1d_before.json`).

### 1a. Railway (sql.py, tylko odczyt)

| kolumna | typ |
|---|---|
| `divechat_message_usage.created_at` | `timestamp without time zone`, DEFAULT `now()` |
| `divechat_conversations.started_at` | `timestamp with time zone` |
| `divechat_nudge_events.created_at` | `timestamp with time zone` |

- Strefa sesji Railway: `TimeZone = Etc/UTC` (`pg_settings.reset_val = Etc/UTC`, `boot_val = GMT`), brak ustawień per rola i per baza (`pg_db_role_setting` pusty). Aplikacja nie ustawia strefy (brak `SET TIME ZONE` w `src/Database`).
- **Strefa zapisu `message_usage.created_at`: UTC.** Dowód: ostatni wpis zużycia każdej rozmowy porównany z `divechat_conversations.updated_at` (TIMESTAMPTZ, ustawiane `NOW()` w tym samym `UsageLogger::log`). 1793 z 1809 rozmów: różnica ≤ 60 s względem UTC, także w miesiącach letnich (2026-04-30..2026-12-11). Pozostałe 16 (czerwiec 2026) to rozmowy z późniejszą aktualizacją `updated_at`, ani jedna nie ma przesunięcia o 1 h lub 2 h.
- **Kubełki trendu (znalezisko poboczne, do osobnej decyzji):** `DATE(created_at)` = dzień UTC, nie dzień Warszawy. Za ostatnie 90 dni przed T0: **135 z 3022** rekordów zużycia (32 rozmowy, 9,4167 z 273,2333 USD) trafia do innego kubełka dziennego niż dzień Warszawy (rekordy z 22:00/23:00–24:00 UTC). Zgodnie ze zleceniem kubełków nie zmieniałem.

### 1b. MySQL i strefa `orders.date_add` (cztery pomiary)

1. `mysql.py`: `@@global.time_zone = SYSTEM`, `@@session.time_zone = SYSTEM`, `@@system_time_zone = CET`, `NOW() = 2026-12-11 10:01:17`, `UTC_TIMESTAMP() = 09:01:17` (przesunięcie +01:00).
2. Sesja PrestaShop na serwerze (bootstrap `config/config.inc.php`, tylko SELECT): te same wartości MySQL, `NOW() = 10:01:41` przy UTC 09:01:41. **Odstępstwo od zlecenia:** uruchomione przez **ea-php72**, nie ea-php84. Sklep działa na ea-php72 (`newtmp2/.htaccess`: `AddHandler application/x-httpd-ea-php72___lsphp`), a PS 1.7.6 nie wstaje na 8.4. Skrypt w `/dev/shm`, po użyciu przeniesiony (`.done`).
3. `date_default_timezone_get() = Europe/Warsaw`, `PS_TIMEZONE = Europe/Warsaw`, PHP 7.2.34 (`config.inc.php`: `@date_default_timezone_set(Configuration::get('PS_TIMEZONE'))`).
4. Znane zamówienia: `pr_divechat_order_attribution.conversation_last_at` (PHP sklepu, `date('Y-m-d H:i:s', ts)`) porównane z niezależnym zegarem Railway (`divechat_conversations.updated_at`, TIMESTAMPTZ):
   - zima: zam. 128471 `14:40:17` = Railway `13:40:17 UTC` = `14:40:17` Warszawa (CET),
   - lato: zam. 123112 `2026-07-20 10:05:17` = Railway `08:05:17 UTC` = `10:05:17` Warszawa (CEST).
   `orders.date_add` tego zamówienia (`10:17:28`) i `attribution.date_add` (`10:17:29`) zapisuje ten sam proces PHP.
   **Ograniczenie:** czasu zamówienia z w pełni niezależnego źródła (log bramki, mail) nie zestawiłem, bo bez zapisu nie było takiego źródła. Dowód dotyczy zegara PHP sklepu, którym pisane jest też `date_add`.

**Wniosek:** `orders.date_add` = czas ścienny Europe/Warsaw z DST. MySQL `NOW()` chodzi na tym samym zegarze. Zakres Atrybucji = naiwne granice `[from 00:00:00, to+1 00:00:00)`.

### 1c. Referencje niezależne od kodu panelu

Granice dnia Warszawy wpisane ręcznie jako literały UTC (`ref_pg*.sql`), MySQL jako literały czasu ściennego (`ref_mysql.sql`).

| tryb | by-model (wiad. / USD) | trend razem | TOP10 (id) | nudge v1/false shown·clicks·dismiss | Atrybucja (zam. / total_paid) |
|---|---|---|---|---|---|
| całość (< T0) | sonnet-5 5006/456,837152 · sonnet-4-6 2269/173,491913 · gpt-5-mini 915/2,016510 · gpt-4.1 326/5,920341 · haiku-4-5 1/0,039914 | 8517 / 638,305830 | 1413, 1509, 806, 1714, 626, 598, 807, 1070, 1104, 1417 | 397916·3495·160536 (+ v1/true 22638·192·8733, v2/false 2·1·0, v2/true 18527·103·10805) | 281 / 301099,33 |
| 2026-11-01..11-30 | sonnet-5 577/56,838974 | 577 / 56,838974 | 1714, 1721, 1757, 1775, 1810, 1701, 1692, 1770, 1688, 1747 | 39628·362·16782 | 43 / 51278,42 |
| 2026-10-24..10-26 (DST) | sonnet-5 153/15,574449 | 153 / 15,574449 | 1648, 1643, 1642, 1630, 1628, 1639, 1634, 1633, 1647, 1637 | 7369·86·3151 | 0 / — |
| 2026-10-25 (doba 25 h) | sonnet-5 50/5,726038 | 50 / 5,726038 | 1634, 1633, 1635, 1632 | 2606·34·1153 | 0 / — |

W zakresach DST nie ma żadnego zamówienia z atrybucją, więc dla Atrybucji dodałem w KROK 4 zakres z danymi (2026-12-01..12-10).

### 1d. Mutant: obecna produkcja (kanał serwerowy, podpis jak `callBackend`, employee 2, `k1d_before.json`, 09:03 UTC)

| endpoint | `all=1` zwraca | referencja „całość” | wynik |
|---|---|---|---|
| trend | 674 wiad. / 50,406329 USD, `days: 30` | 8517 / 638,305830 | **FAIL** |
| by-model | tylko sonnet-5 674 | 5 modeli | **FAIL** |
| conversations/top | 1871, 1775, 1810, … | 1413, 1509, 806, … | **FAIL** |
| nudge-ctr | v1/false 40651·324·16879 | 397916·3495·160536 + 3 wiersze | **FAIL** |

Wszystkie cztery wypadają FAIL, więc każdy test ma moc rozróżniającą. Dodatkowo dzisiejsza produkcja zwraca **200** (ignoruje parametry) dla `from=2026-11-01&to=2026-11-30` i dla `from=2026-13-01&to=2026-12-01`.

## 2. Implementacja

### Backend (ŚWIAT 1)

- **`standalone/src/Admin/DateRange.php` (nowy):** jedno miejsce walidacji i budowy warunku dla czterech endpointów. Pierwszeństwo `all=1` > `from`/`to` > `days`.
  - `days`: warunek 1:1 jak dotąd (`kol >= NOW() - (? || ' days')::interval`, dla nudge operator `>`), clamp 1..365 jak dotąd.
  - `all`: `TRUE`.
  - `custom`: `[(from::timestamp AT TIME ZONE 'Europe/Warsaw'), ((to+1)::timestamp AT TIME ZONE 'Europe/Warsaw'))`, a dla kolumny TIMESTAMP w UTC dodatkowo `AT TIME ZONE 'UTC'`. Wynik nie zależy od strefy sesji. Daty idą jako parametry prepared statement.
  - Błąd = `InvalidArgumentException` → HTTP 400 z komunikatem.
  - `fromRequest` czyta `$_GET`, bo `Request` nie wystawia surowej tablicy, a `getQueryParam()` ma typ zwrotny string. To poprawka po recenzji (sekcja 4).
- **`CostAnalytics.php`:** nowe `trendInRange`, `byModelInRange`, `topConversationsInRange`. Stare `trend($period, $days)`, `byModel($days)`, `topConversations($limit, $days)` zostają z tymi samymi sygnaturami i delegują (`DateRange::days()` bez clampu, jak dotąd). Kubełki trendu bez zmian.
- **`AdminAnalyticsController.php`, `AdminNudgeCtrController.php`:** okres z `DateRange`, 400 przy błędzie, w odpowiedzi nowy obiekt `range`. Dotychczasowe klucze bez zmian. **Decyzja do akceptacji:** klucz `days` = `null` w trybach `all` i `custom`. Wpisanie tam 30 byłoby nieprawdą, a okres opisuje `range`.
- `cost/kpi` bez zmian. `AdminController.php` nietknięty.

### Moduł PS (ŚWIAT 2)

- **`modules/divezone_chat/classes/DiveChatPeriod.php` (nowy, PHP 7.2):** wejście GET → okres, parametry backendu, warunek i pełne SQL Atrybucji. Nie zależy od kontekstu panelu (uruchamialna z CLI).
  - Bez `range_mode`: zachowanie sprzed zmiany 1:1 (whitelista 7/30/90, wartość spoza listy → 30), więc stare linki działają.
  - Z `range_mode`: błąd = kod (`bad_mode`, `bad_days`, `missing_date`, `bad_date_from`, `bad_date_to`, `from_after_to`), bez cichego powrotu do 30.
  - Do SQL trafia wyłącznie data po walidacji, sformatowana przez `DateTime`.
- **`AdminDivezoneChatController.php`:**
  - `require_once` klasy, wspólne `resolvePeriod`, `periodLabel`, `periodHeadingSuffix`, `renderPeriodError`, `renderPeriodSelector` dla trzech zakładek.
  - Jeden selektor: 7/30/90 dni, Cały czas, Własny zakres (dwa pola daty i „Zastosuj”). GET: `range_mode`, `days`, `date_from`, `date_to`. Nazwa `period` zostaje dla granularności.
  - Nagłówki pokazują faktyczny okres („30 dni”, „cały czas”, „od X do Y”).
  - Błędny okres: czerwony komunikat „Nieprawidłowy okres: … Dane nie zostały pobrane.”, bez zapytań. W Analityce KPI zostaje, bo nie zależy od okresu.
- **Wymaga JS** (selektor ustawia ukryte pola). Do decyzji Karola, sekcja 4 pkt 3.
- Nowe napisy UI tylko przez `$this->l()` po polsku, jak cały kontroler. Osobnych wpisów EN nie dodałem, bo moduł nie ma plików tłumaczeń w repo.

## 3. Testy lokalne (KROK 4)

| test | wynik |
|---|---|
| `standalone/tests/Admin/DateRangeTest.php`: walidacja (2026-02-30, 2026-13-01, from > to, tylko from, tylko to, all=1 z days, tablice, NUL), granice na **lokalnym PG14** (00:00:00 dnia from wchodzi, 00:00:00 dnia po to nie wchodzi, 23:59:59.999 dnia to wchodzi) dla 2026-03-29 (23 h) i 2026-10-25 (25 h, obie chwile 02:30), obie klasy kolumn × 3 strefy sesji (UTC, Europe/Warsaw, America/New_York), kontrole dodatnie mutantów (brak +1 dnia, zły typ kolumny) | **58/58 PASS** |
| `_diag_local/t203/parity_backend.php`: logika czterech endpointów na Railway w sesji `READ ONLY` vs referencja 1c | **zgodne we wszystkich 16 przypadkach** (4 endpointy × 4 tryby). Całość: trend, by-model i top identyczne, nudge v1/false różni się dokładnie o 28 `nudge_shown` i 5 `nudge_dismiss` dopisanych po T0 (policzone jawnie), zero nowych wpisów zużycia i rozmów po T0 |
| kontrola dodatnia backendu: stary kod (HEAD, przemianowana przestrzeń nazw) vs nowy dla days=30 i days=90 w **jednej transakcji** (`NOW()` stałe = 2026-12-11 09:10:59 UTC) | trend, by-model, top, nudge **identyczne**, także przez stare sygnatury (zgodność `AdminController`). Mutant days=31 ≠ days=30 |
| `_diag_local/t203/module_test.py`: SQL Atrybucji z `DiveChatPeriod::attributionSql()` uruchomione przez `mysql.py` | **23/23 PASS**: listopad 43/51278,42, DST 0, 25.10 0, cały czas 281/301099,33 (0 zamówień po T0), 2026-12-01..10 20/19344,37 = literał, 30 dni przy `NOW()`=T0 40/43649,13 = literał. Tekst SQL days=30 i days=90 (nowy link i stary bez `range_mode`) **bajt w bajt** jak przed zmianą, wiersze identyczne (40 i 152). Mutant 29 ≠ 30. Walidacja 9 przypadków |
| `DiveChatPeriod` na serwerowym **ea-php72** vs lokalnie (5 przypadków, md5 SQL) | identyczne |
| `php -l`: moduł na ea-php72 (serwer, kopie w `/dev/shm`), backend na ea-php84 | czysto |
| JS selektora (`selector_test.js`, atrapa DOM w node) | 7/7: Cały czas → `range_mode=all`, 90 → `range_mode=days&days=90`, Własny zakres bez autowysyłki, submit `range_mode=custom&date_from=…&date_to=…`, powrót do 7 dni chowa pola dat |

Testy nie pisały do Railway ani do MySQL. Zapis tylko do lokalnej bazy `t203_daterange` (PG14).

## 4. Recenzja krzyżowa (KROK 5)

`/codex`, gpt-5.6-sol, reasoning xhigh. Pełny tekst: `_docs/reviews/CODEX_REVIEW_20261211_chat-t-203-okres.md`.

1. **WYSOKI:** `from[]=x` daje `TypeError` (500) zamiast 400, bo `Request::getQueryParam()` ma typ zwrotny string. `all=1&from[]=x` łamie pierwszeństwo. *Potwierdziłem lokalnie. To też regresja, bo `days[]=x` dawało wcześniej 1 dzień.* **Poprawione po recenzji:** `fromRequest` czyta `$_GET`, plus 5 nowych testów.
2. **ŚREDNI:** wartownik `"\0absent"` podany w GET dawał cichy powrót do 30 dni. **Poprawione razem z pkt 1** (wartownik usunięty, test NUL).
3. **ŚREDNI:** selektor działa tylko z JS, brak fallbacku `<noscript>`. *Nie poprawiałem. Częściowo się nie zgadzam: back office PrestaShop sam wymaga JS. Do decyzji Karola.*
4. **ŚREDNI:** testy omijają ścieżkę HTTP (`Request`, status 400, pełna odpowiedź kontrolera). *Zgadzam się.* Część pokryłem testami `fromRequest`. Status 400 i kompletną odpowiedź sprawdzi dopiero KROK 8 na produkcji.
5. **NISKI:** w teście powtórzona godzina 02:30 była niejednoznaczna i mogła być tą samą chwilą co drugi rekord. **Poprawione:** dwie chwile jawnie w UTC (00:30 i 01:30) i asercja, że są różne przy tym samym czasie ściennym.

Recenzent nie znalazł ścieżki SQL injection ani XSS.

## 5. Pliki do wdrożenia (dokładna lista)

**Backend → `~/public_html/chat.divezone.pl/` (bez prefiksu `standalone/`), ea-php84:**

| repo | serwer | md5 lokalnie |
|---|---|---|
| `standalone/src/Admin/DateRange.php` (NOWY) | `src/Admin/DateRange.php` | `46931a4fc0667b18410a48a211da3dd8` |
| `standalone/src/Admin/CostAnalytics.php` | `src/Admin/CostAnalytics.php` | `470890095b989b65b53d6a88fef0667f` |
| `standalone/src/Controller/AdminAnalyticsController.php` | `src/Controller/AdminAnalyticsController.php` | `9cfe701a3072f6875f33d555ea1f6e01` |
| `standalone/src/Controller/AdminNudgeCtrController.php` | `src/Controller/AdminNudgeCtrController.php` | `22e5c42b759a315213cd6b961721f6b8` |

`dump-autoload` nie jest potrzebny: na serwerze autoloader PSR-4 nie jest autorytatywny (brak `setClassMapAuthoritative` w `vendor/composer/autoload_real.php`, `DiveChat\\` → `src`), więc pliki vendora się nie zmienią. `tools.php` i `routes.php` nie są w deployu.

**Moduł → `~/public_html/newtmp2/modules/divezone_chat/` (port 5739, `--exclude config_pl.xml`, bez `--delete`):**

| repo | md5 lokalnie |
|---|---|
| `modules/divezone_chat/classes/DiveChatPeriod.php` (NOWY, katalog `classes/` już istnieje na serwerze z podkatalogiem `tools/`) | `2bedc387454817e6b9a3badd80198901` |
| `modules/divezone_chat/controllers/admin/AdminDivezoneChatController.php` | `686c95b5f6d80ae4a370270b1774e88e` |

Kolejność (KROK 7): najpierw backend i smoke `/api/health` oraz 4 endpointy, dopiero potem moduł, cache `var/cache/prod` i LSCache. Stary moduł działa z nowym backendem (tryb days bez zmian).

## 6. Plan wycofania

- Przed rsync: kopia obecnych plików do `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-203_<znacznik>/` (4 pliki backendu) i analogicznie dla modułu (`AdminDivezoneChatController.php`). Obecne md5 produkcji = HEAD: `6c5ce645…` CostAnalytics, `c12b3639…` AdminAnalyticsController, `daace450…` AdminNudgeCtrController, `472701c6…` kontroler modułu.
- Wycofanie = przywrócenie kopii. Nowe pliki (`DateRange.php`, `DiveChatPeriod.php`) przenoszę do kwarantanny przez `mv` (bez `rm`). Do tego czyszczenie cache PS i LSCache, a potem md5 = HEAD i smoke.
- Zmiana nie dotyka baz (zero migracji), więc wycofanie jest pełne.

## 7. Czego NIE sprawdziłem / ryzyka

- Render w prawdziwej przeglądarce i działanie selektora w panelu (sprawdzone tylko HTML poza PS i JS na atrapie DOM). Do KROK 8.
- Prawdziwy status HTTP 400 na produkcji i kompletna odpowiedź kontrolerów: KROK 8.
- Strefa `orders.date_add` z w pełni niezależnego źródła czasu zamówienia (sekcja 1b pkt 4).
- Zachowanie bez JS (pkt 3 recenzji).

## 8. Znaleziska poboczne (do osobnych zadań, nie ruszałem)

1. Kubełki dzienne trendu liczone po dniu UTC: 135/3022 rekordów (4,5%) w 90 dniach w innym dniu niż dzień Warszawy (sekcja 1a).
2. Na produkcji w `newtmp2/modules/divezone_chat/` leży stara kopia `AdminDivezoneChatController.php` w KORZENIU modułu (35020 B, czerwiec 2026, md5 `486f6fa0…`), poza `controllers/admin/`. Nieużywana przez routing PS (do potwierdzenia), kandydat do kwarantanny. Decyzja Karola.

## 9. Pliki robocze (niezacommitowane)

`_diag_local/t203/`: `ref_pg.sql`, `ref_pg_top.sql`, `ref_pg_nudge.sql`, `ref_mysql.sql` z wynikami `.out`, `call_prod.php`/`call_prod.sh` (wywołanie kanałem serwerowym, sekret czytany po stronie serwera), `k1d_before.json`, `parity_backend.php`/`.json`, `old_*.php` (kopie HEAD do kontroli dodatniej), `module_sql.php`, `module_test.py`/`.json`, `render_selector.php`, `selector.js`, `selector_test.js`. Lokalna baza testowa `t203_daterange` (PG14).

raport: _reports/CHAT-T-203_okres-caly-czas-i-zakres-dat.md
═══ CHAT-T-203 · backend · [KROK 6 / STOP] ═══
