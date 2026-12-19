# Czat AI divezone.pl

## Opis projektu
Czat AI ze wyszukiwaniem semantycznym dla sklepu nurkowego divezone.pl (PrestaShop 1.7.6, prefix tabel: pr_). Wykorzystuje pgvector, function calling (Claude/OpenAI API), bazę wiedzy ekspercką. Architektura hybrydowa: moduł PS (widget + panel admina) + standalone API na chat.divezone.pl (PHP 8.4).

## ⚠️ FORMAT KAŻDEGO RAPORTU (obowiązkowo, wszystkie instancje)
Każdy raport z pracy MUSI mieć na SAMEJ GÓRZE i na SAMYM DOLE ramkę z numerem taska i instancją, w formacie:
```
═══ CHAT-T-NNN · INSTANCJA · [KROK X / DEPLOYED / STOP] ═══
```
Powód: operator prowadzi kilka wątków równolegle i wkleja raporty między sesjami. Bez numeru taska u góry i u dołu raport trafia pod niewłaściwą rozmowę i powstają kosztowne pomyłki (zdarzyło się 2026-07-27). Numer taska w środku raportu NIE wystarcza — musi być pierwszą i ostatnią linią.

## ⚠️ MAPA INFRASTRUKTURY I WDROŻEŃ — dla architekta (czytaj PRZED pisaniem tasków i deployem)

**DWA OSOBNE ŚWIATY WDROŻENIOWE — nie mylić, każdy to inny rsync w inne miejsce:**

- **ŚWIAT 1 — BACKEND standalone.** Osobna domena `chat.divezone.pl`, PHP 8.4. Kod na serwerze w `~/public_html/chat.divezone.pl/src|public|config` (BEZ prefiksu `standalone/` — w repo lokalnym jest `standalone/`). Deploy = rsync `standalone/` → `chat.divezone.pl/` + kopia zmienianych plików do `~/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/` (mkdir -p, reguła „Pliki na serwerze sklepu.”, ADR-089 nota 1) + md5 + `php -l` + smoke `/api/health`, STOP przed rsync (ADR-089). Łączy się z Railway PG (`divechat_*`, `chip_path`) i MySQL PrestaShop (read-only).
- **ŚWIAT 2 — SKLEP + WIDGET + PANEL PS.** Cała instalacja PrestaShop w `~/public_html/newtmp2` (**newtmp2 TO PRODUKCJA sklepu**). Moduł czatu w `~/public_html/newtmp2/modules/divezone_chat/`. Widget: `modules/divezone_chat/views/js/widget-bundle.js` + `transport.js`. Panel admina/recenzji: `modules/divezone_chat/controllers/admin/AdminDivezoneChatController.php`. Deploy robi CC po słowie „deployuj” od Karola (STOP-gate ADR-089): kopia zmienianych plików do `~/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/` (mkdir -p, reguła „Pliki na serwerze sklepu.”, ADR-089 nota 1), rsync (port 5739, `--exclude config_pl.xml`, bez `--delete`), md5, czyszczenie `var/cache/prod` + LSCache. Karol nie wgrywa ręcznie.

**Kopie wdrożeń (oba światy, ADR-089 nota 1, CHAT-T-206).** Kopia zmienianych plików idzie wyłącznie do `/home/divezone/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/`. Brak katalogu: zakładasz go `mkdir -p`, nie wybierasz innego miejsca. Zakaz zapisu kopii w `public_html` i w `/home/divezone` poza `_claude_files`. Kopia ma leżeć na serwerze PRZED rsync (STOP-gate ADR-089 bez zmian). Raport końcowy wymienia każdą ścieżkę, którą zadanie zostawiło na serwerze. Stare kopie przeniesione 2026-12-18 (CHAT-T-207) do `~/_claude_files/chat/backup/` pod dotychczasowymi nazwami (starsze nazwy mają sufiks `_RRRRMMDD-GGMMSS` albo go nie mają, nowe wg wzoru z tego akapitu), w `~/public_html/chat.divezone.pl/_deploy_bak/` zostały 2 pliki ATTR (projekt atrybutów), a `~/_deploy_bak/` jest wspólny z innymi projektami, czat nic tam nie zapisuje. Nowych kopii tam nie zapisujesz.

