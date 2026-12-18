═══ CHAT-T-207 · BACKEND · DONE ═══
raport: _reports/CHAT-T-207_przeniesienie-starych-kopii.md

# CHAT-T-207 Przeniesienie starych kopii wdrożeń czatu do `_claude_files/chat/backup`

Karta Chat - 175 część 2 z 2, decyzja Karola 259b, ADR-089 nota 1. Pomiary 2026-12-18 między 18:52 a 18:55 CET, serwer `divezonededyk.smarthost.pl` (konto `divezone`).

## HEAD

- przed: `dc68808` (`git rev-list HEAD..origin/main --count` = 0 po `git fetch`)
- po: commit zawierający ten raport (hash podany w konsoli po `git show --stat`, nie da się go wpisać do pliku, który sam jest w tym commicie)

## KROK 0. Odczyt lokalny

`grep -n -E '_deploy_bak|_claude_files' CLAUDE.md` przed zmianą: 4 trafienia. Akapity ŚWIAT 1 i ŚWIAT 2 (wzór `~/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/`), akapit „Kopie wdrożeń” (zdanie o starych kopiach czekających na CHAT-T-207) i akapit „Wycofanie (ADR-141…)” (ścieżka `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-195_20261105-140959/` oraz kopia `authorized_keys` na s81).

Drzewo robocze: cudze `M` w `_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php` oraz pliki `??`. Nietknięte.

## KROK 1. Inwentarz (odczyt)

1. `ls -A`: A (`~/public_html/chat.divezone.pl/_deploy_bak/`) 12 pozycji = 10 katalogów z zakresu + 2 pliki ATTR. B (`~/_deploy_bak/`) 93 pozycje, w tym 6 z zakresu. Cel `~/_claude_files/chat/backup/` istniał, 1 pozycja (`crontab.bak-embeddings-20260718-120641`), żadna z 16 nazw.
2. `ls -ld`: tabela niżej, właściciel `divezone:divezone` dla wszystkich.
3. `df -P`: wszystkie trzy ścieżki na `/dev/sda3` zamontowanym w `/`, `stat -c %d` = 2051 dla każdej. Ten sam system plików, `mv` to rename.
4. `crontab -l | grep -c _deploy_bak` = 0. `grep -rl '_deploy_bak'` w `chat.divezone.pl/src`, `chat.divezone.pl/scripts`, `~/scripts`: 0 plików (rc=1), wszystkie trzy katalogi istnieją.
5. Sumy PRZED w `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/CHAT-T-207_md5_przed.txt`, 41 linii (liczby per katalog w tabeli). Dodatkowo `find | wc -l` (wszystkie wpisy) i `find ! -type f ! -type d` = 0 w każdym katalogu (brak dowiązań i plików specjalnych).
6. Żywe dokumenty, wzorzec ze zlecenia (`~/_deploy_bak|public_html/chat.divezone.pl/_deploy_bak`): wyłącznie `CLAUDE.md` akapit „Kopie wdrożeń” i akapit „Wycofanie (ADR-141…)”. Historia, tylko liczone: `_docs/10` 1, `_docs/21` 2, `_docs/45` 0, `_reports/` 17 linii w 8 plikach, `_instances/*/tasks/` 13 linii w 7 plikach.

## KROK 2. Bramka, punkt po punkcie

| warunek | wynik |
|---|---|
| (a) 16 katalogów istnieje we wskazanym źródle | TAK, 10 w A, 6 w B |
| (b) żaden z 16 nie istnieje w `~/_claude_files/chat/backup/` | TAK, cel miał tylko `crontab.bak-embeddings-20260718-120641` |
| (c) ten sam system plików | TAK, `/dev/sda3`, dev 2051 |
| (d) crontab i skrypty bez `_deploy_bak` | TAK, 0 i 0 |
| (e) w żywych dokumentach jedyne ścieżki to „Wycofanie” i „Kopie wdrożeń” | TAK dla grepa z KROKU 1 pkt 6. Szerszy grep samego `_deploy_bak` dał jeszcze ogólne wzmianki bez ścieżki do konkretnej kopii, opisane w „Znaleziska poboczne” |

Wynik: przejście do KROKU 3.

## KROK 3. Przeniesienie

