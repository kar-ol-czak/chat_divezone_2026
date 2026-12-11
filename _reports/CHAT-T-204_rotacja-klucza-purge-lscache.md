═══ CHAT-T-204 · INTEGRATION · KROK 1 / STOP ═══

# CHAT-T-204: rotacja klucza purge LSCache (PURGE_KEY), raport cząstkowy

Data: 2026-12-11. Baza: commit 6668ff0. Zlecenie: `_instances/integration/tasks/CHAT-T-204_INTEGRATION_rotacja-klucza-purge-lscache.md` (KROK 0 do KROK 5, kompletne).
Status: **KROK 0 wykonany, KROK 1 = STOP (ADR-089). Na produkcji nic nie zmieniono.** Czekam na „deployuj” i na odpowiedzi Q1 do Q3.

Wartości kluczy w tym raporcie nie występują. Podaję wyłącznie długość i pierwsze 16 znaków sumy sha256 wartości (`sha16`).

## KROK 0: odczyt

### Stan repo
- `git status -sb`: `main...origin/main`, cudze niezacommitowane: `_docs/scripts/railway_monitor_guard.sh`, `standalone/config/routes.php`, plus `_ops/newtmp2_root/purge_litespeed.php` (zmiana z kluczem). Nie ruszam żadnej.
- `_ops/newtmp2_root/purge_litespeed.php`: 157 linii, `grep -c PURGE_KEY` = 2 (definicja stałej w sekcji „KLUCZ DOSTĘPU” i porównanie `hash_equals` w sekcji „Autoryzacja”). `git diff --stat`: 1 linia zmieniona, czyli tylko linia stałej.
- W HEAD stała ma placeholder o długości 21 znaków. Lokalnie wartość ma 19 znaków, `sha16 dbe91ff6331b23f9`.
- Skrypt nie odsyła klucza w odpowiedzi. Komunikaty `echo` to: 403, 400 (prefiks, brak tagów, złe znaki), `OK: purge N tag(ów)`, `Prefiks`, `Nagłówek` (tylko tagi). Klucz przyjmowany wyłącznie z `?k=` (GET).

### Miejsca z kluczem (pomiar 2026-12-11, przeszukanie zawartości plików wzorcem czytanym z pliku `-f`, nie z argumentu)

| # | Miejsce | Stan | Dowód |
|---|---|---|---|
| 1 | PROD `~/public_html/newtmp2/purge_litespeed.php` | ten sam klucz, plik bajtowo identyczny z lokalnym | wartość: 19 znaków, `sha16 dbe91ff6331b23f9`. Plik: 6391 B, `divezone:divezone 644`, sha256 pliku `a7d74046f3f5d248` lokalnie i na PROD. `ea-php72 -l`: bez błędów. W bazie Sentinela `phpfiles_baseline.newtmp2.sha256` |
| 2 | lokalnie `_ops/newtmp2_root/purge_litespeed.php` | ten sam klucz, niezacommitowany | jak wyżej |
| 3 | lokalnie `.env`, linia 11, `PURGE_KEY=` | ten sam klucz, bez cudzysłowów | `sha16 dbe91ff6331b23f9`, `cmp` z wartością z pliku PHP: identyczne. `.env` jest w `.gitignore`. W `.env.example` brak `PURGE_KEY`. **To jest źródło klucza dla wywołań**: CHAT-T-203 wołał `purge_litespeed.php?all=1` przez `curl -K -` ze stdin (raport CHAT-T-203, sekcja o LSCache) |
| 4 | DEV `~/public_html/dev.divezone.pl/purge_litespeed.php` | **ten sam klucz**, plik bajtowo identyczny z PROD | `cmp` z plikiem PROD: identyczne, `sha16` wartości `dbe91ff6331b23f9`. W bazie Sentinela `phpfiles_baseline.dev.divezone.pl.sha256`. Zlecenie tego miejsca nie wymienia, patrz Q1 |
| 5 | logi dostępowe serwera | klucz w adresie (`?k=`), więc zapisuje się w logu z natury | `~/access-logs/divezone.pl.divezone.smarthost.pl-ssl_log` i `~/logs/divezone.pl.divezone.smarthost.pl-ssl_log-Dec-2026.gz`: po 1 linii z `purge_litespeed`, ta sama linia zawiera klucz. Żądanie `[11/Dec/2026:11:16:15 +0100] GET /purge_litespeed.php?all=1&k=<MASKA>` HTTP 200, czyli flush z CHAT-T-203. Okno: pliki w `~/access-logs` i `~/logs` z mtime < 8 dni, pierwsze 40 plików. `dev.divezone.pl-ssl_log`: 0 wywołań |
| 6 | lokalny transkrypt sesji CC | 1 plik w `~/.claude/projects/...Chat-dla-klientow-2026/` | to zdarzenie z CHAT-T-203. `~/.zsh_history`, `~/.bash_history`: 0 |

