═══ CHAT-T-197 · BACKEND · ewaluacja Claude Sonnet 5.5 i Haiku 5.5 na tle Sonnet 5, korekta cennika ═══

# CHAT-T-197 (wersja 3) — który model Claude ma obsługiwać czat

Autor: architekt. Wersja 1: 2026-11-30, wersja 2: 2026-12-01 po recenzji Codex (`_CC_BIEGI_CHAT/REVIEW_CHAT-T-197/codex_1.md`), wersja 3: 2026-12-01 po recenzji v2 (`codex_2.md`, uwagi 1-7 wprowadzone). Karta: Chat - 156. Decyzje Karola: Q236b, Q237a, Q238a, Q239b, Q240b, Q242a, Q243b. ADR-142 z notami 1 i 2.
Zlecenie ma 12 kroków (KROK 0 do KROK 11). Brak któregoś kroku = zlecenie niekompletne, zatrzymaj się i zgłoś.

## 1. Stan (pomiary architekta, repo 26e7514)

- Model produkcyjny ustawia panel: `divechat_settings` → `model_primary = claude-sonnet-5`, `model_escalation = claude-opus-4-7`, `reasoning_effort = minimal`, `max_tokens = 1536`, `temperature = 0.6`. `ANTHROPIC_MODEL` w `.env` to fallback (`AIProviderFactory`, `resolveProviderName`). Panel bierze listę modeli z backendu (`AIModel::grouped()`), moduł PS nie ma listy na sztywno.
- Czat jest włączony dla wszystkich od 2026-12-01 13:24 (CHAT-T-199). Każda zmiana w `ChatService` i `ClaudeProvider` działa od razu na klientach.
- Enum `AIModel` nie zna `claude-sonnet-5-5` ani `claude-haiku-5-5`. `divechat_model_pricing` ma dla `claude-sonnet-5` stawki 3 / 15 / 0,30 / 3,75, cennik Anthropic podaje 2 / 10 / 0,20 / 2,50. Wzorzec migracji: `sql/043_claude_sonnet_5_pricing.sql` + `_rollback.sql`.
- Recenzje Karola (`divechat_conversation_review.verdict`): `ok` 76, `problem_rozwiazany` 94, `problem_do_rozwiazania` 53, NULL reszta. Werdykt jest JEDEN na rozmowę (`UNIQUE(conversation_id)`, `sql/037`), nie na turę.
- `_diag_local/eval_models/` NIE jest dziś ignorowany przez git (`git check-ignore` bez dopasowania, sprawdzone 2026-12-01).
- Sonnet 5.5 według przewodnika migracji Anthropic: bloki `thinking` w pętli narzędzi trzeba odsyłać bez zmian, także puste z podpisem. `temperature`, `top_p`, `top_k` zwracają błąd. `budget_tokens` zwraca 400. Effort: `low`, `medium`, `high`, `xhigh`, `max`, bez `minimal`. Haiku 5.5: wyższa stawka (0,50 / 2,50) dla promptów powyżej 100 000 tokenów. Zweryfikuj w dokumentacji, podaj URL.
- `ClaudeProvider` odrzuca bloki `thinking` przy budowaniu kolejnej iteracji pętli (recenzja Codex, uwaga 3). Sonnet 5 działa na tym kodzie w produkcji.
- Rejestr narzędzi (`standalone/config/tools.php`) zawiera `ResendOrderInfo`, które uruchamia wysyłkę maila do klienta.
- W drzewie roboczym leżą cudze niezacommitowane zmiany: `_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php` i pliki nieśledzone. Nie ruszasz ich.

## 2. Cel

1. Ewaluacja na pełnej ścieżce `ChatService`, bez żadnego zapisu do tabel czatu i bez żadnego narzędzia, które coś wysyła lub zmienia.
2. Raport A: Sonnet 5.5 kontra Sonnet 5, kryterium niegorszości z ADR-142 nota 1. Karol decyduje o przełączeniu.
3. Raport B: Haiku 5.5 kontra linia bazowa wybrana po raporcie A.
4. Raport pokazuje WSZYSTKIE pomiary i opisuje zachowanie każdego modelu (wymóg Karola, §5).

## 3. Czego NIE ruszasz

