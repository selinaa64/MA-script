#!/usr/bin/env bash
# Gemeinsame Bausteine der E7-Skripte (Raspberry Pi). Wird per "source" geladen.
# Nichts hier veraendert start_longpoll.sh, capture_event_final.sh oder capture_pilot.sh;
# der Long-Poll-Client wird unveraendert gestartet (ein RE/subscribe, RE/longPoll 30 s,
# kein Retry) und nur von aussen protokolliert.
#
# Dateien je Run (dataset/events/<ID>/run<NN>/):
#   e7_timeline.csv              id,run,phase,action,epoch,notes   (alle Zeitmarken, Pi-Systemzeit)
#   longpoll_events.jsonl        Antworten des ersten Clients (start_longpoll.sh, unveraendert)
#   longpoll_prozess.log         stdout/stderr des ersten Clients, jede Zeile mit Epoche
#                                (enthaelt "Subscription ID: ..." und am Ende "CLIENT_EXIT code=N")
#   longpoll_events_erneuert.jsonl / longpoll_prozess_erneuert.log   dasselbe nach der Erneuerung
#   client.pid                   Prozessgruppe des laufenden Clients
#   labels.csv                   Sensoraktionen wie in den Ereignisaufnahmen
#   <ID>_run<NN>_ETH0.pcap, <ID>_run<NN>_ZIGBEE.pcap

E7_ID_DEFAULT="E-V-B"
E7_CFG="B"
ETH_IFACE="${ETH_IFACE:-eth0}"
NRF_EXTCAP="${NRF_EXTCAP:-/dev/ttyACM0}"
NRF_CHANNEL="${NRF_CHANNEL:-11}"
CONTROLLER_IP="${CONTROLLER_IP:-192.168.4.25}"
API_PORT="${API_PORT:-8444}"
E7_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BL_DIR="$(cd "${E7_SCRIPT_DIR}/../../../02_BL_events" && pwd)"
NRF_SCRIPT="${BL_DIR}/sniffer_file/nrf802154_sniffer.py"
LONGPOLL_START_SCRIPT="${LONGPOLL_START_SCRIPT:-${BL_DIR}/start_longpoll.sh}"
OUT_ROOT="${BL_DIR}/dataset/events"
LONGPOLL_STARTUP_GRACE=5

e7_now() { date +%s.%N; }

e7_require() { command -v "$1" >/dev/null 2>&1 || { echo "FEHLER: $1 fehlt."; exit 1; }; }

e7_run_dir() {  # ID RUN -> Pfad
    printf '%s/%s/run%02d' "${OUT_ROOT}" "$1" "$2"
}

e7_timeline_init() {  # RUN_DIR
    local f="$1/e7_timeline.csv"
    [ -f "${f}" ] || echo "id,run,phase,action,epoch,notes" > "${f}"
}

e7_log_timeline() {  # RUN_DIR ID RUN phase action [notes] [epoch]
    local dir="$1" id="$2" run="$3" phase="$4" action="$5"
    local notes="${6:-}" epoch="${7:-$(e7_now)}"
    e7_timeline_init "${dir}"
    echo "${id},${run},${phase},${action},${epoch},\"${notes}\"" >> "${dir}/e7_timeline.csv"
}

e7_log_label() {  # RUN_DIR ID RUN trial action [epoch]
    local dir="$1" id="$2" run="$3" trial="$4" action="$5" epoch="${6:-$(e7_now)}"
    local f="${dir}/labels.csv"
    [ -f "${f}" ] || echo "id,run,trial,action,epoch,config" > "${f}"
    echo "${id},${run},${trial},${action},${epoch},${E7_CFG}" >> "${f}"
}

e7_count_established_8444() {
    local n
    n=$(ss -tn state established 2>/dev/null | grep -cE "(:${API_PORT}[[:space:]]|:${API_PORT}$)" || true)
    n="${n//[[:space:]]/}"
    echo "${n:-0}"
}

