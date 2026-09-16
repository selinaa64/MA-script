#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# capture_baseline.sh
#
# Eine Ausführung = genau EIN Baseline-Run.
# eth0 + Zigbee werden gleichzeitig aufgenommen.
#
# Aufruf:
#   sudo ./capture_baseline.sh B-A 1
#   sudo ./capture_baseline.sh B-B 1
#   sudo ./capture_baseline.sh B-C 1
#   sudo ./capture_baseline.sh B-D 1
#   sudo ./capture_baseline.sh B-LONG 1
#   sudo ./capture_baseline.sh B-SESSION 1
# ============================================================

ETH_IFACE="eth0"
NRF_EXTCAP="/dev/ttyACM0"
NRF_CHANNEL=11

CONTROLLER_IP="192.168.4.25"
API_PORT=8444

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NRF_SCRIPT="${SCRIPT_DIR}/../sniffer_file/nrf802154_sniffer.py"
OUT_ROOT="${SCRIPT_DIR}/dataset/baselines"

API_CHECK_SECONDS=35
SYNC_TOLERANCE=15
MIN_ZIGBEE_FRAMES=20

ETH_PID=""
ZIG_PID=""
CAPTURE_START_EPOCH=""

usage() {
    echo "Aufruf:"
    echo "  sudo $0 <ID> <RUN>"
    echo
    echo "IDs:"
    echo "  B-A        App geschlossen, API-Client AUS, 15 min"
    echo "  B-B        App geschlossen, API-Client AN,  15 min"
    echo "  B-C        App offen,       API-Client AUS, 15 min"
    echo "  B-D        App offen,       API-Client AN,  15 min"
    echo "  B-LONG     App geschlossen, API-Client AN,  24 h"
    echo "  B-LONG-A   App geschlossen, API-Client AUS, 12 h"
    echo "  B-SESSION  App wechselt geschlossen/offen, API-Client AN, 15 min"
    exit 1
}

cleanup() {
    if [ -n "${ETH_PID}" ] && kill -0 "${ETH_PID}" 2>/dev/null; then
        kill "${ETH_PID}" 2>/dev/null || true
    fi
    if [ -n "${ZIG_PID}" ] && kill -0 "${ZIG_PID}" 2>/dev/null; then
        kill "${ZIG_PID}" 2>/dev/null || true
    fi
}
trap cleanup INT TERM EXIT

require() {
    command -v "$1" >/dev/null 2>&1 || {
        echo "❌ $1 fehlt."
        exit 1
    }
}

check_requirements() {
    require tshark
    require python3
    require timeout

    [ -e "${NRF_EXTCAP}" ] || {
        echo "❌ nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"
        exit 1
    }

    [ -f "${NRF_SCRIPT}" ] || {
        echo "❌ Sniffer-Script nicht gefunden:"
        echo "   ${NRF_SCRIPT}"
        exit 1
    }

    if [ "$(id -u)" -ne 0 ]; then
        echo "⚠️  Script läuft nicht als root. tshark kann dadurch scheitern."
    fi
}

# Erwartung an Port 8444 vor Beginn kontrollieren.
# 35 s reichen bei einem ~31-s-Poll-Takt, um normalerweise mindestens
# einen API-Austausch zu sehen.
check_api_state() {
    local expected="$1"
    local n

    echo
    echo "🔍 Prüfe ${API_CHECK_SECONDS}s lang den Local-API-Verkehr auf Port ${API_PORT} ..."
    ETH_LOG="${RUN_DIR}/eth0_capture.log"

    n=$(
        tshark -i "${ETH_IFACE}" \
            -a duration:"${API_CHECK_SECONDS}" \
            -f "host ${CONTROLLER_IP} and tcp port ${API_PORT}" \
            -T fields -e frame.number \
            2>/dev/null | wc -l
    )
    n="${n//[[:space:]]/}"

    if [ "${expected}" = "ON" ]; then
        if [ "${n}" -eq 0 ]; then
            echo "❌ Kein Port-${API_PORT}-Verkehr gefunden."
            echo "   Für diese Config muss der API-Client laufen."
            exit 1
        fi
        echo "✅ API-Client sichtbar (${n} Pakete)."
    else
        if [ "${n}" -gt 0 ]; then
            echo "❌ Port-${API_PORT}-Verkehr gefunden (${n} Pakete)."
            echo "   Für diese Config muss der API-Client AUS sein."
            exit 1
        fi
        echo "✅ Kein API-Client-Verkehr sichtbar."
    fi
}

log_label() {
    local action="$1"
    echo "${action},$(date +%s.%N)" >> "${LABELS}"
}

