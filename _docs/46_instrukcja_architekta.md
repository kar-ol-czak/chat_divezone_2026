# 46. Instrukcja architekta — od czego zacząć każde zadanie

**Dokument trwały. Czytany przez architekta (sesja czatu z Karolem), nie przez CC.**
CC ma swój odpowiednik: `CLAUDE.md`.

**Po co istnieje:** żeby nie robić rekonesansu przy każdym zadaniu i nie pisać
narzędzi, które już są. Powstał 2026-07-17, bo architekt cały dzień pisał SQL-e
od zera, nie wiedząc, że `_docs/42` + `_diag_local/chat_verification/` istnieją
od 2026-07-14 — odsyłacz do nich był tylko w `CLAUDE.md`, czyli w kanale CC.

**Ten plik jest CIENKI.** Mówi, **który dokument na które zadanie**. Nie kopiuje
ich treści — kopia rozjeżdża się cicho (to jest zasada projektu, nie stylistyka).

---

## 1. Zadanie → dokument (zacznij tutaj, zawsze)

| Karol mówi | Idź do | Co tam jest |
|---|---|---|
| „mam czaty do weryfikacji", „przejrzyj czaty" | **`_docs/42`** | procedura + gotowe narzędzia, patrz §2 |
| „dlaczego X nie działa", diagnoza pola/metryki | **`_docs/44`**, sekcja **PUŁAPKI** na końcu | inwentarz pól obu baz, skale metryk, rozjazdy kod↔ADR |
| „co dziś robimy", stan projektu | **Trello** (pobierz aktualny!) + `_docs/21` | tablica jest współdzielona, handoff bywa nieaktualny |
| „dlaczego zdecydowaliśmy X" | **`_docs/10`** | ADR-y. Korekta decyzji = nota w istniejącym ADR, nie nowy |
| infrastruktura, ścieżki, cache | **`CLAUDE.md`**, „Mapa infrastruktury" | jedno źródło prawdy, nie dubluj |
| pisanie tasku dla CC | `_instances/{nazwa}/tasks/` | konwencja: `CHAT-T-NNN_INSTANCJA_opis.md` |
| uruchomić CC, recenzję Codex/AGY z sesji | **§7 tego pliku** | komendy w tle przez DC, odbiór, `--resume` po „deployuj”. Karol nie przekleja promptów |
| „wczytaj prompt startowy", start sesji | **`_docs/47`** | treść instrukcji projektu (rola, adresy, dyscyplina). Karol wkleja tylko odsyłacz. Aktualizuje **architekt** |
| optymalizacja kosztu i jakości czatu, wybór modelu, skracanie instrukcji | **`_docs/48`** | wyniki panelu ekspertów 2026-12-01: zgodności, rozbieżności, model kosztu, plan zadań. Pakiet danych: CHAT-T-201 |
| dobór rozmiaru skafandra, „bot nie dobiera rozmiaru" | `standalone/src/Tools/SizeRecommender.php` + `_docs/44` PUŁAPKI | dane w **MySQL** `divezone_attr_size_charts` / `_chart_rows` / `_product_chart` (NIE Railway, NIE `divechat_size_*` — te są martwe od CHAT-T-103). Algorytm = **przecięcie wymiarów**, wszystkie równocenne (CHAT-T-161, ADR-032 aneks 1 w projekcie atrybutów). Chart identyfikuje `product_id`, fallback `brand`+`gender`+`chart_type`+`category_hint` |

**Reguła pierwszeństwa:** gdy `_docs/02`, `_docs/04` lub `CLAUDE.md` mówią co innego
niż **`_docs/44`** — obowiązuje `44`, bo opisuje realny kod, tamte bywają projektowe.

---

## 2. Narzędzia — NIE pisz nowych, zanim nie sprawdzisz tych

**Katalog: `_diag_local/chat_verification/`** (wersjonowany w git; sekrety czyta
z `.env`, który jest ignorowany). Uruchamiaj **z tego katalogu**: `python3 <skrypt>`.

