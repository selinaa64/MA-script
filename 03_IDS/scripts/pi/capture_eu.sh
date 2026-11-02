#!/usr/bin/env bash
# EU (Cloud-/Uplink-Trennung), Konfiguration B, Bedingung E-U-B. Aufnahme eines EU-Laufs auf dem Pi.
#
#   Vorher (mindestens 5 min vor der Aufnahme, damit einige Zyklen protokolliert sind):
#     bash 03_IDS/scripts/pi/e7_start_client.sh <RUN> E-U-B
#   Aufnahme:
#     bash 03_IDS/scripts/pi/capture_eu.sh <RUN> [ID]      (ID = E-U-B)
#   (AUFNAHMEPLAN_E1_E7.md, Abschnitt 1b; vorbereitet 01.11.2026)
#
# Was die Trennung ist: Der Pi ist der Router des Controllers (eth0 192.168.4.1/24, Uplink wlan0 mit
# MASQUERADE, Ist-Stand 21.10.2026). Waehrend der Phase "getrennt" verwirft der Pi den weitergeleiteten
# Verkehr zwischen Controller und Cloud in beiden Richtungen (zwei DROP-Regeln an Position 1 der
# FORWARD-Kette: eth0->wlan0 und wlan0->eth0). Nicht beruehrt werden INPUT/OUTPUT des Pi (SSH, NTP,
# DNS des Pi), der lokale Long-Poll-Client auf dem Pi (Pi -> Controller :8444 ueber eth0) und die
# NAT-Tabelle. Am Ende, bei Abbruch (Strg-C) und bei jedem Fehler werden die Regeln wieder entfernt
# (trap). Der Controller selbst bleibt unveraendert; der Client laeuft durch (kein Stopp, kein Neustart).
#
# Ablauf (rund 12 min, Bediener am Fenster, Zeitlinie durch das Skript):
#   Vorlauf 60 s
#   Phase vor_trennung        Fenster oeffnen, >= 60 s halten, schliessen; 90 s Pause
#   Trennung                  DROP-Regeln setzen und mit iptables -C pruefen;
#                             Zeitlinie uplink_block_requested / uplink_block_applied (oder _failed)
#   Phase getrennt            nach 15 s oeffnen, >= 60 s halten, schliessen; 60 s; Erschuetterung
#                             (klopfen, Fenster nicht bewegen); warten, bis die Trennung >= 300 s dauert
#   Wiederherstellung         DROP-Regeln entfernen und pruefen; Zeitlinie uplink_restore_requested /
#                             uplink_restore_applied (oder _failed); 60 s warten
#   Phase nach_wiederherstellung  Fenster oeffnen, >= 60 s halten, schliessen
#   Nachlauf 60 s, Aufnahme beenden
# Dateien und Zeitmarken wie bei E7/E1 (e7_lib.sh); zusaetzlich uplink_regeln.txt (FORWARD-Kette vor,
# waehrend und nach der Trennung). Die Auswertung ist 03_IDS/scripts/run_eu.py.
set -euo pipefail
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/e7_lib.sh"

RUN="${1:?Aufruf: capture_eu.sh <RUN> [ID]}"
ID="${2:-E-U-B}"
HOLD_S="${EU_HOLD_S:-60}"        # Haltezeit offen (>= 60 s: kein Vibrationszustand, keine Poll-Ueberlappung)
GAP_S="${EU_GAP_S:-90}"          # Pause vor der Trennung
VORLAUF_S=60
NACHLAUF_S=60
TRENN_MIN_S="${EU_TRENN_MIN_S:-300}"   # Mindestdauer der Trennung (Plan: etwa 5 min)
CLIENT_MIN_ALTER_S=120           # Client soll vor der Aufnahme einige Zyklen protokolliert haben
SAFETY_CAP_S=$((45 * 60))        # harte Obergrenze der Capture-Dauer
ETH_UP="${EU_IFACE_LAN:-eth0}"   # Controller-Seite
WAN_UP="${EU_IFACE_WAN:-wlan0}"  # Uplink-Seite
REGEL_OUT=(-i "${ETH_UP}" -o "${WAN_UP}" -j DROP)
REGEL_IN=(-i "${WAN_UP}" -o "${ETH_UP}" -j DROP)

e7_require tshark; e7_require python3; e7_require timeout; e7_require ss; e7_require setsid; e7_require sudo; e7_require iptables
[ -e "${NRF_EXTCAP}" ] || { echo "FEHLER: nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"; exit 1; }
[ -f "${NRF_SCRIPT}" ]  || { echo "FEHLER: Sniffer-Script fehlt: ${NRF_SCRIPT}"; exit 1; }
sudo -n true 2>/dev/null || { echo "FEHLER: sudo ohne Passwort fuer iptables noetig (sudo -n true schlaegt fehl)."; exit 1; }

