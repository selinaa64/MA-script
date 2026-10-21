#!/usr/bin/env bash
# E7, Phase Erneuerung: laufenden Client beenden (SIGTERM, protokolliert) und einen neuen
# Client mit neuer Subscription starten. Wird von capture_e7.sh aufgerufen; einzeln nur
# im Notfall. Alle Zeitmarken in e7_timeline.csv (client_stop_requested/completed,
# client_restart_requested/ready); der neue Client schreibt longpoll_events_erneuert.jsonl
# und longpoll_prozess_erneuert.log. start_longpoll.sh bleibt unveraendert.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: e7_resubscribe.sh <RUN> [ID]}"
ID="${2:-${E7_ID_DEFAULT}}"
RUN_DIR="$(e7_run_dir "${ID}" "${RUN}")"
[ -d "${RUN_DIR}" ] || { echo "FEHLER: ${RUN_DIR} fehlt."; exit 1; }
if [ -e "${RUN_DIR}/longpoll_events_erneuert.jsonl" ]; then
    echo "FEHLER: Erneuerung fuer diesen Run existiert schon."; exit 1
fi
echo "Erneuerung: Client beenden und neu abonnieren."
e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "erneuerung" "client_stop_requested" "signal=TERM"
e7_log_label "${RUN_DIR}" "${ID}" "${RUN}" 0 "client_stop"
if e7_client_stop "${RUN_DIR}" TERM; then
    e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "erneuerung" "client_stop_completed" "signal=TERM"
else
    e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "erneuerung" "client_stop_completed" "signal=TERM prozess_noch_aktiv=1"
fi
sleep 2
e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "erneuerung" "client_restart_requested" "jsonl=longpoll_events_erneuert.jsonl"
e7_log_label "${RUN_DIR}" "${ID}" "${RUN}" 0 "client_restart"
PID="$(e7_client_start "${RUN_DIR}" "longpoll_events_erneuert.jsonl" "longpoll_prozess_erneuert.log")"
sleep 5
SUB_EPOCH="$(e7_subscribe_epoch "${RUN_DIR}/longpoll_prozess_erneuert.log")"
e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "erneuerung" "client_restart_ready" "pid=${PID} subscribe_epoch=${SUB_EPOCH:-fehlt}"
[ -n "${SUB_EPOCH}" ] && echo "OK: neue Subscription (PID ${PID})." || echo "WARNUNG: keine Subscription ID im neuen Protokoll."
