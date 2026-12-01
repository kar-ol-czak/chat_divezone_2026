═══ CHAT-T-198 · BACKEND · nowy klucz Anthropic w .env na serwerze czatu ═══

# CHAT-T-198 — wgranie nowego ANTHROPIC_API_KEY na chat.divezone.pl i weryfikacja

Autor: architekt. Data: 2026-12-01. Karta: Chat - 156 (kontekst wycieku klucza). Polecenie Karola 2026-12-01: „włącz czat”. Zlecenie ma 5 kroków (KROK 0 do KROK 4).

## Stan (pomiar architekta 2026-12-01)
- `replay.py` → HTTP 500, Anthropic 401 „invalid x-api-key”. Serwer używa starego, wyłączonego klucza.
- md5 linii `ANTHROPIC_API_KEY=` (pierwsze 8 znaków): lokalny `.env` repo `44e8085b`, serwer `~/public_html/chat.divezone.pl/.env` `a0bee921`. Nowy klucz jest tylko lokalnie.
- Ekspozycja widgetu w sklepie jest wyłączona (`DIVEZONE_CHAT_SHOW_*` = 0 od 2026-11-19). Tego zadania to NIE dotyczy.

## Zasady
- Wartość klucza NIGDY nie trafia na ekran, do logu, raportu ani historii powłoki w jawnej postaci. Porównujesz wyłącznie md5.
- Zmieniasz WYŁĄCZNIE linię `ANTHROPIC_API_KEY=` w serwerowym `.env`. Reszta pliku bez zmian (porównaj md5 pliku bez tej linii przed i po).
- Nie ruszasz `DIVEZONE_CHAT_SHOW_*`, panelu, kodu, innych kluczy.

## KROK 0 — odczyt
`CLAUDE.md` mapa infrastruktury, `_docs/46` §3, `_diag_local/chat_verification/replay.py`.

## KROK 1 — kopia
Na serwerze kopia `.env` → `~/public_html/chat.divezone.pl/.env.bak_<YYYYMMDD_HHMMSS>`, `chmod 600`. Upewnij się, że to poza `public/` (document root).

## KROK 2 — podmiana linii
Linię z lokalnego `.env` przekaż przez stdin SSH (nie jako argument polecenia), na serwerze podmień jedną linię, zachowaj uprawnienia pliku, zapis atomowy (plik tymczasowy + `mv`). Wynik: md5 linii na serwerze = `44e8085b...`, md5 reszty pliku bez zmian.

## KROK 3 — weryfikacja
- `curl -s https://chat.divezone.pl/api/health`
- `python3 replay.py -m "Jaka jest różnica między maską jednoszybową a dwuszybową?"` z `_diag_local/chat_verification/` (interpreter z psycopg2: `/usr/bin/python3`). Oczekiwane: odpowiedź modelu, bez 401.
- Jeśli 401 zostaje: przywróć kopię z KROK 1, STOP, raport.

## KROK 4 — raport
W odpowiedzi końcowej: md5 przed i po (8 znaków), nazwa kopii, wynik health i replay (id rozmowy). Bez commitów kodu. Commit tylko tego pliku zlecenia nie jest Twoim zadaniem.

═══ CHAT-T-198 · BACKEND · nowy klucz Anthropic w .env na serwerze czatu ═══
