#!/usr/bin/env bash
# E7, Schritt 2 (T0 + 23 h 45 min): Aufnahme eines E7-Laufs (Abonnementverfall).
#     bash 03_IDS/scripts/pi/capture_e7.sh <RUN> [ID]          (ID = E-V-B)
# Voraussetzung: e7_start_client.sh lief vor rund 24 h; der Client laeuft noch
# (client.pid, ESTABLISHED :8444, Subscription ID im Protokoll).
#
# Ablauf (AUFNAHMEPLAN_E1_E7.md, Abschnitt 2; Hypothesen in docs/e7_hypothesen.csv):
#   Vorlauf 60 s
#   Phase gueltig     Fenster oeffnen, >= 60 s halten, schliessen
#   Warten            bis die erste Fehlerantwort -32001 im Client-Log steht
#                     (verfall_beobachtet, automatisch erkannt); Sicherheitsgrenze
#                     erwarteter Verfall + 15 min, dann Rueckfrage
#   Phase verfallen   30 s warten; oeffnen, >= 60 s, schliessen; 90 s; Erschuetterung;
#                     90 s; Bewegung (optional)
#   Erneuerung        e7_resubscribe.sh (Stopp, neue Subscription), 60 s warten
#   Phase erneuert    oeffnen, >= 60 s, schliessen
#   Nachlauf 60 s, Aufnahme beenden
# Das Skript veraendert nichts am Netz; es protokolliert und fordert auf.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: capture_e7.sh <RUN> [ID]}"
ID="${2:-${E7_ID_DEFAULT}}"
FORCE="${E7_FORCE:-0}"           # E7_FORCE=1: Altersgrenze der Subscription ignorieren (nur Test)
HOLD_S="${E7_HOLD_S:-60}"        # Haltezeit offen (>= 60 s: kein Vibrationszustand, keine Poll-Ueberlappung)
GAP_S="${E7_GAP_S:-90}"          # Abstand zwischen Ereignissen
VORLAUF_S=60
NACHLAUF_S=60
SAFETY_CAP_S=$((4 * 3600))       # harte Obergrenze der Capture-Dauer
VERFALL_WARTE_MAX_S=$((15 * 60)) # ueber den erwarteten Verfall hinaus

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

# ---- Vorpruefungen (Readiness 4, 6) ----------------------------------------------
[ -d "${RUN_DIR}" ] || { echo "FEHLER: ${RUN_DIR} fehlt; zuerst e7_start_client.sh ${RUN}."; exit 1; }
if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then echo "FEHLER: Run existiert bereits (${RUN_DIR}). Nichts wird ueberschrieben."; exit 1; fi
e7_client_alive "${RUN_DIR}" || { echo "FEHLER: Client laeuft nicht mehr (client.pid). Letzte Protokollzeilen:"; tail -n 5 "${PLOG}" || true; exit 1; }
grep -q "CLIENT_EXIT" "${PLOG}" && { echo "FEHLER: CLIENT_EXIT im Protokoll: Client hat sich beendet."; exit 1; }
SUB_EPOCH="$(e7_subscribe_epoch "${PLOG}")"
[ -n "${SUB_EPOCH}" ] || { echo "FEHLER: keine 'Subscription ID' in ${PLOG}."; exit 1; }
ALTER_S=$(python3 -c "import sys,time; print(int(time.time()-float(sys.argv[1])))" "${SUB_EPOCH}")
VERFALL_ERW=$(python3 -c "import sys; print(float(sys.argv[1])+24*3600)" "${SUB_EPOCH}")
echo "E7 ${ID} run${RUN_PAD}: Subscription ist $((ALTER_S/60)) min alt; erwarteter Verfall in $(( (24*3600-ALTER_S)/60 )) min."
if [ "${ALTER_S}" -lt $((23*3600 + 30*60)) ] && [ "${FORCE}" != "1" ]; then
    echo "FEHLER: Subscription juenger als 23 h 30 min. Spaeter starten (oder E7_FORCE=1 nur fuer Tests)."; exit 1
fi
if [ -n "$(e7_first_error_epoch "${JSONL}")" ]; then
    echo "WARNUNG: Fehlerantworten liegen schon vor: der Verfall ist bereits eingetreten."
    echo "         Die Phase 'gueltig' entfaellt in diesem Lauf (wird protokolliert)."
fi
[ "$(e7_count_established_8444)" -gt 0 ] || echo "WARNUNG: keine ESTABLISHED :${API_PORT}-Verbindung sichtbar (zwischen zwei Zyklen moeglich)."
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
tl "setup" "capture_start" "subscribe_epoch=${SUB_EPOCH} verfall_erwartet_epoch=${VERFALL_ERW}" "${T_START}"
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
    printf '\a'; read -rp "[${phase}] JETZT am Fenster KLOPFEN (Erschuetterung), dann ENTER: "
    t="$(e7_now)"; lb "${TRIAL}" "shock" "${t}"; tl "${phase}" "shock" "" "${t}"
}
bewegung() {  # phase
    local phase="$1" t
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[${phase}] JETZT durchs Sichtfeld GEHEN, dann ENTER (oder 'n' + ENTER zum Ueberspringen): " a
    [ "${a}" = "n" ] && { tl "${phase}" "motion_uebersprungen"; return 0; }
    t="$(e7_now)"; lb "${TRIAL}" "motion" "${t}"; tl "${phase}" "motion" "" "${t}"
}

# ---- Phase gueltig ---------------------------------------------------------------
if [ -z "$(e7_first_error_epoch "${JSONL}")" ]; then
    echo; echo "──── Phase gueltig (Subscription gueltig) ────"
    tl "gueltig" "phase_start"
    fenster "gueltig"
