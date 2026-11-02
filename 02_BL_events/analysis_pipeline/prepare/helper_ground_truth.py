#!/usr/bin/env python3
"""Invariantenpruefung der Ground-Truth-Aufbereitung (Stufe 2, Teil A2 + A3).

Eine Invariante ist eine Aussage, die immer gelten muss. Verletzte Invarianten
zeigen Fehler, die kein Absturz sichtbar macht - falsch gezaehlte Zeilen,
verlorene Datensaetze, inkonsistente Spalten.

Wichtig: mehrere Pruefungen rechnen gegen die ROHDATEN (labels.csv, JSONL) und
nicht gegen die erzeugten CSVs. Nur so ist es eine Pruefung und keine
Selbstbestaetigung.

Das Skript schreibt nichts und endet mit Code 1, wenn eine Invariante
verletzt ist.
"""

from __future__ import annotations

import collections
import csv
import glob
import json
import os
import re
import statistics
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import DATASET_ROOT, EXTRACTED_ZIGBEE_DIR, PREPARED_DIR

NS = 10 ** 9
GT_DIR = PREPARED_DIR / "ground_truth"

ACTIONS = ["window_open", "window_close", "motion", "shock",
           "app_open", "app_close"]
SERVICES = ["ShutterContact", "VibrationSensor", "LatestMotion",
            "SoftwareUpdate", "BatteryLevel", "featureToggles"]   # featureToggles seit 01.11.2026 (E-V-B run03), wie build_api_ground_truth.SYSTEM_SERVICES

# Margins stehen auf 3 Nachkommastellen in der CSV, valid_duration_s auf 6.
# Zwei unabhaengige Rundungen ergeben bis zu 1 ms Abweichung - eine engere
# Toleranz wuerde Rundung als Fehler melden.
ROUNDING_TOLERANCE_S = 1e-3

_failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK    ' if ok else 'FEHLER'}  {name}" + (f"   {detail}" if detail else ""))
    if not ok:
        _failures.append(name)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def run_key_from_path(path: str) -> tuple[str, str]:
    """(condition, run) aus dataset/<group>/<condition>/<run>/<datei>."""
    parts = os.path.dirname(path).split(os.sep)
    return parts[-2], parts[-1]


def api_client_erwartet(condition: str) -> bool:
    """Konfiguration aus dem Bedingungsnamen: letzter Buchstabe vor einem
    etwaigen -GEN; B-LONG, B-SESSION und E-COMBI laufen mit API-Client (B/D),
    B-LONG-A ohne (A)."""
    if condition in ("B-LONG", "B-SESSION", "E-COMBI"):
        return True
    if condition == "B-LONG-A":
        return False
    teile = condition.split("-")
    cfg = teile[2] if len(teile) >= 3 else teile[1]
    return cfg in ("B", "D")


UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


# ---------------------------------------------------------------------------
# Labels-Ground-Truth
# ---------------------------------------------------------------------------

