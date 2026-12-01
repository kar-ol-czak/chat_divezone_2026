═══ CHAT-T-200 · BACKEND · DEPLOYED ═══

raport: _reports/CHAT-T-200_wyszukiwanie-bez-openai.md

# CHAT-T-200: wyszukiwanie bez OpenAI, raport końcowy (KROK 5 do KROK 8)

Data: 2026-12-01. Karta: Chat - 156. Decyzje Karola: Q247a, Q245b, Q251a („deployuj”, przyjęte oba odstępstwa: fallback leksykalny encyklopedii w locie i komunikaty dla modelu w trybie awaryjnym). KROK 0 do KROK 4 (rekonesans, implementacja, testy, lista plików, plan wycofania): `_reports/CHAT-T-200_STOP.md`.

## 1. KROK 5: wdrożenie (świat 1, `~/public_html/chat.divezone.pl/`)

Kontrola przed wdrożeniem (17:20 UTC): md5 4 istniejących plików na produkcji nadal = HEAD sprzed zmian (`ef32bb1e`, `38209da2`, `b736105b`, `19d4cadc`), `EmbeddingFailureAlert.php` nie istniał, `/api/health` 200.

Backup: `_deploy_bak/CHAT-T-200_20261201-182030/` (4 pliki ze ścieżkami, `NOWE_PLIKI.txt` z zapisem, że nowej klasy nie było). md5 kopii = md5 produkcji przed wdrożeniem.

Trzy fazy, każda zgodna wstecz, rsync port 5739 bez `--delete`:

| faza | pliki | md5 na serwerze | `php -l` ea-php84 | `/api/health` |
|---|---|---|---|---|
| 1 | `src/AI/EmbeddingService.php`, `src/Usage/EmbeddingFailureAlert.php` | `efeeffc4...`, `03185e71...` = lokalne | czysto | 3×200 |
| 2 | `src/Tools/ProductSearch.php`, `src/Tools/ExpertKnowledge.php` | `a654faf2...`, `fc49385b...` = lokalne | czysto | 3×200 |
| 3 | `public/index.php` | `678b4d26...` = lokalne | czysto | 3×200 |

`check_deploy.py <plik> --grep CHAT-T-200` dla każdego z 5 plików: `WSZYSTKO OK` (md5, `php -l`, marker OBECNY, smoke HTTP 200), 17:21 UTC. Uprawnienia nowych plików `-rw-r--r--`. Bez `composer dump-autoload` (PSR-4, classmap nie authoritative), pliki vendora nietknięte.

## 2. KROK 6: migracja 044 (Railway)

- Kopia dowodowa całej tabeli przed migracją: `_backups/CHAT-T-200/model_pricing_przed_044.csv` (10 wierszy, katalog `_backups/` niewersjonowany, w gicie celowo nie ma).
- Przed: 10 wierszy, `claude-sonnet-5` = 3.00 / 15.00 / 0.30 / 3.75 (`updated_at` 2026-07-27 18:05), nowych modeli brak. `divechat_settings`: 16 kluczy, `md5(string_agg(key=value))` = `f3e233a7d8491f94275f446306511939`, `model_primary = claude-sonnet-5`, `model_escalation = claude-opus-4-7`.
- Próba na sucho (`sql.py --file`, ROLLBACK): INSERT 2 wiersze, po wycofaniu nadal 10.
- Wykonanie `sql.py --write --file sql/044_model_pricing_2026_12.sql`: `[COMMIT — zmiany zatwierdzone]`, 17:21:48 UTC.
- Po: 12 wierszy. `claude-sonnet-5` 2.00 / 10.00 / 0.20 / 2.50, `claude-sonnet-5-5` 2.00 / 10.00 / 0.10 / 2.50, `claude-haiku-5-5` 0.10 / 0.50 / 0.01 / 0.125, wszystkie `is_active = true`, `is_escalation = false`, `supports_temperature = false`, `supports_reasoning_effort = true`. Zgodne z plikiem.
- `divechat_settings` po: 16 kluczy, ten sam hash. Bez zmian.

**Ostrzeżenie (kod T-197 nadal niewdrożony):** nie wybierać w panelu Sonnet 5.5 ani Haiku 5.5. Produkcyjny `AIModel` ich nie zna, a `AIProviderFactory` przy modelu spoza enuma bierze model z `.env` (z ostrzeżeniem w logu). Od 17:21 UTC koszty Sonnet 5 liczone stawką 2/10.

## 3. KROK 7: weryfikacja na produkcji