`mkdir -p ~/_claude_files/chat/backup` rc=0 (katalog już istniał). Każde `mv` osobnym `ssh`, warunek `test ! -e <cel>/<nazwa> && mv -n ... && test ! -e <źródło>/<nazwa> && test -d <cel>/<nazwa>` (sama `mv -n` w GNU zwraca 0 także wtedy, gdy nic nie przeniosła), przerwanie na pierwszym błędzie (`set -e`). Wszystkie 16 rc=0. Log: `_CC_BIEGI_CHAT/CHAT-T-207_mv_log.txt`.

Wykonane:

    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-159 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-160 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-176 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-177 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-178 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-179 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-195_20261105-140959 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-196_20261105-155528 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-200_20261201-182030 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-203_20261211-101321 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-105 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-113-fix /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-113-iter2 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-203_20261211-101321_newtmp2_divezone_chat /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-204_20261211-120717 /home/divezone/_claude_files/chat/backup/
    mv -n /home/divezone/_deploy_bak/CHAT-T-205_20261212-074645 /home/divezone/_claude_files/chat/backup/

**Droga odwrotu:** ten sam `mv -n` w przeciwną stronę, np. `mv -n /home/divezone/_claude_files/chat/backup/CHAT-T-159 /home/divezone/public_html/chat.divezone.pl/_deploy_bak/`, dla 10 nazw z A do A, dla 6 nazw z B do B.

## Tabela 16 katalogów

Cel dla wszystkich: `/home/divezone/_claude_files/chat/backup/<nazwa>`. Tryb przed = tryb po, właściciel `divezone:divezone` przed i po. Pliki = `find -type f | wc -l`, wpisy = `find | wc -l`.

| nazwa | źródło | tryb | pliki przed / po | wpisy przed / po | sumy md5 |
|---|---|---|---|---|---|
| CHAT-T-159 | A | drwxrwxr-x | 0 / 0 | 1 / 1 | brak plików |
| CHAT-T-160 | A | drwxrwxr-x | 5 / 5 | 10 / 10 | 5 zgodne |
| CHAT-T-176 | A | drwxrwxr-x | 4 / 4 | 8 / 8 | 4 zgodne |
| CHAT-T-177 | A | drwxrwxr-x | 2 / 2 | 6 / 6 | 2 zgodne |
| CHAT-T-178 | A | drwxrwxr-x | 2 / 2 | 6 / 6 | 2 zgodne |
| CHAT-T-179 | A | drwxrwxr-x | 3 / 3 | 7 / 7 | 3 zgodne |
| CHAT-T-195_20261105-140959 | A | drwx------ | 4 / 4 | 5 / 5 | 4 zgodne |
| CHAT-T-196_20261105-155528 | A | drwxrwxr-x | 2 / 2 | 3 / 3 | 2 zgodne |
| CHAT-T-200_20261201-182030 | A | drwxrwxr-x | 5 / 5 | 10 / 10 | 5 zgodne |
| CHAT-T-203_20261211-101321 | A | drwxrwxr-x | 3 / 3 | 7 / 7 | 3 zgodne |
| CHAT-T-105 | B | drwxrwxr-x | 3 / 3 | 4 / 4 | 3 zgodne |
| CHAT-T-113-fix | B | drwxrwxr-x | 2 / 2 | 3 / 3 | 2 zgodne |
| CHAT-T-113-iter2 | B | drwxrwxr-x | 1 / 1 | 2 / 2 | 1 zgodna |
| CHAT-T-203_20261211-101321_newtmp2_divezone_chat | B | drwxrwxr-x | 1 / 1 | 4 / 4 | 1 zgodna |
| CHAT-T-204_20261211-120717 | B | drwx------ | 2 / 2 | 3 / 3 | 2 zgodne |
| CHAT-T-205_20261212-074645 | B | drwx------ | 2 / 2 | 3 / 3 | 2 zgodne |

A = `/home/divezone/public_html/chat.divezone.pl/_deploy_bak/`, B = `/home/divezone/_deploy_bak/`. Razem 41 plików.

## KROK 4. Weryfikacja (uruchomiona)

