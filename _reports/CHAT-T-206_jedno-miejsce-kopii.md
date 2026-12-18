═══ CHAT-T-206 · BACKEND · DONE ═══
raport: _reports/CHAT-T-206_jedno-miejsce-kopii.md

# CHAT-T-206 Jedno miejsce kopii wdrożeń (karta Chat - 175, część 1 z 2)

Zlecenie wyłącznie dokumentacyjne. Zero SSH, zero zapisu na serwerze, zero rsync.

## KROK 0. Odczyt

- `git fetch -q`: exit 0
- `git rev-list HEAD..origin/main --count`: `0`, więc push bez pull i bez merge
- HEAD przed: `f8c30bc` (commit zlecenia architekta)
- `CLAUDE.md` bez niezacommitowanych zmian (pusty `git status --short -- CLAUDE.md`)
- `grep -c '_deploy_bak' CLAUDE.md` PRZED: **3**
- `grep -n '_deploy_bak' CLAUDE.md` PRZED (stan na f8c30bc):
  - 17: ŚWIAT 1, „Deploy = rsync `standalone/` → `chat.divezone.pl/` + backup `_deploy_bak/` + md5 …”
  - 18: ŚWIAT 2, „Deploy robi CC po słowie „deployuj” od Karola (STOP-gate ADR-089): backup `_deploy_bak/`, rsync …”
  - 28: „Wycofanie (ADR-141 „Wyjście”…)”, „Kopie sprzed wdrożenia: `~/public_html/chat.divezone.pl/_deploy_bak/CHAT-T-195_20261105-140959/` i na s81 `~/_deploy_bak/authorized_keys.CHAT-T-195_20261105-140959`.”
- Pierwsze zdanie akapitu „Pliki na serwerze sklepu.” w `0_AI_WORKFLOW/_PROJECTS_HUB/instrukcje_wspolne/global_CLAUDE.md` (ostatni commit pliku w repo PROJECTS_HUB: `ed3621b PHUB-T-040`, zgodny z podstawą zlecenia):
  > Wszystko, co zadanie zostawia na serwerze divezone.pl (konto `divezone`), lezy pod `/home/divezone/_claude_files/<prefiks>/`, gdzie `<prefiks>` to prefiks numeracji zadan projektu malymi literami (CHAT-T-195 -> `chat`).

## KROK 1. Edycja CLAUDE.md

1. ŚWIAT 1: „+ backup `_deploy_bak/` +” zastąpione przez „+ kopia zmienianych plików do `~/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/` (mkdir -p, reguła „Pliki na serwerze sklepu.”, ADR-089 nota 1) +”.
2. ŚWIAT 2: „backup `_deploy_bak/`,” zastąpione tym samym zapisem.
3. Nowy akapit „Kopie wdrożeń (oba światy, ADR-089 nota 1, CHAT-T-206).” bezpośrednio pod opisem obu światów: ścieżka `/home/divezone/_claude_files/chat/backup/CHAT-T-<nr>_<RRRRMMDD>/`, `mkdir -p` bez wyboru innego miejsca, zakaz kopii w `public_html` i w `/home/divezone` poza `_claude_files`, kopia na serwerze PRZED rsync (STOP-gate ADR-089 bez zmian), raport końcowy wymienia każdą ścieżkę zostawioną na serwerze, stare kopie sprzed 2026-12-18 w `~/public_html/chat.divezone.pl/_deploy_bak/` i `~/_deploy_bak/` czekają na CHAT-T-207, nowych kopii tam nie zapisujesz.
4. Nowego pliku szablonu nie utworzono (pkt 3 zlecenia). Innych zdań nie zmieniano. Akapit „Wycofanie (ADR-141…)” i akapity o `~/_diag` nietknięte.

## KROK 2. Weryfikacja (wyniki uruchomionych komend)

- `grep -c '_deploy_bak' CLAUDE.md` PO: **2** (przed 3)
- `git diff --numstat -- CLAUDE.md`: `4	2	CLAUDE.md` (dwie linie ŚWIAT zmienione, dodana pusta linia i linia akapitu)
- `grep -n '_deploy_bak' CLAUDE.md` PO, z kategorią:

| linia (stan po edycji) | początek | kategoria |
|---|---|---|
| 20 | „**Kopie wdrożeń (oba światy, ADR-089 nota 1, CHAT-T-206).**” … „Stare kopie sprzed 2026-12-18 leżą w …” | stare kopie (T-207) |
| 30 | „- **Wycofanie (ADR-141 „Wyjście”…** … Kopie sprzed wdrożenia: …” | wycofanie ADR-141 (T-207) |

Kryterium spełnione: żadne zdanie w `CLAUDE.md` nie wskazuje `_deploy_bak` jako miejsca zapisu nowej kopii. Kategorii spoza listy brak.

Kontrola dodatkowa `grep -n -iE 'backup|deploy_bak|kopi[ae] ' CLAUDE.md`: poza liniami 17, 18, 20, 30 jedyne trafienie to linia 84 („kopia robocza ma prawdziwy klucz”, purge LSCache), które nie dotyczy kopii wdrożeń.

## KROK 3. Git

- Commit obejmuje wyłącznie: `CLAUDE.md`, `_docs/21_STATUS_PROJEKTU.md` (wpis 4.42 na górze, numstat `1	0`, istniejące wpisy bez zmian), ten raport.
- Cudze zmiany w drzewie (`_docs/scripts/railway_monitor_guard.sh`, `_ops/newtmp2_root/purge_litespeed.php`, `standalone/config/routes.php`, pliki `??`) nietknięte. Bez `stash`, bez `git add .`.
- HEAD po i wynik `git push`: dopisane w sekcji „Wynik push” niżej osobnym commitem (amend zabroniony, a hash commita nie może być znany w jego własnej treści).

## Uwagi o rozbieżnościach

- Brak rozbieżności z zleceniem. Linie w tabeli to numeracja na stanie po edycji, przed commitem tego zadania. W trwałym odesłaniu obowiązuje cytat początku akapitu.

## Wynik push

- HEAD przed: `f8c30bc`. HEAD po commicie zadania: `f2a3427` (`git show --stat`: `CLAUDE.md` 6 ±, `_docs/21_STATUS_PROJEKTU.md` +1, raport +58, razem 3 pliki). Bramka `git ls-tree -r HEAD --name-only | wc -l`: 975.
- Przed push: `git fetch -q && git rev-list HEAD..origin/main --count` = `0`.
- `git push origin main`: `f8c30bc..f2a3427  main -> main`, exit 0.
- Niezależny pomiar: `git ls-remote origin refs/heads/main` = `f2a34270cdf1785bba8542f447d00ee5b70dff65`, zgodny z lokalnym HEAD.
- Ta sekcja dopisana i wypchnięta osobnym commitem `docs(CHAT-T-206): raport, wynik push`.

═══ CHAT-T-206 · BACKEND · DONE ═══
