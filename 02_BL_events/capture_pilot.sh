#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# capture_pilot.sh
# Version: 2026-09-23-v2
#   v2: ETHBLOCK kurz=30 s (10 s ablaufbedingt unmoeglich); Varianten
#       term|kill statt graceful|abrupt; requested/completed/ready-
#       Zeitstempel fuer Client-Stopp/-Neustart; Delay-Sichtbarkeits-
#       Bestaetigung als Pflicht-Timeline-Eintrag; QC zusaetzlich mit
#       Koordinator 0x0000 und Port 443.
#
# Capture-Skript fuer kontrollierte IDS-/Anomalie-PILOTEN im eigenen,
# isolierten Smart-Home-Testbed (defensive Forschung, Masterarbeit).
#
# ZWECK: reproduzierbare Aufzeichnung kontrollierter Kommunikations-
# abweichungen (Client-Ausfall, Sensor offline, ETH-Unterbrechung,
# zusaetzliche Latenz) mit sekundengenauer Ground Truth.
#
# Dieses Skript NIMMT NUR AUF, LABELT und FUEHRT DURCH den Versuch.
# Es manipuliert selbst KEINEN Netzwerkverkehr: Unterbrechung und
# Latenz (P-ETHBLOCK-B / P-DELAY-B) werden extern vom Bediener
# aktiviert; das Skript protokolliert nur die Zeitpunkte.
#
# =====================  WICHTIG: DATENTRENNUNG  =====================
# Ausgabe liegt BEWUSST unter  dataset_pilots/  (NICHT dataset/):
# Stufe 0/1, build_ground_truth und build_api_ground_truth lesen mit
#   DATASET_ROOT.rglob(...) bzw. DATASET_ROOT.glob("*/*/*/...")
# ALLES unter dataset/ ein. Ein Ordner dataset/pilots/<SZEN>/runXX
# haette exakt die passende Tiefe -- die Piloten wuerden unbemerkt in
# capture_meta, events.csv und damit in Fenster/Training einfliessen.
# dataset_pilots/ ist fuer die eingefrorene Angreifer-Pipeline
# unsichtbar. Diese Daten sind AUSSCHLIESSLICH fuer IDS-/Anomalie-
# Piloten bestimmt: niemals Training, Featureauswahl oder GEN-Holdout.
# ====================================================================
#
# Long-Poll-Inhalte bleiben Ground Truth / Validierung -- niemals
# IDS-Feature.
#
# Aufruf:
#   ./capture_pilot.sh P-CLIENT-B   1  [term|kill]
#   ./capture_pilot.sh P-ZBOFF-B    1  [motion|contact]
#   ./capture_pilot.sh P-ETHBLOCK-B 1  [kurz|lang]
#   ./capture_pilot.sh P-DELAY-B    1  <delay-Beschreibung, z.B. 200ms>
#
# Ablauf jedes Piloten (identisches Grundmuster fuer Vergleichbarkeit):
#   Vorlauf -> Referenz-Open/Close -> Stoerphase (szenariospezifisch)
#   -> Recovery-Open/Close -> Nachlauf -> QC
# ============================================================

ETH_IFACE="eth0"
NRF_EXTCAP="/dev/ttyACM0"
NRF_CHANNEL=11

CONTROLLER_IP="192.168.4.25"
API_PORT=8444

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NRF_SCRIPT="${SCRIPT_DIR}/sniffer_file/nrf802154_sniffer.py"
OUT_ROOT="${SCRIPT_DIR}/dataset_pilots"

LONGPOLL_START_SCRIPT="${LONGPOLL_START_SCRIPT:-${SCRIPT_DIR}/start_longpoll.sh}"
LONGPOLL_STARTUP_GRACE=3

API_CHECK_SECONDS=20
SYNC_TOLERANCE=15
MIN_ZIGBEE_FRAMES=20

INITIAL_WAIT=45          # Vorlauf: Takte etablieren
PILOT_HOLD_S=10          # feste Fenster-Hold-Zeit ALLER Pilot-Trials:
                         # konstant, damit Referenz/Stoerung/Recovery
                         # direkt vergleichbar sind (keine Hold-Matrix noetig)
REF_GAP_S=90             # Abstand Referenz -> Stoerphase (wie E-W-Minimum)
OBSERVE_S=60             # Beobachtungsfenster nach Stoer-Ende
                         # (Nachlieferung? Reconnects? Rejoin?)
POST_ROLL=60             # garantierter Nachlauf wie bei den Event-Runs
ZBOFF_OFFLINE_S=180      # Offline-Phase: deckt viele 7,5/15-s-Pollzyklen ab
SAFETY_CAP_S=3600        # harte Obergrenze beider Captures (Notbremse);
                         # regulaeres Ende erfolgt explizit nach dem Nachlauf

