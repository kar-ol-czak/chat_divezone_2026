═══ CHAT-T-209 · BACKEND · DEPLOYED ═══
raport: _reports/CHAT-T-209_flock-guard-monitora.md

# CHAT-T-209 flock w guardzie monitora, część A (KROK 0-4) i część B (KROK 5-9)

Karta Chat - 172 część 2, ADR-143 (decyzje Karola 260c, 261b, 262a). W tym biegu wykonana wyłącznie część A. Na serwerze zapisy tylko w `~/_claude_files/chat/CHAT-T-209/` (z jednym wyjątkiem opisanym w sekcji 8, plik przeniesiony tam po minucie). Produkcyjny guard, cron, tunel, monitory, `.env` nietknięte (pomiar w sekcji 6).

Etykiety: POTWIERDZONE (zmierzone poleceniem), WYWNIOSKOWANE (wniosek z pomiarów), NIESPRAWDZONE, NIEWYJAŚNIONE.

## 1. HEAD i drzewo (KROK 0)

- HEAD przed: `aaeb756` (`git fetch -q`, `git rev-list HEAD..origin/main --count` = 0, merge niepotrzebny). POTWIERDZONE.
- HEAD po: `c363d9c` (commit części A), potem commit z tym uzupełnieniem raportu (sekcja 9).
- `.sesja_CDK` w korzeniu: `PROJEKT=Chat_dla_klientow_2026`, `PREFIKS=CDK`. Repo zgodne ze zleceniem. Prefiks w pliku sesji (`CDK`) różni się od numeracji zadań (`CHAT-T`) i od katalogu na serwerze (`_claude_files/chat/`). Rozbieżność do decyzji architekta, pracowałem według zlecenia.
- Cudza zmiana trybu: `git diff --summary -- _docs/scripts/railway_monitor_guard.sh` pokazywał `mode change 100755 => 100644`, `git diff --stat` 0 insertions, 0 deletions (treść bez zmian). Wykonane `chmod 755`, po nim `git diff --summary` PUSTE, `git ls-files -s` = `100755`. To jedyna ingerencja w cudzy brud. POTWIERDZONE.
- Pozostałe cudze zmiany (`_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`, pliki `??`) nietknięte.
- Przeczytane: `_docs/44` sekcja PUŁAPKI (wpisy o dwóch przyczynach restartu monitora, self-match `pgrep`, `command -v ea-php84`, `rsync -a` a tryb 755), cały guard z HEAD. W `CLAUDE.md` NIE MA akapitu o guardzie monitora (jest tylko akapit o strażniku tunelu w sekcji „TUNEL DO RAILWAY”). Patrz sekcja 7, uwaga 1.

## 2. Oś czasu incydentu (KROK 1, tylko odczyt)

Okno pomiaru: 2026-12-19 08:33-08:40 CET (zegar serwera). Źródła: `~/_diag/guard.log`, `~/_diag/railway_monitor_20261218.log`, `railway_monitor_2026121{6,7}.log`, `~/_diag/railway_tunnel_guard.log`, `sar -q/-u/-r/-W/-B` z `/var/log/sa/sa17` i `sa18`, `last reboot`, `crontab -l`.

### 2.1 Doba 2026-12-18 (czas CET, log monitora ma kolumny UTC i WAW)

| Czas CET | Zdarzenie | Etykieta |
|---|---|---|
| 11:30-11:40 | Log monitora: 43-44 linie na minutę. Jeden monitor daje ok. 11 na minutę (2026-12-16 12:00: 11 linii). Działały już 4 monitory, rozbite w logu na kilka serii licznika `#22xxx`, `#21xxx` | POTWIERDZONE (liczba linii), WYWNIOSKOWANE (4 procesy) |
| 11:40:01 | sar: load 2,66, blocked 8, `kbavail` 1,78 GB, `%system` 3,7 | POTWIERDZONE |
| 11:43:40-11:43:42 | Ostatnie linie monitorów: `pg_select1` 1959 ms, `github` 10 926 ms, `pg_upsert FAIL`, linia z sondą rozpoczętą 11:43:42 zapisana dopiero o 11:44:17 (kolumna UTC 10:44:17) | POTWIERDZONE |
| 11:44:17-12:08:11 | Żadnej linii w logu monitora (ok. 24 min ciszy) | POTWIERDZONE |
| 11:50 | Próbka sar z 11:50 nie powstała o czasie, zapisana 11:53:11 | POTWIERDZONE |
| 11:53:11 | sar: load 265, runq 45, blocked 73, `kbavail` 245 MB, `%commit` 115, `%system` 64,7, `%iowait` 11, swap 0 (brak swapu w ruchu), `majflt/s` 1467, `pgscand/s` 4,18 mln, `pgpgin/s` 715 tys. Wyczerpana pamięć i bezpośrednie odzyskiwanie stron (thrashing cache) | POTWIERDZONE |
| 11:53:52 | `guard.log`: 4 wpisy `ZAMARCIE wykryte (log stary 230s)` z tym samym `pid=459916` | POTWIERDZONE |
| 11:54:08 | 3 wpisy `proces martwy (log 493s)` z tym samym `pid=460253` | POTWIERDZONE |
| 11:54-12:08 | Monitory wskrzeszone o 11:53-11:54 nie zapisały nawet linii `# START` | POTWIERDZONE |
| 12:00:09 | sar: load 181, blocked 91, `%system` 69, `%iowait` 29,9, `%idle` 0,11 | POTWIERDZONE |
| 12:08:10-12:08:12 | 5 wpisów restartu (`log stary 549s`, `1391s`, `1392s`), 4 linie `# START` w logu, 4 żywe monitory PID 462012, 462303, 462329, 462344 | POTWIERDZONE |
| 12:10:00 | sar: load 46, blocked 0, `kbavail` 9,3 GB (pamięć zwolniona), `%system` jeszcze 68,8 | POTWIERDZONE |
| 12:20:00 | sar: load 0,06, `%idle` 96,8. Koniec epizodu | POTWIERDZONE |
| 12:30 | Log monitora: 44 linie na minutę (4 monitory) | POTWIERDZONE |

