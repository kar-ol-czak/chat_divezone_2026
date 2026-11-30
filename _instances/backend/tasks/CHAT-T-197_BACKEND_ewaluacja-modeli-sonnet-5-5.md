═══ CHAT-T-197 · BACKEND · ewaluacja modeli na wzorcu ok, przejście na Sonnet 5.5, korekta cennika ═══

# CHAT-T-197 — który model ma obsługiwać czat: Sonnet 5.5, Haiku 5.5, gpt-6-luna na tle Sonnet 5

Autor zlecenia: architekt. Data: 2026-11-30. Karta: Chat - 156. Decyzje Karola: Q236b, Q237a, Q238a (2026-11-30). ADR-142.
Zlecenie ma 10 kroków (KROK 0 do KROK 9). Brak któregoś kroku w treści = zlecenie niekompletne, zatrzymaj się i zgłoś.

## 1. Stan (pomiary architekta 2026-11-30, repo b06a310 + ADR-142 w 6a27bd2)

- Model produkcyjny ustawia panel PS: `divechat_settings` → `model_primary = claude-sonnet-5`, `model_escalation = claude-opus-4-7`, `reasoning_effort = minimal`, `max_tokens = 1536`. `ANTHROPIC_MODEL` w `.env` to tylko fallback (`AIProviderFactory`, `resolveProviderName`). Panel bierze listę modeli z backendu (`AIModel::grouped()` przez `SettingsController`), moduł PS nie ma listy na sztywno (grep `claude-sonnet-5` w `modules/` pusty). Zmiana dotyczy więc jednego świata: backend chat.divezone.pl + Railway.
- Enum `standalone/src/Enum/AIModel.php` nie zna `claude-sonnet-5-5`, `claude-haiku-5-5`, `gpt-6-luna`.
- `divechat_model_pricing` dla `claude-sonnet-5`: 3 / 15 / 0,30 / 3,75. Cennik Anthropic: 2 / 10 / 0,20 / 2,50. Wzorzec migracji cennika: `sql/043_claude_sonnet_5_pricing.sql` + `_rollback.sql`.
- Wzorzec oceny: `divechat_conversation_review` z `verdict = 'ok'` (76 wierszy, status `zamkniety`). `problem_rozwiazany` (93) NIE wchodzi do wzorca, bo archiwalna odpowiedź była błędna.
- Istnieje warstwa sędziego: `_redteam/tools/judges.py` (W1 = gpt-5.4, rubryka `_redteam/judge_prompts/w1_default_v1.md`, 7 osi pass/fail). Zgodność z Karolem kappa 0,605 (`_redteam/reports/meta_eval_2026-05-27_v13.md`). NIE piszesz nowego sędziego, używasz tego.
- `replay.py` nie nadaje się: idzie przez `/api/chat` z modelem z panelu.
- Czat jest wyłączony przez Karola po wycieku klucza API (2026-11-30). Nowy klucz Karol wgrał do `.env`. Ewaluacja nie wymaga włączenia czatu i go NIE włącza.
- Railway z serwera idzie przez tunel (ADR-141, `DATABASE_URL` = `127.0.0.1:14368`).
- W drzewie roboczym leżą cudze niezacommitowane zmiany: `_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`. Nie ruszasz ich.

## 2. Cel

1. Panel może wybrać trzy nowe modele, cennik w bazie zgadza się z cennikami dostawców.
2. Skrypt ewaluacji uruchamia pełną ścieżkę `ChatService` (narzędzia, wyszukiwanie, MySQL) z podmienionym modelem, bez zapisu do tabel czatu.
3. Raport A: Sonnet 5.5 kontra Sonnet 5. Karol decyduje o przełączeniu panelu.
4. Raport B: Haiku 5.5 i gpt-6-luna kontra linia bazowa wybrana po raporcie A.

## 3. Czego NIE ruszasz