ETH_PID=""
ZIG_PID=""
LONGPOLL_PID=""
LONGPOLL_OWNED=0
CAPTURE_START_EPOCH=""
TRIAL_NO=0

usage() {
    echo "Aufruf:  $0 <SZENARIO> <RUN> [VARIANTE]"
    echo
    echo "  P-CLIENT-B   <run> [term|kill]         kontrollierter Long-Poll-Client-Ausfall"
    echo "                                         Variante = gesendetes SIGNAL. Das tatsaechliche"
    echo "                                         Netzverhalten (close_notify/FIN/RST) wird NICHT"
    echo "                                         unterstellt, sondern offline aus dem PCAP bestimmt."
    echo "  P-ZBOFF-B    <run> [motion|contact]    Sensor kontrolliert offline/online"
    echo "                                         motion  = 0x7995 offline, Querereignis Fenster"
    echo "                                         contact = 0x748c offline, Querereignis Bewegung"
    echo "  P-ETHBLOCK-B <run> [kurz|lang]         temporaere Kommunikationsunterbrechung"
    echo "                                         (extern aktivieren; kurz ~30 s, lang ~90 s;"
    echo "                                         kuerzer als ~30 s laesst der Ablauf mit"
    echo "                                         Open/Close waehrend der Stoerung nicht zu)"
    echo "  P-DELAY-B    <run> <beschreibung>      zusaetzliche Latenz (extern aktivieren);"
    echo "                                         Beschreibung wird als Metadatum geloggt,"
    echo "                                         z.B. 200ms"
    exit 1
}

cleanup() {
    [ -n "${ETH_PID}" ] && kill -0 "${ETH_PID}" 2>/dev/null && kill "${ETH_PID}" 2>/dev/null || true
    [ -n "${ZIG_PID}" ] && kill -0 "${ZIG_PID}" 2>/dev/null && kill "${ZIG_PID}" 2>/dev/null || true
    if [ "${LONGPOLL_OWNED}" -eq 1 ] && [ -n "${LONGPOLL_PID}" ]; then
        kill -TERM -- "-${LONGPOLL_PID}" 2>/dev/null || kill "${LONGPOLL_PID}" 2>/dev/null || true
        wait "${LONGPOLL_PID}" 2>/dev/null || true
        LONGPOLL_PID=""
        LONGPOLL_OWNED=0
    fi
}
trap cleanup INT TERM EXIT

require() { command -v "$1" >/dev/null 2>&1 || { echo "❌ $1 fehlt."; exit 1; }; }

check_requirements() {
    require tshark; require python3; require timeout; require ss; require setsid
    [ -e "${NRF_EXTCAP}" ] || { echo "❌ nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"; exit 1; }
    [ -f "${NRF_SCRIPT}" ]  || { echo "❌ Sniffer-Script nicht gefunden: ${NRF_SCRIPT}"; exit 1; }
}

# ---- Logging --------------------------------------------------------
# labels.csv:         gleiches Format wie die Event-Runs (Sensor-Aktionen)
# pilot_timeline.csv: Pilot-Semantik inkl. Stoer-/Client-/Sensorzeitpunkten
#                     -> das ist die Angriffs-/Stoer-Ground-Truth des Piloten

log_label() {  # action [trial] [epoch]
    local action="$1"
    local trial="${2:-0}"
    local epoch="${3:-$(date +%s.%N)}"
    echo "${ID},${RUN},${trial},${action},${epoch},${CFG}" >> "${LABELS}"
}

log_timeline() {  # phase action [notes] [epoch]
    local phase="$1" action="$2"
    local notes="${3:-}"
    local epoch="${4:-$(date +%s.%N)}"
    echo "${ID},${RUN},${phase},${action},${epoch},\"${notes}\"" >> "${TIMELINE}"
}

countdown() {  # sekunden text
    local dur="$1" msg="$2"
    for ((i=dur; i>0; i--)); do
        printf "\r   %s: %4d s " "${msg}" "${i}"
        sleep 1
    done
    printf "\n"
}

# ---- Long-Poll (aus capture_event_final.sh uebernommen) -------------

count_established_8444() {
    local n
    n=$(ss -tn state established 2>/dev/null \
        | grep -cE "(:${API_PORT}[[:space:]]|:${API_PORT}$)" || true)
    n="${n//[[:space:]]/}"
    echo "${n:-0}"
}

