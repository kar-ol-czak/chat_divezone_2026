═══ CHAT-T-210 · BACKEND · przeniesienie ~/_diag (karta Chat - 172, część 3) ═══
Repo: /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 (z maszyny wirtualnej: /Volumes/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026)
Liczba kroków: 11 (KROK 0..10). Trzy części, dwie bramki STOP (ADR-089), każda otwierana OSOBNYM słowem „deployuj" od Karola (wznowienie tego samego uruchomienia przez `--resume`):
- CZĘŚĆ A, KROK 0..4: repo i piaskownica, zero zapisu na produkcji. Kończy STOP-1.
- CZĘŚĆ B, KROK 5..7: po pierwszym „deployuj". Przygotowanie NIEAKTYWNE: katalogi, kopie skryptów, test maila i alertu. Cron, procesy i pliki w `~/_diag` nietknięte. Kończy STOP-2.
- CZĘŚĆ C, KROK 8..10: po drugim „deployuj". Aktywacja: zmiana crona i przeniesienie stanu. Niekompletny prompt to błąd, nie podstawa do kontynuacji.

# KONTEKST
ADR-143 (decyzje Karola 260c, 261b, 262a). CHAT-T-209 wdrożone i zweryfikowane 2026-12-19 (guard monitora pod flock, jeden monitor). Rekonesans: `_reports/CHAT-T-208_rekonesans-diag.md` (zweryfikowany przez architekta), raport `_reports/CHAT-T-209_flock-guard-monitora.md`. Cel: skrypty produkcyjne z `~/_diag` do `~/scripts/chat/`, logi i pliki stanu do `~/logs/divechat_railway/`. Resztki czatu do kwarantanny w osobnym zadaniu (CHAT-T-211), nie tu.
Zmierzone przez architekta 2026-12-21 08:52 CET: 1 monitor (PID 462344 = pidfile), tunel ssh PID 1826869, md5 crontaba `418b6ec5c69fabd3ea3f6e65dcae3b64`, guard md5 `245936831caccf321d7f60100fa50a2c`, alert.state `0 0 0`, `~/_diag` 1004 pozycje. Jeśli pomiar się różni od tego w KROKU 5, zmierz od nowa i opisz.
Fakty z rekonesansu, które to zlecenie uwzględnia (WSZYSTKIE zweryfikowane):
- Strażnik tunelu znajduje swój ssh WYŁĄCZNIE przez plik pid. Pusty nowy `PIDFILE` przy żywym tunelu zabija go i stawia nowy (kilka sekund przerwy). Dlatego nowy `railway_tunnel.pid` musi zawierać `1826869` ZANIM cron przełączy się na nowy skrypt.
- Brak katalogu dla przekierowania crona: bash 4.4 NIE uruchamia polecenia (strażnik nie wystartuje, błąd idzie do poczty crona co minutę). Brak katalogu dla `LOCKFILE` w strażniku tunelu: cichy `exit 0` (karta Chat - 179, tu nie naprawiasz). Katalogi docelowe muszą istnieć i być zapisywalne PRZED zmianą crona.
- Żywy ssh pisze stderr do i-węzła `railway_tunnel_ssh.out`. `~/_diag`, `~/scripts`, `~/logs`, `~/_claude_files` są na jednym systemie plików, więc `mv` to rename i ssh pisze dalej do przeniesionego pliku. Nie `cp`+`rm`.
- Monitor PHP ma `$DIAG` w pamięci i zaszyty `require $DIAG.'/railway_summary_mail.php'`. Nie trzyma otwartego logu doby (zapis `file_put_contents` po ścieżce). Przeniesienie plików bez restartu monitora rozbiłoby log doby na dwa pliki, więc restart jest konieczny.
- `railway_summary_mail.php` ma OSOBNĄ zaszytą ścieżkę w wejściu CLI (cron 07:05) i domyślną w trybie dry-run (`$argv[3] ?? ...`). Sama zmiana linii crona nie wystarczy.
- Dedup maila dobowego: `mail_sent_YYYYMMDD.flag` w katalogu stanu. Puste flagi w nowym katalogu w oknie 07:00-07:06 dałyby drugi mail.
- Okna zakazane (zegar serwera CET): 06:55-07:10 (digest), 19:25-19:45 (baseline mtr z ponowieniem), każdy epizod Railway (`railway_tunnel_alert.state` pierwsze trzy pola różne od `0 0 0`), każdy zrzut incydentu w toku.

