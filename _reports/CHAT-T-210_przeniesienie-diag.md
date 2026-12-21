═══ CHAT-T-210 · BACKEND · STOP-2 ═══
raport: _reports/CHAT-T-210_przeniesienie-diag.md

# CHAT-T-210 przeniesienie ~/_diag, część A (KROK 0-4) i część B (KROK 5-7)

Karta Chat - 172 część 3, ADR-143 (decyzje Karola 260c, 261b, 262a). W tym biegu wykonana wyłącznie część A. Na serwerze zapisy tylko w `~/_claude_files/chat/CHAT-T-210/`. Produkcyjne skrypty, cron, tunel, monitor, `~/_diag`, `.env` nietknięte (sekcja 7).

Etykiety: POTWIERDZONE (zmierzone poleceniem), WYWNIOSKOWANE (wniosek z pomiarów), NIESPRAWDZONE.

## 1. HEAD i drzewo (KROK 0)

- HEAD przed: `485a51580fa76bcc06881f4809ef821fc6d15152`, `git rev-list HEAD..origin/main --count` = 0, merge niepotrzebny. POTWIERDZONE.
- HEAD po: w sekcji 12 (commit tej części).
- `git ls-files -s`: `railway_monitor_guard.sh` i `railway_tunnel_guard.sh` 100755, oba `.php` 100644. `stat` lokalny: `.sh` `-rwxr-xr-x`, `.php` `-rw-r--r--`. `git diff --summary` czterech plików przed edycją: puste (brak zmiany trybu i treści od innej sesji). POTWIERDZONE.
- md5 czterech skryptów w `~/_diag` = md5 wersji z HEAD (`245936831caccf321d7f60100fa50a2c` guard monitora, `51ba5429b36a98fe7dfc9514fda49b58` strażnik tunelu, `d6379ed4bb4709e6d9d20a9fb4a9eea6` monitor, `df76ec6c3463dae365fb10d6a6bad2c8` mail). POTWIERDZONE.
- Przeczytane: ADR-143, ADR-141 (sekcja „Wyjście”), akapity strażnika, alertu i guarda w `CLAUDE.md`, PUŁAPKI w `_docs/44`, cztery skrypty w całości.

## 2. Audyt ścieżek (KROK 1.1, odczyt, stan HEAD)

Klasy: SKRYPT (ścieżka kodu), STAN (plik stanu, pid, lock, log), KOMENTARZ, ZEWNĘTRZNE (binarki, klucz ssh, `.env`, vendor).

`railway_tunnel_guard.sh`:
- KOMENTARZ: wzór crona `* * * * * /home/divezone/_diag/railway_tunnel_guard.sh >> /home/divezone/_diag/railway_tunnel_guard.log 2>&1`
- STAN (przez `DIAG=/home/divezone/_diag`): `PIDFILE="$DIAG/railway_tunnel.pid"`, `STATEFILE="$DIAG/railway_tunnel.state"`, `LOCKFILE="$DIAG/railway_tunnel_guard.lock"`, `SSH_OUT="$DIAG/railway_tunnel_ssh.out"`, `ALERT_STATE=${ALERT_STATE:-$DIAG/railway_tunnel_alert.state}`, `GUARD_LOG="$DIAG/railway_tunnel_guard.log"`, porównanie trybu testu `if [ "$ALERT_STATE" = "$DIAG/railway_tunnel_alert.state" ]`
- ZEWNĘTRZNE: `KEY=/home/divezone/.ssh/id_ed25519_railway_tunnel`, `KNOWN_HOSTS=/home/divezone/.ssh/known_hosts`, `ALERT_ENV_FILE=${ALERT_ENV_FILE:-/home/divezone/public_html/chat.divezone.pl/.env}`, `ALERT_SENDMAIL=${ALERT_SENDMAIL:-/usr/sbin/sendmail}`, `/usr/bin/ssh`, `/usr/bin/flock`, `/usr/bin/timeout`, `/usr/bin/curl`, `/usr/bin/hostname`
- SKRYPT: brak (strażnik nie odwołuje się do własnego katalogu)

`railway_monitor_guard.sh`:
- KOMENTARZ: `flock (railway_monitor_guard.lock w $DIAG)`, wzór crona `* * * * * /home/divezone/_diag/railway_monitor_guard.sh >> /home/divezone/_diag/guard.log 2>&1`
- SKRYPT: `SCRIPT="$DIAG/railway_monitor.php"`
- STAN: `PIDFILE="$DIAG/railway_monitor.pid"`, `OUT="$DIAG/monitor_nohup.out"`, `LOCKFILE="$DIAG/railway_monitor_guard.lock"`, glob `ls -1t "$DIAG"/railway_monitor_*.log`
- ZEWNĘTRZNE: `PHP=/usr/local/bin/ea-php84` i kandydaci `/opt/cpanel/ea-php84/root/usr/bin/php`, `/usr/local/bin/php`, `/usr/bin/php`, `FLOCK=/usr/bin/flock`

`railway_monitor.php`:
- SKRYPT: `require $DIAG . '/railway_summary_mail.php'`
- STAN (przez `$DIAG = '/home/divezone/_diag'`): `logPath()` (`railway_monitor_YYYYMMDD.log`), `incident_*.txt`, `mtr_baseline_*.txt` (+ `.lock`), `mtr_retry_*.done`, `smarthost_mail_*.count`, `smarthost_sent_*.list`, `smarthost_pending.json`, `railway_summary_send($DIAG, ...)` (flagi `mail_sent_*.flag`)
- KOMENTARZ: `Log: /home/divezone/_diag/railway_monitor_YYYYMMDD.log`, `zrzut -> ~/_diag/incident_...`, `~/_diag/mtr_baseline_20260909.txt` (dwa razy, historyczny dowód CHAT-T-186/188), `dopisuje do ~/_diag/mtr_baseline_YYYYMMDD.txt`, `$incidentFile = '';      // ~/_diag/incident_...`
- ZEWNĘTRZNE: `$BASE = '/home/divezone/public_html/chat.divezone.pl'` (vendor, `.env` przez `Config::load`), `/usr/sbin/mtr`, `PATH=/usr/sbin:/usr/bin:/bin`, `/dev/null`

`railway_summary_mail.php`:
- STAN: domyślna dry-run `$diagDir = $argv[3] ?? '/home/divezone/_diag'`, wejście CLI `railway_summary_send('/home/divezone/_diag', $waw, $to, true)`
- KOMENTARZ: `Dedup: flaga /home/divezone/_diag/mail_sent_YYYYMMDD.flag`, `--dry-run YYYYMMDD [diagDir]`, komunikat `[katalog_diag]`

Linie crona (odczyt pojedynczych linii, maskowanie zbędne, brak sekretów): 79 `5 7 * * * /opt/cpanel/ea-php84/root/usr/bin/php /home/divezone/_diag/railway_summary_mail.php >> /home/divezone/_diag/cron_fallback.log 2>&1`, 82 `* * * * * /home/divezone/_diag/railway_monitor_guard.sh >> /home/divezone/_diag/guard.log 2>&1`, 144 `* * * * * /home/divezone/_diag/railway_tunnel_guard.sh >> /home/divezone/_diag/railway_tunnel_guard.log 2>&1`. Crontab 150 linii, md5 `418b6ec5c69fabd3ea3f6e65dcae3b64`. POTWIERDZONE.

## 3. Sentinel (KROK 1.2, odczyt)

