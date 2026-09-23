#!/usr/bin/env bash
set -euo pipefail

# ============================================================
# capture_event_final_v13.sh
# Version: 2026-08-30-v13
#
# FINAL-Aufnahmeprotokoll:
# - balancierte E-W-Hold-Time-Matrix
# - E-COMBI run01=10 s / run02=40 s
# - 52-B-Eventanker-QC ohne starre 4/6-Event-Sollerwartung bei E-W
# - Trial-5-Open/Close-/Nachlauf-QC
# - Soll- und Ist-Hold-Metadaten
# - Long-Poll bei Config B/D automatisch starten/stoppen
# - Long-Poll schreibt DIREKT in die run-spezifische JSONL im Dataset-Ordner
# - E-W-Inter-Trial-Abstände kontrolliert variieren + protokollieren
# - E-M-Inter-Trial-Abstände über expliziten Gap-Plan steuern + protokollieren
# - E-S-Inter-Trial-Abstände über expliziten Gap-Plan steuern + protokollieren
# - E-COMBI-Gaps explizit steuern + protokollieren
# - separate Temporal-Generalization-Runs (GEN) mit OOD-Hold-/Gap-Plänen
# - GEN-Ausgaben strikt getrennt unter dataset/generalization/
# - Mindest-Post-Roll für Window/Shock/Motion/COMBI hart garantiert
# - Capture-Dauer aus Hold-/Gap-Plan + Post-Roll + Bedienreserve abgeleitet
# - Motion-QC zusätzlich pro Trial (nicht nur als Run-Gesamtsumme)
# - RAW-52B-Gesamterwartung für Shock/Motion nur als WARN-Heuristik
#
#
# Eine Ausführung = genau EIN Event-Run (mehrere Trials).
# eth0 + Zigbee werden gleichzeitig aufgenommen.
# Sperrzeiten/Abstände werden AUS DER ID abgeleitet.
# Fenster-Hold-Zeiten werden für die finalen E-W-Runs aus einem
# festen Versuchsplan gewählt.
# Ausgabe unter dataset/events/, damit neue finale Runs gemeinsam mit bereits gültigen Event-Runs liegen.
#
# Aufruf:
#   ./capture_event_final_v13.sh E-W-B 1
#   ./capture_event_final_v13.sh E-S-B 1
#   ./capture_event_final_v13.sh E-M-B 1
#   ./capture_event_final_v13.sh E-COMBI 1
#   (analog E-W-D/E-S-D/E-M-D, E-W-A/E-S-A/E-M-A, E-W-C/E-S-C/E-M-C)
#
# Ergaenzung 2026-09-15:
# - zweite Ablationsruns E-W-A:2, E-W-C:2, E-M-A:2, E-M-C:2 aufgenommen.
#   Jeder spiegelt einen anderen Referenzrun als der jeweils erste, damit die
#   beiden A- bzw. C-Runs untereinander verschiedene Zeiten haben.
# - E-S-A:2 und E-S-C:2 ergaenzt. Beide teilen den Plan von E-S-B run02 und
#   E-S-D run02, damit fuer die Erschuetterung alle vier Configs bei
#   identischen Zeiten vorliegen.
#
# Zu E-W-C:2 wurde kurzzeitig erwogen, den Plan von E-W-A:2 zu uebernehmen,
# damit A und C bei Fensterereignissen gleiche Zeiten haben. Wieder verworfen:
# ALLE Fenster-Runs verwenden dieselbe Menge an Haltezeiten {5,15,28,40,120},
# nur in anderer Reihenfolge, und die Pausen von 90-150 s liegen ausserhalb
# jedes 35-s-Merkmalsfensters. A und C sind auf Fensterebene also bereits
# vergleichbar. Der Tausch haette nur die zweite Wiederholung des
# C-gegen-D-Vergleichs gekostet.
#
# Stand der Ablationspaare:
#   Fenster:        A-B ueber run01 und run02, C-D ueber run01 und run02
#   Erschuetterung: A-B, C-D, A-C und B-D ueber run02,
#                   A-C zusaetzlich ueber run01 (beide feste 60 s)
#   Bewegung:       A-B ueber run02, C-D ueber run02,
#                   A-C ueber run01 (beide feste 220 s)
# ============================================================

ETH_IFACE="eth0"
NRF_EXTCAP="/dev/ttyACM0"
NRF_CHANNEL=11

CONTROLLER_IP="192.168.4.25"
API_PORT=8444

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NRF_SCRIPT="${SCRIPT_DIR}/sniffer_file/nrf802154_sniffer.py"
OUT_ROOT_STANDARD="${SCRIPT_DIR}/dataset/events"
OUT_ROOT_GEN="${SCRIPT_DIR}/dataset/generalization"
OUT_ROOT="${OUT_ROOT_STANDARD}"

# Long-Poll ist NUR Ground Truth / Versuchsvalidierung, niemals IDS-Feature.
# HIER den Pfad zu deinem funktionierenden start_long_poll.sh eintragen,
# falls es nicht im selben Verzeichnis wie dieses Capture-Skript liegt.
LONGPOLL_START_SCRIPT="${LONGPOLL_START_SCRIPT:-${SCRIPT_DIR}/start_longpoll.sh}"
LONGPOLL_STARTUP_GRACE=3

API_CHECK_SECONDS=35
SYNC_TOLERANCE=15
MIN_ZIGBEE_FRAMES=20
INITIAL_WAIT=45          # Vorlauf: Takte etablieren

# Harte Mindest-Nachläufe nach dem LETZTEN Trial.
# Sie werden nach der Event-Schleife aktiv erzwungen; DURATION allein reicht nicht.
WINDOW_POST_ROLL=60
SHOCK_POST_ROLL=60
# Am 2026-09-15 von 30 auf 60 angehoben, damit alle vier Ereignistypen
# denselben garantierten Mindest-Nachlauf haben. Grund: die Fensterlaenge der
# spaeteren Merkmalsbildung muss fuer alle Klassen gleich sein, sonst wird die
# Laenge selbst zum Klassensignal. Der kleinste Nachlauf im Datensatz deckelt
# damit die Fensterlaenge fuer ALLE Klassen. Mit 30 s waere kein Fenster ueber
# 30 s moeglich gewesen, ohne beim letzten Trial jedes Motion-Runs aus dem
# Gueltigkeitsbereich zu fallen -- der Restore des Erschuetterungssensors liegt
# aber bei rund 30 s, ein Fenster, das ihn mitnimmt, braucht etwa 35 s.
MOTION_POST_ROLL=60
COMBI_POST_ROLL=60
POST_ROLL=0

# Per-Trial Motion-QC:
# Die manuellen Labels können gegenüber dem Sensorereignis deutlich versetzt sein.
# Deshalb bewusst breites, aber bei >=220-s-Trial-Abständen überschneidungsfreies Fenster.
MOTION_QC_PRE=10
MOTION_QC_POST=15

# Plausibilitäts-QC für Fenster-Auf/Zu:
# Das manuelle Label wird direkt nach der physischen Aktion gesetzt.
# Ein 52-B-Zigbee-Anker von 0x748c sollte deshalb zeitlich nahe liegen.
# Wichtig: Das ist nur eine RAW-Metadaten-Plausibilitätsprüfung; die
# semantische Bestätigung erfolgt später in labeled_events.csv.
WINDOW_ANCHOR_TOLERANCE=1.5

# Device-/Firmware-spezifische QC-Heuristik:
# Für 0x748c ist frame.len==52 der empirisch bestätigte Event-Anker.
#
# WICHTIG ab v10:
# Für E-W gibt es KEINE starre erwartete Gesamtzahl mehr.
# Insbesondere ist "28 s -> 4 Events" nicht belastbar: nahe der ~30-s-
# Restore-Grenze kann die Reihenfolge abhängig von realer Eventzeit und
# Sensorlatenzen kippen. Außerdem kann eine natürliche Erschütterungsmeldung
# in einem einzelnen Trial ausbleiben.
#
# Die RAW-52B-Zahl bleibt deshalb nur deskriptive QC. Trial-Vollständigkeit
# wird über Open/Close-Labels + Ankernähe geprüft; die semantische Sequenz
# wird erst offline über Ground Truth bestimmt.

ETH_PID=""
ZIG_PID=""
LONGPOLL_PID=""
LONGPOLL_OWNED=0
CAPTURE_START_EPOCH=""

WINDOW_HOLDS=()
WINDOW_GAPS=()
SHOCK_GAPS=()
MOTION_GAPS=()
COMBI_GAPS=()
COMBI_HOLD=""
PLAN_KIND="STANDARD"
HOLD_PLAN=""
GAP_PLAN=""

MIN_DURATION=0
OPERATOR_SLACK=0
PLANNED_HOLD_SUM=0
PLANNED_GAP_SUM=0
PLANNED_CORE_TIME=0
REQUIRED_DURATION=0

MOTION_QC_STATUS="NA"
MOTION_QC_OK=0
MOTION_QC_WARN=0

usage() {
    echo "Aufruf:  $0 <ID> <RUN>"
    echo
    echo "Event-IDs (Sperre/Abstand wird automatisch gesetzt):"
    echo "  E-W-{A,B,C,D}   Fenster Magnet   Abstand >=90 s,  keine HW-Sperre"
    echo "  E-S-{A,B,C,D}   Erschütterung    Abstand >=60 s,  ~30 s Cooldown"
    echo "                  (E-S-A und E-S-C jetzt mit Run 1 und Run 2)"
    echo "  E-M-{A,B,C,D}   Bewegung         Abstand >=220 s, ~180 s HW-Sperre"
    echo "  E-COMBI         Fenster+Bewegung Abstand >=220 s, feste 4 Trials"
    echo
    echo "Temporal-Generalization (separater Holdout):"
    echo "  E-W-B-GEN       Fenster, Runs 1-2, OOD-Hold + OOD-Gaps"
    echo "  E-S-B-GEN       Erschütterung, Run 1, OOD-Gaps"
    echo "  E-M-B-GEN       Bewegung, Run 1, OOD-Gaps"
    exit 1
}

