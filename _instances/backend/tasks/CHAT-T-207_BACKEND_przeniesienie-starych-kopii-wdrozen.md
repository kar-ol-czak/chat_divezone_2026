═══ CHAT-T-207 · BACKEND · ZLECENIE (karta Chat - 175, część 2 z 2) ═══
Repo: /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 (z maszyny wirtualnej: /Volumes/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026)
Liczba kroków: 6 (KROK 0..5). Niekompletny prompt to błąd, nie podstawa do kontynuacji.

# CEL
Przenieść istniejące kopie wdrożeń czatu ze starych miejsc do `/home/divezone/_claude_files/chat/backup/` (decyzja Karola 259b, reguła „Pliki na serwerze sklepu." w global_CLAUDE.md, ADR-089 nota 1) i poprawić jedyną żywą ścieżkę do nich w CLAUDE.md.
SSH: `ssh -p 5739 divezone@divezonededyk.smarthost.pl`. To zmiana na produkcji (usunięcie katalogów z `public_html` i ze wspólnego `~/_deploy_bak`), ale tylko `mv` w obrębie jednego dysku, w pełni odwracalny.

# ZAKRES: DOKŁADNIE 16 KATALOGÓW (zmierzone przez architekta 2026-12-18 17:20 CEST, odczyt SSH)
A. z `/home/divezone/public_html/chat.divezone.pl/_deploy_bak/` (10):
CHAT-T-159, CHAT-T-160, CHAT-T-176, CHAT-T-177, CHAT-T-178, CHAT-T-179, CHAT-T-195_20261105-140959, CHAT-T-196_20261105-155528, CHAT-T-200_20261201-182030, CHAT-T-203_20261211-101321
B. z `/home/divezone/_deploy_bak/` (6):
CHAT-T-105, CHAT-T-113-fix, CHAT-T-113-iter2, CHAT-T-203_20261211-101321_newtmp2_divezone_chat, CHAT-T-204_20261211-120717, CHAT-T-205_20261212-074645
Nazw NIE zmieniasz (zmiana złamałaby odesłania w raportach). Wszystko inne w tych dwóch katalogach zostaje, w szczególności 2 pliki `SizeRecommender.php.bak_ATTR-T-073_*` i `..._ATTR-T-074b_*` (projekt ATTR) oraz cały cudzy zasób `~/_deploy_bak` (ALARM, CF, crontab_CFT62, itd.).

# NIE RUSZASZ
- żadnych `rm`, `rmdir`, `unlink`, `cp -r`, żadnych wildcardów w `mv` (każda nazwa jawnie)
- zawartości przenoszonych katalogów: NIE czytasz i NIE wypisujesz plików z środka (CHAT-T-204 i CHAT-T-205 dotyczą klucza purge, katalogi mają tryb 700). Dozwolone: `ls -ld`, `find -type f` z samymi nazwami i rozmiarami, `md5sum` (sumy do pliku, nie treść)
- `.htaccess`, `.env`, cronów, kodu, ADR-ów (`_docs/10`, korekty zrobi architekt), `_docs/21` poza jednym nowym wpisem na górze, starych zleceń i raportów
- cudzych zmian w drzewie roboczym: `_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `standalone/config/routes.php`, plików `?? `
- `git add .`, `git stash`, `--autostash`, `git pull --rebase` (drzewo jest brudne cudzymi zmianami, patrz KROK 5)
- serwera s81/mydevil (kopia `authorized_keys.CHAT-T-195_*` na s81 zostaje tam, gdzie jest)

# KROK 0. Odczyt (lokalnie)
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    git fetch -q
    git rev-list HEAD..origin/main --count
    git status --short
    grep -n -E '_deploy_bak|_claude_files' CLAUDE.md
Do raportu: HEAD (`git rev-parse --short HEAD`), wynik `grep`. Przeczytaj w CLAUDE.md akapit „Kopie wdrożeń" i akapit „Wycofanie (ADR-141…)".

# KROK 1. Inwentarz na serwerze (tylko odczyt)
Każde polecenie osobnym `ssh`, bez zagnieżdżonych heredoców.
1. `ls -A` obu katalogów źródłowych oraz `ls -A ~/_claude_files/chat/backup/`
2. `ls -ld` każdego z 16 katalogów (tryb i właściciel do raportu)
3. `df -P` dla `/home/divezone/public_html/chat.divezone.pl/_deploy_bak`, `/home/divezone/_deploy_bak` i `/home/divezone/_claude_files/chat/backup` (musi być ten sam system plików, inaczej `mv` kopiuje i STOP)
4. Odwołania do starych ścieżek na serwerze: `crontab -l | grep -c _deploy_bak` oraz `grep -rl '_deploy_bak' /home/divezone/public_html/chat.divezone.pl/src /home/divezone/public_html/chat.divezone.pl/scripts /home/divezone/scripts 2>/dev/null` (lista plików, bez treści)
5. Sumy kontrolne PRZED, do pliku lokalnego poza repo: dla każdego z 16 katalogów `find <katalog> -type f -exec md5sum {} +` z wynikiem do `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/CHAT-T-207_md5_przed.txt` (w raporcie tylko liczba plików i liczba sum na katalog)
6. Lokalnie: `grep -rn -E '~/_deploy_bak|public_html/chat.divezone.pl/_deploy_bak' CLAUDE.md AGENTS.md _docs/scripts _docs/4*.md` (żywe dokumenty). Z `_docs/10`, `_docs/21`, `_docs/45`, `_reports/`, `_instances/*/tasks/` tylko policz trafienia (historia, nie edytujesz)

# KROK 2. Bramka zakresu (STOP-gate)
Zgoda Karola 259b obejmuje DOKŁADNIE zakres z tego zlecenia. Idziesz do KROKU 3 tylko gdy wszystkie warunki są spełnione:
(a) każdy z 16 katalogów istnieje we wskazanym źródle, (b) żaden z 16 nie istnieje w `~/_claude_files/chat/backup/`, (c) ten sam system plików, (d) crontab i skrypty z KROKU 1 pkt 4 nie zawierają `_deploy_bak` (zero trafień), (e) w żywych dokumentach (KROK 1 pkt 6) jedyną ścieżką do przenoszonych kopii jest akapit „Wycofanie (ADR-141…)" i akapit „Kopie wdrożeń".
Którykolwiek warunek nie jest spełniony: STOP, nic nie przenosisz, raport z faktami i ostatnia linia `STOP: <który warunek>`.

# KROK 3. Przeniesienie
    ssh -p 5739 divezone@divezonededyk.smarthost.pl 'mkdir -p ~/_claude_files/chat/backup'
Potem jedno `mv -n <źródło>/<nazwa> ~/_claude_files/chat/backup/` na katalog, 16 poleceń, każde osobne i sprawdzone kodem wyjścia, przerwanie na pierwszym błędzie. `mv -n` nie nadpisuje. Zapisz do raportu listę wykonanych `mv` (to jest droga odwrotu: ten sam `mv` w przeciwną stronę).

# KROK 4. Weryfikacja na serwerze (uruchom, nie wyliczaj)
1. `ls -A` obu katalogów źródłowych: zostały dokładnie: w A 2 pliki ATTR, w B wszystko poza 6 przeniesionymi. Policz `ls -A | wc -l` przed (z KROKU 1) i po: różnica w A ma wynosić 10, w B 6.
2. `ls -ld` 16 katalogów w nowym miejscu: tryb i właściciel identyczne jak w KROKU 1 pkt 2.
3. Sumy PO: `find ~/_claude_files/chat/backup/<nazwa> -type f -exec md5sum {} +` do `.../CHAT-T-207_md5_po.txt`, porównanie z PRZED po zamianie prefiksu ścieżki (`diff` pusty). Liczba plików PRZED równa PO.
4. `curl -s -o /dev/null -w '%{http_code}' https://chat.divezone.pl/api/health` ma dać 200 (kontrola, że nic się nie wywróciło, `.htaccess` nietknięty).
Różnica w którymkolwiek punkcie: nie naprawiasz po cichu, STOP i raport z faktami.

# KROK 5. CLAUDE.md, git, raport
1. W CLAUDE.md, akapit „Wycofanie (ADR-141…)": zamień ścieżkę `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-195_20261105-140959/` na `~/_claude_files/chat/backup/CHAT-T-195_20261105-140959/`. Część o s81 (`~/_deploy_bak/authorized_keys.CHAT-T-195_...` na innym serwerze) zostaje bez zmian.
2. W akapicie „Kopie wdrożeń": zdanie o starych kopiach zastąp zdaniem: stare kopie przeniesione 2026-12-18 (CHAT-T-207) do `~/_claude_files/chat/backup/` pod dotychczasowymi nazwami (starsze nazwy mają sufiks `_RRRRMMDD-GGMMSS` albo go nie mają, nowe wg wzoru z tego akapitu), w `~/public_html/chat.divezone.pl/_deploy_bak/` zostały 2 pliki ATTR (projekt atrybutów), a `~/_deploy_bak/` jest wspólny z innymi projektami, czat nic tam nie zapisuje.
3. Git. Drzewo jest brudne cudzymi zmianami, więc `git pull --rebase` odmawia pracy, a `stash` i `--autostash` są zakazane:
    git add CLAUDE.md _docs/21_STATUS_PROJEKTU.md _reports/CHAT-T-207_przeniesienie-starych-kopii.md
    git commit -m "docs(CHAT-T-207): stare kopie wdrozen czatu przeniesione do _claude_files/chat/backup, CLAUDE.md (ADR-089 nota 1, Chat-175)"
    git fetch -q && git rev-list HEAD..origin/main --count
    git push origin main
Liczba z `rev-list` większa od 0: `git merge --ff-only origin/main`, a gdy odmówi, STOP. Wpis w `_docs/21_STATUS_PROJEKTU.md` dopisz NA GÓRZE (numer wersji o 0,01 wyżej niż najwyższy, istniejących wpisów nie zmieniaj).
4. Raport `_reports/CHAT-T-207_przeniesienie-starych-kopii.md`, nagłówek i stopka `═══ CHAT-T-207 · BACKEND · DONE ═══` (albo STOP). Zawartość: HEAD przed i po, tabela 16 katalogów (źródło, cel, tryb, liczba plików, zgodność sum), liczby przed i po z KROKU 4, lista wykonanych `mv` jako droga odwrotu, wynik KROKU 2 punkt po punkcie, wynik smoke, pełna lista ścieżek zostawionych na serwerze przez to zadanie (pliki md5 są lokalne, poza serwerem). Ostatnia linia odpowiedzi: ścieżka raportu.

═══ CHAT-T-207 · BACKEND · KONIEC ZLECENIA ═══
