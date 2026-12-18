═══ CHAT-T-208 · BACKEND · REKONESANS READ-ONLY (karta Chat - 172, część 1) ═══
Repo: /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 (z maszyny wirtualnej: /Volumes/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026)
Liczba kroków: 5 (KROK 0..4). Niekompletny prompt to błąd, nie podstawa do kontynuacji.

# KONTEKST
Decyzja Karola 260c: skrypty produkcyjne z `~/_diag` idą do `~/public_html/chat.divezone.pl/scripts/`, logi i pliki stanu do `~/logs/`, resztki zadań do `~/_claude_files/chat/`, katalog `~/_diag` znika. Przenosiny dotykają trzech linii crona (strażnik tunelu Railway co minutę, strażnik monitora co minutę, mail dobowy 07:05) i żywego tunelu. Dlatego PRZED specem wdrożeniowym robisz rekonesans. Wynik rekonesansu to raport z faktami i szkic planu. Specyfikację wdrożenia (CHAT-T-209) pisze architekt na podstawie raportu.

TO ZLECENIE JEST WYŁĄCZNIE DO ODCZYTU. Na serwerze nic nie tworzysz, nie zmieniasz, nie przenosisz, nie usuwasz, nie zatrzymujesz i nie uruchamiasz ponownie (żadnych `touch`, `mkdir`, `kill`, `crontab -e`, `mv`, `rm`, zapisu do plików stanu). Jedyny zapis to raport w repo. Skrypty z `_docs/scripts/` nie są uruchamiane.

