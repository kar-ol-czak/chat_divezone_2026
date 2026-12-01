# 48. Panel ekspertów: optymalizacja kosztu i jakości czatu (2026-12-01)

**Karta:** Chat - 159. **Decyzje Karola:** Q248, Q249a, Q250a. **Pakiet danych:** CHAT-T-201 (`_reports/CHAT-T-201_pakiet-panelu.md`, zagregowane CSV w `_reports/CHAT-T-201/`). **Odpowiedzi ekspertów (poza repo, zawierają cytaty z rozmów):** `/Users/karol/Documents/3_DIVEZONE/Aplikacje/_CC_BIEGI_CHAT/PANEL_CHAT-159/runda1/` i `runda2/` (`openai.md`, `google.md`, `anthropic.md`).

**Skład:** OpenAI (Codex, gpt-5.6-sol), Google (AGY, gemini-4-hydrogen-high), Anthropic (osobna sesja claude-opus-5-5). Każdy widział tylko zanonimizowany pakiet i swoje własne odpowiedzi. Runda 1: pytanie otwarte. Runda 2: pytania szczegółowe P1–P6 plus nowe fakty (cennik Haiku 5.5, rozkład godzinowy, fallback wyszukiwania już wdrożony, eskalacja martwa).

## 1. Fakty, na których stoi panel (sprawdzone przez architekta)

- Okno 2026-08-19 do 2026-11-18, Sonnet 5: 695 rozmów, 3511 żądań, 221,62 USD (przeliczenie z `divechat_message_usage` według stawki 2/3 zawyżonej daje 223,3 USD, zgodność około 1%).
- 67% kosztu to zapis cache (148,57 USD). Zapis w 23,1% żądań (811 z 3511).
- Stały prefiks 73 275 tokenów: instrukcja 63 588 (count_tokens: 63 595 na repo 418a10f), narzędzia 9 755. Mediana promptu 75 tys.
- Eskalacja `model_escalation` jest wczytywana w `ChatService` i nigdzie nie używana (grep 2026-12-01). 0 żądań Opus w historii.
- `recommend_wetsuit_size` zwraca „brak danych” w 30 z 67 wywołań w 3m (`03_narzedzia.csv`).
- W instrukcji nadal jest fraza „warto potwierdzić na karcie produktu”, którą notatki automatyczne liczą jako błąd (44 razy).
- Model kosztu (USD/mies., rachunek eksperta Anthropic sprawdzony skryptem): dziś 73,87, Sonnet 5 z prefiksem 30 tys. 36,84, wszystko na Haiku 5.5 z obecną instrukcją 3,69, Haiku 5.5 z prefiksem 30 tys. 1,84. Wejście bez cache i wyjście przeskalowane cennikiem, ta sama liczba żądań.

## 2. Zgodność wszystkich trzech ekspertów

1. **System działa, ale nie optymalnie.** Kosztowo wyraźnie, jakościowo nie jest zmierzony (oceniono 64 z 695 rozmów, nielosowo).
2. **Haiku 5.5 to po zmianie cennika największa dźwignia kosztowa** (wszyscy zmienili zdanie wobec rundy 1, gdzie liczyli Haiku 4.5). Dobór produktu i rozmiar mają zostać na Sonnet 5, dopóki test nie pokaże inaczej.
3. **Opusa nie podłączać.** Błędy z próbki wynikają z braku danych i reguł, nie z mocy modelu. Pole eskalacji przepiąć na ścieżkę Haiku → Sonnet, gdy domyślnym modelem zostanie Haiku.
4. **Decyzja o modelu przypięta do rozmowy**, eskalacja tylko w górę, decyzję zatwierdza kod, nie model.
5. **Instrukcję skrócić:** usunąć narracje dawnych błędów (47 linii „Bug do uniknięcia”, około 7 800 tokenów), duble z opisami narzędzi i odwołania do zgłoszeń. Reguły deterministyczne (język, waluta, URL, B2B, serwis, paczkomat, sortowanie cenowe, produkty wycofane) przenieść do kodu. Reguły warunkowe (rozmiary, statusy zamówień, zestawy automatów) do wyników narzędzi. Reguły bezpieczeństwa i prywatności zostają w prefiksie i są dodatkowo egzekwowane w kodzie.
6. **Narzędzia:** połączyć dwa narzędzia rozmiarowe w jedno i dwa narzędzia wysyłki w jedno. Limity wyników: `get_product_combinations` około 2–3 tys. tokenów z filtrami rozmiar/kolor/dostępność i flagą `truncated` (dziś maks. 109 846, 13 żądań powyżej 100 tys. w 3m, co przy Haiku 5.5 uruchamia pięciokrotną stawkę), `get_expert_knowledge` do 3 fragmentów i około 1,5–2 tys. tokenów. `recommend_wetsuit_size` ma zwracać strukturalny powód braku (`no_chart` i następny krok), a lista produktów bez tabeli trafia do sklepu jako zadanie danych.
7. **Cache 1 h nie jest dźwignią:** około 4 USD/mies. przy obecnym prefiksie, mniej po skróceniu, a przy dwóch modelach prawdopodobnie nieopłacalny (próg: udział odstępów 5–60 min powyżej 39,5%, dziś 45,6% dla jednego modelu). Jeden punkt cache na końcu stałego prefiksu, osobny prefiks na model.
8. **Pomiar jakości:** `knowledge_gap` i zero-result są ślepe. Zastąpić: losowa próba tygodniowa oceniana przez sędziego skalibrowanego na werdyktach Karola, strażniki automatyczne na 100% ruchu (język, waluta, URL z wyniku narzędzia, linki B2B/serwis), logowanie wersji instrukcji, decyzji routera, rozmiaru wyników narzędzi i powodów błędów, metryki „odesłał do obsługi”, „klient poprawia bota”, kliknięcie linku z czatu i zamówienie w 24 h.
9. **Najpierw zestaw testowy.** Archiwalna rozmowa po pierwszej odpowiedzi nowego bota rozjeżdża się z archiwum (Anthropic), więc ocena per tura z historią archiwalną albo symulator klienta.

