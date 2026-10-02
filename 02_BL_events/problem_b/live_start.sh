#!/usr/bin/env bash
# =====================================================================
# Problem B, Live (Raspberry Pi): Sniffer -> FIFO -> tshark -> live_pi.py
#
# Aufruf (im Ordner 02_BL_events):
#     bash problem_b/live_start.sh <DAUER_S> [NAME]
#     bash problem_b/live_start.sh 60 smoke        # Smoke-Test, 60 s
#     bash problem_b/live_start.sh 1500 funktion   # Funktionstest, 25 min
#     DAUER_S = 0: laeuft bis Strg+C
#
# Sniffer, Schnittstelle und Kanal wie in capture_event_final.sh. Der Lauf
# schreibt nur nach live_logs/<Zeit>_<NAME>/; an der Erkennung aendert das
# Skript nichts (die steht in live_tracker.py und ist eingefroren).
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
PYTHON="${PYTHON:-python3}"                  # fuer live_pi.py (numpy, pandas, matplotlib)
PYTHON_SNIFFER="${PYTHON_SNIFFER:-python3}"  # fuer den Sniffer (pyserial)
NACHLAUF_S=10   # so lange darf tshark nach dem Ende des Sniffers noch laufen

FELDER=(frame.time_epoch frame.len wpan.frame_type wpan.cmd wpan.seq_no
        wpan.pending wpan.src16 wpan.dst16 zbee.sec.counter)

[ $# -ge 1 ] || { echo "Aufruf: $0 <DAUER_S> [NAME]"; exit 1; }
DAUER="$1"
NAME="${2:-lauf}"
case "${DAUER}" in ''|*[!0-9]*) echo "DAUER_S muss eine ganze Zahl sein"; exit 1 ;; esac

LOG_DIR="${SCRIPT_DIR}/live_logs/$(date +%Y%m%d_%H%M%S)_${NAME}"
FIFO="/tmp/zb_live_$$.fifo"
SNIFFER_PID=""
WAECHTER_PID=""

aufraeumen() {
    [ -n "${WAECHTER_PID}" ] && kill "${WAECHTER_PID}" 2>/dev/null
    [ -n "${SNIFFER_PID}" ] && kill "${SNIFFER_PID}" 2>/dev/null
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
echo "   Sniffer ${NRF_EXTCAP}, Kanal ${NRF_CHANNEL}; $(tshark -v | head -1)"

if [ "${OHNE_SELBSTTEST:-0}" != "1" ]; then
    "${PYTHON}" problem_b/live_pi.py --selbsttest --mit-tshark \
        || { echo "[E] Selbsttest fehlgeschlagen - kein Live-Lauf."; exit 2; }
fi

# ---- Lauf --------------------------------------------------------------
mkdir -p "${LOG_DIR}"
rm -f "${FIFO}"
mkfifo "${FIFO}" || { echo "[D] FIFO ${FIFO} laesst sich nicht anlegen"; exit 1; }

echo "== Start: ${DAUER} s (0 = bis Strg+C), Logs in ${LOG_DIR} =="
timeout "${DAUER}" "${PYTHON_SNIFFER}" "${NRF_SCRIPT}" \
    --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
    --fifo "${FIFO}" --capture > "${LOG_DIR}/sniffer.log" 2>&1 &
SNIFFER_PID=$!

# Waechter: endet der Sniffer (Dauer abgelaufen oder Fehler), bekommt tshark
# noch NACHLAUF_S Sekunden und wird dann beendet. So bleibt der Lauf nicht
# haengen, wenn tshark das Ende des FIFO nicht bemerkt.
(
    while kill -0 "${SNIFFER_PID}" 2>/dev/null; do sleep 1; done
    sleep "${NACHLAUF_S}"
    pkill -TERM -P $$ -x tshark 2>/dev/null
) &
WAECHTER_PID=$!

TSHARK_ARGS=(-l -n -i "${FIFO}" -T fields -E separator=, -E quote=d
             -E occurrence=a -E "aggregator=|")
for FELD in "${FELDER[@]}"; do TSHARK_ARGS+=(-e "${FELD}"); done

tshark "${TSHARK_ARGS[@]}" 2> "${LOG_DIR}/tshark.log" \
    | "${PYTHON}" problem_b/live_pi.py --log-dir "${LOG_DIR}"
CODE_TRACKER=${PIPESTATUS[1]}

# ---- Nachlese ----------------------------------------------------------
echo
echo "== Ende (Exit-Code Tracker: ${CODE_TRACKER}) =="
if grep -qiE "permission denied|couldn't run|dumpcap" "${LOG_DIR}/tshark.log" 2>/dev/null; then
    echo "[B] tshark meldet ein Problem beim Mitschneiden (tshark.log):"
    grep -iE "permission denied|couldn't run|dumpcap" "${LOG_DIR}/tshark.log" | head -3
    echo "    Abhilfe: sudo usermod -aG wireshark \$USER, dann neu anmelden."
fi
if grep -qiE "error|exception|traceback|cannot" "${LOG_DIR}/sniffer.log" 2>/dev/null; then
    echo "[A] Der Sniffer meldet einen Fehler (sniffer.log):"
    grep -iE "error|exception|cannot" "${LOG_DIR}/sniffer.log" | head -3
fi
echo "Logs: ${LOG_DIR}"
echo "Zurueckschicken: den ganzen Ordner (siehe docs/problem_b_live_pi_anleitung.md)."
exit "${CODE_TRACKER}"