# NIE RUSZASZ
- plików na serwerze, crona, procesów, `.env`, tunelu ssh
- zawartości `.env` i sekretów: nie wypisujesz wartości kluczy, adresów alarmowych ani haseł (linie z `KEY`, `TOKEN`, `PASS`, `SECRET`, `DATABASE_URL`, `EMAIL` maskujesz do nazwy zmiennej)
- cudzych zmian w drzewie: `_docs/scripts/railway_monitor_guard.sh` (zmiana trybu, tylko ją opisujesz), `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `standalone/config/routes.php`, plików `?? `
- `git add .`, `git stash`, `git pull --rebase` (brudne drzewo), ADR-ów, `_docs/21` poza jednym nowym wpisem na górze
SSH: `ssh -p 5739 divezone@divezonededyk.smarthost.pl`, każde polecenie osobnym `ssh`, bez zagnieżdżonych heredoców.

# KROK 0. Odczyt lokalny
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    git fetch -q
    git rev-list HEAD..origin/main --count
    git status --short
Do raportu: HEAD. Przeczytaj w CLAUDE.md akapity o strażniku tunelu, alercie (CHAT-T-196) i wycofaniu (ADR-141) oraz wszystkie 4 skrypty w `_docs/scripts/` (`railway_tunnel_guard.sh`, `railway_monitor_guard.sh`, `railway_monitor.php`, `railway_summary_mail.php`). Wypisz ścieżki `_diag` w każdym (numery linii z hashem commita lub cytat fragmentu, nie sam numer).

# KROK 1. Inwentarz `~/_diag` na serwerze
1. Klasyfikacja WSZYSTKICH pozycji (991 pozycji, 558 MB, zmierzone 17:20 CEST) w trzy klasy, z liczbą i rozmiarem klasy: (a) komponenty produkcyjne uruchamiane z crona, (b) pliki stanu i logi, które komponenty zapisują i czytają, (c) resztki zadań bez żywego czytelnika. Dla klasy (b) podaj per wzorzec nazwy (np. `railway_monitor_YYYYMMDD.log`, `incident_*.txt`, `mtr_baseline_*`, `mail_sent_*.flag`, `smarthost_*`): liczbę plików, rozmiar, najstarszy i najnowszy, KTO pisze i KTO czyta (na podstawie kodu skryptów z KROKU 0, nie z nazwy pliku).
2. Pozycje, których nie umiesz przypisać do żadnego skryptu: osobna lista „nieprzypisane".
3. Czy pliki w `~/_diag` mają tryby wrażliwe (np. `incident_*` i `keyhits_*` mogą zawierać fragmenty treści): tylko `ls -l`, zero odczytu treści `keyhits_*`, `incident_*`, `.bak*`.
4. Zgodność repo z serwerem dla 4 skryptów: `md5sum` na serwerze i lokalnie, zgodny lub nie. Tryb pliku (`stat -c %a`) na serwerze dla `railway_monitor_guard.sh` i porównanie z dirt lokalnym (`git diff --summary -- _docs/scripts/railway_monitor_guard.sh` pokazuje zmianę trybu). Opisz, nie poprawiaj.

# KROK 2. Mechanika przenosin (pytania, na które musi odpowiedzieć raport)
1. Cron: pełne wiersze z `~/_diag` z `crontab -l` (3 aktywne linie plus ewentualne komentarze). Czy jest drugi crontab (root, inne konto)? Czy cron zapisuje stdout do `_diag/*.log` przez przekierowanie (tak: wypisz je). Co się stanie z przekierowaniem, gdy katalog docelowy nie istnieje.
2. Strażnik tunelu: jak znajduje „swój" proces ssh po zmianie ścieżki pliku pid: przez plik pid, przez `pgrep`, przez oba? Czy zmiana ścieżki `PIDFILE` przy żywym tunelu (PID 1826869 działa od 1 dnia 16 h, zmierzone 17:20 CEST) spowoduje uruchomienie DRUGIEGO tunelu na porcie 14368 albo zabicie żywego? Odpowiedź z kodu, z cytatem fragmentu. Jak działa `flock` na `railway_tunnel_guard.lock` i co dzieje się z lockiem przy zmianie ścieżki.
3. Strażnik monitora i `railway_monitor.php`: 4 procesy PHP działają od 5 h 11 min. Jak guard je rozpoznaje (pgrep, pid, lock)? Czy proces PHP trzyma otwarty deskryptor do bieżącego logu `railway_monitor_YYYYMMDD.log` i co się stanie, gdy plik zostanie przeniesiony w trakcie pracy (otwarty plik po `mv` w tym samym systemie plików nadal dostaje zapis, po `cp` i `rm` nie). Czy `railway_monitor.php` ma zakodowaną ścieżkę (`$DIAG`) i czy wymaga restartu.
4. Mail dobowy: dedup przez `mail_sent_YYYYMMDD.flag` w katalogu `_diag`. Co się stanie, jeśli po przenosinach katalog flag będzie pusty (czy wyśle drugi mail tej samej doby).
5. Alert strażnika: stan `railway_tunnel_alert.state`, limit `ALERT_MAX_PER_DAY`: co się dzieje przy utracie tego pliku w trakcie przenosin (fałszywy ALARM lub utrata dedupu). Jak testować bez ruszania tunelu: `ALERT_TEST_PROBE`, `ALERT_STATE`, `ALERT_SUBJECT_TAG` (CLAUDE.md, akapit alertu).
6. Inni czytelnicy `~/_diag`: serwer: `grep -rIl '_diag' /home/divezone/public_html/chat.divezone.pl/src /home/divezone/public_html/chat.divezone.pl/scripts /home/divezone/public_html/chat.divezone.pl/public /home/divezone/security /home/divezone/scripts --include='*.php' --include='*.sh' --include='*.py' --include='*.json' 2>/dev/null` (pomijając `.venv`, `vendor`; trafienia `search_diagnostics` i `_diag_voucher_and_scale.php` to fałszywe alarmy, odnotuj je jako takie). Lokalnie w katalogu nadrzędnym `/Users/karol/Documents/3_DIVEZONE/Aplikacje/`: `grep -rIl '/home/divezone/_diag\|~/_diag'` poza tym repo (Security_Bezpieczenstwo, Monitor, DZ Monitor, inne): TYLKO lista plików i projektów. Cudzych projektów nie edytujesz i nie oceniasz, trafienia idą jako lista kart do założenia.

# KROK 3. Miejsce docelowe
1. `~/public_html/chat.divezone.pl/scripts/`: lista obecnych plików, właściciel i tryby. Ustal, który katalog jest DOCUMENT ROOT domeny `chat.divezone.pl` (odczyt konfiguracji vhosta, jeśli czytelna dla konta, np. pod `/var/cpanel/userdata/divezone/`, albo ustalenie z innych dowodów w pliku `.htaccess`, `public/`, `index.php`; zaznacz poziom pewności). Jeśli `scripts/` leży w document root, czy istnieje reguła blokująca dostęp HTTP do `scripts/` i do plików `.sh`, `.log`, `.state`, `.pid`, `.flag`, `.json` (odczyt `.htaccess`, bez żądań HTTP do plików PHP, bo żądanie mogłoby je wykonać). Wniosek ma być jednoznaczny: bezpieczne / niebezpieczne / nie do ustalenia.
2. `~/logs/`: obecne pliki o wzorcu `divechat_*`, rozmiar katalogu, czy istnieje rotacja (logrotate, cron czyszczący), prawa. Czy `~/logs` ma miejsce na ok. 560 MB (`df -P`).
3. `~/_claude_files/chat/`: obecna zawartość (po T-207) i miejsce na resztki zadań (klasa c).
4. Wzorzec nazewnictwa wg reguły „Pliki na serwerze sklepu." (`_claude_files/chat/CHAT-T-{nr}/`) dla resztek: zaproponuj katalog, nie twórz.

# KROK 4. Raport i szkic planu
Plik `_reports/CHAT-T-208_rekonesans-diag.md`, nagłówek i stopka `═══ CHAT-T-208 · BACKEND · DONE ═══`. Struktura: (1) HEAD i zakres pomiaru z godziną, (2) inwentarz KROK 1 (tabele), (3) odpowiedzi KROK 2 i 3, każda oznaczona: POTWIERDZONE (dowód: komenda i wynik albo cytat kodu), WYWNIOSKOWANE, NIESPRAWDZONE, (4) lista ryzyk przenosin uporządkowana po obszarze rażenia (tunel, alert, mail, log w użyciu), (5) SZKIC KOLEJNOŚCI przenosin z punktami STOP, drogą odwrotu każdego kroku i testem rozróżniającym (mutant: wersja bez zmiany, która MA dać FAIL) dla zmiany ścieżek w skryptach. Szkic nie jest speckiem i niczego nie wykonujesz, (6) lista kart do założenia dla innych projektów (z KROKU 2 pkt 6), (7) nieprzypisane pozycje i „czego nie sprawdziłem", tylko jeśli zmienia to wniosek.
Git (drzewo brudne cudzymi zmianami, `git pull --rebase` odmawia pracy, `stash` zakazany):
    git add _reports/CHAT-T-208_rekonesans-diag.md _docs/21_STATUS_PROJEKTU.md
    git commit -m "docs(CHAT-T-208): rekonesans read-only ~/_diag przed przenosinami (decyzja 260c, Chat-172)"
    git fetch -q && git rev-list HEAD..origin/main --count
    git push origin main
Większe od 0: `git merge --ff-only origin/main`, a gdy odmówi, STOP. Wpis w `_docs/21_STATUS_PROJEKTU.md` dopisz NA GÓRZE (wersja o 0,01 wyżej niż najwyższa, istniejących wpisów nie zmieniaj).
Ostatnia linia odpowiedzi: ścieżka raportu.

═══ CHAT-T-208 · BACKEND · KONIEC ZLECENIA ═══