### Gdzie klucza NIE ma (sprawdzone)
- Serwer: `~/security`, `~/.scripts`, `~/_diag`, `~/scripts`, `~/bin` (rekurencyjnie), `crontab -l` (0 linii z kluczem, 0 linii z `purge`/`flush_all`/`litespeed`), `~/.bash_history`, `~/.bashrc`, `~/.bash_profile`, `~/.profile`, `~/.my.cnf`, `~/public_html/chat.divezone.pl` bez `vendor` (w tym produkcyjny `.env` czatu: 0 linii `PURGE_KEY=`), korzeń `newtmp2` (głębokość 1), `newtmp2/modules/divezone_chat`, kopie `purge_litespeed*` w `_deploy_bak` (brak). Inne pliki `purge_litespeed*` w `~` do głębokości 5: tylko PROD i DEV.
- Repo: żaden skrypt (`*.sh`, `*.py`, `*.php`, `*.js`, `*.mjs`) nie woła `purge_litespeed.php` ani nie czyta `PURGE_KEY`. `CLAUDE.md` każe czyścić LSCache po deployu modułu, ale nie podaje adresu ani klucza. Wzmianki o `PURGE_KEY` w `_docs/21`, `_docs/45`, raporcie CHAT-T-203 i zleceniu to opisy bez wartości.
- Historia gita (`git log --all -S`): 0 commitów z wartością.

### Czego NIE sprawdziłem
- Całego drzewa `newtmp2` rekurencyjnie (tylko korzeń i moduł czatu), katalogów `vendor`.
- Starszych archiwów logów niż 8 dni i plików poza pierwszymi 40. Pierwsze pełne przeszukanie wszystkich logów przerwałem po 300 s, bo trwało za długo.
- Historii przeglądarki Karola, maszyny wirtualnej, innych komputerów.

### Zdarzenia w KROK 0 (jawnie)
1. **Na wyjściu narzędzia pojawił się 1 znak starego klucza (z 19).** Sprawdzałem, czy wartość w `.env` jest w cudzysłowie, poleceniem `cut -c1` z podmianą cudzysłowu na `Q`. Wartość nie miała cudzysłowu, więc wypisał się jej pierwszy znak. Klucz i tak idzie do wymiany.
2. `git log -S"$(cat plik)"` podał starą wartość jako argument lokalnego procesu `git` na kilka sekund (widoczna w `ps` dla użytkownika `karol` na Macu). Na wyjściu się nie pojawiła. W KROK 2 i 3 nie używam podstawienia wartości do argumentu żadnego zewnętrznego procesu.
3. Pułapka narzędziowa: `grep` w powłoce CC to funkcja z `~/.claude/shell-snapshots/`, która przy `grep -r` pomija `.env`. Pierwsze przeszukanie repo nie znalazło `.env`. Powtórzyłem przez `/usr/bin/grep` i `find -print0 | xargs`, które znalazło miejsce nr 3.
4. Pliki tymczasowe na serwerze (`/dev/shm/t204_*`): po przerwaniu sondy usunięte, kontrola `ls /dev/shm | grep -c '^t204_'` = 0. Lokalny katalog roboczy `/tmp/t204.ByAlQK` (umask 077) trzyma kopię starego klucza do testu w KROK 3, usunę go po teście.

## KROK 1: plan (czeka na „deployuj”)

### Generowanie i przeniesienie bez wypisywania
1. Lokalnie: `umask 077`, `openssl rand -hex 32 > /tmp/t204.ByAlQK/new.key` (32 bajty z CSPRNG, 64 znaki hex). Brak wyjścia. Kontrola: `wc -c` = 64, `sha16`.
2. Przeniesienie na serwer przez stdin ssh, nie argument: `ssh ... 'umask 077; cat > /dev/shm/t204_new.key' < new.key`.
3. Podmiana linii stałej przez `perl`, który czyta klucz z pliku wewnątrz skryptu (`open` w bloku `BEGIN`), więc wartość nie trafia do argv ani do `ps`. Klucz jest hex, więc bez problemów z ucieczką znaków. Na serwerze: edycja kopii w `/dev/shm`, kontrole na kopii, potem `cat kopia > plik` (zostaje inode, właściciel i `644`).
4. Kontrole przed nadpisaniem (same liczby): `grep -c PURGE_KEY` = 2, liczba zmienionych linii względem oryginału = 1 (`diff | grep -c '^[<>]'` = 2, bez wypisania diffa), `sha16` wartości w kopii = `sha16` lokalnego `new.key`, `ea-php72 -l` kopii bez błędów.
5. Lokalnie ta sama podmiana `perl` w `_ops/newtmp2_root/purge_litespeed.php` i w `.env` linia 11 (`PURGE_KEY=`). Plik PHP dalej niezacommitowany, w HEAD zostaje placeholder.
6. DEV (miejsce nr 4) według odpowiedzi na Q1.

