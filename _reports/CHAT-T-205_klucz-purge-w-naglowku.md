═══ CHAT-T-205 · INTEGRATION · DEPLOYED ═══

# CHAT-T-205: klucz purge LSCache w nagłówku X-Purge-Key zamiast `?k=`

Data: 2026-12-11. Zlecenie: `_instances/integration/tasks/CHAT-T-205_INTEGRATION_klucz-purge-w-naglowku.md` (commit e619ccd, 7 kroków, kompletne). Bazowy HEAD: e619ccd.

**Status: DEPLOYED na PROD i DEV (2026-12-12 07:46:51 CET), zweryfikowane. Deklaracja Sentinela czeka na Karola (KROK 5).**
Raport STOP (KROK 0–2): commit 707b5f2. Decyzje po STOP: „deployuj”, Q1 = Q260a (PROD i DEV teraz, skryptu KNR nie ruszam, kartę dla KNR zakłada architekt), Q2 = `CLAUDE.md`, Q3 = bez rotacji (logi czyta to samo konto, które ma klucz w pliku, a Cloudflare widzi także nagłówki).

Wartości klucza w tym raporcie nie ma. Klucz opisuję długością i pierwszymi 16 znakami sumy sha256 wartości (`sha16`): 64 znaki, `sha16 c53b4b17a2de6c48` (ta sama wartość co po CHAT-T-204). Zgodne wartości mają: `.env`, lokalny plik PHP, PROD i DEV.

Rozbieżność tożsamości: `.sesja_CDK` ma prefiks `CDK`, a zadania tego repo noszą prefiks `CHAT-T`. Ścieżka repo zgadza się ze zleceniem, więc wykonuję je według zlecenia.

## KROK 0: odczyt i inwentarz wywołujących

### Skrypt
- Lokalny `_ops/newtmp2_root/purge_litespeed.php`: 157 linii, różni się od HEAD wyłącznie linią `PURGE_KEY` (porównanie obu plików po odfiltrowaniu linii `PURGE_KEY`: identyczne). Wartość klucza występuje w nim 1 raz, w HEAD 0 razy. Linia `const PURGE_KEY = …` to linia 29 (pomiar na e619ccd), sprawdzanie klucza to linie 34–39.
- PROD `~/public_html/newtmp2/purge_litespeed.php` i DEV `~/public_html/dev.divezone.pl/purge_litespeed.php`: md5 `e77b18852312603b30f33c22d7bc4cc0` oba, sha256 pliku `38cfe5a8c3d95f25` oba, równy sha256 lokalnej kopii. 6436 B, `divezone:divezone 644`.

### Wywołujący: przeszukanie plików (tylko nazwy plików, `grep -rl`)
- **Mac, cały `/Users/karol/Documents/3_DIVEZONE/`**: 215 plików z `purge_litespeed`, 1 katalog nieczytelny (`_KOPIE_MIGRACJA_SECURITY/SENT-T-289/proby/fake_bin/crontab`, brak uprawnień). Rolę każdego pliku ustaliłem licznikami (trafienia, `purge_litespeed.php?…k=`, `curl … purge_litespeed`, `X-Purge-Key`, liczba wystąpień wartości klucza). Wartość klucza: 0 wystąpień we wszystkich 215 plikach, łącznie z transkryptami biegów `_CC_BIEGI_CHAT/*/stream*.jsonl` i kopią recenzji `REVIEW_CHAT-T-205/izolowany/purge_litespeed.php`. Wyjątek to lokalny plik PHP (1).
- **Serwer**: crontab 0 trafień. `~/` bez `public_html`, logów, poczty i cache: 41 plików, wszystkie to bazy i logi Sentinela (`~/security/…`), listy rsync, statystyki awstats i webalizer, rozpoznanie `_recon/SENT-T-355`, kopie `_deploy_bak/CHAT-T-204_*`. W żadnym nie ma wywołania z `?k=` ani `curl` (licznik 0). `public_html` bez cache, img, vendor: tylko oba pliki skryptu.