cleanup() {
    [ -n "${ETH_PID}" ] && kill -0 "${ETH_PID}" 2>/dev/null && kill "${ETH_PID}" 2>/dev/null || true
    [ -n "${ZIG_PID}" ] && kill -0 "${ZIG_PID}" 2>/dev/null && kill "${ZIG_PID}" 2>/dev/null || true

    if [ "${LONGPOLL_OWNED}" -eq 1 ] && [ -n "${LONGPOLL_PID}" ]; then
        # Long-Poll läuft in eigener Session/Prozessgruppe.
        kill -TERM -- "-${LONGPOLL_PID}" 2>/dev/null || kill "${LONGPOLL_PID}" 2>/dev/null || true
        wait "${LONGPOLL_PID}" 2>/dev/null || true
        LONGPOLL_PID=""
        LONGPOLL_OWNED=0
    fi
}
trap cleanup INT TERM EXIT

require() { command -v "$1" >/dev/null 2>&1 || { echo "❌ $1 fehlt."; exit 1; }; }

check_requirements() {
    require tshark; require python3; require timeout; require ss; require setsid
    [ -e "${NRF_EXTCAP}" ] || { echo "❌ nRF-Sniffer nicht gefunden: ${NRF_EXTCAP}"; exit 1; }
    [ -f "${NRF_SCRIPT}" ]  || { echo "❌ Sniffer-Script nicht gefunden: ${NRF_SCRIPT}"; exit 1; }
}

# ---- Parameter aus der ID ableiten ----------------------------------
parse_id() {
    case "${ID}" in
        E-W-*)  EREIGNIS="Fenster (open+close)"; ABSTAND=90;  SPERRE="keine";      SENSOR="0x748c" ;;
        E-S-*)  EREIGNIS="Erschütterung";        ABSTAND=60;  SPERRE="~30 s";      SENSOR="0x748c" ;;
        E-M-*)  EREIGNIS="Bewegung";             ABSTAND=220; SPERRE="~180 s";     SENSOR="0x7995" ;;
        E-COMBI) EREIGNIS="Fenster + Bewegung";  ABSTAND=220; SPERRE="~180 s";     SENSOR="beide"  ;;
        *) echo "❌ Unbekannte Event-ID: ${ID}"; usage ;;
    esac

    # Config (letzter Buchstabe) -> API-Erwartung + App-Zustand
    case "${ID}" in
        E-COMBI)         CFG="B"; API_EXPECTED="ON";  APP="geschlossen" ;;
        *-A|*-A-GEN) CFG="A"; API_EXPECTED="OFF"; APP="geschlossen" ;;
        *-B|*-B-GEN) CFG="B"; API_EXPECTED="ON";  APP="geschlossen" ;;
        *-C|*-C-GEN) CFG="C"; API_EXPECTED="OFF"; APP="offen"       ;;
        *-D|*-D-GEN) CFG="D"; API_EXPECTED="ON";  APP="offen"       ;;
        *)   CFG="B"; API_EXPECTED="ON";  APP="geschlossen" ;;
    esac

    # Trials + Dauer
    if [ "${ID}" = "E-COMBI" ]; then
        TRIALS=4
    else
        TRIALS=5
    fi

    # Temporal-Generalization-Runs werden als eigener Holdout behandelt.
    if [[ "${ID}" == *-GEN ]]; then
        PLAN_KIND="GEN"
        OUT_ROOT="${OUT_ROOT_GEN}"

        # Die Fenster-GEN-Runs nutzen absichtlich Gaps <90 s als OOD-Test.
        # 70 s ist hier nur die dokumentierte Untergrenze des GEN-Protokolls;
        # die tatsächlichen Werte stehen explizit im Gap-Plan.
        if [[ "${ID}" == E-W-*-GEN ]]; then
            ABSTAND=70
        fi
    else
        PLAN_KIND="STANDARD"
        OUT_ROOT="${OUT_ROOT_STANDARD}"
    fi
}

set_window_hold_plan() {
    WINDOW_HOLDS=()
    [[ "${ID}" == E-W-* ]] || return 0

    case "${ID}:${RUN}" in
        E-W-B:1) WINDOW_HOLDS=(5 15 28 40 120) ;;
        E-W-B:2) WINDOW_HOLDS=(15 28 40 120 5) ;;
        E-W-B:3) WINDOW_HOLDS=(28 40 120 5 15) ;;
        E-W-B:4) WINDOW_HOLDS=(40 120 5 15 28) ;;

        E-W-D:1) WINDOW_HOLDS=(120 5 15 28 40) ;;
        E-W-D:2) WINDOW_HOLDS=(5 28 120 15 40) ;;

        # Ablationsruns spiegeln Referenzruns exakt:
        E-W-A:1) WINDOW_HOLDS=(15 28 40 120 5) ;;   # = E-W-B run02
        E-W-C:1) WINDOW_HOLDS=(5 28 120 15 40) ;;   # = E-W-D run02

        # Zweite Ablationsruns. Jeder A/C-Run spiegelt einen ANDEREN
        # Referenzrun, damit die beiden A- bzw. C-Runs untereinander
        # unterschiedliche Zeiten haben. Nur so laesst sich pruefen, ob ein
        # beobachteter Unterschied am Client haengt und nicht am einzelnen Run.
        # A spiegelt B (App zu), C spiegelt D (App offen).
        E-W-A:2) WINDOW_HOLDS=(28 40 120 5 15) ;;   # = E-W-B run03
        E-W-C:2) WINDOW_HOLDS=(120 5 15 28 40) ;;   # = E-W-D run01

        # Temporal-Generalization: ungesehene Holds, klar weg von der ~30-s-Grenze
        E-W-B-GEN:1) WINDOW_HOLDS=(11 67 36 93 18) ;;
        E-W-B-GEN:2) WINDOW_HOLDS=(54 9 22 108 19) ;;

        *)
            echo "❌ Für ${ID} Run ${RUN} ist im FINAL-Protokoll kein Hold-Zeit-Plan definiert."
            exit 1
            ;;
    esac

    [ "${#WINDOW_HOLDS[@]}" -eq "${TRIALS}" ] || {
        echo "❌ Hold-Plan passt nicht zur Trial-Zahl."
        exit 1
    }
}


# ---- Inter-Trial-Abstände für E-W ----------------------------------
# Definition: window_close eines Trials -> window_open des nächsten Trials.
# Die Variation verhindert, dass die feste Versuchspause als Klassenmerkmal
# gelernt wird. E-W-B run01 wurde bereits mit 90/90/90/90 aufgenommen und
# bleibt gültig; dieser Plan dokumentiert den bereits realisierten Run.
set_window_gap_plan() {
    WINDOW_GAPS=()
    [[ "${ID}" == E-W-* ]] || return 0

    case "${ID}:${RUN}" in
        E-W-B:1) WINDOW_GAPS=(90 90 90 90) ;;
        E-W-B:2) WINDOW_GAPS=(90 130 105 150) ;;
        E-W-B:3) WINDOW_GAPS=(140 95 150 115) ;;
        E-W-B:4) WINDOW_GAPS=(110 150 90 135) ;;

        E-W-D:1) WINDOW_GAPS=(150 105 135 90) ;;
        E-W-D:2) WINDOW_GAPS=(100 145 120 95) ;;

        # Ablationsruns spiegeln Referenzruns exakt:
        E-W-A:1) WINDOW_GAPS=(90 130 105 150) ;;    # = E-W-B run02
        E-W-C:1) WINDOW_GAPS=(100 145 120 95) ;;    # = E-W-D run02

        # Zweite Ablationsruns, Partner wie beim Hold-Plan.
        E-W-A:2) WINDOW_GAPS=(140 95 150 115) ;;    # = E-W-B run03
        E-W-C:2) WINDOW_GAPS=(150 105 135 90) ;;    # = E-W-D run01

        # Temporal-Generalization: bewusst außerhalb des Standardbereichs 90-150 s
        E-W-B-GEN:1) WINDOW_GAPS=(72 168 78 185) ;;
        E-W-B-GEN:2) WINDOW_GAPS=(175 74 182 80) ;;

        *)
            echo "❌ Für ${ID} Run ${RUN} ist kein E-W-Abstandsplan definiert."
            exit 1
            ;;
    esac

    [ "${#WINDOW_GAPS[@]}" -eq "$((TRIALS-1))" ] || {
        echo "❌ Gap-Plan passt nicht zur Trial-Zahl."
        exit 1
    }
}


# ---- Inter-Trial-Abstände für E-S ----------------------------------
# Definition: manuelles shock-Label eines Trials -> shock-Label des nächsten Trials.
# Die natürliche ~30-s-Sequenz Erschuetterung_An -> Erschuetterung_Aus
# wird NICHT verändert; nur der Abstand zwischen unabhängigen Shock-Trials.
set_shock_gap_plan() {
    SHOCK_GAPS=()
    [[ "${ID}" == E-S-* ]] || return 0

    case "${ID}:${RUN}" in
        # Haupt-Training B
        E-S-B:1) SHOCK_GAPS=(60 60 60 60) ;;
        E-S-B:2) SHOCK_GAPS=(60 80 70 100) ;;
        E-S-B:3) SHOCK_GAPS=(90 65 110 75) ;;
        E-S-B:4) SHOCK_GAPS=(70 105 60 90) ;;

        # Config-/Ablationsruns
        E-S-D:1) SHOCK_GAPS=(60 60 60 60) ;;
        E-S-D:2) SHOCK_GAPS=(60 80 70 100) ;;   # = E-S-B run02
        E-S-A:1) SHOCK_GAPS=(60 60 60 60) ;;
        E-S-C:1) SHOCK_GAPS=(60 60 60 60) ;;

        # von claude 15.09.2026 ergaenzt: zweite Ablationsruns fuer die
        # Erschuetterung. Beide bekommen denselben Plan wie E-S-B run02 UND
        # E-S-D run02 -- die beiden teilen sich diese Zeiten bereits.
        # Damit liegen zum ersten Mal ALLE VIER Configs bei identischen
        # Zeiten vor:
        #     A = E-S-A run02   (App zu,    Client aus)
        #     B = E-S-B run02   (App zu,    Client an)
        #     C = E-S-C run02   (App offen, Client aus)
        #     D = E-S-D run02   (App offen, Client an)
        # Jeder der vier Vergleiche A-B, C-D, A-C und B-D ist damit ein
        # sauberer Einfaktorvergleich bei gleichen Zeiten.
        # run01 bleibt bei den festen 60 s, die beiden A- bzw. C-Runs
        # unterscheiden sich also weiterhin untereinander.
        E-S-A:2) SHOCK_GAPS=(60 80 70 100) ;;   # = E-S-B run02 = E-S-D run02
        E-S-C:2) SHOCK_GAPS=(60 80 70 100) ;;   # = E-S-B run02 = E-S-D run02

        # Temporal-Generalization: bewusst oberhalb des Trainingsbereichs
        E-S-B-GEN:1) SHOCK_GAPS=(120 135 145 155) ;;

        *)
            echo "❌ Für ${ID} Run ${RUN} ist kein Shock-Gap-Plan definiert."
            echo "   Aufnahmeplan zuerst ergänzen; kein stiller 60-s-Fallback."
            exit 1
            ;;
    esac

    [ "${#SHOCK_GAPS[@]}" -eq "$((TRIALS-1))" ] || {
        echo "❌ Shock-Gap-Plan passt nicht zur Trial-Zahl."
        exit 1
    }
}