### Kopia zapasowa
- PROD: `~/_deploy_bak/CHAT-T-204_<ts>/purge_litespeed.php.bak`, katalog `700`, plik `600`. **Poza docrootem i bez rozszerzenia `.php`**: kopia z ważnym starym kluczem w katalogu dostępnym z sieci byłaby nadal działającym endpointem. `~/public_html/newtmp2/_deploy_bak` nie istnieje (zwraca 404), konwencja z innych tasków to `~/_deploy_bak/` w katalogu domowym.
- DEV (jeśli Q1 = a albo c): analogicznie do tego samego katalogu kopii.
- Lokalnie: kopia pliku PHP i `.env` do `/tmp/t204.ByAlQK/` (umask 077).
- Kontrola kopii: `cmp` z oryginałem przed podmianą.

### Weryfikacja (KROK 3)
- `sha16` nowej wartości: lokalny plik PHP = `.env` = PROD (= DEV).
- Stary klucz: z `/tmp/t204.ByAlQK/old.key` przez `curl -K -` (konfiguracja z adresem budowana wbudowanym `printf` powłoki, przekazana na stdin), oczekiwane HTTP 403.
- Nowy klucz: tak samo, oczekiwane HTTP 200 i `OK: purge 1 tag(ów)`. Zapytanie `?tag=T204NOOP`: tag przechodzi whitelistę `^[A-Za-z0-9]{1,20}$` i nie odpowiada żadnej stronie, więc purge nie zrzuca realnego cache (w CHAT-T-203 był pełny flush `all=1`, tu nie jest potrzebny). Treść odpowiedzi sprawdzam `grep -cF -f` na obu kluczach = 0.
- `/usr/bin/grep -cF -f` starego i nowego klucza po raporcie, logu biegu i nowych commitach = 0.
- Potem usunięcie `old.key`, `new.key`, kopii `.env` lokalnie i `/dev/shm/t204_*` na serwerze, kontrola `ls`.

### Plan wycofania
- Gdy po podmianie skrypt zwraca 500 albo `ea-php72 -l` pada: `cat ~/_deploy_bak/CHAT-T-204_<ts>/purge_litespeed.php.bak > ~/public_html/newtmp2/purge_litespeed.php`, kontrola sha256 pliku = `a7d74046f3f5d248`. Lokalnie przywrócenie pliku PHP i `.env` z `/tmp/t204.ByAlQK/`.
- Wycofanie przywraca ujawniony klucz, więc to tylko awaryjne wyjście do ponownej próby, nie stan docelowy.
- Wycofanie zmienia plik monitorowany, więc wymaga ponownej deklaracji Sentinela.

### Deklaracja Sentinela (KROK 4, podgląd, uruchamia Karol)
Token `prod` to alias `newtmp2`, token `dev` to alias `dev.divezone.pl` (odczyt z `~/security/rebaseline.sh`, rozwiązywanie aliasów w trybie `declared`). Bloki podam w raporcie końcowym po podmianie:
```
printf '%s\n' /home/divezone/public_html/newtmp2/purge_litespeed.php > /dev/shm/decl_prod.txt
~/security/rebaseline.sh declared prod --files /dev/shm/decl_prod.txt
# → zapyta [tak/NIE], wpisz: tak
```
Jeśli Q1 = a albo c, osobny blok dla DEV (drzewa nie mogą iść w jednej deklaracji):
```
printf '%s\n' /home/divezone/public_html/dev.divezone.pl/purge_litespeed.php > /dev/shm/decl_dev.txt
~/security/rebaseline.sh declared dev --files /dev/shm/decl_dev.txt
# → zapyta [tak/NIE], wpisz: tak
```

## Pytania do Karola

- **Q1, kopia DEV z tym samym kluczem.** (a) ta sama nowa wartość na DEV co na PROD, jedna wartość w `.env`. (b) DEV bez zmian, stary ujawniony klucz dalej działa na `dev.divezone.pl`. (c) osobny losowy klucz dla DEV, nowa zmienna w `.env`. **Rekomendacja: (a).** Ten sam serwer i to samo konto, żaden skrypt nie woła DEV, a (b) zostawia działający wyciek.
- **Q2, rozbieżność z instrukcją globalną.** Instrukcja globalna zakazuje `rm` (kwarantanna przez `mv`), zlecenie każe usunąć plik tymczasowy z kluczem. Kwarantanna sekretu przeczy celowi zadania, więc pliki tymczasowe z kluczami usuwam `rm` według zlecenia. Kopie zapasowe produkcji zostają.
- **Q3, znalezisko poboczne (poza zakresem, nie realizuję).** Klucz w parametrze GET `?k=` zapisuje się w logu dostępowym serwera przy każdym wywołaniu, więc nowy klucz też się tam znajdzie przy pierwszym purge. Propozycja osobnego zadania: klucz w nagłówku HTTP zamiast w adresie. Wymaga zmiany logiki `purge_litespeed.php`, której to zlecenie zabrania ruszać.

═══ CHAT-T-204 · INTEGRATION · KROK 1 / STOP ═══