Wynik: **NIE PILNUJE** `~/scripts/` ani plików `.sh` poza drzewami `public_html`. POTWIERDZONE w zakresie:
- `sentinel.conf`, blok `SCAN_TREES`: cztery drzewa `/home/divezone/public_html/{newtmp2,dev.divezone.pl,chat.divezone.pl,cron_scripts}`. Brak `scripts`, `logs`, `_diag`.
- `known_good.sha256`: 14 plików rdzenia PS w `newtmp2` i `dev.divezone.pl`. `known_security.sha256`: wyłącznie pliki `~/security/`.
- `grep -c` na `/home/divezone/scripts|HOME/scripts|_diag` w `sentinel.sh`, `sentinel.conf`, `sec_scan_layered.sh`, obu manifestach: 0.
- `ioc_hunt.py` skanuje korzenie z argumentów, z crona woła go `sec_scan_layered.sh ... --tree newtmp2`.
- Zakres sprawdzenia to konfiguracja i grep, bez czytania całego `sentinel.sh` (216 kB). Wniosek: nowe pliki w `~/scripts/chat/` nie wywołają alertu i nie wymagają deklaracji. WYWNIOSKOWANE z powyższych pomiarów. Rekonesans CHAT-T-208 też nie notował alertów z `~/_diag`.

## 4. `~/scripts/` i `~/logs/` (KROK 1.3, odczyt)

- `~/scripts` `drwxrwxr-x divezone divezone`, zawiera tylko `embeddings/` (`drwxrwxr-x`). `~/logs` `drwx------ divezone divezone`, 222 pozycje (archiwa cPanela, logi `cache_warmer`, `divechat_embeddings.log`). `~/scripts/chat` i `~/logs/divechat_railway` NIE istnieją. POTWIERDZONE.
- `df -P`: `~`, `~/_diag`, `~/scripts`, `~/logs`, `~/_claude_files` na `/dev/sda3`, wolne 169 206 360 kB (ok. 161 GB), zajęte 63%. `stat -c %d`: ten sam numer urządzenia 2051 dla wszystkich czterech katalogów, czyli `mv` między nimi to rename. POTWIERDZONE.
- Wzorzec embeddingów w cronie (linie 103 i 106): skrypt w `/home/divezone/scripts/embeddings/` wołany pełną ścieżką, log przekierowany do `/home/divezone/logs/divechat_embeddings.log` (płasko w `~/logs`). Tryby: `.sh` i wykonywalne `.py` 755, reszta 644. Wzór pasuje do planu, z różnicą że czat dostaje podkatalog `~/logs/divechat_railway/` (ADR-143). POTWIERDZONE.

## 5. Zmiany w repo (KROK 2)

Cztery pliki w `_docs/scripts/`, 58 wstawień, 33 usunięcia, bez zmiany trybów. Decyzje:
- `railway_tunnel_guard.sh`: tylko `STATE_DIR` (bez `SCRIPTS_DIR`, bo strażnik nie używa własnej ścieżki, a nieużywana zmienna dałaby ostrzeżenie shellcheck SC2034). Ścieżki stanu, domyślny `ALERT_STATE`, `GUARD_LOG` i porównanie trybu testu na `STATE_DIR`. Odstępstwo od dosłownego „dwie zmienne” opisane w sekcji 9.
- `railway_monitor_guard.sh`: `SCRIPTS_DIR` (tylko `SCRIPT`) i `STATE_DIR` (pid, `monitor_nohup.out`, lock, glob logów). `flock`, `-E 10`, `9>&-`, `BLAD blokady`, wzorce `pgrep`/`pkill` bez zmian.
- `railway_monitor.php`: `$SCRIPTS_DIR` (wyłącznie `require` maila) i `$STATE_DIR`, a `$DIAG = $STATE_DIR` zostaje jako nazwa zmiennej katalogu stanu z jawnym komentarzem, żeby diff miał 5 linii kodu zamiast ok. 40. Ścieżki `_diag` jako wartości domyślnej nie ma nigdzie.
- `railway_summary_mail.php`: jedna stała `RAILWAY_SUMMARY_STATE_DIR` (z guardem `defined`, bo plik bywa `require`owany) dla obu zaszytych ścieżek CLI. Docblock i komunikat użycia zaktualizowane.
- Po edycji `grep -n '_diag'` w 4 plikach: 6 linii, wszystkie komentarze z oznaczeniem „sciezka historyczna, CHAT-T-210” albo „do 2026-12-21 sciezka _diag, CHAT-T-210”. Zero w kodzie. POTWIERDZONE.
- `bash -n` OK obu `.sh`, `php -l` lokalnie (PHP 8.6) OK obu `.php`. shellcheck 0.12.0: strażnik tunelu 0 ostrzeżeń przed i po, guard monitora 1 przed i 1 po (ta sama nota SC2012 o `ls -1t`). POTWIERDZONE.

Diff (adresy e-mail w liniach kontekstu zamaskowane):

