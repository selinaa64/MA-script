#!/usr/bin/env bash
# E7, Schritt 1 (T0): Long-Poll-Client fuer einen E7-Lauf starten und protokollieren.
# Aufruf auf dem Pi, aus beliebigem Verzeichnis:
#     bash 03_IDS/scripts/pi/e7_start_client.sh <RUN>            (ID = E-V-B)
#     bash 03_IDS/scripts/pi/e7_start_client.sh <RUN> <ID>
# Legt dataset/events/<ID>/run<NN>/ an, schreibt e7_timeline.csv (client_start_requested,
# client_start_ready) und startet start_longpoll.sh UNVERAENDERT mit dem JSONL-Pfad
# longpoll_events.jsonl; stdout/stderr landen zeitgestempelt in longpoll_prozess.log
# (Subscription ID, spaeter CLIENT_EXIT). Danach 24 h warten (kein Capture noetig).
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: e7_start_client.sh <RUN> [ID]}"
ID="${2:-${E7_ID_DEFAULT}}"
e7_require python3; e7_require ss; e7_require setsid
RUN_DIR="$(e7_run_dir "${ID}" "${RUN}")"
if [ -f "${RUN_DIR}/client.pid" ] && e7_client_alive "${RUN_DIR}"; then
    echo "FEHLER: Fuer ${RUN_DIR} laeuft bereits ein Client (client.pid)."; exit 1
fi
if [ -e "${RUN_DIR}/longpoll_events.jsonl" ]; then
    echo "FEHLER: ${RUN_DIR}/longpoll_events.jsonl existiert bereits. Nichts wird ueberschrieben."; exit 1
fi
mkdir -p "${RUN_DIR}"
e7_timeline_init "${RUN_DIR}"
echo "E7 ${ID} run${RUN}: Client-Start (T0). Ordner ${RUN_DIR}"
echo "   Zeit (Pi): $(date -u +%Y-%m-%dT%H:%M:%SZ)   NTP: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || echo unbekannt)"
e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "vorlauf" "client_start_requested" "script=$(basename "${LONGPOLL_START_SCRIPT}") sha256=$(sha256sum "${LONGPOLL_START_SCRIPT}" | cut -c1-16)"
PID="$(e7_client_start "${RUN_DIR}" "longpoll_events.jsonl" "longpoll_prozess.log")"
sleep 10
SUB_EPOCH="$(e7_subscribe_epoch "${RUN_DIR}/longpoll_prozess.log")"
if [ -z "${SUB_EPOCH}" ]; then
    echo "FEHLER: Keine 'Subscription ID' im Protokoll. Client beenden und Ursache pruefen:"
    tail -n 10 "${RUN_DIR}/longpoll_prozess.log" || true
    e7_client_stop "${RUN_DIR}" TERM || true
    exit 1
fi
e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "vorlauf" "client_start_ready" "pid=${PID} subscribe_epoch=${SUB_EPOCH}"
VERFALL_ERW=$(python3 -c "import sys,time; t=float(sys.argv[1])+24*3600; print(time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(t)))" "${SUB_EPOCH}")
echo "OK: Client laeuft (PID ${PID}), Subscription um $(date -d "@${SUB_EPOCH%.*}" +%H:%M:%S)."
echo "   Erwarteter Verfall (24 h): ${VERFALL_ERW} (lokal). Capture ab 23 h 45 min starten:"
echo "   bash 03_IDS/scripts/pi/capture_e7.sh ${RUN} ${ID}"
echo "   Bis dahin NICHTS am Client, an Sensoren oder am Netz aendern; Pi nicht neu starten."