# Client starten und protokollieren. Jede stdout/stderr-Zeile des Clients bekommt die
# Pi-Systemzeit als Praefix; endet der Client von selbst, steht CLIENT_EXIT mit Exit-Code im
# Protokoll; beim geplanten Stopp (SIGTERM an die Prozessgruppe) schreibt der Wrapper per
# trap CLIENT_EXIT code=143 signal=TERM. Der Client selbst bleibt unveraendert (set -euo pipefail: ein
# Transportfehler von curl beendet ihn; eine JSON-Fehlerantwort nicht).
e7_client_start() {  # RUN_DIR jsonl-name plog-name -> schreibt client.pid
    local dir="$1" jsonl="$1/$2" plog="$1/$3"
    [ -f "${LONGPOLL_START_SCRIPT}" ] || { echo "FEHLER: ${LONGPOLL_START_SCRIPT} fehlt."; exit 1; }
    if [ "$(e7_count_established_8444)" -gt 0 ]; then
        echo "FEHLER: Es besteht bereits eine ESTABLISHED :${API_PORT}-Verbindung. Erst beenden."
        exit 1
    fi
    setsid bash -c '
        trap "printf \"%s CLIENT_EXIT code=143 signal=TERM\n\" \"\$(date +%s.%N)\" >> \"$3\"; exit 143" TERM
        bash "$1" "$2" 2>&1 | while IFS= read -r line; do
            printf "%s %s\n" "$(date +%s.%N)" "$line"
        done >> "$3"
        rc=${PIPESTATUS[0]}
        printf "%s CLIENT_EXIT code=%s\n" "$(date +%s.%N)" "${rc}" >> "$3"
    ' _ "${LONGPOLL_START_SCRIPT}" "${jsonl}" "${plog}" >/dev/null 2>&1 &
    local pid=$!
    echo "${pid}" > "${dir}/client.pid"
    sleep "${LONGPOLL_STARTUP_GRACE}"
    if ! kill -0 "${pid}" 2>/dev/null; then
        echo "FEHLER: Client sofort beendet. Protokoll:"; tail -n 5 "${plog}" 2>/dev/null || true
        exit 1
    fi
    if ! grep -q "Subscription ID:" "${plog}" 2>/dev/null; then
        echo "WARNUNG: Noch keine 'Subscription ID' im Protokoll (${plog}); in 10 s erneut pruefen."
    fi
    echo "${pid}"
}

e7_client_stop() {  # RUN_DIR signal -> 0 wenn beendet
    local dir="$1" sig="${2:-TERM}" pid
    [ -f "${dir}/client.pid" ] || { echo "FEHLER: ${dir}/client.pid fehlt."; return 1; }
    pid=$(cat "${dir}/client.pid")
    kill "-${sig}" -- "-${pid}" 2>/dev/null || kill "-${sig}" "${pid}" 2>/dev/null || true
    local i
    for i in $(seq 1 20); do
        if ! kill -0 "${pid}" 2>/dev/null && ! pgrep -f "start_longpoll" >/dev/null 2>&1; then
            return 0
        fi
        sleep 0.5
    done
    echo "WARNUNG: Client (Wrapper ${pid} oder start_longpoll-Prozess) laeuft nach 10 s noch."
    return 1
}

e7_client_alive() {  # RUN_DIR
    local pid
    [ -f "$1/client.pid" ] || return 1
    pid=$(cat "$1/client.pid")
    kill -0 "${pid}" 2>/dev/null
}

e7_first_error_epoch() {  # jsonl -> received_epoch der ersten Antwort mit Fehlercode -32001, sonst leer
    python3 - "$1" <<'PY'
import json, sys
p = sys.argv[1]
try:
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            r = d.get("response")
            if isinstance(r, list) and any(isinstance(x, dict) and isinstance(x.get("error"), dict)
                                           and x["error"].get("code") == -32001 for x in r):
                print(d["received_epoch"]); break
except FileNotFoundError:
    pass
PY
}

e7_subscribe_epoch() {  # plog -> Epoche der Zeile "Subscription ID:", sonst leer
    [ -f "$1" ] || return 0
    grep -m1 "Subscription ID:" "$1" | awk '{print $1}'
}