| skrypt | co robi |
|---|---|
| `_conn.py` | wspólne połączenie. Parser `.env` odporny na 1 zepsuty klucz (ADR-088). **Zero sekretów na sztywno** |
| `list_open_problems.py` | otwarte problemy + notatki recenzenta. `--full` = przebiegi, `--dump PLIK` = do pliku |
| `show_conversation.py <conv_id>` | pełny przebieg rozmowy. `--tools` = z `tool_result` |
| `sql.py` | **SQL na Railway PG** — z pliku, stdin, `-c`, albo `--file`. Omija pułapkę apostrofów (§4) |
| `mysql.py` | **SQL read-only na MySQL PrestaShop** — `-c`, `--file`, stdin, `--json`. Idzie przez SSH+`ea-php84`+`MysqlConnection` (host=localhost, zdalnie niedostępny). Omija pułapkę hasła/`~/.my.cnf` (§4) |
| `mysql_dev.py` | **SQL read-only na bazie DEV sklepu (`divezone_dev`)** — `-c`, `--file`, stdin, `--json`. paramiko, poświadczenia z `parameters.php` DEV czytane po stronie serwera, dwie bramki nazwy bazy. Działa na macOS i Windows od CHAT-T-194 |
| `mysql_pmk.py`, `ssh_pmk.py` | odpowiedniki `mysql.py` i `ssh` przez paramiko (powstały dla VM Windows, gdzie `ssh.exe` spod Desktop Commandera zwraca 255). Od CHAT-T-194 także macOS. Wszystkie trzy wymagają wpisu `[divezonededyk.smarthost.pl]:5739` w `~/.ssh/known_hosts` (`RejectPolicy`) |
| `check_deploy.py <ścieżka>` | **kontrola wdrożenia**: md5 local↔prod + `php -l` (ea-php84) + smoke `/api/health` |
| `replay.py` | **odtworzenie rozmowy na PROD** przez `POST /api/chat` (HMAC jak widget). `-m "tresc"` albo `--from-conversation N` (powtarza 1. pytanie usera). `--show-tools` = pełny przebieg. Sekret `DIVECHAT_SECRET` przez `Config::load()` (§3), nie parsuj `.env`. Dokleja prefiks `[REPLAY]`, wyłącznik `--no-marker`. To JEDYNY sposób, by architekt sam zweryfikował fix bez klikania w widget |

`sql.py` i `check_deploy.py` powstały 2026-07-17, `mysql.py` — 2026-07-19, `replay.py` — 2026-07-25 (CHAT-T-169)
(Chat-37). Każdy to rzecz, którą pisano od zera po kilka razy, zanim trafiła tu.

**Zasada:** nowe narzędzie dokładaj do tego katalogu **i dopisz je do tej tabeli**.
Narzędzie poza katalogiem = narzędzie, które zginie po sesji.

---

## 3. Gdzie są dane i sekrety (nie szukaj, nie zgaduj)

**Sekrety: wyłącznie `.env` w katalogu projektu.** Nigdy w kodzie, nigdy w tym pliku.
`_conn.py` i `sql.py` czytają go same — nie parsuj `.env` ręcznie.

| co | gdzie |
|---|---|
| **Railway PG** (JEDYNA aktywna baza czatu) | `DATABASE_URL` w `.env`. Tabele `divechat_*`, `encyclopedia_chunks`. **Aiven = martwy** |
| **MySQL PrestaShop** (read-only) | `.env`, user `divezone_chat_reader`, baza `divezone_2025`. Ceny, dostępność, `pr_specific_price`. **Hasło w apostrofach** (ADR-088) |
| **SSH** | `ssh -p 5739 divezone@divezonededyk.smarthost.pl`. Domyślny CLI = PHP 8.3; do 8.4 użyj `ea-php84` |
| **Backend na serwerze** | `~/public_html/chat.divezone.pl/src\|public\|config` — **BEZ prefiksu `standalone/`** (w repo jest) |
| **Sklep + moduł + panel** | `~/public_html/newtmp2/` — **to PRODUKCJA**, mimo nazwy „tmp" |

**Railway bywa zawodny wieczorami** (straty pakietów ~15-22 CEST). Ponów albo tunel
przez smarthost. To znany objaw, nie nowa awaria.

---

## 4. Pułapki narzędziowe (kosztowały czas, nie powtarzaj)

- **MySQL PrestaShop: łączy się przez `DB_HOST/DB_PORT/DB_NAME_PROD/DB_USER/DB_PASSWORD`**,
  NIE `PS_DB_*` (te martwe, tylko prefiks w `MobileAuthenticator.php:145`). Źródło:
  `src/Database/MysqlConnection.php:33-39`. Nie zgaduj z nazwy — użyj `mysql.py`.
- **MySQL CLI po SSH jest zaminowane 2×:** (a) `~/.my.cnf` na serwerze wymusza user
  `divezone_sklep_tmp2`, nadpisując `-u`; (b) hasło ma `^`, ginie w cudzysłowiu bash.
  Nie walcz z tym — `mysql.py` idzie przez `MysqlConnection` (realna ścieżka, ADR-088).