**TRZECIE MIEJSCE (nie „świat", bo bez rsync do docrootu): skrypty poza `public_html`** — `/home/divezone/security/`, `/home/divezone/.scripts/`, `/home/divezone/_diag/` oraz `/home/divezone/scripts/embeddings/` (pipeline embeddingów, ADR-128, CHAT-T-150). Czytają `.env` **ścieżką bezwzględną** z `~/public_html/chat.divezone.pl/.env` — **bez kopii sekretu**. Python: `/usr/bin/python3.12` (3.12.13); `/usr/bin/python3` = 3.6.8, za stary.

**⚠️ TUNEL DO RAILWAY (CHAT-T-195, ADR-141, od 2026-11-05) — czat NIE łączy się z Railway bezpośrednio.** Od 2026-11-04 smarthost nie nawiązuje TCP z żadnym IP Railway (publiczna lista reputacji, smarthost nie odblokuje). Trasa: `127.0.0.1:14368` (smarthost) → ssh → `s81.mydevil.net` → `switchback.proxy.rlwy.net:14368`.
- **`DATABASE_URL`** w `~/public_html/chat.divezone.pl/.env` = `127.0.0.1:14368` (tunel). Czytają ją backend i embeddingi. **`DATABASE_URL_DIRECT`** = stara trasa bezpośrednia. Czyta ją WYŁĄCZNIE `~/_diag/railway_monitor.php` (fallback na `DATABASE_URL`), więc monitor, raport dobowy i maile do smarthost opisują trasę bezpośrednią. `railway_tcp FAIL` w monitorze jest w tym okresie OCZEKIWANY i nie znaczy, że czat nie działa. Stan czatu: `/api/health` i log strażnika.
- **Strażnik:** `~/_diag/railway_tunnel_guard.sh` (repo `_docs/scripts/`), cron `* * * * *`, log `~/_diag/railway_tunnel_guard.log`, wyjście ssh `~/_diag/railway_tunnel_ssh.out`, pid `~/_diag/railway_tunnel.pid`. Sonda = PG SSLRequest przez tunel. `ODMOWA` lub martwy ssh → restart, `EOF`/`CISZA` → jeden restart próbny, potem wpis `CEL …` (problem s81→Railway, restart nie pomoże). Odtworzenie po zabiciu ssh zmierzone: 28 i 32 s.
- **Klucz:** `~/.ssh/id_ed25519_railway_tunnel` (tylko tunel). Na s81 (`karlsenconsultng`) wpis `restrict,port-forwarding,permitopen="switchback.proxy.rlwy.net:14368",command="/usr/bin/false",from="193.93.88.95"`. Inny cel w `-L` = `administratively prohibited`. Zmiana celu wymaga zmiany OBU: `TARGET` w strażniku i `permitopen` na s81.
- **Deploy strażnika:** pojedynczy plik, `chmod 755` po transferze (cron woła skrypt bezpośrednio, patrz pułapka `rsync -a` w `_docs/44`). Diagnoza ręczna: `ss -ltnp | grep 14368` (musi być `127.0.0.1`, nigdy `0.0.0.0`).
- **Alert strażnika (CHAT-T-196):** mail ALARM po `ALERT_AFTER_S`=300 s nie-OK, przypomnienie co `ALERT_REPEAT_S`=21600 s, POWROT po odtworzeniu, limit `ALERT_MAX_PER_DAY`=6/dobę, adres `DIVECHAT_COST_ALERT_EMAIL` z `.env`, stan `~/_diag/railway_tunnel_alert.state`. Test bez ruszania tunelu: `ALERT_TEST_PROBE=CISZA|OK` z osobnym `ALERT_STATE` i `ALERT_SUBJECT_TAG`.
- **Guard monitora (CHAT-T-209):** `~/_diag/railway_monitor_guard.sh` (repo `_docs/scripts/`, cron `* * * * *`, log `~/_diag/guard.log`) pilnuje `railway_monitor.php` i działa pod `flock -n -E 10` na `~/_diag/railway_monitor_guard.lock`. Kod 10 = lock zajęty przez innego guarda, wtedy `exit 0` bez wpisu. Nieudane otwarcie deskryptora 9, brak `/usr/bin/flock` albo inny kod flocka = wpis `[guard] ... BLAD blokady ...` w `guard.log` i `exit 1` (głośno, nie cichy `exit 0` jak dziś w strażniku tunelu). Monitor startuje z `9>&-`: bez tego dziedziczy deskryptor locka, trzyma go całe życie i guard nigdy nie wykryje zamarcia. Każdy nowy proces startowany z guarda dostaje `9>&-`. Dowód, że cron woła nowy kod: mtime `railway_monitor_guard.lock` rośnie co minutę. Liczbę monitorów sprawdzaj `ps -eo pid,lstart,args | grep '[r]ailway_monitor\.php'` (jeden proces = pidfile, ok. 11 linii logu doby na minutę), nie `pgrep -f` w komendzie mieszanej. Testy na kopiach z podmienionymi wzorcami (atrapa `railway_monitor_t209stub.php`, nigdy produkcyjny `pkill`) leżą w `~/_claude_files/chat/CHAT-T-209/`, raport `_reports/CHAT-T-209_flock-guard-monitora.md`.
- **Wycofanie (ADR-141 „Wyjście”, decyzja Karola po 24 h `railway_tcp OK` w monitorze):** `DATABASE_URL` := wartość `DATABASE_URL_DIRECT` w `.env`, usunięcie linii crona strażnika, `kill $(cat ~/_diag/railway_tunnel.pid)`, usunięcie wpisu `railway-tunnel CHAT-T-195` z `~/.ssh/authorized_keys` na s81. Kopie sprzed wdrożenia: `~/_claude_files/chat/backup/CHAT-T-195_20261105-140959/` i na s81 `~/_deploy_bak/authorized_keys.CHAT-T-195_20261105-140959`.

**`_docs/47_prompt_startowy.md` to instrukcja ARCHITEKTA, nie Twoja.** Nie czytaj jej jako swoich procedur i nie wpinaj tam nic dla siebie. Twoja instrukcja to ten plik.

**Task frontend/widget/panel-PS → ŚWIAT 2. Task backend/API → ŚWIAT 1.** To dwa różne rsynce w dwa różne katalogi. Zmiana widgetu/panelu PS NIE działa dopóki nie trafi do `newtmp2` (weryfikować md5 + grep markerów taska w pliku na produkcji).

**DRYF `config/tools.php` (repo ≠ prod) — pułapka deployu (CHAT-T-132, incydent 500 2026-07-14):** repozytoryjny `tools.php` rejestruje WSZYSTKIE narzędzia, w tym `ProductCombinations` (CHAT-T-129 — zacommitowane, ale CELOWO niewdrożone, czeka na kolumnę `nazwa_pl` z projektu Atrybuty). Klasy nie ma na serwerze → rsync repo `tools.php` 1:1 daje fatal „Class not found" i `/api/health` 500. Zasada: przy KAŻDYM deployu dotykającym `tools.php` NAJPIERW `diff` z wersją produkcyjną i deploy wariantu produkcyjnego z własną zmianą (dopisać tylko nowe narzędzie), albo wdrożyć CHAT-T-129 w komplecie (co dryf zlikwiduje). Smoke `/api/health` po rsync jest bramką, która to łapie — nie pomijać.

**⚠️ DEKLARACJA PLIKÓW PO DEPLOYU (Sentinel) — OBOWIĄZKOWA po KAŻDYM deployu PHP na serwer.**
Serwer divezone jest monitorowany przez Sentinel (integralność plików PHP, cron co godzinę o :07). Każdy plik PHP wgrany na monitorowane drzewo, który nie został zadeklarowany, generuje alert `PHP_FILE_CHANGED` / `NEW_PHP_FILE`, a na PROD dodatkowo SMS. Deklaracja aktualizuje baseline i alert nie powstaje.

**TWOJE ZADANIE PO KAŻDYM DEPLOYU (instancja CC):** NIE odpalasz rebaseline sam. Bramka `declared` dla drzew produkcyjnych wymaga ręcznego potwierdzenia `tak`/NIE w terminalu operatora (decyzja architektoniczna 115a) — proces bez TTY dostaje EOF i deklaracja się anuluje. Zamiast tego:
1. Zbierz PEŁNE ścieżki bezwzględne WSZYSTKICH plików PHP, które ten deploy wgrał lub zmienił (znasz je — sam je zapisywałeś).
2. Na końcu raportu z deployu wypisz gotowy blok DO WKLEJENIA przez operatora, w formacie code block, osobno per drzewo.
3. Zatrzymaj się. Deklarację odpala operator w swojej sesji i potwierdza `tak`.

**MAPOWANIE DRZEW (token = argument `declared`):**
- Aplikacja chata `/home/divezone/public_html/chat.divezone.pl/...` → token: `chat.divezone.pl`
- Moduł `divezone_chat` w sklepie `/home/divezone/public_html/newtmp2/modules/...` → token: `prod`
Jeśli deploy dotknął OBU drzew, wypisz DWA osobne bloki. Pliki z różnych drzew NIE mogą iść w jednej deklaracji (bezpiecznik cross-tree odrzuci, exit 3).

**FORMAT BLOKU DLA OPERATORA (przykład, chat):**
```
# Lista tylko-do-odczytu w /dev/shm (/tmp ma noexec)
printf '%s\n' \
  /home/divezone/public_html/chat.divezone.pl/src/Chat/SystemPrompt.php \
  /home/divezone/public_html/chat.divezone.pl/src/Chat/InnyPlik.php \
  > /dev/shm/decl_chat.txt
~/security/rebaseline.sh declared chat.divezone.pl --files /dev/shm/decl_chat.txt
# → zapyta [tak/NIE], wpisz: tak
```
Dla modułu w sklepie ten sam wzór z tokenem `prod` i osobnym plikiem `/dev/shm/decl_prod.txt`.

**KODY WYJŚCIA (do interpretacji przez operatora):** exit 0 + „Baseline zaktualizowany" → OK; exit 0 + „Anulowano. Baseline bez zmian." → operator wpisał NIE; exit 2 → zły token drzewa albo brak/pusta lista; exit 3 → plik spoza deklarowanego drzewa (bezpiecznik cross-tree).

**CZEGO NIE ROBISZ:** NIE odpalasz `declared` przez `printf 'tak' | ...` ani żaden automat podający `tak` na stdin (bramka istnieje, żeby potwierdzał człowiek). NIE deklarujesz plików, których nie wgrałeś w tym deployu. NIE dotykasz `~/security/` ani baseline bezpośrednio. Sentinel to projekt Security (osobna sesja) — Ty tylko deklarujesz własne wgrane pliki, nie zmieniasz jego kodu.

**⚠️ `composer dump-autoload -o` przepisuje pliki vendora, które TEŻ są monitorowane.** Jeśli deploy zawierał NOWĄ klasę PHP (i odpaliłeś `dump-autoload`), do bloku deklaracji Sentinela DODAJ oba pliki: `vendor/composer/autoload_classmap.php` i `vendor/composer/autoload_static.php` (obok właściwych plików deployu). Inaczej alert `PHP_FILE_CHANGED` o vendorze zostanie mimo zadeklarowania reszty. Dotyczy tylko deployów z nową klasą — sama edycja istniejącego pliku nie rusza autoloadera. Dowód: CHAT-T-151 (nowa klasa `InternationalShipping`) wygenerował alerty o obu plikach vendora.

**Hasło MySQL sklepu w `parameters.php`: klucz to `database_password`, NIE `database_pass` (CHAT-T-136).** `mysql` CLI potrafi odrzucić hasło wyciągnięte z tego pliku (znaki specjalne) — pewniejsze jest PDO na parametrach PS. Dotyczy operacji na MySQL sklepu z poziomu modułu/skryptu.

**Rejestracja hooka PS na żywym module (CHAT-T-136):** `install()` NIE wykona się ponownie na zainstalowanym module, więc nowy hook trzeba dodać `INSERT`em do `pr_hook_module` (potrzebne: `id_module` z `pr_module`, `id_hook` z `pr_hook`, `id_shop`, `position` = MAX+1). **Po rejestracji trzeba WYCZYŚCIĆ cache PS drugi raz** — PS cache'uje mapę hook→moduł i bez tego hook nie odpala mimo wpisu w bazie. Kolejność: rsync → cache → tabela/SQL → DOPIERO hook (hook odpala natychmiast po rejestracji). Rollback: `DELETE FROM pr_hook_module WHERE id_module=? AND id_hook=?`.

**DWA PANELE ADMINA (źródło realnej pomyłki):**
- **Panel recenzji rozmów = moduł PS** (`AdminDivezoneChatController`, nagłówek „Przebieg rozmowy", endpoint `/api/conversations/{sid}`). **TEN używa Karol.**
- Standalone `/admin` (`chat.divezone.pl/admin`, `admin-conversation.js`, `/api/admin/conversations/:id`) jest **WYGASZANY (ADR-070)** — panel PS to jedyny docelowy front administracyjny. NIE kierować tam nowych funkcji recenzji.

**CACHE po wdrożeniu do modułu (newtmp2):** po rsync ZAWSZE (1) skasować `var/cache/prod` w PrestaShop, (2) wyczyścić LSCache (LiteSpeed). Front trzyma bundle w cache przeglądarki (`?v=md5_8` pomaga, ale przy testach twardy refresh / incognito).
- **LSCache = `https://divezone.pl/purge_litespeed.php` (ADR-111), klucz WYŁĄCZNIE w nagłówku `X-Purge-Key` (CHAT-T-205, od 2026-12-12).** `k` w adresie w każdej postaci daje 403, bo adres trafia do logu dostępowego. Klucz z `.env` (`PURGE_KEY`), składany wbudowanymi `read` i `printf`, do curl przez stdin, nigdy w argv ani na wyjściu. Uruchamiasz z korzenia repo, parametry purge podajesz w pierwszym argumencie `printf` (`product=ID`, `category=ID`, `tag=…`, `home=1`, `all=1`):
  ```
  read -r K < <(/usr/bin/grep '^PURGE_KEY=' .env | cut -d= -f2-)
  printf 'url = "https://divezone.pl/purge_litespeed.php?%s&cb=%s"\nheader = "X-Purge-Key: %s"\n' "product=123" "$(date +%s)$RANDOM" "$K" \
    | curl -s -K - -w '\nHTTP=%{http_code}\n'; unset K
  ```
  Oczekiwane: `HTTP=200` i `OK: purge N tag(ów).` Pliku `_ops/newtmp2_root/purge_litespeed.php` nie czytasz w całości i nie robisz jego `git diff`: kopia robocza ma prawdziwy klucz, w repo jest placeholder.

**PHP na serwerze:** domyślny CLI po SSH = PHP 8.3. Do `php -l` / PHP 8.4 używać `ea-php84` (stara ścieżka `/usr/local/php84/bin/php` NIE działa).

**REGUŁA BRZYTWY OKHAMA:** po każdym deployu widgetu/modułu NAJPIERW najprostsza hipoteza = cache (przeglądarka + sklep), zanim diagnozować kod/API. Nie rozbierać na części tego, co już zweryfikowane jako poprawne.

**⚠️ REGUŁA: NAZWA POLA NIE JEST JEGO ZNACZENIEM — `_docs/44_slownik_pol_i_metryk.md` CZYTAJ PRZED DIAGNOZĄ.** Inwentarz pól obu baz, kontraktów `tool_result`, skal metryk i rozjazdów kod↔ADR (CHAT-T-147). **Zaczynaj od sekcji „PUŁAPKI — ŚCIĄGA"** (koniec pliku): skondensowana lista pól, których nazwa kłamie. Zweryfikowane pułapki m.in.: `visibility` (ignoruje ją Luigi's Box — wyszukiwarka sklepu), `pr_orders.valid` (flaga księgowa, nie zapłata — ta jest w `current_state`→`pr_order_state.paid`), `total_paid_real` (2× zawyżone dla Tpay), `pr_stock_available.quantity` (zaślepki, źródło prawdy = Subiekt), `similarity` w `search_products` (to `rrf_score`, NIE cosine — sufit **ZMIERZONY na produkcji: 0,1230**; liczba 0,065 to wyliczenie teoretyczne, było zaniżone, bo pomijało boosty. Cytuj pomiar, nie wyliczenie), `divechat_knowledge` (MARTWA — bot czyta `encyclopedia_chunks`). **Dwa pytania przed każdym wnioskiem o polu: co realnie zawiera i KTO to czyta.** Drugie jest ważniejsze — pole może mieć poprawną treść i być martwe. Nową pułapkę dopisuj do tej sekcji: jedna linijka, z dowodem.

**GIT NA SMB (repo leży na sieciowym share `/Volumes/karol`):** operacje gita bywają wolne, a `git add` sporadycznie pada na `fatal: unable to write new index file` (błąd przejściowy — ponowienie zawsze pomaga, nic nie ginie; przyczyna niezdiagnozowana, sam zapis i rename działają w izolacji 20/20 i 30/30). Usprawnienie zmierzone 2026-07-15: `git config core.untrackedCache true` + `git config core.preloadIndex true` → `git status` z 0,98 s na ~0,07 s (13x). Ustawienia są lokalne dla klonu (`.git/config`, niewersjonowane) — po świeżym klonie trzeba włączyć ponownie. Gdy błąd zapisu wróci: po prostu ponowić.

## Status projektu (2026-02-20)

### Ukończone
- [x] Architektura: ADR-001 do ADR-018 w _docs/10_decyzje_projektowe.md
- [x] ~~Baza Q&A: 37 wpisów z embeddingami (divechat_knowledge)~~ — **NIEAKTUALNE. `divechat_knowledge` jest MARTWA** (37 wpisów, najnowszy 2026-02-19, zero odczytów w `standalone/src`, zweryfikowane 2026-07-16). Bazą wiedzy eksperta jest **`encyclopedia_chunks`** (530 chunków, 106 haseł, vector 3072), czytana przez `get_expert_knowledge` (`ExpertKnowledge.php:105`). Wpis do `divechat_knowledge` = praca w błoto. Rozjazd R-2 w `_docs/44`.
- [x] Embeddingi produktów: 2670 aktywnych produktów (divechat_product_embeddings)
- [x] Model embeddingów: text-embedding-3-large, dimensions=1536 (ADR-012)
- [x] Mapa 79 marek aktywnych w sklepie (_docs/11_mapa_marek.md)
- [x] TASK-006a: Standalone skeleton (routing, auth, DB connections) ✅
- [x] TASK-006b: AI Providers, Tools, ChatService (20 plików) ✅
- [x] Testy: Claude Sonnet 4 + GPT-5.2, tool loop z pgvector działa

### W toku
- [x] **Migracja bazy z Aiven → Railway** (ADR-019) — ZAKOŃCZONA. PROD czatu łączy się z Railway (zweryfikowane 2026-06-07: realny Config::load → DATABASE_URL = switchback.proxy.rlwy.net:14368/railway, dzisiejsze rozmowy w tej bazie). **Aiven = MARTWY, NIE używać** (zakomentowany w .env jako "STARE"). Wszystkie migracje SQL i połączenia → Railway.
- [ ] **Review kodu TASK-006b** (ChatService, Providers, Tools, SystemPrompt)
- [ ] TASK-006c: Cienki moduł PrestaShop (~100 linii PHP 7.2)

### Następne
- [ ] Widget JS (frontend instance)
- [ ] Panel admina (chat.divezone.pl/admin)
- [ ] Migracja bazy wiedzy do hierarchii 4-poziomowej (ADR-018)
- [ ] Testy modeli AI (_docs/12_plan_testow_modeli.md)

## Infrastruktura

### PostgreSQL (Railway, pgvector) — NOWE od 2026-02-20
```
Host: switchback.proxy.rlwy.net
Port: 14368
Database: railway
User: postgres
SSL: nie wymagane (TCP proxy)
pgvector: 0.8.1 | PG: 18.2
Connection string: postgresql://postgres:<RAILWAY_PASSWORD_REDACTED>@switchback.proxy.rlwy.net:14368/railway
```
**Status:** AKTYWNA i UŻYWANA NA PROD (zweryfikowane 2026-06-07). To JEDYNA baza PG czatu — wszystkie migracje i połączenia tutaj.
**Aiven:** MARTWY, porzucony (IP 159.223.235.232 blacklista AbuseIPDB). W .env zakomentowany jako "STARE, nie używać". NIE uruchamiać na nim migracji.

### Standalone API (chat.divezone.pl, PHP 8.4)
```
Docroot: /home/divezone/public_html/chat.divezone.pl/public/
PHP: ea-php84
Composer: 2.8.12
```

### PrestaShop (VPS divezone.pl)
```
PHP: 7.2 (domyślne CLI), ea-php84 dla subdomeny chat
MySQL prefix: pr_
DB: divezone_2025
```

### Dysk SMB (folder projektu) — pułapka git
Folder projektu leży na dysku sieciowym SMB (`/Volumes/karol/...`, alternatywnie
`/Users/karol/...` po remoncie). `git commit`/`git add` bywa przerywany błędem
`fatal: unable to write new index file` MIMO wolnego miejsca, wolnych inode
i braku `.git/index.lock` — git pisze tymczasowy plik indeksu na SMB, a ten
zawodzi przy zapisie.
**Obejście (sprawdzone 2026-07-25):** prefiksuj polecenia gita `TMPDIR=/tmp`, np.
`TMPDIR=/tmp git commit -m "..."`. Kieruje plik tymczasowy indeksu na dysk lokalny.
**Gdy TMPDIR nie wystarcza (2026-07-26):** trzymaj CAŁY indeks na dysku lokalnym na czas
operacji: `cp .git/index /tmp/idx && GIT_INDEX_FILE=/tmp/idx TMPDIR=/tmp git add ... && GIT_INDEX_FILE=/tmp/idx git commit -m "..." && cp /tmp/idx .git/index`, potem `git push`.
Git w ogóle nie dotyka indeksu na SMB podczas add/commit.

**⚠️ ŚMIERTELNA PUŁAPKA TEGO OBEJŚCIA — indeks trzeba ZASIAĆ (2026-07-27, CHAT-T-177).**
`GIT_INDEX_FILE` wskazujący na plik, którego NIE MA (np. `/tmp/gitidx_$$`), tworzy indeks
**PUSTY**. `git add` dokłada do niego tylko Twoje pliki, a `git commit` zapisuje drzewo
złożone **wyłącznie z nich** — czyli kasuje z repozytorium wszystko, czego nie dodałeś.
Pliki na dysku zostają nietknięte, więc `ls` niczego nie pokazuje; dopiero
`git ls-tree -r HEAD --name-only | wc -l` ujawnia drzewo z 1 plikiem zamiast 786.
Zdarzyło się DWA razy w ciągu godziny (`98fe358` i `01e212e`, dwie różne instancje CC),
za każdym razem przy commicie dokumentacji.
**Zawsze zasiej indeks przed `git add`:**
```
export TMPDIR=/tmp GIT_INDEX_FILE=/tmp/gitidx_$$
git read-tree HEAD          # ← BEZ TEGO COMMIT KASUJE REPO
git add <tylko swoje ścieżki>
git commit -m "..."
rm -f "$GIT_INDEX_FILE"
```
Wariant `cp .git/index /tmp/idx` jest bezpieczny z natury (kopiuje pełny indeks) — psuje
się dopiero skrót „użyję GIT_INDEX_FILE ze świeżą nazwą". **Bramka po każdym commicie:**
`git ls-tree -r HEAD --name-only | wc -l` musi być rzędu setek, nie jedności.
**Naprawa, gdy już się stało** (forward-only, bez rewrite — historia bywa już wypchnięta):
`git read-tree <ostatni_dobry_commit>` → `git add` pliki z zepsutych commitów → `git commit`.

Najpierw jednak sprawdź prostsze przyczyny (Ockham): `df -h` (miejsce),
`ls .git/index.lock` (lock po ubitym procesie CC). Dopiero gdy to czyste — TMPDIR.

## Struktura projektu
```
Chat_dla_klientow_2026/
├── _docs/                    # Dokumentacja (czytaj PRZED pracą)
├── _instances/               # Instancje Claude Code (taski, handoff)
│   ├── backend/              # PHP standalone
│   ├── embeddings/           # Python pipeline
│   ├── frontend/             # JS widget
│   └── integration/          # Testy
├── standalone/               # ← GŁÓWNY KOD BACKEND (PHP 8.4)
│   ├── public/index.php      # Front controller
│   ├── src/                  # PSR-4: DiveChat\
│   │   ├── AI/               # Providers (Claude, OpenAI)
│   │   ├── Chat/             # ChatService, SystemPrompt, ConversationStore
│   │   ├── Tools/            # 5 narzędzi (ProductSearch, ExpertKnowledge, ...)
│   │   ├── Enum/             # AIModel, SearchStrategy
│   │   ├── Auth/             # HmacVerifier
│   │   ├── Controller/       # Health, Chat
│   │   ├── Database/         # PostgresConnection, MysqlConnection
│   │   └── Http/             # Request, Response
│   ├── config/               # routes.php, tools.php
│   └── composer.json
├── modules/divezone_chat/    # Cienki moduł PS (TASK-006c, do zrobienia)
├── embeddings/               # Pipeline Python
└── sql/                      # Migracje PostgreSQL
```

## Dokumentacja (_docs/)
- **`46_instrukcja_architekta.md` — instrukcja ARCHITEKTA** (sesja czatu z Karolem), nie CC.
  Ten plik, `CLAUDE.md`, jest odpowiednikiem dla CC. **CC nie musi go czytać**, ale musi
  wiedzieć, że istnieje: zawiera mapę „zadanie → dokument", **katalog gotowych narzędzi
  diagnostycznych** (`_diag_local/chat_verification/`: `sql.py`, `check_deploy.py`,
  `list_open_problems.py`, `show_conversation.py`) i pułapki narzędziowe.
  **Zanim napiszesz jednorazową sondę — sprawdź, czy narzędzie już tam jest.**
- **`44_slownik_pol_i_metryk.md` — INWENTARZ PÓL I METRYK. CZYTAJ PRZED KAŻDĄ DIAGNOZĄ.**
  Stan faktyczny kodu i obu baz (nie stan projektowany w ADR): pola PG, pola MySQL PS,
  kontrakty `tool_result` (12 narzędzi), skale metryk (`rrf_score` vs cosine), przepływ
  end-to-end, rozjazdy kod↔ADR (R-1..R-7), „NIE USTALONO". **Sekcja „PUŁAPKI — ŚCIĄGA"
  na końcu = pola, których nazwa kłamie.** Każde twierdzenie ma źródło (plik+linia /
  tabela+kolumna / wynik zapytania). Gdy dokument poniżej mówi co innego niż `44` —
  **obowiązuje `44`** (opisuje kod, tamte bywają projektowe).
- `00_architektura_projektu.md` — architektura systemu (**nie zawiera RRF ani `knowledge_gap`** — patrz `44`)
- `02_schemat_bazy.md` — tabele PostgreSQL. **UWAGA: nieaktualny** (wersja 1.2, 2026-02-20).
  Opisuje 3 tabele, realnie jest 30 `divechat_*`; twierdzi „Gemini embedding-001", realnie
  **OpenAI text-embedding-3-large**; opisuje `divechat_knowledge` jako bazę wiedzy — **martwa**.
  Rozjazdy R-1, R-2, R-7 w `44`. Realny schemat: `44` sekcja 2.
- `04_qa_baza_wiedzy.md` — baza Q&A (37 wpisów). **UWAGA: opisuje MARTWĄ `divechat_knowledge`.**
  Żywa baza wiedzy = `encyclopedia_chunks` (`get_expert_knowledge`). Rozjazd R-2.
- `08_testy_i_ewaluacja.md` — pytania testowe, metryki
- `10_decyzje_projektowe.md` — ADR-001 do **ADR-125** (stan 2026-07-16; przed nowym ADR sprawdź `grep '^### ADR-' | tail`)
- `11_mapa_marek-reviewed.md` — **mapa marek po korekcie Karola. TEJ używaj** (encyklopedia, czat AI)
- `11_mapa_marek.md` — wersja pierwotna, 79 marek. **Zastąpiona przez `-reviewed`**
- `11_workflow_i_organizacja.md` — workflow, instancje
- `12_plan_testow_modeli.md` — plan testów Claude/OpenAI
- `13_wymagania_panel_admina.md` — wymagania panelu admina
- `14_architektura_bazy_wiedzy.md` — hierarchia 4-poziomowa
- `42_weryfikacja_czatow_procedura.md` — **jak weryfikowac czaty do naprawy**
  (dane w Railway PG `divechat_conversation_review`, narzedzia w
  `_diag_local/chat_verification/`, backlog w Trello "Projekty 2026"). Czytaj to
  ZAWSZE przy zadaniu "przejrzyj/zweryfikuj czaty do naprawy".
- `CONVENTIONS.md` — konwencje kodu

## Konwencje
- Standalone PHP 8.4: typed properties, enums, match, readonly, PSR-4, namespace DiveChat\
- Moduł PS PHP 7.2: BRAK typed properties/enums/match, PSR-12, prefix DiveChat
- Python: PEP 8, type hints
- SQL: PostgreSQL prefix divechat_, MySQL prefix pr_
- Komentarze: po polsku. Zmienne/funkcje: po angielsku
- **Numeracja ADR (profilaktyka kolizji):** przed utworzeniem nowego ADR ZAWSZE sprawdź ostatni użyty numer w `_docs/10_decyzje_projektowe.md` (np. `grep '^### ADR-' _docs/10_decyzje_projektowe.md | tail`) i nadaj kolejny wolny. Plik jest współdzielony przez równoległe linie prac (czat CHAT-T-*, encyklopedia TASK-ENC-*) — dwa zadania pisane w zbliżonym czasie mogą sięgnąć po ten sam numer. Kolizja zdarzyła się raz (dwa ADR-091: TASK-ENC-014 wyporność + CHAT-T-085 nudge → renumerowane na ADR-092). Jeśli numer już zajęty: weź następny wolny i dopisz w nagłówku adnotację o renumeracji (commit/kod mogą wskazywać stary numer).
- **Git przy równoległych instancjach CC (ADR-103 dec. P44c):** gdy w jednym repo pracuje kilka instancji CC naraz, NIE wchodź w KROK-git (add/commit/push) jednocześnie z inną instancją — to powoduje wyścig o `index.lock` i mieszanie cudzych zastage'owanych plików pod swoim commitem (zdarzyło się 2026-06-29: CHAT-T-088f vs CHAT-T-109). Zasada: przed `git add` sprawdź `git status` pod kątem cudzych zmian w indeksie; jeśli widzisz pliki spoza swojego taska — NIE commituj ich, zrób soft-reset do czystego indeksu i `git add` wyłącznie własnych ścieżek. Jeśli inna instancja właśnie pushuje, poczekaj z własnym push do zwolnienia. NIGDY nie przepisuj opublikowanej historii (rebase/force-push) w repo z aktywnymi równoległymi pushami — ryzyko utraty cudzej pracy przewyższa zysk z czystej atrybucji.