| Wywołujący | Gdzie | Rola | Skutek zmiany | Co robię |
|---|---|---|---|---|
| Procedura purge po deployu modułu (CC) | repo czatu, bez pliku skryptu. Wywołanie ad hoc `curl -K -` z kluczem z `.env` (CHAT-T-199, CHAT-T-203, CHAT-T-204). `CLAUDE.md` sekcja „CACHE po wdrożeniu do modułu” mówi tylko „wyczyścić LSCache” | jedyny wywołujący z repo czatu | `?k=` → 403 | nowa procedura (niżej), zapis w `CLAUDE.md` (Q2) |
| `Konkurs_na_recenzje/dev/purge_dev.sh` | **inne repo (KNR)**, wykonywalny, 2026-10-13 | purge DEV po tagach. Klucz czyta na serwerze z DEV pliku PHP wyrażeniem `sed -n "s/^const PURGE_KEY = '\([^']*\)';.*/\1/p"`, podaje `?k=` przez `curl -K -`, UA `KNR-T-005-purge` | **przestanie działać (403)** | nie zmieniam, Q1 |
| `Konkurs_na_recenzje/docs/30_handoffs/KNR-T-003_RAPORT.md` | inne repo (KNR) | jednorazowe polecenie purge PROD (`?k=…&category=`) zapisane w raporcie, nie skrypt | powtórzenie da 403 | nie zmieniam, Q1 |
| `_INCYDENT_20261119_klucze_api/RAPORT.md` | poza repo czatu | ręczny pełny flush `?all=1` w incydencie 19.11 | powtórzenie da 403 | nie zmieniam, informacja |
| `_docs/45_handoff_20260716.md` sekcja 8 | repo czatu | historyczny handoff, przykład `curl` z `?k=` | dokument historyczny | nie zmieniam |
| `Nowy_Desing_Divezone_2026/…/H46_…`, `Atrybuty_produktow_2026/_reports/ATTR-T-052_deploy.md`, repozytoria Security | inne repo | wzmianka, bez wywołania | brak | brak |

Zmiana zachowuje bez zmian linię `const PURGE_KEY = '…';`, więc wyrażenie `sed` w skryptach KNR dalej wyciąga klucz. Po stronie KNR wystarczy przenieść klucz z `url` do linii `header = "X-Purge-Key: …"` w konfiguracji `curl -K -` (curl na serwerze 7.61.1, curl na Macu 8.7.1).

### Logi dostępowe PROD i DEV (bez wartości parametrów)
Okno: od 2026-10-31 13:10 (pierwszy wpis archiwum `-Nov-2026.gz`) do 2026-12-11 18:56 (bieżący `~/access-logs`). Przeszukane wszystkie pliki `~/access-logs/*` i `~/logs/*` (226 plików, każda domena). Skrypt wypisywał tylko IP, datę, metodę, ścieżkę, NAZWY parametrów, kod i UA. Wartość klucza w wyniku: 0.

| Data (CET) | Log | IP źródła | Parametry | Kod | UA | Źródło (dopasowanie) |
|---|---|---|---|---|---|---|
| 2026-11-20 12:12:57 | PROD | 172.64.198.108 (Cloudflare) | k, all | 200 | curl/8.7.1 | incydent 19.11 (`_INCYDENT_20261119`, 13:12 czasu Kairu) |
| 2026-12-01 13:25:01 | PROD | 162.158.103.135 (Cloudflare) | k, all | 200 | curl/8.7.1 | CHAT-T-199 (bieg `20261201_132226`) |
| 2026-12-11 11:16:15 | PROD | 172.64.198.108 (Cloudflare) | all, k | 200 | curl/8.7.1 | CHAT-T-203 |
| 2026-12-11 12:07:57 ×2 | PROD | 172.64.198.108 (Cloudflare) | tag, cb, k | 403, 200 | curl/8.7.1 | CHAT-T-204 (stary, nowy klucz) |
| 2026-12-11 12:08:34–35 ×2 | DEV | 193.93.88.95 (serwer) | tag, cb, k | 403, 200 | curl/7.61.1 | CHAT-T-204 z serwera |
| 2026-12-11 18:55:58 ×2 | PROD | 172.64.200.154 (Cloudflare) | tag, cb / tag, cb, k | 403, 200 | curl/8.7.1 | ten bieg, KROK 1 |