start_longpoll_client() {  # jsonl-pfad log-pfad
    local jsonl="$1" plog="$2"
    local existing
    existing=$(count_established_8444)
    if [ "${existing}" -gt 0 ]; then
        echo "❌ Es existiert bereits eine ESTABLISHED :${API_PORT}-Verbindung."
        echo "   Bitte externen Long-Poll zuerst beenden."
        exit 1
    fi
    [ -f "${LONGPOLL_START_SCRIPT}" ] || {
        echo "❌ Long-Poll-Startscript nicht gefunden: ${LONGPOLL_START_SCRIPT}"
        exit 1
    }
    echo "▶️  Starte Long-Poll ...  JSONL: ${jsonl}"
    setsid bash "${LONGPOLL_START_SCRIPT}" "${jsonl}" >"${plog}" 2>&1 &
    LONGPOLL_PID=$!
    LONGPOLL_OWNED=1
    sleep "${LONGPOLL_STARTUP_GRACE}"
    if ! kill -0 "${LONGPOLL_PID}" 2>/dev/null; then
        echo "❌ Long-Poll-Prozess ist direkt beendet. Log:"
        cat "${plog}" 2>/dev/null || true
        LONGPOLL_PID=""; LONGPOLL_OWNED=0
        exit 1
    fi
    echo "✅ Long-Poll laeuft (PID ${LONGPOLL_PID})."
}

stop_longpoll_client() {  # signal (TERM|KILL)
    local sig="${1:-TERM}"
    [ "${LONGPOLL_OWNED}" -eq 1 ] || return 0
    if [ -n "${LONGPOLL_PID}" ]; then
        kill "-${sig}" -- "-${LONGPOLL_PID}" 2>/dev/null \
            || kill "-${sig}" "${LONGPOLL_PID}" 2>/dev/null || true
        wait "${LONGPOLL_PID}" 2>/dev/null || true
    fi
    LONGPOLL_PID=""
    LONGPOLL_OWNED=0
}

check_api_state() {
    local n
    echo
    echo "🔍 Pruefe ${API_CHECK_SECONDS}s den Local-API-Verkehr (Port ${API_PORT}) ..."
    n=$(tshark -i "${ETH_IFACE}" -a duration:"${API_CHECK_SECONDS}" \
          -f "host ${CONTROLLER_IP} and tcp port ${API_PORT}" \
          -T fields -e frame.number 2>/dev/null | wc -l)
    n="${n//[[:space:]]/}"
    [ "${n}" -gt 0 ] || { echo "❌ Kein API-Verkehr - Client muss fuer ${ID} laufen."; exit 1; }
    echo "✅ API-Client sichtbar (${n} Pakete)."
}

# ---- Capture --------------------------------------------------------

start_capture() {
    echo
    echo "⏺️  Starte eth0 + Zigbee (Sicherheitsobergrenze ${SAFETY_CAP_S} s) ..."
    tshark -i "${ETH_IFACE}" -a duration:"${SAFETY_CAP_S}" -w "${ETH_OUT}" >/dev/null 2>&1 &
    ETH_PID=$!
    timeout "${SAFETY_CAP_S}" python3 "${NRF_SCRIPT}" \
        --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
        --fifo "${ZIG_OUT}" --capture >/dev/null 2>&1 &
    ZIG_PID=$!
    CAPTURE_START_EPOCH=$(date +%s)
    log_label "capture_start"
    log_timeline "setup" "capture_start"
    sleep 2
    kill -0 "${ETH_PID}" 2>/dev/null || { echo "❌ eth0-Capture sofort beendet."; exit 1; }
    kill -0 "${ZIG_PID}" 2>/dev/null || { echo "❌ Zigbee-Capture sofort beendet."; exit 1; }
    echo "✅ Beide Captures laufen."
}

stop_capture() {
    log_label "capture_end"
    log_timeline "nachlauf" "capture_end"
    [ -n "${ETH_PID}" ] && kill "${ETH_PID}" 2>/dev/null || true
    [ -n "${ZIG_PID}" ] && kill "${ZIG_PID}" 2>/dev/null || true
    wait "${ETH_PID}" 2>/dev/null || true
    wait "${ZIG_PID}" 2>/dev/null || true
    ETH_PID=""; ZIG_PID=""
    echo "✅ Aufnahme beendet."
}

# ---- Live-Plausibilitaets-QC (aus capture_event_final.sh) -----------
check_trigger_frame() {  # src16
    local src="$1" n
    n=$( { tshark -r "${ZIG_OUT}" -Y "wpan.src16==${src} && frame.len==52" \
             -T fields -e frame.time_epoch 2>/dev/null || true; } \
         | awk -v s="$(date -d '15 seconds ago' +%s 2>/dev/null || echo 0)" '$1>=s' \
         | wc -l )
    n="${n//[[:space:]]/}"
    echo "${n:-0}"
}

report_trigger() {  # src16 text
    local seen
    seen=$(check_trigger_frame "$1")
    if [ "${seen}" = "0" ]; then
        echo "   ⚠️  Kein 52-B-Frame von $1 seit Trigger erkannt - $2 pruefen."
    else
        echo "   ✅ ${seen} Sensor-Frame(s) von $1 seit Trigger."
    fi
}