# NIE RUSZASZ
- plików w `~/_diag` poza opisanymi w KROKACH 8-9, cudzych plików w `_diag` (`keyhits_20261119.txt`, `dbq_h52.php`, `dump_rollback_h52.php`: karty Security - 176 i Sklep - 177), resztek czatu (to CHAT-T-211)
- tunelu ssh (PID 1826869) i procesu monitora poza KROKIEM 9, `.env`, sekretów (wartości KEY, TOKEN, PASS, SECRET, DATABASE_URL, EMAIL oraz parametrów `token=` w adresach crona i `MAILTO` maskujesz w KAŻDYM wypisie, `crontab -l` w całości NIGDY nie wypisujesz, tylko md5 i pojedyncze linie 79, 82, 144 po numerze)
- `railway_tunnel_guard.sh`: tylko zmiana ścieżek (cichy `exit 0` przy `exec 9>` to karta Chat - 179, osobne zadanie)
- ADR-ów (ADR-141 dostanie notę od architekta po weryfikacji), `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `standalone/config/routes.php`, plików `??`
- `git add .`, `git stash`, `--autostash`, `git pull --rebase`
- komendy `pkill -f` i `crontab -e` (edycja crona wyłącznie z zapisanego pliku, patrz KROK 8)
SSH: `ssh -p 5739 divezone@divezonededyk.smarthost.pl`, każde polecenie osobnym `ssh`, bez zagnieżdżonych heredoców. Składnię własnych narzędzi (`flock`, `rsync`, `crontab`) czytasz z `--help` lub pliku przed użyciem, nie z pamięci.

# KROK 0. Odczyt lokalny
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    git fetch -q
    git rev-list HEAD..origin/main --count
    git status --short
Gdy > 0: `git merge --ff-only origin/main`. Przeczytaj: ADR-143 w `_docs/10_decyzje_projektowe.md`, ADR-141 (procedura wycofania), w `CLAUDE.md` akapity o strażniku tunelu, alercie (CHAT-T-196) i guardzie monitora (CHAT-T-209), w `_docs/44` PUŁAPKI, oraz CAŁE 4 skrypty w `_docs/scripts/` (`railway_tunnel_guard.sh`, `railway_monitor_guard.sh`, `railway_monitor.php`, `railway_summary_mail.php`). Przed edycją sprawdź `git ls-files -s` i `stat` trybów (guard monitora i tunelu: 100755). Gdy `git diff --summary` któregokolwiek z 4 plików pokazuje zmianę trybu lub treści od innej sesji: STOP, raport. Do raportu: HEAD przed i po.

# KROK 1. Audyt ścieżek (odczyt)
1. W 4 skryptach wypisz KAŻDE wystąpienie `/home/divezone/` i `$DIAG` z cytatem fragmentu (nie samym numerem linii) i klasą: skrypt, stan lub log, komentarz, zewnętrzne (binarki, klucz ssh, `.env`, `sendmail`). Lista jest podstawą KROKU 2 i testu ścieżek w KROKU 3.
2. Sentinel (read-only): czy `~/security` pilnuje `~/scripts/` lub `.sh` (grep po listach ścieżek i reguł w konfiguracji, bez czytania sekretów). Wynik w raporcie: PILNUJE, NIE PILNUJE albo NIEUSTALONE. Przy PILNUJE nowe pliki w `~/scripts/chat/` wywołają alert i wymagają deklaracji operatora (blok do raportu, nie robisz jej sam).
3. `~/scripts/` i `~/logs/`: właściciel, tryby, `df -P` (miejsce na ok. 600 MB logów), czy `~/scripts/embeddings/` ma wzorzec uruchamiania z crona do skopiowania.

# KROK 2. Edycja 4 skryptów w repo
Zamiast jednej zmiennej `DIAG` dwie: `SCRIPTS_DIR=/home/divezone/scripts/chat` (kod: skrypty wykonywalne i `require` maila) i `STATE_DIR=/home/divezone/logs/divechat_railway` (pliki stanu, pid, lock, flagi, logi, incydenty, baseline, `smarthost_*`, `monitor_nohup.out`, logi dobowe). Każde użycie `DIAG` przypisz do jednej z nich według klasy z KROKU 1. Zasady:
1. `railway_tunnel_guard.sh`: `PIDFILE`, `STATEFILE`, `LOCKFILE`, `SSH_OUT`, `ALERT_STATE` (domyślna), `GUARD_LOG` i porównanie w trybie testu (`"$STATE_DIR/railway_tunnel_alert.state"`) w `STATE_DIR`. Komentarz z linią crona zaktualizuj.
2. `railway_monitor_guard.sh`: `SCRIPT` w `SCRIPTS_DIR`, `PIDFILE`, `OUT`, `LOCKFILE`, glob logów `"$STATE_DIR"/railway_monitor_*.log` w `STATE_DIR`. Zachowaj `flock`, `-E 10`, `9>&-` i głośny `BLAD blokady` z CHAT-T-209 bez zmian.
3. `railway_monitor.php`: `$DIAG` rozdziel na `$SCRIPTS_DIR` (tylko `require $SCRIPTS_DIR.'/railway_summary_mail.php'`) i `$DIAG`/`$STATE_DIR` (reszta). Nazwy zmiennych w PHP wybierz tak, by diff był czytelny, ale NIE zostawiaj ścieżki `_diag` jako domyślnej wartości nigdzie.
4. `railway_summary_mail.php`: DWIE zaszyte ścieżki (domyślna dry-run `$argv[3] ?? ...` i wejście CLI `railway_summary_send('/home/divezone/_diag', ...)`) na `STATE_DIR`. Komunikaty i docblock zaktualizuj.
5. Nagłówki z wzorem linii crona: nowe ścieżki (skrypt w `~/scripts/chat/`, log przekierowania w `~/logs/divechat_railway/`).
6. Żadnych innych zmian logiki, progów, wzorców `pgrep`/`pkill` (zostaje `railway_monitor\.php`, bez katalogu), kodów wyjścia. `bash -n`, `php -l` (lokalnie jeśli jest, na serwerze `ea-php84` w KROKU 3), `shellcheck` jeśli jest zainstalowany (porównaj z liczbą ostrzeżeń sprzed zmiany).
Po edycji: `grep -n '_diag' <4 pliki>` ma zwrócić WYŁĄCZNIE komentarze historyczne z jawnym oznaczeniem (np. „do 2026-12-21 ścieżka _diag, CHAT-T-210"), żadnego kodu wykonywalnego.

# KROK 3. Testy w piaskownicy na serwerze (zero dotykania produkcji)
Katalog roboczy: `~/_claude_files/chat/CHAT-T-210/`. Obowiązuje ZAKAZ uruchamiania produkcyjnych wzorców `pkill -9 -f "railway_monitor\.php"` i `pgrep -f "railway_monitor\.php"` (zabiłyby produkcyjny monitor lub zobaczyły go). Kopie testowe robisz `sed` z jawną listą podmian, pokazujesz `diff` kopii względem źródła (tylko te podmiany) i PRZED uruchomieniem bramka `grep -c 'railway_monitor\\.php' <kopia>` = 0 (jak w CHAT-T-209 KROK 3, patrz `_reports/CHAT-T-209_flock-guard-monitora.md` sekcja 4 jako wzór metody: atrapa `railway_monitor_t209stub.php`, `env -i`, sprzątanie wyłącznie `kill <PID>` własnych procesów).
Wymagane testy, każdy z wynikiem OCZEKIWANYM i zmierzonym, oraz mutantem, który MUSI oblać:
- T1 (rozdział katalogów, guard monitora): dwa katalogi testowe `S` (skrypty) i `T` (stan). Nowy guard startuje atrapę z `S`, a pidfile, log i `monitor_nohup.out` powstają w `T`. Dowód: `/proc/<pid>/cmdline` zawiera ścieżkę z `S`, w `S` brak plików stanu, `find S -newer <znacznik>` pusty poza skryptem. Mutant: guard z `SCRIPT` w `STATE_DIR` (zła zmienna) NIE znajdzie atrapy i ma oblać.
- T2 (audyt ścieżek): skrypt wypisujący wszystkie ścieżki bezwzględne z 4 skryptów po edycji i porównujący je ze zbiorem dozwolonych (nowe katalogi, `.env`, klucz ssh, binarki systemowe). Mutant: wersje z HEAD (stare skrypty) zawierają `_diag` i MUSZĄ oblać.
- T3 (mail dobowy, ścieżka domyślna): `railway_summary_mail.php` w trybie dry-run BEZ argumentu katalogu na pustym katalogu `T` wypisuje katalog domyślny. OCZEKIWANE: ścieżka z `STATE_DIR` (w piaskownicy po podmianie `sed` stałej na `T`) i status bez wysyłki. Mutant: wersja z HEAD z podmienioną starą stałą na inny katalog wypisze stary katalog i ma oblać. Najpierw przeczytaj w pliku, jakie argumenty i jaki format wyjścia ma dry-run.
- T4 (strażnik tunelu, ścieżki): kopia nowego `railway_tunnel_guard.sh` w trybie testu alertu z `STATE_DIR` w piaskownicy, `SENDMAIL` podmieniony na atrapę zapisującą treść do pliku (przeczytaj w skrypcie, jak mail jest wysyłany, i jak ustawić atrapę bez zmiany logiki). OCZEKIWANE: pliki stanu powstają WYŁĄCZNIE w katalogu testowym, atrapa dostaje ALARM po CISZA z `ALERT_AFTER_S=0` i POWRÓT po OK. Mutant: odmowa trybu testu, gdy `ALERT_STATE` jest domyślny (to zabezpieczenie, nie błąd), pokaż że działa po zmianie ścieżki.
- T5: `bash -n`, `php -l` na serwerze (`ea-php84`), `shellcheck` (porównanie).
Po testach: brak procesów atrapy, produkcja bez zmian (te same PID-y monitora i tunelu, md5 crontaba bez zmian, `~/_diag` bez nowych plików poza tym, co tworzy produkcyjny cron).

# KROK 4. Commit, push, STOP-1
    git status --short
    git add _docs/scripts/railway_tunnel_guard.sh _docs/scripts/railway_monitor_guard.sh _docs/scripts/railway_monitor.php _docs/scripts/railway_summary_mail.php _docs/21_STATUS_PROJEKTU.md _reports/CHAT-T-210_przeniesienie-diag.md
    git diff --cached --summary
`git diff --cached --summary` NIE MOŻE pokazać `mode change` (tryby skryptów `.sh` w indeksie 100755). Commit: `CHAT-T-210 backend: skrypty railway na SCRIPTS_DIR i STATE_DIR, bez _diag (ADR-143)`. Wpis w `_docs/21` NA GÓRZE. Push: `git fetch -q`, `git rev-list HEAD..origin/main --count`: 0 to push, > 0 to `git merge --ff-only origin/main` i push.
Raport części A (`_reports/CHAT-T-210_przeniesienie-diag.md`, etykiety POTWIERDZONE, WYWNIOSKOWANE, NIESPRAWDZONE): HEAD, lista ścieżek z KROKU 1, wynik Sentinela, diff 4 skryptów, tabela testów (mutanty oblały, nowe przeszły), stan produkcji zmierzony TERAZ read-only (PID-y, md5 crontaba, tunel, alert.state, liczba pozycji `_diag`), plan części B i C w jednym akapicie. Potem STOP: „STOP-1, czekam na deployuj". Na serwerze w części A piszesz wyłącznie w `~/_claude_files/chat/CHAT-T-210/`.

# CZĘŚĆ B. WYŁĄCZNIE PO PIERWSZYM „deployuj" (wznowienie). Przygotowanie NIEAKTYWNE: cron, procesy i pliki w `~/_diag` nietknięte.

# KROK 5. Warunki wejścia i kopia
Każdy warunek zmierz, wpisz do raportu, przy niespełnionym STOP (nic nie zmieniasz):
1. Zegar serwera (CET) poza 06:55-07:10 i 19:25-19:45.
2. `ps -eo pid,args | grep -E '[f]lock -x -w 600|[m]tr --report|[p]ing -c 15'` puste. `~/_diag/smarthost_pending.json` = `[]`. `railway_tunnel_alert.state` zaczyna się `0 0 0`.
3. Jeden monitor (`ps -eo pid,lstart,args | grep '[r]ailway_monitor\.php'`, nie `pgrep -f` w zdalnym poleceniu) i jego PID = `railway_monitor.pid`. Tunel: `ss -ltnp` pokazuje 127.0.0.1:14368 z jednym ssh, zapisz PID.
4. `~/scripts/chat/` i `~/logs/divechat_railway/` NIE istnieją (jeśli istnieją i są niepuste: STOP). Wolne miejsce co najmniej 1,5 GB.
5. md5 `crontab -l` zapisz (do porównań w KROKU 8 i 9). `crontab -l | grep -n _diag` ma dać dokładnie 3 linie (przed zmianami to linie 79, 82, 144, numery mogą się przesunąć, wtedy zapisz aktualne i opisz).
Kopia: `~/_claude_files/chat/backup/CHAT-T-210_$(date +%Y%m%d)/` z: `crontab -l` (plik zostaje wyłącznie na serwerze, nie wypisujesz go), 4 skrypty z `~/_diag` (obecne wersje produkcyjne), `railway_monitor.pid`, `railway_tunnel.pid`, `railway_tunnel.state`, `railway_tunnel_alert.state`, zrzut `ps` monitora i tunelu, `md5.txt`. Sprawdź md5 kopii względem źródeł.

# KROK 6. Katalogi, skrypty, testy na nowym miejscu (bez aktywacji)
1. `mkdir -m 750 ~/scripts/chat ~/logs/divechat_railway`. Potwierdź zapis (plik próbny `touch` i usunięcie własnego pliku próbnego).
2. Wyślij 4 skrypty z repo do `~/scripts/chat/` (jeden `rsync` plik po pliku, bez `--delete`, bez katalogu, składnia z `rsync --help`, port 5739). Tryby: `.sh` 755, `.php` 644. Na serwerze `bash -n`, `ea-php84 -l`, `md5sum` = repo, `stat -c %a`. Nie `rsync -a` z drzewa o trybie 644.
3. Skopiuj (`cp -p`, NIE `mv`) `railway_tunnel.pid`, `railway_tunnel.state`, `railway_tunnel_alert.state` z `~/_diag` do `~/logs/divechat_railway/`. Potwierdź: plik pid zawiera PID żywego tunelu i `/proc/<pid>/cmdline` zawiera klucz ssh (sprawdź `grep -q`, bez wypisywania klucza).
4. Dry-run maila z nowego miejsca BEZ argumentu katalogu (składnię przeczytaj z pliku): wypisany katalog ma być `~/logs/divechat_railway`, status bez wysyłki (`noop:no-log` jest poprawny, bo katalog stanu jest jeszcze pusty). Pokaż wyjście.
5. Test alertu z nowego miejsca wzorem z CLAUDE.md (akapit alertu CHAT-T-196) i `_reports/CHAT-T-208_rekonesans-diag.md` sekcja 3.5: `ALERT_TEST_PROBE=CISZA ALERT_AFTER_S=0 ALERT_STATE=<osobny plik w katalogu stanu> ALERT_SUBJECT_TAG='[TEST CHAT-T-210]' ~/scripts/chat/railway_tunnel_guard.sh`, potem `ALERT_TEST_PROBE=OK` z tym samym osobnym stanem. To wysyła DWA prawdziwe maile testowe (ALARM i POWRÓT) z tagiem testowym na adres z `.env`. Nowy `LOCKFILE` jest w nowym katalogu, więc nie koliduje z produkcyjnym strażnikiem. Po teście: `railway_tunnel_alert.state` w `_diag` bez zmian (md5 przed i po), `ls -l /proc/<pid tunelu>/fd` bez zmian.
6. Nic nie zmieniaj w crontabie. Po KROKU 6 `~/_diag` ma mieć te same pliki co przed (poza zapisami produkcyjnego crona: logi dobowe, guard.log itp.). Pokaż `find ~/_diag -newer <znacznik z KROKU 5> -type f` z oceną, czy każdy plik ma znanego pisarza.

# KROK 7. Raport części B i STOP-2
Dopisz do raportu: pomiary z KROKÓW 5-6 z etykietami, wyjście dry-run, potwierdzenie obu maili testowych (temat z tagiem, bez adresu i treści sekretów), listę katalogów i plików utworzonych na serwerze. Commit raportu (`docs(CHAT-T-210): ...`, `git add` per ścieżka, push według reguły z KROKU 4). Potem STOP: „STOP-2, czekam na deployuj". Nie zaczynasz KROKU 8.

# CZĘŚĆ C. WYŁĄCZNIE PO DRUGIM „deployuj" (wznowienie). Aktywacja.

# KROK 8. Strażnik tunelu: przełączenie
1. Warunki z KROKU 5 pkt 1-3 zmierz od nowa. Dodatkowo: ostatnie wpisy `railway_tunnel_guard.log` pokazują zdrową sondę, brak epizodu.
2. Odśwież kopie: `cp -p` trzech plików stanu tunelu do `~/logs/divechat_railway/` (nadpisanie), potwierdź md5 równe źródłom i PID = żywy tunel.
3. `mv ~/_diag/railway_tunnel_ssh.out ~/logs/divechat_railway/railway_tunnel_ssh.out` (jeśli plik docelowy już istnieje: STOP). Potwierdź `ls -l /proc/<pid tunelu>/fd/2`: wskazuje nowy plik.
4. Zmiana crona. Okno: sekundy 10-40 danej minuty (strażnik zdrowej ścieżki trwa ułamek sekundy). Kolejność w jednym poleceniu bez przerw: `crontab -l > <plik_przed>` (w katalogu roboczym zadania), md5 pliku MUSI równać się md5 z KROKU 5 (inna sesja mogła zmienić cron: wtedy STOP i opis), zbuduj `<plik_po>` zamieniając WYŁĄCZNIE linię strażnika tunelu (skrypt w `~/scripts/chat/`, przekierowanie `>> /home/divezone/logs/divechat_railway/railway_tunnel_guard.log 2>&1`), `diff` pokazuje dokładnie jedną zmienioną linię (linię przed wypisaniem sprawdź `grep -c -i 'token\|secret\|key'` = 0, inaczej maskuj), `crontab <plik_po>`, `crontab -l | md5sum` = md5 `<plik_po>`. NIE `crontab -e`.
5. Weryfikacja 3 minuty: `ss` nadal pokazuje ten sam PID tunelu, nowy `railway_tunnel_guard.lock` w `~/logs/divechat_railway/` ma mtime odświeżany co minutę, stary lock w `_diag` ma mtime stojący, nowy `railway_tunnel_guard.log` zawiera wpisy sond OK i ZERO wpisów `restart`, `railway_tunnel_alert.state` w nowym katalogu = md5 starego, `GET https://chat.divezone.pl/api/health` = 200, tunel ssh żyje, stderr ssh nadal idzie do nowego `railway_tunnel_ssh.out`.
6. Gdy cokolwiek z pkt 5 nie przejdzie: rollback strażnika (sekcja ROLLBACK) i raport, nie przechodzisz do KROKU 9.