### 2.2 Doba 2026-12-17

| Czas CET | Zdarzenie | Etykieta |
|---|---|---|
| 00:10:01 | sar: load 4,8 (normalnie) | POTWIERDZONE |
| 00:20 | Brak próbki sar (kolejna dopiero 00:30:35) | POTWIERDZONE |
| 00:30:35 | sar: load 305, blocked 60 | POTWIERDZONE |
| 00:30:41-00:30:45 | Strażnik tunelu: `ZAMARCIE albo CEL MILCZY`, restart ssh, nowy PID 1826869 (ten tunel działa do dziś) | POTWIERDZONE |
| 00:33:24-00:33:25 | `guard.log`: 4 wpisy restartu (2 × `pid=1828064`, `pid=` puste, `pid=1828339`) | POTWIERDZONE |
| 2026-12-17 12:00 | Log monitora: 41 linii na minutę, czyli od tej nocy działały ok. 4 monitory | POTWIERDZONE (liczba), WYWNIOSKOWANE (liczba procesów) |

### 2.3 Wnioski

- Oba okna z seriami restartów pokrywają się z epizodami wyczerpania pamięci serwera (load 265-305, dziesiątki procesów zablokowanych, bezpośrednie odzyskiwanie stron, opóźnione próbki sar). POTWIERDZONE jako zbieżność w czasie.
- Kilka guardów kończących się w tej samej sekundzie z identycznym wiekiem logu (4 × `230s`) wskazuje, że guardy z kolejnych minut utknęły w zamrożonym systemie albo cron uruchomił je z opóźnieniem naraz, a po odblokowaniu wszystkie zobaczyły ten sam stan i każdy wskrzesił monitor. WYWNIOSKOWANE. Logu crona (`/var/log/cron`) nie czytałem, konto nie ma do niego dostępu (NIESPRAWDZONE).
- Co zjadło pamięć serwera o 11:44 i 00:20: NIEWYJAŚNIONE. W crontabie konta w oknie 11:45-12:08 nie ma zadania wyjątkowego (co minutę: oba guardy i `metrics_push.sh`, co 5 min: skaner `HOT`, kolejki SMS, `dzmetacapi`, `nadajnik.py`, co 10 min: `dzgalframe` x2, 12:00: `cron_editorial_picks_expire`, `triage --send-queue`, `fbpromo`). Proces spoza konta (serwer współdzielony) nie jest widoczny. Zegar nie skakał: `last reboot` ostatni 2026-10-22, `uptime` 57 dni.
- Artefakt logu: identyczne `pid=` w kilku wpisach to skutek `$(cat "$PIDFILE")` czytanego po wyścigu. Odtworzone w T1 (5 wpisów `pid=1939921` przy 6 różnych procesach). `guard.log` zaniża więc liczbę monitorów. POTWIERDZONE.

## 3. Zmiana guarda (KROK 2)

Plik `_docs/scripts/railway_monitor_guard.sh`, md5 nowej wersji `245936831caccf321d7f60100fa50a2c`, tryb 100755.