```diff
diff --git a/_docs/scripts/railway_monitor.php b/_docs/scripts/railway_monitor.php
index b22b417..e49bf4c 100644
@@ -23,3 +23,5 @@
- * Log: /home/divezone/_diag/railway_monitor_YYYYMMDD.log (dopisywany).
+ * Log: /home/divezone/logs/divechat_railway/railway_monitor_YYYYMMDD.log (dopisywany).
+ *   CHAT-T-210 (ADR-143): skrypt w /home/divezone/scripts/chat, stan i logi w /home/divezone/logs/divechat_railway.
+ *   Do 2026-12-21 skrypt, stan i logi lezaly w jednym katalogu ~/_diag (sciezka historyczna, CHAT-T-210).
@@ -42,3 +44,3 @@
- *   - zrzut -> ~/_diag/incident_YYYYMMDD_HHMMSS.txt (jeden plik per epizod, timestamp startu).
+ *   - zrzut -> ~/logs/divechat_railway/incident_YYYYMMDD_HHMMSS.txt (jeden plik per epizod, timestamp startu).
@@ -74,5 +76,9 @@
 $BASE = '/home/divezone/public_html/chat.divezone.pl';
-$DIAG = '/home/divezone/_diag';
+// CHAT-T-210 (ADR-143): kod i stan w osobnych katalogach.
+$SCRIPTS_DIR = '/home/divezone/scripts/chat';          // kod: wylacznie require maila ponizej
+$STATE_DIR   = '/home/divezone/logs/divechat_railway'; // logi doby, incydenty, baseline, flagi, smarthost_*
+// $DIAG zostaje nazwa zmiennej (krotki diff), ale wskazuje KATALOG STANU, nie skryptow.
+$DIAG = $STATE_DIR;
 require $BASE . '/vendor/autoload.php';
-require $DIAG . '/railway_summary_mail.php'; // definiuje railway_summary_send()
+require $SCRIPTS_DIR . '/railway_summary_mail.php'; // definiuje railway_summary_send()
@@ -166,3 +172,4 @@
- *     ~/_diag/mtr_baseline_20260909.txt  ->  "Failure to start mtr-packet: Invalid argument"
+ *     ~/_diag/mtr_baseline_20260909.txt (do 2026-12-21 sciezka _diag, CHAT-T-210)
+ *                                        ->  "Failure to start mtr-packet: Invalid argument"
@@ -204,3 +211,3 @@
- * flockiem, dopisuje do ~/_diag/mtr_baseline_YYYYMMDD.txt.
+ * flockiem, dopisuje do ~/logs/divechat_railway/mtr_baseline_YYYYMMDD.txt.
@@ -501,3 +508,4 @@
- *   PUSTY       (~/_diag/mtr_baseline_20260909.txt, linie 7-11 — to przeszlo STARA bramke):
+ *   PUSTY       (~/_diag/mtr_baseline_20260909.txt, do 2026-12-21 sciezka _diag, CHAT-T-210;
+ *                linie 7-11 — to przeszlo STARA bramke):
@@ -811,3 +819,3 @@
-$incidentFile = '';      // ~/_diag/incident_YYYYMMDD_HHMMSS.txt biezacego epizodu
+$incidentFile = '';      // ~/logs/divechat_railway/incident_YYYYMMDD_HHMMSS.txt biezacego epizodu
diff --git a/_docs/scripts/railway_monitor_guard.sh b/_docs/scripts/railway_monitor_guard.sh
index 968301b..903b635 100755
@@ -7,9 +7,12 @@
-# CHAT-T-209: caly guard dziala pod flock (railway_monitor_guard.lock w $DIAG). Drugi guard,
+# CHAT-T-209: caly guard dziala pod flock (railway_monitor_guard.lock w $STATE_DIR). Drugi guard,
-# Cron co 1 min:
-#   * * * * * /home/divezone/_diag/railway_monitor_guard.sh >> /home/divezone/_diag/guard.log 2>&1
+# Cron co 1 min (CHAT-T-210, ADR-143: skrypt w SCRIPTS_DIR, log w STATE_DIR):
+#   * * * * * /home/divezone/scripts/chat/railway_monitor_guard.sh >> /home/divezone/logs/divechat_railway/guard.log 2>&1
+# Do 2026-12-21 skrypty, stan i logi lezaly w jednym katalogu ~/_diag (sciezka historyczna, CHAT-T-210).
 set -u
-DIAG=/home/divezone/_diag
+# CHAT-T-210 (ADR-143): kod (monitor PHP) w SCRIPTS_DIR, pid, lock, logi i nohup.out w STATE_DIR.
+SCRIPTS_DIR=/home/divezone/scripts/chat
+STATE_DIR=/home/divezone/logs/divechat_railway
@@ -23,5 +26,5 @@
-SCRIPT="$DIAG/railway_monitor.php"
-PIDFILE="$DIAG/railway_monitor.pid"
-OUT="$DIAG/monitor_nohup.out"
+SCRIPT="$SCRIPTS_DIR/railway_monitor.php"
+PIDFILE="$STATE_DIR/railway_monitor.pid"
+OUT="$STATE_DIR/monitor_nohup.out"
@@ -36,3 +39,3 @@
-LOCKFILE="$DIAG/railway_monitor_guard.lock"
+LOCKFILE="$STATE_DIR/railway_monitor_guard.lock"
@@ -61,3 +64,3 @@
-newest_log=$(ls -1t "$DIAG"/railway_monitor_*.log 2>/dev/null | head -1)
+newest_log=$(ls -1t "$STATE_DIR"/railway_monitor_*.log 2>/dev/null | head -1)
diff --git a/_docs/scripts/railway_summary_mail.php b/_docs/scripts/railway_summary_mail.php
index c98e9eb..3800aff 100644
@@ -7,3 +7,8 @@
- *  - uruchamiany recznie z --dry-run YYYYMMDD [diagDir] (tylko stdout, bez maila i bez flagi)
+ *  - uruchamiany recznie z --dry-run YYYYMMDD [katalog_stanu] (tylko stdout, bez maila i bez flagi)
+ *
+ * CHAT-T-210 (ADR-143): skrypt w /home/divezone/scripts/chat, katalog stanu (logi doby, incydenty,
+ * flagi) w RAILWAY_SUMMARY_STATE_DIR = /home/divezone/logs/divechat_railway. Obie sciezki CLI
+ * (cron i domyslna dry-run) biora ja z tej jednej stalej. Do 2026-12-21 obie byly zaszyte jako
+ * ~/_diag (sciezka historyczna, CHAT-T-210).
@@ -25,3 +30,3 @@
- * Dedup: flaga /home/divezone/_diag/mail_sent_YYYYMMDD.flag, gdzie YYYYMMDD to doba
+ * Dedup: flaga /home/divezone/logs/divechat_railway/mail_sent_YYYYMMDD.flag, gdzie YYYYMMDD to doba
@@ -30,2 +35,8 @@
+// === CHAT-T-210 (ADR-143): katalog stanu dla wejscia CLI (cron 07:05 i domyslny dry-run). ===
+// Monitor podaje swoj katalog jawnie w railway_summary_send(), wiec ta stala go nie dotyczy.
+if (!defined('RAILWAY_SUMMARY_STATE_DIR')) {
+    define('RAILWAY_SUMMARY_STATE_DIR', '/home/divezone/logs/divechat_railway');
+}
+
@@ -677,3 +688,3 @@
-    // --dry-run YYYYMMDD [diagDir] — tylko stdout: bez maila, bez flagi, bez sprawdzania flagi.
+    // --dry-run YYYYMMDD [katalog_stanu] — tylko stdout: bez maila, bez flagi, bez sprawdzania flagi.
@@ -681,6 +692,6 @@
-            fwrite(STDERR, "uzycie: railway_summary_mail.php --dry-run YYYYMMDD [katalog_diag]\n");
+            fwrite(STDERR, "uzycie: railway_summary_mail.php --dry-run YYYYMMDD [katalog_stanu, domyslnie " . RAILWAY_SUMMARY_STATE_DIR . "]\n");
-        $diagDir = $argv[3] ?? '/home/divezone/_diag';
+        $diagDir = $argv[3] ?? RAILWAY_SUMMARY_STATE_DIR;
@@ -697,3 +708,3 @@
     $to = '***EMAIL***, ***EMAIL***';
-    $status = railway_summary_send('/home/divezone/_diag', $waw, $to, true);
+    $status = railway_summary_send(RAILWAY_SUMMARY_STATE_DIR, $waw, $to, true);
diff --git a/_docs/scripts/railway_tunnel_guard.sh b/_docs/scripts/railway_tunnel_guard.sh
index 797eb0f..d4dec4c 100755
@@ -20,4 +20,5 @@
-# Cron co 1 min:
-#   * * * * * /home/divezone/_diag/railway_tunnel_guard.sh >> /home/divezone/_diag/railway_tunnel_guard.log 2>&1
+# Cron co 1 min (CHAT-T-210, ADR-143: skrypt w SCRIPTS_DIR, log w STATE_DIR):
+#   * * * * * /home/divezone/scripts/chat/railway_tunnel_guard.sh >> /home/divezone/logs/divechat_railway/railway_tunnel_guard.log 2>&1
+# Do 2026-12-21 skrypt, stan i log lezaly w jednym katalogu ~/_diag (sciezka historyczna, CHAT-T-210).
@@ -41,3 +42,5 @@
-DIAG=/home/divezone/_diag
+# CHAT-T-210 (ADR-143): pliki stanu, pid, lock, wyjscie ssh i log w katalogu stanu.
+# Skrypt sam lezy w /home/divezone/scripts/chat (SCRIPTS_DIR), ale nie potrzebuje tej sciezki w kodzie.
+STATE_DIR=/home/divezone/logs/divechat_railway
@@ -48,6 +51,6 @@
-PIDFILE="$DIAG/railway_tunnel.pid"
-STATEFILE="$DIAG/railway_tunnel.state"
-LOCKFILE="$DIAG/railway_tunnel_guard.lock"
-SSH_OUT="$DIAG/railway_tunnel_ssh.out"
+PIDFILE="$STATE_DIR/railway_tunnel.pid"
+STATEFILE="$STATE_DIR/railway_tunnel.state"
+LOCKFILE="$STATE_DIR/railway_tunnel_guard.lock"
+SSH_OUT="$STATE_DIR/railway_tunnel_ssh.out"
@@ -60,3 +63,3 @@
-ALERT_STATE=${ALERT_STATE:-$DIAG/railway_tunnel_alert.state}
+ALERT_STATE=${ALERT_STATE:-$STATE_DIR/railway_tunnel_alert.state}
@@ -66,3 +69,3 @@
-GUARD_LOG="$DIAG/railway_tunnel_guard.log"   # cel przekierowania z crona
+GUARD_LOG="$STATE_DIR/railway_tunnel_guard.log"   # cel przekierowania z crona
@@ -322,3 +325,3 @@
-    if [ "$ALERT_STATE" = "$DIAG/railway_tunnel_alert.state" ]; then
+    if [ "$ALERT_STATE" = "$STATE_DIR/railway_tunnel_alert.state" ]; then
```