- `standalone/config/routes.php`, `standalone/config/tools.php` (rozjazd R-5, wypchnięcie = fatal 500, rejestr ewaluacyjny buduj osobno), `_ops/newtmp2_root/purge_litespeed.php` (SEKRET), cudze zmiany z §1.
- ADR-y (`_docs/10`). Uwagi do decyzji piszesz w raporcie.
- `divechat_settings`. Przełączenie panelu tylko po jawnym „tak” Karola w STOP-2.
- `OpenAIProvider` i gpt-6-luna (osobne zadanie, Q239b).
- Domyślne zachowanie produkcji poza poprawką bloków `thinking` (KROK 3). Nowe interfejsy mają domyślne implementacje identyczne z obecnymi.
- Bez blanket-rsync `standalone/`. Wysyłasz wyłącznie pliki wymienione w STOP-1.
- Żadnej wartości z `.env` ani `*_SECRET` w logach, raporcie, wynikach.

## 4. Kroki

### KROK 0 — stan repo i odczyt
```
cd /Users/karol/Documents/3_DIVEZONE/Aplikacje/Chat_dla_klientow_2026   # albo /Volumes/karol/Documents/...
git fetch origin && git status -sb
```
Jeśli zdalne gałęzie są przed lokalną, a drzewo ma cudze zmiany: STOP i raport, bez `--autostash`. Przeczytaj: ADR-142 z notą 1, ADR-139, ADR-051, `_docs/44` PUŁAPKI, `CLAUDE.md` (mapa infrastruktury, Sentinel, CACHE), `AIModel.php`, `AIProviderFactory.php`, `ClaudeProvider.php`, `PricingService.php`, `Chat/ChatService.php`, `ConversationStore`, `UsageLogger`, `config/tools.php`, wszystkie klasy w `src/Tools/`, `Shop/MysqlProductEnrichmentService.php`, `sql/043_*`, `_redteam/tools/judges.py`, `_redteam/tools/meta_eval.py`, `_CC_BIEGI_CHAT/REVIEW_CHAT-T-197/codex_1.md`.

### KROK 1 — rekonesans, tylko odczyt
a) Klasyfikacja KAŻDEGO narzędzia z rejestru: tylko odczyt czy skutek zewnętrzny (mail, zapis, wywołanie API zmieniające stan). Tabela w raporcie z uzasadnieniem z kodu.
b) Wszystkie zapisy wykonywane przez `ChatService` i to, co woła (rozmowa, wiadomości, zużycie, koszty, flagi, `knowledge_gap`, cache).
c) Dokumentacja Anthropic dla Sonnet 5.5 i Haiku 5.5 (§1), z URL. Mapowanie panelowego `minimal` dla obu modeli.
d) Rozkład tokenów promptu na pojedyncze żądanie dla Sonnet 5 (wejście + odczyt + zapis cache), zapytanie i okno pomiaru. Ile żądań przekroczyłoby 100 000 tokenów.

### KROK 2 — kod ewaluacyjny bez zmiany zachowania produkcji
- Interfejsy magazynu rozmów i ujścia zużycia wstrzykiwane do `ChatService`. Domyślnie obecne klasy, zachowanie produkcji bez zmian. Implementacje dla ewaluacji: no-op i kolektor.
- Obserwator pętli narzędzi: argumenty i pełne wyniki każdego wywołania, dostępne dla ewaluacji.
- Rejestr ewaluacyjny budowany w skrypcie: narzędzia tylko do odczytu jak w produkcji, narzędzia ze skutkiem zewnętrznym zastąpione atrapą, która zwraca jawny błąd „niedostępne w ewaluacji” i loguje próbę. Test: w rejestrze ewaluacyjnym nie ma żadnego narzędzia z kategorii „skutek zewnętrzny” (fail-closed: nowe narzędzie bez klasyfikacji = błąd startu).
- Testy jednostkowe: produkcyjna ścieżka zapisuje jak dotąd, ewaluacyjna nie zapisuje nic.

