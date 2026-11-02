#!/usr/bin/env bash
# E1 (Client-Stopp), Konfiguration B, Bedingung E-C-B. Aufnahme eines E1-Laufs auf dem Pi.
#
#   Vorher (mindestens 5 min vor der Aufnahme, damit einige Zyklen protokolliert sind):
#     bash 03_IDS/scripts/pi/e7_start_client.sh <RUN> E-C-B
#   Aufnahme:
#     bash 03_IDS/scripts/pi/capture_e1.sh <RUN> [TERM|KILL] [ID]      (ID = E-C-B)
#   Lauf 1 und 2 mit TERM, Lauf 3 mit KILL (AUFNAHMEPLAN_E1_E7.md, Abschnitt 1; vorbereitet 01.11.2026).
#
# Ablauf (rund 12 min, Bediener am Fenster, Zeitlinie durch das Skript):
#   Vorlauf 60 s
#   Phase vor_stopp     Fenster oeffnen, >= 60 s halten, schliessen; 90 s Pause
#   Stopp               Signal an die Prozessgruppe des Clients (TERM bzw. KILL);
#                       Zeitlinie client_stop_requested / client_stop_completed (nur ohne Clientprozess)
#   Phase gestoppt      nach 15 s oeffnen (innerhalb der 40-s-Indikatorlatenz), >= 60 s halten,
#                       schliessen (ausserhalb der Latenz); 60 s; Erschuetterung (klopfen);
#                       warten, bis der Stopp insgesamt >= 300 s dauert
#   Neustart            start_longpoll.sh neu (neue Subscription, longpoll_events_erneuert.jsonl);
#                       Zeitlinie client_restart_requested / client_restart_ready; 60 s warten
#   Phase nach_neustart Fenster oeffnen, >= 60 s halten, schliessen
#   Nachlauf 60 s, Aufnahme beenden
# Das Skript veraendert nichts am Netz und nichts an start_longpoll.sh; es protokolliert und
# fordert auf. Dateien und Zeitmarken wie bei E7 (e7_lib.sh); die Auswertung ist
# 03_IDS/scripts/run_e1.py.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: capture_e1.sh <RUN> [TERM|KILL] [ID]}"
SIGNAL="${2:-TERM}"
ID="${3:-E-C-B}"
case "${SIGNAL}" in TERM|KILL) ;; *) echo "FEHLER: Signal muss TERM oder KILL sein."; exit 1;; esac
HOLD_S="${E1_HOLD_S:-60}"        # Haltezeit offen (>= 60 s: kein Vibrationszustand, keine Poll-Ueberlappung)
GAP_S="${E1_GAP_S:-90}"          # Pause vor dem Stopp
VORLAUF_S=60
NACHLAUF_S=60
STOPP_MIN_S="${E1_STOPP_MIN_S:-300}"   # Mindestdauer des Stopps (Plan: etwa 5 min)
CLIENT_MIN_ALTER_S=120           # Client soll vor der Aufnahme einige Zyklen protokolliert haben
SAFETY_CAP_S=$((45 * 60))        # harte Obergrenze der Capture-Dauer

e7_require tshark; e7_require python3; e7_require timeout; e7_require ss; e7_require setsid
[ -e "${NRF_EXTCAP}" ] || { echo "FEHLER: nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"; exit 1; }
[ -f "${NRF_SCRIPT}" ]  || { echo "FEHLER: Sniffer-Script fehlt: ${NRF_SCRIPT}"; exit 1; }

RUN_DIR="$(e7_run_dir "${ID}" "${RUN}")"
RUN_PAD=$(printf "%02d" "${RUN}")
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
PLOG="${RUN_DIR}/longpoll_prozess.log"
JSONL="${RUN_DIR}/longpoll_events.jsonl"
ETH_PID=""; ZIG_PID=""; TRIAL=0

