═══ CHAT-T-209 · BACKEND · flock w guardzie monitora i jeden proces monitora (karta Chat - 172, część 2) ═══
Repo: /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 (z maszyny wirtualnej: /Volumes/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026)
Liczba kroków: 10 (KROK 0..9). Część A = KROK 0..4 (repo, testy w piaskownicy, STOP). Część B = KROK 5..9 (serwer, WYŁĄCZNIE po słowie „deployuj" od Karola, to samo uruchomienie wznowione przez `--resume`). Niekompletny prompt to błąd, nie podstawa do kontynuacji.

# KONTEKST
ADR-143 (decyzje Karola 260c, 261b, 262a). Przenosiny `~/_diag` (zadanie CHAT-T-210, później) wymagają czystego punktu wyjścia. Rekonesans CHAT-T-208 (`_reports/CHAT-T-208_rekonesans-diag.md`, zweryfikowany przez architekta przez SSH 2026-12-18) wykazał:
- `_docs/scripts/railway_monitor_guard.sh` nie ma `flock`. Cztery równoległe uruchomienia guarda 2026-12-18 o 12:08:11-12 wskrzesiły 4 monitory (PID 462012, 462303, 462329, 462344). Pidfile zna jeden. `guard.log` ma serie po 4-5 wpisów restartu także 2026-12-18 11:53 i 2026-12-17 00:33.
- Skutek: 3 digesty o 06:00 UTC 2026-12-18 (dedup flagą nie jest atomowy), logi doby 10-12 MB wobec 4,7 MB w październiku.
- Guard rozpoznaje monitor po pidfile LUB `pgrep -f "railway_monitor\.php"`, a przy zamarciu robi `pkill -9 -f "railway_monitor\.php"` (zabija WSZYSTKIE). Zdrowa ścieżka (proces żyje i log świeży) kończy się `exit 0`, więc 4 monitory nigdy same się nie zredukują.
Zadanie robi dwie rzeczy: (1) `flock` w guardzie z poprawnym zachowaniem deskryptora i głośną awarią, (2) po „deployuj" wdrożenie tego jednego pliku i zostawienie dokładnie jednego monitora. NIE zmieniasz żadnych ścieżek `_diag` (to CHAT-T-210) i NIE ruszasz crona.

# NIE RUSZASZ
- crontaba (md5 `crontab -l` przed i po musi być równe), `railway_tunnel_guard.sh`, `railway_monitor.php`, `railway_summary_mail.php`, żadnych ścieżek `_diag` w kodzie
- tunelu ssh (PID 1826869), `.env`, sekretów (wartości kluczy, adresów alarmowych i haseł nie wypisujesz, linie z KEY, TOKEN, PASS, SECRET, DATABASE_URL, EMAIL maskujesz do nazwy zmiennej)
- cudzych zmian w drzewie: `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `standalone/config/routes.php`, plików `??`
- ADR-ów (ADR-143 napisał architekt), `git add .`, `git stash`, `--autostash`, `git pull --rebase` (drzewo jest brudne cudzymi zmianami)
- plików `~/_diag` poza jednym: `railway_monitor_guard.sh` (część B). Procesów poza trzema nadmiarowymi monitorami (część B, po „deployuj")
SSH: `ssh -p 5739 divezone@divezonededyk.smarthost.pl`, każde polecenie osobnym `ssh`, bez zagnieżdżonych heredoców. Składnię `flock` czytasz z `flock --help` NA SERWERZE przed użyciem, nie z pamięci.

# KROK 0. Odczyt lokalny i przygotowanie pliku
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    git fetch -q
    git rev-list HEAD..origin/main --count
    git status --short
Jeśli liczba > 0: `git merge --ff-only origin/main`. Przeczytaj w CLAUDE.md akapit o guardzie monitora, w `_docs/44` sekcję PUŁAPKI (pgrep, SAPI, self-match) i cały `_docs/scripts/railway_monitor_guard.sh`.
Plik ma CUDZĄ zmianę trybu w drzewie (`git diff --summary -- _docs/scripts/railway_monitor_guard.sh` pokazuje `100755 => 100644`, treść bez zmian, 0 insertions). Tryb w HEAD i na serwerze to 755. Ponieważ edytujesz i commitujesz ten plik, WYJĄTKOWO przywróć tryb: `chmod 755 _docs/scripts/railway_monitor_guard.sh`, potem `git diff --summary -- _docs/scripts/railway_monitor_guard.sh` ma być PUSTE, a `git ls-files -s _docs/scripts/railway_monitor_guard.sh` ma pokazać 100755. Odnotuj to w raporcie jako jedyną ingerencję w cudzy brud. Gdy `git diff --stat` pokaże jakąkolwiek zmianę TREŚCI przed Twoją edycją: STOP, raport i nie edytuj (cudza praca w toku).
Do raportu: HEAD przed i po.

# KROK 1. Oś czasu incydentu (tylko odczyt serwera)
Cel: zrozumieć, skąd naraz 4 uruchomienia guarda, bo `flock` zapobiega skutkowi, ale nie tłumaczy przyczyny.
1. `grep -n "2026-12-18 11:4\|2026-12-18 11:5\|2026-12-18 12:0" ~/_diag/guard.log | cut -c1-170` oraz analogicznie okno wokół 2026-12-17 00:30-00:35.
2. Dla logu doby 20261218: ostatnia linia przed 11:45 i pierwsza po 12:08 (tylko znaczniki czasu, `cut -c1-60`), żeby oszacować, jak długo monitor milczał.
3. Czy w tym oknie działały inne zadania (`crontab -l`: linie uruchamiane co minutę lub o 12:00 i 11:45-11:50), czy zegar skoczył (`uptime`, `last reboot` jeśli dostępne dla konta).
Wynik: oś czasu w raporcie z etykietą POTWIERDZONE, WYWNIOSKOWANE lub NIEWYJAŚNIONE. Nie zgaduj przyczyny. Jeśli nie umiesz jej ustalić, napisz NIEWYJAŚNIONE i idź dalej.

# KROK 2. Edycja guarda w repo (`_docs/scripts/railway_monitor_guard.sh`)
Zmiany, i tylko te:
1. Zaraz po `set -u` i definicjach `DIAG`/`PHP` (przed `now=$(date +%s)`): blokada.
   - `LOCKFILE="$DIAG/railway_monitor_guard.lock"` (w `_diag`, w CHAT-T-210 pójdzie za resztą stanu), `FLOCK=/usr/bin/flock` przypięte na sztywno jak `PHP`, z kontrolą `[ -x "$FLOCK" ]`.
   - Otwarcie deskryptora 9 z KONTROLĄ błędu. Dziś w `railway_tunnel_guard.sh` nieudane `exec 9>` kończy się cichym `exit 0` (flock rc=65 „Bad file descriptor", udokumentowane w CHAT-T-208 sekcja 3.2). Tu ma być GŁOŚNO: nieudane otwarcie albo błąd flocka inny niż „zajęty" wypisuje linię `[guard] ... BLAD blokady ...` na stdout (idzie do `guard.log`) i kończy `exit 1`.
   - Zajęty lock (inny guard działa) = `exit 0` bez wpisu. Rozróżnienie „zajęty" od błędu zrób kodem wyjścia flocka (`-E`), po sprawdzeniu `flock --help` na serwerze. Dopisz komentarz z numerem CHAT-T-209 i powodem.
2. Linia startu monitora: do `nohup "$PHP" "$SCRIPT" >> "$OUT" 2>&1 &` dodaj `9>&-`, żeby monitor NIE dziedziczył deskryptora locka. Bez tego monitor trzyma lock przez całe życie i guard nigdy nie wykryje zamarcia (to jest cały jego cel). Komentarz z powodem.
3. Nagłówek: dopisz, że guard działa pod `flock` (CHAT-T-209). Linia crona w nagłówku zostaje BEZ zmian (nadal `_diag`).
Nie zmieniasz progów, `pgrep`, `pkill`, ścieżek ani logiki zdrowej ścieżki. `bash -n` musi przejść, `shellcheck` jeśli jest zainstalowany (wynik do raportu, ostrzeżenia sprzed zmiany odnotuj osobno).

# KROK 3. Testy w piaskownicy na serwerze (bez dotykania produkcji)
Katalog roboczy: `~/_claude_files/chat/CHAT-T-209/` (zgodnie z regułą „Pliki na serwerze sklepu." zapis tu nie jest HARD STOP). UWAGA KRYTYCZNA: produkcyjny wzorzec `pkill -9 -f "railway_monitor\.php"` zabiłby 4 żywe monitory produkcyjne. Dlatego testujesz WYŁĄCZNIE kopię z podmienionymi wzorcami:
1. Z wersji NOWEJ i z wersji z HEAD (przed zmianą, „mutant") zrób kopie testowe `guard_new.sh` i `guard_old.sh` poleceniem `sed` z DOKŁADNIE czterema podmianami: `DIAG=/home/divezone/_diag` na `DIAG=<katalog testowy>`, `STALE_S=60` na `STALE_S=5`, `railway_monitor\.php` (w `pgrep` i `pkill`) na `railway_monitor_t209stub\.php`, `$DIAG/railway_monitor.php` (SCRIPT) na `$DIAG/railway_monitor_t209stub.php`. Pokaż `diff` kopii względem źródła: ma zawierać tylko te podmiany. PRZED uruchomieniem pokaż `grep -c 'railway_monitor\\.php' guard_new.sh guard_old.sh`, oba MUSZĄ dać 0 (inaczej STOP, nic nie uruchamiasz).
2. Atrapa monitora `railway_monitor_t209stub.php` w katalogu testowym: pętla `while(true){ file_put_contents(<katalog testowy>/railway_monitor_20261219.log, microtime()."\n", FILE_APPEND); sleep(1); }`, uruchamiana tą samą binarką `/usr/local/bin/ea-php84`.
3. Testy, każdy z wynikiem OCZEKIWANY i zmierzonym (ręczne czyszczenie TYLKO przez `kill <PID>` procesów, które sam uruchomiłeś, nigdy `pkill -f`):
   - T1 (mutant musi OBLAĆ): stan „brak atrapy, log stary", 6 równoległych `guard_old.sh &` + `wait`. OCZEKIWANE: liczba procesów atrapy > 1 (odtwarza błąd z 2026-12-18). Gdy wyjdzie 1, test nie rozróżnia: popraw test (np. więcej równoległych uruchomień, opóźnienie `sleep` przed startem), nie wersję.
   - T2 (nowy musi PRZEJŚĆ): ten sam stan, 6 równoległych `guard_new.sh &`. OCZEKIWANE: dokładnie 1 proces atrapy, 5 uruchomień kończy się bez wpisu w logu, 1 wpis `[guard] ... restart`.
   - T3 (deskryptor locka): `ls -l /proc/<pid atrapy>/fd` NIE zawiera `railway_monitor_guard.lock`. Mutant `guard_new_bez9.sh` (kopia nowego bez `9>&-`): atrapa DZIEDZICZY lock. Dowód rozróżniający: zatrzymaj atrapę `kill -STOP <pid>`, poczekaj > 5 s, uruchom guard. Nowy: wykrywa ZAMARCIE i restartuje (wpis `ZAMARCIE`). Mutant bez `9>&-`: nie restartuje (lock zajęty przez zamrożoną atrapę). Po teście `kill -CONT` i `kill` atrapy.
   - T4 (głośna awaria): kopia nowego z `LOCKFILE` w nieistniejącym katalogu. OCZEKIWANE: wpis `BLAD blokady` i kod wyjścia 1, NIE cichy `exit 0`. Mutant: `exec 9>` bez kontroli kończy cichym `exit 0` (tak działa dziś tunel guard), pokaż różnicę.
   - T5 (zdrowa ścieżka bez zmian): atrapa żyje, log świeży. OCZEKIWANE: `exit 0`, brak nowego wpisu, atrapa ma ten sam PID.
4. Po testach: brak procesów `t209stub` (`ps`), produkcja nietknięta: `ps` pokazuje te same 4 monitory produkcyjne (PID-y z KROKU 4), `crontab -l | md5sum` bez zmian, tunel 1826869 żyje.
Wyniki w tabeli: test, wersja, oczekiwane, zmierzone, PASS/FAIL. Mutanty muszą dać FAIL na T1, T3 i T4, nowa wersja PASS na T1-T5. Kopie testowe i katalog `CHAT-T-209/` zostają (później pójdą do kwarantanny przy CHAT-T-210).

# KROK 4. Commit, push, STOP
    git status --short
    git add _docs/scripts/railway_monitor_guard.sh _docs/21_STATUS_PROJEKTU.md _reports/CHAT-T-209_flock-guard-monitora.md
    git diff --cached --summary
    git commit -m "CHAT-T-209 backend: flock w guardzie monitora, 9>&- dla monitora, glosna awaria blokady (ADR-143)"
`git diff --cached --summary` NIE MOŻE pokazać `mode change`. Wpis w `_docs/21` dopisz NA GÓRZE. Push: `git fetch -q`, gdy `git rev-list HEAD..origin/main --count` = 0 to `git push origin main`, gdy > 0 to `git merge --ff-only origin/main` i push.
Raport części A (`_reports/CHAT-T-209_flock-guard-monitora.md`, etykiety POTWIERDZONE, WYWNIOSKOWANE, NIESPRAWDZONE, NIEWYJAŚNIONE): HEAD przed i po, diff guarda, oś czasu z KROKU 1, tabela testów, stan produkcji zmierzony TERAZ read-only (lista PID monitorów z `ps -o pid,lstart,args`, zawartość `railway_monitor.pid`, `ss` na porcie 14368 z PID tunelu, `railway_tunnel_alert.state`, `crontab -l | md5sum`, liczba plików w `_diag`, `GET /api/health`), i plan części B w jednym akapicie.
Potem STOP (ADR-089). Zakończ bieg komunikatem „STOP przed wdrożeniem guarda, czekam na deployuj". NIC nie zapisujesz na serwerze poza katalogiem testowym z KROKU 3.

# CZĘŚĆ B. WYŁĄCZNIE PO „deployuj" (wznowienie tego samego uruchomienia). W uruchomieniu części A NIE wykonujesz KROKU 5-9.

# KROK 5. Warunki wejścia i kopia
Każdy warunek zmierz i wpisz do raportu, przy niespełnionym STOP (nic nie zmieniasz, raport):
1. Okno czasu (zegar serwera, CET): NIE 06:55-07:10 (digest) i NIE 19:25-19:45 (baseline mtr z ponowieniem).
2. `ps -eo pid,args | grep -E '[f]lock -x -w 600|[m]tr --report|[p]ing -c 15'` puste (żaden zrzut incydentu ani baseline w toku).
3. `~/_diag/smarthost_pending.json` zawiera `[]`, a trzy pierwsze pola `railway_tunnel_alert.state` to `0 0 0` (brak epizodu).
4. Tunel: `ss -ltnp` pokazuje 127.0.0.1:14368 z PID z raportu części A, jeden ssh.
5. Monitory: lista PID-ów z `ps` i PID z `railway_monitor.pid` zgodne z raportem części A. Rozjazd: zmierz od nowa, opisz, zdecyduj według KROKU 8 pkt 1.
Kopia: `~/_claude_files/chat/backup/CHAT-T-209_$(date +%Y%m%d)/` zawiera `crontab -l`, obecny `railway_monitor_guard.sh` z serwera, `railway_monitor.pid`, zrzut `ps` monitorów, plik z `md5sum` tych plików. Sprawdź md5 kopii względem źródła.

# KROK 6. Wdrożenie jednego pliku (nie `rsync` katalogu, nie `--delete`)
1. Wyślij `_docs/scripts/railway_monitor_guard.sh` pod nazwą tymczasową w `~/_diag/` (np. `railway_monitor_guard.sh.new_t209`), składnię `rsync` sprawdź w `rsync --help`, port 5739.
2. Na serwerze: `chmod 755`, `bash -n`, `md5sum` równe repo, `stat -c %a` = 755 (cron woła skrypt bezpośrednio, 644 oznacza `Permission denied` i brak strażnika).
3. Podmiana atomowa: `mv -f railway_monitor_guard.sh.new_t209 railway_monitor_guard.sh`. Potwierdź md5 i tryb po podmianie. Linii crona nie dotykasz.

# KROK 7. Weryfikacja guarda (2-3 minuty)
1. `~/_diag/railway_monitor_guard.lock` powstał, a jego mtime rośnie między dwoma pomiarami w odstępie 60 s (dowód, że cron uruchamia NOWY kod: wersja stara nie tworzyła tego pliku).
2. `guard.log`: zero nowych linii (zdrowa ścieżka milczy), zero `BLAD blokady`.
3. `crontab -l | md5sum` równe zmierzonemu w KROKU 3.
Gdy lock nie powstaje, pojawia się `BLAD blokady` albo guard nie startuje: natychmiastowy rollback (sekcja ROLLBACK) i raport.

# KROK 8. Jeden proces monitora
1. Zmierz od nowa listę procesów `railway_monitor.php` (`ps -eo pid,lstart,args | grep '[r]ailway_monitor\.php'`, nie `pgrep -f` w zdalnym poleceniu, patrz `_docs/44` self-match) i PID z `railway_monitor.pid`. Zostawiasz proces z pidfile. Jeśli PID z pidfile nie jest żadnym z żywych procesów: STOP, nie zabijasz niczego, raport.
2. Przed: dwie próbki liczby linii bieżącego logu doby w odstępie 60 s (tempo linii na minutę).
3. Nadmiarowe procesy (wszystkie poza pidfile): `kill -TERM <pid>` po PID-ach, po 3 s `kill -0`, tylko dla żywych `kill -KILL`. Nigdy `pkill -f`.
4. Po: dokładnie 1 proces, jego PID = pidfile, log doby świeży (mtime < 10 s), dwie próbki tempa linii w odstępie 60 s (porównaj z „przed", podaj oba pomiary), `guard.log` bez nowych wpisów restartu przez 3 minuty, tunel ten sam PID, `GET https://chat.divezone.pl/api/health` = 200, `railway_tunnel_alert.state` bez zmian, `crontab -l | md5sum` bez zmian.
5. NIE czekasz na digest. Architekt sprawdzi `~/error_log` po 06:00 UTC następnej doby: oczekiwana dokładnie jedna linia `digest mail status=sent` (plus jedna `skip:flag-exists` z crona 07:05).

# KROK 9. Dokumenty, commit, raport końcowy
1. `CLAUDE.md`: w akapicie o guardzie monitora dopisz `flock` (`railway_monitor_guard.lock`, CHAT-T-209) i regułę `9>&-` przy starcie monitora. `_docs/44` sekcja PUŁAPKI, po jednej linii z dowodem: (a) monitor dziedziczy deskryptor locka bez `9>&-` i blokuje guarda na całe życie, (b) nieudane `exec 9>` w skrypcie bash nie przerywa go, a `flock -n 9` kończy się wtedy kodem 65 (w `railway_tunnel_guard.sh` skutkiem jest cichy `exit 0`, to ZNALEZISKO do CHAT-T-210, nie poprawiasz tu). `_docs/21` NA GÓRZE.
2. Commit tylko tych plików (`git add` per ścieżka, `git diff --cached --summary` bez zmiany trybu), `docs(CHAT-T-209): ...`, push według reguły z KROKU 4.
3. Raport końcowy (uzupełnij `_reports/CHAT-T-209_flock-guard-monitora.md` o część B): pomiary z KROKÓW 5-8 z etykietami, lista zabitych PID-ów, tempo linii przed i po, rozbieżności względem specyfikacji (traktuj je jak recenzję speca), znaleziska poboczne osobno.

# ROLLBACK (część B)
Guard: `mv -f` kopii z `~/_claude_files/chat/backup/CHAT-T-209_<data>/railway_monitor_guard.sh` na miejsce, `chmod 755`, md5 równe zapisanemu w kopii, plik `railway_monitor_guard.lock` przenieś (`mv`) do katalogu kopii. Zabitych nadmiarowych monitorów nie przywracasz (nie są potrzebne, guard wskrzesi jeden, gdyby żaden nie żył). Cron nie był zmieniany, więc nie ma czego cofać.

# SPRAWDZENIE KOŃCOWE (Ty, zanim zgłosisz DONE)
Część A: mutanty oblały T1, T3, T4, nowa wersja przeszła T1-T5, `git ls-files -s` pokazuje 100755, brak zmiany trybu w commicie. Część B: md5 guarda prod = repo, tryb 755, jeden monitor = pidfile, md5 crontaba bez zmian, tunel i `/api/health` bez zmian.

═══ CHAT-T-209 · BACKEND · KONIEC ═══