# ---- Inter-Trial-Abstände für E-M ----------------------------------
# Definition: manuelles motion-Label eines Trials -> motion-Label des nächsten Trials.
#
# Für die Haupt-Trainingskonfiguration E-M-B:
#   run01/run02 wurden bereits mit ~220-s-Countdown aufgenommen und bleiben gültig.
#   run03/run04 variieren die Abstände kontrolliert, damit kein fixes Trial-Raster
#   als zeitlicher Confounder gelernt werden kann.
#
# Für die anderen Motion-Configs werden die Gap-Pläne ebenfalls explizit festgelegt.
# A/C sowie D-run01 bleiben bei 220 s, um die Ablations-/Config-Vergleiche nicht
# zusätzlich durch verschiedene Gap-Muster zu verändern. D-run02 nutzt denselben
# variablen Plan wie B-run03.
#
# E-COMBI ist hiervon bewusst ausgenommen: dort ist der Abstand Teil eines eigenen
# Robustheits-/Überlagerungsprotokolls.
set_motion_gap_plan() {
    MOTION_GAPS=()
    [[ "${ID}" == E-M-* ]] || return 0

    case "${ID}:${RUN}" in
        # Haupt-Training B
        E-M-B:1) MOTION_GAPS=(220 220 220 220) ;;
        E-M-B:2) MOTION_GAPS=(220 220 220 220) ;;
        E-M-B:3) MOTION_GAPS=(220 250 280 230) ;;
        E-M-B:4) MOTION_GAPS=(270 225 245 290) ;;

        # Config-/Ablationsruns: bestehende/feste Referenzbedingungen
        E-M-A:1) MOTION_GAPS=(220 220 220 220) ;;
        E-M-C:1) MOTION_GAPS=(220 220 220 220) ;;
        E-M-D:1) MOTION_GAPS=(220 220 220 220) ;;

        # Zweiter D-Run: variable Abstände, identisch zu B-run03
        E-M-D:2) MOTION_GAPS=(220 250 280 230) ;;

        # Zweite Ablationsruns. Die ersten A/C-Runs laufen mit den festen
        # 220 s; die zweiten spiegeln je einen Referenzrun mit VARIABLEN
        # Abstaenden. Damit unterscheiden sich die beiden A- bzw. C-Runs
        # untereinander, und ein Unterschied zum Partner laesst sich dem
        # Client zuordnen statt dem einzelnen Run.
        # A spiegelt B (App zu), C spiegelt D (App offen).
        #
        # Hinweis 15.09.2026: ein zwischenzeitlicher Tausch von E-M-C:1 und
        # E-M-C:2 wurde wieder rueckgaengig gemacht. E-M-C/run01 ist mit den
        # festen 220 s aufgenommen worden; der Plan dokumentiert damit wieder
        # den tatsaechlich realisierten Run.
        E-M-A:2) MOTION_GAPS=(270 225 245 290) ;;   # = E-M-B run04
        E-M-C:2) MOTION_GAPS=(220 250 280 230) ;;   # = E-M-D run02

        # Temporal-Generalization: bewusst oberhalb des Trainingsbereichs 220-290 s
        E-M-B-GEN:1) MOTION_GAPS=(305 325 345 365) ;;

        *)
            echo "❌ Für ${ID} Run ${RUN} ist kein Motion-Gap-Plan definiert."
            echo "   Aufnahmeplan zuerst ergänzen; kein stiller 220-s-Fallback."
            exit 1
            ;;
    esac

    [ "${#MOTION_GAPS[@]}" -eq "$((TRIALS-1))" ] || {
        echo "❌ Motion-Gap-Plan passt nicht zur Trial-Zahl."
        exit 1
    }
}


# E-COMBI untersucht bereits Reihenfolge/Überlagerung. Deshalb wird die
# Hold-Zeit NICHT innerhalb eines COMBI-Runs variiert, sondern pro Run fixiert:
#   run01 = 10 s  (vor dem ~30-s-Vibration-Restore)
#   run02 = 40 s  (nach dem Restore)
#
# Der bestehende COMBI-run01 bleibt wissenschaftlich nutzbar, sofern er mit
# dem bisherigen Skript aufgenommen wurde: dort waren 10 s explizit festgelegt.
set_combi_hold() {
    COMBI_HOLD=""
    [ "${ID}" = "E-COMBI" ] || return 0

    case "${RUN}" in
        1) COMBI_HOLD=10 ;;
        2) COMBI_HOLD=40 ;;
        *)
            echo "❌ Für E-COMBI sind im finalen Aufnahmeplan nur Run 1 und Run 2 vorgesehen."
            exit 1
            ;;
    esac
}


set_combi_gap_plan() {
    COMBI_GAPS=()
    [ "${ID}" = "E-COMBI" ] || return 0

    case "${RUN}" in
        1|2) COMBI_GAPS=(220 220 220) ;;
        *)
            echo "❌ Für E-COMBI sind nur Run 1 und Run 2 vorgesehen."
            exit 1
            ;;
    esac

    [ "${#COMBI_GAPS[@]}" -eq "$((TRIALS-1))" ] || {
        echo "❌ COMBI-Gap-Plan passt nicht zur Trial-Zahl."
        exit 1
    }
}


sum_values() {
    local total=0 v
    for v in "$@"; do
        total=$((total + v))
    done
    echo "${total}"
}

configure_timing_budget() {
    PLANNED_HOLD_SUM=0
    PLANNED_GAP_SUM=0
    POST_ROLL=0
    MIN_DURATION=0
    OPERATOR_SLACK=0

    case "${ID}" in
        E-W-*)
            PLANNED_HOLD_SUM=$(sum_values "${WINDOW_HOLDS[@]}")
            PLANNED_GAP_SUM=$(sum_values "${WINDOW_GAPS[@]}")
            POST_ROLL="${WINDOW_POST_ROLL}"
            MIN_DURATION=1090       # bisherige effektive Fensterdauer ~18 min
            OPERATOR_SLACK=100
            ;;
        E-S-B-GEN)
            PLANNED_GAP_SUM=$(sum_values "${SHOCK_GAPS[@]}")
            POST_ROLL="${SHOCK_POST_ROLL}"
            MIN_DURATION=790        # GEN-Shock bewusst nicht kürzer als bisher geplant
            OPERATOR_SLACK=100
            ;;
        E-S-*)
            PLANNED_GAP_SUM=$(sum_values "${SHOCK_GAPS[@]}")
            POST_ROLL="${SHOCK_POST_ROLL}"
            MIN_DURATION=610        # bisherige effektive Shockdauer ~10 min
            OPERATOR_SLACK=100
            ;;
        E-M-*)
            PLANNED_GAP_SUM=$(sum_values "${MOTION_GAPS[@]}")
            POST_ROLL="${MOTION_POST_ROLL}"
            MIN_DURATION=1510       # bisherige effektive Motiondauer ~25 min
            # Gehen durchs Sichtfeld + Rückweg/Bedienung pro Trial großzügig abdecken.
            OPERATOR_SLACK=300
            ;;
        E-COMBI)
            PLANNED_HOLD_SUM=$((COMBI_HOLD * TRIALS))
            PLANNED_GAP_SUM=$(sum_values "${COMBI_GAPS[@]}")
            POST_ROLL="${COMBI_POST_ROLL}"
            MIN_DURATION=1510       # bisherige effektive COMBI-Dauer ~25 min
            OPERATOR_SLACK=150
            ;;
        *)
            echo "❌ Kein Timing-Budget für ${ID} definiert."
            exit 1
            ;;
    esac

    # Geplante Zeit ohne Bedienreserve:
    # Vorlauf + explizite Holds + explizite Gaps + garantierter Post-Roll.
    PLANNED_CORE_TIME=$((INITIAL_WAIT + PLANNED_HOLD_SUM + PLANNED_GAP_SUM + POST_ROLL))
    REQUIRED_DURATION=$((PLANNED_CORE_TIME + OPERATOR_SLACK))

    if [ "${REQUIRED_DURATION}" -gt "${MIN_DURATION}" ]; then
        DURATION="${REQUIRED_DURATION}"
    else
        DURATION="${MIN_DURATION}"
    fi

    DURATION_TEXT="${DURATION} s (~$((DURATION / 60)) min $((DURATION % 60)) s)"

    echo
    echo "── Zeitbudget ───────────────────────────────────────"
    echo "Vorlauf:             ${INITIAL_WAIT} s"
    echo "Summe Holds:         ${PLANNED_HOLD_SUM} s"
    echo "Summe Gaps:          ${PLANNED_GAP_SUM} s"
    echo "garantierter Post:   ${POST_ROLL} s"
    echo "Bedienreserve:       ${OPERATOR_SLACK} s"
    echo "berechnet benötigt:  ${REQUIRED_DURATION} s"
    echo "Mindestdauer Typ:    ${MIN_DURATION} s"
    echo "Capture-DURATION:    ${DURATION} s"
    echo "------------------------------------------------------"
}


log_label() {  # action [trial] [epoch]
    local action="$1"
    local trial="${2:-0}"
    local epoch="${3:-$(date +%s.%N)}"
    echo "${ID},${RUN},${trial},${action},${epoch},${CFG}" >> "${LABELS}"
}

is_motion() { [[ "${ID}" == E-M-* || "${ID}" == "E-COMBI" ]]; }

count_established_8444() {
    local n
    n=$(ss -tn state established 2>/dev/null \
        | grep -cE "(:${API_PORT}[[:space:]]|:${API_PORT}$)" || true)
    n="${n//[[:space:]]/}"
    echo "${n:-0}"
}