```diff
@@ nagłówek
 # Idempotentny: proces zyje I log swiezy (<60s) -> nic nie rob.
+# CHAT-T-209: caly guard dziala pod flock (railway_monitor_guard.lock w $DIAG). Drugi guard,
+#   ktory zastanie blokade zajeta, konczy sie exit 0 bez wpisu. Blad samej blokady = wpis
+#   "BLAD blokady" w guard.log i exit 1. Monitor startuje z 9>&- (nie dziedziczy blokady).
 # Cron co 1 min:
@@ po STALE_S, przed now=$(date +%s)
+# --- CHAT-T-209: blokada, jeden guard naraz ---
+# (komentarz z powodem: incydent 2026-12-18, cichy exit 0 w railway_tunnel_guard.sh, CHAT-T-208 sekcja 3.2)
+LOCKFILE="$DIAG/railway_monitor_guard.lock"
+FLOCK=/usr/bin/flock
+LOCK_BUSY_RC=10   # flock -E: kod "zajete", poza zakresem kodow bledow flocka (sysexits 64-78)
+if [ ! -x "$FLOCK" ]; then
+    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: brak $FLOCK -> exit 1"
+    exit 1
+fi
+if ! exec 9>"$LOCKFILE"; then
+    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: nie mozna otworzyc $LOCKFILE -> exit 1"
+    exit 1
+fi
+"$FLOCK" -n -E "$LOCK_BUSY_RC" 9
+lock_rc=$?
+if [ "$lock_rc" -eq "$LOCK_BUSY_RC" ]; then
+    exit 0   # inny guard trzyma blokade: on zrobi robote, ten milczy
+fi
+if [ "$lock_rc" -ne 0 ]; then
+    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: flock rc=$lock_rc na $LOCKFILE -> exit 1"
+    exit 1
+fi
@@ start monitora
-nohup "$PHP" "$SCRIPT" >> "$OUT" 2>&1 &
+# CHAT-T-209: 9>&- zamyka deskryptor blokady w monitorze (komentarz z powodem)
+nohup "$PHP" "$SCRIPT" >> "$OUT" 2>&1 9>&- &
```

Pełny diff: `git show <commit z sekcji 9> -- _docs/scripts/railway_monitor_guard.sh`.

- Składnia flocka przeczytana z `/usr/bin/flock --help` na serwerze (util-linux 2.32.1): `-n` nonblock, `-E, --conflict-exit-code <number>`, forma `flock [options] <file descriptor number>`. POTWIERDZONE.
- Kod „zajęte” = 10, bo domyślny kod konfliktu (1) i kody błędów flocka (np. 65 przy złym deskryptorze, zmierzone) nie mogą się z nim pokryć.
- `exec 9>` bez `2>/dev/null`: komunikat basha o błędzie otwarcia trafia do `guard.log` obok wpisu `BLAD blokady` (przekierowanie przy `exec` byłoby trwałe i wyciszyłoby stderr całego guarda).
- Bez zmian: progi, `pgrep`, `pkill`, ścieżki, zdrowa ścieżka, linia crona w nagłówku.
- `bash -n`: OK. `shellcheck` 0.12.0: nowa wersja 1 uwaga `SC2012 (info)` na `ls -1t` przy wyborze najnowszego logu. Ta sama uwaga jest w wersji z HEAD (sprzed zmiany), zmiana nie dodała ostrzeżeń. POTWIERDZONE.

## 4. Testy w piaskownicy (KROK 3)

Katalog `~/_claude_files/chat/CHAT-T-209/`. Kopie robione lokalnie `sed` z czterema podmianami (`DIAG=`, `STALE_S=60` na `5`, `railway_monitor\.php` w `pgrep` i `pkill` na `railway_monitor_t209stub\.php`, `SCRIPT`), wysłane `scp -p`, md5 lokalne = serwer dla wszystkich 8 plików. `diff` kopii względem źródła: tylko te podmiany (dla `guard_new.sh` i `guard_old.sh` po 5 zmienionych linii: `DIAG`, `SCRIPT`, `STALE_S`, `pgrep`, `pkill`). Mutanty pochodne: `guard_new_bez9.sh` (różnica wyłącznie `9>&-`), `guard_new_t4.sh` (różnica wyłącznie `LOCKFILE` w nieistniejącym katalogu), `guard_mut_t4.sh` (blok blokady zastąpiony wzorem z `railway_tunnel_guard.sh`: `exec 9>` bez kontroli i `flock -n 9 || exit 0`), `guard_new_t4b.sh` (`FLOCK=/bin/false`), `guard_new_t4c.sh` (`FLOCK=/brak/flock`).

Bramka przed uruchomieniem, `grep -c 'railway_monitor\\.php'`: wszystkie kopie testowe 0, kontrola dodatnia na źródłach `src_new.sh` = 2, `src_old.sh` = 2. Jedyne wystąpienia `_diag` w kopiach to linia komentarza z wpisem crona. Produkcyjnego wzorca nie uruchomiłem.

Wszystkie guardy uruchamiane `env -i PATH=/usr/bin:/bin HOME=$HOME` (środowisko crona), `< /dev/null`. Atrapy usuwane wyłącznie `kill <PID>` własnych procesów.

