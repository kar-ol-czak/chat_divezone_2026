═══ CHAT-T-199 · BACKEND (moduł PS, newtmp2) · DEPLOYED ═══

# CHAT-T-199 — DIVEZONE_CHAT_SHOW_ALL = 1, widget włączony dla wszystkich

Data: 2026-12-01. Karta: Chat - 156. Autoryzacja: decyzja Karola Q241a („włącz czat”).
Zakres wykonany: wyłącznie `DIVEZONE_CHAT_SHOW_ALL` 0 → 1 oraz czyszczenie cache sklepu.
Repo HEAD w chwili pracy: `0fc6162`.

## Wynik

Widget wydaje token zwykłemu odwiedzającemu bez ciasteczek (`eligible:true`). Przed zmianą
ten sam request dostawał `eligible:false`. Filtr botów nadal odmawia (Googlebot → `eligible:false`).

## KROK 0 — odczyt

- `CLAUDE.md` (mapa infrastruktury, CACHE po wdrożeniu do modułu, Sentinel).
- `modules/divezone_chat/divezone_chat.php`: `submitDivezoneChatConfig` zapisuje
  SHOW_POLAND / SHOW_ALL / ACK_PUBLIC_RISK przez `Configuration::updateValue` z wartościami
  `'1'`/`'0'`. `shouldShowWidget()`: przy `SHOW_ALL=1` krótki obwód `return true`
  (po filtrze botów).
- `controllers/front/token.php`: gating w `canIssueToken()` → `shouldShowWidget()`.
- md5 pliku modułu i kontrolera tokenu: produkcja == repo
  (`divezone_chat.php` 4adfc0ae…, `token.php` 5b1fd2f4…), więc kod czytany lokalnie to kod produkcyjny.

**Rozbieżność ze zleceniem (bez wpływu na wynik):** zlecenie mówi, że widoczność rozstrzyga PHP
per odwiedzający w HTML i dlatego trzeba czyścić LSCache. Według kodu (ADR-087) hook
`displayFooter` wstawia BOOT i loader bezwarunkowo, HTML jest identyczny dla wszystkich,
a decyzję podejmuje niecache'owany endpoint `/module/divezone_chat/token`
(`Cache-Control: no-store`, `x-litespeed-cache-control: no-cache`). Pomiar to potwierdza:
BOOT był w HTML już przed zmianą i jest identyczny po. Cache wyczyszczono zgodnie ze zleceniem.

## KROK 1 — stan przed (mysql.py, 2026-12-01 ok. 13:23 CET)

| id | shop_group | shop | name | value | date_upd |
|---|---|---|---|---|---|
| 7589 | NULL | NULL | DIVEZONE_CHAT_ACK_PUBLIC_RISK | 1 | 2026-06-03 14:29:06 |
| 7588 | NULL | NULL | DIVEZONE_CHAT_SHOW_ALL | 0 | 2026-11-19 07:55:36 |
| 7585 | NULL | NULL | DIVEZONE_CHAT_SHOW_CUSTOMERS | 0 | 2026-11-19 07:55:36 |
| 7587 | NULL | NULL | DIVEZONE_CHAT_SHOW_POLAND | 0 | 2026-11-19 07:55:36 |

Pozostałe `DIVEZONE_CHAT_*` (bez SECRET i ALLOWED_IPS): FILTER_BOTS=1, NUDGE_ENABLED=1,
NUDGE_DELAY=15, NUDGE_VARIANT=v1, NUDGE_AB=0, PERSIST_TTL_DAYS=90, BACKEND_URL=https://chat.divezone.pl.
`PS_MULTISHOP_FEATURE_ACTIVE` = NULL (multishop wyłączony).

HTTP przed zmianą (UA Chrome 131, bez ciasteczek, 13:24 CET):
- `https://divezone.pl/` → 200, `x-litespeed-cache: hit`, `DIVEZONE_CHAT_BOOT`=1, `widget-loader.js`=1.
- `https://divezone.pl/automaty-oddechowe/aqualung-legend-3.html` → 200, miss, BOOT=1, loader=1.
- `https://divezone.pl/module/divezone_chat/token` → 200, `{"eligible":false}`.

## Wersja PHP sklepu

`ea-php72` (PHP 7.2.34). Źródło: `~/public_html/newtmp2/.htaccess`, blok cPanel
`AddHandler application/x-httpd-ea-php72___lsphp .php .php7 .phtml`. Bootstrap zwrócił
`PHP_VERSION` 7.2.34, `_PS_VERSION_` 1.7.6.1.

## KROK 2 — zapis

Sposób: skrypt PHP przekazany base64 przez stdin (`echo <b64> | base64 -d | ea-php72`),
bez żadnego pliku na serwerze. Skrypt ustawia minimalne `$_SERVER` (HOST divezone.pl, HTTPS),
`require config/config.inc.php`, potem `Configuration::updateValue("DIVEZONE_CHAT_SHOW_ALL", "1")`.

Próba na sucho (sam odczyt) przed zapisem: `Shop::isFeatureActive()`=false,
`Shop::getContextShopID(true)`=NULL, `getContextShopGroupID(true)`=NULL, czyli `updateValue`
trafia w wiersz globalny, tak samo jak zapis z panelu przy wyłączonym multishop.

