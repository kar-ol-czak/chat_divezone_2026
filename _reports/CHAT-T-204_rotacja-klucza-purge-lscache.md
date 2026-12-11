═══ CHAT-T-204 · INTEGRATION · DEPLOYED / STOP ═══

# CHAT-T-204: rotacja klucza purge LSCache (PURGE_KEY)

Data: 2026-12-11. Zlecenie: `_instances/integration/tasks/CHAT-T-204_INTEGRATION_rotacja-klucza-purge-lscache.md` (commit 6668ff0). Raport cząstkowy KROK 1: commit 0eaae75.
Decyzje Karola po STOP: „deployuj”, Q1 = a (DEV ta sama nowa wartość), Q2 = pliki tymczasowe z kluczami `rm` po teście, Q3 = osobne zadanie Q258a.

**Status: DEPLOYED na PROD i DEV, stary klucz martwy (403). STOP: nowa wartość trafiła do lokalnego transkryptu sesji CC przez mechanizm harnessu (sekcja „Zdarzenie”). Decyzja Karola, czy rotować ponownie. Deklaracja Sentinela czeka na Karola (KROK 4).**

Wartości kluczy w tym raporcie nie występują. Podaję długość i pierwsze 16 znaków sumy sha256 wartości (`sha16`). Stary klucz: 19 znaków, `sha16 dbe91ff6331b23f9`. Nowy klucz: 64 znaki hex, `sha16 c53b4b17a2de6c48`.

## KROK 0: miejsca z kluczem (pomiar 2026-12-11, szczegóły w 0eaae75)

| # | Miejsce | Przed | Po |
|---|---|---|---|
| 1 | PROD `~/public_html/newtmp2/purge_litespeed.php` | stary | nowy |
| 2 | lokalnie `_ops/newtmp2_root/purge_litespeed.php` (niezacommitowany) | stary | nowy, w HEAD dalej placeholder |
| 3 | lokalnie `.env` linia 11 `PURGE_KEY=` (źródło klucza dla `curl -K -`) | stary | nowy |
| 4 | DEV `~/public_html/dev.divezone.pl/purge_litespeed.php` | stary | nowy (Q1 = a) |
| 5 | logi dostępowe `divezone.pl` (`?k=` w adresie) | 1 żądanie ze starym kluczem (flush CHAT-T-203) | dochodzą 2 żądania testowe z KROK 3 (stary i nowy klucz), patrz Q258a |
| 6 | lokalny transkrypt CC | 1 plik ze starym (CHAT-T-203) | patrz „Zdarzenie” |

Nie ma klucza w: `~/security`, `~/.scripts`, `~/_diag`, `~/scripts`, `~/bin`, crontab, dotfiles domowe, `.env` czatu na PROD, skrypty repo, historia gita, `CLAUDE.md`.
Nie sprawdzone: całe drzewo `newtmp2` rekurencyjnie, `vendor`, archiwa logów starsze niż 8 dni, przeglądarka i inne maszyny.

## KROK 2: wymiana

- Generowanie: `openssl rand -hex 32` do pliku w katalogu `700` z `umask 077`. Kontrola: 64 znaki, tylko `[0-9a-f]`.
- Przeniesienie na serwer: stdin ssh do `/dev/shm/t204_new.key` (`umask 077`). Podmiana: `perl` czyta klucz z pliku w bloku `BEGIN`, wartość nie występuje w argv.
- Kopie zapasowe PROD i DEV: `~/_deploy_bak/CHAT-T-204_20261211-120717/purge_litespeed.php.newtmp2.bak` i `.dev.bak`, katalog `700`, pliki `600`, poza docrootem, bez rozszerzenia `.php`. `cmp` z oryginałem: zgodne, sha256 pliku `a7d74046f3f5d248` (oba).
- Kontrole na kopii roboczej przed nadpisaniem (PROD i DEV): `grep -c PURGE_KEY` = 2, zmienione linie = 1 (`diff | grep -c '^[<>]'` = 2), `sha16` wartości = `sha16` klucza, `ea-php72 -l` bez błędów. Nadpisanie `cat kopia > plik`.
- Po zapisie PROD i DEV: 6436 B (było 6391, różnica 45 = 64 minus 19), `divezone:divezone 644`, sha256 pliku `38cfe5a8c3d95f25`, `ea-php72 -l`: „No syntax errors detected”.
- Lokalnie: plik PHP ta sama podmiana, `php -l` bez błędów, sha256 pliku `38cfe5a8c3d95f25` (= PROD). `.env`: 1 linia `PURGE_KEY=`, zmieniona 1 linia, 112 linii przed i po, `-rw-------`.
- Pliki tymczasowe na serwerze: `ls /dev/shm | grep -c '^t204_'` = 0 po każdym kroku.