| Test | Wersja | Oczekiwane | Zmierzone | Wynik |
|---|---|---|---|---|
| T1 | stara (mutant) | więcej niż 1 atrapa | 6 atrap (PID 1939913, 1939914, 1939917, 1939918, 1939921, 1939928), 6 wpisów, pidfile zna 1939928 | mutant OBLAŁ (oczekiwane) |
| T1 x5 | stara (mutant) | więcej niż 1 | 5 rund: 6/6/6/6/6 atrap, po 6 wpisów | mutant OBLAŁ 5/5 |
| T2 | nowa | dokładnie 1 atrapa, 1 wpis restartu, 5 uruchomień cicho | 1 atrapa (1940164 = pidfile), 1 wpis `proces martwy (log 600s) -> restart`, wszystkie 6 uruchomień rc=0 | PASS |
| T2 x5 | nowa | 1 atrapa, 1 wpis | 5 rund: 1/1/1/1/1 atrapa, po 1 wpisie | PASS 5/5 |
| T3 | nowa | fd atrapy bez locka, zamrożona atrapa wykryta | `/proc/1940164/fd`: 0,1,2,3 (brak `railway_monitor_guard.lock`). Po `kill -STOP` i 7 s: wpis `ZAMARCIE wykryte (log stary 7s, proces zyl)`, stary PID nie żyje, nowa atrapa 1940458 = pidfile | PASS |
| T3 | bez `9>&-` (mutant) | atrapa dziedziczy lock, zamarcie niewykryte | `/proc/1940691/fd/9 -> railway_monitor_guard.lock`. Po `kill -STOP` i 8 s (log stary): guard rc=0, zero nowych wpisów, atrapa dalej `T` (zatrzymana). Kontrola: także nowa wersja przeciw tej atrapie rc=0 i 0 wpisów (lock trzymany przez monitor blokuje każdego guarda) | mutant OBLAŁ (oczekiwane) |
| T4 | nowa | `BLAD blokady`, rc=1 | rc=1, wpis `[guard] ... BLAD blokady: nie mozna otworzyc .../brak_katalogu_t209/railway_monitor_guard.lock -> exit 1` plus komunikat basha `No such file or directory` | PASS |
| T4 | wzór tunel guarda (mutant) | cichy exit 0 | rc=0, zero wpisów `[guard]`, monitor NIE wskrzeszony (stan: brak atrapy, log stary), w logu tylko stderr basha i `flock: 9: Bad file descriptor`. `flock -n 9` na zamkniętym fd: rc=65 | mutant OBLAŁ (oczekiwane) |
| T4b | nowa, `FLOCK=/bin/false` | gałąź błędu flocka głośno | rc=1, `BLAD blokady: flock rc=1 na ... -> exit 1` | PASS |
| T4c | nowa, `FLOCK=/brak/flock` | gałąź braku binarki głośno | rc=1, `BLAD blokady: brak /brak/flock -> exit 1` | PASS |
| T5 | nowa | zdrowa ścieżka: rc=0, brak wpisu, ten sam PID | atrapa 1941432, log świeży (mtime 08:38:18, guard 08:38:19), guard rc=0, linie logu przed=1 po=1, PID po = 1941432 | PASS |

Po testach: `ps` bez procesów `t209stub` (0), produkcja bez zmian (sekcja 6). POTWIERDZONE.

Zawartość katalogu roboczego `~/_claude_files/chat/CHAT-T-209/` (zostaje do kwarantanny w CHAT-T-210): kopie `guard_new.sh`, `guard_old.sh`, `guard_new_bez9.sh`, `guard_new_t4.sh`, `guard_new_t4b.sh`, `guard_new_t4c.sh`, `guard_mut_t4.sh`, źródła `src_new.sh`, `src_old.sh` (tryb 644, nieuruchamiane), atrapa `railway_monitor_t209stub.php`, logi testów `guard_T*.log`, `guard_R_*.log`, `T2_rc.txt`, pidfile z testów `*.pid`, `railway_monitor_20261219.log` (log atrapy), `railway_monitor_guard.lock` (pusty), `monitor_nohup.out` (pusty), `error_log` (90 linii ostrzeżenia startowego PHP, sekcja 8), `krok1_okno_monitora.txt` (wycinek logu monitora z KROKU 1). Brak plików `.sql`, `.tar.gz`, `backup`, `bak`, `kwarantann`.

## 5. Commit i push (KROK 4)

Opis w sekcji 9.

## 6. Stan produkcji zmierzony teraz (read-only, 2026-12-19 08:36:53 i 08:39:07 CET)

- Monitory (`ps -eo pid,lstart,args | grep '[r]ailway_monitor\.php'`), identyczne w obu pomiarach, przed i po testach:
  - 462012 `Fri Dec 18 12:08:11 2026`
  - 462303 `Fri Dec 18 12:08:11 2026`
  - 462329 `Fri Dec 18 12:08:11 2026`
  - 462344 `Fri Dec 18 12:08:12 2026`