start_longpoll_client() {
    [ "${API_EXPECTED}" = "ON" ] || return 0

    mkdir -p "${RUN_DIR}"

    # Für reproduzierbare B/D-Runs soll dieses Capture-Skript den Client
    # besitzen. Ein bereits laufender 8444-Client könnte sonst Doppeltraffic
    # bzw. eine unklare Ground-Truth-Quelle erzeugen.
    local existing
    existing=$(count_established_8444)
    if [ "${existing}" -gt 0 ]; then
        echo "❌ Vor dem Run existiert bereits eine ESTABLISHED :${API_PORT}-Verbindung."
        echo "   Bitte den extern gestarteten Long-Poll zuerst beenden."
        exit 1
    fi

    [ -f "${LONGPOLL_START_SCRIPT}" ] || {
        echo "❌ Long-Poll-Startscript nicht gefunden:"
        echo "   ${LONGPOLL_START_SCRIPT}"
        echo
        echo "   Falls es woanders liegt:"
        echo "   LONGPOLL_START_SCRIPT=/pfad/start_long_poll.sh $0 ${ID} ${RUN}"
        exit 1
    }

    echo
    echo "▶️  Starte Long-Poll automatisch ..."
    echo "   Script: ${LONGPOLL_START_SCRIPT}"
    echo "   JSONL:  ${LONGPOLL_RUN_JSONL}"

    # Das Long-Poll-Skript erhält den gewünschten JSONL-Ausgabepfad als
    # erstes Argument. In start_long_poll.sh daher z.B.:
    #   LOG="${1:-$HOME/.../longpoll_events_baseline.jsonl}"
    #
    # Eigene Session, damit beim Ende auch Kindprozesse sauber beendet werden.
    setsid bash "${LONGPOLL_START_SCRIPT}" "${LONGPOLL_RUN_JSONL}" \
        >"${LONGPOLL_PROCESS_LOG}" 2>&1 &
    LONGPOLL_PID=$!
    LONGPOLL_OWNED=1

    sleep "${LONGPOLL_STARTUP_GRACE}"

    if ! kill -0 "${LONGPOLL_PID}" 2>/dev/null; then
        echo "❌ Long-Poll-Prozess ist direkt beendet."
        echo "── Long-Poll-Log ───────────────────────────────────"
        cat "${LONGPOLL_PROCESS_LOG}" 2>/dev/null || true
        echo "────────────────────────────────────────────────────"
        wait "${LONGPOLL_PID}" 2>/dev/null || true
        LONGPOLL_PID=""
        LONGPOLL_OWNED=0
        exit 1
    fi

    echo "✅ Long-Poll-Prozess läuft (PID ${LONGPOLL_PID})."
}

stop_longpoll_client() {
    [ "${LONGPOLL_OWNED}" -eq 1 ] || return 0

    echo
    echo "⏹️  Stoppe den von diesem Run gestarteten Long-Poll ..."

    if [ -n "${LONGPOLL_PID}" ]; then
        kill -TERM -- "-${LONGPOLL_PID}" 2>/dev/null \
            || kill "${LONGPOLL_PID}" 2>/dev/null \
            || true
        wait "${LONGPOLL_PID}" 2>/dev/null || true
    fi

    LONGPOLL_PID=""
    LONGPOLL_OWNED=0
    echo "✅ Long-Poll beendet."
}

check_api_state() {
    local expected="$1" n
    echo
    echo "🔍 Prüfe ${API_CHECK_SECONDS}s den Local-API-Verkehr (Port ${API_PORT}) ..."
    n=$(tshark -i "${ETH_IFACE}" -a duration:"${API_CHECK_SECONDS}" \
          -f "host ${CONTROLLER_IP} and tcp port ${API_PORT}" \
          -T fields -e frame.number 2>/dev/null | wc -l)
    n="${n//[[:space:]]/}"
    if [ "${expected}" = "ON" ]; then
        [ "${n}" -gt 0 ] || { echo "❌ Kein API-Verkehr - Client muss für ${ID} laufen."; exit 1; }
        echo "✅ API-Client sichtbar (${n} Pakete)."
    else
        [ "${n}" -eq 0 ] || { echo "❌ API-Verkehr vorhanden (${n}) - Client muss AUS sein."; exit 1; }
        echo "✅ Kein API-Verkehr (korrekt für ${ID})."
    fi
}

print_setup() {
    echo
    echo "============================================================"
    echo " Event: ${ID} | Run ${RUN_PAD} | Config ${CFG} | ${DURATION_TEXT}"
    echo "============================================================"
    echo "🎯 Ereignis:    ${EREIGNIS}"
    echo "⏱️  Abstand:     >= ${ABSTAND} s zwischen Trials"
    echo "🔒 HW-Sperre:   ${SPERRE}"
    echo "🔢 Trials/Run:  ${TRIALS}"
    echo "📱 App:         ${APP}"
    echo "🔌 API-Client:  ${API_EXPECTED}"
    echo "🧪 Plan-Typ:    ${PLAN_KIND}"
    echo "📶 Handy:       WLAN   🟦 Bluetooth: AUS"
    echo
    echo "BEWEGUNGSPROTOKOLL (für Reproduzierbarkeit konstant halten!):"
    case "${ID}" in
        E-W-*)
            echo "  Fenster vollständig öffnen; Hold-Zeit variiert kontrolliert je Trial."
            echo "  Hold-Plan: ${WINDOW_HOLDS[*]} s"
            echo "  Gap-Plan (Close -> nächstes Open): ${WINDOW_GAPS[*]} s"
            echo "  Vibration typischerweise ~2 s nach Open; Restore typischerweise ~30 s später."
            echo "  28-s-Trials liegen nahe der beobachteten Reihenfolgegrenze: keine feste 4/6-Event-Erwartung."
            ;;
        E-S-*)
            echo "  Immer gleich fest an derselben Stelle am Fenster klopfen."
            echo "  Gap-Plan (Shock-Label -> nächstes Shock-Label): ${SHOCK_GAPS[*]} s"
            ;;
        E-M-*)
            echo "  Immer gleicher Weg: quer durchs Sichtfeld, normale Gehgeschwindigkeit, ~2 m Abstand."
            echo "  Gap-Plan (Motion-Label -> nächstes Motion-Label): ${MOTION_GAPS[*]} s"
            ;;
        E-COMBI)
            echo "  Siehe Trial-Ansage."
            echo "  Fenster-Hold in diesem Run: ${COMBI_HOLD} s."
            echo "  run01=10 s (vor Restore), run02=40 s (nach Restore)."
            echo "  Gap-Plan (Trial-Ende -> nächster Trial-Beginn): ${COMBI_GAPS[*]} s"
            ;;
    esac
    if is_motion; then
        echo
        echo "⚠️  WICHTIG (Motion): Zwischen den Trials NICHT ins Sichtfeld!"
        echo "    Jede Bewegung im Erfassungsbereich verlängert die Sperre."
    fi
    echo "============================================================"
}

start_capture() {
    mkdir -p "${RUN_DIR}"
    echo "id,run,trial,action,epoch,config" > "${LABELS}"
    if [[ "${ID}" == E-W-* || "${ID}" == "E-COMBI" ]]; then
        echo "id,run,trial,hold_planned_s,window_open_label_epoch,window_close_label_epoch,hold_actual_capture_s" > "${HOLD_PLAN}"
    fi
    if [[ "${ID}" == E-W-* ]]; then
        echo "id,run,after_trial,gap_planned_s,prev_window_close_label_epoch,next_window_open_label_epoch,gap_actual_capture_s" > "${GAP_PLAN}"
    elif [[ "${ID}" == E-S-* ]]; then
        echo "id,run,after_trial,gap_planned_s,prev_shock_label_epoch,next_shock_label_epoch,gap_actual_capture_s" > "${GAP_PLAN}"
    elif [[ "${ID}" == E-M-* ]]; then
        echo "id,run,after_trial,gap_planned_s,prev_motion_label_epoch,next_motion_label_epoch,gap_actual_capture_s" > "${GAP_PLAN}"
    elif [[ "${ID}" == "E-COMBI" ]]; then
        echo "id,run,after_trial,gap_planned_s,prev_trial_end_label_epoch,next_trial_start_label_epoch,gap_actual_capture_s" > "${GAP_PLAN}"
    fi
    echo
    echo "⏺️  Starte eth0 + Zigbee ..."
    tshark -i "${ETH_IFACE}" -a duration:"${DURATION}" -w "${ETH_OUT}" >/dev/null 2>&1 &
    ETH_PID=$!
    timeout "${DURATION}" python3 "${NRF_SCRIPT}" \
        --extcap-interface "${NRF_EXTCAP}" --channel "${NRF_CHANNEL}" \
        --fifo "${ZIG_OUT}" --capture >/dev/null 2>&1 &
    ZIG_PID=$!
    CAPTURE_START_EPOCH=$(date +%s)
    log_label "capture_start"
    sleep 2
    kill -0 "${ETH_PID}" 2>/dev/null || { echo "❌ eth0-Capture sofort beendet."; exit 1; }
    kill -0 "${ZIG_PID}" 2>/dev/null || { echo "❌ Zigbee-Capture sofort beendet."; exit 1; }
    echo "✅ Beide Captures laufen."
}

countdown() {  # sekunden  text
    local dur="$1" msg="$2"
    for ((i=dur; i>0; i--)); do
        printf "\r   %s: %4d s " "${msg}" "${i}"
        sleep 1
    done
    printf "\n"
}

# ---- Zigbee-Frame nach Trigger prüfen (Live-Plausibilitäts-QC) ------
# Zaehlt Sensor-Datenframes in einem Zeitfenster nach dem letzten Trigger.
check_trigger_frame() {  # trigger_epoch
    local since="$1" filt n

    # 52 B ist in diesem Testbed der empirische Event-Anker.
    # Das ist eine geräte-/firmwarespezifische QC-Heuristik, keine
    # allgemeingültige Zigbee-Regel.
    if [ "${SENSOR}" = "beide" ]; then
        filt="(wpan.src16==0x748c||wpan.src16==0x7995) && frame.len==52"
    else
        filt="wpan.src16==${SENSOR} && frame.len==52"
    fi

    # Während der Live-Aufnahme kann tshark beim Lesen der noch
    # geschriebenen PCAP kurz fehlschlagen. Der Fehler darf die
    # Warnlogik nicht in einen Wert wie "0\n?" verwandeln.
    n=$( { tshark -r "${ZIG_OUT}" -Y "${filt}" \
             -T fields -e frame.time_epoch 2>/dev/null || true; } \
         | awk -v s="${since}" '$1>=s' \
         | wc -l )
    n="${n//[[:space:]]/}"
    echo "${n:-0}"
}