- **Nieznanych wywołujących w oknie: brak.** Ograniczenie: PROD stoi za Cloudflare, więc log ma adres krawędzi Cloudflare, nie klienta. Przypisanie do Maca Karola opiera się na UA `curl/8.7.1` (wersja curl na tym Macu) i zgodności czasu z biegami CC i incydentem.
- Przed oknem (logi już nie istnieją, tylko statystyki awstats, ścieżka bez adresu): październik 2026 PROD 1 żądanie, DEV 6 żądań (zgodne z KNR-T-003 i KNR-T-005), lipiec 2026 wzmianka w awstats PROD (wdrożenie CHAT-T-127). Adresów IP z tego okresu nie da się ustalić.
- **Bieżąca wartość klucza jest w logu dostępowym 3 razy** (żądania 200 z 12:07:57 PROD, 12:08:35 DEV i 18:55:58 PROD z KROK 1). Zmiana na nagłówek tego nie usuwa. Patrz Q3.
- Log ModSecurity `~/logs/modsec_audit.log` (284 MB): ostatni zapis 2026-08-10, czyli dziś nieaktywny. 0 wpisów `purge_litespeed`. Zapisuje sekcję B (nagłówki żądania), więc po ponownym włączeniu nagłówek `X-Purge-Key` trafiłby tam przy każdym oznaczonym żądaniu. Informacja do Q3.

## KROK 1: mutant przed zmianą (PROD, publiczny adres, tag `T205NOOP`)
Klucz w konfiguracji `curl -K -` na stdin (wbudowane `read` i `printf`), adres z cache-busterem w nanosekundach. 2026-12-11 17:55:58 UTC.

| Przypadek | Oczekiwane | Wynik |
|---|---|---|
| A: nagłówek `X-Purge-Key` z poprawnym kluczem, bez `?k=` | 403 (dzisiejszy kod nie czyta nagłówka) | **403** `403 Forbidden: zły lub brak klucza (?k=).` |
| B: `?k=` z poprawnym kluczem, bez nagłówka (kontrola dodatnia) | 200 | **200** `OK: purge 1 tag(ów).`, `Nagłówek: X-Litespeed-Purge2: tag=PSd6615_T205NOOP` |

Obie odpowiedzi: `cache-control: no-cache, no-store, must-revalidate` (ustawiane dziś poza skryptem), `cf-cache-status: DYNAMIC`. Wartość klucza w odpowiedziach: 0. Czy nagłówek dochodzi do PHP przez LiteSpeed, rozstrzygnie dopiero test dodatni w KROK 4. Jeśli nie dojdzie: przywracam backup i STOP.

## KROK 2: STOP

### Diff sekcji klucza (wersja z placeholderem, czyli przyszła treść commita)
Ta sama transformacja idzie na plik z kluczem. Linia `const PURGE_KEY = …` nie zmienia się i nie występuje w diffie.

```diff
@@ -22,7 +22,7 @@
 //   ?tag=<goły>[,<goły>...]  → dowolny surowy tag (whitelist ^[A-Za-z0-9]{1,20}$)
 //   ?all=1                   → awaryjny pełny flush "*" (NIE domyślny)
 //   ?prefix=PSxxxxx          → override prefiksu (walidacja ^PS[0-9a-f]{5}$), domyślnie liczony runtime
-// Zabezpieczenie: ?k=<KLUCZ> + hash_equals. NOWY klucz — NIE kopiować starego z flush_all.
+// Zabezpieczenie: nagłówek HTTP X-Purge-Key + hash_equals (CHAT-T-205). Parametr k w adresie → 403. NOWY klucz — NIE kopiować starego z flush_all.
 
 // ── KLUCZ DOSTĘPU (NOWY, nie z flush_all_litespeed.php) ─────────────────────────
 // TODO(Karol): ustaw własny sekret przed deployem do root newtmp2.
@@ -31,12 +31,24 @@
 header('Content-Type: text/plain; charset=utf-8');
 
 // ── Autoryzacja ────────────────────────────────────────────────────────────────
-$providedKey = isset($_GET['k']) && is_string($_GET['k']) ? $_GET['k'] : '';
-if (!hash_equals(PURGE_KEY, $providedKey)) {
+header('Cache-Control: no-store');
+// CHAT-T-205: klucz WYŁĄCZNIE z nagłówka X-Purge-Key. Parametr k w adresie (w każdej postaci) zapisuje się w logu dostępowym, więc 403.
+if (array_key_exists('k', $_GET)) {
     http_response_code(403);
-    echo "403 Forbidden: zły lub brak klucza (?k=).\n";
+    echo "403 Forbidden: klucz w adresie niedozwolony, użyj nagłówka X-Purge-Key.\n";
     exit;
 }
+if (PURGE_KEY === '' || PURGE_KEY === 'ZMIEN_MNIE_CHAT_T_127') {
+    http_response_code(500);
+    echo "500: PURGE_KEY nieustawiony (pusty albo placeholder z repo), skrypt nie działa.\n";
+    exit;
+}
+$providedKey = isset($_SERVER['HTTP_X_PURGE_KEY']) && is_string($_SERVER['HTTP_X_PURGE_KEY']) ? $_SERVER['HTTP_X_PURGE_KEY'] : '';
+if ($providedKey === '' || !hash_equals(PURGE_KEY, $providedKey)) {
+    http_response_code(403);
+    echo "403 Forbidden: zły lub brak klucza (nagłówek X-Purge-Key).\n";
+    exit;
+}
 
 // ── Prefiks instalacji ───────────────────────────────────────────────────────────
@@ -131,7 +143,7 @@
-    echo "Użycie: ?k=KLUCZ&product=123,124&manufacturer=7 | &home=1 | &search=1 | &tag=SR | &all=1\n";
+    echo "Użycie: nagłówek X-Purge-Key: KLUCZ oraz ?product=123,124&manufacturer=7 | &home=1 | &search=1 | &tag=SR | &all=1\n";
```

