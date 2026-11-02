#!/usr/bin/env python3
"""Stufe 2, Teil A4: die Bewertungsreferenz - der Join beider Ground-Truth-Quellen.

Weder labels.csv noch der Long-Poll allein taugt als Referenz:

    events.csv      kennt die Absicht, ist aber unvollstaendig. In den
                    Fenster-Runs loest der Erschuetterungssensor 46-mal aus,
                    ohne dass eine Erschuetterung gelabelt wurde - richtig so,
                    denn die Versuchsperson hat das Fenster bedient und nicht
                    geruettelt.
    api_events.csv  ist vollstaendig, kennt aber die Absicht nicht. Es weiss
                    nicht, ob eine Erschuetterung gewollt war oder von der
                    Fensterbewegung kam.

Diese Datei fuehrt beide zusammen: eine Zeile je beobachtbarer Meldung, mit
der Handlung als zusaetzlicher Spalte, wo eine zugeordnet werden kann.
Siehe K26 in analysis_pipeline/prepare/notes_ground_truth.md.

MELDUNGSQUELLE je Run (Spalte reference_source):
    api      Long-Poll-Zustellung, ueberall wo der lokale API-Client lief
             (B/D). Unveraendert die Referenz dieser Runs.
    zigbee   aus dem entschluesselten Funkverkehr abgeleitet
             (build_zigbee_ground_truth.py), NUR in Runs ohne Long-Poll
             (A/C). Abgenommen gegen die API in allen 28 Referenzruns:
             251 von 254 1:1, Rest durch Counter-Luecken erklaert
             (analysis_pipeline/prepare/notes_zigbee_ground_truth.md).
    Ein Run hat immer genau eine Quelle. Die Zeitbasis unterscheidet sich:
    api = Zustellzeitpunkt, zigbee = Funkframe, im Mittel 0,107 s frueher
    (time_source).

Ausgabe unter pipeline_output/prepared/ground_truth/:
    eval_events.csv   eine Zeile je Sensormeldung, beide Ebenen als Spalten

Erledigt:
    Schritt 1   Join der beiden Quellen, eine Zeile je Sensormeldung
    Schritt 2   Episoden (onset/restore) und Herkunft je Erschuetterung
Die Sperrintervalle fuer die Nullverteilung baut build_busy_intervals.py.

WICHTIG: Diese Datei ist ausschliesslich Bewertungsreferenz. Der Detektor
darf keine ihrer Spalten lesen.
"""

from __future__ import annotations

import collections
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FF2_BEDINGUNGEN, PREPARED_DIR, ensure_dirs

NS = 1_000_000_000
# FF2-Bestaetigungslaeufe (E7 seit 21.10.2026, E1 vorbereitet 01.11.2026): Die Referenz
# dieser Runs kommt aus dem entschluesselten Zigbee-Verkehr, obwohl der Long-Poll-Client
# lief, weil die API-Zustellung im Abonnementverfall bzw. Client-Stopp absichtlich fehlt.
# api_events.csv bleibt fuer sie die getrennte Zustellreferenz.
ZIGBEE_REFERENZ = FF2_BEDINGUNGEN

GT_DIR = PREPARED_DIR / "ground_truth"
EVENTS_CSV = GT_DIR / "events.csv"
API_EVENTS_CSV = GT_DIR / "api_events.csv"
ZIGBEE_EVENTS_CSV = GT_DIR / "zigbee_events.csv"
RUN_GT_CSV = GT_DIR / "run_gt.csv"
EVAL_EVENTS_CSV = GT_DIR / "eval_events.csv"

# Meldungsebene: welcher Dienst gehoert zu welcher Klasse (Stufe 1).
REPORT_LEVEL = {
    "ShutterContact":  "contact",
    "VibrationSensor": "vibration",
    "LatestMotion":    "motion",
}

# Handlungsebene: welche Meldung kann zu welcher gelabelten Handlung gehoeren.
# NO_VIBRATION fehlt bewusst - das ist keine Handlung, sondern der ablaufende
# 30-Sekunden-Timer des Sensors.
ACTION_OF_REPORT = {
    ("ShutterContact",  "OPEN"):               "window_open",
    ("ShutterContact",  "CLOSED"):             "window_close",
    ("LatestMotion",    "MOTION"):             "motion",
    ("VibrationSensor", "VIBRATION_DETECTED"): "shock",
}

