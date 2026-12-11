═══ CHAT-T-204 · INTEGRATION · rotacja klucza purge LSCache (PURGE_KEY) ═══

# CHAT-T-204 — klucz `PURGE_KEY` ujawniony dwa razy, wymiana

Autor: architekt. Data: 2026-12-11. Karta: Chat - 167. Decyzja Karola Q256a. Zlecenie ma 6 kroków (KROK 0 do KROK 5).

## 1. Stan (pomiary architekta, repo 1d39bd6)

- Klucz to stała `PURGE_KEY` w `purge_litespeed.php`. Na produkcji plik leży w `~/public_html/newtmp2/purge_litespeed.php` (korzeń sklepu, dostępny z sieci). W repo: `_ops/newtmp2_root/purge_litespeed.php`. Commit w gicie ma placeholder, a prawdziwa wartość siedzi tylko w lokalnej, NIEZACOMMITOWANEJ zmianie i tak ma zostać.
- Ujawnienia: (1) CHAT-T-203, KROK 7: wartość pokazała się w wyniku narzędzia CC, bo nie zadziałał filtr maskujący (raport CHAT-T-203, sekcja o zdarzeniu z kluczem). (2) 2026-12-11: architekt wypisał `git diff` tego pliku z filtrem regex, który przepuścił krótki klucz. Obecna wartość jest też słaba: czytelna fraza, nie losowy ciąg.
- Plik jest w bazie Sentinela (`~/security/state/phpfiles_baseline.newtmp2.sha256`), więc jego zmiana wymaga deklaracji przez Karola.

## 2. Cel

Nowy, losowy klucz (co najmniej 32 bajty z CSPRNG, np. `openssl rand -hex 32`) na produkcji i w lokalnej kopii roboczej. Stary klucz przestaje działać. **Wartość klucza nie pojawia się nigdzie na wyjściu**: ani w wyniku narzędzia, ani w raporcie, commicie, logu, argumencie widocznym w `ps`, ani w adresie wpisanym do historii powłoki.

## 3. Czego NIE ruszasz

- Nie commitujesz pliku z kluczem. W gicie zostaje placeholder.
- Logika `purge_litespeed.php` poza linią `PURGE_KEY`.
- Inne pliki w `newtmp2`, `standalone/config/routes.php`, cudze zmiany w drzewie, ADR-y.

## 4. Kroki

### KROK 0 — odczyt
`git status -sb`. Przeczytaj `_ops/newtmp2_root/purge_litespeed.php` BEZ wypisywania wartości (np. `grep -c PURGE_KEY`, długość wartości, porównanie sum `sha256sum` między kopią lokalną a produkcyjną). Ustal i wypisz w raporcie wszystkie miejsca, które podają klucz przy wywołaniu (skrypty w repo, procedura w `CLAUDE.md`, skrypty na serwerze w `~/security`, `~/.scripts`, `~/_diag`), nie wypisując wartości.

### KROK 1 — plan i STOP (ADR-089)
Pokaż Karolowi: listę miejsc z KROK 0, sposób wygenerowania i przeniesienia klucza bez wypisywania (np. generowanie do pliku z `umask 077`, podmiana przez `sed` czytający plik, nie argument), kopię zapasową produkcyjnego pliku w `_deploy_bak/`, plan wycofania. Czekasz na „deployuj”.

### KROK 2 — po „deployuj”: wymiana
Backup, podmiana klucza na produkcji i w lokalnej kopii roboczej (oraz w każdym innym miejscu z KROK 0), usunięcie pliku tymczasowego z kluczem. `ea-php72 -l` na produkcyjnym pliku.

### KROK 3 — weryfikacja bez ujawnienia
- Suma `sha256` wartości klucza lokalnie = na produkcji (porównujesz sumy, nie wartości).
- Wywołanie ze STARYM kluczem: odmowa (podaj kod HTTP). Starego klucza nie wpisujesz do polecenia jawnie: czytasz go ze zrzutu sprzed zmiany, który kasujesz po teście.
- Wywołanie z NOWYM kluczem: purge działa (kod HTTP i treść odpowiedzi bez echa klucza).
- `grep` po raporcie, logach biegu i nowych commitach: żadna z wartości (stara, nowa) nie występuje.

### KROK 4 — deklaracja Sentinela
Gotowy blok `rebaseline.sh declared prod --files ...` dla `/home/divezone/public_html/newtmp2/purge_litespeed.php` według `CLAUDE.md`. Uruchamia go Karol, nie Ty.

### KROK 5 — dokumentacja, commit, raport
`_docs/44` PUŁAPKI: jedna linijka, że filtr maskujący w stylu „ciągi ≥ N znaków” przepuszcza krótkie sekrety, więc pliki z sekretami czyta się bez wypisywania wartości (dowód: CHAT-T-203, CHAT-T-204). `_docs/21` wpis NA GÓRZE. Git: `git pull --rebase --autostash` (sprawdź, że lokalna zmiana z kluczem wróciła), `git add` per ścieżka (nigdy plik z kluczem), `docs(CHAT-T-204): ...`, push. Raport `_reports/CHAT-T-204_rotacja-klucza-purge-lscache.md`, ścieżka w ostatniej linii odpowiedzi.

═══ CHAT-T-204 · INTEGRATION · rotacja klucza purge LSCache (PURGE_KEY) ═══