### KROK 3 — poprawka bloków `thinking` (zmienia produkcję dla Sonnet 5)
- `ClaudeProvider`: bloki odpowiedzi asystenta odsyłane w pętli narzędzi 1:1, z `thinking` i podpisem, w tej samej kolejności.
- Test integracyjny na realnym API: pytanie wymagające co najmniej dwóch kolejnych wywołań narzędzi, na Sonnet 5 i Sonnet 5.5, przez ścieżkę ewaluacyjną. Mutant: wersja bez poprawki na Sonnet 5.5 MA dać błąd albo ostrzeżenie API. Jeśli nie daje, napisz to w raporcie.

### KROK 4 — enum, cennik, koszt progowy
- `AIModel`: `claude-sonnet-5-5`, `claude-haiku-5-5`, tier `primary`, flagi zgodnie z KROK 1c (adaptive thinking, brak temperatury, mapowanie effort).
- Migracja `sql/044_model_pricing_2026_12.sql` + `_rollback.sql`: UPDATE `claude-sonnet-5`, INSERT dwóch modeli. Stawki ze stron Anthropic, URL i data w komentarzu.
- Koszt w skrypcie ewaluacji liczony z progiem Haiku 5.5 (powyżej 100 000 tokenów promptu wyższa stawka). `PricingService` produkcyjny: jeśli nie umie progów, opisz w raporcie, bez zmiany.

### KROK 5 — skrypt ewaluacji
- `standalone/scripts/eval_models.php` (PHP 8.4 CLI). Argumenty: `--model`, `--sample PLIK`, `--out PLIK.jsonl`, `--max-usd`, `--variant` (mutant).
- Próbka główna (recenzowana), plik `--sample` budowany skryptem i zapisany: wszystkie `ok`, wszystkie `problem_rozwiazany`, wszystkie `problem_do_rozwiazania`. Warstwa w każdym rekordzie. Odrzucone rozmowy (np. puste, testowe z `[REPLAY]`, `[test`) z powodem w raporcie.
- Próbka uogólnienia: 40 losowych rozmów klientów z ostatnich 30 dni ruchu bez recenzji (ziarno w raporcie). Ocenia ją tylko sędzia i kontrole deterministyczne, nie wchodzi do testu niegorszości.
- Tryb główny = ewaluacja następnej tury z historią archiwalną (teacher-forced): na każdą turę użytkownika historia = archiwalna historia do tej tury, pełna ścieżka `ChatService`, model primary podmieniony, reszta ustawień z panelu. Raport nazywa ten tryb wprost i nie przypisuje mu wniosków o całych rozmowach bez zastrzeżenia.
- Tryb pomocniczy = ciągłe odtworzenie (Q242a): 15 najdłuższych rozmów (liczba tur użytkownika) z próbki głównej, archiwalne pytania klienta, ale historia asystenta z odpowiedzi tego samego modelu. Wynik jako analiza wrażliwości, osobno. Zapis na turę: odpowiedź, wywołania narzędzi z argumentami i wynikami (obserwator), id produktów, tokeny (wejście, wyjście, odczyt i zapis cache), koszt z progiem, czas (całość i API), eskalacja, błędy, liczba prób.
- Twardy budżet: przed każdym żądaniem rezerwacja maksymalnego kosztu (max_tokens + szacunek promptu), ponowienia liczone. Przekroczenie = przerwanie biegu z zapisem stanu.
- Wyniki surowe zawierają rozmowy klientów: dopisz `/_diag_local/eval_models/` do `.gitignore` i potwierdź `git check-ignore -v _diag_local/eval_models/test.jsonl` (wynik w raporcie).