## KROK 3: weryfikacja bez ujawnienia

- `sha16` nowej wartości: lokalny plik PHP = `.env` = PROD = DEV = `c53b4b17a2de6c48`.
- PROD przez publiczną trasę (Cloudflare → serwer), klucz w konfiguracji `curl -K -` na stdin, adres z cache-busterem w nanosekundach, zapytanie `?tag=T204NOOP` (nie odpowiada żadnej stronie):
  - stary klucz: **HTTP 403**, `403 Forbidden: zły lub brak klucza (?k=).`
  - nowy klucz: **HTTP 200**, `OK: purge 1 tag(ów).`, `Prefiks: PSd6615`, `Nagłówek: X-Litespeed-Purge2: tag=PSd6615_T204NOOP`
  - w treści odpowiedzi: 0 wystąpień obu kluczy (`grep -cF -f`).
- DEV: z zewnątrz każde żądanie dostaje 302 do Cloudflare Access (`divezone.cloudflareaccess.com/cdn-cgi/access/login/dev.divezone.pl`), też bez klucza, więc test HTTP z Maca nie dochodzi do skryptu. Test z serwera z `--resolve dev.divezone.pl:443:193.93.88.95` (klucze na stdin ssh, w `/dev/shm`, skasowane): stary **HTTP 403**, nowy **HTTP 200** (`Prefiks: PSfe1e4`), 0 wystąpień kluczy w treści. Pierwsza próba z `--resolve ...:127.0.0.1` dała 404 dla obu kluczy (LiteSpeed nie obsługuje vhosta na loopbacku), stąd adres publiczny serwera.
- `grep -cF -f` obu kluczy po raporcie, `_docs/21`, `_docs/44` i treści nowego commita: wynik w sekcji „Kontrola przed commitem” niżej.
- Pliki tymczasowe z kluczami lokalnie (`/tmp/t204.ByAlQK`: stary, nowy, kopie `.env` i pliku PHP): usunięte `rm` po teście (Q2). Kopie produkcyjne w `~/_deploy_bak/` zostają.

## Zdarzenie: nowa wartość w lokalnym transkrypcie sesji CC

Mylilem się. W planie KROK 1 twierdziłem, że podmiana przez `perl` czytający klucz z pliku nie wypisze nowej wartości nigdzie. Stało się inaczej, źródło niżej.
- Lokalna podmiana w pliku **śledzonym przez gita** (`_ops/newtmp2_root/purge_litespeed.php`) poleceniem Bash wyzwoliła w harnessie Claude Code zapis diffu tego pliku do metadanych wyniku narzędzia: `toolUseResult.bashEditDiff`, wpis nr 270 w `~/.claude/projects/-Users-karol-Documents-3-DIVEZONE-Aplikacje-Chat-dla-klientow-2026/3aa9f964-a791-45f8-8ec5-817462ca5764.jsonl`, 2026-12-11 11:07:49 UTC. Diff zawiera starą i nową wartość.
- Dowód, że wartość nie weszła do kontekstu modelu: w tym wpisie `message.content` i `stdout` nie zawierają żadnej z wartości (sprawdzenie programem, wynik `False`/`False`). Wynik narzędzia, który widział model, był czysty.
- Plik transkryptu ma `-rw-------`, właściciel `karol`. Interfejs CC prawdopodobnie wyświetlił ten diff w terminalu Karola pod poleceniem. Tego nie da się sprawdzić z mojej strony.
- `.env` (nieśledzony) i pliki na serwerze nie wyzwoliły takiego zapisu. W pozostałych 6 wpisach `bashEditDiff` tej sesji nie ma żadnej wartości klucza.
- Ocena: stary klucz jest martwy, więc cel „stary przestaje działać” spełniony. Nowy klucz jest na tym samym Macu, w pliku dostępnym tylko dla Karola, i prawdopodobnie w przewijaniu terminala. Warunek zlecenia „wartość nie pojawia się nigdzie na wyjściu” **nie jest spełniony**.