# ---- Standard-Event-Schleife (W / S / M) ---------------------------
run_event_sequence() {
    local prev_window_close_epoch=""
    local prev_shock_epoch=""
    local prev_motion_epoch=""
    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - Takte etablieren, NICHTS tun ..."
    sleep "${INITIAL_WAIT}"
    for ((t=1; t<=TRIALS; t++)); do
        echo
        echo "──────── Trial ${t}/${TRIALS} ────────"
        case "${ID}" in
            E-W-*)
                local hold="${WINDOW_HOLDS[$((t-1))]}"
                local open_epoch close_epoch hold_actual

                echo "   🎯 Geplante Hold-Zeit dieses Trials: ${hold} s"
                read -rp "🔔 Fenster JETZT vollständig ÖFFNEN und direkt danach ENTER: "
                open_epoch=$(date +%s.%N)
                log_label "window_open" "${t}" "${open_epoch}"

                # Ist-Gap erst beim nächsten Open bestimmen:
                # vorheriges window_close -> aktuelles window_open.
                if [ "${t}" -gt 1 ] && [ -n "${prev_window_close_epoch}" ]; then
                    local gap_planned="${WINDOW_GAPS[$((t-2))]}"
                    local gap_actual
                    gap_actual=$(awk -v p="${prev_window_close_epoch}" -v o="${open_epoch}" \
                        'BEGIN { printf "%.3f", o-p }')
                    echo "${ID},${RUN},$((t-1)),${gap_planned},${prev_window_close_epoch},${open_epoch},${gap_actual}" \
                        >> "${GAP_PLAN}"
                    echo "   📝 Gap nach Trial $((t-1)): geplant ${gap_planned}s | gemessen ${gap_actual}s"
                fi

                printf '\a'

                echo "   ⏳ Fenster ${hold}s offen lassen ..."
                sleep "${hold}"
                printf '\a'
                read -rp "🔔 Hold-Zeit erreicht: Fenster JETZT SCHLIESSEN und direkt danach ENTER: "
                close_epoch=$(date +%s.%N)
                log_label "window_close" "${t}" "${close_epoch}"

                hold_actual=$(awk -v o="${open_epoch}" -v c="${close_epoch}" \
                    'BEGIN { printf "%.3f", c-o }')

                echo "${ID},${RUN},${t},${hold},${open_epoch},${close_epoch},${hold_actual}" >> "${HOLD_PLAN}"
                echo "   📝 Hold geplant: ${hold}s | gemessen über Labels: ${hold_actual}s"
                prev_window_close_epoch="${close_epoch}"
                ;;
            E-S-*)
                local shock_epoch shock_gap_planned shock_gap_actual
                read -rp "🔔 JETZT am Fenster KLOPFEN (Erschütterung), dann ENTER: "
                shock_epoch=$(date +%s.%N)
                log_label "shock" "${t}" "${shock_epoch}"

                if [ "${t}" -gt 1 ] && [ -n "${prev_shock_epoch}" ]; then
                    shock_gap_planned="${SHOCK_GAPS[$((t-2))]}"
                    shock_gap_actual=$(awk -v p="${prev_shock_epoch}" -v c="${shock_epoch}"                         'BEGIN { printf "%.3f", c-p }')
                    echo "${ID},${RUN},$((t-1)),${shock_gap_planned},${prev_shock_epoch},${shock_epoch},${shock_gap_actual}"                         >> "${GAP_PLAN}"
                    echo "   📝 Shock-Gap nach Trial $((t-1)): geplant ${shock_gap_planned}s | gemessen ${shock_gap_actual}s"
                fi

                prev_shock_epoch="${shock_epoch}"
                ;;
            E-M-*)
                local motion_epoch gap_planned gap_actual
                read -rp "🔔 JETZT durchs Sichtfeld GEHEN, dann ENTER: "
                motion_epoch=$(date +%s.%N)
                log_label "motion" "${t}" "${motion_epoch}"

                # Ist-Gap ab Trial 2 protokollieren:
                # vorheriges motion-Label -> aktuelles motion-Label.
                if [ "${t}" -gt 1 ] && [ -n "${prev_motion_epoch}" ]; then
                    gap_planned="${MOTION_GAPS[$((t-2))]}"
                    gap_actual=$(awk -v p="${prev_motion_epoch}" -v c="${motion_epoch}"                         'BEGIN { printf "%.3f", c-p }')
                    echo "${ID},${RUN},$((t-1)),${gap_planned},${prev_motion_epoch},${motion_epoch},${gap_actual}"                         >> "${GAP_PLAN}"
                    echo "   📝 Motion-Gap nach Trial $((t-1)): geplant ${gap_planned}s | gemessen ${gap_actual}s"
                fi

                prev_motion_epoch="${motion_epoch}"
                ;;
        esac
        printf '\a'

        # Ground-Truth-Hinweis (informativ, blockiert nicht; die pcap wird noch
        # geschrieben, daher kann ein Frame verzoegert erscheinen -> die finale
        # QC ist massgeblich)
        local seen; seen=$(check_trigger_frame "$(date -d '15 seconds ago' +%s 2>/dev/null || echo 0)")
        if [ "${seen}" = "0" ]; then
            echo "   ⚠️  Kein erwartetes ${EREIGNIS}-Event erkannt."
            echo "       -> Trial möglicherweise ungültig. Ground Truth am Ende"
            echo "          prüfen; falls kein Zigbee-Frame vorliegt, Trial wiederholen."
        else
            echo "   ✅ ${seen} Sensor-Frame(s) seit Trigger erfasst."
        fi

        if [ "${t}" -lt "${TRIALS}" ]; then
            is_motion && echo "   🔒 Sichtfeld MEIDEN bis zum nächsten Trial!"
            if [[ "${ID}" == E-W-* ]]; then
                local gap="${WINDOW_GAPS[$((t-1))]}"
                countdown "${gap}" "nächstes Trial in"
            elif [[ "${ID}" == E-S-* ]]; then
                local gap="${SHOCK_GAPS[$((t-1))]}"
                countdown "${gap}" "nächstes Trial in"
            elif [[ "${ID}" == E-M-* ]]; then
                local gap="${MOTION_GAPS[$((t-1))]}"
                countdown "${gap}" "nächstes Trial in"
            else
                countdown "${ABSTAND}" "nächstes Trial in"
            fi
        fi
    done
}

# ---- E-COMBI: feste 4 Trials mit Reihenfolge/Abstand ---------------
# Fenster-Offenzeit ist pro Run fest:
#   run01 = 10 s
#   run02 = 40 s
#   C1 Window Open -> <2 s -> Motion
#   C2 Motion      -> <2 s -> Window Open
#   C3 Window Open -> ~5 s -> Motion
#   C4 Motion      -> ~5 s -> Window Open
# Close jeweils bei t_open + COMBI_HOLD.
# Exakte Ist-Abstände kommen später aus den Zigbee-Zeitstempeln.
run_combi_sequence() {
    local prev_trial_end_epoch=""
    echo
    echo "⏳ ${INITIAL_WAIT}s Vorlauf - NICHTS tun ..."
    sleep "${INITIAL_WAIT}"

    for ((t=1; t<=4; t++)); do
        echo
        local t_open=""
        local t_open_precise=""
        local trial_start_epoch=""
        case "${t}" in
            1)  # Window Open -> <2 s -> Motion  (flüssige Doppelaktion)
                echo "──────── C1: Window Open → <2 s → Motion ────────"
                read -rp "🔔 Fenster ÖFFNEN und im SELBEN Moment losgehen (fließend!), dann ENTER: "
                t_open=$(date +%s)
                t_open_precise=$(date +%s.%N)
                trial_start_epoch="${t_open_precise}"
                log_label "window_open" "${t}" "${t_open_precise}"
                log_label "motion" "${t}"
                ;;
            2)  # Motion -> <2 s -> Window Open  (flüssige Doppelaktion)
                echo "──────── C2: Motion → <2 s → Window Open ────────"
                read -rp "🔔 Durchs Sichtfeld gehen und im SELBEN Moment Fenster ÖFFNEN (fließend!), dann ENTER: "
                trial_start_epoch=$(date +%s.%N)
                log_label "motion" "${t}" "${trial_start_epoch}"
                t_open=$(date +%s)
                t_open_precise=$(date +%s.%N)
                log_label "window_open" "${t}" "${t_open_precise}"
                ;;
            3)  # Window Open -> ~5 s -> Motion
                echo "──────── C3: Window Open → ~5 s → Motion ────────"
                read -rp "🔔 Fenster ÖFFNEN, dann ENTER: "
                t_open=$(date +%s)
                t_open_precise=$(date +%s.%N)
                trial_start_epoch="${t_open_precise}"
                log_label "window_open" "${t}" "${t_open_precise}"
                echo "   ⏳ ~5 s bis zur Bewegung ..."
                sleep 5
                read -rp "🔔 JETZT durchs Sichtfeld GEHEN, dann ENTER: "
                log_label "motion" "${t}"
                ;;
            4)  # Motion -> ~5 s -> Window Open
                echo "──────── C4: Motion → ~5 s → Window Open ────────"
                read -rp "🔔 JETZT durchs Sichtfeld GEHEN, dann ENTER: "
                trial_start_epoch=$(date +%s.%N)
                log_label "motion" "${t}" "${trial_start_epoch}"
                echo "   ⏳ ~5 s bis zum Fenster ..."
                sleep 5
                read -rp "🔔 Fenster ÖFFNEN, dann ENTER: "
                t_open=$(date +%s)
                t_open_precise=$(date +%s.%N)
                log_label "window_open" "${t}" "${t_open_precise}"
                ;;
        esac
        printf '\a'

        # Ist-Gap des vorherigen COMBI-Trials:
        # vorheriger window_close (= Trial-Ende) -> erster Trigger des aktuellen Trials.
        if [ "${t}" -gt 1 ] && [ -n "${prev_trial_end_epoch}" ] && [ -n "${trial_start_epoch}" ]; then
            local combi_gap_planned combi_gap_actual
            combi_gap_planned="${COMBI_GAPS[$((t-2))]}"
            combi_gap_actual=$(awk -v p="${prev_trial_end_epoch}" -v c="${trial_start_epoch}"                 'BEGIN { printf "%.3f", c-p }')
            echo "${ID},${RUN},$((t-1)),${combi_gap_planned},${prev_trial_end_epoch},${trial_start_epoch},${combi_gap_actual}"                 >> "${GAP_PLAN}"
            echo "   📝 COMBI-Gap nach Trial $((t-1)): geplant ${combi_gap_planned}s | gemessen ${combi_gap_actual}s"
        fi

        # Fenster ab Window Open für die run-spezifische Hold-Zeit offen halten.
        local elapsed rest t_close_precise hold_actual
        elapsed=$(( $(date +%s) - t_open ))
        rest=$(( COMBI_HOLD - elapsed )); [ "${rest}" -lt 0 ] && rest=0
        echo "   ⏳ Fenster offen halten (noch ${rest} s bis Close, ${COMBI_HOLD} s ab Open) ..."
        sleep "${rest}"
        printf '\a'
        read -rp "🔔 Hold-Zeit erreicht: Fenster JETZT SCHLIESSEN und direkt danach ENTER: "
        t_close_precise=$(date +%s.%N)
        log_label "window_close" "${t}" "${t_close_precise}"
        prev_trial_end_epoch="${t_close_precise}"

        hold_actual=$(awk -v o="${t_open_precise}" -v c="${t_close_precise}" \
            'BEGIN { printf "%.3f", c-o }')
        echo "${ID},${RUN},${t},${COMBI_HOLD},${t_open_precise},${t_close_precise},${hold_actual}" >> "${HOLD_PLAN}"
        echo "   📝 Hold geplant: ${COMBI_HOLD}s | Capture-Label-Differenz: ${hold_actual}s"

        # Ground-Truth-Hinweis
        local seen; seen=$(check_trigger_frame "$(date -d '30 seconds ago' +%s 2>/dev/null || echo 0)")
        if [ "${seen}" = "0" ]; then
            echo "   ⚠️  Keine Sensor-Frames erkannt - Trial prüfen/ggf. wiederholen."
        else
            echo "   ✅ ${seen} Sensor-Frame(s) im Trial erfasst."
        fi

        if [ "${t}" -lt 4 ]; then
            echo "   🔒 Sichtfeld MEIDEN (Motion-Sperre)!"
            countdown "${COMBI_GAPS[$((t-1))]}" "nächstes Trial in"
        fi
    done
}


