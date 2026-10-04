#!/usr/bin/env bash
# =====================================================================
# Problem B, Live (Raspberry Pi): Sniffer -> FIFO -> tshark -> live_pi.py
#
# Aufruf (im Ordner 02_BL_events):
#     bash problem_b/live_start.sh <DAUER_S> [NAME]
#     bash problem_b/live_start.sh 180 smoke          # Smoke-Test, 3 min
#     bash problem_b/live_start.sh 2400 close_normal  # CLOSE-Test, 40 min
#     bash problem_b/live_start.sh 900 close_stress   # Stresslauf, 15 min
#     DAUER_S = 0: laeuft bis Strg+C
#
# Sniffer, Schnittstelle und Kanal wie in capture_event_final.sh. Der Lauf
# schreibt nur nach live_logs/<Zeit>_<NAME>/; an der Erkennung aendert das
# Skript nichts (die steht in live_tracker.py und ist eingefroren).
#
# VOLLSTAENDIGER MITSCHNITT (Standard, damit ein Lauf nachspielbar bleibt):
#     zigbee.pcap            die rohe Zigbee-Aufnahme. Der Sniffer schreibt
#                            einen pcap-Strom in den FIFO; tee legt denselben
#                            Bytestrom in die Datei und reicht ihn an tshark
#                            weiter. tee puffert nicht: es schreibt jeden
#                            gelesenen Abschnitt sofort in beide Ziele
#     eth0.pcapng            eth0, mit tshark wie in den Aufnahmeskripten
#     longpoll_events.jsonl  Long-Poll-Client als REINE REFERENZ (nie Merkmal,
#                            nie Eingang des Trackers), start_longpoll.sh
#     Abschalten: MITSCHNITT=0 bzw. LONGPOLL=0 vor den Aufruf setzen.
# Nach dem Lauf prueft live_nachpruefung.py, ob die gespeicherte Aufnahme
# dieselben Kandidaten und Entscheidungen ergibt wie der Live-Lauf.
#
# Fehlerklassen in den Meldungen:
#   [A] Hardware/Sniffer   [B] tshark/Feldformat   [C] Parser
#   [D] Streaming/Puffer   [E] Modell/Pipeline/Umgebung
# =====================================================================
set -u

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"   # 02_BL_events
cd "${SCRIPT_DIR}" || exit 1

NRF_EXTCAP="${NRF_EXTCAP:-/dev/ttyACM0}"
NRF_CHANNEL="${NRF_CHANNEL:-11}"
NRF_SCRIPT="${SCRIPT_DIR}/sniffer_file/nrf802154_sniffer.py"
ETH_IFACE="${ETH_IFACE:-eth0}"
PYTHON="${PYTHON:-python3}"                  # fuer live_pi.py (numpy, pandas, matplotlib)
PYTHON_SNIFFER="${PYTHON_SNIFFER:-python3}"  # fuer den Sniffer (pyserial)
MITSCHNITT="${MITSCHNITT:-1}"                # Zigbee-pcap und eth0 speichern
LONGPOLL="${LONGPOLL:-1}"                    # Long-Poll-Client als Referenz starten
LONGPOLL_START_SCRIPT="${LONGPOLL_START_SCRIPT:-${SCRIPT_DIR}/start_longpoll.sh}"
LONGPOLL_PORT=8444
LONGPOLL_ANLAUF_S=3   # wie LONGPOLL_STARTUP_GRACE in capture_event_final.sh
NACHLAUF_S=10         # so lange darf tshark nach dem Ende des Sniffers noch laufen

FELDER=(frame.time_epoch frame.len wpan.frame_type wpan.cmd wpan.seq_no
        wpan.pending wpan.src16 wpan.dst16 zbee.sec.counter)

[ $# -ge 1 ] || { echo "Aufruf: $0 <DAUER_S> [NAME]"; exit 1; }
DAUER="$1"
NAME="${2:-lauf}"
case "${DAUER}" in ''|*[!0-9]*) echo "DAUER_S muss eine ganze Zahl sein"; exit 1 ;; esac

LOG_DIR="${SCRIPT_DIR}/live_logs/$(date +%Y%m%d_%H%M%S)_${NAME}"
FIFO="/tmp/zb_live_$$.fifo"
ZIG_PCAP="${LOG_DIR}/zigbee.pcap"
ETH_PCAP="${LOG_DIR}/eth0.pcapng"
LONGPOLL_JSONL="${LOG_DIR}/longpoll_events.jsonl"
SNIFFER_PID=""
WAECHTER_PID=""
ETH_PID=""
LONGPOLL_PID=""

