#!/bin/bash
# CHAT-T-108/109 — cron-guard: pilnuje, ze railway_monitor.php (trasa serwer->Railway) dziala CIAGLE.
# Wskrzesza monitor w DWOCH przypadkach:
#   1) proces padl/zniknal (restart serwera, OOM, crash)
#   2) CICHY ZGON: proces ZYJE, ale ZAMARL na wiszacym polaczeniu i nie loguje (incydent 29-06,
#      monitor 2340898 wisial 46 min w ps, log stal). Wykrywane po SWIEZOSCI logu (mtime > 60s).
# Idempotentny: proces zyje I log swiezy (<60s) -> nic nie rob.
# CHAT-T-209: caly guard dziala pod flock (railway_monitor_guard.lock w $STATE_DIR). Drugi guard,
#   ktory zastanie blokade zajeta, konczy sie exit 0 bez wpisu. Blad samej blokady = wpis
#   "BLAD blokady" w guard.log i exit 1. Monitor startuje z 9>&- (nie dziedziczy blokady).
# Cron co 1 min (CHAT-T-210, ADR-143: skrypt w SCRIPTS_DIR, log w STATE_DIR):
#   * * * * * /home/divezone/scripts/chat/railway_monitor_guard.sh >> /home/divezone/logs/divechat_railway/guard.log 2>&1
# Do 2026-12-21 skrypty, stan i logi lezaly w jednym katalogu ~/_diag (sciezka historyczna, CHAT-T-210).
set -u
# CHAT-T-210 (ADR-143): kod (monitor PHP) w SCRIPTS_DIR, pid, lock, logi i nohup.out w STATE_DIR.
SCRIPTS_DIR=/home/divezone/scripts/chat
STATE_DIR=/home/divezone/logs/divechat_railway
# CHAT-T-190: binarka przypieta na sztywno. NIE wracac do `command -v ea-php84`:
# pod cronem PATH rozstrzyga na /usr/bin/ea-php84 = php-cgi (SAPI cgi-fcgi,
# max_execution_time 30, nie zna nawet -r). Patrz _docs/44, sekcja PULAPKI.
PHP=/usr/local/bin/ea-php84
if [ ! -x "$PHP" ]; then
    for cand in /opt/cpanel/ea-php84/root/usr/bin/php /usr/local/bin/php /usr/bin/php; do
        if [ -x "$cand" ]; then PHP="$cand"; break; fi
    done
fi
SCRIPT="$SCRIPTS_DIR/railway_monitor.php"
PIDFILE="$STATE_DIR/railway_monitor.pid"
OUT="$STATE_DIR/monitor_nohup.out"
STALE_S=60   # log starszy niz to = ZAMARCIE (interwal 5s -> 60s = 12 brakujacych cykli, pewny sygnal)

# --- CHAT-T-209: blokada, jeden guard naraz ---
# Powod: 2026-12-18 12:08:11-12 cztery guardy dzialajace rownolegle (w oknie thrashingu pamieci
# serwera, sar 11:53-12:10) wskrzesily 4 monitory, pidfile znal jeden. Zdrowa sciezka konczy
# sie exit 0, wiec nadmiar nigdy sam sie nie redukowal (3 digesty, logi doby 10-12 MB).
# GLOSNO: nieudane otwarcie deskryptora albo blad flocka = wpis "BLAD blokady" i exit 1.
# Nie wolno powtorzyc cichego exit 0 z railway_tunnel_guard.sh (nieudane exec 9> nie przerywa
# basha, flock na zamknietym fd zwraca 65, CHAT-T-208 sekcja 3.2).
# Zajety lock rozpoznajemy po kodzie -E (LOCK_BUSY_RC), kazdy inny niezerowy kod to blad.
LOCKFILE="$STATE_DIR/railway_monitor_guard.lock"
FLOCK=/usr/bin/flock
LOCK_BUSY_RC=10   # flock -E: kod "zajete", poza zakresem kodow bledow flocka (sysexits 64-78)
if [ ! -x "$FLOCK" ]; then
    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: brak $FLOCK -> exit 1"
    exit 1
