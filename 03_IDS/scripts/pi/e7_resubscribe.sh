#!/usr/bin/env bash
# E7, Phase Erneuerung: laufenden Client beenden (SIGTERM, protokolliert) und einen neuen
# Client mit neuer Subscription starten. Wird von capture_e7.sh aufgerufen; einzeln nur
# im Notfall. start_longpoll.sh bleibt unveraendert.
#
# Zeitmarken NUR in e7_timeline.csv (labels.csv enthaelt ausschliesslich Sensoraktionen und
# capture_start/end, sonst bricht prepare/build_ground_truth.py ab):
#   client_stop_requested      Signal gesendet
#   client_stop_completed      NUR wenn kein Clientprozess (Wrapper, start_longpoll, curl)
#                              mehr laeuft; sonst client_stop_failed und Abbruch (Exit 2),
#                              kein neuer Client wird gestartet
#   client_restart_requested   Startaufruf des neuen Clients
#   client_restart_ready       NUR wenn im erneuerten Prozessprotokoll eine Subscription ID
#                              steht; sonst client_restart_failed und Abbruch (Exit 3)
# Die Auswertung (ids/e7.py) wertet eine Erneuerung nur mit Subscription ID im
# Prozessprotokoll als 'erneuert'; sonst 'erneuerung_unbestaetigt'.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: e7_resubscribe.sh <RUN> [ID]}"
ID="${2:-${E7_ID_DEFAULT}}"
RUN_DIR="$(e7_run_dir "${ID}" "${RUN}")"
[ -d "${RUN_DIR}" ] || { echo "FEHLER: ${RUN_DIR} fehlt."; exit 1; }
if [ -e "${RUN_DIR}/longpoll_events_erneuert.jsonl" ]; then
    echo "FEHLER: Erneuerung fuer diesen Run existiert schon."; exit 1
fi
tl() { e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }

echo "Erneuerung: Client beenden und neu abonnieren."
tl "erneuerung" "client_stop_requested" "signal=TERM"
if e7_client_stop "${RUN_DIR}" TERM; then
    tl "erneuerung" "client_stop_completed" "signal=TERM; kein Clientprozess mehr aktiv"
else
    tl "erneuerung" "client_stop_failed" "signal=TERM; Clientprozess laeuft noch: $(pgrep -af 'start_longpoll' | head -n 2 | tr '\n' ';')"
    echo "FEHLER: Client-Stopp nicht bestaetigt. Kein neuer Client gestartet. Prozesse pruefen (pgrep -af start_longpoll)."
    exit 2
fi
sleep 2
tl "erneuerung" "client_restart_requested" "jsonl=longpoll_events_erneuert.jsonl"
PID="$(e7_client_start "${RUN_DIR}" "longpoll_events_erneuert.jsonl" "longpoll_prozess_erneuert.log")" || {
    tl "erneuerung" "client_restart_failed" "start fehlgeschlagen"; echo "FEHLER: neuer Client nicht gestartet."; exit 3; }
SUB_EPOCH=""
for i in $(seq 1 10); do
    SUB_EPOCH="$(e7_subscribe_epoch "${RUN_DIR}/longpoll_prozess_erneuert.log")"
    [ -n "${SUB_EPOCH}" ] && break
    sleep 1
done
if [ -z "${SUB_EPOCH}" ]; then
    tl "erneuerung" "client_restart_failed" "pid=${PID}; keine Subscription ID nach 15 s: $(tail -n 1 "${RUN_DIR}/longpoll_prozess_erneuert.log" 2>/dev/null | cut -c1-80)"
    echo "FEHLER: keine Subscription ID im erneuerten Protokoll. Erneuerung NICHT bestaetigt."
    exit 3
fi
tl "erneuerung" "client_restart_ready" "pid=${PID} subscribe_epoch=${SUB_EPOCH}"
echo "OK: neue Subscription bestaetigt (PID ${PID}, Subscription um $(date -d "@${SUB_EPOCH%.*}" +%H:%M:%S))."