print_setup() {
    echo
    echo "============================================================"
    echo " Baseline: ${ID} | Run ${RUN_PAD} | Dauer: ${DURATION_TEXT}"
    echo "============================================================"

    case "${ID}" in
        B-A)
            echo "📱 App:        GESCHLOSSEN"
            echo "🔌 API-Client: AUS"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-B)
            echo "📱 App:        GESCHLOSSEN"
            echo "🔌 API-Client: AN"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-C)
            echo "📱 App:        OFFEN, Display wach lassen"
            echo "🔌 API-Client: AUS"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-D)
            echo "📱 App:        OFFEN, Display wach lassen"
            echo "🔌 API-Client: AN"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-LONG)
            echo "📱 App:        GESCHLOSSEN"
            echo "🔌 API-Client: AN und während der gesamten 24 h laufen lassen"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-LONG-A)
            echo "📱 App:        GESCHLOSSEN"
            echo "🔌 API-Client: AUS (Config A) - waehrend der 12 h NICHT starten"
            echo "📶 Handy:      WLAN"
            echo "🟦 Bluetooth:  AUS"
            ;;
        B-SESSION)
            echo "📱 Start:      App GESCHLOSSEN"
            echo "🔌 API-Client: AN"
            echo "📶 Handy:      WLAN (durchgehend)"
            echo "🟦 Bluetooth:  AUS"
            echo
            echo "Das Script sagt später, wann die App geöffnet/geschlossen wird."
            ;;
    esac

    echo
    echo "WICHTIG:"
    echo "  - Smartphone während ALLER Configs im WLAN lassen."
echo "  - WLAN während der Aufnahme NICHT ein-/ausschalten."
echo "  - Während der Baseline keine Sensoren absichtlich auslösen."
    echo "  - Bewegungsmelder-Sichtfeld meiden."
    echo "  - Sonst nichts am Setup ändern."
    echo "============================================================"
}

start_capture() {
    mkdir -p "${RUN_DIR}"
    echo "action,epoch" > "${LABELS}"

    echo
    echo "⏺️  Starte eth0 + Zigbee ..."
    ETH_LOG="${RUN_DIR}/eth0_capture.log"
    tshark -i "${ETH_IFACE}" \
        -a duration:"${DURATION}" \
        -w "${ETH_OUT}" \
        >/dev/null 2>&1 &
    ETH_PID=$!

    timeout "${DURATION}" \
        python3 "${NRF_SCRIPT}" \
        --extcap-interface "${NRF_EXTCAP}" \
        --channel "${NRF_CHANNEL}" \
        --fifo "${ZIG_OUT}" \
        --capture \
        >/dev/null 2>&1 &
    ZIG_PID=$!

    CAPTURE_START_EPOCH=$(date +%s)
    log_label "capture_start"

    sleep 2

    if ! kill -0 "${ETH_PID}" 2>/dev/null; then
        echo "❌ eth0-Capture ist direkt beendet."
        exit 1
    fi
    if ! kill -0 "${ZIG_PID}" 2>/dev/null; then
        echo "❌ Zigbee-Capture ist direkt beendet."
        exit 1
    fi

    echo "✅ Beide Captures laufen."
}

run_session_sequence() {
    echo
    echo "⏳ 60 s Startphase: App geschlossen lassen ..."
    sleep 60

    echo
    read -rp "📱 Jetzt App öffnen. WLAN bleibt unverändert AN. ENTER GENAU beim Öffnen der App: "
    log_label "app_open"
    echo "✅ app_open geloggt."

    echo "⏳ App 180 s offen lassen; Display wach lassen ..."
    sleep 180

    echo
    read -rp "📱 Jetzt App schließen. WLAN bleibt unverändert AN. ENTER GENAU beim Schließen der App: "
    log_label "app_close"
    echo "✅ app_close geloggt."

    echo
    echo "Rest der Aufnahme: App geschlossen lassen, nichts weiter tun."
}

wait_for_end() {
    local now elapsed rest

    while kill -0 "${ETH_PID}" 2>/dev/null; do
        now=$(date +%s)
        elapsed=$((now - CAPTURE_START_EPOCH))
        rest=$((DURATION - elapsed))
        [ "${rest}" -lt 0 ] && rest=0

        if [ "${DURATION}" -le 1800 ]; then
            printf "\r⏳ Restzeit ungefähr: %4d s " "${rest}"
            sleep 5
        else
            printf "\r⏳ Restzeit ungefähr: %5d min " "$((rest / 60))"
            sleep 60
        fi
    done

    echo
    wait "${ETH_PID}" 2>/dev/null || true
    wait "${ZIG_PID}" 2>/dev/null || true
    ETH_PID=""
    ZIG_PID=""

    log_label "capture_end"
    echo "✅ Aufnahme beendet."
}