# ---- Ereignis-Bausteine --------------------------------------------
# Fenster-Open/Close mit fester Hold-Zeit. prefix bestimmt die
# Timeline-Aktion: reference_ / affected_ / recovery_ / cross_sensor_.
do_window_event() {  # phase prefix
    local phase="$1" prefix="$2"
    TRIAL_NO=$((TRIAL_NO + 1))
    local open_epoch close_epoch
    printf '\a'
    read -rp "🔔 Fenster JETZT vollstaendig OEFFNEN und direkt danach ENTER: "
    open_epoch=$(date +%s.%N)
    log_label "window_open" "${TRIAL_NO}" "${open_epoch}"
    log_timeline "${phase}" "${prefix}window_open" "" "${open_epoch}"
    echo "   ⏳ Fenster ${PILOT_HOLD_S}s offen lassen ..."
    sleep "${PILOT_HOLD_S}"
    printf '\a'
    read -rp "🔔 Fenster JETZT SCHLIESSEN und direkt danach ENTER: "
    close_epoch=$(date +%s.%N)
    log_label "window_close" "${TRIAL_NO}" "${close_epoch}"
    log_timeline "${phase}" "${prefix}window_close" "" "${close_epoch}"
    report_trigger "0x748c" "Fensterereignis"
    echo "   ℹ️  Hinweis: induzierte Erschuetterung ~1,3-3,3 s nach Open/Close ist normal."
}

do_motion_event() {  # phase prefix
    local phase="$1" prefix="$2"
    TRIAL_NO=$((TRIAL_NO + 1))
    local motion_epoch
    printf '\a'
    read -rp "🔔 JETZT durchs Sichtfeld GEHEN, dann ENTER: "
    motion_epoch=$(date +%s.%N)
    log_label "motion" "${TRIAL_NO}" "${motion_epoch}"
    log_timeline "${phase}" "${prefix}motion" "" "${motion_epoch}"
    report_trigger "0x7995" "Bewegungsereignis"
    echo "   ⚠️  Danach Sichtfeld meiden (~180 s HW-Sperre)."
}

# ---- Szenario-Ablaeufe ---------------------------------------------

run_client_pilot() {   # VARIANTE: term|kill (= gesendetes Signal)
    local sig="TERM"
    [ "${VARIANT}" = "kill" ] && sig="KILL"

    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - NICHTS tun ..."
    sleep "${INITIAL_WAIT}"

    echo; echo "──────── Phase 1: Referenz (Client laeuft) ────────"
    do_window_event "referenz" "reference_"
    countdown "${REF_GAP_S}" "Stoerphase in"

    echo; echo "──────── Phase 2: Client-Stopp (SIG${sig}) ────────"
    # requested = Zeitpunkt des Signals; completed = Prozess nachweislich weg.
    # Welches Netzverhalten daraus folgt (close_notify? FIN? RST?), wird hier
    # NICHT unterstellt, sondern offline aus dem PCAP klassifiziert.
    local stop_req_epoch stop_done_epoch
    stop_req_epoch=$(date +%s.%N)
    log_timeline "stoerung" "client_stop_requested" "signal=${sig}" "${stop_req_epoch}"
    log_label "client_stop" "0" "${stop_req_epoch}"
    stop_longpoll_client "${sig}"
    stop_done_epoch=$(date +%s.%N)
    log_timeline "stoerung" "client_stop_completed" "signal=${sig}" "${stop_done_epoch}"
    echo "✅ Client beendet (SIG${sig})."
    countdown 15 "Ereignis waehrend Ausfall in"

    echo; echo "──────── Phase 3: Ereignis WAEHREND Client-Ausfall ────────"
    do_window_event "stoerung" "affected_"
    countdown "${OBSERVE_S}" "Client-Neustart in"

    echo; echo "──────── Phase 4: Client-Neustart ────────"
    # requested = Startaufruf; ready = Prozess laeuft nach Startup-Grace.
    # Recovery-Latenzen gegen 'ready' rechnen, nicht gegen 'requested'.
    local restart_req_epoch restart_ready_epoch
    restart_req_epoch=$(date +%s.%N)
    log_timeline "recovery" "client_restart_requested" "jsonl=$(basename "${LONGPOLL_RESTART_JSONL}")" "${restart_req_epoch}"
    log_label "client_restart" "0" "${restart_req_epoch}"
    start_longpoll_client "${LONGPOLL_RESTART_JSONL}" "${LONGPOLL_RESTART_LOG}"
    restart_ready_epoch=$(date +%s.%N)
    log_timeline "recovery" "client_restart_ready" "pid=${LONGPOLL_PID}" "${restart_ready_epoch}"
    echo "   👀 BEOBACHTEN: liefert der Neustart das verpasste Ereignis NACH?"
    echo "      (spaeter in ${LONGPOLL_RESTART_JSONL##*/} pruefen)"
    countdown 30 "Recovery-Ereignis in"

    echo; echo "──────── Phase 5: Recovery-Ereignis ────────"
    do_window_event "recovery" "recovery_"
}