Kolejność sprawdzeń: najpierw `k` w adresie (403), potem pusty klucz albo placeholder (500), potem nagłówek (403). `Cache-Control: no-store` jest wysyłany przed każdą odpowiedzią, także 403 i 500. Reszta logiki purge bez zmian.

### Testy przed wdrożeniem (bez produkcji)
- `php -l` lokalnie (PHP 8.6) i `ea-php72 -l` na serwerze (plik z placeholderem w `/dev/shm`, usunięty): „No syntax errors detected”.
- Zachowanie: `php -S` na kopiach w `/tmp` (placeholder oraz kopia z kluczem testowym `T205_DUMMY_…`, nie z prawdziwym). 13 z 13 zgodnie z oczekiwaniem:

| Przypadek | Kod |
|---|---|
| placeholder w pliku + nagłówek | 500 |
| nagłówek poprawny (kontrola dodatnia) | 200 |
| nagłówek poprawny + `?k=`, `?k=0`, `?k[]=x`, `?k`, `?%6B=x` | 403 ×5, komunikat „klucz w adresie niedozwolony…” |
| `?k=` poprawny bez nagłówka / z nagłówkiem | 403 / 403 |
| nagłówek zły, nagłówek pusty, brak klucza | 403 ×3 |
| nagłówek poprawny bez tagów | 400 |

Każda odpowiedź miała `Cache-Control: no-store`.

### Edycja lokalnej kopii z kluczem: sposób i dowód, że linia klucza nie wejdzie do diffu harnessu
- **Pomiar mechanizmu** (`toolUseResult.bashEditDiff` w 106 wpisach transkryptów tego projektu): kontekst hunka zawsze ≤ 3 linie (132 hunki 3/3, reszta mniej). Zapis obejmuje każdy plik w katalogu repo: 86 śledzonych, 17 nieśledzonych, 2 ignorowane. Poza katalogiem repo 0 plików. **Uwaga:** wpis w `_docs/44` (PUŁAPKI) mówi „zmiana ŚLEDZONEGO pliku”. Pomiar pokazuje szerszy zakres, bo zapisywane są też pliki nieśledzone, a nowy plik (`created`) trafia tam w całości. Wniosek: żadnego pliku z kluczem nie tworzę w repo (kopie i pliki tymczasowe wyłącznie w `/tmp/t205.*`, katalog `700`).
- **Geometria:** zmiany w liniach 25 oraz od 34. Linie 26–33 (8 linii) zostają bez zmian, a to więcej niż 2 × 3. Wychodzą więc dwa osobne hunki: pierwszy kończy kontekst na linii 28, drugi zaczyna go od linii 31. Linia 29 (klucz) i 30 są poza oboma. Nagłówek `Cache-Control` celowo stoi w nowym bloku od linii 34, a nie zaraz pod `Content-Type` (linia 31). Tam jego kontekst sięgałby linii 29.
- **Próba na harnessie:** kopia HEAD (placeholder) jako `_diag_local/t205/probe_purge_litespeed.php` (nieśledzony, bez sekretu), na niej dokładnie ta sama komenda co docelowo. Wpis 279 bieżącego transkryptu: hunki `-22,7`, `-31,10`, `-131,7`, w żadnym nie ma linii `const PURGE_KEY`.
- **Komenda docelowa (KROK 3):** `python3 -I /tmp/t205.*/transform.py <plik> <plik>`, czyli zapis w miejscu, ten sam i-węzeł, bez pliku tymczasowego w repo. Skrypt sprawdza, że każdy z 3 fragmentów występuje dokładnie raz i że linia klucza ma po zmianie tę samą treść i pozycję (porównanie sha256 linii). W przeciwnym razie przerywa bez zapisu. Kopia przed zmianą: `/tmp/t205.*/local_before.php`, `600`.
- **Kontrola po zmianie:** `grep -c -F -f` wartości w bieżącym transkrypcie `~/.claude/projects/…/979b35d0-….jsonl` i w `_CC_BIEGI_CHAT/CHAT-T-205_20261211_184839/stream.jsonl`. Wynik > 0: stop i maskowanie jak w aneksie CHAT-T-204 (znacznik `[REDACTED-CHAT-T-205]`). Stan na koniec KROK 2: 0 w obu i 0 we wszystkich transkryptach projektu.

