#!/usr/bin/env python3
"""Stufe 2, Teil A3: Ground Truth aus dem lokalen API-Client (Long-Poll).

Die `labels.csv` geben wieder, welche Handlung die Versuchsperson ausgeführt
hat. Der Long-Poll gibt wieder, welche Meldungen das System daraufhin
erzeugt hat - und das ist nicht dasselbe. Beispiel E-COMBI/run01:
12 gelabelte Handlungen stehen 20 API-Meldungen gegenüber, weil jede
Fensterbewegung zusätzlich den Erschütterungssensor auslöst und dessen
Rücksetzung 30 s später eine weitere Meldung erzeugt.

Für die Bewertung traffic-abgeleiteter Anker ist diese Quelle die passende
Referenz: sie enthält genau die Ereignisse, die auch im Verkehr stehen.

Einschränkung: Die Datei existiert nur in den Bedingungen mit lokalem
API-Client (26 von 32 Runs). In den A- und C-Bedingungen gibt es sie nicht.

Ausgabe unter pipeline_output/prepared/ground_truth/:
    api_events.csv   eine Zeile je API-Meldung
    api_run_gt.csv   eine Zeile je Run mit Meldungen

WICHTIG: Ausschliesslich Ground Truth. Der lokale API-Client darf niemals
im Entscheidungspfad des Klassifikators auftauchen.
"""

from __future__ import annotations

import collections
import csv
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, PREPARED_DIR, ensure_dirs, validate_paths

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
GT_DIR = PREPARED_DIR / "ground_truth"
API_EVENTS_CSV = GT_DIR / "api_events.csv"
API_RUN_GT_CSV = GT_DIR / "api_run_gt.csv"

NS = 1_000_000_000

# Dienste, die im Testbed auftreten.
#
#   SENSOR_SERVICES  sind die Meldungen der beiden Sensoren - die Referenz
#                    fuer die Bewertung traffic-abgeleiteter Anker.
#   SYSTEM_SERVICES  sind Hintergrundmeldungen der Zentrale. Sie erzeugen
#                    ebenfalls Verkehr auf Port 8444 und erklaeren damit
#                    Detektor-Treffer, die keinem Sensorereignis entsprechen.
#
# Alles andere wird als "unknown" gefuehrt und im Bericht aufgelistet, damit
# ein neuer Diensttyp nicht still durchlaeuft.
SENSOR_SERVICES = ["ShutterContact", "VibrationSensor", "LatestMotion"]
# featureToggles: Konfigurationsobjekt der Zentrale (@type featuresToggles), erstmals in
# E-V-B run03 (29.10.2026) beobachtet; Hintergrundmeldung ohne Sensorbezug (01.11.2026).
SYSTEM_SERVICES = ["SoftwareUpdate", "BatteryLevel", "featureToggles"]
SERVICES = SENSOR_SERVICES + SYSTEM_SERVICES


def service_kind(service: str) -> str:
    if service in SENSOR_SERVICES:
        return "sensor_report"
    if service in SYSTEM_SERVICES:
        return "system_message"
    return "unknown"


def utc_text(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds"
    )


def load_windows() -> dict:
    """(condition, run) -> (valid_from_ns, valid_to_ns) aus dem Run-Index."""
    windows = {}
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if str(row["usable"]).strip().lower() != "true":
                continue
            windows[(row["condition"], row["run"])] = (
                int(row["valid_from_ns"]), int(row["valid_to_ns"])
            )
    return windows


# ---------------------------------------------------------------------------
# Long-Poll-Zeilen zerlegen
# ---------------------------------------------------------------------------

def iter_results(path: Path):
    """Liefert (received_epoch, item) je gemeldetem Objekt.

    Aufbau einer Zeile:
        {"received_epoch": 1787030659.6, "response": [{"result": [ {...} ]}]}
    Die meisten Zeilen haben ein leeres `result` - das ist der Leerlauf des
    Long-Polls nach Ablauf des Timeouts und keine Meldung.
    """
    with path.open(encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no} kein gültiges JSON: {exc}")
            received = row.get("received_epoch")
            for response in row.get("response", []):
                for item in response.get("result", []) or []:
                    yield received, item


def describe_state(item: dict) -> tuple[str, str]:
    """Zustand eines Dienstes auf einen Wert und einen Gerätezeitstempel abbilden.

    ShutterContact    -> OPEN / CLOSED
    VibrationSensor   -> VIBRATION_DETECTED / NO_VIBRATION
    LatestMotion      -> MOTION, plus der von der Zentrale gemeldete Zeitpunkt
                         (genauer als der Empfangszeitpunkt des Long-Polls)
    """
    state = item.get("state") or {}
    if "value" in state:
        return str(state["value"]), ""
    if "latestMotionDetected" in state:
        return "MOTION", str(state["latestMotionDetected"])
    rest = {k: v for k, v in state.items() if k != "@type"}
    return json.dumps(rest, ensure_ascii=False, sort_keys=True), ""