run_zboff_pilot() {    # VARIANTE: motion|contact
    local off_node cross_fn off_text cross_text recover_fn
    if [ "${VARIANT}" = "contact" ]; then
        off_node="0x748c"; off_text="Fensterkontakt (inkl. Erschuetterung!)"
        cross_fn="do_motion_event"; cross_text="Bewegung (anderer Knoten)"
        recover_fn="do_window_event"
    else
        off_node="0x7995"; off_text="Bewegungsmelder"
        cross_fn="do_window_event"; cross_text="Fenster (anderer Knoten)"
        recover_fn="do_motion_event"
    fi

    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - NICHTS tun ..."
    sleep "${INITIAL_WAIT}"

    echo; echo "──────── Phase 1: Referenz (alle Knoten online) ────────"
    do_window_event "referenz" "reference_"
    countdown "${REF_GAP_S}" "Sensor-Offline in"

    echo; echo "──────── Phase 2: Sensor offline nehmen ────────"
    echo "   Betroffener Knoten: ${off_node} = ${off_text}"
    printf '\a'
    read -rp "🔔 Sensor JETZT offline nehmen (z.B. Batterie entnehmen), direkt danach ENTER: "
    log_timeline "stoerung" "sensor_offline" "node=${off_node}"
    log_label "sensor_offline"
    echo "   ⏳ Offline-Phase ${ZBOFF_OFFLINE_S}s (deckt viele 7,5/15-s-Pollzyklen ab)."
    echo "   Nach etwa der Haelfte kommt ein Querereignis mit dem ANDEREN Sensor,"
    echo "   damit 'Knoten weg' von 'Zigbee insgesamt weg' unterscheidbar ist."
    countdown $((ZBOFF_OFFLINE_S / 2)) "Querereignis in"

    echo; echo "──────── Phase 3: Querereignis mit dem anderen Sensor: ${cross_text} ────────"
    "${cross_fn}" "stoerung" "cross_sensor_"
    countdown $((ZBOFF_OFFLINE_S / 2)) "Sensor-Online in"

    echo; echo "──────── Phase 4: Sensor wieder online ────────"
    printf '\a'
    read -rp "🔔 Sensor JETZT wieder online nehmen (Batterie einsetzen), direkt danach ENTER: "
    log_timeline "recovery" "sensor_online" "node=${off_node}"
    log_label "sensor_online"
    echo "   👀 BEOBACHTEN: Rejoin-/Association-Verkehr ist erwartbar und wird"
    echo "      mit aufgezeichnet - er ist Teil des Befunds, kein Fehler."
    countdown "${OBSERVE_S}" "Recovery-Ereignis in"

    echo; echo "──────── Phase 5: Recovery-Ereignis mit dem reaktivierten Sensor ────────"
    "${recover_fn}" "recovery" "recovery_"
}

run_ethblock_pilot() { # VARIANTE: kurz|lang
    # kurz = 30 s: kuerzer geht ablaufbedingt nicht, weil waehrend der
    # Stoerung ein komplettes Open/Close (5 s Vorlauf + 10 s Hold +
    # Bedienzeit) liegt. Die Ist-Dauer ergibt sich ohnehin aus den
    # disturbance_start/_end-Zeitstempeln in pilot_timeline.csv.
    local block_s=30
    [ "${VARIANT}" = "lang" ] && block_s=90

    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - NICHTS tun ..."
    sleep "${INITIAL_WAIT}"

    echo; echo "──────── Phase 1: Referenz (Kommunikation normal) ────────"
    do_window_event "referenz" "reference_"
    countdown "${REF_GAP_S}" "Stoerphase in"

    echo; echo "──────── Phase 2: Unterbrechung aktivieren (EXTERN, geplant ~${block_s} s) ────────"
    echo "   Dieses Skript veraendert selbst nichts am Netzwerk."
    printf '\a'
    read -rp "🔔 Kommunikationsunterbrechung JETZT extern aktivieren, direkt danach ENTER: "
    log_timeline "stoerung" "disturbance_start" "type=ethblock;variant=${VARIANT};planned_s=${block_s}"
    log_label "disturbance_start"
    countdown 5 "Ereignis waehrend Unterbrechung in"

    echo; echo "──────── Phase 3: Ereignis WAEHREND der Unterbrechung ────────"
    do_window_event "stoerung" "affected_"

    local rest=$((block_s > PILOT_HOLD_S + 10 ? block_s - PILOT_HOLD_S - 10 : 0))
    [ "${rest}" -gt 0 ] && countdown "${rest}" "geplantes Stoer-Ende in"

    echo; echo "──────── Phase 4: Unterbrechung aufheben (EXTERN) ────────"
    printf '\a'
    read -rp "🔔 Kommunikation JETZT wieder freigeben, direkt danach ENTER: "
    log_timeline "recovery" "disturbance_end" "type=ethblock;variant=${VARIANT}"
    log_label "disturbance_end"
    echo "   👀 BEOBACHTEN: Retransmissions? Reconnect? Wird das Ereignis NACHGELIEFERT?"
    countdown "${OBSERVE_S}" "Recovery-Ereignis in"

    echo; echo "──────── Phase 5: Recovery-Ereignis ────────"
    do_window_event "recovery" "recovery_"
}