md5 nowych plików (repo = kopia na serwerze `src_*_new`): guard monitora `a2cea16382f226c9e941620438240472`, strażnik tunelu `1b6d3e9dc0bb330855adabe85bb7b8a0`, monitor `81ea0b2dbbdc61af9416c8b67f6adc6d`, mail `545a0ff9979073a93cd0f54ee51e6bad`. POTWIERDZONE.

## 6. Testy w piaskownicy (KROK 3)

Katalog `~/_claude_files/chat/CHAT-T-210/`. Kopie zbudowane lokalnie `sed` z jawną listą podmian, wysłane `scp -p`, md5 lokalne = serwer 8/8. Podmiany (diff kopii względem źródła pokazuje wyłącznie te linie):
- `mguard_t1_new.sh`: `SCRIPTS_DIR` na `$W/S`, `STATE_DIR` na `$W/T`, `SCRIPT` na atrapę `railway_monitor_t210stub.php`, `railway_monitor\.php` w `pgrep` i `pkill` na `railway_monitor_t210stub\.php` (5 linii).
- `mguard_t1_mut.sh` (względem `mguard_t1_new.sh`): `STATE_DIR` na `$W/Tm`, `SCRIPT="$STATE_DIR/..."` (zła zmienna).
- `mail_t3_new.php`: stała `RAILWAY_SUMMARY_STATE_DIR` na `$W/T3` (1 linia). `mail_t3_mut.php` (z HEAD): obie stałe `'/home/divezone/_diag'` na `$W/OLD3` (2 linie).
- `tguard_t4_new.sh`: `STATE_DIR` na `$W/T4`, oraz jako zabezpieczenie `KEY` na nieistniejący plik w T4, `REMOTE` na `t210-sandbox@invalid.invalid`, `LISTEN_PORT` na 14399 (tryb testu kończy się przed sondą i naprawą, podmiany chronią tunel, gdyby nie zadziałał). `ALERT_SENDMAIL` i `ALERT_ENV_FILE` są nadpisywalne zmienną środowiskową, więc atrapa sendmaila (`fake_sendmail.sh`, zapis do `T4/fake_sendmail.out`) i `fake.env` z adresem `t210-sandbox@example.invalid` weszły bez zmiany kodu. Prawdziwy `.env` nie był czytany.
- `tguard_t4_mut.sh` (względem `tguard_t4_new.sh`): porównanie trybu testu z niezaktualizowaną ścieżką `/home/divezone/_diag/railway_tunnel_alert.state` (1 linia).

Bramka przed uruchomieniem, `grep -c 'railway_monitor\\.php'` lokalnie i na serwerze: wszystkie kopie uruchamiane i atrapa 0, kontrola dodatnia `src_mguard_new.sh` = 2. Wszystkie przebiegi `env -i PATH=/usr/bin:/bin HOME=/home/divezone`, `< /dev/null`. Produkcyjnych wzorców `pkill`/`pgrep` nie uruchomiłem. Atrapa sprzątnięta `kill 2851651` (własny PID).

| Test | Wersja | Oczekiwane | Zmierzone | Wynik |
|---|---|---|---|---|
| T1 | nowa | atrapa z S, stan w T, S bez zmian | wpis `proces martwy (log 999999s) -> restart pid=2851651 sapi=cli`, `/proc/2851651/cmdline` = `/usr/local/bin/ea-php84 .../CHAT-T-210/S/railway_monitor_t210stub.php`, w T: `guard.log`, `monitor_nohup.out`, `railway_monitor.pid` (= 2851651), `railway_monitor_20261221.log` (rośnie), `railway_monitor_guard.lock`. W S tylko atrapa (mtime sprzed znacznika), `find S -newer marker_t1` pusty. fd atrapy: stdout i stderr do `T/monitor_nohup.out`, bez locka | PASS |
| T1 zdrowa | nowa | drugi przebieg nic nie robi | rc=0, `guard.log` 1 linia przed i po, pidfile 2851651 | PASS |
| T1 | mutant `SCRIPT` w `STATE_DIR` | atrapa nie startuje | wpis restartu pid=2852244, PID z pidfile nie żyje, procesów atrapy z S: 0, `monitor_nohup.out`: `Could not open input file: .../Tm/railway_monitor_t210stub.php` | mutant OBLAŁ (oczekiwane) |
| T2 | nowa | zero ścieżek spoza zbioru dozwolonego, `_diag` tylko w komentarzach z oznaczeniem | 102 ścieżki OK, `WYNIK: PASS (niedozwolonych: 0)`. Przebieg 1 dał 3 fałszywe FAIL na `PATH=/usr/sbin:/usr/bin:/bin` w `mtrCommands` (moja lista dozwolonych wymagała `/` na końcu katalogu binarek). Poprawka listy: `/usr/sbin`, `/usr/bin`, `/bin` jako dokładne katalogi binarek systemowych. Wynik przebiegu 1 zachowany w `T2_new_run1.txt` | PASS |
| T2 | HEAD (mutant) | FAIL | `WYNIK: FAIL (niedozwolonych: 16)`, w kodzie 5: `railway_tunnel_guard.sh:42`, `railway_monitor_guard.sh:14`, `railway_monitor.php:75`, `railway_summary_mail.php:685` i `:698`, wszystkie `/home/divezone/_diag`. Reszta to komentarze `_diag` bez oznaczenia CHAT-T-210 | mutant OBLAŁ (oczekiwane) |
| T3 | nowa, dry-run bez katalogu | katalog T3, bez wysyłki | `[DRY-RUN] doba 2026-12-20 \| katalog .../CHAT-T-210/T3 \| status=noop:no-log`, rc=1. Bez daty: komunikat użycia z domyślnym katalogiem, rc=2 | PASS |
| T3 | HEAD z podmienioną stałą | katalog inny niż T3 | `katalog .../CHAT-T-210/OLD3`, rc=1 | mutant OBLAŁ (oczekiwane) |
| T3b | nowa, wejście cronowe bez argumentów, flaga `mail_sent_20261220.flag` tylko w T3, w obu katalogach brak logu D-1 | `skip:flag-exists` (czyta T3) | `status=skip:flag-exists`, rc=0 | PASS |
| T3b | HEAD z podmienioną stałą | nie widzi flagi | `status=noop:no-log` (czyta OLD3), rc=0, maila brak (brak logu) | mutant OBLAŁ (oczekiwane) |
| T4 | nowa, `CISZA`, `ALERT_AFTER_S=0`, osobny stan | ALARM do atrapy, pliki tylko w T4 | wpis `alert: ALARM wyslany ... mail 1/6`, stan `... 1 2026-12-21 1`, atrapa: `Subject: [DiveChat] tunel Railway NIE DZIALA od 0 min (divezonededyk.smarthost.pl) [TEST-CHAT-T-210-piaskownica]` | PASS |
| T4 | nowa, `OK`, ten sam stan | POWRÓT do atrapy | wpis `alert: POWROT wyslany ... mail 2/6`, stan `0 0 0 2026-12-21 2`, temat `tunel Railway WROCIL po 1 min ... [TEST-CHAT-T-210-piaskownica]`. W T4 powstały wyłącznie `railway_tunnel_guard.lock`, `railway_tunnel_guard.log`, `test_alert.state`, `fake_sendmail.out`. Ścieżki w treści maili: tylko `T4/railway_tunnel_guard.log` i `T4/railway_tunnel_ssh.out` | PASS |
| T4 | nowa, tryb testu przy stanie domyślnym (nieustawiony i jawnie = `$STATE_DIR/railway_tunnel_alert.state`) | odmowa | 2 wpisy `ALERT_TEST_PROBE wymaga osobnego ALERT_STATE, test przerwany`, 0 maili, plik stanu domyślnego nie powstał | PASS (zabezpieczenie działa po zmianie ścieżki) |
| T4 | mutant: porównanie na starej ścieżce | brak odmowy | wpis `alert: ALARM wyslany ... [TEST-CHAT-T-210-mutant]`, 1 mail do atrapy, powstał `T4/railway_tunnel_alert.state` (drugi przebieg bez maila, bo ALARM już wysłany w epizodzie) | mutant OBLAŁ (oczekiwane) |
| T5 | nowa | składnia | na serwerze `bash -n` OK obu `.sh`, `/usr/local/bin/ea-php84 -l` (PHP 8.4.29 cli) `No syntax errors` obu `.php`. shellcheck na serwerze brak, lokalnie 0/0 i 1/1 (sekcja 5) | PASS |