enforce_post_roll() {
    local i
    [ "${POST_ROLL}" -gt 0 ] || return 0

    echo
    echo "⏳ Garantierter Mindest-Nachlauf nach letztem Trial: ${POST_ROLL} s"

    for ((i=POST_ROLL; i>0; i--)); do
        if ! kill -0 "${ETH_PID}" 2>/dev/null; then
            echo
            echo "❌ eth0-Capture endete vor Ablauf des garantierten Post-Rolls."
            exit 1
        fi
        if ! kill -0 "${ZIG_PID}" 2>/dev/null; then
            echo
            echo "❌ Zigbee-Capture endete vor Ablauf des garantierten Post-Rolls."
            exit 1
        fi

        printf "\r   Nachlauf: %3d s " "${i}"
        sleep 1
    done
    printf "\n"
}


wait_for_end() {
    local now elapsed rest
    while kill -0 "${ETH_PID}" 2>/dev/null; do
        now=$(date +%s); elapsed=$((now - CAPTURE_START_EPOCH)); rest=$((DURATION - elapsed))
        [ "${rest}" -lt 0 ] && rest=0
        printf "\r⏳ Nachlauf/Restzeit: %4d s " "${rest}"
        sleep 5
    done
    echo
    wait "${ETH_PID}" 2>/dev/null || true
    wait "${ZIG_PID}" 2>/dev/null || true
    ETH_PID=""; ZIG_PID=""
    log_label "capture_end"
    echo "✅ Aufnahme beendet."
}


# ---- Fenster-Trial-QC ------------------------------------------------
# Prüft für E-W-* nach Ende der Aufnahme:
#   1) pro Trial genau ein window_open- und window_close-Label vorhanden
#   2) Zigbee-Capture deckt mindestens WINDOW_POST_ROLL Sekunden nach
#      dem letzten Close ab
#   3) nahe jedem Open/Close-Label liegt plausibel ein 52-B-Anker von 0x748c
#
# Punkt 3 beweist NICHT semantisch "Fenster Auf/Zu", weil die Nutzlast
# verschlüsselt ist und derselbe Node weitere Ereignisse erzeugt.
# Deshalb ist dies ein früher Plausibilitätscheck. Die definitive Prüfung
# erfolgt später aus labeled_events.csv / Ground-Truth-Zuordnung.
nearest_window_anchor() {  # label_epoch -> "signed_delta,abs_delta" oder leer
    local target="$1"
    tshark -r "${ZIG_OUT}" \
        -Y 'frame.len==52 && wpan.src16==0x748c' \
        -T fields -e frame.time_epoch 2>/dev/null \
    | awk -v target="${target}" '
        BEGIN { best=1e99; signed=0 }
        NF {
            d=$1-target
            ad=(d<0 ? -d : d)
            if (ad < best) {
                best=ad
                signed=d
            }
        }
        END {
            if (best < 1e98)
                printf "%.6f,%.6f", signed, best
        }'
}

window_trial_qc() {
    WINDOW_QC_STATUS="NA"
    WINDOW_QC_OK=0
    WINDOW_QC_WARN=0
    WINDOW_QC_FAIL=0

    [[ "${ID}" == E-W-* ]] || return 0

    WINDOW_QC_STATUS="OK"
    echo "trial,open_label_epoch,close_label_epoch,hold_label_s,open_anchor_delta_s,close_anchor_delta_s,zigbee_after_close_s,label_status,anchor_status,coverage_status" > "${WINDOW_QC_OUT}"

    local zig_last
    zig_last=$(tshark -r "${ZIG_OUT}" -T fields -e frame.time_epoch 2>/dev/null | tail -1)
    zig_last="${zig_last:-0}"

    echo
    echo "── Fenster-Trial-QC ─────────────────────────────────"

    local t open_count close_count open_ts close_ts hold_label
    local open_match close_match open_delta open_abs close_delta close_abs
    local after_close label_status anchor_status coverage_status trial_status

    for ((t=1; t<=TRIALS; t++)); do
        open_count=$(awk -F, -v t="${t}" '$3==t && $4=="window_open"{n++} END{print n+0}' "${LABELS}")
        close_count=$(awk -F, -v t="${t}" '$3==t && $4=="window_close"{n++} END{print n+0}' "${LABELS}")

        open_ts=$(awk -F, -v t="${t}" '$3==t && $4=="window_open"{print $5; exit}' "${LABELS}")
        close_ts=$(awk -F, -v t="${t}" '$3==t && $4=="window_close"{print $5; exit}' "${LABELS}")

        label_status="OK"
        anchor_status="OK"
        coverage_status="OK"
        trial_status="OK"

        if [ "${open_count}" -ne 1 ] || [ "${close_count}" -ne 1 ] || [ -z "${open_ts}" ] || [ -z "${close_ts}" ]; then
            label_status="FEHLER"
            trial_status="FEHLER"
            WINDOW_QC_FAIL=$((WINDOW_QC_FAIL+1))
            WINDOW_QC_STATUS="FEHLER"

            echo "❌ Trial ${t}: Open/Close-Label unvollständig (open=${open_count}, close=${close_count})."
            echo "${t},${open_ts:-},${close_ts:-},,,,,${label_status},NICHT_GEPRUEFT,NICHT_GEPRUEFT" >> "${WINDOW_QC_OUT}"
            continue
        fi

        hold_label=$(awk -v o="${open_ts}" -v c="${close_ts}" 'BEGIN{printf "%.3f", c-o}')
        after_close=$(awk -v z="${zig_last}" -v c="${close_ts}" 'BEGIN{printf "%.3f", z-c}')

        open_match=$(nearest_window_anchor "${open_ts}")
        close_match=$(nearest_window_anchor "${close_ts}")

        open_delta=""
        open_abs=""
        close_delta=""
        close_abs=""

        if [ -n "${open_match}" ]; then
            open_delta="${open_match%,*}"
            open_abs="${open_match#*,}"
        fi
        if [ -n "${close_match}" ]; then
            close_delta="${close_match%,*}"
            close_abs="${close_match#*,}"
        fi

        if [ -z "${open_abs}" ] || [ -z "${close_abs}" ]; then
            anchor_status="WARN"
        else
            if awk -v d="${open_abs}" -v tol="${WINDOW_ANCHOR_TOLERANCE}" 'BEGIN{exit !(d>tol)}'; then
                anchor_status="WARN"
            fi
            if awk -v d="${close_abs}" -v tol="${WINDOW_ANCHOR_TOLERANCE}" 'BEGIN{exit !(d>tol)}'; then
                anchor_status="WARN"
            fi
        fi

        # Für jeden Trial muss der Capture zumindest über den Close hinausgehen.
        # Für Trial 5 fordern wir zusätzlich den vollständigen Mindest-Nachlauf.
        if awk -v d="${after_close}" 'BEGIN{exit !(d<0)}'; then
            coverage_status="FEHLER"
        elif [ "${t}" -eq "${TRIALS}" ] && \
             awk -v d="${after_close}" -v req="${WINDOW_POST_ROLL}" 'BEGIN{exit !(d<req)}'; then
            coverage_status="FEHLER"
        fi

        if [ "${coverage_status}" = "FEHLER" ]; then
            trial_status="FEHLER"
            WINDOW_QC_FAIL=$((WINDOW_QC_FAIL+1))
            WINDOW_QC_STATUS="FEHLER"
        elif [ "${anchor_status}" = "WARN" ]; then
            trial_status="WARN"
            WINDOW_QC_WARN=$((WINDOW_QC_WARN+1))
            [ "${WINDOW_QC_STATUS}" = "OK" ] && WINDOW_QC_STATUS="WARN"
        else
            WINDOW_QC_OK=$((WINDOW_QC_OK+1))
        fi

        if [ "${trial_status}" = "OK" ]; then
            echo "✅ Trial ${t}: Open+Close gelabelt; Close-Anker Δ=${close_delta}s; Capture +${after_close}s nach Close."
        elif [ "${trial_status}" = "WARN" ]; then
            echo "⚠️  Trial ${t}: Labels/Coverage OK, aber RAW-52B-Anker nicht eindeutig nahe genug."
            echo "    Open Δ=${open_delta:-NA}s | Close Δ=${close_delta:-NA}s | Toleranz ±${WINDOW_ANCHOR_TOLERANCE}s"
        else
            echo "❌ Trial ${t}: Capture deckt den Close/Nachlauf nicht vollständig ab."
            echo "    Zigbee nach Close: ${after_close}s"
        fi

        echo "${t},${open_ts},${close_ts},${hold_label},${open_delta},${close_delta},${after_close},${label_status},${anchor_status},${coverage_status}" >> "${WINDOW_QC_OUT}"
    done

    echo
    echo "Fenster-QC: ${WINDOW_QC_STATUS} | OK=${WINDOW_QC_OK}, WARN=${WINDOW_QC_WARN}, FEHLER=${WINDOW_QC_FAIL}"
    echo "Detaildatei: ${WINDOW_QC_OUT}"
    echo "Hinweis: Semantische Auf/Zu-Bestätigung folgt später aus labeled_events.csv."
}


