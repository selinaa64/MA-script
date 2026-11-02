#!/usr/bin/env python3
"""Stufe 2, Teil A6: Ground Truth aus dem entschluesselten Zigbee-Verkehr.

Die Long-Poll-Ground-Truth (build_api_ground_truth.py) gibt es nur, wo der
lokale API-Client lief - in den A- und C-Bedingungen fehlt sie. Die
Sensormeldungen stehen aber auch im Funkverkehr selbst, verschluesselt mit
dem Netzwerkschluessel des eigenen Testbeds. Dieses Skript liest sie dort
heraus und bildet sie auf dasselbe Vokabular ab wie api_events.csv.

KODIERUNG (analysis_pipeline/prepare/notes_zigbee_ground_truth.md):
    Beide Sensoren melden ueber den IAS-Zone-Cluster (0x0500) den absoluten
    ZoneStatus. Eine Meldung ist ein WECHSEL eines Status-Bits:

        Fenster-/Erschuetterungssensor
            Bit 0 (Alarm 1)  ShutterContact   1 = OPEN, 0 = CLOSED
            Bit 1 (Alarm 2)  VibrationSensor  1 = VIBRATION_DETECTED,
                                              0 = NO_VIBRATION
        Bewegungsmelder
            Bit 0 (Alarm 1)  LatestMotion     0 -> 1 = MOTION
                                              1 -> 0 = Rueckstellung, die
                                              Zentrale meldet sie nicht

    Statusberichte ohne Bitwechsel (2-h-Supervisionsbericht, K30) sind
    keine Meldung.

GERAETE werden ueber die EUI-64 im Sicherheitsheader identifiziert, nicht
ueber die Kurzadresse: die wird beim Beitritt vergeben und kann sich nach
einem Rejoin aendern.

VERLUSTE: Der ZoneStatus ist absolut. Geht ein Frame verloren, zeigt der
naechste den neuen Zustand, aber zu spaet - und ein kurzer Puls kann ganz
verschwinden (E-W-D run01). Deshalb werden Luecken im Security-Counter je
Geraet mitgeschrieben, und jede Meldung, vor der seit dem letzten
Statusframe eine Luecke lag, traegt zeit_unsicher=True.

SCHLUESSEL: Er liegt ausschliesslich im Wireshark-Profil "zigbee_gt" (oder
dem in ZIGBEE_GT_PROFILE genannten), nie im Repo. tshark wird nur mit -T fields und
einer festen Feldliste aufgerufen; der Schluessel und entschluesselte
Nutzdaten erscheinen in keiner Ausgabe. Wird nichts entschluesselt, bricht
das Skript ab - ein fehlender Schluessel darf nicht wie "keine Ereignisse"
aussehen.

Ausgabe unter pipeline_output/prepared/ground_truth/:
    zigbee_events.csv         eine Zeile je abgeleiteter Sensormeldung
    zigbee_counter_gaps.csv   eine Zeile je Luecke im Security-Counter
    zigbee_run_gt.csv         eine Zeile je Run

WICHTIG: Ausschliesslich Ground Truth. Nichts aus diesen Dateien darf in
den Merkmalsraum - der passive Angreifer hat den Schluessel nicht.
"""

from __future__ import annotations

import collections
import csv
import os
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, FF2_BEDINGUNGEN, PREPARED_DIR, ensure_dirs, validate_paths
from utils.utils import identify_capture

NS = 1_000_000_000

RUN_INDEX_CSV = PREPARED_DIR / "run_index.csv"
GT_DIR = PREPARED_DIR / "ground_truth"
EVENTS_CSV = GT_DIR / "zigbee_events.csv"
GAPS_CSV = GT_DIR / "zigbee_counter_gaps.csv"
RUN_GT_CSV = GT_DIR / "zigbee_run_gt.csv"

# Wireshark-Profil mit dem Schluessel. Stufe 1 laeuft bewusst mit dem Profil
# "angreifer" ohne Schluessel (extract_packets.py); nur hier wird
# entschluesselt.
PROFILE = os.environ.get("ZIGBEE_GT_PROFILE") or "zigbee_gt"

IAS_ZONE = "0x0500"