cleanup() {
    [ -n "${ETH_PID}" ] && kill "${ETH_PID}" 2>/dev/null || true
    [ -n "${ZIG_PID}" ] && kill "${ZIG_PID}" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

tl() { e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }
lb() { e7_log_label "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }

# ---- Vorpruefungen --------------------------------------------------------------
[ -d "${RUN_DIR}" ] || { echo "FEHLER: ${RUN_DIR} fehlt; zuerst: bash 03_IDS/scripts/pi/e7_start_client.sh ${RUN} ${ID}"; exit 1; }
if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then echo "FEHLER: Run existiert bereits (${RUN_DIR}). Nichts wird ueberschrieben."; exit 1; fi
if [ -e "${RUN_DIR}/longpoll_events_erneuert.jsonl" ]; then echo "FEHLER: In ${RUN_DIR} liegt schon ein erneuerter Client-Log."; exit 1; fi
e7_client_alive "${RUN_DIR}" || { echo "FEHLER: Client laeuft nicht (client.pid). Letzte Protokollzeilen:"; tail -n 5 "${PLOG}" || true; exit 1; }
grep -q "CLIENT_EXIT" "${PLOG}" && { echo "FEHLER: CLIENT_EXIT im Protokoll: Client hat sich beendet."; exit 1; }
SUB_EPOCH="$(e7_subscribe_epoch "${PLOG}")"
[ -n "${SUB_EPOCH}" ] || { echo "FEHLER: keine 'Subscription ID' in ${PLOG}."; exit 1; }
ALTER_S=$(python3 -c "import sys,time; print(int(time.time()-float(sys.argv[1])))" "${SUB_EPOCH}")
if [ "${ALTER_S}" -ge $((23 * 3600)) ]; then
    echo "FEHLER: Subscription ist $((ALTER_S/3600)) h alt; der Verfall (24 h) wuerde in die Aufnahme fallen. Client neu starten."; exit 1
fi
if [ "${ALTER_S}" -lt "${CLIENT_MIN_ALTER_S}" ]; then
    echo "WARNUNG: Client erst ${ALTER_S} s alt (empfohlen >= ${CLIENT_MIN_ALTER_S} s, damit Zyklen im Log stehen)."
fi
if [ -n "$(e7_first_error_epoch "${JSONL}")" ]; then
    echo "FEHLER: Fehlerantworten im Client-Log: Subscription ungueltig. Client neu starten."; exit 1
fi
[ "$(e7_count_established_8444)" -gt 0 ] || echo "WARNUNG: keine ESTABLISHED :${API_PORT}-Verbindung sichtbar (zwischen zwei Zyklen moeglich)."
echo "E1 ${ID} run${RUN_PAD}: Signal ${SIGNAL}; Subscription $((ALTER_S/60)) min alt; Zyklen im Log: $(wc -l < "${JSONL}")."
echo "   Zeit (Pi): $(date -u +%Y-%m-%dT%H:%M:%SZ)   NTP: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || echo unbekannt)"
read -rp "Weiter mit der Aufnahme? [j/N] " antwort; [ "${antwort}" = "j" ] || exit 1

# ---- Capture ---------------------------------------------------------------------
echo "Starte eth0 + Zigbee (Obergrenze ${SAFETY_CAP_S} s) ..."
tshark -i "${ETH_IFACE}" -a duration:"${SAFETY_CAP_S}" -w "${ETH_OUT}" >/dev/null 2>&1 &
ETH_PID=$!
timeout "${SAFETY_CAP_S}" python3 "${NRF_SCRIPT}" --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
    --fifo "${ZIG_OUT}" --capture >/dev/null 2>&1 &
ZIG_PID=$!
T_START="$(e7_now)"
lb 0 "capture_start" "${T_START}"
tl "setup" "capture_start" "subscribe_epoch=${SUB_EPOCH} signal_geplant=${SIGNAL}" "${T_START}"
sleep 2
kill -0 "${ETH_PID}" 2>/dev/null || { echo "FEHLER: eth0-Capture sofort beendet."; exit 1; }
kill -0 "${ZIG_PID}" 2>/dev/null || { echo "FEHLER: Zigbee-Capture sofort beendet."; exit 1; }
echo "OK: beide Captures laufen."
e7_countdown "${VORLAUF_S}" "Vorlauf, NICHTS tun"

# ---- Ereignisbausteine -----------------------------------------------------------
fenster() {  # phase
    local phase="$1" t_open t_close
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[${phase}] Fenster JETZT vollstaendig OEFFNEN und direkt danach ENTER: "
    t_open="$(e7_now)"; lb "${TRIAL}" "window_open" "${t_open}"; tl "${phase}" "window_open" "" "${t_open}"
    e7_countdown "${HOLD_S}" "Fenster offen lassen"
    printf '\a'; read -rp "[${phase}] Fenster JETZT SCHLIESSEN und direkt danach ENTER: "
    t_close="$(e7_now)"; lb "${TRIAL}" "window_close" "${t_close}"; tl "${phase}" "window_close" "" "${t_close}"
}
erschuetterung() {  # phase
    local phase="$1" t
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[${phase}] JETZT am Fensterrahmen KLOPFEN (Erschuetterung; Fenster NICHT bewegen), dann ENTER: "
    t="$(e7_now)"; lb "${TRIAL}" "shock" "${t}"; tl "${phase}" "shock" "" "${t}"
}

# ---- Phase vor_stopp -------------------------------------------------------------
echo; echo "──── Phase vor_stopp (Client laeuft) ────"
tl "vor_stopp" "phase_start"
fenster "vor_stopp"
e7_countdown "${GAP_S}" "Stopp in"

# ---- Stopp -----------------------------------------------------------------------
echo; echo "──── Stopp des Clients (Signal ${SIGNAL}) ────"
tl "stopp" "client_stop_requested" "signal=${SIGNAL}"
T_STOP=""
if e7_client_stop "${RUN_DIR}" "${SIGNAL}"; then
    T_STOP="$(e7_now)"
    tl "stopp" "client_stop_completed" "signal=${SIGNAL}; kein Clientprozess mehr aktiv" "${T_STOP}"
    echo "OK: Client beendet (${SIGNAL})."
else
    tl "stopp" "client_stop_failed" "signal=${SIGNAL}; Clientprozess laeuft noch: $(pgrep -af 'start_longpoll' | head -n 2 | tr '\n' ';')"
    echo "FEHLER: Client-Stopp nicht bestaetigt (pgrep -af start_longpoll). Lauf ist als E1 nicht auswertbar."
    read -rp "Aufnahme trotzdem fortsetzen (nur Dokumentation)? [j/N] " a; [ "${a}" = "j" ] || exit 1
    T_STOP="$(e7_now)"
fi

# ---- Phase gestoppt --------------------------------------------------------------
echo; echo "──── Phase gestoppt (kein Client; Stopp >= ${STOPP_MIN_S} s) ────"
tl "gestoppt" "phase_start"
e7_countdown 15 "Oeffnen in"
fenster "gestoppt"
e7_countdown 60 "Erschuetterung in"
erschuetterung "gestoppt"
REST=$(python3 -c "import sys,time; print(max(0, int(float(sys.argv[1]) + float(sys.argv[2]) - time.time())))" "${T_STOP}" "${STOPP_MIN_S}")
e7_countdown "${REST}" "Stoppdauer auffuellen, NICHTS tun"

# ---- Neustart --------------------------------------------------------------------
echo; echo "──── Neustart des Clients (neue Subscription) ────"
tl "neustart" "client_restart_requested" "jsonl=longpoll_events_erneuert.jsonl"
PID=""
for versuch in 1 2 3; do
    if PID="$(e7_client_start "${RUN_DIR}" "longpoll_events_erneuert.jsonl" "longpoll_prozess_erneuert.log")"; then break; fi
    PID=""; echo "   Start fehlgeschlagen (Versuch ${versuch}); in 5 s erneut (Verbindung :${API_PORT} noch belegt?)."; sleep 5
done
NEUSTART_OK=0
if [ -n "${PID}" ]; then
    SUB2=""
    for i in $(seq 1 15); do
        SUB2="$(e7_subscribe_epoch "${RUN_DIR}/longpoll_prozess_erneuert.log")"
        [ -n "${SUB2}" ] && break
        sleep 1
    done
    if [ -n "${SUB2}" ]; then
        tl "neustart" "client_restart_ready" "pid=${PID} subscribe_epoch=${SUB2}"
        echo "OK: neue Subscription bestaetigt (PID ${PID})."
        NEUSTART_OK=1
    else
        tl "neustart" "client_restart_failed" "pid=${PID}; keine Subscription ID nach 20 s: $(tail -n 1 "${RUN_DIR}/longpoll_prozess_erneuert.log" 2>/dev/null | cut -c1-80)"
        echo "FEHLER: keine Subscription ID im erneuerten Protokoll. Neustart NICHT bestaetigt."
    fi
else
    tl "neustart" "client_restart_failed" "start fehlgeschlagen (3 Versuche)"
    echo "FEHLER: neuer Client nicht gestartet."
fi

# ---- Phase nach_neustart ---------------------------------------------------------
if [ "${NEUSTART_OK}" = "1" ]; then
    e7_countdown 60 "Phase nach_neustart in"
    echo; echo "──── Phase nach_neustart ────"
    tl "nach_neustart" "phase_start"
    fenster "nach_neustart"
else
    tl "nach_neustart" "phase_entfaellt" "neustart_unbestaetigt"
    echo "WARNUNG: Phase nach_neustart entfaellt; Aufnahme wird mit Nachlauf beendet."
fi

# ---- Nachlauf und Ende -----------------------------------------------------------
e7_countdown "${NACHLAUF_S}" "Nachlauf"
T_END="$(e7_now)"
lb 0 "capture_end" "${T_END}"
tl "nachlauf" "capture_end" "" "${T_END}"
kill "${ETH_PID}" 2>/dev/null || true; kill "${ZIG_PID}" 2>/dev/null || true
wait "${ETH_PID}" 2>/dev/null || true; wait "${ZIG_PID}" 2>/dev/null || true
ETH_PID=""; ZIG_PID=""
echo "OK: Aufnahme beendet. Den erneuerten Client beenden mit:"
echo "    kill -TERM -- -\$(cat ${RUN_DIR}/client.pid)   # danach: pgrep -af start_longpoll"
echo "Dateien in ${RUN_DIR}:"; ls -la "${RUN_DIR}"
echo "Naechste Schritte (Entwicklungsrechner): Run-Ordner nach 02_BL_events/dataset/events/${ID}/run${RUN_PAD}/ kopieren,"
echo "    python run_pipeline.py --ab 0   (aus 02_BL_events/)      dann   python scripts/run_e1.py --nur-pruefen   (aus 03_IDS/)"