# Ein Label gilt als zu einer Meldung gehoerig, wenn es zeitlich naeher liegt.
# Gemessene Maximalabstaende: motion 7,5 s, window 3,3 s, shock 8,6 s. Der
# Label-Zeitstempel wurde von Hand gesetzt und streut in beide Richtungen -
# die Meldung kann also auch vor dem Label liegen.
MATCH_TOLERANCE_S = 15.0

# Eine Erschuetterung gilt als von einer Fensterbewegung ausgeloest, wenn ihr
# innerhalb dieser Zeit eine Kontaktmeldung vorausgeht.
#
# Begruendung aus der Messung (Stand 28.09., beide Meldungsquellen): von den
# 130 Erschuetterungen haben 80 eine Kontaktmeldung davor, alle im Bereich
# 1,25 bis 3,25 s. Die uebrigen 50 stehen in Runs, die ueberhaupt keine
# Kontaktmeldung enthalten (E-S-*). Zwischen 3,25 s und "gar kein Kontakt im
# ganzen Run" liegt keine einzige Beobachtung - die Schwelle steht also in
# einer sehr breiten Luecke.
#
# Gegenprobe: die so bestimmte Herkunft trifft die Labelaufteilung exakt.
# Alle 50 Erschuetterungen ohne Kontakt davor sind gelabelt, alle 80 mit
# Kontakt davor sind es nicht.
COUPLING_WINDOW_S = 5.0

# Klassen der Handlungsebene. shock_standalone ist die gewollte Erschuetterung,
# shock_from_open / shock_from_close sind Nebenwirkungen einer Fensterbewegung
# (K25/K26). Die Rueckstellung bekommt KEINE eigene Klasse - sie traegt die
# Klasse ihrer Episode und wird ueber event_role unterschieden.
EVENT_CLASSES = ["window_open", "window_close", "motion",
                 "shock_standalone", "shock_from_open", "shock_from_close"]