# Geraete des Testbeds, identifiziert ueber die EUI-64 (Hersteller-ID, kein
# Geheimnis). Je Geraet: welches Status-Bit welchen Dienst meldet, und die
# Zustandsnamen fuer Bit = 1 / Bit = 0. None heisst: diese Richtung erzeugt
# keine Meldung der Zentrale.
DEVICES = {
    "18:fc:26:00:00:0e:1c:50": {
        "role": "contact_vibration",
        "bits": {0: ("ShutterContact", "OPEN", "CLOSED"),
                 1: ("VibrationSensor", "VIBRATION_DETECTED", "NO_VIBRATION")},
    },
    "00:0d:6f:00:13:66:cb:e4": {
        "role": "motion",
        "bits": {0: ("LatestMotion", "MOTION", None)},
    },
}
SERVICES = ["ShutterContact", "VibrationSensor", "LatestMotion"]
STATES = [("ShutterContact", "OPEN"), ("ShutterContact", "CLOSED"),
          ("VibrationSensor", "VIBRATION_DETECTED"),
          ("VibrationSensor", "NO_VIBRATION"), ("LatestMotion", "MOTION")]

# Ab dieser Groesse ist ein Sprung im Counter eher ein Neustart (Rejoin) als
# ein Verlust. Konvention wie SUSPICIOUS_GAP in analyze_traffic.py.
COUNTER_JUMP = 100

# Abnahme der Quelle gegen den Long-Poll (helper_zigbee_ground_truth.py und
# analysis_pipeline/make_thesis_numbers.py importieren beides von hier, damit
# Pruefung und Thesis-Zahlen nicht auseinanderlaufen): API-Zustellung relativ
# zum Funkframe, gemessen -0,020 bis 1,314 s; -0,1 s deckt den Uhrenversatz
# Sniffer <-> Pi ab. Beide zurueckgehaltenen Aufnahmen bleiben aussen vor
# (14.10.2026; vorher nur E-W-B-GEN, E-COMBI war Referenzrun).
ABNAHME_DT_MIN_S, ABNAHME_DT_MAX_S = -0.1, 1.5
ABNAHME_AUSSCHLUSS = frozenset({"E-W-B-GEN", "E-COMBI"}) | FF2_BEDINGUNGEN  # FF2-Bestaetigungslaeufe E7/E1 (R3 Option A, 21.10.2026; E1 01.11.2026)

# (Spaltenname, tshark-Feld). Bewusst nur Kopf- und Semantikfelder.
FIELDS = [
    ("frame_number", "frame.number"),
    ("frame_time_epoch", "frame.time_epoch"),
    ("wpan_src16", "wpan.src16"),
    ("sec_src64", "zbee.sec.src64"),
    ("sec_counter", "zbee.sec.counter"),
    ("aps_type", "zbee_aps.type"),
    ("aps_cluster", "zbee_aps.cluster"),
    ("zcl_type", "zbee_zcl.type"),
    ("zone_status", "zbee_zcl_ias.zone.status"),
]
# Gesicherte Frames der Endgeraete. Der Koordinator (0x0000, in der
# Spezifikation festgelegt) ist nicht Quelle von Sensormeldungen.
DISPLAY_FILTER = "zbee.sec.counter && wpan.src16 != 0x0000"


def utc_text(ns: int) -> str:
    return datetime.fromtimestamp(ns / NS, tz=timezone.utc).isoformat(
        timespec="milliseconds")


def load_windows() -> dict[tuple[str, str], tuple[int, int]]:
    with RUN_INDEX_CSV.open(encoding="utf-8") as fh:
        return {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
                for r in csv.DictReader(fh)
                if str(r["usable"]).strip().lower() == "true"}


# ---------------------------------------------------------------------------
# Schritt 1: entschluesselte Kopf- und Statusfelder lesen
# ---------------------------------------------------------------------------

def read_frames(pcap: Path) -> list[dict]:
    cmd = ["tshark", "-r", str(pcap)]
    if PROFILE:
        cmd += ["-C", PROFILE]
    cmd += ["-Y", DISPLAY_FILTER, "-T", "fields", "-E", "header=n",
            "-E", "separator=,", "-E", "quote=d", "-E", "occurrence=f"]
    for _, field in FIELDS:
        cmd += ["-e", field]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"tshark ({pcap.name}): {proc.stderr.strip()}")
    out = proc.stdout

    frames = []
    for record in csv.reader(out.splitlines()):
        if not record:
            continue
        f = dict(zip([name for name, _ in FIELDS], record))
        f["epoch_ns"] = int(Decimal(f["frame_time_epoch"]) * NS)
        frames.append(f)
    # K1: stabil nach Zeit, bei Gleichstand in Dateireihenfolge.
    frames.sort(key=lambda f: (f["epoch_ns"], int(f["frame_number"])))
    return frames


# ---------------------------------------------------------------------------
# Schritt 2: je Geraet Retransmissionen, Counter-Luecken und Bitwechsel
# ---------------------------------------------------------------------------