- `standalone/config/routes.php`, `standalone/config/tools.php` (rozjazd R-5, wypchnięcie = fatal 500), `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), cudze zmiany z §1.
- ADR-y (`_docs/10`). Piszesz notatkę w raporcie, ADR pisze architekt.
- Ścieżka `/api/chat`, widget, moduł PS. Żadnej zmiany zachowania produkcyjnego poza nowymi pozycjami enuma.
- `divechat_settings`. Przełączenie panelu robisz tylko po jawnej odpowiedzi Karola w STOP-2.
- Bez blanket-rsync `standalone/`. Wysyłasz wyłącznie pliki wymienione w STOP-1.
- `.env` czytają narzędzia (ADR-088). Nie wypisujesz żadnej wartości z `.env` do logów, raportu ani wyników.

## 4. Kroki

### KROK 0 — pull i odczyt
```
cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026   # albo /Volumes/karol/Documents/...
git pull --rebase --autostash
```
Przeczytaj: ADR-142, ADR-139, ADR-051 (`_docs/10`), `_docs/44` sekcja PUŁAPKI, `CLAUDE.md` mapa infrastruktury, `AIModel.php`, `AIProviderFactory.php`, `ClaudeProvider.php`, `OpenAIProvider.php`, `PricingService.php`, `Chat/ChatService.php`, `ConversationStore`, `UsageLogger`, `sql/043_*`, `_redteam/tools/judges.py`, `_redteam/judge_prompts/w1_default_v1.md`, `_redteam/tools/meta_eval.py`.

### KROK 1 — rekonesans, tylko odczyt
a) Gdzie `ChatService` zapisuje (rozmowa, `divechat_messages`, usage, koszty, flagi). Jak uruchomić jedną turę bez żadnego zapisu, nie zmieniając zachowania ścieżki produkcyjnej (np. wstrzyknięty magazyn no-op). Jeśli bez zmiany produkcyjnych klas się nie da: STOP z opisem opcji.
b) W dokumentacji dostawców (URL do raportu): identyfikatory modeli, sterowanie myśleniem (Sonnet 5.5 i Haiku 5.5: adaptive, `thinking: disabled` odrzucane na Sonnet 5.5), temperatura, mapowanie `reasoning_effort = minimal`. Dla gpt-6-luna: function calling i parametry, które `OpenAIProvider` wysyła. Dla Haiku 5.5: wyższa stawka powyżej 100 000 tokenów promptu.
c) Zmierz rozkład tokenów promptu na pojedyncze żądanie dla Sonnet 5, jeśli dane na to pozwalają (wejście + odczyt + zapis cache). Podaj zapytanie i okno. To decyduje, czy Haiku 5.5 wpada w wyższą stawkę.
d) Sprawdź, czy `judges.py` przyjmuje transkrypt z rozmowy czatu (dossier: reference_answer, transcript, tools_used) i jakie modele sędziów są dostępne z obecnymi kluczami.

### KROK 2 — enum i cennik (kod lokalnie)
- `AIModel`: `claude-sonnet-5-5`, `claude-haiku-5-5`, `gpt-6-luna`, tier `primary`, flagi zgodnie z KROK 1b. Etykiety jak dotychczasowe.
- Migracja `sql/044_model_pricing_2026_11.sql` + `sql/044_model_pricing_2026_11_rollback.sql`: UPDATE `claude-sonnet-5` na stawki z cennika, INSERT trzech modeli. Stawki przepisujesz ze stron dostawców, URL i data odczytu w komentarzu migracji. Haiku 5.5: stawka do 100 000 tokenów. Jeśli `PricingService` nie umie progów, NIE dokładasz progów, opisujesz w raporcie.
- `php -l` (ea-php84 na serwerze albo lokalnie) dla każdego zmienionego pliku.

### KROK 3 — skrypt ewaluacji
- `standalone/scripts/eval_models.php` (CLI, PHP 8.4). Argumenty: `--model`, `--conversation-ids` albo `--verdict ok`, `--out PLIK.jsonl`, `--max-usd`, `--variant` (dla mutanta, KROK 4).
- Dla każdej rozmowy i każdej tury użytkownika: historia = archiwalna historia do tej tury (z `divechat_messages`), pełna ścieżka `ChatService` z podmienionym modelem primary, pozostałe ustawienia z panelu (eskalacja, effort, max_tokens, temperatura). Zero zapisu (KROK 1a).
- Na turę zapisz: odpowiedź, wywołane narzędzia z argumentami, id produktów z wyników narzędzi, tokeny (wejście, wyjście, odczyt i zapis cache), koszt według `PricingService`, czas, czy była eskalacja.
- Twardy limit `--max-usd`: przerwij, gdy suma kosztów go przekroczy.
- Wyniki surowe zawierają rozmowy klientów: katalog poza gitem `_diag_local/eval_models/` (dopisz do `.gitignore`, jeśli trzeba). Do gita idą tylko podsumowania.

### KROK 4 — ocena
- `_diag_local/chat_verification/eval_score.py`:
  1. Kontrole deterministyczne na turę: każdy produkt wymieniony w odpowiedzi występuje w wynikach narzędzi tej tury (fabrykacja), cena w odpowiedzi = aktualna cena z MySQL (`mysql.py`, z `pr_specific_price`), błędy narzędzi.
  2. Sędzia W1 z `judges.py`, rubryka bez zmian, `reference_answer` = archiwalna odpowiedź z werdyktem `ok`. Ten sam sędzia dla wszystkich kandydatów.
  3. Przed wysłaniem do sędziów usuń z transkryptu e-maile, numery telefonów i numery zamówień.
- Kontrola szumu: linia bazowa Sonnet 5 uruchomiona DWA razy na tym samym zestawie. Różnica między tymi przebiegami to próg szumu.
- Mutant: Sonnet 5 z wariantem bez narzędzi (`--variant no-tools`) na 10 rozmowach. Ocena MA wykazać pogorszenie: więcej oblanych osi W1 i trafienia kontroli fabrykacji. Jeśli nie wykaże, ocena nie ma mocy rozróżniającej: STOP i raport.
- Raport per model: odsetek zaliczonych osi W1 (całość i per oś), liczba błędów deterministycznych, koszt na turę i na rozmowę, czas, liczba eskalacji, wszystko obok progu szumu. Wskaż 5 tur z największym pogorszeniem z cytatem obu odpowiedzi (do raportu bez danych osobowych).

### KROK 5 — kosztorys i STOP-1 (ADR-089)
- Policz koszt biegu: archiwalne tokeny wybranych rozmów razy stawki kandydatów (Sonnet 5 dwa razy, Sonnet 5.5, mutant, Haiku 5.5, gpt-6-luna) plus sędziowie. Podaj komendę, którą liczyłeś.
- **STOP-1.** Pokaż Karolowi: diff, listę DOKŁADNYCH plików do wysłania na chat.divezone.pl, treść migracji 044 i rollbacku, kosztorys obu etapów, proponowane `--max-usd`. Czekasz na „deployuj”.

### KROK 6 — po „deployuj”: wdrożenie
- Backup do `_deploy_bak/`, rsync wymienionych plików (port 5739, bez `--delete`, `--exclude config_pl.xml`), ścieżki na serwerze bez prefiksu `standalone/`.
- `python3 _diag_local/chat_verification/check_deploy.py <plik>` dla każdego pliku: md5 local = prod, `php -l` ea-php84, smoke `/api/health`.
- Migracja: `sql.py --write --file sql/044_model_pricing_2026_11.sql`, potem SELECT kontrolny cennika.
- Sprawdź, że panel PS pokazuje nowe modele i że `divechat_settings` się NIE zmieniło (SELECT przed i po).

### KROK 7 — Etap A: Sonnet 5.5
- Na serwerze (ea-php84): Sonnet 5 × 2, Sonnet 5.5, mutant. Ocena z KROK 4.
- Raport A w `_reports/CHAT-T-197_ewaluacja-modeli.md`.
- Kryterium „nie gorszy”, które CC tylko liczy, decyzja należy do Karola: odsetek zaliczonych osi W1 Sonnet 5.5 nie niższy od Sonnet 5 o więcej niż próg szumu ORAZ błędów deterministycznych nie więcej niż w gorszym z dwóch przebiegów Sonnet 5.
- **STOP-2.** Raport A dla Karola. Pytanie: przełączyć `model_primary` na `claude-sonnet-5-5`? Bez odpowiedzi „tak” nie zmieniasz `divechat_settings`.

### KROK 8 — Etap B: Haiku 5.5 i gpt-6-luna
- Po odpowiedzi Karola: jeśli „tak”, zmiana `model_primary` (SELECT przed i po, w raporcie). Linia bazowa = model w panelu po decyzji. Jeśli to Sonnet 5.5, uruchom ją dwa razy (nowy próg szumu).
- Haiku 5.5 i gpt-6-luna na tym samym zestawie, ocena z KROK 4, w granicy `--max-usd` zatwierdzonej w STOP-1.
- Raport B dopisany do tego samego pliku. Bez zmiany panelu, to kolejna decyzja Karola.

### KROK 9 — dokumentacja, commit, raport
- `_docs/44` PUŁAPKI: jedna linia „`ANTHROPIC_MODEL` w `.env` to fallback, model ustawia panel (`divechat_settings.model_primary`)” z dowodem. `_docs/46` §2: wpis `eval_score.py` i `eval_models.php`. `CLAUDE.md`: skrypt ewaluacji. `_docs/21_STATUS_PROJEKTU.md`: wpis NA GÓRZE.
- Git: `git status`, `git add` per ścieżka (nigdy `git add .`), commit `feat(CHAT-T-197): <opis> (Chat-156, ADR-142)` (konwencja z `git log`), osobny commit `docs(CHAT-T-197): ...`, `git pull --rebase --autostash`, `git push origin main`.
- Ostatnia linia raportu: ścieżka `_reports/CHAT-T-197_ewaluacja-modeli.md`.

═══ CHAT-T-197 · BACKEND · ewaluacja modeli na wzorcu ok, przejście na Sonnet 5.5, korekta cennika ═══
