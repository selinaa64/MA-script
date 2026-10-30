#!/usr/bin/env bash
# Halt-Probelauf (Nachtrag 1.1, output/ff2_staerkung/nachtrag_1_1.json): SIGSTOP/SIGCONT des Long-Poll-Clients.
#     bash 03_IDS/scripts/pi/capture_halt_probe.sh --trocken <RUN>    technischer Trockenlauf, ohne Sensoren
#     bash 03_IDS/scripts/pi/capture_halt_probe.sh --probe <RUN>      explorativer Probelauf mit Sensorereignissen
# Rohdaten: 02_BL_events/dataset/attacks/A3-HALT-TROCKEN/run<NN>/ bzw. A3-HALT-PROBE/run<NN>/
# (nicht im Run-Index, nie Entwicklungs- oder Evaluationsdaten). Es wird nichts ueberschrieben.
#
# Ablauf (Zeiten aus Nachtrag 1.1):
#   Vorpruefung     kein laufender Client, keine :8444-Verbindung, Werkzeuge, Firmware-Eingabe
#   Start           eth0 (+ Zigbee nur bei --probe), Client mit neuem Abonnement, Monitor (1 s)
#   Vorlauf 70 s    erster Abfragewechsel vorbei
#   Kontrolle       (--probe) Bewegung, Oeffnen, >= 60 s, Schliessen; je 10 s nach Beginn einer Abfrage;
#                   danach warten bis >= 200 s nach der Bewegung (Sperre des Bewegungsmelders)
#   Halt            3 s nach Beginn einer Abfrage SIGSTOP an die Prozessgruppe; Pruefung: alle Prozesse T
#                   (--probe) E1 Bewegung bei +8 s, E2 Klopfen bei +45 s
#                   SIGCONT bei +65 s; Pruefung: kein Prozess T
#   Gesundheit      zwei Antworten abwarten, kein -32001; (--probe) Oeffnen, >= 60 s, Schliessen
#   Ende            Nachlauf 60 s, Client beenden (SIGTERM), Mitschnitt beenden, Kurzpruefung
# Bei Abbruch (Strg+C, Fehler) setzt cleanup() einen gestoppten Client fort, beendet ihn und die Mitschnitte.
# start_longpoll.sh und das IDS bleiben unveraendert.
set -uo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

MODUS="${1:?Aufruf: capture_halt_probe.sh --trocken|--probe <RUN>}"
RUN="${2:?Aufruf: capture_halt_probe.sh --trocken|--probe <RUN>}"
case "${MODUS}" in --trocken) ID="A3-HALT-TROCKEN";; --probe) ID="A3-HALT-PROBE";; *) echo "Modus --trocken oder --probe"; exit 1;; esac
VORLAUF_S=70; HALT_NACH_ABFRAGE_S=3; E1_S=8; E2_S=45; HALT_S=65; NACHLAUF_S=60; HOLD_S=60; BEWEGUNG_SPERRE_S=200
SAFETY_CAP_S=$((90 * 60))

RUN_PAD=$(printf "%02d" "${RUN}")
RUN_DIR="${HALT_BASE}/${ID}/run${RUN_PAD}"
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
JSONL="${RUN_DIR}/longpoll_events.jsonl"
PLOG="${RUN_DIR}/longpoll_prozess.log"
ETH_PID=""; ZIG_PID=""; PGID=""; HALTED=0; CLIENT_GESTARTET=0; TRIAL=0; T_BEWEGUNG=""