run_delay_pilot() {    # VARIANTE: freitext-Delay-Beschreibung (Metadatum)
    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - NICHTS tun ..."
    sleep "${INITIAL_WAIT}"

    echo; echo "──────── Phase 1: Referenz (ohne Zusatzlatenz) ────────"
    do_window_event "referenz" "reference_"
    countdown "${REF_GAP_S}" "Stoerphase in"

    echo; echo "──────── Phase 2: Latenz aktivieren (EXTERN, dokumentiert: ${VARIANT}) ────────"
    echo "   Dieses Skript veraendert selbst nichts am Netzwerk."
    echo "   ⚠️  VORBEDINGUNG: Die Sichtbarkeit der Zusatzlatenz am Capture-Punkt"
    echo "      muss VORAB extern verifiziert sein (Egress-Capture liegt VOR der"
    echo "      qdisc; Ingress-Delay wirkt NACH dem Tap)."
    local antwort
    read -rp "   Sichtbarkeit am Messpunkt bereits verifiziert? Tippe JA + ENTER: " antwort
    if [ "${antwort}" != "JA" ]; then
        echo "❌ Abbruch: erst den Sichtbarkeitstest durchfuehren, dann den Pilot."
        exit 1
    fi
    log_timeline "stoerung" "delay_visibility_confirmed" "setting=${VARIANT}"
    printf '\a'
    read -rp "🔔 Zusatzlatenz JETZT extern aktivieren, direkt danach ENTER: "
    log_timeline "stoerung" "disturbance_start" "type=delay;setting=${VARIANT}"
    log_label "disturbance_start"
    countdown 10 "erstes Ereignis unter Latenz in"

    echo; echo "──────── Phase 3: Ereignis 1 unter Latenz ────────"
    do_window_event "stoerung" "affected_"
    countdown "${REF_GAP_S}" "Ereignis 2 unter Latenz in"

    echo; echo "──────── Phase 4: Ereignis 2 unter Latenz ────────"
    do_window_event "stoerung" "affected_"
    countdown 10 "Latenz-Ende in"

    echo; echo "──────── Phase 5: Latenz entfernen (EXTERN) ────────"
    printf '\a'
    read -rp "🔔 Zusatzlatenz JETZT entfernen, direkt danach ENTER: "
    log_timeline "recovery" "disturbance_end" "type=delay;setting=${VARIANT}"
    log_label "disturbance_end"
    countdown "${OBSERVE_S}" "Recovery-Ereignis in"

    echo; echo "──────── Phase 6: Recovery-Ereignis ────────"
    do_window_event "recovery" "recovery_"
}