### Commit z placeholderem (2.5), bez `git add` pliku z kluczem
```
cp .git/index /tmp/t205.X/idx
export GIT_INDEX_FILE=/tmp/t205.X/idx TMPDIR=/tmp
BLOB=$(git hash-object -w /tmp/t205.X/new_commit.php)      # HEAD + transformacja, placeholder
git update-index --cacheinfo 100644,"$BLOB",_ops/newtmp2_root/purge_litespeed.php
git diff --cached --name-status                             # wyłącznie ta ścieżka
git commit -m "fix(CHAT-T-205): klucz purge w naglowku X-Purge-Key (Chat-168)"
cp /tmp/t205.X/idx .git/index
```
Bramki: `git ls-tree -r HEAD | wc -l` rzędu setek, `git show HEAD:<plik>` zawiera placeholder i 0 wystąpień wartości. Plik roboczy i nowy HEAD mają być identyczne po odfiltrowaniu linii `PURGE_KEY`. `sha16` wartości w pliku roboczym bez zmian. `git diff` tego pliku nie uruchamiam (wypisałby linię klucza, tak samo jak dziś).

### Wdrożenie (KROK 3) bez przenoszenia klucza
1. Backup: `~/_deploy_bak/CHAT-T-205_<ts>/purge_litespeed.php.newtmp2.bak` i `.dev.bak`. Katalog `700`, pliki `600`, poza docrootem, bez rozszerzenia `.php`, `cmp` z oryginałem.
2. Na serwerze ten sam `transform.py` (przez base64 do `/dev/shm`, `/usr/bin/python3.12`) na żywym pliku, wynik do `/dev/shm/t205_*` (`umask 077`). Klucz nie opuszcza serwera.
3. Kontrole przed podmianą: `ea-php72 -l`, sha256 wyniku równy sha256 lokalnego pliku roboczego po zmianie (czyli bajtowo identyczne), wartość klucza nadal ma `sha16 c53b4b17a2de6c48`. Podmiana `cat tmp > plik` (zachowuje właściciela i `644`), `rm` plików `/dev/shm/t205_*`, kontrola `ls /dev/shm | grep -c '^t205_'` = 0. Najpierw PROD, potem DEV.
4. Lokalna kopia: sposób opisany wyżej.

### Nowa procedura purge (wywołujący z repo czatu)
```
read -r K < <(/usr/bin/grep '^PURGE_KEY=' .env | cut -d= -f2-)
printf 'url = "https://divezone.pl/purge_litespeed.php?%s&cb=%s"\nheader = "X-Purge-Key: %s"\n' "product=123" "$(date +%s)$RANDOM" "$K" \
  | curl -s -K - -w '\nHTTP=%{http_code}\n'; unset K
```
`read` i `printf` to polecenia wbudowane, więc klucz nie występuje w argv żadnego procesu. Do curl trafia przez stdin. KROK 4 wykonam dokładnie tym wywołaniem z `tag=T205NOOP`.