fi
if ! exec 9>"$LOCKFILE"; then
    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: nie mozna otworzyc $LOCKFILE -> exit 1"
    exit 1
fi
"$FLOCK" -n -E "$LOCK_BUSY_RC" 9
lock_rc=$?
if [ "$lock_rc" -eq "$LOCK_BUSY_RC" ]; then
    exit 0   # inny guard trzyma blokade: on zrobi robote, ten milczy
fi
if [ "$lock_rc" -ne 0 ]; then
    echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') BLAD blokady: flock rc=$lock_rc na $LOCKFILE -> exit 1"
    exit 1
fi

now=$(date +%s)

# --- swiezosc logu: najnowszy plik po MTIME (odporne na granice polnocy: jak monitor nie
#     wszedl w nowy dzien, najnowszy log to wczorajszy i jego mtime bedzie stary) ---
newest_log=$(ls -1t "$STATE_DIR"/railway_monitor_*.log 2>/dev/null | head -1)
if [ -n "$newest_log" ]; then
    mtime=$(stat -c %Y "$newest_log" 2>/dev/null || echo 0)
    age=$(( now - mtime ))
else
    age=999999   # brak jakiegokolwiek logu = traktuj jak zamarcie/brak startu
fi

# --- czy proces zyje? (pidfile lub pgrep) ---
proc_alive=0
if [ -f "$PIDFILE" ]; then
    PID=$(cat "$PIDFILE" 2>/dev/null)
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then proc_alive=1; fi
fi
if [ "$proc_alive" -eq 0 ] && pgrep -f "railway_monitor\.php" >/dev/null 2>&1; then
    proc_alive=1
fi

# --- ZDROWY: proces zyje I log swiezy -> nic nie rob ---
if [ "$proc_alive" -eq 1 ] && [ "$age" -lt "$STALE_S" ]; then
    exit 0
fi

# --- NIEZDROWY: albo proces padl, albo ZAMARL (log stary mimo zywego procesu) ---
if [ "$proc_alive" -eq 1 ]; then
    reason="ZAMARCIE wykryte (log stary ${age}s, proces zyl) -> kill -9 + restart"
    # ubij zawieszony proces (kill -9 dziala tez na wiszacym/zatrzymanym; SIGKILL nieblokowalny)
    pkill -9 -f "railway_monitor\.php" 2>/dev/null
    sleep 1
else
    reason="proces martwy (log ${age}s) -> restart"
fi
rm -f "$PIDFILE"

# CHAT-T-190: SAPI czytamy DOPIERO tu, na sciezce restartu. Na gorze skryptu
# kosztowaloby ~1440 uruchomien PHP na dobe na sciezce zdrowej, ktora konczy
# sie exit 0 kilka linii wyzej.
PHP_SAPI_SEEN=$("$PHP" -r 'echo PHP_SAPI;' 2>/dev/null || echo "nieznany")

# wskrzeszenie. nohup w kontekscie cron daje $!=pid php (nohup exec'uje komende), pidfile spojny.
# CHAT-T-209: 9>&- zamyka deskryptor blokady w monitorze. Bez tego monitor dziedziczy fd 9
# i trzyma lock przez cale zycie: kazdy nastepny guard widzi "zajete" i konczy exit 0,
# wiec zamarly monitor nigdy nie zostalby wykryty (a to jest caly cel guarda).
nohup "$PHP" "$SCRIPT" >> "$OUT" 2>&1 9>&- &
echo $! > "$PIDFILE"
echo "[guard] $(date '+%Y-%m-%d %H:%M:%S') $reason pid=$(cat "$PIDFILE") sapi=$PHP_SAPI_SEEN php=$PHP"