e7_countdown() {  # sekunden text
    local dur="$1" msg="$2" i
    for ((i=dur; i>0; i--)); do
        printf "\r   %s: %4d s " "${msg}" "${i}"
        sleep 1
    done
    printf "\n"
}

# ---- Halt-Probelauf (Nachtrag 1.1, 29.10.2026) -------------------------------------------
# Der Client laeuft in einer eigenen Prozessgruppe (setsid in e7_client_start): Wrapper-bash,
# start_longpoll.sh, die Befehlssubstitution mit curl (haelt die offene Abfrage) und die
# Protokollschleife. SIGSTOP/SIGCONT gehen an die ganze Gruppe; start_longpoll.sh bleibt unveraendert.
HALT_BASE="${BL_DIR}/dataset/attacks"

e7_client_pgid() {  # RUN_DIR -> Prozessgruppe des Clients
    local pid; pid=$(cat "$1/client.pid" 2>/dev/null) || return 1
    ps -o pgid= -p "${pid}" 2>/dev/null | tr -d ' '
}

e7_gruppe() {  # PGID -> "pid pgid stat comm" aller Prozesse der Gruppe
    ps -eo pid=,pgid=,stat=,comm= 2>/dev/null | awk -v g="$1" '$2==g'
}

e7_alle_gestoppt() {  # PGID -> 0, wenn jeder Prozess der Gruppe im Zustand T ist
    local n_all n_t
    n_all=$(e7_gruppe "$1" | wc -l)
    n_t=$(e7_gruppe "$1" | awk '$3 ~ /^T/' | wc -l)
    [ "${n_all}" -gt 0 ] && [ "${n_all}" -eq "${n_t}" ]
}

e7_keiner_gestoppt() {  # PGID -> 0, wenn kein Prozess der Gruppe im Zustand T ist
    [ "$(e7_gruppe "$1" | awk '$3 ~ /^T/' | wc -l)" -eq 0 ]
}

e7_verbindungen() {  # Momentaufnahme aller :8444-Verbindungen mit Zustand und TCP-Details
    ss -tnio state all "( dport = :${API_PORT} )" 2>/dev/null
}

e7_monitor_start() {  # RUN_DIR PGID -> monitor.log (je Sekunde Prozesszustaende und Verbindungen)
    local dir="$1" pgid="$2"
    ( while :; do
        t=$(e7_now)
        e7_gruppe "${pgid}" | sed "s/^/${t} PS /"
        ss -tn state all "( dport = :${API_PORT} )" 2>/dev/null | awk -v t="${t}" 'NR>1{print t" SS "$0}'
        sleep 1
      done ) >> "${dir}/monitor.log" 2>&1 &
    echo $! > "${dir}/monitor.pid"
}

e7_monitor_stop() {  # RUN_DIR
    [ -f "$1/monitor.pid" ] && kill "$(cat "$1/monitor.pid")" 2>/dev/null || true
}

e7_warte_auf_antwort() {  # JSONL [max_s] -> wartet auf die naechste neue Antwortzeile, gibt ihre Erkennungszeit aus
    local f="$1" max="${2:-70}" n0 n i
    n0=$(wc -l < "${f}")
    for i in $(seq 1 $((max * 10))); do
        n=$(wc -l < "${f}")
        if [ "${n}" -gt "${n0}" ]; then e7_now; return 0; fi
        sleep 0.1
    done
    return 1
}

e7_client_halt() {  # PGID -> 0, wenn danach alle Prozesse der Gruppe gestoppt sind
    kill -STOP -- "-$1" 2>/dev/null || return 1
    sleep 0.3
    e7_alle_gestoppt "$1"
}

e7_client_weiter() {  # PGID -> 0, wenn danach kein Prozess der Gruppe mehr gestoppt ist
    kill -CONT -- "-$1" 2>/dev/null || return 1
    sleep 0.3
    e7_keiner_gestoppt "$1"
}