aufraeumen() {
    [ -n "${WAECHTER_PID}" ] && kill "${WAECHTER_PID}" 2>/dev/null
    [ -n "${SNIFFER_PID}" ] && kill "${SNIFFER_PID}" 2>/dev/null
    [ -n "${ETH_PID}" ] && kill "${ETH_PID}" 2>/dev/null
    if [ -n "${LONGPOLL_PID}" ]; then
        # eigene Sitzung (setsid): die ganze Gruppe beenden, wie im Aufnahmeskript
        kill -TERM -- "-${LONGPOLL_PID}" 2>/dev/null || kill "${LONGPOLL_PID}" 2>/dev/null
    fi
    rm -f "${FIFO}"
}
trap aufraeumen EXIT
trap 'echo; echo "[ende] Strg+C: beende Sniffer und tshark ..."' INT

# ---- Vorpruefungen ----------------------------------------------------
echo "== Vorpruefung =="
[ -e "${NRF_EXTCAP}" ] || { echo "[A] nRF-Sniffer nicht gefunden: ${NRF_EXTCAP} (Stick eingesteckt? ls /dev/ttyACM*)"; exit 1; }
[ -f "${NRF_SCRIPT}" ] || { echo "[A] Sniffer-Skript fehlt: ${NRF_SCRIPT}"; exit 1; }
"${PYTHON_SNIFFER}" -c "import serial" 2>/dev/null \
    || { echo "[A] pyserial fehlt fuer ${PYTHON_SNIFFER} (sudo apt install python3-serial)"; exit 1; }
command -v tshark >/dev/null || { echo "[B] tshark nicht installiert (sudo apt install tshark)"; exit 1; }
BEKANNT="$(tshark -G fields 2>/dev/null | awk -F'\t' '$1=="F"{print $3}')"
for FELD in "${FELDER[@]}"; do
    echo "${BEKANNT}" | grep -Fxq "${FELD}" \
        || { echo "[B] tshark ($(tshark -v | head -1)) kennt das Feld ${FELD} nicht"; exit 1; }
done
if [ "${MITSCHNITT}" = "1" ]; then
    ip link show "${ETH_IFACE}" >/dev/null 2>&1 \
        || { echo "[A] Schnittstelle ${ETH_IFACE} nicht vorhanden (ETH_IFACE=... setzen oder MITSCHNITT=0)"; exit 1; }
fi
if [ "${LONGPOLL}" = "1" ]; then
    [ -f "${LONGPOLL_START_SCRIPT}" ] \
        || { echo "[E] Long-Poll-Startskript fehlt: ${LONGPOLL_START_SCRIPT} (oder LONGPOLL=0)"; exit 1; }
    # Ein schon laufender Client waere eine zweite, unklare Referenzquelle.
    # (dieselbe Abfrage wie count_established_8444 in capture_event_final.sh)
    if command -v ss >/dev/null; then
        LAUFEND=$(ss -tn state established 2>/dev/null \
            | grep -cE "(:${LONGPOLL_PORT}[[:space:]]|:${LONGPOLL_PORT}$)" || true)
        LAUFEND="${LAUFEND//[[:space:]]/}"
        [ "${LAUFEND:-0}" -eq 0 ] \
            || { echo "[E] Es laeuft bereits eine Verbindung auf :${LONGPOLL_PORT}. Den anderen Long-Poll-Client erst beenden."; exit 1; }
    fi
fi
echo "   Sniffer ${NRF_EXTCAP}, Kanal ${NRF_CHANNEL}; $(tshark -v | head -1)"
echo "   Mitschnitt: $([ "${MITSCHNITT}" = "1" ] && echo "zigbee.pcap + eth0.pcapng (${ETH_IFACE})" || echo aus); Long-Poll-Referenz: $([ "${LONGPOLL}" = "1" ] && echo an || echo aus)"

if [ "${OHNE_SELBSTTEST:-0}" != "1" ]; then
    "${PYTHON}" problem_b/live_pi.py --selbsttest --mit-tshark \
        || { echo "[E] Selbsttest fehlgeschlagen - kein Live-Lauf."; exit 2; }
fi

# ---- Lauf --------------------------------------------------------------
mkdir -p "${LOG_DIR}"
rm -f "${FIFO}"
mkfifo "${FIFO}" || { echo "[D] FIFO ${FIFO} laesst sich nicht anlegen"; exit 1; }

echo "== Start: ${DAUER} s (0 = bis Strg+C), Logs in ${LOG_DIR} =="

if [ "${LONGPOLL}" = "1" ]; then
    setsid bash "${LONGPOLL_START_SCRIPT}" "${LONGPOLL_JSONL}" \
        > "${LOG_DIR}/longpoll_process.log" 2>&1 &
    LONGPOLL_PID=$!
    sleep "${LONGPOLL_ANLAUF_S}"
    if ! kill -0 "${LONGPOLL_PID}" 2>/dev/null; then
        echo "[E] Der Long-Poll-Client ist sofort beendet (longpoll_process.log):"
        tail -5 "${LOG_DIR}/longpoll_process.log"
        LONGPOLL_PID=""
        exit 1
    fi
    echo "   Long-Poll-Referenz laeuft (PID ${LONGPOLL_PID})"