### Plan wycofania
- PROD i DEV: `cat ~/_deploy_bak/CHAT-T-205_<ts>/purge_litespeed.php.<newtmp2|dev>.bak > <plik>`, kontrola sha256 = `38cfe5a8c3d95f25…` i `ea-php72 -l`, po tym ponowna deklaracja Sentinela.
- Lokalnie: `cat /tmp/t205.*/local_before.php > _ops/newtmp2_root/purge_litespeed.php`. Ta sama geometria hunków, linia klucza poza diffem.
- Git: nowy commit odwracający (`git revert`), bez `--amend`.
- Wycofanie bezwarunkowe, jeśli w KROK 4 nagłówek z poprawnym kluczem przez publiczny adres nie da 200.

## Pytania do Karola (stan z KROK 2, rozstrzygnięte wyżej)
- **Q1 (wymagane przed deployem).** `Konkurs_na_recenzje/dev/purge_dev.sh` (DEV, repo KNR) po zmianie dostanie 403. Zgodnie ze zleceniem go nie zmieniam. Opcje: (a) wdrożyć na PROD i DEV, a KNR dostaje osobne zadanie: przenieść klucz do linii `header` w `curl -K -`, jedna linia, `sed` wyciągający klucz działa dalej. (b) wdrożyć tylko na PROD, DEV zostaje na `?k=` do czasu zmiany w KNR (wtedy PROD i DEV przestają być identyczne, wbrew 2.4). Rekomendacja: **(a)**. Skrypt służy tylko testom DEV w KNR i nie ma go w żadnym cronie.
- **Q2.** Miejsce dokumentacji procedury: `CLAUDE.md` sekcja „CACHE po wdrożeniu do modułu (newtmp2)”, 3 linie z wywołaniem wyżej. Inne miejsce opisu procedury w repo nie istnieje. Proszę o potwierdzenie.
- **Q3 (informacja, poza zakresem).** Bieżąca wartość klucza leży w logu dostępowym w 3 żądaniach (CHAT-T-204 PROD i DEV, KROK 1 tego zadania) i przeszła przez Cloudflare w adresie. Zmiana na nagłówek zatrzymuje dopływ nowych wpisów, starych nie usuwa. Propozycja: rotacja klucza po wdrożeniu, osobne zadanie, już tylko przez nagłówek. Druga sprawa: log ModSecurity (dziś nieaktywny) zapisuje nagłówki żądań.

## KROK 3: wdrożenie (2026-12-12)
- Backup: `~/_deploy_bak/CHAT-T-205_20261212-074645/purge_litespeed.php.newtmp2.bak` i `.dev.bak`. Katalog `700`, pliki `600`, poza docrootem, bez rozszerzenia `.php`. `cmp` z oryginałem: zgodne, sha256 `38cfe5a8c3d95f25` (oba).
- Transformacja na serwerze: `transform.py` (base64 do `/dev/shm`, `/usr/bin/python3.12 -I`) na żywym pliku, wynik w `/dev/shm`. Klucz nie opuszczał serwera. Kontrole przed podmianą: `ea-php72 -l` bez błędów, sha256 wyniku `3d2c9027e43b1a0e` (PROD i DEV) równy sha256 tej samej transformacji lokalnej kopii, `sha16` wartości przed i po `c53b4b17a2de6c48`.
- Podmiana `cat tmp > plik`, 07:46:51 CET, PROD i DEV. Po zapisie: 7166 B, `divezone:divezone 644`, md5 `3c2d2408117d16ccb5f385d2c2e07fb5`, sha256 `3d2c9027e43b1a0e`, `ea-php72 -l`: „No syntax errors detected”. `/dev/shm/t205_*` = 0.
- Lokalna kopia: `python3 -I /tmp/t205.*/transform.py <plik> <plik>`, zgodnie z planem. Wynik: sha256 `3d2c9027e43b1a0e` (= PROD = DEV), `sha16` wartości `c53b4b17a2de6c48` (bez zmian), `php -l` bez błędów. Wpis `bashEditDiff` nr 451 w transkrypcie: hunki `-22,7`, `-31,10`, `-131,7`, w żadnym nie ma linii `const PURGE_KEY`. Kontrola wystąpień wartości po zmianie: transkrypt 0, `stream.jsonl` 0, `stream_deploy.jsonl` 0, transkrypty projektu z wartością 0.
- Wywołujący z repo czatu: procedura w `CLAUDE.md` (KROK 6). `Konkurs_na_recenzje/dev/purge_dev.sh` nie ruszony (Q260a).