# ---- vereinfachte QC ------------------------------------------------
qc() {
    local eth_pkts zig_pkts api_pkts cloud_pkts s748c s7995 s0000 eth_dur zig_dur diff status
    status="OK"
    eth_pkts=$(tshark -r "${ETH_OUT}" -T fields -e frame.number 2>/dev/null | wc -l); eth_pkts="${eth_pkts//[[:space:]]/}"
    zig_pkts=$(tshark -r "${ZIG_OUT}" -T fields -e frame.number 2>/dev/null | wc -l); zig_pkts="${zig_pkts//[[:space:]]/}"
    api_pkts=$(tshark -r "${ETH_OUT}" -Y "tcp.port==${API_PORT}" -T fields -e frame.number 2>/dev/null | wc -l); api_pkts="${api_pkts//[[:space:]]/}"
    cloud_pkts=$(tshark -r "${ETH_OUT}" -Y "tcp.port==443" -T fields -e frame.number 2>/dev/null | wc -l); cloud_pkts="${cloud_pkts//[[:space:]]/}"
    s748c=$(tshark -r "${ZIG_OUT}" -Y "wpan.src16==0x748c && frame.len==52" -T fields -e frame.number 2>/dev/null | wc -l); s748c="${s748c//[[:space:]]/}"
    s7995=$(tshark -r "${ZIG_OUT}" -Y "wpan.src16==0x7995 && frame.len==52" -T fields -e frame.number 2>/dev/null | wc -l); s7995="${s7995//[[:space:]]/}"
    # Koordinator: ALLE Frames (nicht nur 52 B) - Kontrollgroesse fuer
    # P-ZBOFF-B: "ein Endknoten schweigt" vs. "Zigbee insgesamt weg".
    s0000=$(tshark -r "${ZIG_OUT}" -Y "wpan.src16==0x0000" -T fields -e frame.number 2>/dev/null | wc -l); s0000="${s0000//[[:space:]]/}"

    echo
    echo "── Qualitaetskontrolle (Pilot) ──────────────────────"
    echo "eth0-Pakete:        ${eth_pkts}"
    echo "Zigbee-Frames:      ${zig_pkts}"
    echo "52B 0x748c:         ${s748c}   (RAW, vor Dedup)"
    echo "52B 0x7995:         ${s7995}   (RAW, vor Dedup)"
    echo "Frames 0x0000:      ${s0000}   (Koordinator, alle Frametypen)"
    echo "Port-8444:          ${api_pkts}   (lokaler Client)"
    echo "Port-443:           ${cloud_pkts}   (Cloud)"

    if [ "${ID}" = "P-ZBOFF-B" ] && [ "${s0000}" -eq 0 ]; then
        echo "❌ Keine Koordinator-Frames - Zigbee-Aufnahme insgesamt pruefen."
        status="FEHLER"
    fi

    [ -s "${ETH_OUT}" ] || { echo "❌ eth0-Datei leer."; status="FEHLER"; }
    [ -s "${ZIG_OUT}" ] || { echo "❌ Zigbee-Datei leer."; status="FEHLER"; }
    [ "${zig_pkts}" -ge "${MIN_ZIGBEE_FRAMES}" ] 2>/dev/null || {
        echo "⚠️  Sehr wenige Zigbee-Frames."; [ "${status}" = "OK" ] && status="WARN"; }
    [ "${api_pkts}" -gt 0 ] || {
        echo "❌ Kein Port-8444-Verkehr - Client-Phasen pruefen."; status="FEHLER"; }

    local n_timeline
    n_timeline=$(( $(wc -l < "${TIMELINE}") - 1 ))
    echo "Timeline-Eintraege: ${n_timeline}"
    [ "${n_timeline}" -ge 6 ] || {
        echo "⚠️  Timeline unerwartet kurz."; [ "${status}" = "OK" ] && status="WARN"; }

    eth_dur=$(tshark -r "${ETH_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1); eth_dur="${eth_dur:-0}"
    zig_dur=$(tshark -r "${ZIG_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1); zig_dur="${zig_dur:-0}"
    diff=$(awk -v a="${eth_dur}" -v b="${zig_dur}" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.1f", d}')
    echo "Sync-Differenz:     ${diff} s"
    awk -v d="${diff}" -v t="${SYNC_TOLERANCE}" 'BEGIN{exit !(d>t)}' \
        && { echo "⚠️  Sync > ${SYNC_TOLERANCE}s."; [ "${status}" = "OK" ] && status="WARN"; }

    echo
    echo "QC-Status: ${status}"
    echo "scenario,run,variant,eth_pkts,zigbee_frames,raw52b_0x748c,raw52b_0x7995,frames_0x0000,api8444_pkts,cloud443_pkts,timeline_rows,status" > "${QC_OUT}"
    echo "${ID},${RUN},${VARIANT},${eth_pkts},${zig_pkts},${s748c},${s7995},${s0000},${api_pkts},${cloud_pkts},${n_timeline},${status}" >> "${QC_OUT}"
}

# ---------------- Main ----------------
[ "$#" -ge 2 ] || usage
ID="$1"; RUN="$2"; VARIANT="${3:-}"
[[ "${RUN}" =~ ^[0-9]+$ ]] || { echo "❌ RUN muss eine Zahl sein."; exit 1; }
CFG="B"

case "${ID}" in
    P-CLIENT-B)
        VARIANT="${VARIANT:-term}"
        # Alt-Namen auf die Signal-Benennung normalisieren.
        [ "${VARIANT}" = "graceful" ] && VARIANT="term"
        [ "${VARIANT}" = "abrupt" ]   && VARIANT="kill"
        [[ "${VARIANT}" == "term" || "${VARIANT}" == "kill" ]] || usage
        ;;
    P-ZBOFF-B)
        VARIANT="${VARIANT:-motion}"
        [[ "${VARIANT}" == "motion" || "${VARIANT}" == "contact" ]] || usage
        ;;
    P-ETHBLOCK-B)
        VARIANT="${VARIANT:-kurz}"
        [[ "${VARIANT}" == "kurz" || "${VARIANT}" == "lang" ]] || usage
        ;;
    P-DELAY-B)
        [ -n "${VARIANT}" ] || { echo "❌ P-DELAY-B braucht eine Delay-Beschreibung (z.B. 200ms)."; usage; }
        ;;
    *) echo "❌ Unbekanntes Pilot-Szenario: ${ID}"; usage ;;