# KROK 9. Monitor i mail dobowy: przeniesienie stanu
Kolejność jest istotna: guard nie może wystartować nowego monitora na pustym stanie, a stary guard nie może wskrzesić starego monitora.
1. Warunki z KROKU 5 pkt 1-3 od nowa (w tym brak zrzutów incydentu i baseline w toku, `smarthost_pending.json` = `[]`).
2. Zmiana crona nr 1 (metoda jak w KROKU 8 pkt 4, md5 `<plik_przed>` = md5 aktualnego crona, inaczej STOP): linia 07:05 (mail) na `~/scripts/chat/railway_summary_mail.php` z przekierowaniem `>> /home/divezone/logs/divechat_railway/cron_fallback.log 2>&1` ORAZ linia guarda monitora ZAKOMENTOWANA (prefiks `#CHAT-T-210 wylaczony na czas przenosin: ` plus oryginał). Diff = dokładnie te dwie linie.
3. Poczekaj do końca bieżącej minuty i potwierdź, że nie działa żaden proces guarda monitora (`ps`). Zapisz PID monitora i PID z pidfile (muszą się zgadzać, inaczej STOP). `kill -TERM <PID>`, po 5 s `kill -0`, `kill -KILL` tylko dla żywego (PHP nie ma tu obsługi sygnałów, TERM kończy od razu). Potwierdź zero procesów `railway_monitor.php` i zero `flock -x -w 600`, `mtr --report`, `ping -c 15`.
4. Przenieś stan z `~/_diag` do `~/logs/divechat_railway/` przez `mv -n` (bez nadpisywania). Wszystko, co nie jest wymienione w pkt 5, zostaje. Przenosisz: `railway_monitor_*.log`, `incident_*.txt` (BEZ `.lock`), `mtr_baseline_*.txt` (BEZ `.lock`), `mail_sent_*.flag`, `smarthost_mail_*.count`, `smarthost_sent_*.list`, `smarthost_pending.json`, `mtr_retry_*.done` (jeśli są), `railway_monitor.pid`. Zapisuj `manifest_mv.txt` (nazwy przeniesionych plików) w katalogu roboczym. Licz przed i po per wzorzec (liczba plików i bajty muszą się zgadzać, wynik w raporcie). Historyczne logi przenieś pod nazwą z sufiksem, żeby nie zderzyć się z nowymi plikami: `guard.log`, `cron_fallback.log`, `monitor_nohup.out`, `railway_tunnel_guard.log` jako `<nazwa>.pre_T210`.
5. Zostają w `~/_diag` (bez ruszania, to materiał dla CHAT-T-211 i rollbacku): 4 stare skrypty i ich `.bak*`, `*.lock`, trzy oryginalne pliki stanu tunelu, `railway_tunnel_ssh.out` już przeniesiony w KROKU 8, `error_log`, `t134/`, `crontab.bak_*`, cudze pliki (`keyhits_*`, `*_h52.php`).
6. Zmiana crona nr 2 (ta sama metoda): linia guarda monitora PRZYWRÓCONA i wskazująca `~/scripts/chat/railway_monitor_guard.sh` z przekierowaniem `>> /home/divezone/logs/divechat_railway/guard.log 2>&1`. Diff = ta jedna linia względem stanu po zmianie nr 1.
7. Weryfikacja co najmniej 5 minut po starcie: dokładnie 1 proces `railway_monitor.php`, `/proc/<pid>/cmdline` zawiera `/home/divezone/scripts/chat/railway_monitor.php`, PID = `railway_monitor.pid` w `~/logs/divechat_railway/`, w logu doby w NOWYM katalogu pojawiła się linia `# START` i kolejne linie (tempo ok. 11 na minutę, dwie próbki co 60 s), w nowym `guard.log` wpis `proces martwy ... restart` z jednym PID, `find ~/_diag -newer <znacznik z początku KROKU 9> -type f` pusty poza plikami opisanymi w KROKU 9 pkt 5 (każdy nowy plik w `_diag` oznacza nieznanego pisarza: wypisz go), tunel ten sam PID, `api/health` 200, `railway_tunnel_alert.state` bez zmian, md5 crontaba równe `<plik_po>` z KROKU 9 pkt 6.
8. Mail dobowy: dry-run `railway_summary_mail.php` z nowego miejsca BEZ argumentu katalogu dla doby D-1 (składnia z pliku): katalog = `~/logs/divechat_railway`, pokrycie logu i liczba incydentów D-1 rozsądne i zgodne z `find` po przeniesionych plikach. Nie wysyłasz maila. Architekt sprawdzi `~/error_log` po 06:00 UTC następnej doby: oczekiwana dokładnie jedna linia `digest mail status=sent` (i `skip:flag-exists` z cron_fallback.log po 07:05).
9. Gdy cokolwiek z pkt 7 nie przejdzie: rollback monitora (sekcja ROLLBACK) i raport.