qc() {
    local api_pkts eth_pkts zig_pkts eth_dur zig_dur diff status
    status="OK"

    api_pkts=$(
        tshark -r "${ETH_OUT}" \
            -Y "tcp.port==${API_PORT}" \
            -T fields -e frame.number \
            2>/dev/null | wc -l
    )
    api_pkts="${api_pkts//[[:space:]]/}"

    eth_pkts=$(tshark -r "${ETH_OUT}" -T fields -e frame.number 2>/dev/null | wc -l)
    eth_pkts="${eth_pkts//[[:space:]]/}"

    zig_pkts=$(tshark -r "${ZIG_OUT}" -T fields -e frame.number 2>/dev/null | wc -l)
    zig_pkts="${zig_pkts//[[:space:]]/}"

    echo
    echo "── Qualitätskontrolle ───────────────────────────────"
    echo "eth0-Pakete:     ${eth_pkts}"
    echo "Zigbee-Frames:   ${zig_pkts}"
    echo "Port-8444:       ${api_pkts} Pakete"

    [ -s "${ETH_OUT}" ] || {
        echo "❌ eth0-Datei ist leer."
        status="FEHLER"
    }

    [ -s "${ZIG_OUT}" ] || {
        echo "❌ Zigbee-Datei ist leer."
        status="FEHLER"
    }

    if [ "${zig_pkts}" -lt "${MIN_ZIGBEE_FRAMES}" ]; then
        echo "⚠️  Sehr wenige Zigbee-Frames (${zig_pkts})."
        status="WARN"
    fi

    if [ "${API_EXPECTED}" = "ON" ] && [ "${api_pkts}" -eq 0 ]; then
        echo "❌ API-Client sollte AN sein, aber Port 8444 fehlt."
        status="FEHLER"
    fi

    if [ "${API_EXPECTED}" = "OFF" ] && [ "${api_pkts}" -gt 0 ]; then
        echo "❌ API-Client sollte AUS sein, aber Port 8444 ist vorhanden."
        status="FEHLER"
    fi

    eth_dur=$(tshark -r "${ETH_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1)
    zig_dur=$(tshark -r "${ZIG_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1)

    eth_dur="${eth_dur:-0}"
    zig_dur="${zig_dur:-0}"

    diff=$(awk -v a="${eth_dur}" -v b="${zig_dur}" '
        BEGIN { d=a-b; if(d<0)d=-d; printf "%.1f", d }
    ')

    echo "eth0-Dauer:      ${eth_dur} s"
    echo "Zigbee-Dauer:    ${zig_dur} s"
    echo "Sync-Differenz:  ${diff} s"

    if awk -v d="${diff}" -v t="${SYNC_TOLERANCE}" 'BEGIN {exit !(d>t)}'; then
        echo "⚠️  Capture-Dauern unterscheiden sich um >${SYNC_TOLERANCE}s."
        [ "${status}" = "OK" ] && status="WARN"
    fi

    echo
    echo "QC-Status: ${status}"
    echo "------------------------------------------------------"

    echo "id,run,eth_pkts,zigbee_frames,api8444_pkts,status" > "${QC_OUT}"
    echo "${ID},${RUN},${eth_pkts},${zig_pkts},${api_pkts},${status}" >> "${QC_OUT}"
}

# ---------------- Main ----------------

[ "$#" -eq 2 ] || usage

ID="$1"
RUN="$2"

[[ "${RUN}" =~ ^[0-9]+$ ]] || {
    echo "❌ RUN muss eine Zahl sein."
    exit 1
}

case "${ID}" in
    B-A)
        DURATION=900
        DURATION_TEXT="15 min"
        API_EXPECTED="OFF"
        ;;
    B-B)
        DURATION=900
        DURATION_TEXT="15 min"
        API_EXPECTED="ON"
        ;;
    B-C)
        DURATION=900
        DURATION_TEXT="15 min"
        API_EXPECTED="OFF"
        ;;
    B-D)
        DURATION=900
        DURATION_TEXT="15 min"
        API_EXPECTED="ON"
        ;;
    B-LONG)
        DURATION=86400
        DURATION_TEXT="24 h"
        API_EXPECTED="ON"
        ;;
    B-LONG-A)
        DURATION=43200
        DURATION_TEXT="12 h"
        API_EXPECTED="OFF"
        ;;
    B-SESSION)
        DURATION=900
        DURATION_TEXT="15 min"
        API_EXPECTED="ON"
        ;;
    *)
        echo "❌ Unbekannte Baseline-ID: ${ID}"
        usage
        ;;
esac

RUN_PAD=$(printf "%02d" "${RUN}")
RUN_DIR="${OUT_ROOT}/${ID}/run${RUN_PAD}"
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
LABELS="${RUN_DIR}/labels.csv"
QC_OUT="${RUN_DIR}/qc.csv"

check_requirements

if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then
    echo "❌ Run existiert bereits:"
    echo "   ${RUN_DIR}"
    echo "   Nichts wird überschrieben."
    exit 1
fi

print_setup

echo
read -rp "Setup genau so eingestellt? ENTER für den API-Check: "

check_api_state "${API_EXPECTED}"

echo
read -rp "Alles bereit? ENTER startet JETZT die Aufnahme: "

start_capture

if [ "${ID}" = "B-SESSION" ]; then
    run_session_sequence
fi

wait_for_end
qc

echo
echo "============================================================"
echo "✅ ${ID} Run ${RUN_PAD} abgeschlossen"
echo
echo "eth0:    ${ETH_OUT}"
echo "Zigbee:  ${ZIG_OUT}"
echo "Labels:  ${LABELS}"
echo "QC:      ${QC_OUT}"
echo "============================================================"