RUN_DIR="$(e7_run_dir "${ID}" "${RUN}")"
RUN_PAD=$(printf "%02d" "${RUN}")
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
PLOG="${RUN_DIR}/longpoll_prozess.log"
JSONL="${RUN_DIR}/longpoll_events.jsonl"
REGELN="${RUN_DIR}/uplink_regeln.txt"
ETH_PID=""; ZIG_PID=""; TRIAL=0; BLOCK_AKTIV=0

regel_gesetzt() { sudo -n iptables -C FORWARD "$@" 2>/dev/null; }
regeln_entfernen() {  # idempotent; entfernt jede Kopie der beiden DROP-Regeln
    local n
    for n in 1 2 3 4; do regel_gesetzt "${REGEL_OUT[@]}" && sudo -n iptables -D FORWARD "${REGEL_OUT[@]}" || break; done
    for n in 1 2 3 4; do regel_gesetzt "${REGEL_IN[@]}" && sudo -n iptables -D FORWARD "${REGEL_IN[@]}" || break; done
    BLOCK_AKTIV=0
}
cleanup() {
    if [ "${BLOCK_AKTIV}" = "1" ]; then
        echo "cleanup: entferne DROP-Regeln (Abbruch oder Fehler)"; regeln_entfernen || true
        [ -d "${RUN_DIR}" ] && e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "cleanup" "uplink_restore_applied" "durch cleanup (Abbruch/Fehler)" || true
    fi
    [ -n "${ETH_PID}" ] && kill "${ETH_PID}" 2>/dev/null || true
    [ -n "${ZIG_PID}" ] && kill "${ZIG_PID}" 2>/dev/null || true
}
trap cleanup INT TERM EXIT

