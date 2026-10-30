#!/usr/bin/env bash
# Notfall nach einem abgebrochenen Halt-Probelauf: gestoppten Client fortsetzen, beenden, Restprozesse anzeigen.
#     bash 03_IDS/scripts/pi/halt_notfall.sh <RUN_DIR>
# Schreibt die Schritte in die Zeitleiste des Runs (Phase notfall). Aendert nichts am Netz.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"
RUN_DIR="${1:?Aufruf: halt_notfall.sh <RUN_DIR>}"
ID="$(basename "$(dirname "${RUN_DIR}")")"; RUN="$(basename "${RUN_DIR}" | sed 's/^run0*//')"
tl() { e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "notfall" "$@"; }
PGID="$(e7_client_pgid "${RUN_DIR}" || true)"
if [ -n "${PGID}" ]; then
    kill -CONT -- "-${PGID}" 2>/dev/null && tl "client_continue_notfall" "pgid=${PGID}"
    sleep 1
    kill -TERM -- "-${PGID}" 2>/dev/null && tl "client_stop_requested" "notfall"
    sleep 2
fi
e7_monitor_stop "${RUN_DIR}"
pkill -CONT -f start_longpoll 2>/dev/null || true
echo "Verbliebene Long-Poll-Prozesse:"; pgrep -af start_longpoll || echo "   keine"
echo "Gestoppte Prozesse (Zustand T):"; ps -eo pid,stat,comm | awk '$2 ~ /^T/' || true
echo "ESTABLISHED :${API_PORT}: $(e7_count_established_8444)"
echo "Laufende Mitschnitte (tshark/nrf):"; pgrep -af "tshark|nrf802154" || echo "   keine"
echo "Wenn noch etwas laeuft: pkill -TERM -f start_longpoll; pkill -INT tshark"
