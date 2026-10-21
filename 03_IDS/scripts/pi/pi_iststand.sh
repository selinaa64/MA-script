#!/usr/bin/env bash
# Ist-Stand des Raspberry Pi vor einer E7-Aufnahme, NUR LESEND (AUFNAHMEPLAN Abschnitt 0).
#     bash 03_IDS/scripts/pi/pi_iststand.sh [ausgabedatei]
# Standardausgabe: $HOME/pi_iststand_<datum>.txt (auf den Entwicklungsrechner kopieren,
# Ablage 03_IDS/docs/pi_iststand_<datum>.txt). Keine Schluessel, keine Zertifikate.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"
OUT="${1:-${HOME}/pi_iststand_$(date +%Y%m%d_%H%M).txt}"
{
    echo "# Pi-Ist-Stand $(date -u +%Y-%m-%dT%H:%M:%SZ) (nur lesend)"
    echo "## Zeit"; date; timedatectl 2>/dev/null || true
    echo "## Netz"; ip -4 addr 2>/dev/null; echo; ip route 2>/dev/null
    echo "## iptables"; sudo -n iptables -S 2>/dev/null || iptables -S 2>/dev/null || echo "(iptables nicht lesbar ohne sudo)"
    echo "## nat"; sudo -n iptables -t nat -S 2>/dev/null || echo "(nat nicht lesbar ohne sudo)"
    echo "## tc"; tc qdisc show 2>/dev/null || true
    echo "## tshark"; tshark --version 2>/dev/null | head -n 1
    echo "## Sniffer"; ls -la "${NRF_EXTCAP}" 2>/dev/null || echo "Sniffer ${NRF_EXTCAP} nicht vorhanden"
    echo "## Client-Skript"; sha256sum "${LONGPOLL_START_SCRIPT}" 2>/dev/null; grep -n "api-version" "${LONGPOLL_START_SCRIPT}" | head -n 1
    echo "## Verbindungen :${API_PORT}"; ss -tn state established 2>/dev/null | grep -E ":${API_PORT}" || echo "keine ESTABLISHED :${API_PORT}"
    echo "## Laufende Long-Poll-Prozesse"; pgrep -af start_longpoll 2>/dev/null || echo "keine"
    echo "## Controller erreichbar"; ping -c 1 -W 2 "${CONTROLLER_IP}" 2>/dev/null | tail -n 2 || echo "ping fehlgeschlagen"
    echo "## Plattenplatz"; df -h "${HOME}" 2>/dev/null | tail -n 1
    echo "## Datensatzordner"; ls "${OUT_ROOT}" 2>/dev/null | head -n 40
} > "${OUT}" 2>&1
cat "${OUT}"
echo; echo "geschrieben: ${OUT}"