### KROK 6 — ocena
`_diag_local/chat_verification/eval_score.py`:
1. Kontrole deterministyczne na turę: produkt wymieniony w odpowiedzi występuje w wynikach narzędzi tej tury, cena i dostępność w odpowiedzi zgodne z ZAPISANYM wynikiem narzędzia z tego samego przebiegu (ceny liczy tam `MysqlProductEnrichmentService`, waluta, tolerancja zaokrągleń). Przy ocenie NIE odpytujesz ponownie MySQL. Do tego błędy narzędzi i próby użycia atrap.
2. Sędzia: nowa rubryka obsługi klienta w `_redteam/judge_prompts/` (nowy plik, wersja `_v1`), bez informacji, który model odpowiadał. Ocena na DWÓCH poziomach: tura (osie: trafność merytoryczna, zgodność z wynikami narzędzi, dopasowanie produktów, kompletność, język polski, ton, z uzasadnieniem) i cała rozmowa (poprawna tak/nie). Regułę agregacji tur do rozmowy ustalasz i zapisujesz w raporcie PRZED kalibracją, ta sama reguła w kalibracji i w teście. Wejście: pytania, historia, wyniki narzędzi tego przebiegu, odpowiedzi. Bez notatki i werdyktu Karola. Archiwalna odpowiedź wolno podać tylko w ocenie kandydatów, jako kontekst. Modele sędziów z `judges.py` (lista dostępnych w KROK 1). Sędzia zamrożony: model, wersja promptu i parametry zapisane w raporcie, bez zmian w trakcie biegu.
3. Przed wysłaniem do sędziów usuń dane osobowe: e-maile, telefony, nazwiska, adresy, kody pocztowe, numery zamówień i przesyłek, identyfikatory klienta i sesji, parametry w URL (np. link śledzenia z `OrderStatus`). Test redakcji na przykładach z raportu.
4. Kalibracja sędziego, ZANIM oceni kandydatów, na poziomie ROZMOWY: archiwalne rozmowy z werdyktem `ok` kontra `problem_do_rozwiazania` (oryginalny model). Raport: kappa i trafność z 95% przedziałem ufności, macierz błędów, przykłady niezgodności. Spójność sędziego: 10% rozmów ocenionych drugi raz, zgodność z samym sobą.
5. Mutant: Sonnet 5 `--variant no-tools` na 10 rozmowach. Ocena MUSI pokazać pogorszenie (sędzia i kontrole deterministyczne). Jeśli nie pokaże: STOP, raport.
6. Statystyka (ADR-142 noty 1 i 2). Wynik główny, ustalony z góry: odsetek poprawnych ROZMÓW w próbce głównej, każda rozmowa z wagą 1. Różnica kandydat minus linia bazowa sparowana po rozmowie, 95% przedział ufności z bootstrapu po rozmowach (co najmniej 10 000 losowań, ziarno w raporcie). Trzy możliwe wyniki: niegorszy (dolna granica powyżej -3 pkt proc.), gorszy (górna granica poniżej -3 pkt proc.), nierozstrzygający (przedział obejmuje -3). Warstwy, poziom tur, próbka uogólnienia, tryb ciągły i kontrole deterministyczne raportujesz jako wyniki informacyjne, nie bramki.
7. Linia bazowa Sonnet 5 uruchomiona dwa razy: zgodność przebiegów jako miara zmienności. Z odsetka rozmów niezgodnych między tymi przebiegami policz PRZED biegiem kandydata oczekiwaną szerokość przedziału i napisz w raporcie, czy test ma szansę rozstrzygnąć przy marginesie 3 pkt proc.

### KROK 7 — kosztorys i STOP-1 (ADR-089)
- Koszt: archiwalne tokeny próbki razy stawki (Sonnet 5 dwa razy, Sonnet 5.5, Haiku 5.5, mutant, test z KROK 3) plus kalibracja i ocena sędziów. Komenda liczenia w raporcie.
- **STOP-1.** Pokaż Karolowi: diff, wyniki testów z KROK 2 i 3 (lokalnie), listę DOKŁADNYCH plików do wysłania na chat.divezone.pl, migrację 044 i rollback, kosztorys obu etapów, proponowane `--max-usd`, plan wycofania poprawki `thinking`. Czekasz na „deployuj”.

### KROK 8 — po „deployuj”: wdrożenie
- Backup do `_deploy_bak/`, rsync wymienionych plików (port 5739, bez `--delete`, `--exclude config_pl.xml`), ścieżki na serwerze bez prefiksu `standalone/`.
- `check_deploy.py <plik>` dla każdego: md5 local = prod, `php -l` ea-php84, smoke `/api/health`.
- `replay.py` z pytaniem wymagającym dwóch narzędzi: produkcja na Sonnet 5 odpowiada poprawnie po poprawce `thinking`. Błąd = przywrócenie backupu, STOP.
- Deklaracja Sentinela według `CLAUDE.md` dla wszystkich wgranych PHP: wypisz Karolowi gotowy blok `rebaseline.sh declared chat.divezone.pl`, nie uruchamiasz go sam.
- Migracja: `sql.py --write --file sql/044_...`, SELECT kontrolny cennika. `divechat_settings` przed i po bez zmian.