nearest_motion_anchor_in_window() {  # label_epoch -> "signed_delta,abs_delta" oder leer
    local target="$1"
    local start end
    start=$(awk -v t="${target}" -v p="${MOTION_QC_PRE}" 'BEGIN{printf "%.6f", t-p}')
    end=$(awk -v t="${target}" -v p="${MOTION_QC_POST}" 'BEGIN{printf "%.6f", t+p}')

    tshark -r "${ZIG_OUT}" \
        -Y 'frame.len==52 && wpan.src16==0x7995' \
        -T fields -e frame.time_epoch 2>/dev/null \
    | awk -v target="${target}" -v start="${start}" -v end="${end}" '
        BEGIN { best=1e99; signed=0 }
        NF && $1>=start && $1<=end {
            d=$1-target
            ad=(d<0 ? -d : d)
            if (ad < best) {
                best=ad
                signed=d
            }
        }
        END {
            if (best < 1e98)
                printf "%.6f,%.6f", signed, best
        }'
}

motion_trial_qc() {
    MOTION_QC_STATUS="NA"
    MOTION_QC_OK=0
    MOTION_QC_WARN=0

    [[ "${ID}" == E-M-* ]] || return 0

    MOTION_QC_STATUS="OK"
    echo "trial,motion_label_epoch,qc_window_start_epoch,qc_window_end_epoch,raw_52b_anchors,nearest_52b_delta_s,status" > "${MOTION_QC_OUT}"

    echo
    echo "── Motion-Trial-QC ──────────────────────────────────"
    echo "Fenster relativ zum manuellen Motion-Label: -${MOTION_QC_PRE}s / +${MOTION_QC_POST}s"
    echo "Regel: >=1 RAW-52B-Anker von 0x7995 = OK; 0 = WARN."

    local t label_ts start end count match nearest_delta status
    for ((t=1; t<=TRIALS; t++)); do
        label_ts=$(awk -F, -v t="${t}" '$3==t && $4=="motion"{print $5; exit}' "${LABELS}")

        if [ -z "${label_ts}" ]; then
            status="WARN"
            MOTION_QC_STATUS="WARN"
            MOTION_QC_WARN=$((MOTION_QC_WARN+1))
            echo "⚠️  Trial ${t}: Motion-Label fehlt."
            echo "${t},,,,,,WARN" >> "${MOTION_QC_OUT}"
            continue
        fi

        start=$(awk -v x="${label_ts}" -v p="${MOTION_QC_PRE}" 'BEGIN{printf "%.6f", x-p}')
        end=$(awk -v x="${label_ts}" -v p="${MOTION_QC_POST}" 'BEGIN{printf "%.6f", x+p}')

        count=$(tshark -r "${ZIG_OUT}" \
            -Y 'frame.len==52 && wpan.src16==0x7995' \
            -T fields -e frame.time_epoch 2>/dev/null \
            | awk -v a="${start}" -v b="${end}" '$1>=a && $1<=b{n++} END{print n+0}')

        match=$(nearest_motion_anchor_in_window "${label_ts}")
        nearest_delta=""
        [ -n "${match}" ] && nearest_delta="${match%,*}"

        if [ "${count}" -ge 1 ]; then
            status="OK"
            MOTION_QC_OK=$((MOTION_QC_OK+1))
            echo "✅ Trial ${t}: ${count} RAW-52B-Anker im QC-Fenster; nächster Δ=${nearest_delta:-NA}s."
        else
            status="WARN"
            MOTION_QC_STATUS="WARN"
            MOTION_QC_WARN=$((MOTION_QC_WARN+1))
            echo "⚠️  Trial ${t}: kein RAW-52B-Anker von 0x7995 im QC-Fenster."
            echo "    Nicht automatisch Eventverlust: offline mit API/ACK/Dedup prüfen."
        fi

        echo "${t},${label_ts},${start},${end},${count},${nearest_delta},${status}" >> "${MOTION_QC_OUT}"
    done

    echo "Motion-QC: ${MOTION_QC_STATUS} | OK=${MOTION_QC_OK}, WARN=${MOTION_QC_WARN}"
    echo "Detaildatei: ${MOTION_QC_OUT}"
}


qc() {
    local eth_pkts zig_pkts api_pkts eth_dur zig_dur diff status sensor_frames
    status="OK"

    window_trial_qc
    motion_trial_qc

    if [[ "${ID}" == E-W-* ]]; then
        if [ "${WINDOW_QC_STATUS}" = "FEHLER" ]; then
            status="FEHLER"
        elif [ "${WINDOW_QC_STATUS}" = "WARN" ]; then
            status="WARN"
        fi
    fi

    if [[ "${ID}" == E-M-* ]] && [ "${MOTION_QC_STATUS}" = "WARN" ]; then
        [ "${status}" = "OK" ] && status="WARN"
    fi
    eth_pkts=$(tshark -r "${ETH_OUT}" -T fields -e frame.number 2>/dev/null | wc -l); eth_pkts="${eth_pkts//[[:space:]]/}"
    zig_pkts=$(tshark -r "${ZIG_OUT}" -T fields -e frame.number 2>/dev/null | wc -l); zig_pkts="${zig_pkts//[[:space:]]/}"
    api_pkts=$(tshark -r "${ETH_OUT}" -Y "tcp.port==${API_PORT}" -T fields -e frame.number 2>/dev/null | wc -l); api_pkts="${api_pkts//[[:space:]]/}"
    # RAW-52B-Event-Anker zählen. Andere >=40-B-Frames wie APS-Acks,
    # Link Status, Check-ins, Route Requests oder IAS Reports gehören
    # ausdrücklich NICHT in diese QC-Zahl.
    if [ "${SENSOR}" = "beide" ]; then
        sensor_frames=$(tshark -r "${ZIG_OUT}" -Y "(wpan.src16==0x748c||wpan.src16==0x7995) && frame.len==52" -T fields -e frame.number 2>/dev/null | wc -l)
    else
        sensor_frames=$(tshark -r "${ZIG_OUT}" -Y "wpan.src16==${SENSOR} && frame.len==52" -T fields -e frame.number 2>/dev/null | wc -l)
    fi
    sensor_frames="${sensor_frames//[[:space:]]/}"

    echo
    echo "── Qualitätskontrolle ───────────────────────────────"
    echo "eth0-Pakete:        ${eth_pkts}"
    echo "Zigbee-Frames:      ${zig_pkts}"
    echo "RAW-52B-Anker:       ${sensor_frames}  (vor Retransmission-Dedup)"
    echo "Port-8444:          ${api_pkts}"

    [ -s "${ETH_OUT}" ] || { echo "❌ eth0-Datei leer."; status="FEHLER"; }
    [ -s "${ZIG_OUT}" ] || { echo "❌ Zigbee-Datei leer."; status="FEHLER"; }
    [ "${zig_pkts}" -ge "${MIN_ZIGBEE_FRAMES}" ] 2>/dev/null || {
        echo "⚠️  Sehr wenige Zigbee-Frames."
        [ "${status}" = "OK" ] && status="WARN"
    }

    if [ "${API_EXPECTED}" = "ON" ]  && [ "${api_pkts}" -eq 0 ]; then echo "❌ API sollte AN sein, Port 8444 fehlt."; status="FEHLER"; fi
    if [ "${API_EXPECTED}" = "OFF" ] && [ "${api_pkts}" -gt 0 ]; then echo "❌ API sollte AUS sein, Port 8444 vorhanden."; status="FEHLER"; fi

    # E-W: keine starre Gesamtzahl semantischer Anker mehr.
    #
    # Grund:
    # - ein geplanter 28-s-Hold kann wegen realer Eventzeit + Sensorlatenzen
    #   auf unterschiedliche Seiten der ~30-s-Restore-Grenze fallen;
    # - natürliche Erschütterungsmeldungen können in einzelnen Trials fehlen;
    # - RAW-Zählungen können durch Retransmissions erhöht sein.
    #
    # Daher ist die Gesamtzahl bei E-W rein deskriptiv. Die belastbare
    # Vollständigkeits-/Semantikprüfung erfolgt später nach Dedup + GT.
    local expected_raw_52b_anchors=0
    case "${ID}" in
        E-W-*)
            echo "E-W-Anker-QC:       RAW-Zahl nur deskriptiv; keine feste 4/6-Sollerwartung"
            ;;
        E-S-*)
            # Shock: nominal An + Restore/Aus -> ungefähr zwei 52B-Anker pro Trial.
            # Nur WARN-Heuristik; Ground Truth/Dedup bleiben maßgeblich.
            expected_raw_52b_anchors=$((TRIALS * 2))
            ;;
        E-M-*)
            # Motion: empirisch typischerweise zwei 52B-Bursts pro LatestMotion.
            # E-M-B run01 zeigt aber, dass 9 statt 10 RAW-Anker bei 5 realen
            # Motion-Ereignissen vorkommen können. Deshalb ausschließlich WARN.
            expected_raw_52b_anchors=$((TRIALS * 2))
            ;;
        *)
            expected_raw_52b_anchors=0
            ;;
    esac

    if [ "${expected_raw_52b_anchors}" -gt 0 ]; then
        echo "RAW-52B-Erwartung:   nominal ~${expected_raw_52b_anchors} Anker"
        echo "QC-Warnschwelle:     < ${expected_raw_52b_anchors} RAW-52B-Anker"

        if [ "${sensor_frames}" -lt "${expected_raw_52b_anchors}" ]; then
            echo "⚠️  Nur ${sensor_frames} RAW-52B-Anker; nominal erwartet ~${expected_raw_52b_anchors}."
            echo "    Nur WARN: offline pro Trial mit Ground Truth/ACK/Dedup prüfen."
            [ "${status}" = "OK" ] && status="WARN"
        fi
    fi

    eth_dur=$(tshark -r "${ETH_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1); eth_dur="${eth_dur:-0}"
    zig_dur=$(tshark -r "${ZIG_OUT}" -T fields -e frame.time_relative 2>/dev/null | tail -1); zig_dur="${zig_dur:-0}"
    diff=$(awk -v a="${eth_dur}" -v b="${zig_dur}" 'BEGIN{d=a-b; if(d<0)d=-d; printf "%.1f", d}')
    echo "Sync-Differenz:     ${diff} s"
    awk -v d="${diff}" -v t="${SYNC_TOLERANCE}" 'BEGIN{exit !(d>t)}' && { echo "⚠️  Sync > ${SYNC_TOLERANCE}s."; [ "${status}" = "OK" ] && status="WARN"; }

    echo
    echo "QC-Status: ${status}"
    echo "------------------------------------------------------"
    echo "id,run,eth_pkts,zigbee_frames,raw_52b_event_anchors,api8444_pkts,window_trial_qc,motion_trial_qc,status" > "${QC_OUT}"
    echo "${ID},${RUN},${eth_pkts},${zig_pkts},${sensor_frames},${api_pkts},${WINDOW_QC_STATUS:-NA},${MOTION_QC_STATUS:-NA},${status}" >> "${QC_OUT}"
}


