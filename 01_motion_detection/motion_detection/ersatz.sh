#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# Bosch Motion Detector
# Replacement run: D190 R02 only
# ============================================================

ETH_IFACE="eth0"

NRF_EXTCAP="/dev/ttyACM0"
NRF_CHANNEL=11

INITIAL_WAIT=20
DELTA=190
POST_TIME=20

SCENARIO="D190"
RUN=2
RUN_TAG="R02"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

NRF_SCRIPT="${SCRIPT_DIR}/../sniffer_file/nrf802154_sniffer.py"

# ------------------------------------------------------------
# Bestehende Mess-Session automatisch finden
# Voraussetzung:
#   - labels.csv vorhanden
#   - D190/R01 vorhanden
# ------------------------------------------------------------

CAPTURE_ROOT="${SCRIPT_DIR}/captures/motion_lockout"

BASE_DIR=""

while IFS= read -r DIR; do

    if [ -f "${DIR}/labels.csv" ] &&
       [ -d "${DIR}/D190/R01" ]; then

        BASE_DIR="$DIR"
        break
    fi

done < <(
    find "$CAPTURE_ROOT" \
        -mindepth 1 \
        -maxdepth 1 \
        -type d \
        -printf '%T@ %p\n' |
    sort -nr |
    cut -d' ' -f2-
)

if [ -z "$BASE_DIR" ]; then
    echo "FEHLER:"
    echo "Keine bestehende Mess-Session mit"
    echo "  labels.csv"
    echo "und"
    echo "  D190/R01"
    echo "gefunden."
    exit 1
fi


LABELS="${BASE_DIR}/labels.csv"
RUN_DIR="${BASE_DIR}/D190/R02"

PREFIX="ML01_D190_R02"

ETH_OUT="${RUN_DIR}/${PREFIX}_ETH0.pcap"
ZIGBEE_OUT="${RUN_DIR}/${PREFIX}_ZIGBEE.pcap"


# ------------------------------------------------------------
# Sicherheitscheck
# ------------------------------------------------------------

echo
echo "====================================================="
echo "D190 R02 - ERSATZAUFNAHME"
echo "====================================================="
echo
echo "Bestehende Session:"
echo "  $BASE_DIR"
echo
echo "Ausgabe:"
echo "  $RUN_DIR"
echo

if [ -e "$RUN_DIR" ]; then
    echo "FEHLER:"
    echo "$RUN_DIR existiert bereits."
    echo
    echo "Alten fehlerhaften R02-Ordner zuerst löschen."
    exit 1
fi

if grep -q '^D190,2,' "$LABELS"; then
    echo "FEHLER:"
    echo "In labels.csv existieren noch alte D190,R02-Labels."
    echo "Diese zuerst entfernen."
    exit 1
fi

command -v tshark >/dev/null || {
    echo "FEHLER: tshark nicht gefunden."
    exit 1
}

command -v python3 >/dev/null || {
    echo "FEHLER: python3 nicht gefunden."
    exit 1
}

[ -e "$NRF_EXTCAP" ] || {
    echo "FEHLER: nRF-Dongle nicht gefunden: $NRF_EXTCAP"
    exit 1
}

[ -f "$NRF_SCRIPT" ] || {
    echo "FEHLER: Sniffer-Script nicht gefunden: $NRF_SCRIPT"
    exit 1
}

mkdir -p "$RUN_DIR"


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

    local ACTION="$1"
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
    local TEXT="$2"

    for ((i=SECONDS; i>0; i--)); do

        printf "\r%s: %3d s " "$TEXT" "$i"
        sleep 1

    done

    printf "\n"
}


# ============================================================
# START
# ============================================================

echo
echo "Dieser Run ersetzt ausschließlich:"
echo
echo "  D190 R02"
echo
echo "Ablauf:"
echo "  20 s Ruhe"
echo "  Motion 1"
echo "  190 s Ruhe"
echo "  Motion 2"
echo "  20 s Nachlauf"
echo
echo "WICHTIG:"
echo "  - Sensor vorher mindestens 240 s ruhig"
echo "  - Alarm AUS"
echo "  - Long Poll läuft separat"
echo "  - während der 190 s NICHT durchs Sichtfeld"
echo "  - bei MOTION 1 sofort bewegen"
echo "  - bei MOTION 2 sofort bewegen"
echo

read -rp "ENTER wenn Sensor seit >=240 s ruhig und Long Poll gestartet ist ... "


# ------------------------------------------------------------
# Captures starten
# ------------------------------------------------------------

echo
echo "Starte Captures..."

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


sleep 2


# Prüfen, ob beide laufen

kill -0 "$ETH_PID" 2>/dev/null || {
    echo "FEHLER: ETH0-Capture läuft nicht."
    exit 1
}

kill -0 "$ZIGBEE_PID" 2>/dev/null || {
    echo "FEHLER: Zigbee-Capture läuft nicht."
    exit 1
}


log_label "capture_start"


# ------------------------------------------------------------
# 20 s Ruhe
# ------------------------------------------------------------

countdown "$INITIAL_WAIT" "Ruhephase"


# ------------------------------------------------------------
# Motion 1
# ------------------------------------------------------------

echo
echo "====================================================="
echo "                  MOTION 1"
echo "====================================================="

log_label "motion_initial_attempt"

printf '\a'
echo
echo ">>>>>>>>>> JETZT BEWEGEN <<<<<<<<<<"
echo


# ------------------------------------------------------------
# 190 s
# ------------------------------------------------------------

countdown "$DELTA" "Motion 2 in"


# ------------------------------------------------------------
# Motion 2
# ------------------------------------------------------------

echo
echo "====================================================="
echo "                  MOTION 2"
echo "====================================================="

log_label "motion_test_attempt"

printf '\a'
echo
echo ">>>>>>>>>> JETZT BEWEGEN <<<<<<<<<<"
echo


# ------------------------------------------------------------
# Nachlauf
# ------------------------------------------------------------

countdown "$POST_TIME" "Nachlauf"


# ------------------------------------------------------------
# Captures stoppen
# ------------------------------------------------------------

stop_captures

log_label "capture_end"


# ------------------------------------------------------------
# PCAPs prüfen
# ------------------------------------------------------------

echo
echo "Prüfe Aufnahmen..."

if tshark -r "$ETH_OUT" -c 1 >/dev/null 2>&1; then

    COUNT=$(tshark -r "$ETH_OUT" \
        -T fields \
        -e frame.number \
        2>/dev/null |
        wc -l)

    echo "  ETH0:   OK (${COUNT} Frames)"

else

    echo "  ETH0:   FEHLER"

fi


if tshark -r "$ZIGBEE_OUT" -c 1 >/dev/null 2>&1; then

    COUNT=$(tshark -r "$ZIGBEE_OUT" \
        -T fields \
        -e frame.number \
        2>/dev/null |
        wc -l)

    echo "  Zigbee: OK (${COUNT} Frames)"

else

    echo "  Zigbee: FEHLER"

fi


echo
echo "====================================================="
echo "D190 R02 ABGESCHLOSSEN"
echo "====================================================="
echo
echo "Gespeichert:"
echo "  $RUN_DIR"
echo
echo "Dateien:"
echo "  $ETH_OUT"
echo "  $ZIGBEE_OUT"
echo
echo "Labels wurden ergänzt:"
echo "  $LABELS"
echo