# KROK 10. Dokumenty, commit, raport końcowy
1. `CLAUDE.md`: zaktualizuj akapity o strażniku tunelu, alercie (CHAT-T-196), guardzie monitora (CHAT-T-209), „Wycofanie (ADR-141)" (w tym `kill $(cat ~/logs/divechat_railway/railway_tunnel.pid)`) i czytelniku `DATABASE_URL_DIRECT`, oraz każdy inny akapit z `_diag` (grep). Historię opisuj jawnie („do 2026-12-21 `~/_diag`").
2. `_docs/44` (13 trafień `_diag`) i `_docs/46` (2 trafienia): ścieżki aktualne, historia z adnotacją. Dopisz pułapki z dowodem: (a) nowy `PIDFILE` strażnika tunelu musi zawierać żywy PID przed przełączeniem, (b) brak katalogu przekierowania crona = polecenie się nie uruchamia, (c) `mv` na tym samym FS zachowuje deskryptor ssh, (d) kolejność zmian crona dla monitora (guard nie może wskrzesić starego ani nowego na pustym stanie).
3. `_docs/21` NA GÓRZE. ADR-141 NIE edytujesz (nota architekta).
4. Raport końcowy w `_reports/CHAT-T-210_przeniesienie-diag.md`: pomiary KROKÓW 5-9 z etykietami, tabela przeniesień (wzorzec, przed, po), stan `~/_diag` po przenosinach (liczba i klasy pozostałych pozycji, lista nowych plików w `_diag`, jeśli jakieś), lista zmian crona (tylko numery linii i diff zmienionych linii), rozbieżności względem speca (traktuj jak recenzję speca), znaleziska poboczne osobno.
5. Commit tylko tych plików (`git add` per ścieżka, `git diff --cached --summary` bez zmiany trybu), `docs(CHAT-T-210): ...`, push według reguły z KROKU 4.