## KROK 4: weryfikacja (okno 2026-12-12 07:46:59–07:47:54 CET)
Test dodatni na PROD wykonałem dokładnie wywołaniem z nowej procedury w `CLAUDE.md`, przez publiczny adres (Cloudflare → LiteSpeed), z kluczem z `.env`: **HTTP 200**, `OK: purge 1 tag(ów).`, `Nagłówek: X-Litespeed-Purge2: tag=PSd6615_T205NOOP`. **Nagłówek `X-Purge-Key` dochodzi do PHP.**

Przypadki negatywne (skrypt `neg.sh`, klucz tylko w konfiguracji `curl -K -` na stdin). PROD z Maca przez publiczny adres. DEV z serwera, `--resolve dev.divezone.pl:443:193.93.88.95 -k`, klucz czytany na serwerze z pliku DEV do zmiennej.

| Przypadek | PROD | DEV |
|---|---|---|
| nagłówek poprawny | 200 | 200 |
| nagłówek poprawny + `?k=` puste | 403 „klucz w adresie niedozwolony…” | 403 |
| nagłówek poprawny + `?k=0` | 403 | 403 |
| nagłówek poprawny + `?k[]=x` | 403 | 403 |
| `?k=<wabik>` bez nagłówka | 403 „klucz w adresie niedozwolony…” | 403 |
| `?k=<wabik>` + nagłówek poprawny | 403 | 403 |
| nagłówek zły | 403 „zły lub brak klucza (nagłówek X-Purge-Key)” | 403 |
| brak klucza | 403 | 403 |

