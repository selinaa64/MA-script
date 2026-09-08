#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# Bosch Motion Detector Lockout Characterization
# D160 / D180 / D190, jeweils 3 Runs
# ============================================================

ETH_IFACE="eth0"

NRF_EXTCAP="/dev/ttyACM0"
NRF_CHANNEL=11

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NRF_SCRIPT="${SCRIPT_DIR}/../sniffer_file/nrf802154_sniffer.py"

INITIAL_WAIT=20
POST_TIME=10
READY_WAIT=200

DELTAS=(160 180 190)
REPS=2

# Neue Session -> alte Daten werden nicht überschrieben
SESSION=$(date +"%Y%m%d_%H%M%S")
BASE_DIR="${SCRIPT_DIR}/captures/motion_lockout/${SESSION}"
LABELS="${BASE_DIR}/labels.csv"

mkdir -p "$BASE_DIR"

echo "scenario,run,action,epoch" > "$LABELS"

ETH_PID=""
ZIGBEE_PID=""

# ------------------------------------------------------------
# Cleanup
# ------------------------------------------------------------

stop_captures() {

    if [ -n "${ETH_PID:-}" ]; then
        kill "$ETH_PID" 2>/dev/null || true
        wait "$ETH_PID" 2>/dev/null || true
        ETH_PID=""
    fi

    if [ -n "${ZIGBEE_PID:-}" ]; then
        kill "$ZIGBEE_PID" 2>/dev/null || true
        wait "$ZIGBEE_PID" 2>/dev/null || true
        ZIGBEE_PID=""
    fi
}

trap stop_captures EXIT INT TERM


# ------------------------------------------------------------
# Label
# ------------------------------------------------------------

log_label() {

    local SCENARIO="$1"
    local RUN="$2"
    local ACTION="$3"

    local EPOCH
    EPOCH=$(date +%s.%N)

    echo "${SCENARIO},${RUN},${ACTION},${EPOCH}" >> "$LABELS"

    echo "  ${ACTION}: ${EPOCH}"
}


# ------------------------------------------------------------
# Countdown
# ------------------------------------------------------------

countdown() {

    local SECONDS="$1"
    local MESSAGE="$2"

    for ((i=SECONDS; i>0; i--)); do
        printf "\r%s: %3d s " "$MESSAGE" "$i"
        sleep 1
    done

    printf "\n"
}


# ------------------------------------------------------------
# Vorab-Checks
# ------------------------------------------------------------

command -v tshark >/dev/null || {
    echo "FEHLER: tshark nicht gefunden"
    exit 1
}

command -v python3 >/dev/null || {
    echo "FEHLER: python3 nicht gefunden"
    exit 1
}

[ -e "$NRF_EXTCAP" ] || {
    echo "FEHLER: nRF Dongle nicht gefunden: $NRF_EXTCAP"
    exit 1
}

[ -f "$NRF_SCRIPT" ] || {
    echo "FEHLER: Sniffer-Script nicht gefunden: $NRF_SCRIPT"
    exit 1
}


# ============================================================
# Runs
# ============================================================