- `~/_diag/railway_monitor.pid` = 462344.
- `ss -ltnp | grep 14368`: `127.0.0.1:14368`, `users:(("ssh",pid=1826869,fd=4))`, ssh 1826869 start `Thu Dec 17 00:30:41 2026`.
- `~/_diag/railway_tunnel_alert.state`: `0 0 0 2026-12-19 0`.
- `crontab -l | md5sum`: `418b6ec5c69fabd3ea3f6e65dcae3b64` (08:33 i 08:39, równe).
- `~/_diag`: 994 pliki (`find -maxdepth 1 -type f`), 995 pozycji (`ls -A`).
- `~/_diag/railway_monitor_guard.lock`: nie istnieje (oczekiwane, stara wersja go nie tworzy).
- Produkcyjny guard: md5 `412a8c51fe881c024cb0b87274f08689` = wersja z HEAD `aaeb756` (`src_old.sh`), tryb 755, mtime 2026-09-14.
- Ostatni wpis `guard.log`: 2026-12-18 12:08:12 (od tej pory zdrowa ścieżka).
- `GET https://chat.divezone.pl/api/health` (z cache-busterem): HTTP 200, 0,36 s.
- Tempo logu monitora: 44 linie na minutę (12:30 2026-12-18), wobec 11 przy jednym monitorze (2026-12-16).
Wszystko POTWIERDZONE.

## 7. Uwagi do specyfikacji (recenzja speca)

1. KROK 0 każe przeczytać, a KROK 9 uzupełnić „akapit o guardzie monitora” w `CLAUDE.md`. Takiego akapitu nie ma, jest tylko akapit o strażniku tunelu. Przed częścią B architekt musi wskazać miejsce (nowy akapit albo dopisek w sekcji „TUNEL DO RAILWAY”).
2. Wpis w `_docs/44` „`rsync -a` na `~/_diag/railway_monitor_guard.sh` WYŁĄCZA guarda: repo ma plik `644`” jest nieaktualny wobec HEAD: `git ls-files -s` daje 100755. 644 było tylko w cudzej zmianie trybu w drzewie roboczym. Ryzyko `rsync -a` zostaje dla każdego, kto ma w drzewie tryb 644. Do korekty w KROKU 9 albo osobno.
3. Spec przewiduje `flock -n` (zajęty = exit 0). Skutek uboczny, świadomie zgodny ze specem: guard, który sam utknie (np. w kolejnym thrashingu pamięci), blokuje wszystkie następne aż do własnego końca, bez wpisu w logu. Dziś to i tak lepsze niż N monitorów. Ewentualny limit czasu guarda (`timeout` w linii crona) wymagałby zmiany crona, czyli osobnej decyzji.
4. Plan części B zakłada, że po zabiciu nadmiarowych zostaje proces z pidfile (462344). Jest żywy (sekcja 6), warunek KROKU 8 pkt 1 dziś spełniony.

## 8. Znaleziska poboczne i odstępstwa

- ODSTĘPSTWO (moje): w KROKU 1 zapisałem wycinek logu monitora do `/dev/shm/t209_win.txt` na serwerze, czyli poza katalogiem testowym. Po ok. minucie przeniesiony `mv` do `~/_claude_files/chat/CHAT-T-209/krok1_okno_monitora.txt`, `/dev/shm/t209_win.txt` już nie istnieje (POTWIERDZONE `ls`).
- ODSTĘPSTWO (moje): przy odczycie `crontab -l` maska objęła tylko zmienne `KEY/TOKEN/PASS/SECRET/DATABASE_URL/EMAIL=`, nie objęła parametrów `token=` w adresach URL ani linii `MAILTO`. Wartości tokenów cronów sklepu (moduły `sensbitinpost`, `pmautochangestate`, `divezone_hades`, `x13pricehistory`, wyszukiwarka PS, `fbpromo`) oraz adres `MAILTO` pojawiły się w wyjściu narzędzia w konsoli tej sesji. Nie trafiły do żadnego pliku, raportu ani commita. Zgodnie z regułą SEKRETY pkt 5 decyzja o rotacji należy do Karola (tokeny dotyczą modułów sklepu, nie czatu). Tokeny w adresach crona leżą też jawnie w `crontab -l` na serwerze.
- Od nocy 2026-12-17 (00:33) działały 4 monitory, nie od 2026-12-18. Incydent 12:08 zastąpił 4 monitory czterema nowymi. POTWIERDZONE (41 i 44 linie na minutę).
- Epizod tunelu 2026-12-17 00:30:45 (`ZAMARCIE albo CEL MILCZY`, restart ssh) przypada na ten sam epizod pamięci (sar 00:30:35 load 305). Restart tunelu mógł mieć przyczynę lokalną, nie po stronie s81 albo Railway. WYWNIOSKOWANE.
- Przyczyna epizodów wyczerpania pamięci (2026-12-17 ok. 00:20-00:35, 2026-12-18 11:44-12:10): NIEWYJAŚNIONE. Kandydat na osobne zadanie albo zgłoszenie do smarthosta.
- `/usr/local/bin/ea-php84` przy każdym starcie pisze `PHP Warning: PHP Startup: session.gc_divisor must be greater than 0` do `error_log` w katalogu bieżącym (90 linii w katalogu testowym). Guard z crona startuje monitor z katalogu domowego, więc te same linie mogą trafiać do `~/error_log`, który architekt ma czytać po digest. NIESPRAWDZONE na produkcji.
- `railway_tunnel_guard.sh`: nieudane `exec 9>` daje cichy `exit 0` (potwierdzone w T4 na mutancie o tym samym wzorcu, `flock` rc=65). Nie poprawiane tu, znalezisko do CHAT-T-210 (zgodnie z KROKIEM 9 pkt 1 b).