- **Odstępstwo od litery zlecenia (jawnie).** Przypadki „`?k=` z poprawnym kluczem” wykonałem na PROD i DEV z wabikiem (losowe 64 znaki hex, `openssl rand`) zamiast prawdziwego klucza. Powód: prawdziwy klucz w adresie zapisałby się w logu dostępowym. To łamałoby kryterium „zero wystąpień w logu z okna testu” i odtworzyło problem, który to zadanie usuwa. Nowy kod odrzuca `k` (`array_key_exists`) przed jakimkolwiek porównaniem, więc wartość nie wpływa na wynik. Wariant z poprawnym kluczem w adresie przeszedł lokalnie (`php -S`, klucz testowy: 403). Na produkcji przed zmianą ta sama ścieżka dawała 200 (KROK 1).
- `Cache-Control`: każda odpowiedź PROD i DEV ma `no-cache, no-store, must-revalidate`, czyli zawiera `no-store`. Taką samą wartość widać przed zmianą (KROK 1), więc serwer nadpisuje albo scala nagłówek ze skryptu. Przez publiczną trasę nie da się odróżnić, czy `no-store` pochodzi ze skryptu. Lokalnie (`php -S`) skrypt wysyła `Cache-Control: no-store` przy każdym kodzie.
- **Moja pomyłka w trakcie (jawnie):** pierwszy przebieg `neg.sh` na PROD miał błąd w skrypcie testowym (`"$@"` w funkcji zamiast opcji curl). 3 przypadki nie wysłały żądania, 5 poszło poprawnie (log 07:47:24–25, same `k` puste, `0`, `k[]` i wabik, wszystkie 403). Po poprawce pełny przebieg 07:47:31. Klucz nie trafił do adresu w żadnym z nich.
- **Pierwszy przebieg DEV: HTTP 000.** Przyczyna: certyfikat origin `dev.divezone.pl` na serwerze wygasł (`notAfter=Oct 7 04:41:37 2026 GMT`, Let's Encrypt YE2, curl 60, `verify=10`). Powtórzenie z `-k` przy połączeniu przypiętym `--resolve` do IP własnego serwera (tak samo robi skrypt KNR). **Znalezisko poboczne, poza zakresem, nie naprawiam.** Z zewnątrz DEV stoi za Cloudflare, więc użytkownicy tego nie widzą.
- Logi z okna testu (wzorzec czytany na serwerze z pliku PHP do `/dev/shm` z `umask 077`, potem `rm`): `access-logs/divezone.pl…-ssl_log` 0 wystąpień w liniach z 12/Dec. Jedno wystąpienie w całym pliku to żądanie `?k=` z KROK 1 (11/Dec 18:55:58, Q3). `divezone.pl…` (http) 0, `dev.divezone.pl-ssl_log` 0, `dev.divezone.pl` 0, `newtmp2/error_log` 0, `dev.divezone.pl/error_log` 0, `public_html/error_log` 0, `logs/php.error.log` 0, `logs/modsec_audit.log` 0 (nieaktywny od 2026-08-10). Wszystkie żądania testowe są w logu, w nazwach parametrów brak wartości.
- Commit 358775d: `git show HEAD:_ops/newtmp2_root/purge_litespeed.php` ma placeholder w linii `PURGE_KEY` (1), `X-Purge-Key` 5 razy, wartość 0. Wartość w całym commicie 0. Kopia robocza = HEAD po odfiltrowaniu linii klucza. `sha16` wartości w kopii roboczej `c53b4b17a2de6c48`, jak przed zadaniem. Drzewo HEAD: 973 pliki.
- Wartość klucza: transkrypt 0, `stream.jsonl` 0, `stream_deploy.jsonl` 0, wyniki wszystkich poleceń 0 (każdy wynik z serwera liczony `grep -c -F -f` przed wypisaniem). Raport i commit docs: wynik w odpowiedzi konsolowej.

## KROK 5: deklaracja Sentinela (uruchamia Karol, dwa osobne drzewa)
Tokeny jak w CHAT-T-204: `prod` = `newtmp2`, `dev` = `dev.divezone.pl`. Bez nowej klasy, `composer dump-autoload` nie był uruchamiany.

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

## KROK 6: dokumentacja i git
- `CLAUDE.md`, sekcja „CACHE po wdrożeniu do modułu (newtmp2)”: nowa procedura purge (`read`/`printf` + `curl -K -`, nagłówek `X-Purge-Key`) oraz zakaz czytania i `git diff` pliku z kluczem.
- `_docs/21`: wpis 4.41 na górze.
- `_docs/44` PUŁAPKI: korekta wpisu o `bashEditDiff`. Zapisywany jest każdy plik w repo, a nie tylko śledzony. Dopisany warunek bezpiecznej edycji pliku z sekretem (pomiar z KROK 2).
- Git: `git fetch` przed commitami, repo równe origin. `fix(CHAT-T-205)` (358775d) tylko ze skryptem, przez `hash-object` + `update-index --cacheinfo` na kopii indeksu w `/tmp`. Plik z kluczem i `.env` nie przeszły przez `git add`. Osobny commit `docs(CHAT-T-205)`: ten raport, `CLAUDE.md`, `_docs/21`, `_docs/44`.

## Czego nie sprawdziłem
- Logów sprzed 2026-10-31 (nie istnieją) oraz logów Cloudflare (brak dostępu). Cloudflare widzi nagłówek tak samo jak wcześniej adres (Q3).
- Innych maszyn i przeglądarki, katalogów `cache`, `img`, `upload`, `vendor` w `public_html`, poczty na serwerze, katalogu nieczytelnego na Macu (KROK 0).
- Czy `no-store` w odpowiedzi pochodzi ze skryptu, czy z serwera (wyżej).
- DEV przez publiczną trasę Cloudflare (Access blokuje z zewnątrz). Test tylko z serwera.

## Artefakty i ślady tego biegu
- `/tmp/t205.NcqTmF` (`700`): kopia klucza z `.env`, kopia lokalnego pliku przed i po zmianie (`600`, do wycofania), skrypty testowe. Pliki z kluczem (`key`, `local_before.php`, `local_after.php`, `idx`) usuwam `rm` po pushu (tak jak Q2 w CHAT-T-204). Wycofanie lokalne zostaje możliwe przez kopię z `~/_deploy_bak/CHAT-T-205_20261212-074645/` (ta sama treść co lokalny plik przed zmianą, sha256 `38cfe5a8c3d95f25`).
- `_diag_local/t205/probe_purge_litespeed.php`: sonda harnessu, placeholder, nieśledzona.
- Na serwerze `/dev/shm/t205_*`: 0 po każdym kroku. Kopie `~/_deploy_bak/CHAT-T-205_20261212-074645/` zostają.

═══ CHAT-T-205 · INTEGRATION · DEPLOYED ═══
