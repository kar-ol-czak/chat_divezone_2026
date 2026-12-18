═══ CHAT-T-208 · BACKEND · DONE ═══
raport: _reports/CHAT-T-208_rekonesans-diag.md

# CHAT-T-208 Rekonesans read-only `~/_diag` przed przenosinami

Karta Chat - 172 część 1, decyzja Karola 260c. Rekonesans WYŁĄCZNIE do odczytu. Na serwerze nic nie utworzono, nie zmieniono, nie przeniesiono, nie zatrzymano. Jedyne zapisy to ten raport i wpis w `_docs/21_STATUS_PROJEKTU.md`.

## 1. HEAD i zakres pomiaru

- HEAD lokalny: `8513446` (`git fetch -q`, `git rev-list HEAD..origin/main --count` = 0).
- Okno pomiaru serwera: 2026-12-18 od 19:02:43 do ok. 19:10 CET (zegar serwera `date`, strefa CET). Zlecenie podaje „17:20 CEST”, w grudniu serwer działa w CET. Liczby ze zlecenia (991 pozycji, 558 MB, tunel 1 doba 16 h, 4 procesy PHP) zgadzają się z moim pomiarem przesuniętym o ok. 1 h 45 min.
- Serwer `divezonededyk.smarthost.pl`, konto `divezone`, każde polecenie osobnym `ssh`.
- Drzewo robocze: cudze `M` (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`) i pliki `??`. Nietknięte.
- Numery linii w tym raporcie dotyczą commita `8513446`. Gdzie się da, podaję cytat.

## 2. Inwentarz (KROK 0 i KROK 1)

### 2.1 Ścieżki `_diag` w 4 skryptach (commit `8513446`)

| skrypt | trafienia `_diag` |
|---|---|
| `railway_tunnel_guard.sh` | komentarz z linią crona (l. 22), `DIAG=/home/divezone/_diag` (l. 42). Pochodne: `PIDFILE`, `STATEFILE`, `LOCKFILE`, `SSH_OUT`, `ALERT_STATE` (domyślna), `GUARD_LOG` oraz porównanie w trybie testu `"$DIAG/railway_tunnel_alert.state"` |
| `railway_monitor_guard.sh` | komentarz z linią crona (l. 9), `DIAG=/home/divezone/_diag` (l. 11). Pochodne: `SCRIPT`, `PIDFILE`, `OUT` (`monitor_nohup.out`), glob logów `"$DIAG"/railway_monitor_*.log` |
| `railway_monitor.php` | `$DIAG = '/home/divezone/_diag';` (l. 75) i `require $DIAG . '/railway_summary_mail.php';` (l. 77). Reszta to komentarze (l. 24, 43, 167, 205, 502, 812) i użycia `$DIAG` |
| `railway_summary_mail.php` | docblock dedupu (l. 26), `$diagDir = $argv[3] ?? '/home/divezone/_diag';` (dry-run, l. 685), `railway_summary_send('/home/divezone/_diag', $waw, $to, true);` (wejście crona, l. 698) |

Wniosek: ścieżka jest zaszyta w **czterech** miejscach wykonywalnych (dwa skrypty `.sh`, `$DIAG` monitora, dwie stałe w pliku maila). Zmiana samej linii crona nie wystarczy.

### 2.2 Zgodność repo z serwerem (KROK 1 pkt 4)

| plik | md5 repo (HEAD i drzewo) | md5 serwer | tryb HEAD | tryb drzewa | tryb serwer |
|---|---|---|---|---|---|
| `railway_tunnel_guard.sh` | `51ba5429…` | `51ba5429…` zgodny | 755 | 755 | 755 |
| `railway_monitor_guard.sh` | `412a8c51…` | `412a8c51…` zgodny | 755 | **644** | 755 |
| `railway_monitor.php` | `d6379ed4…` | `d6379ed4…` zgodny | 644 | 644 | 644 |
| `railway_summary_mail.php` | `df76ec6c…` | `df76ec6c…` zgodny | 644 | 644 | 644 |

POTWIERDZONE: `md5 -r` lokalnie, `md5sum` i `stat -c %a` na serwerze. `git diff --summary` pokazuje `mode change 100755 => 100644 _docs/scripts/railway_monitor_guard.sh`. Ostatni commit tego pliku `7542663` (2026-09-14) ustawił 755 zgodnie z produkcją. Cudzy brud cofa bit wykonywalności. Treść bez zmian. Nie poprawiałem. Ryzyko: wdrożenie tego pliku z drzewa roboczego przez `rsync -a` dałoby 644 na serwerze, a cron woła guard bezpośrednio, więc `Permission denied` i monitor bez strażnika.

### 2.3 Klasyfikacja 991 pozycji `~/_diag`

Pomiar: `find . -mindepth 1 -printf` (993 wpisy = 991 na najwyższym poziomie plus 2 pliki w `t134/`), `du -sb .` = 582 178 936 B (558 MB).

| klasa | pozycji | bajtów |
|---|---|---|
| (a) komponenty uruchamiane z crona | 4 | 124 477 |
| (b) pliki stanu i logi komponentów | 972 | 581 485 059 |
| (c) resztki zadań bez żywego czytelnika | 15 (plus 2 pliki w `t134/`) | 499 117 (plus 5 179 w `t134/`) |

Reszta do `du` to rozmiary katalogów.

**Klasa (a)**: `railway_tunnel_guard.sh` (cron co minutę), `railway_monitor_guard.sh` (cron co minutę), `railway_monitor.php` (uruchamiany przez guard, `nohup "$PHP" "$SCRIPT"`), `railway_summary_mail.php` (cron 07:05 oraz `require` w monitorze).

**Klasa (b)**, per wzorzec. Kto pisze i kto czyta ustalone z kodu skryptów z KROKU 0.

| wzorzec | plików | bajtów | najstarszy | najnowszy | pisze | czyta |
|---|---|---|---|---|---|---|
| `railway_monitor_YYYYMMDD.log` | 174 | 579 145 981 | `20260628` | `20261218` | monitor, `wlog()` → `file_put_contents(logPath(...), $line, FILE_APPEND)` | guard monitora (mtime najnowszego: `ls -1t "$DIAG"/railway_monitor_*.log`), mail (log doby D-1, `railway_summary_build`) |
| `incident_YYYYMMDD_HHMMSS.txt` | 209 | 1 961 706 | `20260702_201730` | `20261218_091735` | monitor (nagłówek `file_put_contents`) i proces w tle `nohup bash -c` pod `flock` (`captureNetworkDiag`) | mail (`glob($diagDir . '/incident_' . $date . '_*.txt')` dla D i D-1), monitor (`parseIncidentForTicket`, kolejka maili smarthosta) |
| `incident_*.txt.lock` | 209 | 0 | jw. | jw. | proces w tle (`9>` plik `.lock`) | tylko `flock`, treści nikt nie czyta |
| `mtr_baseline_YYYYMMDD.txt` | 100 | 241 872 | `20260909` | `20261217` | proces w tle `captureMtrBaseline` (18:30 UTC) | monitor (`mtrBaselineHasData`, nadrabianie po restarcie) |
| `mtr_baseline_*.txt.lock` | 100 | 0 | jw. | jw. | proces w tle | tylko `flock` |
| `mail_sent_YYYYMMDD.flag` | 105 | 4 410 | `20260904` | `20261217` | `railway_summary_send` (monitor 07:00 i cron 07:05) | ta sama funkcja (`file_exists($flag)`) |
| `smarthost_mail_YYYYMMDD.count` | 32 | 32 | `20260910` | `20261218` | monitor `smarthostReserve/Release` | jw. |
| `smarthost_sent_YYYYMMDD.list` | 32 | 1 421 | `20260910` | `20261218` | jw. | jw. |
| `smarthost_pending.json` | 1 | 2 (`[]`) | | 2026-12-18 09:27 | monitor `smarthostSavePending` | monitor przy starcie `smarthostLoadPending`. **Zawiera ścieżki bezwzględne plików incydentów** |
| `railway_monitor.pid` | 1 | 7 | | 12:08 | guard monitora | guard monitora (`kill -0`) |
| `monitor_nohup.out` | 1 | 33 965 | | mtime 2026-09-14 | stdout i stderr monitora (fd 1 i 2 wszystkich 4 procesów) | nikt w kodzie |
| `guard.log` | 1 | 73 859 | | 12:08 | przekierowanie z crona | nikt w kodzie |
| `cron_fallback.log` | 1 | 11 256 | | 07:05 | przekierowanie z crona 07:05 | nikt w kodzie |
| `railway_tunnel.pid` | 1 | 8 | | 2026-12-17 00:30 | strażnik tunelu `start_tunnel` | strażnik `tunnel_pid` |
| `railway_tunnel.state` | 1 | 14 | | 2026-12-17 00:30 | strażnik | strażnik (`CEL`, `CEL_RETRY_S`) |
| `railway_tunnel_alert.state` | 1 | 19 | | 2026-12-18 00:00 | strażnik `alert_save` | strażnik `alert_load` |
| `railway_tunnel_guard.lock` | 1 | 0 | | 19:02 | strażnik `exec 9>` | tylko `flock` |
| `railway_tunnel_guard.log` | 1 | 9 696 | | 2026-12-17 00:30 | przekierowanie z crona | strażnik (`tail -10 "$GUARD_LOG"` w treści alertu) |
| `railway_tunnel_ssh.out` | 1 | 811 | | 2026-12-17 00:30 | strażnik (`--- start`) i stderr ssh (fd 2 PID 1826869) | strażnik (`tail -1` w logu i alercie) |
| `mtr_retry_YYYYMMDD.done` | 0 | 0 | | | monitor (tylko przy ponowieniu baseline) | monitor |

Rozkład logów monitora w czasie (`du -cb`): czerwiec i lipiec 105,9 MB, sierpień i wrzesień 199,9 MB, październik do grudnia 273,4 MB. Największe: `20261217` 12,7 MB, `20261218` 10,3 MB do 19:02. Rotacji nie ma.

**Klasa (c)**:

| pozycja | bajtów | tryb | przypisanie |
|---|---|---|---|
| `railway_monitor.php.bak_*` (6 plików, w tym `bak_pre_CHAT-T-119_20260701_133603`) | 200 452 | 644 | czat, stare wersje |
| `railway_monitor_guard.sh.bak_20260914` | 2 453 | 755 | czat |
| `railway_summary_mail.php.bak_*` (2) | 25 263 | 644 | czat |
| `crontab.bak_20260629_215846` | 4 866 | 600 | czat (kopia crona z czerwca, zawiera cały crontab konta) |
| `error_log` | 2 106 | 644 | ostrzeżenia startowe PHP z uruchomień z cwd `_diag` (od 2026-06-28 do 2026-11-05) |
| `t134/` (`t134_measure_http.php`, `t134_measure_pdo.php`) | 5 179 | 775/644 | czat, CHAT-T-134 |
| `keyhits_20261119.txt` | 255 784 | **664** | nieprzypisane (patrz 7) |
| `dbq_h52.php`, `dump_rollback_h52.php` | 4 097 | 644 | nieprzypisane, inny projekt (patrz 7) |

### 2.4 Tryby wrażliwe (KROK 1 pkt 3)

Tylko `ls -l` i `stat`. Treści `incident_*`, `keyhits_*` i `.bak*` nie czytałem.
- `~` = `drwx--x--x`, `~/_diag` = `drwxrwxr-x` (inni mogą listować i czytać).
- `incident_*.txt`: 207 × 644, 2 × 664. `railway_monitor_*.log`: 169 × 644, 5 × 664.
- `keyhits_20261119.txt` = 664 (grupa może pisać, inni czytać).
- `crontab.bak_20260629_215846` = 600 (jedyny zawężony).
- Wniosek WYWNIOSKOWANE: czy inny użytkownik serwera faktycznie widzi `/home/divezone` zależy od izolacji CloudLinux (CageFS). Tego nie sprawdzałem. Przy przenosinach nie ma powodu powielać 664 i 775.

## 3. Odpowiedzi KROK 2 i KROK 3

### 3.1 Cron (KROK 2 pkt 1)

POTWIERDZONE (`crontab -l | grep -n _diag`, 150 linii w crontabie):
```
79:  5 7 * * * /opt/cpanel/ea-php84/root/usr/bin/php /home/divezone/_diag/railway_summary_mail.php >> /home/divezone/_diag/cron_fallback.log 2>&1
82:  * * * * * /home/divezone/_diag/railway_monitor_guard.sh >> /home/divezone/_diag/guard.log 2>&1
144: * * * * * /home/divezone/_diag/railway_tunnel_guard.sh >> /home/divezone/_diag/railway_tunnel_guard.log 2>&1
```
Każdą poprzedza `SHELL="/bin/bash"`. Nad 144 jest komentarz `# CHAT-T-195 (ADR-141) straznik tunelu smarthost -> s81 -> Railway`. Nad 79 i 82 komentarza brak.

Wszystkie 3 linie zapisują stdout i stderr do `_diag/*.log` przez `>>`.

Drugi crontab: `/var/spool/cron` niedostępny dla konta (`Permission denied`), więc crontab roota NIESPRAWDZONY. W czytelnych plikach `/etc/cron.d/*` i `/etc/crontab` brak `_diag` i `divezone` (grep, rc=2 przez pliki nieczytelne). `id` = `uid=1016(divezone)`.

Gdy katalog docelowy przekierowania nie istnieje, POTWIERDZONE sondą na serwerze (bez zapisu, cel nie istniał przed i po):
```
/bin/bash -c "echo URUCHOMIONO >> /nonexistent_t208/x.log 2>&1; echo rc=$?"
→ /bin/bash: /nonexistent_t208/x.log: No such file or directory
→ rc=1   (napis URUCHOMIONO nie pojawił się)
```
Bash 4.4.20 **nie uruchamia polecenia**, gdy przekierowanie zawodzi. Strażnik w ogóle by nie wystartował, a komunikat błędu idzie do poczty crona (`MAILTO`) co minutę. Tunel zostaje bez strażnika.

### 3.2 Strażnik tunelu (KROK 2 pkt 2)

Jak znajduje „swój” ssh. POTWIERDZONE z kodu, **wyłącznie przez plik pid**, bez `pgrep`:
```
# PID tunelu: z pidfile, sprawdzony po /proc/<pid>/cmdline (nie pgrep: _docs/44, self-match).
tunnel_pid() {
    p=$(cat "$PIDFILE" 2>/dev/null)
    if [ -n "$p" ] && { tr '\0' ' ' < "/proc/$p/cmdline"; } 2>/dev/null | grep -q -- "$KEY"; then
```
Skan `/proc` po kluczu (`all_tunnel_pids`) służy tylko w `stop_tunnel` do zabicia wszystkich ssh z kluczem tunelu.

Co da zmiana ścieżki `PIDFILE` przy żywym tunelu (PID 1826869, start 2026-12-17 00:30:41, `ss` pokazuje `127.0.0.1:14368` z `pid=1826869`). POTWIERDZONE z kodu:
```
if [ -z "$pid" ]; then
    restart "proces ssh martwy (brak pid albo cudzy pid w pidfile)"
```
a `restart` woła najpierw `stop_tunnel` (TERM do wszystkich ssh z kluczem, `sleep 2`, potem KILL), potem `start_tunnel`. Pusty nowy `PIDFILE` **zabija żywy tunel** i stawia nowy. **Drugiego tunelu nie będzie**: stary jest zabijany przed startem nowego, a `-o ExitOnForwardFailure=yes` i tak zakończyłby drugi ssh przy zajętym porcie. Skutek: przerwa w dostępie czatu do bazy rzędu kilku sekund (2 s `sleep` plus start ssh, w logu restarty „OK po 1s”). WYWNIOSKOWANE: zapytania czatu w tym oknie dostaną błąd połączenia. Uniknięcie: nowy `PIDFILE` musi zawierać `1826869` ZANIM cron przełączy się na nowy skrypt (kopia `cp`, nie `mv`, bo stary strażnik działa do chwili przełączenia).

`STATEFILE` brakujący: `state=${state:-NONE}`, przy sondzie OK tylko wpis „sonda OK … (poprzedni stan NONE)” i zapis stanu. Nieszkodliwe (z kodu).

`flock` na `railway_tunnel_guard.lock`. POTWIERDZONE z kodu:
```
exec 9>"$LOCKFILE"
if ! "$FLOCK" -n 9; then
    exit 0
fi
```
Blokada należy do i-węzła pliku. Nowa ścieżka to nowy plik i nowa blokada, więc w minucie przejścia stary i nowy strażnik się nie wykluczają. Groźne tylko wtedy, gdy stary jest akurat w restarcie (do ok. 25 s). ssh nie trzyma blokady: `9>&-` w `start_tunnel`, POTWIERDZONE `ls -l /proc/1826869/fd` (fd 0, 1 = `/dev/null`, 2 = `railway_tunnel_ssh.out`, 3 do 5 = gniazda, pliku `.lock` brak).

Brak katalogu dla `LOCKFILE`. POTWIERDZONE sondą:
```
/bin/bash -c "exec 9>/nonexistent_t208/x.lock; echo po_exec rc=$?; /usr/bin/flock -n 9; echo flock rc=$?"
→ po_exec rc=1, flock: 9: Bad file descriptor, flock rc=65
```
Skrypt trafia w `exit 0` i kończy się po cichu co minutę. Tunel bez strażnika, bez alertu (alert jest w tym samym skrypcie).

Deskryptor `railway_tunnel_ssh.out`. Żywy ssh pisze stderr do i-węzła starego pliku. `~/_diag`, `~/public_html`, `~/logs` i `~/_claude_files` są na jednym systemie plików (`stat -c %d` = 2051 dla wszystkich, `df -P` = `/dev/sda3` na `/`). `mv` to rename i ssh pisze dalej do przeniesionego pliku. Po `cp` i `rm` pisałby do usuniętego i-węzła (WYWNIOSKOWANE z semantyki POSIX, nie testowane).

### 3.3 Strażnik monitora i `railway_monitor.php` (KROK 2 pkt 3)

Rozpoznanie procesu. POTWIERDZONE z kodu, przez pid **albo** `pgrep`:
```
if [ "$proc_alive" -eq 0 ] && pgrep -f "railway_monitor\.php" >/dev/null 2>&1; then
```
Wzorzec nie zawiera katalogu, więc pasuje do monitora uruchomionego z dowolnej ścieżki. `pkill -9 -f "railway_monitor\.php"` zabija wszystkie. Locka guard monitora **nie ma**.

**Stan na 19:03 (POTWIERDZONE, `ps` i `guard.log`): działają 4 monitory** (PID 462012, 462303, 462329, 462344, start 12:08:11 i 12:08:12). Pidfile zna tylko 462344. `guard.log` ma 5 wpisów restartu w 3 sekundy (12:08:10 do 12:08:12) oraz serie po 4 wpisy o 2026-12-17 00:33 i 2026-12-18 11:53. W logu doby 4 linie `# START` z 12:08. Brak `flock` w guardzie pozwala kilku równoległym przebiegom crona wskrzesić kilka monitorów. Skutki poboczne, POTWIERDZONE w `~/error_log`: 2026-12-18 06:00:02 UTC trzy wpisy `digest mail status=sent` i jeden `skip:flag-exists`. Dedup flagą (`file_exists` przed wysyłką, zapis po) nie jest atomowy. WYWNIOSKOWANE: Karol dostał dziś 3 digesty (doręczenia nie sprawdzałem). W pozostałych 94 dobach z `status=sent` był jeden wpis na dobę. To znalezisko poboczne, poza zakresem (sekcja 4 i 7).

Deskryptor logu. POTWIERDZONE `ls -l /proc/<pid>/fd` dla 4 monitorów: fd 0 `/dev/null`, fd 1 i 2 `monitor_nohup.out`, fd 3 `railway_monitor.php`, u jednego fd 4 gniazdo. **Monitor nie trzyma otwartego logu doby.** Każdy zapis to osobne `file_put_contents(..., FILE_APPEND)` po ścieżce. Skutek (WYWNIOSKOWANE z kodu): po `mv` bieżącego logu następny zapis **tworzy nowy plik pod starą ścieżką** (`$DIAG` jest w pamięci procesu). Log doby rozpada się na dwa pliki, a raport dobowy czyta jeden plik z `diagDir`, więc pokrycie doby spada (bramka 95% w `RAILWAY_SUMMARY_COVERAGE_MIN_PCT`). `monitor_nohup.out` po `mv` dalej dostaje zapis (rename, ten sam FS).

PHP `error_log()` monitora nie trafia do `_diag`. POTWIERDZONE: `ini_get("error_log")` = `"error_log"` (ścieżka względna), cwd monitorów = `/home/divezone`, `~/error_log` zawiera 101 linii `[railway_monitor]`. Przenosiny tego nie zmieniają, o ile nowy guard nie zmieni katalogu roboczego.

`$DIAG` zaszyte i restart. POTWIERDZONE: `$DIAG = '/home/divezone/_diag';` oraz `require $DIAG . '/railway_summary_mail.php';` wykonywane raz przy starcie. **Restart monitora jest konieczny**, bez niego proces pisze do starej ścieżki do końca życia.

Zachowanie guarda po zmianie `DIAG` na nowy katalog, gdy monitor żyje w starym. WYWNIOSKOWANE z kodu: `newest_log` pusty → `age=999999` → `proc_alive=1` (pgrep) → „ZAMARCIE” → `pkill -9` wszystkich monitorów → start nowego z nowej ścieżki. Przełączenie guarda samo wymusza restart monitora w ciągu minuty, ale przez `kill -9` w dowolnym miejscu cyklu.

Procesy w tle. Zrzut epizodu i baseline mtr działają jako osobne `nohup bash -c` pod `flock`, trzymając deskryptor pliku `incident_*` lub `mtr_baseline_*` przez ok. 100 s. O 19:03 żaden nie działał (`ps`, brak `flock -x -w 600`, `mtr --report`, `ping -c 15`). Baseline startuje o 18:30 UTC (19:30 CET), z ponowieniem po `$MTR_RECHECK_S = 300`.

### 3.4 Mail dobowy (KROK 2 pkt 4)

POTWIERDZONE z kodu: `$flag = $diagDir . '/mail_sent_' . $date . '.flag';   // klucz = doba raportowana`, gdzie `$date` to doba D-1. Monitor wysyła o 07:00 (`$mailAt`), cron o 07:05 (`cron_fallback.log` od 2026-12-15 do 2026-12-18: `skip:flag-exists`).

Pusty katalog flag po przenosinach:
- Flaga dotyczy doby raportowanej. Przenosiny w ciągu dnia (poza 07:00 do 07:06) nie powodują drugiej wysyłki, bo dla D-1 obie ścieżki już się wykonały, a następna wysyłka (o D) i tak nie ma jeszcze flagi w żadnym katalogu. Monitor uruchomiony po 07:00 ustawia wysyłkę na jutro: `if ($mailAt <= $now) { $mailAt->modify('+1 day'); }`.
- Drugi mail tej samej doby wystąpi, gdy (i) monitor i cron czytają różne katalogi, (ii) przełączenie wypadnie między 07:00 a 07:05 bez przeniesionej flagi, (iii) działa kilka monitorów (stan obecny, sekcja 3.3).
- Utrata raportu: jeśli log D-1 nie trafi do nowego katalogu, obie ścieżki zwrócą `noop:no-log`. Incydenty są czytane z tego samego `diagDir` dla D i D-1.
- Plik maila ma osobną zaszytą ścieżkę w wejściu CLI (`railway_summary_send('/home/divezone/_diag', ...)`). Zmiana linii crona bez edycji pliku zostawi cron na starym katalogu.

### 3.5 Alert strażnika tunelu (KROK 2 pkt 5)

Stan teraz (POTWIERDZONE `cat`): `0 0 0 2026-12-18 0`, czyli brak epizodu, 0 maili dziś.

Utrata `railway_tunnel_alert.state`. POTWIERDZONE z kodu: `[ -f "$ALERT_STATE" ] || return 0` ładuje same zera. Przy zdrowym tunelu bez skutku. W trakcie epizodu: `A_FIRST` liczony od nowa, więc ALARM opóźniony o `ALERT_AFTER_S`. Utracone `A_SENT=1` oznacza brak maila POWROT. Licznik doby zerowany, więc limit 6 maili może zostać przekroczony w tej dobie. **Fałszywego ALARMU sama utrata nie wywoła.** Zapis idzie przez `"$ALERT_STATE.tmp"` i `mv -f` w tym samym katalogu. Brak katalogu daje wpis „alert: BLAD zapisu stanu” w logu.

Test bez ruszania tunelu. POTWIERDZONE z kodu (blok `if [ -n "$ALERT_TEST_PROBE" ]`): tryb testowy kończy się `exit 0` przed sondą i naprawą, a odmawia, gdy `ALERT_STATE` równa się `"$DIAG/railway_tunnel_alert.state"`. Wzór:
```
ALERT_TEST_PROBE=CISZA ALERT_AFTER_S=0 ALERT_STATE=<osobny plik> ALERT_SUBJECT_TAG='[TEST CHAT-T-209]' <nowa ścieżka>/railway_tunnel_guard.sh
ALERT_TEST_PROBE=OK    ALERT_STATE=<ten sam osobny plik> ALERT_SUBJECT_TAG='[TEST CHAT-T-209]' <nowa ścieżka>/railway_tunnel_guard.sh
```
Uwagi z kodu (WYWNIOSKOWANE): (1) bez `ALERT_AFTER_S=0` pierwszy przebieg CISZA nie wyśle maila, bo `since=0` jest poniżej progu 300 s. (2) Blok testu stoi PO `exec 9>"$LOCKFILE"` i `flock`, więc test bierze blokadę produkcyjną na ułamek sekundy, a przebieg crona w tej samej chwili kończy się `exit 0` (jedna minuta bez sondy). Test tworzy też plik `.lock` w nowym katalogu. (3) Test wysyła prawdziwy mail przez `sendmail` na adres z `.env`.

### 3.6 Inni czytelnicy `~/_diag` (KROK 2 pkt 6)

Serwer, grep ze zlecenia: 2 trafienia, oba fałszywe alarmy `search_diagnostics` (`src/Chat/ConversationStore.php`, `src/Chat/ChatService.php`). `_diag_voucher_and_scale.php` nie dał trafienia treścią. Precyzyjny grep `home/divezone/_diag|~/_diag` w `src`, `scripts`, `public`, `~/security`, `~/scripts`, `~/.scripts`: wyłącznie kopie crontaba (`~/security/_backup_T233_20260826-180816/crontab_przed*.txt`, `~/security/crontab.bak-20260710-180308`, `~/security/crontab.bak-20260714-140824`, `~/.scripts/backup/crontab_preH32_*`). To zrzuty historyczne, nie czytelnicy. Kod Sentinela (`~/security`) nie odwołuje się do `_diag`.

Lokalnie, katalog `Aplikacje/` poza tym repo (81 plików). Listy kart w sekcji 6.

### 3.7 Miejsce docelowe (KROK 3)

**`~/public_html/chat.divezone.pl/scripts/`**: katalog `755 divezone:divezone`, 12 plików PHP (`_diag_voucher_and_scale.php` 664, reszta 644), m.in. `cron_editorial_picks_expire.php` i `refresh_exchange_rates.php` wołane z crona.

DOCUMENT ROOT. POTWIERDZONE (`/var/cpanel/userdata/divezone/chat.divezone.pl` i `_SSL`): `documentroot: /home/divezone/public_html/chat.divezone.pl/public`. Ale **domena główna konta** `divezone.smarthost.pl` ma `documentroot: /home/divezone/public_html` (`main_domain: divezone.smarthost.pl`). Cały `~/public_html/chat.divezone.pl/` leży w jej drzewie WWW.

Dowód HTTP. POTWIERDZONE, tylko `HEAD` na pliku nie-PHP i bez sekretu, z kontrolą:
```
HEAD https://divezone.smarthost.pl/chat.divezone.pl/composer.json        → 200 application/json
HEAD https://divezone.smarthost.pl/chat.divezone.pl/nieistnieje_t208_<ts>.txt → 404
```
(certyfikat domeny wygasł, `curl -k`. Przeglądarka pokaże ostrzeżenie, skrypt je pominie).

Reguły blokujące:
- `chat.divezone.pl/.htaccess` (FIX-T-4) blokuje tylko kopie: `<FilesMatch "(?i)\.(bak|old|orig|save|swp|swo|tmp|inc)$|[-.]bak[-.0-9_]*$|~$">`.
- `~/public_html/.htaccess` zawiera tylko `deny from <IP>`.
- `scripts/.htaccess` nie istnieje.
- Nie ma reguły na `.sh`, `.log`, `.state`, `.pid`, `.flag`, `.json`, `.php`.

**Wniosek: NIEBEZPIECZNE.** Pliki stanu i logi w `scripts/` byłyby czytelne z sieci przez `divezone.smarthost.pl`. Pliki `.php` byłyby wykonywane przez serwer WWW. WYWNIOSKOWANE z kodu, nie testowane żądaniem: `railway_summary_mail.php` ma strażnik `PHP_SAPI === 'cli'` i przez WWW nic nie wyśle, ale `railway_monitor.php` strażnika SAPI nie ma, więc każde żądanie odpaliłoby pętlę monitora z `set_time_limit(0)` (sondy zapisu do Railway, zapis logów). Przy decyzji 260c potrzebna jest albo reguła `Require all denied` w `scripts/` z kontrolą dodatnią i ujemną, albo katalog poza `public_html` (precedens: `~/scripts/embeddings/`). Decyzja należy do architekta i Karola.

Znalezisko poboczne tej samej natury (NIESPRAWDZONE celowo, żadnego żądania): przez `divezone.smarthost.pl/chat.divezone.pl/` mogą być osiągalne także `.env`, `.env.bak_20260910` (644), `error_log` (962 KB), `tests/`, `reports/`, `scripts/*.php`. Nie wysyłałem żądań do tych plików, bo odczyt `.env` byłby odczytem sekretu, a żądanie do PHP mogłoby go wykonać. Karta do Security, priorytet wysoki (sekcja 6).

**`~/logs/`** POTWIERDZONE: `drwx------`, 475 MB, 219 pozycji. To katalog archiwów logów dostępowych cPanela (`*-Dec-2026.gz`, zapis 13:15) plus logi projektów. Pliki `divechat_*`: `divechat_editorial_picks_expire.log` (434 890 B), `divechat_embeddings.log` (314 581), `divechat_embeddings.last_success`, `divechat_embeddings.lock`, `divechat_exchange_rates.log` (42 842). Rotacji dla `divechat_*` nie znalazłem: brak `~/.logrotate*`, brak w crontabie `find … -delete` na `~/logs`. Miejsce: `df -P` = 167 674 792 KB wolne na `/dev/sda3` (63% zajęte). 560 MB mieści się z zapasem. Ten sam system plików co `_diag`, więc `mv` to rename, bez kopiowania. NIESPRAWDZONE: czy cPanel przy archiwizacji czyści coś poza własnymi `*.gz` (brak `~/.cpanel-logs`). Propozycja: podkatalog, np. `~/logs/divechat_railway/`, żeby 970 plików nie mieszało się z archiwami cPanela.

**`~/_claude_files/chat/`** POTWIERDZONE: `775`, 2,1 MB, jedna pozycja `backup/` z 16 katalogami po CHAT-T-207 i plikiem `crontab.bak-embeddings-20260718-120641`. Miejsca dość (ten sam FS).

**Wzorzec dla resztek (KROK 3 pkt 4)**, propozycja, niczego nie tworzyłem. Klasa (c) czatu to w większości kopie `.bak` i stary crontab, więc według reguły „Pliki na serwerze sklepu.” pasuje kwarantanna: `~/_claude_files/chat/kwarantanna/CHAT-T-209_<RRRRMMDD>/` (przez `mv`). Kopia crontaba i stanu przed przełączeniem: `~/_claude_files/chat/backup/CHAT-T-209_<RRRRMMDD>/`. Pliki robocze wdrożenia: `~/_claude_files/chat/CHAT-T-209/`. Pozycje nieprzypisane (`keyhits_*`, `*_h52.php`) dopiero po decyzji właścicieli.

## 4. Ryzyka przenosin według obszaru rażenia

1. **Tunel (czat traci bazę).**
   - R1: nowy `PIDFILE` bez PID 1826869, wtedy restart zabija żywy tunel (sekcja 3.2).
   - R2: brak katalogu nowego logu crona, wtedy skrypt nie startuje wcale. Brak katalogu `LOCKFILE`, wtedy cichy `exit 0`. W obu przypadkach tunel bez strażnika i bez alertu.
   - R3: tryb 644 po wdrożeniu (brud drzewa w `railway_monitor_guard.sh`, ten sam mechanizm grozi strażnikowi tunelu przy `rsync` bez `chmod 755`).
   - R4: minuta przejścia z dwoma lockami i równoległym restartem.
   - R5: skrypty w `public_html/chat.divezone.pl/scripts/` osiągalne przez WWW (sekcja 3.7).
2. **Alert.** Utrata `railway_tunnel_alert.state` w trakcie epizodu: opóźniony ALARM, brak POWROT, reset limitu. Test zajmuje lock produkcyjny na chwilę i wysyła prawdziwy mail.
3. **Mail dobowy.** Rozjazd katalogów monitora i crona daje podwójny digest albo `noop:no-log`. Ścieżka zaszyta w pliku maila niezależnie od crona. Przełączenie w oknie 07:00 do 07:06. Już dziś 3 digesty przez 4 monitory.
4. **Logi i pliki w użyciu.**
   - Monitor nie trzyma fd logu, ale ma `$DIAG` w pamięci, więc po `mv` odtworzy log w starym katalogu i doba się rozpadnie.
   - Procesy w tle trzymają fd plików incydentu i baseline.
   - Przeniesienie `.lock` przy aktywnym `flock` łamie wykluczanie.
   - `smarthost_pending.json` trzyma ścieżki bezwzględne (dziś `[]`).
   - Okna do ominięcia: epizod Railway, 19:25 do 19:45 CET (baseline 18:30 UTC i ponowienie), 07:00 do 07:06.
5. **Sentinel.** Nowe pliki PHP w `~/public_html/chat.divezone.pl/...` to drzewo `chat.divezone.pl`, więc alert `NEW_PHP_FILE` bez deklaracji. NIESPRAWDZONE: czy Sentinel pilnuje też `.sh`.
6. **Dokumenty.** `CLAUDE.md` (akapity „Strażnik”, „Wycofanie (ADR-141…)” z `kill $(cat ~/_diag/railway_tunnel.pid)`, „TRZECIE MIEJSCE”), `_docs/44` (13 trafień `_diag`), `_docs/46` (2), nagłówki skryptów z wzorem linii crona.

## 5. Szkic kolejności przenosin (nie spec, niczego nie wykonano)

Założenie: osobne zmienne na katalog skryptów (`SCRIPTS_DIR`) i katalog stanu i logów (`STATE_DIR`) zamiast jednego `DIAG`, w 4 plikach. Każdy krok na tym samym FS, więc `mv` to rename.

| krok | działanie | STOP przed | droga odwrotu | test rozróżniający |
|---|---|---|---|---|
| P0 | Decyzje: lokalizacja skryptów (sekcja 3.7), poprawka `flock` w guardzie monitora (osobna karta czy w T-209), podkatalog w `~/logs` | decyzja Karola | brak zmian | |
| P1 | Warunki wejścia: `ps` bez `flock -x -w 600`/`mtr`/`ping -c 15`, `smarthost_pending.json` = `[]`, alert.state `0 0 0`, poza oknami z sekcji 4 pkt 4, `ss` 14368 = jeden ssh | | | |
| P2 | Kopia `crontab -l` i 4 skryptów do `~/_claude_files/chat/backup/CHAT-T-209_<data>/`, md5 kopii | | | md5 kopii = md5 źródła |
| P3 | Edycja skryptów w repo, testy lokalne, wdrożenie w NOWE miejsce obok starych (cron dalej na `_diag`), `chmod 755` dla `.sh`, md5, `php -l` (ea-php84), `bash -n`. Gdy `public_html`: najpierw reguła blokująca i jej test | STOP przed zapisem na serwerze | usunięcie nowych plików przez `mv` do kwarantanny, cron nietknięty | reguła WWW: `HEAD` na kanarku `.log` w `scripts/` daje 403, kontrola `composer.json` 200. Mutant bez reguły daje 200 i ma dać FAIL |
| P4 | Mail: `php <nowy>/railway_summary_mail.php --dry-run <D-1>` BEZ argumentu katalogu, po skopiowaniu (`cp`) logu D-1 i incydentów D-1 do nowego katalogu | | `rm` kopii testowych w katalogu roboczym zadania | wyjście ma `katalog <nowy STATE_DIR>` i `status=ok`. Mutant (stała `/home/divezone/_diag`) wypisze stary katalog i ma dać FAIL |
| P5 | Tunel: `cp` `railway_tunnel.pid`, `.state`, `_alert.state` do nowego katalogu, kontrola `/proc/<pid>/cmdline` z kluczem. Podmiana linii 144 crona (z zapisanego pliku, nie `crontab -e`) | STOP przed podmianą crona | przywrócenie linii crona z kopii P2. Stare pliki w `_diag` nietknięte | po 2 min: `ss` nadal `pid=1826869`, w nowym logu strażnika brak `restart`, mtime nowego `.lock` < 60 s, mtime starego `.lock` stoi. Mutant (strażnik ze starym `DIAG`) nie odświeży nowego `.lock` i ma dać FAIL |
| P6 | Po P5: `mv` `railway_tunnel_ssh.out` i `railway_tunnel_guard.log` do nowego katalogu (fd ssh idzie za i-węzłem). Test alertu wzorem z sekcji 3.5 z osobnym stanem | STOP przed testem maila | `mv` z powrotem | ALARM i POWROT z tagiem testowym doszły, `alert.state` produkcyjny bez zmian (md5 przed i po) |
| P7 | Monitor: zakomentować linię 82 crona, `pkill -f railway_monitor\.php` (wszystkie 4), potwierdzić zero procesów, `mv` logów, flag, `smarthost_*`, `mtr_baseline_*`, `incident_*` (bez `.lock`) do nowego katalogu, nowe linie 79 i 82 | STOP przed `pkill` | przywrócenie crona z P2, `mv` plików z powrotem (`mv -n`), guard wskrzesi stary monitor | dokładnie 1 proces monitora z nową ścieżką w `cmdline`, nowa linia `# START` w logu doby w NOWYM katalogu, `find ~/_diag -newer <znacznik>` pusty po 5 min. Mutant (monitor ze starym `$DIAG`) zapisze `# START` w starym katalogu i ma dać FAIL |
| P8 | Obserwacja: digest 07:00 następnego dnia (jedna linia `status=sent` w `~/error_log`, cron 07:05 `skip:flag-exists`), baseline 18:30 UTC w nowym katalogu | | | `~/_diag` bez nowych plików przez dobę. Każdy nowy plik oznacza nieznanego pisarza |
| P9 | Resztki klasy (c) czatu `mv` do `~/_claude_files/chat/kwarantanna/CHAT-T-209_<data>/`. Pozostałe pliki `_diag` (stare `.lock`, `.pid`) też do kwarantanny. Pusty `~/_diag` usuwa się dopiero po P8 (`rmdir` to decyzja Karola wobec zasady „nigdy `rm`”) | STOP | `mv` z powrotem | |
| P10 | Dokumenty (sekcja 4 pkt 6) i deklaracja Sentinela dla nowych plików PHP w drzewie `chat.divezone.pl` (blok dla operatora) | | | |

## 6. Karty do założenia w innych projektach (KROK 2 pkt 6)

Pliki z trafieniem `/home/divezone/_diag` albo `~/_diag` w `Aplikacje/` poza tym repo. Nie edytowałem ich i nie oceniam ich treści.

1. **Security (SENT)**, procedura żywa: `_docs/ROTACJA_SEKRETOW.md` wymienia `~/_diag` jako miejsce przeszukania. Kopie tego pliku są w `Security_Bezpieczenstwo`, `Security_integracja`, `Security_sklep`, `Security_t269` i `Security_integracja/_docs/reports/sent/archiwum_sklep_hardening/`. Po T-209 lista lokalizacji do aktualizacji. Pozostałe trafienia Security to raporty historyczne (`RECON_165`, `RECON_179`, `AUDYT_176`, `RAPORT_249`, `RAPORT_251`, `POMIAR_256`, `FIX-T-7`, `RAPORT_czystka_rotacja_20260727`, `RAPORT_FIX-T-25`, `BACKLOG_SENT.md`).
2. **Security (SENT), priorytet wysoki**: ekspozycja `~/public_html/chat.divezone.pl/` przez domenę główną `divezone.smarthost.pl` (sekcja 3.7), w tym potencjalnie `.env`. Do tej samej karty: crontab konta ma w linii crona `fbpromo` token w adresie URL (zauważone przy grepie crontaba. Wartości nie przepisuję).
3. **Backup**: `config/crontab.backup.txt` zawiera linie 79 i 82 z `_diag` (bez linii strażnika tunelu, czyli już dziś nieaktualny). Do odświeżenia po T-209. Historyczny `_docs/reviews/CODEX_REVIEW_20260818_T17_crony_lokalne.md` bez działania.
4. **Nowy_Desing_Divezone_2026 (H52)**: w `~/_diag` leżą `dbq_h52.php` i `dump_rollback_h52.php` (2026-07-27). W repo trafienia `_drafts/prompts/H52_x13eucookies_error_log_cc.md`, `_drafts/recon/H87_maile_klienta/.../r11_prod.txt`, `_drafts/recon/H87b_modul_realizacji/.../k2_pmauto_prod.txt`, `sources/scripts/crontab_preH32_install_20260718.txt` oraz ich kopie w 11 worktree pod `.claude/worktrees/`. Właściciel decyduje, dokąd idą pliki H52.
5. **_INCYDENT_20261119_klucze_api**: `keyhits_20261119.txt` (664) w `~/_diag`. Przypisanie po nazwie i dacie (WYWNIOSKOWANE). Właściciel incydentu decyduje o kwarantannie.

Trafienia w `_CC_BIEGI_CHAT/` to logi przebiegów tego projektu, nie osobny projekt. `Monitor_Bezpieczenstwa_2026`: 0 trafień.

## 7. Nieprzypisane i czego nie sprawdziłem

Nieprzypisane do żadnego skryptu czatu: `keyhits_20261119.txt`, `dbq_h52.php`, `dump_rollback_h52.php` (sekcja 6 pkt 4 i 5). `error_log` w `_diag` ma znanego pisarza (PHP przy cwd `_diag`), ale żywego czytelnika nie ma.

Znaleziska poboczne poza zakresem (do osobnych zadań, nie rozszerzałem tego):
- Guard monitora bez `flock`: 4 monitory naraz, 3 digesty 2026-12-18, wolumen logu doby ok. 10 do 12 MB wobec 4,7 MB w październiku, dwa incydenty z 09:17:34 i 09:17:35. Zmienia wniosek dla T-209: restart w P7 musi zabić wszystkie procesy i trzeba zdecydować, czy dodać lock przed przenosinami.
- Brak rotacji `railway_monitor_*.log` (579 MB, rośnie).

Czego nie sprawdziłem, a zmienia to wniosek:
- Crontab roota i pełne `/etc/cron.d` (część plików nieczytelna).
- Czy `.env` jest osiągalny przez `divezone.smarthost.pl` (celowo bez żądania). Jeśli tak, sekret jest spalony (rotacja według zasad SEKRETY).
- Czy Sentinel monitoruje pliki `.sh` w drzewie `chat.divezone.pl`.
- Czy cPanel przycina `~/logs` poza własnymi archiwami.
- Faktyczna liczba doręczonych digestów 2026-12-18 (widzę tylko statusy wysyłki).
- Izolacja CageFS dla plików 644 i 664 w `~/_diag`.

═══ CHAT-T-208 · BACKEND · DONE ═══