NIESPRAWDZONE: `railway_monitor.php` nie był uruchamiany w piaskownicy (sonda zapisu `pg_upsert` pisze do produkcyjnego Railway). Ścieżki monitora pokrywa statycznie T2, a `require $SCRIPTS_DIR . '/railway_summary_mail.php'` sprawdzi realnie start monitora w KROKU 9.

Po testach (09:01:27 CET): procesów atrapy 0. W `~/_diag` od znacznika `marker_start` (08:59) zmieniły się wyłącznie `railway_monitor_guard.lock` i `railway_tunnel_guard.lock` (09:01:01, produkcyjny cron co minutę) oraz `railway_monitor_20261221.log` (produkcyjny monitor). Znani pisarze. POTWIERDZONE. `alert.state` md5 `9b6fab65733bf988ffcdc052ec5e8e08` przed i po. Deskryptory tunelu: przed testem T4 (09:01:00) fd 0-5, po teście fd 0-4. `fd 5 -> socket` zniknął, fd 0-4 (stdin, stdout, `2 -> ~/_diag/railway_tunnel_ssh.out`, gniazdo ssh, nasłuch) bez zmian w 6 próbkach co 5 s. WYWNIOSKOWANE: fd 5 to przejściowy kanał przekierowanego połączenia klienta tunelu. Kopie testowe nie dotykały portu 14368 (14399 i tryb testu przed sondą).

## 7. Stan produkcji zmierzony teraz (read-only, 2026-12-21 09:02:42 CET)

- Monitor: dokładnie 1 proces `railway_monitor.php`, PID 462344, start 2026-12-18 12:08:11, cmdline `/usr/local/bin/ea-php84 /home/divezone/_diag/railway_monitor.php`, `railway_monitor.pid` = 462344. POTWIERDZONE.
- Tunel: `ss -ltnp` `127.0.0.1:14368` jeden ssh PID 1826869, `railway_tunnel.pid` = 1826869. Ostatnie wpisy strażnika: restarty 2026-12-15 13:20:07 i 2026-12-17 00:30:45 (ten drugi postawił 1826869), od tamtej pory brak wpisów, czyli sonda OK. POTWIERDZONE.
- md5 `crontab -l` = `418b6ec5c69fabd3ea3f6e65dcae3b64` (bez zmian, zgodny z pomiarem architekta). POTWIERDZONE.
- `railway_tunnel_alert.state` = `0 0 0 2026-12-21 0`. POTWIERDZONE.
- `ls -A ~/_diag | wc -l` = 1004 (bez zmian). POTWIERDZONE.
- `~/scripts/chat` i `~/logs/divechat_railway` nie istnieją. POTWIERDZONE.
- md5 czterech skryptów w `~/_diag` = HEAD sprzed zmiany (sekcja 1). POTWIERDZONE.

## 8. Ścieżki zostawione na serwerze

Wyłącznie `~/_claude_files/chat/CHAT-T-210/`: kopie testowe `mguard_t1_new.sh`, `mguard_t1_mut.sh`, `mail_t3_new.php`, `mail_t3_mut.php`, `tguard_t4_new.sh`, `tguard_t4_mut.sh`, `fake_sendmail.sh`, `fake.env` (adres `example.invalid`, bez sekretów), źródła `src_mguard_new.sh`, `src_tguard_new.sh`, `src_monitor_new.php`, `src_mail_new.php`, `src_mail_old.php`, `src_tguard_old.sh` (644, nieuruchamiane), `audit_paths.py`, wyniki `T2_new.txt`, `T2_head.txt`, `T2_new_run1.txt`, znaczniki `marker_start`, `marker_t1`, `marker_t4`, `T4_fd_tunelu_przed.txt`, katalogi `S/` (atrapa), `T/`, `Tm/`, `T3/` (flaga testowa), `OLD3/` (pusty), `T4/`, oraz `error_log` (8 linii `PHP Warning: PHP Startup: session.gc_divisor must be greater than 0`, to samo ostrzeżenie co w CHAT-T-209). Brak `.sql`, `.tar.gz`, nazw z `backup`, `bak`, `kwarantann`. Katalog zostaje do części B i C.

## 9. Uwagi do specyfikacji (recenzja speca)

1. Plik sesji w korzeniu repo to `.sesja_CDK` (prefiks `CDK`, niewersjonowany), a numeracja zadań to `CHAT-T`. Projekt w pliku się zgadza, więc wykonałem zadanie.
2. KROK 2 mówi „zamiast jednej zmiennej DIAG dwie”. W strażniku tunelu zdefiniowałem tylko `STATE_DIR`, bo `SCRIPTS_DIR` nie miałby żadnego użycia (shellcheck SC2034, martwa zmienna). Ścieżka skryptu jest w komentarzu i we wzorze crona.
3. W `railway_monitor.php` nazwa `$DIAG` została jako alias `$STATE_DIR` (spec dopuszcza „`$DIAG`/`$STATE_DIR`”). Wartości `_diag` nie ma.
4. T2: pierwszy przebieg dał fałszywe FAIL przez lukę w mojej liście dozwolonych, opisane w tabeli. Poprawiłem listę, nie skrypty.
5. T3b (wejście cronowe z flagą dedup w katalogu testowym) dołożony ponad spec, bo T3 sprawdza tylko gałąź dry-run, a cron 07:05 idzie drugą zaszytą ścieżką.
6. T4 dostał trzy podmiany zabezpieczające (`KEY`, `REMOTE`, `LISTEN_PORT`) i fałszywy `ALERT_ENV_FILE`, żeby kopia nie mogła dotknąć żywego tunelu ani czytać `.env`.
7. Do części C: linia crona 79 woła `/opt/cpanel/ea-php84/root/usr/bin/php` (SAPI cli). W KROKU 9 pkt 2 podmieniamy tylko ścieżkę skryptu i przekierowania, binarkę zostawiamy.
8. Do części B: proponuję w KROKU 6 dodatkowy test `require` z nowego miejsca bez startu monitora: `/usr/local/bin/ea-php84 -r 'require "/home/divezone/scripts/chat/railway_summary_mail.php"; var_dump(function_exists("railway_summary_send"), RAILWAY_SUMMARY_STATE_DIR);'`. Domknąłby lukę NIESPRAWDZONE z sekcji 6 przed aktywacją. Decyzja architekta.