fi

if [ "${MITSCHNITT}" = "1" ]; then
    if [ "${DAUER}" -gt 0 ]; then
        tshark -i "${ETH_IFACE}" -a duration:"${DAUER}" -w "${ETH_PCAP}" \
            > "${LOG_DIR}/eth0_capture.log" 2>&1 &
    else
        tshark -i "${ETH_IFACE}" -w "${ETH_PCAP}" > "${LOG_DIR}/eth0_capture.log" 2>&1 &
    fi
    ETH_PID=$!
    sleep 2
    kill -0 "${ETH_PID}" 2>/dev/null \
        || { echo "[A] Der eth0-Mitschnitt ist sofort beendet (eth0_capture.log):"; tail -3 "${LOG_DIR}/eth0_capture.log"; exit 1; }
fi

timeout "${DAUER}" "${PYTHON_SNIFFER}" "${NRF_SCRIPT}" \
    --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
    --fifo "${FIFO}" --capture > "${LOG_DIR}/sniffer.log" 2>&1 &
SNIFFER_PID=$!

# Waechter: endet der Sniffer (Dauer abgelaufen oder Fehler), bekommt tshark
# noch NACHLAUF_S Sekunden und wird dann beendet. So bleibt der Lauf nicht
# haengen, wenn tshark das Ende des Stroms nicht bemerkt. (Trifft auch den
# eth0-Mitschnitt; der ist zu diesem Zeitpunkt ohnehin fertig.)
(
    while kill -0 "${SNIFFER_PID}" 2>/dev/null; do sleep 1; done
    sleep "${NACHLAUF_S}"
    pkill -TERM -P $$ -x tshark 2>/dev/null
) &
WAECHTER_PID=$!

TSHARK_FELDER=(-T fields -E separator=, -E quote=d -E occurrence=a -E "aggregator=|")
for FELD in "${FELDER[@]}"; do TSHARK_FELDER+=(-e "${FELD}"); done

if [ "${MITSCHNITT}" = "1" ]; then
    # FIFO -> tee (Datei + Weitergabe) -> tshark liest den pcap-Strom von der Standardeingabe
    tee "${ZIG_PCAP}" < "${FIFO}" \
        | tshark -l -n -i - "${TSHARK_FELDER[@]}" 2> "${LOG_DIR}/tshark.log" \
        | "${PYTHON}" problem_b/live_pi.py --log-dir "${LOG_DIR}"
    CODE_TRACKER=${PIPESTATUS[2]}
else
    tshark -l -n -i "${FIFO}" "${TSHARK_FELDER[@]}" 2> "${LOG_DIR}/tshark.log" \
        | "${PYTHON}" problem_b/live_pi.py --log-dir "${LOG_DIR}"
    CODE_TRACKER=${PIPESTATUS[1]}
fi

# ---- Nachlese ----------------------------------------------------------
echo
echo "== Ende (Exit-Code Tracker: ${CODE_TRACKER}) =="
aufraeumen
SNIFFER_PID=""; ETH_PID=""; LONGPOLL_PID=""; WAECHTER_PID=""
sleep 1   # eth0-Mitschnitt und Long-Poll schliessen ihre Dateien
if grep -qiE "permission denied|couldn't run|dumpcap" "${LOG_DIR}/tshark.log" 2>/dev/null; then
    echo "[B] tshark meldet ein Problem beim Mitschneiden (tshark.log):"
    grep -iE "permission denied|couldn't run|dumpcap" "${LOG_DIR}/tshark.log" | head -3
    echo "    Abhilfe: sudo usermod -aG wireshark \$USER, dann neu anmelden."
fi
if grep -qiE "error|exception|traceback|cannot" "${LOG_DIR}/sniffer.log" 2>/dev/null; then
    echo "[A] Der Sniffer meldet einen Fehler (sniffer.log):"
    grep -iE "error|exception|cannot" "${LOG_DIR}/sniffer.log" | head -3
fi
if [ "${MITSCHNITT}" = "1" ] && [ "${OHNE_NACHPRUEFUNG:-0}" != "1" ]; then
    echo
    "${PYTHON}" problem_b/live_nachpruefung.py --log-dir "${LOG_DIR}" \
        || echo "[D] Die Nachpruefung meldet eine Abweichung - siehe nachpruefung.json"
fi
echo
echo "Logs: ${LOG_DIR}"
echo "Zurueckschicken: den ganzen Ordner (siehe docs/problem_b_live_pi_anleitung.md)."
exit "${CODE_TRACKER}"