def check_labels(run_index: dict) -> None:
    events = read_csv(GT_DIR / "events.csv")
    run_gt = read_csv(GT_DIR / "run_gt.csv")

    # I1: gegen die Rohdaten. 32 Runs x 2 Capture-Marker = 64 Zeilen, die
    # bewusst nicht als Ereignis gelten.
    raw = markers = empty_epoch = 0
    runs_with_labels = set()
    source = collections.defaultdict(list)

    for path in sorted(glob.glob(str(DATASET_ROOT / "*/*/*/labels.csv"))):
        key = run_key_from_path(path)
        runs_with_labels.add(key)
        with open(path, encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                raw += 1
                if row.get("action") in ("capture_start", "capture_end"):
                    markers += 1
                elif not row.get("epoch"):
                    empty_epoch += 1
                else:
                    source[key].append((row["action"], int(Decimal(row["epoch"]) * NS)))

    check("I1 Labelzeilen = Ereignisse + Marker + leere epoch",
          raw == len(events) + markers + empty_epoch,
          f"{raw} = {len(events)} + {markers} + {empty_epoch}")

    per_run = collections.Counter((e["condition"], e["run"]) for e in events)

    check("I2 n_sensor_events + n_context_markers == Zeilen je Run",
          all(int(r["n_sensor_events"]) + int(r["n_context_markers"])
              == per_run.get((r["condition"], r["run"]), 0) for r in run_gt))

    check("I3 Summe n_<aktion> == Kategoriesumme",
          all(sum(int(r["n_" + a]) for a in ACTIONS)
              == int(r["n_sensor_events"]) + int(r["n_context_markers"])
              for r in run_gt))

    missing = sorted({(e["condition"], e["run"]) for e in events} - set(run_index))
    check("I4 alle Ereignis-Runs stehen im run_index", not missing, str(missing))

    # I5: die beiden Abstaende muessen die Fensterlaenge ergeben.
    worst = 0.0
    without_window = 0
    for e in events:
        if e["margin_start_s"] == "":
            without_window += 1
            continue
        duration = float(run_index[(e["condition"], e["run"])]["valid_duration_s"])
        worst = max(worst, abs(float(e["margin_start_s"])
                               + float(e["margin_end_s"]) - duration))
    check("I5 margin_start + margin_end == valid_duration_s",
          without_window == 0 and worst < ROUNDING_TOLERANCE_S,
          f"groesste Abweichung {worst * 1e3:.3f} ms, ohne Fenster {without_window}")

    check("I6 in_valid_window == (beide Abstaende >= 0)",
          all((e["in_valid_window"] == "True")
              == (float(e["margin_start_s"]) >= 0 and float(e["margin_end_s"]) >= 0)
              for e in events if e["margin_start_s"] != ""))

    # I7: jeder Zeitstempel muss exakt aus der Quelle stammen.
    mismatched = [(e["condition"], e["run"], e["action"]) for e in events
                  if (e["action"], int(e["epoch_ns"]))
                  not in source.get((e["condition"], e["run"]), [])]
    check("I7 epoch_ns exakt aus labels.csv reproduzierbar",
          not mismatched, str(mismatched[:3]))

    check("I8 run_gt deckt genau die Runs mit labels.csv",
          {(r["condition"], r["run"]) for r in run_gt} == runs_with_labels,
          f"{len(run_gt)} vs {len(runs_with_labels)}")

    # I9: unterscheidet "geprueft und in Ordnung" von "nicht pruefbar".
    no_window = [(r["condition"], r["run"]) for r in run_gt
                 if r["min_margin_s"] == ""
                 and int(r["n_sensor_events"]) + int(r["n_context_markers"]) > 0]
    check("I9 jeder Run mit Ereignissen hat ein Gueltigkeitsfenster",
          not no_window, str(no_window))

    duplicates = [k for k, v in collections.Counter(
        (e["condition"], e["run"], e["action"], e["epoch_ns"]) for e in events
    ).items() if v > 1]
    check("I10 keine doppelten Ereignisse", not duplicates, str(duplicates))

    # I11: Long-Poll-Referenz liegt genau in den Konfigurationen mit aktivem
    # API-Client (B und D laut Versuchsplan, Kapitel 4) vor; die Konfiguration
    # steckt im Bedingungsnamen.
    falsch = [f"{r['condition']}/{r['run']}" for r in run_gt
              if (str(r['has_longpoll_gt']).lower() == 'true') != api_client_erwartet(r['condition'])]
    check("I11 Long-Poll-Referenz genau in den Konfigurationen B und D", not falsch, str(falsch[:5]))


# ---------------------------------------------------------------------------
# API-Ground-Truth
# ---------------------------------------------------------------------------

def check_api(run_index: dict) -> None:
    api = read_csv(GT_DIR / "api_events.csv")
    api_run_gt = read_csv(GT_DIR / "api_run_gt.csv")

    # J1: unabhaengige Nachzaehlung der gemeldeten Objekte in den JSONL.
    raw = lines = 0
    runs_with_jsonl = set()
    precision = collections.Counter()

    for path in sorted(glob.glob(str(DATASET_ROOT / "*/*/*/longpoll_events*.jsonl"))):
        runs_with_jsonl.add(run_key_from_path(path))
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                lines += 1
                row = json.loads(line)
                for response in row.get("response", []):
                    for _ in response.get("result", []) or []:
                        raw += 1
                        # Wie viele Nachkommastellen traegt der Zeitstempel
                        # wirklich? Er steht als Fliesskommazahl im JSON.
                        precision[len(repr(row["received_epoch"]).split(".")[-1])] += 1

    check("J1 Zeilen in api_events.csv == result-Objekte in den JSONL",
          raw == len(api), f"{raw} = {len(api)} (aus {lines} JSONL-Zeilen)")

    check("J2 api_run_gt deckt genau die Runs mit JSONL",
          {(r["condition"], r["run"]) for r in api_run_gt} == runs_with_jsonl,
          f"{len(api_run_gt)} vs {len(runs_with_jsonl)}")

    per_run = collections.Counter((a["condition"], a["run"]) for a in api)
    check("J3 n_api_events == Zeilen je Run",
          all(int(r["n_api_events"]) == per_run.get((r["condition"], r["run"]), 0)
              for r in api_run_gt))

    check("J4 sensor + system + unknown == n_api_events",
          all(int(r["n_sensor_reports"]) + int(r["n_system_messages"])
              + int(r["n_unknown"]) == int(r["n_api_events"]) for r in api_run_gt))

    check("J5 Summe Dienstspalten + unknown == n_api_events",
          all(sum(int(r["n_" + s]) for s in SERVICES) + int(r["n_unknown"])
              == int(r["n_api_events"]) for r in api_run_gt))

    worst = 0.0
    without_window = 0
    for a in api:
        if a["margin_start_s"] == "":
            without_window += 1
            continue
        duration = float(run_index[(a["condition"], a["run"])]["valid_duration_s"])
        worst = max(worst, abs(float(a["margin_start_s"])
                               + float(a["margin_end_s"]) - duration))
    check("J6 margin_start + margin_end == valid_duration_s",
          without_window == 0 and worst < ROUNDING_TOLERANCE_S,
          f"groesste Abweichung {worst * 1e3:.3f} ms, ohne Fenster {without_window}")

    check("J7 in_valid_window == (beide Abstaende >= 0)",
          all((a["in_valid_window"] == "True")
              == (float(a["margin_start_s"]) >= 0 and float(a["margin_end_s"]) >= 0)
              for a in api if a["margin_start_s"] != ""))

    duplicates = [k for k, v in collections.Counter(
        (a["condition"], a["run"], a["service"], a["state_value"],
         a["received_epoch_ns"]) for a in api
    ).items() if v > 1]
    check("J8 keine identischen Doppelmeldungen", not duplicates, str(duplicates))

    # J9/J10: inhaltliche Pruefung. Ein Kontakt kann nicht zweimal
    # hintereinander OPEN melden - die API meldet Zustandsaenderungen.
    for service, name in (("ShutterContact", "J9 ShutterContact alterniert"),
                          ("VibrationSensor", "J10 VibrationSensor alterniert")):
        bad = []
        for key in sorted({(a["condition"], a["run"]) for a in api}):
            sequence = [a["state_value"] for a in
                        sorted(api, key=lambda x: int(x["received_epoch_ns"]))
                        if (a["condition"], a["run"]) == key and a["service"] == service]
            if any(x == y for x, y in zip(sequence, sequence[1:])):
                bad.append(key)
        check(name, not bad, str(bad))

    # J11: geschlossene Dienstliste. Jede Kennung ist Sensor- oder Systemdienst
    # oder eine UUID (geraetespezifische Kennung, kind = unknown).
    fremd = sorted({a["service"] for a in api
                    if a["service"] not in SERVICES and not UUID_RE.match(a["service"])})
    check("J11 jede Dienstkennung ist Sensor-, Systemdienst oder UUID", not fremd, str(fremd))

    # J12: die unbekannten Meldungen liegen zeitlich an einer Systemmeldung
    # (B-LONG: Firmwareaktualisierung) oder an einem app_open-Marker (B-SESSION).
    events = read_csv(GT_DIR / "events.csv")
    app_open = collections.defaultdict(list)
    for e in events:
        if e["action"] == "app_open":
            app_open[(e["condition"], e["run"])].append(int(e["epoch_ns"]))
    system = collections.defaultdict(list)
    for a in api:
        if a["kind"] == "system_message":
            system[(a["condition"], a["run"])].append(int(a["received_epoch_ns"]))
    # Das JSONL-Objekt jeder unbekannten Meldung (ueber Zeit und id wiedergefunden, iter_results
    # aus dem Builder) liefert den @type. 'featuresToggles' ist ein Konfigurationsobjekt der
    # Zentrale ohne Sensorbezug, das erstmals in E-V-B run03 (29.10.2026) ohne benachbarte
    # Systemmeldung auftrat; es wird wie eine Systemmeldung behandelt (J12 ohne Zeitbezug).
    from prepare.build_api_ground_truth import iter_results
    KONTROLLER_OBJEKTE = ("message", "client", "featuresToggles")

    def jsonl_objekt(a: dict) -> list:
        pfade = DATASET_ROOT.glob(f"*/{a['condition']}/{a['run']}/longpoll_events*.jsonl")
        return [item for p in pfade for received, item in iter_results(p)
                if item.get("id") == a["service"]
                and int(Decimal(str(received)) * NS) == int(a["received_epoch_ns"])]

    objekt = {}
    for a in api:
        if a["kind"] == "unknown":
            objekt[(a["condition"], a["run"], a["service"], a["received_epoch_ns"])] = jsonl_objekt(a)
    ohne_bezug = []
    for a in api:
        if a["kind"] != "unknown":
            continue
        key, t = (a["condition"], a["run"]), int(a["received_epoch_ns"])
        treffer = objekt[(a["condition"], a["run"], a["service"], a["received_epoch_ns"])]
        if len(treffer) == 1 and treffer[0].get("@type", "") == "featuresToggles":
            print(f"   INFO  unbekannte Meldung {key[0]}/{key[1]}: featuresToggles (Konfigurationsobjekt der Zentrale, ohne Zeitbezug)")
            continue
        nahe_system = any(0 <= (t - s) / NS <= 2 for s in system[key])
        nahe_app = any(0 <= (t - o) / NS <= 10 for o in app_open[key])
        if not (nahe_system or nahe_app):
            ohne_bezug.append(f"{key[0]}/{key[1]} {a['service'][:8]}")
        else:
            bezug = (f"{min((t - s) / NS for s in system[key] if t >= s):.1f} s nach Systemmeldung"
                     if nahe_system else f"{min((t - o) / NS for o in app_open[key] if t >= o):.1f} s nach app_open")
            print(f"   INFO  unbekannte Meldung {key[0]}/{key[1]}: {bezug}")
    check("J12 jede unbekannte Meldung liegt <= 2 s nach einer Systemmeldung oder <= 10 s nach app_open (featuresToggles ausgenommen)",
          not ohne_bezug, str(ohne_bezug))

    # J13: nur LatestMotion traegt den Ereigniszeitpunkt der Zentrale, und die
    # Zustellung liegt stets danach.
    mit_zeit = [a for a in api if a["device_event_utc"]]
    verzug = [int(a["received_epoch_ns"]) / NS
              - datetime.fromisoformat(a["device_event_utc"].replace("Z", "+00:00")).timestamp()
              for a in mit_zeit]
    check("J13 Ereigniszeit der Zentrale nur bei LatestMotion, Zustellung stets danach",
          all(a["service"] == "LatestMotion" for a in mit_zeit) and all(v > 0 for v in verzug),
          f"{sorted({a['service'] for a in mit_zeit})}, kleinster Verzug {min(verzug) if verzug else float('nan'):.3f} s")

    # J14: die unbekannten Meldungen sind Nachrichten-, Client- oder Konfigurationsobjekte
    # (featuresToggles) der Zentrale, kein DeviceServiceData eines Sensors.
    sensor_geraete = {a["device_id"] for a in api
                      if a["kind"] == "sensor_report" and a["device_id"]}
    typen, fehl = collections.Counter(), []
    for a in api:
        if a["kind"] != "unknown":
            continue
        treffer = objekt[(a["condition"], a["run"], a["service"], a["received_epoch_ns"])]
        if len(treffer) != 1:
            fehl.append(f"{a['condition']}/{a['run']} {a['service'][:8]}: {len(treffer)} Treffer")
            continue
        typ = treffer[0].get("@type", "")
        typen[typ] += 1
        if typ not in KONTROLLER_OBJEKTE or treffer[0].get("deviceId", "") in sensor_geraete:
            fehl.append(f"{a['condition']}/{a['run']} {a['service'][:8]}: @type={typ}")
    check("J14 jede unbekannte Meldung ist ein message-, client- oder featuresToggles-Objekt ohne Sensorbezug",
          not fehl, f"{dict(typen)}" + (f" {fehl}" if fehl else ""))

    print(f"\nNachkommastellen von received_epoch im JSON: "
          f"{dict(sorted(precision.items()))}")
    print("  -> die ns-Spalte ist aufgefuellt, die Quelle traegt hoechstens 100 ns. "
          "Die Zustellverzoegerung (siehe Teil 2) liegt um Groessenordnungen darueber.")


# ===========================================================================
# Teil 2: Kennzahlen
#
# Reproduziert alle Zahlen, die in notes_ground_truth.md und
# notes_api_ground_truth.md stehen. Der Teil prueft nichts, er rechnet die
# berichteten Werte neu aus - damit die Notizen belegt sind und nicht
# irgendwann von den Daten abweichen.
# ===========================================================================

SENSOR_ACTIONS = ["motion", "window_open", "window_close", "shock"]
CONTEXT_ACTIONS = ["app_open", "app_close"]

# Zuordnung Handlung -> API-Meldung, fuer das Verhaeltnis Labels : Meldungen.
SENSOR_SERVICES = ["ShutterContact", "VibrationSensor", "LatestMotion"]


def report_labels(run_index: dict) -> None:
    events = read_csv(GT_DIR / "events.csv")
    run_gt = read_csv(GT_DIR / "run_gt.csv")
    sensor = [e for e in events if e["kind"] == "sensor_event"]
    context = [e for e in events if e["kind"] == "context_marker"]

    print(f"\nUmfang: {len(sensor)} Sensorereignisse, {len(context)} Kontextmarker"
          f"   -> \\NSensorereignisse, \\NKontextmarker (alle {len(run_gt)} Aufnahmen inkl. GEN/COMBI)")
    counts = collections.Counter(e["action"] for e in events)
    for action in SENSOR_ACTIONS + CONTEXT_ACTIONS:
        print(f"   {action:<14}{counts.get(action, 0):>4}")

    print("\nVerteilung ueber die Bedingungen:")
    per = collections.defaultdict(collections.Counter)
    for e in events:
        per[e["condition"]][e["action"]] += 1
    for condition in sorted(per):
        detail = "  ".join(f"{v}x {k}" for k, v in sorted(per[condition].items()))
        print(f"   {condition:<12}{detail}")

    empty = [(r["condition"], r["run"]) for r in run_gt
             if int(r["n_sensor_events"]) + int(r["n_context_markers"]) == 0]
    print(f"\nRuns ohne Ereignisse: {len(empty)}")
    print(f"   {', '.join(c + '/' + r for c, r in empty)}")

    starts = [float(e["margin_start_s"]) for e in events if e["margin_start_s"] != ""]
    ends = [float(e["margin_end_s"]) for e in events if e["margin_end_s"] != ""]
    outside = sum(int(r["n_outside_window"]) for r in run_gt)
    print(f"\nFensterpruefung:")
    print(f"   ausserhalb des Gueltigkeitsfensters   {outside} von {len(events)}")
    print(f"   kleinster Abstand zum Fensteranfang   {min(starts):.1f} s")
    print(f"   kleinster Abstand zum Fensterende     {min(ends):.1f} s")
    print(f"   kleinster Randabstand insgesamt       {min(starts + ends):.1f} s   -> \\LabelRandabstandMin")
    print(f"   Ereignisse mit < 60 s zum Fensterende {sum(1 for x in ends if x < 60)}")

    with_gt = [(r["condition"], r["run"]) for r in run_gt
               if str(r["has_longpoll_gt"]).lower() == "true"]
    without = [(r["condition"], r["run"]) for r in run_gt
               if str(r["has_longpoll_gt"]).lower() != "true"]
    print(f"\nLong-Poll-Ground-Truth: {len(with_gt)} von {len(run_gt)} Runs"
          f"   -> \\NRunsMitLongpoll, \\NRunsOhneLongpoll")
    print(f"   ohne: {', '.join(c + '/' + r for c, r in without)}")

    no_trial = [(e["condition"], e["run"]) for e in events if not e["trial"]]
    trials = collections.Counter(e["trial"] for e in events if e["trial"])
    print(f"\nTrial-Angabe: {len(no_trial)} Ereignisse ohne trial "
          f"({', '.join(sorted({c + '/' + r for c, r in no_trial}))})")
    print(f"   Verteilung: {dict(sorted(trials.items(), key=lambda x: int(x[0])))}")


def report_api(run_index: dict) -> None:
    api = read_csv(GT_DIR / "api_events.csv")
    api_run_gt = read_csv(GT_DIR / "api_run_gt.csv")
    events = read_csv(GT_DIR / "events.csv")

    kinds = collections.Counter(a["kind"] for a in api)
    services = collections.Counter(a["service"] for a in api)
    print(f"\nUmfang: {len(api)} Meldungen in {len(api_run_gt)} Runs   -> \\NApiMeldungen")
    print(f"   Sensormeldungen {kinds['sensor_report']:>5}   -> \\NSensormeldungen")
    for service in SENSOR_SERVICES:
        print(f"       {service:<18}{services.get(service, 0):>4}")
    print(f"   Systemmeldungen {kinds['system_message']:>5}   -> \\NSystemmeldungen")
    for service in ("SoftwareUpdate", "BatteryLevel"):
        print(f"       {service:<18}{services.get(service, 0):>4}")
    print(f"   unbekannt       {kinds['unknown']:>5}   -> \\NApiUnbekannt")

    outside = sum(int(r["n_outside_window"]) for r in api_run_gt)
    print(f"   ausserhalb des Gueltigkeitsfensters {outside} von {len(api)}")

    # Verhaeltnis Handlungen zu Meldungen je Bedingung.
    labels_per = collections.Counter((e["condition"], e["run"]) for e in events
                                     if e["kind"] == "sensor_event")
    print("\nVerhaeltnis Labels : API-Sensormeldungen je Run")
    print(f"   {'Run':<18}{'Labels':>7}{'API':>6}{'Faktor':>9}")
    for row in api_run_gt:
        key = (row["condition"], row["run"])
        n_lab = labels_per.get(key, 0)
        n_api = int(row["n_sensor_reports"])
        if n_lab == 0:
            continue
        print(f"   {key[0] + '/' + key[1]:<18}{n_lab:>7}{n_api:>6}{n_api / n_lab:>9.2f}")

    # Systemmeldungen: welche Auslieferungen, welcher Zeitpunkt im Run.
    system = [a for a in api if a["kind"] != "sensor_report"]
    if system:
        print("\nSystemmeldungen und unbekannte Dienste:")
        by_delivery = collections.defaultdict(list)
        for a in system:
            by_delivery[(a["condition"], a["run"], a["received_epoch_ns"])].append(a["service"])
        for (condition, run, ns), names in sorted(by_delivery.items()):
            valid_from = int(run_index[(condition, run)]["valid_from_ns"])
            offset_h = (int(ns) - valid_from) / 1e9 / 3600
            print(f"   {condition}/{run}  +{offset_h:.3f} h  {names}")
        print(f"   -> {len(by_delivery)} Long-Poll-Auslieferungen")

    # Zustellverzoegerung: nur LatestMotion liefert die Geraetezeit mit.
    delays = []
    for a in api:
        if a["service"] == "LatestMotion" and a["device_event_utc"]:
            device = datetime.fromisoformat(
                a["device_event_utc"].replace("Z", "+00:00")).timestamp()
            delays.append(int(a["received_epoch_ns"]) / NS - device)
    if delays:
        print(f"\nZustellverzoegerung Zentrale -> Long-Poll-Client (LatestMotion):")
        print(f"   n={len(delays)}  min {min(delays):.3f} s  "
              f"median {statistics.median(delays):.3f} s  max {max(delays):.3f} s"
              f"   -> \\NApiMitGeraetezeit, \\ApiVerzugMin, \\ApiVerzugMedian, \\ApiVerzugMax")
        print("   Bezug ist der Ereigniszeitpunkt der Zentrale (deren Uhr), nicht der Funkframe;"
              " Funkframe -> Zustellung misst helper_zigbee_ground_truth.py (\\AbnahmeVerzugMedian).")


def report_vibration(run_index: dict) -> None:
    """Kopplung Fensterkontakt <-> Erschuetterungssensor.

    Beide sind derselbe Zigbee-Knoten. Die Auswertung braucht zusaetzlich die
    Stufe-1-Paketdaten, weil der Abstand im Funkkanal gemessen wird - dort,
    wo ihn auch ein Angreifer sehen wuerde.
    """
    api = read_csv(GT_DIR / "api_events.csv")
    per_run = collections.defaultdict(list)
    for a in api:
        if a["service"] in ("ShutterContact", "VibrationSensor"):
            per_run[(a["condition"], a["run"])].append(
                (int(a["received_epoch_ns"]), a["service"], a["state_value"]))

    hits = masked = genuine = 0
    gaps = collections.defaultdict(list)
    skipped = collections.Counter()

    for key, entries in sorted(per_run.items()):
        entries.sort()
        contacts = [(t, v) for t, s, v in entries if s == "ShutterContact"]
        vibrations = [(t, v) for t, s, v in entries if s == "VibrationSensor"]
        detected = [t for t, v in vibrations if v == "VIBRATION_DETECTED"]

        # Frames mit ihrem NWK-Frame-Counter. Der Counter dient hier nicht der
        # Verlustmessung, sondern der Validierung der Paarung: Kontakt- und
        # Erschuetterungsframe muessen unmittelbar aufeinanderfolgen.
        zigbee_path = (EXTRACTED_ZIGBEE_DIR / key[0] / key[1])
        frames = []
        for path in zigbee_path.glob("*.csv"):
            frames = sorted(
                (int(Decimal(r["frame_time_epoch"]) * NS), int(r["zbee_sec_counter"]))
                for r in read_csv(path)
                if r["wpan_src16"] == "0x748c" and int(r["frame_len"]) == 52
                and r["zbee_sec_counter"])

        for i, (t, state) in enumerate(contacts):
            following = contacts[i + 1][0] if i + 1 < len(contacts) else 10 ** 19
            hit = [w for w in detected if t < w < min(following, t + 10 * NS)]
            if hit:
                hits += 1
                # Abstand der beiden zugehoerigen 52-B-Frames im Funkkanal.
                before = [f for f in frames if f[0] <= t]
                upto = [f for f in frames if f[0] <= hit[0]]
                if before and upto and before[-1] != upto[-1]:
                    # Nur werten, wenn kein Frame dazwischen verlorenging.
                    # Sonst wird der falsche Vorgaengerframe gepaart und der
                    # Abstand ist um die Laenge des Vorzyklus zu gross.
                    if upto[-1][1] == before[-1][1] + 1:
                        gaps[state].append((upto[-1][0] - before[-1][0]) / NS)
                    else:
                        skipped[state] += 1
                continue
            # Kein Treffer: war der Sensor schon ausgeloest?
            prior = [(w, v) for w, v in vibrations if w < t]
            if prior and prior[-1][1] == "VIBRATION_DETECTED":
                masked += 1
            else:
                genuine += 1

    total = hits + masked + genuine
    print(f"\nKontaktwechsel und Erschuetterung ({total} Wechsel):")
    print(f"   mit Erschuetterungsmeldung innerhalb 10 s  {hits:>3}  "
          f"({100 * hits / total:.0f} %)")
    print(f"   maskiert (Timer lief noch)                 {masked:>3}  "
          f"({100 * masked / total:.0f} %)")
    print(f"   echt ohne Ausloesung                       {genuine:>3}  "
          f"({100 * genuine / total:.0f} %)")

    # Rueckstellung: die API meldet Zustandsaenderungen, deshalb kommt
    # NO_VIBRATION 30 s nach der LETZTEN Erschuetterung - und damit rund
    # 32,5 s nach dem Schliessen, wenn das Schliessen den Timer neu startet.
    since_detected, since_contact = [], []
    for key, entries in sorted(per_run.items()):
        entries.sort()
        contacts = [(t, v) for t, s_, v in entries if s_ == "ShutterContact"]
        vibrations = [(t, v) for t, s_, v in entries if s_ == "VibrationSensor"]
        for t, value in vibrations:
            if value != "NO_VIBRATION":
                continue
            prior_det = [w for w, v in vibrations if v == "VIBRATION_DETECTED" and w < t]
            prior_con = [w for w, v in contacts if v == "CLOSED" and w < t]
            if prior_det:
                since_detected.append((t - prior_det[-1]) / NS)
            if prior_con and (not prior_det or prior_con[-1] > prior_det[-1] - 40 * NS):
                since_contact.append((t - prior_con[-1]) / NS)
    if since_detected:
        print(f"\nRueckstellung NO_VIBRATION:")
        print(f"   nach der letzten Erschuetterung  n={len(since_detected):>3}  "
              f"min {min(since_detected):.2f}  median {statistics.median(since_detected):.2f}  "
              f"max {max(since_detected):.2f} s")
        print(f"   nach dem Schliessen              n={len(since_contact):>3}  "
              f"min {min(since_contact):.2f}  median {statistics.median(since_contact):.2f}  "
              f"max {max(since_contact):.2f} s")

    print("\nAbstand Kontakt-Frame -> Erschuetterungs-Frame im Zigbee-Kanal:")
    if sum(skipped.values()):
        print(f"   ({sum(skipped.values())} Paar(e) verworfen, weil dazwischen ein "
              f"Frame verlorenging: {dict(skipped)})")
    for state in ("OPEN", "CLOSED"):
        values = sorted(gaps[state])
        if not values:
            continue
        print(f"   nach {state:<7} n={len(values):>3}  min {min(values):.3f}  "
              f"median {statistics.median(values):.3f}  max {max(values):.3f} s")
    if gaps["OPEN"] and gaps["CLOSED"]:
        print(f"   Ueberlappung: groesster OPEN {max(gaps['OPEN']):.3f} s  "
              f"vs kleinster CLOSED {min(gaps['CLOSED']):.3f} s")


def main() -> int:
    run_index = {(r["condition"], r["run"]): r
                 for r in read_csv(PREPARED_DIR / "run_index.csv")}

    print("############ Teil 1: Invarianten ############")
    print("\n=== Labels-Ground-Truth ===")
    check_labels(run_index)
    print("\n=== API-Ground-Truth ===")
    check_api(run_index)

    print("\n\n############ Teil 2: Kennzahlen der Notizen ############")
    print("\n=== notes_ground_truth.md ===")
    report_labels(run_index)
    print("\n=== notes_api_ground_truth.md ===")
    report_api(run_index)
    report_vibration(run_index)

    print()
    if _failures:
        print(f"{len(_failures)} Invariante(n) verletzt:")
        for name in _failures:
            print(f"  {name}")
        return 1
    print("Alle Invarianten erfuellt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