## 10. Znaleziska poboczne

- Sentinel nie pilnuje żadnego kodu poza czterema drzewami w `public_html`: ani dzisiejszego `~/_diag`, ani `~/scripts/embeddings/`, ani przyszłego `~/scripts/chat/`. Kod uruchamiany z crona poza `public_html` nie ma kontroli integralności. Do oceny projektu Security, nie tu.
- `~/logs` ma tryb 700, więc `~/logs/divechat_railway` (750 wg KROKU 6) i tak będzie niedostępny dla innych kont. Bez wpływu na zadanie.

## 11. Plan części B i C

Po pierwszym „deployuj” (część B, nieaktywna): pomiar warunków wejścia (okna zakazane, brak zrzutów i mtr w toku, jeden monitor = pidfile, tunel 1826869, brak nowych katalogów, md5 crona i 3 linie `_diag`), kopia do `~/_claude_files/chat/backup/CHAT-T-210_20261221/` z kontrolą md5, `mkdir -m 750 ~/scripts/chat ~/logs/divechat_railway`, wysyłka 4 skryptów plik po pliku (`.sh` 755, `.php` 644, md5 = repo, `bash -n`, `ea-php84 -l`), `cp -p` trzech plików stanu tunelu (pid żywego tunelu sprawdzony w `/proc`), dry-run maila z nowego miejsca (`noop:no-log`), dwa prawdziwe maile testowe ALARM i POWRÓT z tagiem, kontrola `~/_diag` i deskryptorów tunelu. STOP-2. Po drugim „deployuj” (część C): przełączenie linii crona strażnika tunelu z zapisanego pliku po `mv` `railway_tunnel_ssh.out` i odświeżeniu kopii stanu, 3 minuty weryfikacji bez restartu tunelu. Potem mail 07:05 i wyłączenie guarda monitora w cronie, `kill -TERM` monitora 462344, `mv -n` stanu z manifestem i licznikami per wzorzec, przywrócenie guarda na nowej ścieżce, 5 minut weryfikacji jednego monitora z `~/scripts/chat`, dry-run maila D-1, dokumenty (`CLAUDE.md`, `_docs/44`, `_docs/46`, `_docs/21`), raport końcowy.

## 12. Commit

- HEAD przed `485a51580fa76bcc06881f4809ef821fc6d15152`, commit części A `16dd19cf00fc9d4295491f618af816e67321b447` (`CHAT-T-210 backend: skrypty railway na SCRIPTS_DIR i STATE_DIR, bez _diag (ADR-143)`), 6 plików: 4 skrypty, `_docs/21_STATUS_PROJEKTU.md`, ten raport. `git diff --cached --summary` bez `mode change` (tylko `create mode 100644` raportu), `git ls-files -s` obu `.sh` po commicie 100755. Drzewo HEAD 983 pliki. POTWIERDZONE.
- Push: `git rev-list HEAD..origin/main --count` = 0, `git push` OK, `origin/main` = `16dd19c`. POTWIERDZONE.
- Ten wpis z hashem idzie osobnym commitem `docs(CHAT-T-210): ...`.


# CZĘŚĆ B (KROK 5-7), „deployuj” Karola 2026-12-21 09:12

Przygotowanie nieaktywne. Crontab, procesy i pliki w `~/_diag` nietknięte (sekcja 17). Repo na starcie części B: HEAD = `origin/main` = `a94dd4fb757e592599463a9764e6e1651e80e871`, 0 zaległych, cztery skrypty bez zmian względem commitu części A (md5 jak w sekcji 5). POTWIERDZONE.

## 13. Warunki wejścia (KROK 5), pomiar 09:12:43 CET

| Warunek | Zmierzone | Wynik |
|---|---|---|
| 1. zegar poza 06:55-07:10 i 19:25-19:45 | 09:12:43 CET | spełniony |
| 2. brak `flock -x -w 600`, `mtr --report`, `ping -c 15` | `ps` pusty | spełniony |
| 2. `smarthost_pending.json` = `[]` | `[]` | spełniony |
| 2. `railway_tunnel_alert.state` zaczyna się `0 0 0` | `0 0 0 2026-12-21 0` | spełniony |
| 3. jeden monitor, PID = pidfile | 1 proces, 462344, start 2026-12-18 12:08:11, pidfile 462344 (osobne wywołanie `ssh`, bez self-match) | spełniony |
| 3. tunel | `127.0.0.1:14368`, jeden ssh PID 1826869 = `railway_tunnel.pid` | spełniony |
| 4. nowe katalogi nie istnieją | oba `No such file or directory` | spełniony |
| 4. wolne miejsce co najmniej 1,5 GB | 169 250 848 kB (ok. 161 GB) | spełniony |
| 5. md5 crontaba, 3 linie `_diag` | `418b6ec5c69fabd3ea3f6e65dcae3b64`, linie 79, 82, 144 (bez przesunięć) | zapisane |

Wszystkie POTWIERDZONE.

Kopia: `~/_claude_files/chat/backup/CHAT-T-210_20261221/` (nie istniała, `mkdir -p`). Zawiera `crontab_przed.txt` (tylko na serwerze, nie wypisywany, po utworzeniu tryb zawężony z 664 do 600, bo zawiera tokeny z crona), 4 skrypty z `~/_diag`, `railway_monitor.pid`, `railway_tunnel.pid`, `railway_tunnel.state`, `railway_tunnel_alert.state` (`cp -p`), `ps_monitor_tunel.txt` (`ps -o pid,lstart,etime,args -p 462344,1826869` i linia `ss`), `md5.txt`. md5 kopii = md5 źródeł dla wszystkich 9 pozycji (crontab `418b6ec5…`, skrypty jak w sekcji 1, `railway_monitor.pid` `80d76a76…`, `railway_tunnel.pid` `60ded91c…`, `railway_tunnel.state` `8f727912…`, `railway_tunnel_alert.state` `9b6fab65…`). POTWIERDZONE. Znacznik do KROKU 6 pkt 6: `~/_claude_files/chat/CHAT-T-210/marker_krok5`, 09:12:56.

## 14. Katalogi i skrypty (KROK 6 pkt 1-3)