else
    tl "gueltig" "phase_entfaellt" "verfall_vor_capture"
fi

# ---- Warten auf den Verfall (Referenz: Client-Log) --------------------------------
echo; echo "──── Warten auf den Abonnementverfall (erste Fehlerantwort -32001 im Client-Log) ────"
echo "   Sensoren NICHT bedienen. Erwartet um $(date -d "@${VERFALL_ERW%.*}" +%H:%M:%S) (lokal)."
VERFALL_EPOCH=""
while :; do
    VERFALL_EPOCH="$(e7_first_error_epoch "${JSONL}")"
    [ -n "${VERFALL_EPOCH}" ] && break
    if ! e7_client_alive "${RUN_DIR}"; then
        tl "verfall" "client_exit_unbeabsichtigt" "$(tail -n 1 "${PLOG}" | cut -c1-80)"
        echo "FEHLER: Client hat sich vor dem Verfall beendet. Lauf nicht als Verfall auswertbar."
        read -rp "Aufnahme trotzdem fortsetzen (nur Dokumentation)? [j/N] " a; [ "${a}" = "j" ] || exit 1
        break
    fi
    REST=$(python3 -c "import sys,time; print(int(float(sys.argv[1])-time.time()))" "${VERFALL_ERW}")
    if [ "${REST}" -lt $(( -VERFALL_WARTE_MAX_S )) ]; then
        tl "verfall" "verfall_nicht_beobachtet" "wartezeit_ueberschritten"
        echo "Kein Verfall bis $((VERFALL_WARTE_MAX_S/60)) min nach dem erwarteten Zeitpunkt (H7-a widerlegt?)."
        read -rp "Weiter warten (w), Lauf ohne Verfall fortsetzen (f) oder abbrechen (a)? " a
        case "${a}" in w) VERFALL_ERW=$(python3 -c "import time; print(time.time()+900)");; f) break;; *) exit 1;; esac
    fi
    printf "
   Verfall in %6d s (negativ = ueberfaellig); Zeilen im Log: %s   [s = Warten ueberspringen, nur Probelauf] " "${REST}" "$(wc -l < "${JSONL}")"
    key=""; read -t 2 -rsn1 key || true
    if [ "${key}" = "s" ]; then
        tl "verfall" "verfall_uebersprungen" "manuell (Probelauf, kein Verfall beobachtet)"
        echo; echo "WARNUNG: Warten uebersprungen; dieser Lauf ist kein E7-Verfall."
        break
    fi
done
printf "\n"
if [ -n "${VERFALL_EPOCH}" ]; then
    tl "verfall" "verfall_beobachtet" "erste_fehlerantwort_-32001 erkannt=$(e7_now)" "${VERFALL_EPOCH}"
    echo "OK: Verfall beobachtet um $(date -d "@${VERFALL_EPOCH%.*}" +%H:%M:%S) (Client-Log)."
    e7_countdown 60 "Verfallsphase stabilisieren"
    echo; echo "──── Phase verfallen (Fehlerschleife laeuft, Client lebt) ────"
    tl "verfallen" "phase_start"
    fenster "verfallen"
    e7_countdown "${GAP_S}" "Erschuetterung in"
    erschuetterung "verfallen"
    e7_countdown "${GAP_S}" "Bewegung (optional) in"
    bewegung "verfallen"
    e7_countdown 70 "Erneuerung in"
    e7_client_alive "${RUN_DIR}" || tl "verfallen" "client_exit_unbeabsichtigt" "vor_erneuerung"
fi

# ---- Erneuerung ------------------------------------------------------------------
echo; echo "──── Erneuerung (Stopp + neue Subscription) ────"
if bash "${E7_SCRIPT_DIR}/e7_resubscribe.sh" "${RUN}" "${ID}"; then
    e7_countdown 60 "Phase erneuert in"
    echo; echo "──── Phase erneuert ────"
    tl "erneuert" "phase_start"
    fenster "erneuert"
else
    tl "erneuerung" "erneuerung_fehlgeschlagen" "siehe client_stop_failed/client_restart_failed"
    echo "WARNUNG: Erneuerung nicht bestaetigt; Phase 'erneuert' entfaellt. Aufnahme wird mit Nachlauf beendet."
fi

# ---- Nachlauf und Ende -----------------------------------------------------------
e7_countdown "${NACHLAUF_S}" "Nachlauf"
T_END="$(e7_now)"
lb 0 "capture_end" "${T_END}"
tl "nachlauf" "capture_end" "" "${T_END}"
kill "${ETH_PID}" 2>/dev/null || true; kill "${ZIG_PID}" 2>/dev/null || true
wait "${ETH_PID}" 2>/dev/null || true; wait "${ZIG_PID}" 2>/dev/null || true
ETH_PID=""; ZIG_PID=""
echo "OK: Aufnahme beendet. Laeuft noch ein Client, beenden mit:"
echo "    kill -TERM -- -\$(cat ${RUN_DIR}/client.pid)   # danach: pgrep -af start_longpoll"
echo "Dateien in ${RUN_DIR}:"; ls -la "${RUN_DIR}"
echo "Naechste Schritte (Entwicklungsrechner): Run-Ordner nach 02_BL_events/dataset/events/${ID}/run${RUN_PAD}/ kopieren,"
echo "    python run_pipeline.py --ab 0   (aus 02_BL_events/)      dann   python scripts/run_e7.py --nur-pruefen   (aus 03_IDS/)"