- **Zagnieżdżony heredoc przez SSH gubi się cicho:** `ssh 'bash -s' <<'REMOTE'` z
  wewnętrznym `cat > /tmp/x.php <<'PHP'` daje exit 0 i PUSTY stdout (plik nie powstaje).
  Do PHP na serwerze: `printf '%s' "$PHP" | base64` → `echo $B64 | base64 -d | ea-php84`
  (kod musi zaczynać się od `<?php`). Tak robi `mysql.py`.
- **Apostrofy giną w łańcuchu SSH→zsh→bash→psql.** Użyj `sql.py`. Ręcznie: zapisz SQL
  do pliku na serwerze (`cat > /tmp/q.sql << 'EOF'`), literały przez `chr()||`.
- **`psql -c` wielokrotne** rozwija `$$` w shellu. Użyj heredoc `psql -f -` albo `sql.py`.
- **MCP `postgresql__query` celuje w martwy Aiven** (ENOTFOUND). Nie używaj — `sql.py`.
- **`pg_dump` wymaga libpq ≥ 18.4** (homebrew 14 odrzuca mismatch z serwerem 18.3).
- **`mtime` na produkcji NIE mówi, kiedy był deploy** — `rsync -t` przenosi znacznik
  ze źródła. Chcesz czas deployu: `~/_claude_files/chat/backup/` (kopie sprzed 2026-12-18 w `_deploy_bak/`), dump, commit.
- **Baza pisze UTC, serwer chodzi CEST (+2).** `06:55` w bazie = `08:55` na serwerze.
- **`timeout` nie istnieje w zsh na macOS.**
- **Desktop Commander:** ścieżka alternuje `/Users/karol/...` ↔ `/Volumes/karol/...`
  (ten sam share SMB). ENOENT na jednej → spróbuj drugiej. `view` nie działa na SMB,
  `read_file` działa. `edit_block` lepszy niż `str_replace` przy strzałkach (`→`).