tl() { e7_log_timeline "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }
lb() { e7_log_label "${RUN_DIR}" "${ID}" "${RUN}" "$@"; }
regeln_protokoll() {  # titel
    { echo "## $1  $(date -u +%Y-%m-%dT%H:%M:%SZ)"; sudo -n iptables -S FORWARD; echo; } >> "${REGELN}"
}

# ---- Vorpruefungen --------------------------------------------------------------
[ -d "${RUN_DIR}" ] || { echo "FEHLER: ${RUN_DIR} fehlt; zuerst: bash 03_IDS/scripts/pi/e7_start_client.sh ${RUN} ${ID}"; exit 1; }
if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then echo "FEHLER: Run existiert bereits (${RUN_DIR}). Nichts wird ueberschrieben."; exit 1; fi
e7_client_alive "${RUN_DIR}" || { echo "FEHLER: Client laeuft nicht (client.pid). Letzte Protokollzeilen:"; tail -n 5 "${PLOG}" || true; exit 1; }
grep -q "CLIENT_EXIT" "${PLOG}" && { echo "FEHLER: CLIENT_EXIT im Protokoll: Client hat sich beendet."; exit 1; }
SUB_EPOCH="$(e7_subscribe_epoch "${PLOG}")"
[ -n "${SUB_EPOCH}" ] || { echo "FEHLER: keine 'Subscription ID' in ${PLOG}."; exit 1; }
ALTER_S=$(python3 -c "import sys,time; print(int(time.time()-float(sys.argv[1])))" "${SUB_EPOCH}")
if [ "${ALTER_S}" -ge $((23 * 3600)) ]; then
    echo "FEHLER: Subscription ist $((ALTER_S/3600)) h alt; der Verfall (24 h) wuerde in die Aufnahme fallen. Client neu starten."; exit 1
fi
if [ "${ALTER_S}" -lt "${CLIENT_MIN_ALTER_S}" ]; then
    echo "WARNUNG: Client erst ${ALTER_S} s alt (empfohlen >= ${CLIENT_MIN_ALTER_S} s, damit Zyklen im Log stehen)."
fi
if [ -n "$(e7_first_error_epoch "${JSONL}")" ]; then
    echo "FEHLER: Fehlerantworten im Client-Log: Subscription ungueltig. Client neu starten."; exit 1
fi
if regel_gesetzt "${REGEL_OUT[@]}" || regel_gesetzt "${REGEL_IN[@]}"; then
    echo "FEHLER: DROP-Regel aus einem frueheren Lauf ist noch gesetzt (iptables -S FORWARD). Erst entfernen."; exit 1
fi
sudo -n iptables -S FORWARD | grep -q -- "-i ${ETH_UP} -o ${WAN_UP} -j ACCEPT" || echo "WARNUNG: erwartete Weiterleitungsregel ${ETH_UP}->${WAN_UP} ACCEPT nicht gefunden (Ist-Stand pruefen)."
[ "$(e7_count_established_8444)" -gt 0 ] || echo "WARNUNG: keine ESTABLISHED :${API_PORT}-Verbindung sichtbar (zwischen zwei Zyklen moeglich)."
echo "EU ${ID} run${RUN_PAD}: Trennung ${ETH_UP}<->${WAN_UP} per FORWARD-DROP; Subscription $((ALTER_S/60)) min alt; Zyklen im Log: $(wc -l < "${JSONL}")."
echo "   Zeit (Pi): $(date -u +%Y-%m-%dT%H:%M:%SZ)   NTP: $(timedatectl show -p NTPSynchronized --value 2>/dev/null || echo unbekannt)"
read -rp "Weiter mit der Aufnahme? [j/N] " antwort; [ "${antwort}" = "j" ] || exit 1

# ---- Capture ---------------------------------------------------------------------
echo "Starte eth0 + Zigbee (Obergrenze ${SAFETY_CAP_S} s) ..."
tshark -i "${ETH_IFACE}" -a duration:"${SAFETY_CAP_S}" -w "${ETH_OUT}" >/dev/null 2>&1 &
ETH_PID=$!
timeout "${SAFETY_CAP_S}" python3 "${NRF_SCRIPT}" --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
    --fifo "${ZIG_OUT}" --capture >/dev/null 2>&1 &
ZIG_PID=$!
T_START="$(e7_now)"
lb 0 "capture_start" "${T_START}"
tl "setup" "capture_start" "subscribe_epoch=${SUB_EPOCH} trennung=FORWARD-DROP ${ETH_UP}<->${WAN_UP}" "${T_START}"
regeln_protokoll "vor der Trennung"
sleep 2
kill -0 "${ETH_PID}" 2>/dev/null || { echo "FEHLER: eth0-Capture sofort beendet."; exit 1; }
kill -0 "${ZIG_PID}" 2>/dev/null || { echo "FEHLER: Zigbee-Capture sofort beendet."; exit 1; }
echo "OK: beide Captures laufen."
e7_countdown "${VORLAUF_S}" "Vorlauf, NICHTS tun"

# ---- Ereignisbausteine -----------------------------------------------------------
fenster() {  # phase
    local phase="$1" t_open t_close
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[${phase}] Fenster JETZT vollstaendig OEFFNEN und direkt danach ENTER: "
    t_open="$(e7_now)"; lb "${TRIAL}" "window_open" "${t_open}"; tl "${phase}" "window_open" "" "${t_open}"
    e7_countdown "${HOLD_S}" "Fenster offen lassen"
    printf '\a'; read -rp "[${phase}] Fenster JETZT SCHLIESSEN und direkt danach ENTER: "
    t_close="$(e7_now)"; lb "${TRIAL}" "window_close" "${t_close}"; tl "${phase}" "window_close" "" "${t_close}"
}
erschuetterung() {  # phase
    local phase="$1" t
    TRIAL=$((TRIAL + 1))
    printf '\a'; read -rp "[${phase}] JETZT am Fensterrahmen KLOPFEN (Erschuetterung; Fenster NICHT bewegen), dann ENTER: "
    t="$(e7_now)"; lb "${TRIAL}" "shock" "${t}"; tl "${phase}" "shock" "" "${t}"
}
client_check() {  # phase
    if e7_client_alive "${RUN_DIR}" && ! grep -q "CLIENT_EXIT" "${PLOG}"; then
        tl "$1" "client_check" "alive=ja zyklen=$(wc -l < "${JSONL}")"
    else
        tl "$1" "client_check" "alive=NEIN zyklen=$(wc -l < "${JSONL}")"
        echo "WARNUNG: Client laeuft nicht mehr (Phase $1). Lauf als EU nicht auswertbar (Readiness 6)."
    fi
}

# ---- Phase vor_trennung ----------------------------------------------------------
echo; echo "──── Phase vor_trennung (Uplink verbunden, Client laeuft) ────"
tl "vor_trennung" "phase_start"
fenster "vor_trennung"
e7_countdown "${GAP_S}" "Trennung in"

# ---- Trennung --------------------------------------------------------------------
echo; echo "──── Trennung des Uplinks (FORWARD-DROP ${ETH_UP}<->${WAN_UP}) ────"
client_check "vor_trennung"
tl "trennung" "uplink_block_requested" "iptables -I FORWARD 1 ${REGEL_OUT[*]}; iptables -I FORWARD 1 ${REGEL_IN[*]}"
T_BLOCK=""
if sudo -n iptables -I FORWARD 1 "${REGEL_IN[@]}" && sudo -n iptables -I FORWARD 1 "${REGEL_OUT[@]}" \
   && regel_gesetzt "${REGEL_OUT[@]}" && regel_gesetzt "${REGEL_IN[@]}"; then
    BLOCK_AKTIV=1
    T_BLOCK="$(e7_now)"
    tl "trennung" "uplink_block_applied" "FORWARD-DROP ${ETH_UP}->${WAN_UP} und ${WAN_UP}->${ETH_UP} an Position 1 bestaetigt (iptables -C)" "${T_BLOCK}"
    regeln_protokoll "waehrend der Trennung"
    echo "OK: Uplink des Controllers getrennt."
else
    tl "trennung" "uplink_block_failed" "iptables -I/-C fehlgeschlagen: $(sudo -n iptables -S FORWARD | head -n 3 | tr '\n' ';')"
    echo "FEHLER: Trennung nicht bestaetigt. Lauf ist als EU nicht auswertbar."
    regeln_entfernen || true
    read -rp "Aufnahme trotzdem fortsetzen (nur Dokumentation)? [j/N] " a; [ "${a}" = "j" ] || exit 1
    T_BLOCK="$(e7_now)"
fi

# ---- Phase getrennt --------------------------------------------------------------
echo; echo "──── Phase getrennt (Client laeuft lokal weiter; Trennung >= ${TRENN_MIN_S} s) ────"
tl "getrennt" "phase_start"
e7_countdown 15 "Oeffnen in"
fenster "getrennt"
e7_countdown 60 "Erschuetterung in"
erschuetterung "getrennt"
client_check "getrennt"
REST=$(python3 -c "import sys,time; print(max(0, int(float(sys.argv[1]) + float(sys.argv[2]) - time.time())))" "${T_BLOCK}" "${TRENN_MIN_S}")
e7_countdown "${REST}" "Trenndauer auffuellen, NICHTS tun"

# ---- Wiederherstellung -----------------------------------------------------------
echo; echo "──── Wiederherstellung des Uplinks ────"
tl "wiederherstellung" "uplink_restore_requested" "iptables -D FORWARD (beide DROP-Regeln)"
regeln_entfernen || true
if ! regel_gesetzt "${REGEL_OUT[@]}" && ! regel_gesetzt "${REGEL_IN[@]}"; then
    T_RESTORE="$(e7_now)"
    tl "wiederherstellung" "uplink_restore_applied" "beide DROP-Regeln entfernt (iptables -C negativ)" "${T_RESTORE}"
    regeln_protokoll "nach der Wiederherstellung"
    WIEDER_OK=1
    echo "OK: Uplink wiederhergestellt."
else
    tl "wiederherstellung" "uplink_restore_failed" "DROP-Regel noch gesetzt: $(sudo -n iptables -S FORWARD | head -n 3 | tr '\n' ';')"
    WIEDER_OK=0
    echo "FEHLER: DROP-Regel laesst sich nicht entfernen (sudo iptables -S FORWARD pruefen). Phase nach_wiederherstellung entfaellt."
fi

# ---- Phase nach_wiederherstellung ------------------------------------------------
if [ "${WIEDER_OK}" = "1" ]; then
    e7_countdown 60 "Phase nach_wiederherstellung in"
    echo; echo "──── Phase nach_wiederherstellung ────"
    tl "nach_wiederherstellung" "phase_start"
    fenster "nach_wiederherstellung"
else
    tl "nach_wiederherstellung" "phase_entfaellt" "wiederherstellung_unbestaetigt"
fi

# ---- Nachlauf und Ende -----------------------------------------------------------
e7_countdown "${NACHLAUF_S}" "Nachlauf"
client_check "nachlauf"
T_END="$(e7_now)"
lb 0 "capture_end" "${T_END}"
tl "nachlauf" "capture_end" "" "${T_END}"
kill "${ETH_PID}" 2>/dev/null || true; kill "${ZIG_PID}" 2>/dev/null || true
wait "${ETH_PID}" 2>/dev/null || true; wait "${ZIG_PID}" 2>/dev/null || true
ETH_PID=""; ZIG_PID=""
echo "OK: Aufnahme beendet. Der Client laeuft weiter; beenden mit:"
echo "    kill -TERM -- -\$(cat ${RUN_DIR}/client.pid)   # danach: pgrep -af start_longpoll"
echo "Pruefen, dass keine DROP-Regel mehr steht:  sudo iptables -S FORWARD"
echo "Dateien in ${RUN_DIR}:"; ls -la "${RUN_DIR}"
echo "Naechste Schritte (Entwicklungsrechner): Run-Ordner nach 02_BL_events/dataset/events/${ID}/run${RUN_PAD}/ kopieren,"
echo "    python run_pipeline.py --ab 0   (aus 02_BL_events/)      dann   python scripts/run_eu.py --nur-pruefen   (aus 03_IDS/)"