def analyse_run(frames: list[dict]) -> tuple[list[dict], list[dict], collections.Counter]:
    stats: collections.Counter = collections.Counter()

    # Kurzadresse -> EUI-64 aus Frames, die beides tragen (alle Endgeraete-
    # frames ab 43 B tun das). Nur Rueckfallebene fuer Frames ohne EUI.
    eui_of = {f["wpan_src16"]: f["sec_src64"] for f in frames if f["sec_src64"]}

    last_counter: dict[str, tuple[int, int]] = {}      # EUI -> (Counter, Zeit)
    seen: set[tuple[str, str]] = set()
    status: dict[str, int] = {}                         # EUI -> ZoneStatus
    gap_since_status: dict[str, bool] = collections.defaultdict(bool)
    reports, gaps = [], []

    for f in frames:
        eui = f["sec_src64"] or eui_of.get(f["wpan_src16"], "")
        stats["n_frames_gesichert"] += 1
        if f["aps_type"]:
            stats["n_aps_entschluesselt"] += 1
        if not eui or not f["sec_counter"]:
            stats["n_ohne_geraet_oder_counter"] += 1
            continue
        device = DEVICES.get(eui)
        if device is None:
            stats["n_unbekanntes_geraet"] += 1
            continue
        role = device["role"]

        # K29: gleicher (Geraet, Counter) ist eine Wiederholung desselben Frames.
        key = (eui, f["sec_counter"])
        if key in seen:
            stats["n_retransmissions"] += 1
            continue
        seen.add(key)

        counter = int(f["sec_counter"])
        if eui in last_counter:
            prev, prev_t = last_counter[eui]
            art = None
            if counter < prev:
                art = "rueckwaerts"
            elif counter > prev + 1:
                art = "sprung" if counter - prev - 1 > COUNTER_JUMP else "luecke"
            if art:
                gaps.append({"device_role": role, "art": art,
                             "counter_vorher": prev, "counter_nachher": counter,
                             "n_fehlend": max(counter - prev - 1, 0),
                             "t_vorher_ns": prev_t, "t_nachher_ns": f["epoch_ns"]})
                gap_since_status[eui] = True
        last_counter[eui] = (counter, f["epoch_ns"])

        if not (f["aps_type"] == "0x00" and f["aps_cluster"] == IAS_ZONE
                and f["zone_status"]):
            continue

        # Startzustand: Ruhezustand (Kontakt zu, keine Erschuetterung, keine
        # Bewegung). Wechsel am ersten Statusframe eines Geraets werden
        # markiert, weil sie auf dieser Annahme beruhen.
        erster = eui not in status
        vorher = status.get(eui, 0)
        jetzt = int(f["zone_status"], 16)
        wechsel = vorher ^ jetzt
        status[eui] = jetzt

        for bit, (service, an, aus) in device["bits"].items():
            if not (wechsel >> bit) & 1:
                continue
            state = an if (jetzt >> bit) & 1 else aus
            if state is None:
                stats["n_motion_rueckstellung"] += 1
                continue
            reports.append({
                "service": service, "state_value": state, "device_role": role,
                "frame_epoch_ns": f["epoch_ns"], "frame_number": f["frame_number"],
                "sec_counter": counter, "zone_status": f["zone_status"],
                "zcl_frame": ("change_notification" if f["zcl_type"] == "0x01"
                              else "attribute_report"),
                "zeit_unsicher": gap_since_status[eui],
                "startannahme": erster,
            })
        if not wechsel & sum(1 << b for b in device["bits"]):
            stats["n_status_ohne_wechsel"] += 1
        gap_since_status[eui] = False

    return reports, gaps, stats


# ---------------------------------------------------------------------------
# Schritt 3: gegen das Gueltigkeitsfenster pruefen und schreiben
# ---------------------------------------------------------------------------

def mark_window(row: dict, t_ns: int, window: tuple[int, int] | None) -> None:
    if window is None:
        row.update(in_valid_window="", margin_start_s="", margin_end_s="")
        return
    von, bis = window
    row.update(in_valid_window=von <= t_ns <= bis,
               margin_start_s=round((t_ns - von) / NS, 3),
               margin_end_s=round((bis - t_ns) / NS, 3))