- `mkdir -m 750 ~/scripts/chat ~/logs/divechat_railway`: oba `750 divezone:divezone`. Próba zapisu `touch .t210_probe` w obu OK. Pliki próbne przeniesione `mv` do katalogu roboczego (`probe_scripts_chat`, `probe_logs_divechat_railway`) zamiast `rm` (reguła globalna NIGDY `rm`). Oba katalogi po próbie puste. POTWIERDZONE.
- Wysyłka. Pierwsza próba `rsync -e 'ssh -p 5739' -t --perms --chmod=755 ...` padła od razu: `rsync: --chmod=755: invalid argument`. Lokalny `rsync` to openrsync (protokół 29), którego `man` podaje literał `755` jako poprawny, a binarka go odrzuca. Nic nie zostało przesłane (katalog pusty, POTWIERDZONE). Druga próba: `rsync -e 'ssh -p 5739' -t --perms <plik> divezone@...:/home/divezone/scripts/chat/<plik>`, plik po pliku, bez `-a`, bez `--delete`. `--perms` przenosi tryb źródła, a ten sprawdziłem przed wysyłką (`stat`: `.sh` 755, `.php` 644).
- Na serwerze: `stat -c %a` `railway_tunnel_guard.sh` 755, `railway_monitor_guard.sh` 755, `railway_monitor.php` 644, `railway_summary_mail.php` 644. md5 = repo (`1b6d3e9d…`, `a2cea163…`, `81ea0b2d…`, `545a0ff9…`). `bash -n` OK obu, `/usr/local/bin/ea-php84 -l` `No syntax errors` obu. POTWIERDZONE.
- `ea-php84 -l` uruchomiony z `cd ~/scripts/chat` zostawił tam `error_log` (234 B, 2 linie `PHP Startup: session.gc_divisor must be greater than 0`, 09:13:30). Mój artefakt, przeniesiony `mv` do `~/_claude_files/chat/CHAT-T-210/error_log_scripts_chat_krok6`. W `~/scripts/chat` zostały wyłącznie 4 skrypty. POTWIERDZONE.
- `cp -p` z `~/_diag` do `~/logs/divechat_railway/`: `railway_tunnel.pid`, `railway_tunnel.state`, `railway_tunnel_alert.state` (pliki docelowe wcześniej nie istniały). md5 kopii = md5 źródeł dla 3 z 3. Nowy plik pid zawiera 1826869, `kill -0` OK, `/proc/1826869/cmdline` zawiera `-i /home/divezone/.ssh/id_ed25519_railway_tunnel ` (`grep -q`, klucz niewypisywany), `ss` pokazuje ten PID na nasłuchu. POTWIERDZONE.

## 15. Dry-run maila i test wczytania przez monitor (KROK 6 pkt 4 i dodatek architekta)

Dry-run z nowego miejsca bez argumentu katalogu, binarką z linii crona 79, w środowisku crona:

```
env -i PATH=/usr/bin:/bin HOME=/home/divezone /opt/cpanel/ea-php84/root/usr/bin/php /home/divezone/scripts/chat/railway_summary_mail.php --dry-run 20261220
[DRY-RUN] doba 2026-12-20 | katalog /home/divezone/logs/divechat_railway | status=noop:no-log
rc=1
```

Katalog = `~/logs/divechat_railway`, `noop:no-log` (katalog stanu nie ma jeszcze logu doby). Bez wysyłki, bez flagi. POTWIERDZONE.

Dodatek (decyzja architekta po sekcji 9 pkt 8). Moja propozycja z części A (`ea-php84 -r 'require ...railway_summary_mail.php'`) sprawdzałaby tylko plik maila, a nie to, skąd wczytuje go monitor, więc jej nie użyłem. Metoda:
- Harness `require_harness.php` (w katalogu roboczym, md5 `e94aaaf84b34b9d4242021b687702455`) czyta bajty WGRANEGO `~/scripts/chat/railway_monitor.php` od początku do linii `require $SCRIPTS_DIR . '/railway_summary_mail.php';` włącznie (linie 1-83) i tylko ten wycinek wykonuje (`eval`, po zdjęciu `<?php` i `declare(strict_types=1)`).
- Przed wykonaniem bramka: w tokenach KODU wycinka (`token_get_all` bez komentarzy i docblocków) nie może być `Config::load`, `PDO`, `pgProbe`, `cleanupProbe`, `wlog(`, `file_put_contents`, `shell_exec`, `mail(`, `fopen`, `while (true)`, `exec(`, `stream_socket_client`. W wycinku są tylko `ini_get`/`set_time_limit`, przypisania `$BASE`, `$SCRIPTS_DIR`, `$STATE_DIR`, `$DIAG`, `require` autoloadera vendora (6 plików `autoload_files.php`: polyfille i definicje funkcji) i `require` maila. `Config::load`, czyli odczyt `.env`, stoi dopiero w linii po wycinku. Blok CLI maila nie odpala, bo `$argv[0]` to harness, a nie plik maila.
- Pierwszy przebieg harnessa: bramka sprawdzała surowy tekst i zatrzymała się (`STOP: wycinek zawiera 'pgProbe', nie wykonuje`, rc=4) na docblocku monitora, który opisuje `pgProbe` słownie. Nic się nie wykonało. Poprawka: bramka na tokenach kodu. Wycinek bez zmian.
- Kryterium PASS: lista `get_included_files()` zawiera dokładnie jeden plik maila i jest to `/home/divezone/scripts/chat/railway_summary_mail.php`, `railway_summary_send` jest zdefiniowana, `$DIAG` = `/home/divezone/logs/divechat_railway`.

| Test | Plik | Oczekiwane | Zmierzone | Wynik |
|---|---|---|---|---|
| R1 | wgrany `~/scripts/chat/railway_monitor.php` | mail z `~/scripts/chat`, funkcja zdefiniowana | `wczytany plik maila: /home/divezone/scripts/chat/railway_summary_mail.php`, `railway_summary_send: zdefiniowana`, `RAILWAY_SUMMARY_STATE_DIR=/home/divezone/logs/divechat_railway`, `DIAG (katalog stanu)=/home/divezone/logs/divechat_railway`, `### WYNIK: PASS`, rc=0 | PASS |
| R1 | mutant: kopia monitora w `CHAT-T-210/S2/`, jedna podmiana `$SCRIPTS_DIR` na `S2` (katalog bez maila) | błąd wczytania | rc=255, `error_log`: `PHP Fatal error: Uncaught Error: Failed opening required '/home/divezone/_claude_files/chat/CHAT-T-210/S2/railway_summary_mail.php'` | mutant OBLAŁ (oczekiwane) |

Po obu przebiegach `find ~/logs/divechat_railway ~/scripts/chat ~/_diag -newer marker_require`: pusto. Zero zapisu do stanu produkcyjnego i nowego. Harness uruchamiany `env -i PATH=/usr/bin:/bin`, `/usr/local/bin/ea-php84` (CLI), cwd = katalog roboczy. POTWIERDZONE.

## 16. Test alertu z nowego miejsca (KROK 6 pkt 5)

Wzór z CLAUDE.md (akapit alertu CHAT-T-196) i CHAT-T-208 sekcja 3.5. Osobny stan `~/logs/divechat_railway/test_alert_T210.state` (wcześniej nie istniał), wyjście do `~/_claude_files/chat/CHAT-T-210/krok6_alert_test.log`, żeby nowy `railway_tunnel_guard.log` został pusty do aktywacji. Środowisko `env -i PATH=/usr/bin:/bin HOME=/home/divezone`, prawdziwy `sendmail` i adres z `.env`.

