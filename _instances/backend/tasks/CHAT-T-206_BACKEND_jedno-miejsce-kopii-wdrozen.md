═══ CHAT-T-206 · BACKEND · ZLECENIE (karta Chat - 175, część 1 z 2) ═══
Repo: /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 (z maszyny wirtualnej: /Volumes/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026)
Liczba kroków: 5 (KROK 0..4). Niekompletny prompt to błąd, nie podstawa do kontynuacji.

# CEL
Jedno miejsce kopii wdrożeń czatu w dokumentacji dla CC: `/home/divezone/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/`.
Podstawa: reguła „Pliki na serwerze sklepu." w `0_AI_WORKFLOW/_PROJECTS_HUB/instrukcje_wspolne/global_CLAUDE.md` (ZASADA 2, commit ed3621b) i decyzje Karola 259b i 260c. ADR-089 nota 1 jest już zapisana przez architekta.

TO ZLECENIE JEST TYLKO DOKUMENTACYJNE. Zero połączeń SSH, zero zapisu na serwerze, zero rsync.

# ZAKRES (wyłącznie ten plik)
`CLAUDE.md` w korzeniu repo: akapity „ŚWIAT 1" i „ŚWIAT 2" (zdania „backup `_deploy_bak/`").

# NIE RUSZASZ
- akapitu „Wycofanie (ADR-141 „Wyjście”…)" w CLAUDE.md. Wskazuje stare kopie i zmieni go CHAT-T-207 razem z przeniesieniem kopii
- akapitów o `~/_diag` w CLAUDE.md (CHAT-T-208)
- `_docs/10`, `_docs/46`, `_docs/47` (architekt poprawił je sam, są w commicie zlecenia)
- starych zleceń w `_instances/*/tasks/`, raportów w `_reports/`, `_docs/21`, `_docs/45` (historia)
- cudzych zmian w drzewie roboczym: `_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), `standalone/config/routes.php`, plików `?? ` w `_diag_local/`, `.codex/`, `AGENTS.md`
- `git add .` jest zakazane

# KROK 0. Odczyt
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    git fetch -q
    git rev-list HEAD..origin/main --count
    git status --short
    grep -n '_deploy_bak' CLAUDE.md
Zapisz do raportu: HEAD (`git rev-parse --short HEAD`), wynik `grep -c '_deploy_bak' CLAUDE.md` (liczba PRZED) i pełną listę linii. Przeczytaj akapit „Pliki na serwerze sklepu." w `0_AI_WORKFLOW/_PROJECTS_HUB/instrukcje_wspolne/global_CLAUDE.md` i podaj jego pierwsze zdanie w raporcie.
Drzewo robocze jest brudne cudzymi zmianami (pliki spoza listy powyżej). Z tego powodu `git pull --rebase` odmawia pracy, a `--autostash` i `git stash` są ZAKAZANE (ruszałyby cudze pliki, w tym SEKRET). Zamiast tego: `git rev-list HEAD..origin/main --count` równe 0 oznacza, że wypychasz bez pull. Większe od 0: `git merge --ff-only origin/main` (nie dotyka niezacommitowanych plików, jeśli nie nachodzą na zmiany z origin). Jeśli odmówi, STOP i raport.
STOP także, gdy w CLAUDE.md jest niezacommitowana zmiana.

# KROK 1. Edycja CLAUDE.md
1. ŚWIAT 1 i ŚWIAT 2: zastąp w opisie deployu „backup `_deploy_bak/`" zapisem „kopia zmienianych plików do `~/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/` (mkdir -p, reguła „Pliki na serwerze sklepu.", ADR-089 nota 1)".
2. Dodaj JEDEN krótki akapit „Kopie wdrożeń" (pod opisem obu światów): ścieżka jak wyżej, katalog zakładasz `mkdir -p`, nie wybierasz innego miejsca, zakaz zapisu kopii w `public_html` i w `/home/divezone` poza `_claude_files`, kopia ma być na serwerze PRZED rsync (STOP-gate ADR-089 bez zmian), raport końcowy wymienia każdą ścieżkę zostawioną na serwerze. Stare kopie sprzed 2026-12-18 leżą w `~/public_html/chat.divezone.pl/_deploy_bak/` i `~/_deploy_bak/` do przeniesienia przez CHAT-T-207, nie zapisujesz tam nowych.
3. Wzorzec zleceń deployu: nie ma osobnego pliku szablonu (architekt sprawdził `find`, 0 trafień poza `generate_encyclopedia/templates`). Akapit z pkt 2 jest wzorcem. Nie twórz nowego pliku.
Nie przepisuj zdań, których zmiana nie jest tu wymieniona.

# KROK 2. Weryfikacja (uruchom komendy, nie wyliczaj)
    grep -c '_deploy_bak' CLAUDE.md
    grep -n '_deploy_bak' CLAUDE.md
    git diff --numstat -- CLAUDE.md
Kryterium (klasa błędu, nie rekord): w CLAUDE.md żadne zdanie nie wskazuje `_deploy_bak` jako miejsca ZAPISU NOWEJ kopii. Dopuszczalne wystąpienia `_deploy_bak`: wyłącznie akapit „Wycofanie (ADR-141…)" oraz zdanie o starych kopiach z KROKU 1 pkt 2. Wypisz do raportu każdą pozostałą linię z `_deploy_bak` i przy każdej jedno z: „historia", „wycofanie ADR-141 (T-207)", „stare kopie (T-207)". Inna kategoria oznacza STOP i raport.
Liczba po i różnica `--numstat` mają pochodzić z uruchomienia komend wyżej. Mutant nie dotyczy (zmiana dokumentacji, żaden mechanizm).

# KROK 3. Git (zlecenie ma commit architekta i commit CC)
Architekt zacommitował już: to zlecenie, `_docs/10` (ADR-089 nota 1), `_docs/46`, `_docs/47`. Ty commitujesz tylko CLAUDE.md i raport:
    git status --short
    git add CLAUDE.md _reports/CHAT-T-206_jedno-miejsce-kopii.md
    git commit -m "docs(CHAT-T-206): CLAUDE.md, jedno miejsce kopii wdrozen _claude_files/chat/backup (ADR-089 nota 1, Chat-175)"
    git fetch -q && git rev-list HEAD..origin/main --count
    git push origin main
Dopisz wpis na GÓRZE `_docs/21_STATUS_PROJEKTU.md` (nie nadpisuj, nie zmieniaj istniejących wpisów, numer wersji o 0,01 wyżej niż najwyższy) i dodaj ten plik do tego samego commita.

# KROK 4. Raport
Plik: `_reports/CHAT-T-206_jedno-miejsce-kopii.md`, nagłówek i stopka `═══ CHAT-T-206 · BACKEND · DONE ═══` (albo STOP). Zawartość: HEAD przed i po, liczby przed i po z KROKU 0 i 2, lista pozostałych linii `_deploy_bak` z kategoriami, wynik `git push`, uwagi o rozbieżnościach. Czego nie sprawdziłeś, napisz tylko jeśli zmienia wniosek.
Ostatnia linia odpowiedzi: ścieżka raportu.

═══ CHAT-T-206 · BACKEND · KONIEC ZLECENIA ═══