## 9. Commit

- `c363d9c` `CHAT-T-209 backend: flock w guardzie monitora, 9>&- dla monitora, glosna awaria blokady (ADR-143)`. Ścieżki dodane per plik: guard, `_docs/21`, ten raport. `git diff --cached --summary` przed commitem: tylko `create mode 100644` raportu, BEZ `mode change`. `git show --stat`: 3 pliki, 221 wstawień, 1 usunięcie. `git ls-tree -r HEAD --name-only | wc -l` = 981. `git ls-files -s` guarda = 100755. POTWIERDZONE.
- Push: `git fetch -q`, `git rev-list HEAD..origin/main --count` = 0, `git push origin main`: `aaeb756..c363d9c`, `origin/main` = `c363d9c`. POTWIERDZONE.
- To uzupełnienie raportu idzie osobnym commitem `docs(CHAT-T-209)` (bez `--amend`).

## 10. Plan części B (po „deployuj”)

Warunki wejścia z KROKU 5 mierzone od nowa (okno czasu poza 06:55-07:10 i 19:25-19:45 CET, brak zrzutów i `mtr` w toku, `smarthost_pending.json` = `[]` i `0 0 0` w stanie alertu, tunel 1826869, monitory 462012, 462303, 462329, 462344 i pidfile 462344 zgodne z sekcją 6), kopia `crontab -l`, obecnego guarda, pidfile i `ps` do `~/_claude_files/chat/backup/CHAT-T-209_<RRRRMMDD>/` z md5, wysyłka jednego pliku pod nazwą tymczasową `railway_monitor_guard.sh.new_t209` w `~/_diag/`, `chmod 755`, `bash -n`, md5 = repo (`245936831caccf321d7f60100fa50a2c`), podmiana `mv -f`, weryfikacja przez 2-3 minuty (lock powstaje i jego mtime rośnie, zero nowych linii w `guard.log`, md5 crontaba bez zmian), następnie `kill -TERM` po PID-ach trzech nadmiarowych monitorów (462012, 462303, 462329, jeśli pomiar się nie zmieni), po 3 s `kill -0` i `kill -KILL` tylko dla żywych, pomiar tempa logu przed i po (oczekiwane z ok. 44 do ok. 11 linii na minutę), `api/health`, stan alertu, tunel, potem dokumenty z KROKU 9 i raport końcowy.

Część A zakończyła się STOP przed wdrożeniem guarda. Karol autoryzował wdrożenie słowem „deployuj” 2026-12-19 ok. 08:58 CET, razem z korektami architekta do KROKU 9 (uwagi 1 i 2 z sekcji 7).

# CZĘŚĆ B (KROK 5-9)

Okno pracy na serwerze: 2026-12-19 08:58:19-09:04:32 CET (zegar serwera).

## 11. Warunki wejścia (KROK 5), pomiar 08:58:19 CET

| Warunek | Zmierzone | Wynik |
|---|---|---|
| Okno czasu poza 06:55-07:10 i 19:25-19:45 CET | 08:58:19 CET | spełniony |
| Brak `flock -x -w 600`, `mtr --report`, `ping -c 15` w `ps` | lista pusta | spełniony |
| `smarthost_pending.json` = `[]` | `[]` | spełniony |
| `railway_tunnel_alert.state` zaczyna się `0 0 0` | `0 0 0 2026-12-19 0` | spełniony |
| Tunel `127.0.0.1:14368`, PID z części A, jeden ssh | `ssh,pid=1826869`, 1 proces ssh tunelu | spełniony |
| Monitory i pidfile zgodne z częścią A | 462012, 462303, 462329, 462344, pidfile 462344 | spełniony |

Wszystko POTWIERDZONE. Crontab md5 `418b6ec5c69fabd3ea3f6e65dcae3b64`.

Kopia `~/_claude_files/chat/backup/CHAT-T-209_20261219/`:

| Plik | md5 kopii | md5 źródła |
|---|---|---|
| `crontab.txt` | `418b6ec5c69fabd3ea3f6e65dcae3b64` | `crontab -l` `418b6ec5c69fabd3ea3f6e65dcae3b64` |
| `railway_monitor_guard.sh` (tryb 755) | `412a8c51fe881c024cb0b87274f08689` | `~/_diag/railway_monitor_guard.sh` `412a8c51fe881c024cb0b87274f08689` |
| `railway_monitor.pid` | `80d76a7626829570d162c8de3cd45b4d` | `~/_diag/railway_monitor.pid` `80d76a7626829570d162c8de3cd45b4d` |
| `ps_monitory.txt` (4 linie) | `ebd072ebfeeed8cfea3f17b1aeb356f2` | zrzut, bez źródła do porównania |
| `md5.txt` | | |

POTWIERDZONE. `crontab.txt` zawiera tokeny z adresów cronów, leży wyłącznie na serwerze, nie wypisywany.