# -------------------------------------------------------------------
# Hold-Zeit-Metadaten
# -------------------------------------------------------------------
# hold_plan.csv protokolliert:
#   - hold_planned_s
#   - hold_actual_capture_s = Differenz der manuellen Open/Close-Labels
#
# Für die spätere wissenschaftliche Auswertung soll zusätzlich aus
# labeled_events.csv die reale eventbasierte Hold-Zeit berechnet werden:
#   hold_actual_event_s = t(Fenster_Zu) - t(Fenster_Auf)
#
# Diese eventbasierte Ist-Zeit ist für Ablationen/Regressionen maßgeblich,
# insbesondere bei 28-s- und 40-s-Trials. So wird sichtbar, wenn ein
# nomineller 28-s-Trial tatsächlich über die Restore-Grenze kippt.
#
# Aus E-W-B run02 folgt ausdrücklich KEINE feste Zuordnung "28 s -> 4".
# Die relevante Reihenfolge hängt näherungsweise davon ab, ob
#   hold_actual_event_s > ~30 s + (delta_open_vibration - delta_close_vibration)
# gilt. Das ist Analyse-/QC-Wissen und wird NICHT als Capture-Sollwert oder
# Klassifikatorfeature fest verdrahtet.
#
# hold_actual_capture_s misst dagegen Label-zu-Label und enthält die
# menschliche Reaktionszeit. Es dient während der Aufnahme als QC-/Run-
# Metadatum, NICHT als endgültiger Sensor-Regressor.
#
# Der bestehende E-COMBI run01 hatte im bisherigen Skript explizit 10 s
# Hold-Zeit und kann deshalb behalten werden, sofern der Run vollständig ist.
# -------------------------------------------------------------------

# -------------------------------------------------------------------
# Inter-Trial-Gap-Metadaten
# -------------------------------------------------------------------
# gap_plan.csv protokolliert:
#
# bei E-W-*:
#   - gap_planned_s
#   - prev_window_close_label_epoch
#   - next_window_open_label_epoch
#   - gap_actual_capture_s
#
# bei E-S-*:
#   - gap_planned_s
#   - prev_shock_label_epoch
#   - next_shock_label_epoch
#   - gap_actual_capture_s
#
# bei E-M-*:
#   - gap_planned_s
#   - prev_motion_label_epoch
#   - next_motion_label_epoch
#   - gap_actual_capture_s
#
# bei E-COMBI:
#   - gap_planned_s
#   - prev_trial_end_label_epoch
#   - next_trial_start_label_epoch
#   - gap_actual_capture_s
#
# Für die spätere wissenschaftliche Auswertung zusätzlich eventbasiert aus
# labeled_events.csv / API-Ground-Truth ableiten. gap_actual_capture_s enthält
# die menschliche Bedien-/Reaktionszeit und ist Aufnahme-QC, kein
# standardmäßiges ML-Feature.
# -------------------------------------------------------------------

# -------------------------------------------------------------------
# ACK-/Sequenz-QC
# -------------------------------------------------------------------
# ACK-Zuordnung, Retransmission-Dedup und wpan_seq-Lückenanalyse werden
# bewusst OFFLINE aus dem vollständigen Zigbee-PCAP durchgeführt
# (prepare_zigbee / nachgelagerte QC) und nicht während der Aufnahme.
# So bleibt die Capture-Logik schlank und dieselbe QC kann rückwirkend auf
# alle bestehenden Runs angewendet werden. Eine ACK-Latenz >1 ms ist nach
# den bisherigen Runs ein sinnvoller WARN-Kandidat, aber kein Capture-Abbruch.
# -------------------------------------------------------------------

# -------------------------------------------------------------------
# Wissenschaftliche Einordnung der Zeitfeatures
# -------------------------------------------------------------------
# Die variable Inter-Trial-Pause soll künstliche Protokoll-Confounder
# sowohl bei Fenster- als auch bei Motion-Runs brechen.
#
# Kurze Abstände wie
#   Fenster_Auf -> Erschuetterung_An (~1.7-2.5 s)
#   Erschuetterung_An -> Erschuetterung_Aus (~30.006 s)
# sind beobachtete Geräte-/Sensorphysik und werden NICHT künstlich gejittert.
# -------------------------------------------------------------------

# ---------------- Main ----------------
[ "$#" -eq 2 ] || usage
ID="$1"; RUN="$2"
[[ "${RUN}" =~ ^[0-9]+$ ]] || { echo "❌ RUN muss eine Zahl sein."; exit 1; }

parse_id
set_window_hold_plan
set_window_gap_plan
set_shock_gap_plan
set_motion_gap_plan
set_combi_hold
set_combi_gap_plan

# Capture-Dauer strukturell aus dem geladenen Versuchsplan ableiten.
# Bestehende Typdauern bleiben als Untergrenze erhalten.
configure_timing_budget

RUN_PAD=$(printf "%02d" "${RUN}")
RUN_DIR="${OUT_ROOT}/${ID}/run${RUN_PAD}"
ETH_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ETH0.pcap"
ZIG_OUT="${RUN_DIR}/${ID}_run${RUN_PAD}_ZIGBEE.pcap"
LABELS="${RUN_DIR}/labels.csv"
HOLD_PLAN="${RUN_DIR}/hold_plan.csv"
GAP_PLAN="${RUN_DIR}/gap_plan.csv"
WINDOW_QC_OUT="${RUN_DIR}/window_trial_qc.csv"
MOTION_QC_OUT="${RUN_DIR}/motion_trial_qc.csv"
QC_OUT="${RUN_DIR}/qc.csv"
LONGPOLL_RUN_JSONL="${RUN_DIR}/longpoll_events.jsonl"
LONGPOLL_PROCESS_LOG="${RUN_DIR}/longpoll_process.log"

check_requirements

if [ -e "${ETH_OUT}" ] || [ -e "${ZIG_OUT}" ]; then
    echo "❌ Run existiert bereits: ${RUN_DIR}"
    echo "   Nichts wird überschrieben."
    exit 1
fi

print_setup
if [ "${PLAN_KIND}" = "GEN" ]; then
    echo
    echo "⚠️  GEN-HOLDOUT: Diese Aufnahme NICHT für Featureauswahl/Training verwenden."
    echo "    Erst nach Freeze von Pipeline, Features und Classifier auswerten."
fi
mkdir -p "${RUN_DIR}"

if [ "${API_EXPECTED}" = "ON" ]; then
    start_longpoll_client
fi

echo
read -rp "Setup korrekt eingestellt? ENTER für den API-Check: "
check_api_state "${API_EXPECTED}"
echo
read -rp "Alles bereit? ENTER startet JETZT die Aufnahme: "

start_capture
if [ "${ID}" = "E-COMBI" ]; then
    run_combi_sequence
else
    run_event_sequence
fi

# Für jeden Ereignistyp wird der definierte Mindest-Nachlauf aktiv garantiert.
# Ein zu knappes Capture ist damit ein harter Aufnahmefehler und kein stilles QC-Problem.
enforce_post_roll

wait_for_end
stop_longpoll_client
qc

echo
echo "============================================================"
echo "✅ ${ID} Run ${RUN_PAD} abgeschlossen"
echo "eth0:    ${ETH_OUT}"
echo "Zigbee:  ${ZIG_OUT}"
echo "Labels:  ${LABELS}"
if [ "${API_EXPECTED}" = "ON" ]; then
    echo "LongPoll: ${LONGPOLL_RUN_JSONL}"
fi
if [[ "${ID}" == E-W-* || "${ID}" == "E-COMBI" ]]; then
    echo "Hold:    ${HOLD_PLAN}"
fi
if [[ "${ID}" == E-W-* ]]; then
    echo "Gaps:    ${GAP_PLAN}"
    echo "Win-QC:  ${WINDOW_QC_OUT}"
elif [[ "${ID}" == E-S-* || "${ID}" == E-M-* || "${ID}" == "E-COMBI" ]]; then
    echo "Gaps:    ${GAP_PLAN}"
fi
if [[ "${ID}" == E-M-* ]]; then
    echo "Mot-QC:  ${MOTION_QC_OUT}"
fi
echo "QC:      ${QC_OUT}"
echo "============================================================"