esac

RUN_PAD=$(printf "%02d" "${RUN}")
RUN_DIR="${OUT_ROOT}/${ID}/run${RUN_PAD}"
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
LABELS="${RUN_DIR}/labels.csv"
TIMELINE="${RUN_DIR}/pilot_timeline.csv"
QC_OUT="${RUN_DIR}/qc.csv"
META_OUT="${RUN_DIR}/pilot_meta.csv"
LONGPOLL_RUN_JSONL="${RUN_DIR}/longpoll_events.jsonl"
LONGPOLL_PROCESS_LOG="${RUN_DIR}/longpoll_process.log"
LONGPOLL_RESTART_JSONL="${RUN_DIR}/longpoll_events_restart.jsonl"
LONGPOLL_RESTART_LOG="${RUN_DIR}/longpoll_process_restart.log"

check_requirements

if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then
    echo "❌ Run existiert bereits: ${RUN_DIR}"
    echo "   Nichts wird ueberschrieben."
    exit 1
fi

echo
echo "============================================================"
echo " IDS-PILOT: ${ID} | Run ${RUN_PAD} | Variante: ${VARIANT}"
echo "============================================================"
echo "⚠️  NUR fuer IDS-/Anomalie-Piloten. NIEMALS fuer Training,"
echo "    Featureauswahl oder GEN-Holdout verwenden."
echo "    Ablage: ${RUN_DIR}"
echo "    (dataset_pilots/ ist fuer die Angreifer-Pipeline unsichtbar.)"
echo
echo "📱 Handy-App: geschlossen   🟦 Bluetooth: AUS   (Konfiguration B)"
case "${ID}" in
    P-CLIENT-B)
        echo "🎯 Ablauf: Referenz -> Client-Stopp (${VARIANT}) -> Ereignis im Ausfall"
        echo "          -> Client-Neustart -> Recovery. Fenster-Hold fest ${PILOT_HOLD_S} s." ;;
    P-ZBOFF-B)
        echo "🎯 Ablauf: Referenz -> Sensor offline (${VARIANT}) -> Querereignis"
        echo "          -> Sensor online -> Recovery. Batterie-Entnahme selbst durchfuehren." ;;
    P-ETHBLOCK-B)
        echo "🎯 Ablauf: Referenz -> EXTERNE Unterbrechung (${VARIANT}) -> Ereignis"
        echo "          -> Freigabe -> Recovery. Stoerung selbst extern schalten." ;;
    P-DELAY-B)
        echo "🎯 Ablauf: Referenz -> EXTERNE Latenz (${VARIANT}) -> 2 Ereignisse"
        echo "          -> Latenz weg -> Recovery. Latenz selbst extern schalten." ;;
esac
echo "============================================================"

mkdir -p "${RUN_DIR}"
echo "id,run,trial,action,epoch,config" > "${LABELS}"
echo "scenario,run,phase,action,epoch,notes" > "${TIMELINE}"
echo "scenario,run,variant,pilot_hold_s,ref_gap_s,observe_s,post_roll_s,script_version,started_utc" > "${META_OUT}"
echo "${ID},${RUN},${VARIANT},${PILOT_HOLD_S},${REF_GAP_S},${OBSERVE_S},${POST_ROLL},2026-09-23-v2,$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "${META_OUT}"

start_longpoll_client "${LONGPOLL_RUN_JSONL}" "${LONGPOLL_PROCESS_LOG}"

echo
read -rp "Setup korrekt? ENTER fuer den API-Check: "
check_api_state
echo
read -rp "Alles bereit? ENTER startet JETZT die Aufnahme: "

start_capture

case "${ID}" in
    P-CLIENT-B)   run_client_pilot ;;
    P-ZBOFF-B)    run_zboff_pilot ;;
    P-ETHBLOCK-B) run_ethblock_pilot ;;
    P-DELAY-B)    run_delay_pilot ;;
esac

echo
echo "⏳ Garantierter Nachlauf: ${POST_ROLL} s"
countdown "${POST_ROLL}" "Nachlauf"

stop_capture
stop_longpoll_client "TERM"
qc

echo
echo "============================================================"
echo "✅ ${ID} Run ${RUN_PAD} abgeschlossen"
echo "eth0:     ${ETH_OUT}"
echo "Zigbee:   ${ZIG_OUT}"
echo "Labels:   ${LABELS}"
echo "Timeline: ${TIMELINE}"
echo "Meta:     ${META_OUT}"
echo "LongPoll: ${LONGPOLL_RUN_JSONL}"
if [ "${ID}" = "P-CLIENT-B" ]; then
    echo "LongPoll (Neustart): ${LONGPOLL_RESTART_JSONL}"
fi
echo "QC:       ${QC_OUT}"
echo "============================================================"