# ROLLBACK
- Strażnik tunelu (KROK 8): `crontab -l | md5sum` musi równać się md5 `<plik_po>` (inaczej STOP), potem `crontab <plik_przed>`, `mv ~/logs/divechat_railway/railway_tunnel_ssh.out ~/_diag/railway_tunnel_ssh.out`. Stare pliki stanu tunelu w `_diag` są nietknięte, PID w nich jest żywy, więc stary strażnik od razu kontynuuje bez restartu tunelu. Potwierdź `ss` i alert.state.
- Monitor (KROK 9): przywróć `<plik_przed>` z KROKU 9 pkt 2 (po sprawdzeniu md5 bieżącego crona), `kill -TERM` nowego monitora po PID, `mv -n` plików z `manifest_mv.txt` z powrotem do `~/_diag`, nazwy `*.pre_T210` z powrotem do oryginalnych, przywróć `railway_monitor.pid`. Stary guard wskrzesi stary monitor w ciągu minuty. Potwierdź jeden monitor, log doby w `_diag` rośnie, digest dedup (`mail_sent_*.flag` w `_diag`).
- Skrypty i katalogi w `~/scripts/chat/` i `~/logs/divechat_railway/` NIE są usuwane przy rollbacku (nie ma zasady `rm`): zostają nieaktywne, `mv` do kwarantanny po decyzji Karola.

# SPRAWDZENIE KOŃCOWE (Ty, zanim zgłosisz DONE)
Część A: mutanty T1, T2, T3 oblały, nowe przeszły, `git ls-files -s` skryptów `.sh` 100755, brak zmiany trybu w commicie. Część C: jeden monitor z cmdline w `~/scripts/chat/`, jego PID = pidfile w `~/logs/divechat_railway/`, tunel ten sam PID, trzy zmienione linie crona wskazują nowe ścieżki (`crontab -l | grep -c _diag` = 0), nowe pliki w `~/_diag` brak, licznik przeniesionych plików zgodny, `api/health` 200.

═══ CHAT-T-210 · BACKEND · KONIEC ═══