- **Trello `move_card` wymaga jawnego `boardId`** (mimo że opis mówi „opcjonalny").
  Po timeoucie/błędzie: **najpierw** `get_cards_by_list_id`, dopiero potem ponowienie.

---

## 5. Dyscyplina (to, co ratuje najwięcej czasu)

1. **Sprawdź, zanim stwierdzisz.** Nie sprawdziłeś → napisz „nie sprawdziłem" albo
   nie pisz wcale. „X nie działa, bo Y" wymaga źródła: plik+linia / tabela+zapytanie / URL.
2. **Nazwa pola nie jest jego znaczeniem.** Dwa pytania: **co realnie zawiera** i
   **KTO to czyta**. Drugie ważniejsze — pole może mieć poprawną treść i być martwe
   (`divechat_knowledge`: 37 wpisów, zero odczytów). Lista: `_docs/44` PUŁAPKI.
3. **Zanim uznasz coś za niezrobione — sprawdź, czy nie jest już zrobione gdzie indziej.**
   Ta instrukcja istnieje, bo tej zasady nie zastosowałem do niej samej.
4. **Weryfikacja obala Twoją tezę → powiedz to wprost, osobnym zdaniem, ZANIM
   pójdziesz dalej:** „Myliłem się. Twierdziłem X. Jest Y, źródło Z." Nie chowaj
   korekty w środku dokumentu.
5. **Nie zamykaj karty bez własnej weryfikacji** (SSH, md5, zapytanie — **nie raport CC**).
   Raport CC to hipoteza do sprawdzenia, nie dowód.
6. **Dokument bez odsyłacza jest martwy.** Nowy dokument → od razu wepnij go tam, gdzie
   ktoś go znajdzie: dla architekta **tu (§1)**, dla CC w `CLAUDE.md`.

---

## 6. Wnioski z 2026-07-17 (dzień, który wygenerował ten plik)

**CC złapało trzy błędy specyfikacji architekta w jednym tasku** (CHAT-T-148):
skalę problemu migawki (5 → realnie 80 flag), błąd logiczny o dokładności rollbacku,
i niebezpieczny blanket-rsync (`config/tools.php` = fatal 500). **Raport CC czytaj
jak recenzję, nie jak sprawozdanie** — brama STOP (ADR-089) istnieje właśnie po to.

**Architekt złapał dwa własne:** sufit `rrf_score` cytowany z wyliczenia (0,065)
zamiast z pomiaru (**0,1230**), oraz `mtime` potraktowany jako dowód czasu deployu.
**Cytuj pomiar, nie wyliczenie.**

**Trzy dokumenty tego samego dnia zaczęły kłamać po wdrożeniu** (`_docs/44` mówił
„ZEPSUTE" o naprawionym `knowledge_gap`, `CLAUDE.md` reklamował martwą
`divechat_knowledge`). **Po każdym deployu sprawdź, czy dokumentacja nie stała się
nieaktualna** — zwłaszcza ta, która opisuje pułapki.

---

## 7. Uruchamianie CC i recenzji z sesji (bez przeklejania przez Karola)

Źródło: warsztat sesji 01NmW2J9 (repo divezone-security, biegi SENT-T-351..357), przekazany przez Karola 2026-11-05. Flagi sprawdzone `--help` 2026-11-05: `claude` (`-p`, `--output-format stream-json`, `--verbose`, `--permission-mode bypassPermissions`, `--model`, `--resume`), `codex exec` (`--skip-git-repo-check`, `-s`, `-m`, `-c`), `agy` (`--mode`, `--sandbox`, `--print-timeout`, `--settings` niesprawdzone). Wywołanie DC trwa najwyżej ok. 60 s, więc wszystko idzie w tle. Odczyty przepuszczaj przez `| tr '<>' '{}'`, bo DC obcina wyjście na `>`.

Katalog biegów: `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/` (poza repo, żeby `stream.jsonl` nie trafił do gita). Gdy DC `write_file` nie pisze poza repo, zapisz prompt jako `<repo>/<ZADANIE>_prompt.tmp` i przenieś `mv`.

**Start CC.** Każda linia osobno, każda z `|| exit 1`. Nie łącz `mkdir && mv && cd && nohup … &`, bo `&` puszcza w tło cały łańcuch, a błąd `mv` po cichu nic nie uruchamia.

    B=/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/<ZADANIE>_$(date +%Y%m%d_%H%M%S)
    mkdir -p -m 700 "$B" || exit 1
    mv <repo>/<ZADANIE>_prompt.tmp "$B/prompt.txt" || exit 1
    cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026 || exit 1
    nohup claude -p "$(cat $B/prompt.txt)" --output-format stream-json --verbose --permission-mode bypassPermissions --model claude-opus-5-5 > $B/stream.jsonl 2> $B/stderr.txt < /dev/null &
    echo $! > $B/pid

**Odbiór.** `ps -p $(cat $B/pid) -o etime= || echo KONIEC`, ostatnia wiadomość: `grep '"type":"result"' $B/stream.jsonl | tail -1`. Na czekanie ustaw przypomnienie w sesji (`send_later`), nie pętlę `sleep`.

**STOP (ADR-089) i „deployuj”.** CC w `-p` kończy bieg na STOP. Gdy Karol napisze „deployuj”, kontynuujesz ten sam bieg: `claude -p "deployuj" --resume <session_id> …`, z tymi samymi flagami. `session_id` bierzesz z linii `result` w `stream.jsonl`. Sam nie wydajesz „deployuj”.

**Recenzja Codex** (z katalogu repo, w tle, około 5-10 min). Pakiet zaczyna się linią „ROLA: RECENZJA, tylko odczyt. Nie uruchamiasz poleceń zmieniających pliki.”, potem pytanie otwarte, format odpowiedzi, na końcu `## SPEC` z treścią.

    R=/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/REVIEW_<ZADANIE>; mkdir -p -m 700 "$R"
    nohup codex exec --skip-git-repo-check -s read-only -m gpt-5.6-sol -c model_reasoning_effort=high "$(cat $R/pakiet_N.md)" > $R/codex_N.md 2> $R/codex_N.log < /dev/null &

**Recenzja zadania dotykającego sekretu** (np. `purge_litespeed.php`, `.env`): recenzent czyta pliki w całości, prośba „pomiń linię z kluczem” nic nie gwarantuje, a treść idzie do zewnętrznego modelu. Daj mu osobny katalog z kopią speca i kopią pliku z kluczem zastąpionym placeholderem, uruchom z tego katalogu i sprawdź `grep -c -F -f` brak wartości w kopii. Źródło: CHAT-T-205, 2026-12-11 (pierwszy bieg AGY przerwany, zdążył przeczytać tylko spec i dokumentację, klucz nie wyszedł).

Pusty `codex_N.md`: sprawdź `tail $R/codex_N.log`, bo Codex potrafi wyczerpać limit („You've hit your usage limit”).

**Recenzja zastępcza AGY** (gdy Codex ma limit). Pakiet zaczyna się linią: „WAŻNE: nie uruchamiasz żadnych poleceń terminala. Używasz wyłącznie narzędzia odczytu plików.” Dopisz limit długości, np. „najwyżej 1200 słów”, bo przy `--print-timeout 900s` odpowiedź bywała ucinana.

    nohup agy -p "$(cat $R/pakiet_N.md)" --model gemini-4-hydrogen-high --mode plan --sandbox --settings '{"permissions":{"allow":["read_file(*)"]}}' --print-timeout 1500s > $R/agy_N.md 2> $R/agy_N.log < /dev/null &