## 12. Wdrożenie (KROK 6)

- Składnia lokalnego `rsync` sprawdzona `rsync --help` (macOS `openrsync`, protokół 29). Wysyłka bez `-a`/`-p`: `rsync -e 'ssh -p 5739' --itemize-changes <plik> divezone@...:/home/divezone/_diag/railway_monitor_guard.sh.new_t209`, wynik `<f+++++++`, rc=0. Przed wysyłką lokalnie: `git ls-files -s` = 100755, `stat` = 755, md5 lokalny = md5 z HEAD = `245936831caccf321d7f60100fa50a2c`. POTWIERDZONE.
- Na serwerze: `chmod 755`, `bash -n` OK, md5 `245936831caccf321d7f60100fa50a2c` = repo, `stat -c %a` = 755. POTWIERDZONE.
- Podmiana 08:58:43 CET: `mv -f railway_monitor_guard.sh.new_t209 railway_monitor_guard.sh`. Po podmianie md5 `245936831caccf321d7f60100fa50a2c`, tryb 755, plik tymczasowy nie istnieje. `guard.log` przed: 690 linii. Linia crona nietknięta. POTWIERDZONE.

## 13. Weryfikacja guarda (KROK 7)

| Pomiar | Zmierzone | Wynik |
|---|---|---|
| Lock powstał | `railway_monitor_guard.lock` mtime 08:59:01.15, rozmiar 0 (pierwsze uruchomienie crona po podmianie) | PASS |
| mtime rośnie w odstępie 60 s | 08:59:01.15 → 09:00:01.78 (przyrost 60 s), dalej 09:04:01 | PASS |
| `guard.log` zero nowych linii | 690 → 690 (do 09:04:28) | PASS |
| zero `BLAD blokady` | 0 | PASS |
| `crontab -l \| md5sum` | `418b6ec5c69fabd3ea3f6e65dcae3b64` (bez zmian) | PASS |

Wszystko POTWIERDZONE. Rollback nie był potrzebny.

## 14. Jeden proces monitora (KROK 8)

- Pomiar od nowa 09:00:11 (`ps -eo pid,lstart,args | grep '[r]ailway_monitor\.php'`): 462012, 462303, 462329, 462344, pidfile 462344. Zostaje 462344. POTWIERDZONE.
- Tempo przed: log `railway_monitor_20261219.log` 20 554 linie o 09:00:11, 20 596 o 09:01:11, czyli 42 linie na 60 s. POTWIERDZONE.
- Przed zabiciem w tym samym poleceniu: pidfile nadal 462344, każdy z trzech PID-ów ma w `args` ścieżkę `_diag/railway_monitor.php` (bramka, przy niezgodności STOP).
- 09:01:17 `kill -TERM 462012 462303 462329`, rc=0. Po 3 s `kill -0`: wszystkie trzy zakończone po TERM, `kill -KILL` niepotrzebny. `pkill` nie użyty. POTWIERDZONE.
- **Zabite PID-y: 462012, 462303, 462329** (SIGTERM).
- Po: 1 proces 462344 (start `Fri Dec 18 12:08:12 2026`) = pidfile. POTWIERDZONE.
- Tempo po: 20 601 (09:01:26), 20 612 (09:02:26), 20 623 (09:03:26), czyli 11 i 11 linii na 60 s. Przed 42. POTWIERDZONE.
- Log doby świeży: wiek 0 s o 09:04:28, ostatnia linia `#13357 ... 09:04:27 WAW ... railway_tcp OK`. POTWIERDZONE.
- `guard.log` bez nowych wpisów od 09:01:26 do 09:04:28 (ok. 3 min, 690 linii), zero `BLAD blokady`. POTWIERDZONE.
- Tunel: `127.0.0.1:14368`, `ssh,pid=1826869`, start `Thu Dec 17 00:30:41 2026` (ten sam). POTWIERDZONE.
- `railway_tunnel_alert.state`: `0 0 0 2026-12-19 0` (bez zmian). POTWIERDZONE.
- `crontab -l | md5sum`: `418b6ec5c69fabd3ea3f6e65dcae3b64` (bez zmian). POTWIERDZONE.
- `GET https://chat.divezone.pl/api/health`: HTTP 200, 0,49 s. POTWIERDZONE.
- Na digest NIE czekałem (zgodnie z pkt 5). Stan odniesienia w `~/error_log` (tylko liczniki): `digest mail status=sent` w dobie `18-Dec-2026` = 3, w dobie `19-Dec-2026` = 2 (oba jeszcze przy 4 monitorach), `skip:flag-exists` 19-Dec = 2. Architekt po 06:00 UTC 2026-12-20 oczekuje dokładnie jednej linii `sent`. POTWIERDZONE (liczniki).

## 15. Dokumenty (KROK 9, z korektami architekta)