def build(windows: dict) -> tuple[list[dict], list[dict], set]:
    events, runs = [], []
    unknown_services = set()

    # Mehrere Long-Poll-Dateien eines Runs (E7: longpoll_events.jsonl vor und
    # longpoll_events_erneuert.jsonl nach der erneuten Subscription) ergeben EINE
    # Zeile je Run in api_run_gt.csv (21.10.2026); bei einer Datei je Run unveraendert.
    je_run: dict[tuple[str, str], dict] = {}
    for path in sorted(DATASET_ROOT.glob("*/*/*/longpoll_events*.jsonl")):
        run_dir = path.parent
        group = run_dir.parent.parent.name
        condition = run_dir.parent.name
        run = run_dir.name
        window = windows.get((condition, run))

        agg = je_run.setdefault((condition, run), {"counts": collections.Counter(),
                                                    "kinds": collections.Counter(),
                                                    "outside": 0, "times": []})
        counts, kinds, times = agg["counts"], agg["kinds"], agg["times"]

        for received, item in iter_results(path):
            service = item.get("id", "")
            ## system message or sensor event
            kind = service_kind(service)
            if kind == "unknown":
                unknown_services.add(service)

            received_ns = int(Decimal(str(received)) * NS)
            value, device_time = describe_state(item)
            counts[service] += 1
            kinds[kind] += 1
            times.append(received_ns)

            record = {
                "group": group, "condition": condition, "run": run,
                "service": service,
                "kind": kind,
                "device_id": item.get("deviceId", ""),
                "state_value": value,
                "device_event_utc": device_time,
                "received_epoch_ns": received_ns,
                "received_utc": utc_text(received_ns),
            }

            if window is None:
                record.update({"in_valid_window": "", "margin_start_s": "",
                               "margin_end_s": ""})
            else:
                valid_from, valid_to = window
                ##Abstand des Ereignisses zum Anfang des windows
                margin_start = (received_ns - valid_from) / NS
                ##Abstand zum Ende des Fensters
                margin_end = (valid_to - received_ns) / NS
                inside = margin_start >= 0 and margin_end >= 0
                if not inside:
                    agg["outside"] += 1
                record.update({
                    "in_valid_window": inside,
                    "margin_start_s": round(margin_start, 3),
                    "margin_end_s": round(margin_end, 3),
                })

            events.append(record)

    for (condition, run), agg in je_run.items():
        counts, kinds, times = agg["counts"], agg["kinds"], agg["times"]
        runs.append({
            "condition": condition, "run": run,
            "n_api_events": sum(counts.values()),
            "n_sensor_reports": kinds["sensor_report"],
            "n_system_messages": kinds["system_message"],
            "n_unknown": kinds["unknown"],
            **{f"n_{s}": counts.get(s, 0) for s in SERVICES},
            "n_outside_window": agg["outside"],
            "first_utc": utc_text(min(times)) if times else "",
            "last_utc": utc_text(max(times)) if times else "",
        })

    return events, runs, unknown_services


EVENT_COLUMNS = ["group", "condition", "run", "service", "kind", "device_id",
                 "state_value", "device_event_utc",
                 "received_epoch_ns", "received_utc",
                 "in_valid_window", "margin_start_s", "margin_end_s"]

RUN_COLUMNS = (["condition", "run", "n_api_events", "n_sensor_reports",
                "n_system_messages", "n_unknown"]
               + [f"n_{s}" for s in SERVICES]
               + ["n_outside_window", "first_utc", "last_utc"])


def write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    validate_paths()
    ensure_dirs()

    if not RUN_INDEX_CSV.is_file():
        raise SystemExit(f"Run-Index fehlt: {RUN_INDEX_CSV}\n"
                         "Erst prepare/build_run_index.py ausführen.")

    windows = load_windows()
    events, runs, unknown = build(windows)

    write_csv(API_EVENTS_CSV, EVENT_COLUMNS, events)
    write_csv(API_RUN_GT_CSV, RUN_COLUMNS, runs)

    by_service = collections.Counter(e["service"] for e in events)
    by_kind = collections.Counter(e["kind"] for e in events)
    outside = sum(r["n_outside_window"] for r in runs)

    print(f"{len(events)} API-Meldungen in {len(runs)} Runs mit Long-Poll")
    print(f"  Sensormeldungen  {by_kind['sensor_report']:>5}")
    for service in SENSOR_SERVICES:
        print(f"      {service:<18}{by_service.get(service, 0):>5}")
    print(f"  Systemmeldungen  {by_kind['system_message']:>5}")
    for service in SYSTEM_SERVICES:
        print(f"      {service:<18}{by_service.get(service, 0):>5}")
    print(f"  unbekannt        {by_kind['unknown']:>5}")
    print(f"ausserhalb des Gültigkeitsfensters: {outside}")
    print(f"geschrieben: {API_EVENTS_CSV}")
    print(f"geschrieben: {API_RUN_GT_CSV}")

    if unknown:
        print("\nHinweis: nicht zugeordnete Dienstkennungen (als kind=unknown "
              "erfasst, nicht verworfen):")
        for service in sorted(unknown):
            print(f"  {service}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