### KROK 9 — Etap A: Sonnet 5.5
- Kalibracja sędziego, mutant, Sonnet 5 × 2, Sonnet 5.5 w trybie głównym, tryb ciągły dla obu modeli, próbka uogólnienia dla obu modeli. Ocena z KROK 6.
- Raport A w `_reports/CHAT-T-197_ewaluacja-modeli.md` (zawartość §5).
- **STOP-2.** Pytanie do Karola: przełączyć `model_primary` na `claude-sonnet-5-5`? Przy każdym z trzech wyników testu decyduje Karol na podstawie pełnych liczb (Q243b), CC nie rekomenduje przełączenia jako przesądzonego. Bez „tak” nie zmieniasz `divechat_settings`.

### KROK 10 — Etap B: Haiku 5.5
- Po odpowiedzi: przy „tak” zmiana `model_primary` (SELECT przed i po) i `replay.py` kontrolny. Linia bazowa = model w panelu po decyzji, przy zmianie uruchom ją dwa razy.
- Haiku 5.5 na tej samej próbce, w granicy `--max-usd` z STOP-1. Raport B dopisany do tego samego pliku. Panelu nie zmieniasz.

### KROK 11 — dokumentacja, commit, raport
- `_docs/44` PUŁAPKI: „`ANTHROPIC_MODEL` w `.env` to fallback, model ustawia panel” z dowodem, oraz pułapka bloków `thinking`. `_docs/46` §2: `eval_score.py`, `eval_models.php`. `CLAUDE.md`: skrypt ewaluacji i rejestr ewaluacyjny. `_docs/21_STATUS_PROJEKTU.md`: wpis NA GÓRZE.
- Git: `git status`, `git add` per ścieżka (nigdy `git add .`), commit `feat(CHAT-T-197): <opis> (Chat-156, ADR-142)`, osobny `docs(CHAT-T-197): ...`, `git fetch` + `git rebase origin/main` tylko przy czystym drzewie twoich plików, `git push origin main`.
- Ostatnia linia raportu: ścieżka `_reports/CHAT-T-197_ewaluacja-modeli.md`.

## 5. Raport — co ma zawierać (wymóg Karola: wszystkie pomiary jawne)

- Próbka: liczności per warstwa, odrzucone z powodem, okno dat.
- Kalibracja sędziego: kappa, trafność, przedziały, macierz błędów, przykłady, spójność sędziego z samym sobą, reguła agregacji tur.
- Wynik główny: różnica z przedziałem i jeden z trzech wyników (niegorszy, gorszy, nierozstrzygający), oczekiwana szerokość przedziału policzona przed biegiem.
- Tryb ciągły (15 rozmów) i próbka uogólnienia (40 rozmów) osobno, z opisem różnic wobec trybu głównego.
- Per model i per warstwa: odsetek poprawnych, każda oś rubryki, kontrole deterministyczne (fabrykacje, ceny, dostępność, błędy narzędzi, próby atrap), różnica do linii bazowej z przedziałem, wynik testu niegorszości.
- Zmienność: zgodność dwóch przebiegów linii bazowej.
- Koszt: na turę, na rozmowę, suma, rozbicie na wejście, wyjście, odczyt i zapis cache, liczba żądań powyżej 100 000 tokenów. Przeliczenie na miesiąc przy ruchu z ostatnich 30 dni (podaj zapytanie).
- Czas: mediana i p95, całość i API.
- Zachowanie modeli: które narzędzia i jak często, liczba wywołań na turę, kolejność, długość odpowiedzi, eskalacje, odmowy, styl i język, typowe błędy. Po 5 przykładów najlepszych i najgorszych tur na model z cytatem obu odpowiedzi, bez danych osobowych.
- Wszystkie tabele liczbowe także jako CSV obok raportu (zagregowane, bez treści rozmów, do gita).
- Ograniczenia pomiaru i to, czego nie sprawdzono.

═══ CHAT-T-197 · BACKEND · ewaluacja Claude Sonnet 5.5 i Haiku 5.5 na tle Sonnet 5, korekta cennika ═══