- `CLAUDE.md`: nowy akapit „Guard monitora (CHAT-T-209)” w sekcji „TUNEL DO RAILWAY”, zaraz po „Alert strażnika (CHAT-T-196)”: `flock` na `railway_monitor_guard.lock`, kod zajęte 10, głośny `BLAD blokady` i `exit 1`, reguła `9>&-` przy starcie monitora, dowód działania przez mtime locka, liczenie monitorów przez `ps`, testy w `~/_claude_files/chat/CHAT-T-209/`.
- `_docs/44` sekcja PUŁAPKI: (1) poprawiony wpis o `rsync -a` i trybie 644 (w HEAD 755, 644 było cudzą zmianą trybu w drzewie 2026-12-18, ryzyko dla każdego drzewa z 644, przed wysyłką `git ls-files -s` i `stat`), (2) nowy wpis: proces startowany pod `flock` bez `9>&-` dziedziczy lock i blokuje guarda na całe życie (dowód T3), (3) nowy wpis: nieudane `exec 9>` nie przerywa basha, `flock -n 9` daje 65, w `railway_tunnel_guard.sh` skutkiem jest cichy `exit 0`, ZNALEZISKO do CHAT-T-210 (dowód T4).
- `_docs/21`: wpis 4.46 na górze.
- Commit w sekcji 18.

## 16. Rozbieżności względem specyfikacji (część B)

- Brak rozbieżności w krokach 5-8. Warunki wejścia, kopia, wdrożenie, weryfikacja i redukcja monitorów przebiegły według zlecenia.
- Pkt 5 KROKU 8 zakłada na 2026-12-20 „jedną linię `sent` plus jedną `skip:flag-exists` z crona 07:05”. W dobie 2026-12-19 przy 4 monitorach były 2 linie `skip:flag-exists`, nie wiem, ile z nich pochodzi z crona, a ile z monitorów (NIESPRAWDZONE). Porównując jutro, licz `sent` jako miarę główną.

## 17. Znaleziska poboczne (część B)

- Ostrzeżenie `PHP Startup: session.gc_divisor must be greater than 0` jest w `~/error_log`: 4451 linii łącznie, 11 w dobie 19-Dec-2026 do 09:00 (POTWIERDZONE liczniki). Który proces je pisze (monitor, `railway_summary_mail.php`, inne skrypty PHP z cwd `~`), NIESPRAWDZONE. Szum w pliku, który architekt czyta po digest. Kandydat na osobne zadanie (konfiguracja `ea-php84`, poza czatem).
- Cichy `exit 0` w `railway_tunnel_guard.sh` (sekcja 8 i `_docs/44`): do CHAT-T-210.
- Przyczyna epizodów wyczerpania pamięci serwera (sekcja 2): NIEWYJAŚNIONE, nadal otwarte.

## 18. Ścieżki zostawione na serwerze

- `/home/divezone/_diag/railway_monitor_guard.sh` (nowa wersja, komponent produkcyjny).
- `/home/divezone/_diag/railway_monitor_guard.lock` (pusty plik blokady, nowy, tworzony przez guard).
- `/home/divezone/_claude_files/chat/backup/CHAT-T-209_20261219/` (kopia: `crontab.txt`, `railway_monitor_guard.sh`, `railway_monitor.pid`, `ps_monitory.txt`, `md5.txt`).
- `/home/divezone/_claude_files/chat/CHAT-T-209/` (katalog roboczy testów, zawartość w sekcji 4, zostaje do kwarantanny w CHAT-T-210 zgodnie ze zleceniem, więc go nie usuwam).

## 19. Commit części B

- `36f94ed` `docs(CHAT-T-209): DEPLOYED guard monitora pod flock, ...`: `CLAUDE.md`, `_docs/21`, `_docs/44`, ten raport, dodane per ścieżka. `git diff --cached --summary` pusty (bez zmiany trybu), `git show --stat` 4 pliki, 119 wstawień, 5 usunięć, `git ls-tree -r HEAD --name-only | wc -l` = 981. POTWIERDZONE.
- Push: `git rev-list HEAD..origin/main --count` = 0, `git push origin main`: `4396d0c..36f94ed`. POTWIERDZONE.
- Ten wpis idzie osobnym commitem (bez `--amend`).

## 20. Sprawdzenie końcowe

| Kryterium | Stan |
|---|---|
| Mutanty oblały T1, T3, T4 | tak |
| Nowa wersja przeszła T1-T5 | tak |
| `git ls-files -s` guarda 100755, brak zmiany trybu w commicie | tak (`c363d9c`) |
| md5 guarda prod = repo | `245936831caccf321d7f60100fa50a2c` = repo |
| tryb 755 | tak |
| jeden monitor = pidfile | 462344 |
| md5 crontaba bez zmian | `418b6ec5c69fabd3ea3f6e65dcae3b64` |
| tunel i `/api/health` bez zmian | 1826869, HTTP 200 |

Deklaracja Sentinela: nie dotyczy (wdrożony plik `.sh` w `~/_diag`, nie PHP w monitorowanym drzewie).

═══ CHAT-T-209 · BACKEND · DEPLOYED ═══