```
[tunnel-guard] 2026-12-21 09:15:10 alert: ALARM wyslany do adresu z .env, sendmail rc=0, mail 1/6 dnia 2026-12-21: tunel Railway NIE DZIALA od 0 min [TEST-CHAT-T-210]
[tunnel-guard] 2026-12-21 09:15:14 alert: POWROT wyslany do adresu z .env, sendmail rc=0, mail 2/6 dnia 2026-12-21: tunel Railway WROCIL po 1 min [TEST-CHAT-T-210]
```

- Tematy: `[DiveChat] tunel Railway NIE DZIALA od 0 min (divezonededyk.smarthost.pl) [TEST-CHAT-T-210]` i `[DiveChat] tunel Railway WROCIL po 1 min (divezonededyk.smarthost.pl) [TEST-CHAT-T-210]`. Stan testowy po ALARM `... 1 2026-12-21 1`, po POWRÓT `0 0 0 2026-12-21 2`. `sendmail rc=0` dla obu. POTWIERDZONE.
- **Odstępstwo od autoryzacji:** zlecenie mówiło o tagu `[TEST CHAT-T-210]` ze spacją, a ja użyłem `[TEST-CHAT-T-210]` z łącznikiem. Powód: przekazanie przez niecytowaną zmienną powłoki, w której spacja rozbiłaby argument. Tag nadal jednoznacznie oznacza test, ale to nie jest dosłowna forma ze zlecenia.
- Doręczenie do skrzynki NIESPRAWDZONE: `/var/log/exim_mainlog` (`mailnull:mail`, 640) i `/var/log/maillog` (root, 600) są nieczytelne dla konta `divezone`. Potwierdzenie odbioru dwóch maili należy do Karola.
- Treść maili: linie „Ostatnia linia .../railway_tunnel_ssh.out” i „Ostatnie 10 wpisow .../railway_tunnel_guard.log” wskazują pliki w `~/logs/divechat_railway`, których jeszcze nie ma, więc są puste. Po KROKU 8 będą wypełnione. WYWNIOSKOWANE z kodu `alert_context()` i z T4 w części A.
- `md5 ~/_diag/railway_tunnel_alert.state` przed i po: `9b6fab65733bf988ffcdc052ec5e8e08` (bez zmian). Kopia w nowym katalogu też `9b6fab65…`. POTWIERDZONE.
- Deskryptory tunelu 1826869: fd 0-4 (`/dev/null`, `/dev/null`, `2 -> /home/divezone/_diag/railway_tunnel_ssh.out`, `socket:[350543006]`, `socket:[350541198]`) identyczne przed testem, po teście i w 4 próbkach co 5 s (09:15:23-09:15:38). `fd 5 -> socket` pojawia się i znika z innym i-węzłem przy każdym wystąpieniu (418710498, 418938807, 418950950). WYWNIOSKOWANE: przejściowe kanały klientów tunelu, niezależne od testu (strażnik w trybie testu kończy się przed sondą).
- Test utworzył w `~/logs/divechat_railway/` plik `railway_tunnel_guard.lock` (pusty, blok `exec 9>` stoi przed trybem testu) i `test_alert_T210.state`. Oba zostają: lock przejmie aktywny strażnik w KROKU 8, plik testowy nie jest czytany przez produkcję.

## 17. `~/_diag` i cron po KROKU 6 (KROK 6 pkt 6), pomiar 09:15:51 CET

`find ~/_diag -newer marker_krok5 -type f` (znacznik 09:12:56):
- `railway_tunnel_guard.lock` 09:15:01, pisarz: produkcyjny strażnik tunelu z crona (`exec 9>` co minutę),
- `railway_monitor_guard.lock` 09:15:01, pisarz: produkcyjny guard monitora z crona (`exec 9>` co minutę),
- `railway_monitor_20261221.log` 09:15:51, pisarz: produkcyjny monitor 462344.

Każdy plik ma znanego pisarza, innych zmian brak. `ls -A ~/_diag | wc -l` = 1004 (bez zmian). md5 crontaba `418b6ec5c69fabd3ea3f6e65dcae3b64`, linie `_diag` 79, 82, 144 (bez zmian). `alert.state` `0 0 0 2026-12-21 0`. Monitor 462344 = pidfile, tunel 1826869 = pidfile na nasłuchu. Ostatnie wpisy `guard.log` (2026-12-18 12:08:12) i `railway_tunnel_guard.log` (2026-12-17 00:30:45) sprzed zadania. POTWIERDZONE.

## 18. Utworzone na serwerze w części B

- `~/scripts/chat/` (750): `railway_tunnel_guard.sh` (755), `railway_monitor_guard.sh` (755), `railway_monitor.php` (644), `railway_summary_mail.php` (644). Nieaktywne, cron ich nie woła.
- `~/logs/divechat_railway/` (750): `railway_tunnel.pid`, `railway_tunnel.state`, `railway_tunnel_alert.state` (kopie `cp -p`), `railway_tunnel_guard.lock` (pusty, z testu alertu), `test_alert_T210.state` (stan testu alertu).
- `~/_claude_files/chat/backup/CHAT-T-210_20261221/`: kopia z sekcji 13 (10 plików, `crontab_przed.txt` 600).
- `~/_claude_files/chat/CHAT-T-210/` (dopisane do części A): `marker_krok5`, `marker_require`, `probe_scripts_chat`, `probe_logs_divechat_railway`, `require_harness.php`, `S2/railway_monitor.php` (mutant), `krok6_alert_test.log`, `krok6_fd_przed.txt`, `error_log_scripts_chat_krok6`, oraz dopisane linie w `error_log` (ostrzeżenia startowe PHP i fatal mutanta R1).

## 19. Rozbieżności i znaleziska (część B)

1. `rsync --chmod=755` w openrsync na Macu nie działa, mimo że `man` to opisuje. KROK 6 pkt 2 speca zakładał ustawienie trybu przy transferze. Zadziałało `--perms` z kontrolą `stat` źródła przed wysyłką i `stat -c %a` po. Kandydat na pułapkę w `_docs/44` (dowód: komunikat `rsync: --chmod=755: invalid argument`, openrsync protokół 29), do decyzji architekta w KROKU 10.
2. Tag maili testowych `[TEST-CHAT-T-210]` zamiast `[TEST CHAT-T-210]` (sekcja 16).
3. `php -l` albo dowolny PHP uruchomiony z cwd `~/scripts/chat` zostawia tam `error_log`, bo ten PHP ma względny `error_log` i ostrzeżenie startowe `session.gc_divisor`. Cron i guard startują z `HOME`, więc w pracy produkcyjnej to nie wystąpi (WYWNIOSKOWANE). Przy ręcznych pracach w tym katalogu: uruchamiać PHP z innego cwd.
4. Do części C (KROK 8 pkt 5): w `~/logs/divechat_railway/` już jest `railway_tunnel_guard.lock` z mtime 09:15 z testu, więc kryterium „mtime odświeżany co minutę” trzeba mierzyć względem czasu przełączenia crona, a nie samego istnienia pliku.

## 20. Commit części B

- HEAD przed `a94dd4fb757e592599463a9764e6e1651e80e871`, commit raportu części B `5705fef3cd8024cbed31009badfcce790e35590a`, jeden plik (ten raport), bez zmiany trybu. Drzewo HEAD 983 pliki. POTWIERDZONE.
- Push: `git rev-list HEAD..origin/main --count` = 0, `git push` OK, `origin/main` = `5705fef`. POTWIERDZONE.
- Ten wpis z hashem idzie osobnym commitem `docs(CHAT-T-210): ...`.

═══ CHAT-T-210 · BACKEND · STOP-2 ═══