tl() { e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }
lb() { e7_log_label "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }
snap() {  # name -> Momentaufnahme Prozesse und Verbindungen
    { echo "# $(e7_now) $1"; echo "## Prozessgruppe ${PGID}"; e7_gruppe "${PGID}"; echo "## :${API_PORT}"; e7_verbindungen; } >> "${RUN_DIR}/momentaufnahmen.txt"
}

cleanup() {
    local rc=$?
    if [ "${HALTED}" = "1" ] && [ -n "${PGID}" ]; then
        kill -CONT -- "-${PGID}" 2>/dev/null; tl "notfall" "client_continue_notfall" "cleanup rc=${rc}"; HALTED=0
        echo "NOTFALL: Client fortgesetzt (SIGCONT)."
    fi
    e7_monitor_stop "${RUN_DIR}"
    if [ "${CLIENT_GESTARTET}" = "1" ] && e7_client_alive "${RUN_DIR}"; then
        tl "ende" "client_stop_requested" "signal=TERM"
        if e7_client_stop "${RUN_DIR}" TERM; then tl "ende" "client_stop_completed" ""; else tl "ende" "client_stop_failed" "$(pgrep -af start_longpoll | head -n 2 | tr '\n' ';')"; fi
    fi
    [ -n "${ETH_PID}" ] && kill "${ETH_PID}" 2>/dev/null; [ -n "${ZIG_PID}" ] && kill "${ZIG_PID}" 2>/dev/null
    for p in ${ETH_PID} ${ZIG_PID}; do wait "${p}" 2>/dev/null; done   # nur die Mitschnitte, nie den Client
    ETH_PID=""; ZIG_PID=""
    echo "Zustand danach: Long-Poll-Prozesse: $(pgrep -af start_longpoll | wc -l), ESTABLISHED :${API_PORT}: $(e7_count_established_8444)"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

neue_abfrage_plus() {  # sekunden -> wartet auf die naechste Antwort (neue Abfrage beginnt) und dann sekunden
    local t; t=$(e7_warte_auf_antwort "${JSONL}" 75) || { echo "FEHLER: 75 s keine Antwort im Client-Log."; return 1; }
    tl "$2" "abfrage_beginn_erkannt" "antwort_erkannt=${t}"
    sleep "$1"
}
ereignis() {  # phase aktion text
    local t
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[$1] JETZT $3, dann sofort ENTER: "
    t="$(e7_now)"; lb "${TRIAL}" "$2" "${t}"; tl "$1" "$2" "" "${t}"
    [ "$2" = "motion" ] && T_BEWEGUNG="${t}"
}
ereignis_zur_zeit() {  # phase aktion text ziel_epoch
    local rest
    rest=$(python3 -c "import sys,time; print(max(0.0, float(sys.argv[1]) - time.time()))" "$4")
    printf "   %s in %.0f s ...\n" "$3" "${rest}"
    python3 -c "import sys,time; time.sleep(max(0.0, float(sys.argv[1]) - time.time() - 3))" "$4"
    printf '\a   ... 3\n'; sleep 1; printf '   ... 2\n'; sleep 1; printf '   ... 1\n'; sleep 1
    ereignis "$1" "$2" "$3"
}

# ---- Vorpruefung -------------------------------------------------------------------------
e7_require tshark; e7_require python3; e7_require ss; e7_require setsid; e7_require timeout; e7_require ps
[ -e "${RUN_DIR}" ] && { echo "FEHLER: ${RUN_DIR} existiert bereits. Nichts wird ueberschrieben."; exit 1; }
[ "$(pgrep -fc start_longpoll)" -eq 0 ] || { echo "FEHLER: Es laeuft schon ein Long-Poll-Client (pgrep -af start_longpoll). Erst beenden."; exit 1; }
[ "$(e7_count_established_8444)" -eq 0 ] || { echo "FEHLER: ESTABLISHED :${API_PORT}-Verbindung vorhanden. Erst beenden."; exit 1; }
if [ "${MODUS}" = "--probe" ]; then
    [ -e "${NRF_EXTCAP}" ] || { echo "FEHLER: nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"; exit 1; }
    [ -f "${NRF_SCRIPT}" ] || { echo "FEHLER: Sniffer-Script fehlt: ${NRF_SCRIPT}"; exit 1; }
    [ -d "${HALT_BASE}/A3-HALT-TROCKEN" ] || { echo "FEHLER: zuerst den Trockenlauf (--trocken) ausfuehren und pruefen."; exit 1; }
fi
mkdir -p "${RUN_DIR}"; e7_timeline_init "${RUN_DIR}"
echo "Halt-${MODUS#--} ${ID} run${RUN_PAD}; Ordner ${RUN_DIR}"
echo "   Zeit (Pi): $(date -u +%Y-%m-%dT%H:%M:%SZ)   NTP: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || echo unbekannt)"
read -rp "Installierte Controller-Firmware laut App (z. B. 10.36.6123-5928): " FIRMWARE
tl "vorlauf" "pruefung" "firmware=${FIRMWARE} client_sha256=$(sha256sum "${LONGPOLL_START_SCRIPT}" | cut -c1-16) api=$(grep -m1 -o 'api-version: [0-9.]*' "${LONGPOLL_START_SCRIPT}")"
read -rp "Weiter? [j/N] " a; [ "${a}" = "j" ] || exit 1

# ---- Start -------------------------------------------------------------------------------
tshark -i "${ETH_IFACE}" -a duration:"${SAFETY_CAP_S}" -w "${ETH_OUT}" >/dev/null 2>&1 &
ETH_PID=$!
if [ "${MODUS}" = "--probe" ]; then
    timeout "${SAFETY_CAP_S}" python3 "${NRF_SCRIPT}" --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
        --fifo "${ZIG_OUT}" --capture >/dev/null 2>&1 &
    ZIG_PID=$!
fi
T0="$(e7_now)"; lb 0 "capture_start" "${T0}"; tl "vorlauf" "capture_start" "" "${T0}"
sleep 2
kill -0 "${ETH_PID}" 2>/dev/null || { echo "FEHLER: eth0-Mitschnitt sofort beendet."; exit 1; }
[ -z "${ZIG_PID}" ] || kill -0 "${ZIG_PID}" 2>/dev/null || { echo "FEHLER: Zigbee-Mitschnitt sofort beendet."; exit 1; }
tl "vorlauf" "client_start_requested" ""
e7_client_start "${RUN_DIR}" "longpoll_events.jsonl" "longpoll_prozess.log" >/dev/null || { echo "FEHLER: Client nicht gestartet."; exit 1; }
CLIENT_GESTARTET=1
sleep 5
SUB="$(e7_subscribe_epoch "${PLOG}")"; [ -n "${SUB}" ] || { echo "FEHLER: keine Subscription ID."; exit 1; }
PGID="$(e7_client_pgid "${RUN_DIR}")"; [ -n "${PGID}" ] || { echo "FEHLER: Prozessgruppe nicht bestimmbar."; exit 1; }
tl "vorlauf" "client_start_ready" "pgid=${PGID} subscribe_epoch=${SUB} prozesse=$(e7_gruppe "${PGID}" | awk '{print $4}' | tr '\n' ',')"
snap "nach_client_start"
e7_monitor_start "${RUN_DIR}" "${PGID}"
echo "OK: Mitschnitt, Client (Gruppe ${PGID}) und Monitor laufen."
e7_countdown "${VORLAUF_S}" "Vorlauf, NICHTS tun"

# ---- Kontrolle (nur Probelauf) -----------------------------------------------------------
if [ "${MODUS}" = "--probe" ]; then
    echo; echo "──── Kontrollereignisse (jeweils 10 s nach Beginn einer neuen Abfrage) ────"
    neue_abfrage_plus 7 "kontrolle" && ereignis_zur_zeit "kontrolle" "motion" "durchs Sichtfeld des BEWEGUNGSMELDERS gehen" "$(python3 -c 'import time; print(time.time()+3)')"
    neue_abfrage_plus 7 "kontrolle" && ereignis_zur_zeit "kontrolle" "window_open" "Fenster vollstaendig OEFFNEN" "$(python3 -c 'import time; print(time.time()+3)')"
    e7_countdown "${HOLD_S}" "Fenster offen lassen"
    neue_abfrage_plus 7 "kontrolle" && ereignis_zur_zeit "kontrolle" "window_close" "Fenster SCHLIESSEN" "$(python3 -c 'import time; print(time.time()+3)')"
    REST=$(python3 -c "import sys,time; print(max(0, int(float(sys.argv[1]) + ${BEWEGUNG_SPERRE_S} - time.time())))" "${T_BEWEGUNG:-0}")
    e7_countdown "$(( REST > 40 ? REST : 40 ))" "Warten (Sperre Bewegungsmelder, Rueckstellung), NICHTS tun"
fi

# ---- Halt --------------------------------------------------------------------------------
echo; echo "──── Halt: SIGSTOP ${HALT_NACH_ABFRAGE_S} s nach Beginn einer neuen Abfrage ────"
neue_abfrage_plus "${HALT_NACH_ABFRAGE_S}" "halt" || exit 1
[ "$(e7_count_established_8444)" -ge 1 ] || tl "halt" "warnung" "keine ESTABLISHED :${API_PORT} vor dem Halt"
snap "vor_halt"
if e7_client_halt "${PGID}"; then
    T_HALT="$(e7_now)"; HALTED=1
    tl "halt" "client_halt" "pgid=${PGID} alle_T=ja $(e7_gruppe "${PGID}" | awk '{print $3}' | tr '\n' ',')" "${T_HALT}"
    snap "nach_halt"
    echo "OK: alle Prozesse der Gruppe gestoppt (Zustand T)."
else
    tl "halt" "client_halt_fehlgeschlagen" "$(e7_gruppe "${PGID}" | awk '{print $3}' | tr '\n' ',')"
    echo "FEHLER: Halt nicht bestaetigt (nicht alle Prozesse T). Abbruch."; exit 1
fi
if [ "${MODUS}" = "--probe" ]; then
    ereignis_zur_zeit "halt" "motion" "durchs Sichtfeld des BEWEGUNGSMELDERS gehen (E1)" "$(python3 -c "print(${T_HALT} + ${E1_S})")"
    ereignis_zur_zeit "halt" "shock" "am Fenster KLOPFEN (E2)" "$(python3 -c "print(${T_HALT} + ${E2_S})")"
fi
python3 -c "import time; time.sleep(max(0.0, ${T_HALT} + ${HALT_S} - time.time()))"
snap "vor_fortsetzung"
if e7_client_weiter "${PGID}"; then
    T_WEITER="$(e7_now)"; HALTED=0
    tl "fortsetzung" "client_continue" "pgid=${PGID} keiner_T=ja halt_dauer_s=$(python3 -c "print(round(${T_WEITER}-${T_HALT},2))")" "${T_WEITER}"
    snap "nach_fortsetzung"
    echo "OK: Client fortgesetzt (kein Prozess mehr im Zustand T)."
else
    tl "fortsetzung" "client_continue_fehlgeschlagen" "$(e7_gruppe "${PGID}" | awk '{print $3}' | tr '\n' ',')"
    echo "FEHLER: Fortsetzung nicht bestaetigt. Abbruch (cleanup setzt fort und beendet)."; exit 1
fi

# ---- Gesundheit --------------------------------------------------------------------------
echo; echo "──── Gesundheitspruefung nach der Fortsetzung ────"
OK=1
for i in 1 2; do e7_warte_auf_antwort "${JSONL}" 75 >/dev/null || { OK=0; tl "gesundheit" "keine_antwort" "nr=${i}"; }; done
e7_client_alive "${RUN_DIR}" || { OK=0; tl "gesundheit" "client_exit_unbeabsichtigt" "$(tail -n 1 "${PLOG}" | cut -c1-80)"; }
[ -z "$(e7_first_error_epoch "${JSONL}")" ] || { OK=0; tl "gesundheit" "fehlerantwort_-32001" "$(e7_first_error_epoch "${JSONL}")"; }
tl "gesundheit" "pruefung" "ok=${OK}"
if [ "${MODUS}" = "--probe" ]; then
    neue_abfrage_plus 7 "gesundheit" && ereignis_zur_zeit "gesundheit" "window_open" "Fenster vollstaendig OEFFNEN" "$(python3 -c 'import time; print(time.time()+3)')"
    e7_countdown "${HOLD_S}" "Fenster offen lassen"
    neue_abfrage_plus 7 "gesundheit" && ereignis_zur_zeit "gesundheit" "window_close" "Fenster SCHLIESSEN" "$(python3 -c 'import time; print(time.time()+3)')"
fi
e7_countdown "${NACHLAUF_S}" "Nachlauf, NICHTS tun"
T_END="$(e7_now)"; lb 0 "capture_end" "${T_END}"; tl "ende" "capture_end" "" "${T_END}"

# ---- Kurzpruefung (Details liefert scripts/ff2s_haltprobe.py) ------------------------------
trap - EXIT; cleanup
python3 - "${RUN_DIR}" "${T_HALT}" "${T_WEITER}" "${OK}" <<'PY' | tee "${RUN_DIR}/kurzpruefung.txt"
import sys
d, th, tw, ok = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4] == "1"
ps = [l.split() for l in open(f"{d}/monitor.log", encoding="utf-8", errors="replace") if " PS " in l]
ss = [l.split() for l in open(f"{d}/monitor.log", encoding="utf-8", errors="replace") if " SS " in l]
im_halt = [z for z in ps if th + 0.5 < float(z[0]) < tw - 0.5]
nicht_t = [z for z in im_halt if not z[4].startswith("T")]
zustaende = sorted({z[2] for z in ss if th < float(z[0]) < tw + 5})
print(f"Halt {tw - th:.1f} s; Monitorzeilen im Halt {len(im_halt)}, davon nicht im Zustand T: {len(nicht_t)}")
print(f"Verbindungszustaende :8444 zwischen Halt und Fortsetzung + 5 s: {', '.join(zustaende) or 'keine'}")
print("Hinweis: CLOSE-WAIT im Halt = die Zentrale hat die Verbindung beendet (FIN); nur ESTAB bis zur Fortsetzung = der Client beendet sie danach.")
print(f"Gesundheit nach Fortsetzung (2 Antworten, Client lebt, kein -32001): {'OK' if ok else 'NICHT OK'}")
print("TROCKENLAUF/PROBE TECHNISCH " + ("BESTANDEN" if ok and im_halt and not nicht_t else "NICHT BESTANDEN"))
PY
echo "Dateien in ${RUN_DIR}:"; ls -la "${RUN_DIR}"