for DELTA in "${DELTAS[@]}"; do

    for ((RUN=1; RUN<=REPS; RUN++)); do

        SCENARIO="D${DELTA}"
        RUN_TAG=$(printf "R%02d" "$RUN")

        RUN_DIR="${BASE_DIR}/${SCENARIO}/${RUN_TAG}"
        mkdir -p "$RUN_DIR"

        PREFIX="ML01_${SCENARIO}_${RUN_TAG}"

        ETH_OUT="${RUN_DIR}/${PREFIX}_ETH0.pcap"
        ZIGBEE_OUT="${RUN_DIR}/${PREFIX}_ZIGBEE.pcap"

        echo
        echo "=================================================="
        echo "${SCENARIO} - ${RUN_TAG}"
        echo "=================================================="
        echo
        echo "Motion 1: nach ${INITIAL_WAIT}s"
        echo "Motion 2: ${DELTA}s nach Motion 1"
        echo
        echo "Sensor muss bereit sein."
        echo "Alarm AUS."
        echo "Long Poll muss laufen."
        echo "Während der Wartezeit NICHT durchs Sichtfeld gehen."
        echo

        read -rp "ENTER wenn alles bereit ist ... "


        # ----------------------------------------------------
        # Captures
        # ----------------------------------------------------

        tshark \
            -i "$ETH_IFACE" \
            -w "$ETH_OUT" \
            >/dev/null 2>&1 &

        ETH_PID=$!


        python3 "$NRF_SCRIPT" \
            --extcap-interface "$NRF_EXTCAP" \
            --channel "$NRF_CHANNEL" \
            --fifo "$ZIGBEE_OUT" \
            --capture \
            >/dev/null 2>&1 &

        ZIGBEE_PID=$!


        # Kurz prüfen, ob Prozesse gestartet sind
        sleep 2

        kill -0 "$ETH_PID" 2>/dev/null || {
            echo "FEHLER: eth0 Capture läuft nicht."
            exit 1
        }

        kill -0 "$ZIGBEE_PID" 2>/dev/null || {
            echo "FEHLER: Zigbee Capture läuft nicht."
            exit 1
        }


        log_label "$SCENARIO" "$RUN" "capture_start"


        # ----------------------------------------------------
        # Baseline
        # ----------------------------------------------------

        countdown "$INITIAL_WAIT" "Ruhephase"


        # ----------------------------------------------------
        # Motion 1
        # ----------------------------------------------------

        echo
        echo "================ MOTION 1 ================="
        log_label "$SCENARIO" "$RUN" "motion_initial_attempt"

        printf '\a'
        echo ">>> JETZT ERSTE BEWEGUNG <<<"
        echo


        # ----------------------------------------------------
        # Delta
        # ----------------------------------------------------

        countdown "$DELTA" "Motion 2 in"


        # ----------------------------------------------------
        # Motion 2
        # ----------------------------------------------------

        echo
        echo "================ MOTION 2 ================="
        log_label "$SCENARIO" "$RUN" "motion_test_attempt"

        printf '\a'
        echo ">>> JETZT ZWEITE IDENTISCHE BEWEGUNG <<<"
        echo


        # ----------------------------------------------------
        # Nachlauf
        # ----------------------------------------------------

        countdown "$POST_TIME" "Nachlauf"


        # ----------------------------------------------------
        # Stop
        # ----------------------------------------------------

        stop_captures

        log_label "$SCENARIO" "$RUN" "capture_end"


        # ----------------------------------------------------
        # Dateien prüfen
        # ----------------------------------------------------

        echo
        echo "Capture-Dateien:"

        if tshark -r "$ETH_OUT" -c 1 >/dev/null 2>&1; then
            COUNT=$(tshark -r "$ETH_OUT" -T fields -e frame.number 2>/dev/null | wc -l)
            echo "  ETH0:    OK (${COUNT} Frames)"
        else
            echo "  ETH0:    FEHLER"
        fi

        if tshark -r "$ZIGBEE_OUT" -c 1 >/dev/null 2>&1; then
            COUNT=$(tshark -r "$ZIGBEE_OUT" -T fields -e frame.number 2>/dev/null | wc -l)
            echo "  Zigbee:  OK (${COUNT} Frames)"
        else
            echo "  Zigbee:  FEHLER"
        fi

        echo
        echo "Run abgeschlossen: $RUN_DIR"


        # ----------------------------------------------------
        # Sensor vollständig ausklingen lassen
        # ----------------------------------------------------

        LAST_DELTA="${DELTAS[-1]}"

        if ! { [ "$DELTA" = "$LAST_DELTA" ] && [ "$RUN" = "$REPS" ]; }; then

            echo
            echo "Sensor für ${READY_WAIT}s vollständig ruhig lassen."
            echo "NICHT durchs Sichtfeld gehen."

            countdown "$READY_WAIT" "Nächster Run in"
        fi

    done
done


echo
echo "=================================================="
echo "CHARACTERIZATION ABGESCHLOSSEN"
echo "=================================================="
echo
echo "Session:"
echo "$BASE_DIR"
echo
echo "Labels:"
echo "$LABELS"