### Opcje (decyzja Karola)
- **(A) Ponowna rotacja bez śledzonego pliku.** Nowy klucz tylko na PROD, DEV i w `.env`. Lokalny `_ops/newtmp2_root/purge_litespeed.php` wraca do placeholdera z HEAD (`git checkout` tego jednego pliku), więc nie ma czego diffować. Dodatkowa korzyść: znika stała zmiana z sekretem w drzewie roboczym, którą `git diff` architekta już raz ujawnił. Zmiana względem zlecenia (miało być „i w lokalnej kopii roboczej”), więc wymaga zgody. Koszt: druga deklaracja Sentinela dla obu drzew.
- **(B) Bez ponownej rotacji, czyszczenie śladu.** Usunięcie wartości z wpisu 270 transkryptu (podmiana na maskę w pliku `.jsonl`) i wyczyszczenie przewijania terminala. Klucz zostaje.
- **(C) Bez zmian.** Ryzyko akceptowane: plik `600` na własnym Macu.
- Rekomendacja: **(A)**. Usuwa przyczynę, a nie tylko ślad. Przy (A) wpis 270 dalej zawiera wartość, ale już martwą.

## KROK 4: deklaracja Sentinela (uruchamia Karol, dwa osobne drzewa)

Tokeny z `~/security/rebaseline.sh` (rozwiązywanie aliasów w trybie `declared`): `prod` = `newtmp2`, `dev` = `dev.divezone.pl`. Deploy nie dodał nowej klasy, `composer dump-autoload` nie był uruchamiany.

PROD:
```
# Lista tylko-do-odczytu w /dev/shm (/tmp ma noexec)
printf '%s\n' \
  /home/divezone/public_html/newtmp2/purge_litespeed.php \
  > /dev/shm/decl_prod.txt
~/security/rebaseline.sh declared prod --files /dev/shm/decl_prod.txt
# → zapyta [tak/NIE], wpisz: tak
```

DEV:
```
printf '%s\n' \
  /home/divezone/public_html/dev.divezone.pl/purge_litespeed.php \
  > /dev/shm/decl_dev.txt
~/security/rebaseline.sh declared dev --files /dev/shm/decl_dev.txt
# → zapyta [tak/NIE], wpisz: tak
```

Przy opcji (A) obie deklaracje trzeba będzie powtórzyć po ponownej podmianie. Można je zrobić teraz albo dopiero po decyzji.

## KROK 5: dokumentacja i git

- `_docs/44` sekcja „PUŁAPKI — ŚCIĄGA”: jedna linijka. Filtr maskujący przepuszcza krótkie sekrety, więc pliki z sekretem czyta się przez `grep -c`, długość i sha256. Funkcja `grep` w powłoce CC pomija `.env` przy `grep -r`. Zmiana śledzonego pliku z sekretem przez Bash zapisuje diff w transkrypcie. Dowód: CHAT-T-203, CHAT-T-204.
- `_docs/21`: wpis 4.40 na górze.
- Commit: wyłącznie raport, `_docs/21`, `_docs/44`. Plik z kluczem i `.env` poza commitem.

## Zdarzenia poboczne w biegu (jawnie)

1. KROK 0: na wyjściu narzędzia pojawił się 1 znak STAREGO klucza (`cut -c1`). Klucz jest już martwy.
2. KROK 0: `git log -S"$(cat plik)"` dał starą wartość jako argument lokalnego procesu `git` na kilka sekund.
3. KROK 3: pierwsze dwa żądania na DEV z Maca (stary i nowy klucz) poszły przez Cloudflare do Cloudflare Access, który zwrócił 302 z pełnym adresem (z kluczem) w parametrze przekierowania. Przekierowania nie wypisałem, sprawdziłem tylko `grep -c`. Klucz był więc w żądaniu do Cloudflare Access. Ta sama infrastruktura Cloudflare obsługuje każde wywołanie PROD (`server: cloudflare`), więc ekspozycja jest tego samego rodzaju co przy każdym zwykłym purge.
4. KROK 3: każde wywołanie z `?k=` zapisuje klucz w logu dostępowym serwera, w tym 2 żądania testowe PROD i 2 DEV z KROK 3. To jest temat Q258a.

## Kontrola przed commitem

`/usr/bin/grep -cF -f` (wzorzec z pliku) na plikach do commita, przed commitem:

| Plik | stary klucz | nowy klucz |
|---|---|---|
| ten raport | 0 | 0 |
| `_docs/21_STATUS_PROJEKTU.md` | 0 | 0 |
| `_docs/44_slownik_pol_i_metryk.md` | 0 | 0 |

`git diff --cached` (pełna treść commita) i treść commitu po zapisie: mierzone tak samo, wynik w odpowiedzi konsolowej (pomiar po zapisie raportu nie może być w samym raporcie). Potem `rm` plików tymczasowych z kluczami.

═══ CHAT-T-204 · INTEGRATION · DEPLOYED / STOP ═══
