═══ CHAT-T-199 · BACKEND (moduł PS, newtmp2) · włączenie widgetu dla wszystkich ═══

# CHAT-T-199 — DIVEZONE_CHAT_SHOW_ALL = 1 i czyszczenie cache sklepu

Autor: architekt. Data: 2026-12-01. Karta: Chat - 156. Decyzja Karola Q241a (2026-12-01), polecenie „włącz czat”. Zlecenie ma 5 kroków (KROK 0 do KROK 4).

## Stan (pomiar architekta 2026-12-01 13:2x)
- `pr_configuration`: `DIVEZONE_CHAT_SHOW_ALL`, `_SHOW_POLAND`, `_SHOW_CUSTOMERS` = `0` (date_upd 2026-11-19 07:55:36), `DIVEZONE_CHAT_ACK_PUBLIC_RISK` = `1`.
- Backend działa z nowym kluczem (CHAT-T-198, rozmowa 1831).
- Widoczność widgetu rozstrzyga PHP per odwiedzający (`divezone_chat.php`, `shouldShowWidget`), więc HTML w LSCache trzeba wyczyścić po zmianie.

## Zakres i zasady
- Zmieniasz WYŁĄCZNIE `DIVEZONE_CHAT_SHOW_ALL` na `1`. `ACK_PUBLIC_RISK` zostaje `1`. `SHOW_POLAND`, `SHOW_CUSTOMERS` i reszta konfiguracji bez zmian.
- Zapis tak, jak robi to panel: `Configuration::updateValue` po bootstrapie PrestaShop, wersją PHP, której używa sklep (ustal ją, nie zgaduj). Skrypt przekazujesz przez stdin (wzorzec base64 z `mysql.py`). ŻADNEGO nowego pliku `.php` w monitorowanych drzewach (Sentinel `NEW_PHP_FILE` = SMS).
- Nie drukujesz wartości sekretów (`*_SECRET`). Odczyty konfiguracji filtrują `name NOT LIKE '%SECRET%'`.
- Cache: procedura z `CLAUDE.md` („CACHE po wdrożeniu do modułu”): `var/cache/prod` + LSCache. `_ops/newtmp2_root/purge_litespeed.php` to SEKRET, używasz go zgodnie z `CLAUDE.md`, nie wyświetlasz treści.

## KROK 0 — odczyt
`CLAUDE.md` (mapa infrastruktury, CACHE, Sentinel), `modules/divezone_chat/divezone_chat.php` (`submitDivezoneChatConfig`, `shouldShowWidget`), `_diag_local/chat_verification/mysql.py`.

## KROK 1 — stan przed
SELECT czterech kluczy z §Stan (`mysql.py`), zapisz do raportu.

## KROK 2 — zapis i cache
`SHOW_ALL` = `1`, potem SELECT kontrolny (tylko ten klucz zmienił wartość i `date_upd`). Następnie czyszczenie `var/cache/prod` i LSCache.

## KROK 3 — weryfikacja
- HTML strony głównej i jednej karty produktu (zwykły User-Agent przeglądarki, bez ciasteczek): obecny bootstrap widgetu (`widget-loader.js` / obiekt BOOT modułu). Porównaj z HTML-em sprzed zmiany, jeśli go zebrałeś w KROK 1.
- Endpoint tokenu modułu wydaje token dla zwykłego odwiedzającego.
- `curl -s https://chat.divezone.pl/api/health`.
- Jeśli widget się nie pojawia: nie zmieniaj kolejnych kluczy, STOP, raport z tym, co widzisz.

## KROK 4 — raport
W odpowiedzi końcowej: wartości przed i po, wersja PHP sklepu, jak wykonano zapis, wynik czyszczenia cache, dowody z KROK 3. Bez commitów kodu.

═══ CHAT-T-199 · BACKEND (moduł PS, newtmp2) · włączenie widgetu dla wszystkich ═══