Zapis (13:24:40 CET): `before`="0", `updateValue`=1 (true), odczyt po = "1".

SELECT kontrolny po zapisie:

| id | name | value | date_upd |
|---|---|---|---|
| 7589 | DIVEZONE_CHAT_ACK_PUBLIC_RISK | 1 | 2026-06-03 14:29:06 (bez zmian) |
| 7588 | DIVEZONE_CHAT_SHOW_ALL | **1** | **2026-12-01 13:24:40** |
| 7585 | DIVEZONE_CHAT_SHOW_CUSTOMERS | 0 | 2026-11-19 07:55:36 (bez zmian) |
| 7587 | DIVEZONE_CHAT_SHOW_POLAND | 0 | 2026-11-19 07:55:36 (bez zmian) |

`COUNT(*) WHERE name='DIVEZONE_CHAT_SHOW_ALL'` = 1 (nie powstał wiersz per sklep).

## KROK 2 — cache

1. `var/cache/prod` (376 MB) **przeniesiony do kwarantanny** `mv` (nie `rm`, reguła globalna):
   `~/public_html/newtmp2/var/cache/prod.CHAT-T-199_20261201-132452`. PrestaShop odbudował
   cache przy pierwszym żądaniu (strony po zmianie 200). Katalog kwarantanny zostaje do decyzji
   Karola o usunięciu. Dysk po operacji: 158 GB wolne (63%).
2. LSCache: `purge_litespeed.php?all=1` (md5 lokalny == produkcja, e91ba890…). Klucz czytany
   z pliku lokalnego, przekazany do curl przez `-K -` (stdin), nie w argv, nie wyświetlony.
   Odpowiedź 13:25:01: HTTP 200, `OK: pełny flush (awaryjny).`, nagłówek `X-Litespeed-Purge2: *`.

## KROK 3 — weryfikacja (13:25 CET, UA Chrome 131, bez ciasteczek)

- `https://divezone.pl/` (z cache-busterem) → 200, `x-litespeed-cache: miss`, BOOT=1, loader=1.
- karta produktu `aqualung-legend-3.html` → 200, miss, BOOT=1, loader=1.
- BOOT przed i po: identyczny na obu stronach (diff pusty), zgodnie z ADR-087.
- loader `/modules/divezone_chat/views/js/widget-loader.js?v=a85e9b9d` → 200, 32 346 B,
  `application/x-javascript`.
- `/module/divezone_chat/token` dwa razy → 200, `{"eligible":true, "token":<64 znaki hex>,
  "customerId":"0", "time":…, "expires_in":900}`. Wartość tokenu nie jest drukowana.
- Próba kontrolna ujemna: ten sam endpoint z UA Googlebot → `{"eligible":false}` (filtr botów działa).
- `https://chat.divezone.pl/api/health` → 200,
  `{"status":"ok","php":"8.4.28","postgres":true,"mysql":true}`.

## Czego NIE sprawdziłem

- Renderu launchera w prawdziwej przeglądarce. W tej sesji nie było narzędzia przeglądarki.
  Dowód kończy się na `eligible:true` z endpointu, z którego loader decyduje o rysowaniu.
  Do potwierdzenia przez Karola: incognito, strona sklepu, widoczny dymek czatu.
- Pełnej rozmowy przez widget (backend potwierdzony tylko przez `/api/health`; działanie
  z nowym kluczem według zlecenia potwierdziła rozmowa 1831 w CHAT-T-198).
- Ruchu i kosztów po włączeniu. ADR-064 (rate-limit/Turnstile) według komentarza w kodzie
  modułu nie jest wdrożony. Karol potwierdził ryzyko (`ACK_PUBLIC_RISK`=1).

## Droga odwrotu

Wpisać `0` tym samym skryptem (`Configuration::updateValue("DIVEZONE_CHAT_SHOW_ALL", "0")`)
albo odznaczyć „Wszyscy” w panelu modułu. Cache nie musi być czyszczony: endpoint tokenu
jest niecache'owany, efekt jest natychmiastowy.

## Sentinel

Brak deklaracji: nie wgrano ani nie zmieniono żadnego pliku PHP (skrypt szedł stdin,
`purge_litespeed.php` tylko wywołany). Zmienił się wyłącznie katalog `var/cache`.
Katalog kwarantanny zawiera 13 959 plików `.php` (skompilowany cache). Leży pod `var/cache/`,
który Sentinel wyklucza z kotwicą do korzenia drzewa: selftest
`~/security/phpfiles_baseline_selftest.sh`, przypadki „(P1) var/cache/**: cache PrestaShopa NADAL
wykluczony” i „(P11) … kotwica do korzenia” (odczyt, bez zmian w `~/security/`). Samej wartości
`PHP_INVENTORY_EXCLUDE` w conf produkcyjnym nie czytałem. Jeśli o :07 przyjdzie alert o tej
ścieżce, przyczyną jest ta kwarantanna.

## Pliki

Bez commitów kodu. Ten raport to jedyny commit.

═══ CHAT-T-199 · BACKEND (moduł PS, newtmp2) · DEPLOYED ═══
