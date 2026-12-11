═══ CHAT-T-205 · INTEGRATION · klucz purge LSCache w nagłówku zamiast w adresie ═══

# CHAT-T-205 — `?k=` zapisuje klucz w logach dostępowych serwera

Autor: architekt. Data: 2026-12-11. Karta: Chat - 168. Decyzja Karola Q258a. Poprzednik: CHAT-T-204 (rotacja, zamknięta). Zlecenie ma 7 kroków (KROK 0 do KROK 6).

## 1. Stan (pomiary architekta, 2026-12-11)

- `purge_litespeed.php` (PROD `~/public_html/newtmp2/`, DEV `~/public_html/dev.divezone.pl/`, repo `_ops/newtmp2_root/`): klucz pobierany z `$_GET['k']`, porównanie `hash_equals` z `PURGE_KEY` (sekcja „Zabezpieczenie” na początku skryptu). Parametr w adresie trafia do logu dostępowego przy każdym wywołaniu (raport CHAT-T-204, KROK 0, punkt 5).
- Wywołujący: na serwerze brak (crontab 0 trafień, `~/security`, `~/.scripts`, `~/scripts` 0 trafień). W repo czatu klucz podaje procedura czyszczenia LSCache po deployu modułu, którą wykonuje CC (`curl` z kluczem z `.env`, raport CHAT-T-203). Pliki w `_instances/*/tasks/` wymieniają skrypt tylko jako „nie ruszać”. Innych repozytoriów w `/Users/karol/Documents/3_DIVEZONE/` nie przeszukałem w całości: to zrobisz w KROK 0.

## 2. Cel

1. Skrypt przyjmuje klucz WYŁĄCZNIE z nagłówka HTTP `X-Purge-Key` (`$_SERVER['HTTP_X_PURGE_KEY']`, `is_string`, `hash_equals`). Klucz w `?k=` jest odrzucany 403, także gdy nagłówek jest poprawny, żeby nikt nie wrócił do starego sposobu (awaria głośna: komunikat w odpowiedzi „klucz w adresie niedozwolony, użyj nagłówka X-Purge-Key”, bez echa wartości).
2. Każdy wywołujący z KROK 0 przechodzi na nagłówek. Wywołanie `curl` czyta klucz z `.env` i podaje nagłówek przez plik konfiguracyjny albo stdin (`curl -K -` / `-H @plik`), nigdy jako argument widoczny w `ps`.
3. Dokumentacja procedury purge (miejsce ustalisz w KROK 0, np. `CLAUDE.md` sekcja o cache po wdrożeniu do modułu) opisuje nowy sposób.
4. PROD i DEV dostają ten sam plik (dziś są bajtowo identyczne, raport CHAT-T-204).

## 3. Czego NIE ruszasz

- Wartość `PURGE_KEY` (bez rotacji). Wartość nie pojawia się na wyjściu żadnego narzędzia, w raporcie ani commicie.
- Pułapka z CHAT-T-204 (`_docs/44`): zmiana śledzonego pliku zapisuje diff w lokalnym zapisie sesji CC (`bashEditDiff`), łącznie z liniami kontekstu. Linia `PURGE_KEY` leży kilka linii nad sekcją sprawdzania klucza, więc może trafić do kontekstu diffu. Wymóg: sposób edycji lokalnej kopii opisz w STOP (KROK 2) i uzasadnij, dlaczego linia klucza nie wejdzie do diffu. Po KAŻDEJ zmianie lokalnego pliku z kluczem policz wystąpienia wartości (`grep -c -F -f`) w bieżącym zapisie sesji w `~/.claude/projects/` i w `stream.jsonl` biegu. Wynik > 0: zatrzymaj się, zamaskuj tak jak w aneksie CHAT-T-204 (skrypt czytający klucz z `.env`, znacznik `[REDACTED-CHAT-T-205]`) i zgłoś w raporcie.
- Logika purge poza sekcją pobierania i sprawdzania klucza.
- `standalone/`, moduł, `routes.php`, cudze zmiany w drzewie, ADR-y.

## 4. Kroki

### KROK 0 — odczyt i inwentarz wywołujących
`git status -sb`. Przeczytaj skrypt bez wypisywania linii `PURGE_KEY` (`/usr/bin/grep -v`). Przeszukaj (`/usr/bin/grep`, nie funkcja powłoki) cały `/Users/karol/Documents/3_DIVEZONE/` i serwer (`~/`, crontab, skrypty) pod kątem `purge_litespeed` i `?k=`. Lista wywołujących do raportu. Wywołujący spoza repo czatu (inne projekty): NIE zmieniasz ich, wypisujesz i STOP w KROK 2, bo po zmianie przestaną działać.

### KROK 1 — mutant przed zmianą (PROD, tag `T205NOOP`, nie czyści prawdziwego cache)
Nagłówek z poprawnym kluczem, bez `?k=` → oczekiwane 403 (dzisiejszy kod nie czyta nagłówka). `?k=` → 200. Zapisz kody.

### KROK 2 — STOP (ADR-089)
Pokaż Karolowi: diff sekcji klucza (bez wartości), listę wywołujących i ich zmian, plan wycofania (kopia `.bak` poza docrootem jak w CHAT-T-204). Czekasz na „deployuj”.

### KROK 3 — po „deployuj”: wdrożenie
Backup PROD i DEV, wgranie pliku na oba (bez przenoszenia wartości klucza przez wyjście), `ea-php72 -l` na obu, zmiana wywołujących z KROK 0.

### KROK 4 — weryfikacja (PROD i DEV, tag `T205NOOP`; DEV z serwera, bo stoi za Cloudflare Access)
- Nagłówek z poprawnym kluczem → 200.
- `?k=` z poprawnym kluczem, bez nagłówka → 403 z komunikatem z 2.1.
- `?k=` i poprawny nagłówek razem → 403.
- Nagłówek ze złym kluczem → 403. Brak klucza → 403.
- Log dostępowy z okna testu: zero wystąpień wartości klucza (`grep -c -F -f plik`, plik z `umask 077`, potem `rm`).
- Wartość klucza: zero wystąpień w logu tego biegu, raporcie, commicie.

### KROK 5 — deklaracja Sentinela
Gotowe bloki `rebaseline.sh declared prod` i `declared dev` dla obu plików `purge_litespeed.php`, jak w raporcie CHAT-T-204. Uruchamia Karol.

### KROK 6 — dokumentacja, commit, raport
Dokumentacja procedury purge (2.3). `_docs/21` wpis NA GÓRZE. Git: `git pull --rebase --autostash` (lokalna zmiana z kluczem ma wrócić nietknięta, porównaj sumą sha256 wartości), `git add` per ścieżka, nigdy plik z kluczem ani `.env`. Commit `docs(CHAT-T-205): ...`, push. Raport `_reports/CHAT-T-205_klucz-purge-w-naglowku.md`, ścieżka w ostatniej linii odpowiedzi.

═══ CHAT-T-205 · INTEGRATION · klucz purge LSCache w nagłówku zamiast w adresie ═══