1. `ls -A | wc -l`: A 12 → 2 (różnica 10), zostały dokładnie `SizeRecommender.php.bak_ATTR-T-073_20260803_151132` i `SizeRecommender.php.bak_ATTR-T-074b_20260803_205321`. B 93 → 87 (różnica 6), pozycji `CHAT-T-*` w B: 0. Cel 1 → 17.
2. `ls -ld` w nowym miejscu: tryb, właściciel, mtime identyczne jak w KROKU 1 (tabela).
3. Sumy PO w `_CC_BIEGI_CHAT/CHAT-T-207_md5_po.txt`, 41 linii. `diff` posortowanego PRZED (prefiks A i B zamieniony na cel) z posortowanym PO: pusty, rc=0.
4. Smoke: `curl -s -o /dev/null -w '%{http_code}' https://chat.divezone.pl/api/health` = 200, treść `{"status":"ok","php":"8.4.29","postgres":true,"mysql":true,...}`. `.htaccess` w `chat.divezone.pl/` (Sep 8) i `public/` (Dec 17) na miejscu, nietknięte.

## KROK 5. CLAUDE.md i status

- akapit „Wycofanie (ADR-141…)”: `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-195_20261105-140959/` → `~/_claude_files/chat/backup/CHAT-T-195_20261105-140959/`. Część o s81 bez zmian.
- akapit „Kopie wdrożeń”: zdanie o starych kopiach zastąpione zdaniem o przeniesieniu 2026-12-18 (CHAT-T-207), nazwach, 2 plikach ATTR i wspólnym `~/_deploy_bak/`. Zdanie „Nowych kopii tam nie zapisujesz.” zostało.
- `_docs/21_STATUS_PROJEKTU.md`: nowy wpis 4.43 na górze, istniejące wpisy bez zmian.

## Ścieżki zostawione na serwerze przez to zadanie

- `/home/divezone/_claude_files/chat/backup/` (istniał przed zadaniem, `mkdir -p` bez skutku) i w nim 16 przeniesionych katalogów z tabeli
- żadnego katalogu roboczego `_claude_files/chat/CHAT-T-207/` nie założono, nic nie zapisano poza `mv`

Pliki lokalne poza repo: `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/CHAT-T-207_md5_przed.txt`, `CHAT-T-207_md5_po.txt`, `CHAT-T-207_mv_log.txt`.

## Znaleziska poboczne (nie realizowane, do architekta)

1. `_docs/46_instrukcja_architekta.md` (instrukcja architekta, CC nie edytuje): „Chcesz czas deployu: `~/_claude_files/chat/backup/` (kopie sprzed 2026-12-18 w `_deploy_bak/`)”. Po przeniesieniu nawias jest nieaktualny.
2. `AGENTS.md` (plik niesledzony `??`, poza zakresem): akapit ŚWIAT 1 nadal opisuje backup do `_deploy_bak`. `_docs/45_handoff_20260716.md` to historia, ma 2 wzmianki `_deploy_bak/` bez ścieżki bezwzględnej.
3. W `~/_deploy_bak/` zostały pozycje spoza zakresu, które z nazwy wyglądają na czatowe: `SystemPrompt.php.20260714_163805`, `SystemPrompt.php.20260714_171811`, `tools.php.20260714_171811`, `newtmp2_20260714_T133`, `newtmp2_20260714_T134`, `t180B_20260729_191951`, `t180_20260729_175901`, `t180_20260729_181239_resend_ctrl.php.bak`. Nieruszone (zgoda 259b obejmuje dokładnie 16). Przynależności nie weryfikowałem.
4. `.sesja_CDK` w korzeniu repo (niesledzony) ma pierwszą linię `CDK`, a zadania mają prefiks `CHAT`. Projekt i ścieżka w pliku zgadzają się z repo.

## Czego NIE sprawdzałem

- zawartości plików w przeniesionych katalogach (zakaz zlecenia), tylko nazwy, liczby i md5
- pozostałych miejsc na serwerze poza trzema katalogami z KROKU 1 pkt 4 pod kątem odwołań do `_deploy_bak` (np. `~/_diag`, `~/security`, `~/.scripts`)
- serwera s81 (poza zakresem)

## Uwagi do przebiegu

- pierwsze wywołanie ssh przez zmienną w zsh nie wykonało się (`command not found`, brak podziału słów), nic nie trafiło na serwer. Powtórzone przez funkcję powłoki.
- lokalnie usunąłem 2 własne pliki tymczasowe porównania md5 w `/tmp` (`t207_pre_norm.txt`, `t207_po_sorted.txt`). Na serwerze żadnego `rm`.
- katalog `_CC_BIEGI_CHAT/CHAT-T-207_20261218_185202/` istniał przed moimi zapisami, nie założyłem go i nie ruszałem.

═══ CHAT-T-207 · BACKEND · DONE ═══