def utc_text(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def match_labels(reports: list[dict], labels: list[dict]) -> dict[int, dict]:
    """Ordnet Meldungen und Labels eines Runs einander zu.

    Beide Seiten duerfen hoechstens einmal verwendet werden. Zugeordnet wird
    gierig nach dem kleinsten Zeitabstand: das engste Paar zuerst, dann das
    naechstengste unter den noch freien. Das ist stabiler als "jedes Label
    nimmt sich die naechste Meldung", weil dort zwei Labels dieselbe Meldung
    beanspruchen koennen.

    Rueckgabe: Index der Meldung -> Label-Zeile.
    """
    paare = []
    for i, report in enumerate(reports):
        ##api action
        action = ACTION_OF_REPORT.get((report["service"], report["state_value"]))
        if action is None:
            continue
        for j, label in enumerate(labels):
            ## api action mit label action vgl
            if label["action"] != action:
                continue
            delta = (int(report["received_epoch_ns"]) - int(label["epoch_ns"])) / NS
            if abs(delta) <= MATCH_TOLERANCE_S:
                paare.append((abs(delta), i, j))

    paare.sort()
    belegt_report: set[int] = set()
    belegt_label: set[int] = set()
    zuordnung: dict[int, dict] = {}
    for _, i, j in paare:
        if i in belegt_report or j in belegt_label:
            continue
        belegt_report.add(i)
        belegt_label.add(j)
        zuordnung[i] = labels[j]
    return zuordnung


def classify_episodes(reports: list[dict]) -> list[dict]:
    """Bestimmt je Meldung eines Runs Episode, Rolle und Klasse.

    Episode: eine VIBRATION_DETECTED und die dazugehoerige NO_VIBRATION sind
    zwei Zeilen desselben Vorgangs und teilen sich eine episode_id. Kontakt-
    und Bewegungsmeldungen sind je eine Episode fuer sich (event_role
    "single").

    Klasse: eine Erschuetterung heisst shock_standalone, wenn ihr keine
    Kontaktmeldung vorausgeht, sonst shock_from_open bzw. shock_from_close -
    je nachdem, in welchen Zustand der Fensterkontakt zuletzt gewechselt ist.
    Die Rueckstellung erbt die Klasse ihrer Episode.

    Erwartet nach Zeit sortierte Meldungen eines einzelnen Runs.
    Ergibt je Meldung ein dict mit den fuenf neuen Spalten.
    """
    letzter_kontakt: tuple[int, str] | None = None   # (Zeit, OPEN/CLOSED)
    offene_episode: dict | None = None               # die noch nicht zurueckgestellte
    zaehler = 0
    ergebnis = []

    for report in reports:
        service, state = report["service"], report["state_value"]
        t = int(report["received_epoch_ns"])
        feld = {"episode_id": "", "event_role": "", "event_class": "",
                "prev_contact_state": "", "prev_contact_delta_s": ""}

        if service == "ShutterContact":
            letzter_kontakt = (t, state)
            zaehler += 1
            feld.update(episode_id=zaehler, event_role="single",
                        event_class="window_open" if state == "OPEN" else "window_close")

        elif service == "LatestMotion":
            zaehler += 1
            feld.update(episode_id=zaehler, event_role="single", event_class="motion")

        elif service == "VibrationSensor" and state == "VIBRATION_DETECTED":
            zaehler += 1
            # Herkunft: gab es kurz davor einen Kontaktwechsel?
            if letzter_kontakt and (t - letzter_kontakt[0]) / NS <= COUPLING_WINDOW_S:
                delta = (t - letzter_kontakt[0]) / NS
                klasse = ("shock_from_open" if letzter_kontakt[1] == "OPEN"
                          else "shock_from_close")
                feld.update(prev_contact_state=letzter_kontakt[1],
                            prev_contact_delta_s=round(delta, 3))
            else:
                klasse = "shock_standalone"
            feld.update(episode_id=zaehler, event_role="onset", event_class=klasse)
            offene_episode = feld

        elif service == "VibrationSensor" and state == "NO_VIBRATION":
            # Die Rueckstellung gehoert zur zuletzt geoeffneten Episode und
            # erbt deren Klasse. Ohne offene Episode bleibt sie unzugeordnet -
            # das waere ein Datenfehler und faellt in der Invariantenpruefung auf.
            if offene_episode is not None:
                feld.update(episode_id=offene_episode["episode_id"],
                            event_role="restore",
                            event_class=offene_episode["event_class"])
                offene_episode = None
            else:
                feld.update(event_role="restore")

        ergebnis.append(feld)
    return ergebnis


def load_reports() -> dict[tuple[str, str], list[dict]]:
    """Sensormeldungen je Run aus genau einer Quelle (siehe Kopf).

    Die Zigbee-Zeilen werden auf die Spalten der API-Zeilen abgebildet, damit
    Zuordnung, Episoden und Herkunft fuer beide Quellen derselbe Code sind.
    """
    # Nur Sensormeldungen sind beobachtbare Ereignisse. System- und
    # unbekannte Meldungen bleiben draussen; sie sind in api_events.csv
    # dokumentiert und dienen der Erklaerung von Detektor-Treffern (K21).
    per_run: dict[tuple[str, str], list[dict]] = collections.defaultdict(list)
    for a in read_csv(API_EVENTS_CSV):
        if a["kind"] == "sensor_report" and a["condition"] not in ZIGBEE_REFERENZ:
            per_run[(a["condition"], a["run"])].append(
                {**a, "reference_source": "api", "time_source": "longpoll_delivery"})

    mit_api = {(r["condition"], r["run"]) for r in read_csv(RUN_GT_CSV)
               if str(r["has_longpoll_gt"]).strip().lower() == "true"
               and r["condition"] not in ZIGBEE_REFERENZ}
    for z in read_csv(ZIGBEE_EVENTS_CSV):
        key = (z["condition"], z["run"])
        if z["kind"] != "sensor_report" or key in mit_api:
            continue
        per_run[key].append({
            "group": z["group"], "condition": z["condition"], "run": z["run"],
            "service": z["service"], "state_value": z["state_value"],
            "received_epoch_ns": z["frame_epoch_ns"], "device_event_utc": "",
            "in_valid_window": z["in_valid_window"],
            "reference_source": "zigbee", "time_source": "zigbee_frame",
        })

    for key, reports in per_run.items():
        quellen = {r["reference_source"] for r in reports}
        if len(quellen) > 1:
            raise SystemExit(f"{key[0]}/{key[1]}: Meldungen aus mehreren Quellen {quellen}")
    return per_run


def build() -> list[dict]:
    labels = [e for e in read_csv(EVENTS_CSV) if e["kind"] == "sensor_event"]
    reports_per_run = load_reports()
    labels_per_run = collections.defaultdict(list)
    for e in labels:
        labels_per_run[(e["condition"], e["run"])].append(e)

    zeilen = []
    for key in sorted(reports_per_run):
        reports = sorted(reports_per_run[key], key=lambda a: int(a["received_epoch_ns"]))
        zuordnung = match_labels(reports, labels_per_run.get(key, []))
        episoden = classify_episodes(reports)

        for i, report in enumerate(reports):
            label = zuordnung.get(i)
            epoch_ns = int(report["received_epoch_ns"])

            zeilen.append({
                "group": report["group"],
                "condition": report["condition"],
                "run": report["run"],
                "event_id": f"{key[0]}_{key[1]}_{i + 1:04d}",

                # --- Meldungsebene (Stufe 1) ---------------------------------
                "service": report["service"],
                "state": report["state_value"],
                "report_level": REPORT_LEVEL.get(report["service"], "unknown"),

                # --- Episode und Herkunft (Schritt 2) ------------------------
                # episode_id ist nur innerhalb eines Runs eindeutig.
                "episode_id": (f"{key[0]}_{key[1]}_e{episoden[i]['episode_id']:04d}"
                               if episoden[i]["episode_id"] != "" else ""),
                "event_role": episoden[i]["event_role"],
                "event_class": episoden[i]["event_class"],
                "prev_contact_state": episoden[i]["prev_contact_state"],
                "prev_contact_delta_s": episoden[i]["prev_contact_delta_s"],

                # Quelle api: einheitlich der Zustellzeitpunkt des Long-Polls.
                # Er liegt 0,116-0,626 s nach dem Geraeteereignis (gemessen an
                # den 34 LatestMotion, dem einzigen Dienst mit
                # Geraetezeitstempel). Innerhalb eines Runs bleibt die
                # Referenzzeit fuer alle Klassen dieselbe Groesse, damit kein
                # Dienst systematisch frueher datiert ist. Quelle zigbee: der
                # Funkframe selbst (time_source).
                "event_epoch_ns": epoch_ns,
                "event_utc": utc_text(epoch_ns),
                "time_source": report["time_source"],
                "reference_source": report["reference_source"],
                "device_event_utc": report["device_event_utc"],

                # --- Handlungsebene (Stufe 2) --------------------------------
                "label_action": label["action"] if label else "",
                "label_trial": label["trial"] if label else "",
                "label_epoch_ns": label["epoch_ns"] if label else "",
                "match_delta_s": (round((epoch_ns - int(label["epoch_ns"])) / NS, 3)
                                  if label else ""),
                "origin": "labeled" if label else "unlabeled",

                "in_valid_window": report["in_valid_window"],
            })
    return zeilen


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    ensure_dirs()
    GT_DIR.mkdir(parents=True, exist_ok=True)
    rows = build()
    write_csv(EVAL_EVENTS_CSV, rows)

    print(f"{EVAL_EVENTS_CSV}: {len(rows)} Zeilen")
    per_level = collections.Counter(r["report_level"] for r in rows)
    per_origin = collections.Counter(r["origin"] for r in rows)
    print("   Meldungsebene:", dict(sorted(per_level.items())))
    print("   Herkunft     :", dict(sorted(per_origin.items())))
    per_source = collections.Counter(r["reference_source"] for r in rows)
    runs_source = collections.Counter(
        s for s, _ in {(r["reference_source"], (r["condition"], r["run"])) for r in rows})
    print("   Quelle       :", {s: f"{n} Zeilen / {runs_source[s]} Runs"
                                for s, n in sorted(per_source.items())})
    print("\n   Meldungsebene x Herkunft:")
    kreuz = collections.Counter((r["report_level"], r["state"], r["origin"]) for r in rows)
    for (lvl, state, origin), n in sorted(kreuz.items()):
        print(f"      {lvl:<10}{state:<20}{origin:<11}{n:>4}")

    print("\n   Handlungsebene (event_class x event_role):")
    print(f"      {'Klasse':<20}{'single':>8}{'onset':>7}{'restore':>9}{'Summe':>7}   gelabelt")
    for klasse in EVENT_CLASSES:
        teil = [r for r in rows if r["event_class"] == klasse]
        rollen = collections.Counter(r["event_role"] for r in teil)
        gel = sum(1 for r in teil if r["origin"] == "labeled")
        print(f"      {klasse:<20}{rollen['single']:>8}{rollen['onset']:>7}"
              f"{rollen['restore']:>9}{len(teil):>7}{gel:>11}")

    deltas = [float(r["prev_contact_delta_s"]) for r in rows if r["prev_contact_delta_s"] != ""]
    if deltas:
        print(f"\n   Abstand Kontaktmeldung -> Erschuetterung: n={len(deltas)}  "
              f"{min(deltas):.2f} bis {max(deltas):.2f} s  (Schwelle {COUPLING_WINDOW_S} s)")


if __name__ == "__main__":
    main()