def build(windows: dict) -> tuple[list[dict], list[dict], list[dict]]:
    all_reports, all_gaps, runs = [], [], []
    pcaps = sorted(p for p in DATASET_ROOT.glob("*/*/*/*.pcap*")
                   if identify_capture(p)["channel"] == "ZIGBEE")
    for pcap in pcaps:
        prov = identify_capture(pcap)
        key = (prov["condition"], prov["run"])
        window = windows.get(key)
        reports, gaps, stats = analyse_run(read_frames(pcap))

        if stats["n_frames_gesichert"] and not stats["n_aps_entschluesselt"]:
            raise SystemExit(
                f"{pcap.name}: {stats['n_frames_gesichert']} gesicherte Frames, "
                "aber keiner entschluesselt. Schluessel fehlt im Wireshark-Profil "
                f"({PROFILE}). Abbruch - sonst "
                "saehe der Run faelschlich ereignisfrei aus.")

        base = {"group": prov["group"], "condition": key[0], "run": key[1]}
        for r in reports:
            row = {**base, "kind": "sensor_report", **r,
                   "frame_utc": utc_text(r["frame_epoch_ns"]),
                   "time_source": "zigbee_frame"}
            mark_window(row, r["frame_epoch_ns"], window)
            all_reports.append(row)
        for g in gaps:
            row = {**base, **g}
            row["in_valid_window"] = (window is not None
                                      and g["t_nachher_ns"] >= window[0]
                                      and g["t_vorher_ns"] <= window[1])
            all_gaps.append(row)

        counts = collections.Counter((r["service"], r["state_value"]) for r in reports)
        in_window = [r for r in all_reports[len(all_reports) - len(reports):]
                     if r["in_valid_window"] is True]
        runs.append({
            **base, "has_zigbee_gt": True,
            "n_frames_gesichert": stats["n_frames_gesichert"],
            "n_aps_entschluesselt": stats["n_aps_entschluesselt"],
            "n_retransmissions": stats["n_retransmissions"],
            "n_unbekanntes_geraet": stats["n_unbekanntes_geraet"],
            "n_reports": len(reports),
            "n_reports_im_fenster": len(in_window),
            **{f"n_{s}_{v}": counts.get((s, v), 0) for s, v in STATES},
            "n_motion_rueckstellung": stats["n_motion_rueckstellung"],
            "n_status_ohne_wechsel": stats["n_status_ohne_wechsel"],
            "n_zeit_unsicher": sum(1 for r in reports if r["zeit_unsicher"]),
            "n_startannahme": sum(1 for r in reports if r["startannahme"]),
            "n_counter_luecken": sum(1 for g in gaps if g["art"] == "luecke"),
            "n_frames_fehlend": sum(g["n_fehlend"] for g in gaps if g["art"] == "luecke"),
            "n_counter_spruenge": sum(1 for g in gaps if g["art"] != "luecke"),
        })
        print(f"   {key[0] + '/' + key[1]:<18}{stats['n_frames_gesichert']:>7} gesichert"
              f"{stats['n_aps_entschluesselt']:>7} entschl.{len(reports):>5} Meldungen"
              f"{runs[-1]['n_counter_luecken']:>4} Luecken")
    return all_reports, all_gaps, runs


EVENT_COLUMNS = ["group", "condition", "run", "service", "kind", "device_role",
                 "state_value", "frame_epoch_ns", "frame_utc", "frame_number",
                 "sec_counter", "zone_status", "zcl_frame", "zeit_unsicher",
                 "startannahme", "time_source", "in_valid_window",
                 "margin_start_s", "margin_end_s"]
GAP_COLUMNS = ["group", "condition", "run", "device_role", "art", "counter_vorher",
               "counter_nachher", "n_fehlend", "t_vorher_ns", "t_nachher_ns",
               "in_valid_window"]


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
                         "Erst prepare/build_run_index.py ausfuehren.")

    reports, gaps, runs = build(load_windows())
    write_csv(EVENTS_CSV, EVENT_COLUMNS, reports)
    write_csv(GAPS_CSV, GAP_COLUMNS, gaps)
    write_csv(RUN_GT_CSV, list(runs[0].keys()), runs)

    per_state = collections.Counter((r["service"], r["state_value"]) for r in reports)
    print(f"\n{len(reports)} Sensormeldungen aus {len(runs)} Runs")
    for s, v in STATES:
        print(f"   {s:<17}{v:<20}{per_state.get((s, v), 0):>5}")
    print(f"   zeit_unsicher: {sum(1 for r in reports if r['zeit_unsicher'])}   "
          f"Startannahme: {sum(1 for r in reports if r['startannahme'])}")
    print(f"Counter-Luecken: {sum(1 for g in gaps if g['art'] == 'luecke')}   "
          f"Spruenge/rueckwaerts: {sum(1 for g in gaps if g['art'] != 'luecke')}")
    unbekannt = sum(r["n_unbekanntes_geraet"] for r in runs)
    if unbekannt:
        print(f"WARNUNG: {unbekannt} Frames eines unbekannten Geraets - DEVICES ergaenzen.")
    for path in (EVENTS_CSV, GAPS_CSV, RUN_GT_CSV):
        print(f"geschrieben: {path}")
    return 2 if unbekannt else 0


if __name__ == "__main__":
    raise SystemExit(main())