## 3. Rozbieżności (do decyzji Karola, nierozstrzygnięte)

| temat | OpenAI | Google | Anthropic |
|---|---|---|---|
| kolejność | test regresji, potem kod i narzędzia, kompresja, routing, cache | narzędzia i kod, kompresja, dane sklepu, routing | **najpierw test Haiku 5.5 na obecnej instrukcji**; jeśli nie gorszy, cel kosztowy osiągnięty jednym ruchem, reszta to projekt jakości |
| docelowy prefiks Sonnet | 23–25 tys. | 39–42 tys. | 29–30 tys. |
| prefiks Haiku | 9–11 tys. | około 18 tys. | wspólna instrukcja |
| udział ruchu na Haiku | około 24–30% | około 40% (+10% dostępność/cena) | 40% + dostępność konkretnego modelu |
| router | reguły kodu, klasyfikator dla niejednoznacznych, domyślnie Sonnet | reguły i chipy, narzędzie eskalacji w Haiku | klasyfikator Haiku na 1. wiadomości, wyzwalacze deterministyczne |
| koszt po zmianach (3m) | około 74 USD | około 101–107 USD | około 66 USD (22/mies.) przy podziale, około 6 USD przy pełnym Haiku |
| budżet testów | 120–155 USD | 75–95 USD | około 290 USD |

## 4. Rekomendacja architekta

Kolejność Anthropic, bo wynika z rachunku i z decyzji Karola 250a: test Haiku 5.5 na obecnej instrukcji, porównany z rozmowami historycznymi z werdyktami, jest najtańszy (model około 1,5 USD na 250 rozmów według Anthropic, plus sędzia) i rozstrzyga największą dźwignię. Warunek wstępny przed jakimkolwiek Haiku w produkcji: limit wyniku `get_product_combinations` (próg 100 tys. tokenów). Poprawki deterministyczne w kodzie (fraza o cenie, język/waluta/URL, B2B, serwis, paczkomat) są niezależne od modelu i poprawiają jakość, więc idą zaraz potem. Skrócenie instrukcji po teście Haiku, z tym samym zestawem.

## 5. Proponowane zadania (po decyzji Karola, jedno naraz)

1. **Test Haiku 5.5** na obecnej instrukcji, kod ewaluacji z CHAT-T-197 (lokalnie, tylko odczyt), wobec werdyktów historycznych, effort low i medium, wynik per intencja. Kalibracja sędziego na werdyktach Karola.
2. **Limity i kontrakty narzędzi** (`get_product_combinations`, `get_expert_knowledge`, `recommend_wetsuit_size` z `no_chart`, połączenie narzędzi rozmiarowych i wysyłki).
3. **Poprawki deterministyczne w kodzie** zamiast reguł w instrukcji, plus strażniki na 100% ruchu.
4. **Skrócenie instrukcji** w dwóch krokach (usunięcie narracji i dubli, potem przeniesienie reguł do kodu i narzędzi), z mapą „stara reguła → nowe miejsce”.
5. **Router Haiku → Sonnet** z przepięciem pola eskalacji, test A/B.
6. **Logowanie i metryki jakości** z sekcji 2 pkt 8.
7. **Dane sklepu:** tabele rozmiarów bez mapowania, procedura nieudanej płatności, uprawnienia B2B (divemaster), aliasy produktów. Decyzje biznesowe Karola.