`replay.py -m "czy są czarne VDS smart?" --show-tools`, 17:22 UTC, rozmowa **1838** (prefiks `[REPLAY]`, model `claude-sonnet-5`):
- `search_products` q=`VDS Smart`, kw=`["VDS","Smart"]`, 5 wyników, pierwszy **4599 System VDS Smart (zestaw)**, `similarity` 0.1207. Bez `notice` i `search_mode`, czyli tryb normalny.
- `search_diagnostics` rozmowy 1838: tory `name 30, desc 30, jargon 30, fts 1, trigram 7`, brak `embedding_failed`, `embedding_ms` 2205.
- Bot odpowiedział produktem, ceną, dostępnością rozmiarów i dopiskiem, że koloru nie ma w systemie (dane z `get_product_combinations`).
- Log FPM `public/error_log`: brak nowych wpisów po wdrożeniu (ostatni wpis aplikacji 2026-11-19). Plik główny `error_log` ma tylko znane ostrzeżenia startowe PHP CLI (`session.gc_divisor`) z chwil moich `php -l`.

Trybu awaryjnego na produkcji nie testowałem (zgodnie ze zleceniem, bez psucia klucza).

## 4. KROK 8: dokumentacja i repo

- `_docs/44` PUŁAPKI: (1) błąd embeddingu wyłączał całe `search_products` do CHAT-T-200, z uwagą o fałszywym `knowledge_gap` w trybie awaryjnym, (2) `PricingServiceTest` i `UsageLoggerTest` piszą do produkcyjnej Railway.
- `_docs/21`: wpis 4.38 na górze.
- Commity: `c1f5e52` `fix(CHAT-T-200): ...` (kod i testy), `2797a1b` `docs(CHAT-T-200): raport STOP ...`, ten raport i dokumentacja w commicie `docs(CHAT-T-200): wdrozenie ...` (hash w odpowiedzi konsolowej).

## 5. Gdzie szukać przy awarii OpenAI

- Log: `~/public_html/chat.divezone.pl/public/error_log`, prefiksy `[EMBED-DOWN]` (każdy błąd) i `[EMBED-FALLBACK] tool=...` (narzędzie przeszło na tryb awaryjny).
- Mail: temat `[DiveChat][EMBED-DOWN] Embedding OpenAI niedostepny (...)`, na adres z `protect_cost_alert_email`.
- Stan dedup: `SELECT * FROM divechat_db_alerts WHERE db_target = 'openai_embed' ORDER BY created_at DESC`.
- Panel: `search_diagnostics[].search_debug.embedding_failed = true`.

## 6. Czego NIE sprawdziłem

- Realnej wysyłki maila `[EMBED-DOWN]` z serwera (test na atrapie, pierwszy realny mail przy pierwszej realnej awarii).
- SQL dedup na Railway PG 18 (test na lokalnym PG 14, ta sama definicja tabeli).
- Trybu awaryjnego na produkcji (celowo).
- Zachowania przy timeoucie sieci OpenAI (15 s).

## 7. Plan wycofania (gdyby był potrzebny)

Kod: przywrócić z `_deploy_bak/CHAT-T-200_20261201-182030/` w kolejności `public/index.php`, potem `src/Tools/*`, na końcu `src/AI/EmbeddingService.php`, `src/Usage/EmbeddingFailureAlert.php` do kwarantanny przez `mv`, `/api/health`, deklaracja Sentinela przywróconych plików. 044: `sql/044_model_pricing_2026_12_rollback.sql` po sprawdzeniu, że panel nie wskazuje nowych modeli.

## 8. Deklaracja Sentinela (do wklejenia przez operatora)

Wgrane pliki PHP, drzewo `chat.divezone.pl` (bez vendora, `dump-autoload` nie był uruchamiany):

```
# Lista tylko-do-odczytu w /dev/shm (/tmp ma noexec)
printf '%s\n' \
  /home/divezone/public_html/chat.divezone.pl/src/AI/EmbeddingService.php \
  /home/divezone/public_html/chat.divezone.pl/src/Usage/EmbeddingFailureAlert.php \
  /home/divezone/public_html/chat.divezone.pl/src/Tools/ProductSearch.php \
  /home/divezone/public_html/chat.divezone.pl/src/Tools/ExpertKnowledge.php \
  /home/divezone/public_html/chat.divezone.pl/public/index.php \
  > /dev/shm/decl_chat.txt
~/security/rebaseline.sh declared chat.divezone.pl --files /dev/shm/decl_chat.txt
# → zapyta [tak/NIE], wpisz: tak
```

Moduł w sklepie (`prod`): nic nie wgrywałem, bloku nie ma.

raport: _reports/CHAT-T-200_wyszukiwanie-bez-openai.md
═══ CHAT-T-200 · BACKEND · DEPLOYED ═══
