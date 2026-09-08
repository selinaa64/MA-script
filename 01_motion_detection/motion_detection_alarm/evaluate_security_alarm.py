#!/usr/bin/env python3
"""
Reproducible evaluation for the Bosch Motion Detector security/alarm experiment.

Usage:
    python evaluate_security_alarm.py <session_directory>

Expected structure:
    <session>/
      labels.csv
      longpoll_events.jsonl
      SA01/R01/SA01_R01_ZIGBEE.json
      SA02/R01/SA02_R01_ZIGBEE.json
      SA02/R02/SA02_R02_ZIGBEE.json

Only Python standard library is required.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

VERSION = "1.0"
SENSOR_ID = "hdm:ZigBee:000d6f001366cbe4"
API_MATCH_TOLERANCE = 3.0
ZIGBEE_DEDUP_SECONDS = 0.5

# Prior lockout characterization:
LATEST_SUPPRESSED_ATTEMPT = 178.879
EARLIEST_SUCCESSFUL_ATTEMPT = 188.438


def parse_epoch(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def recursive_items(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from recursive_items(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from recursive_items(value)


def recursive_scalars(obj: Any):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if not isinstance(value, (dict, list)):
                yield str(key).lower(), str(value).lower()
            yield from recursive_scalars(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from recursive_scalars(value)


def packet_epoch(packet: dict) -> float | None:
    frame = packet.get("_source", {}).get("layers", {}).get("frame", {})
    for key in ("frame.time_epoch", "frame.time_utc", "frame.time"):
        if key in frame:
            return parse_epoch(frame[key])
    return None


def packet_is_active_motion(packet: dict) -> bool:
    layers = packet.get("_source", {}).get("layers", {})
    scalars = list(recursive_scalars(layers))

    cluster_ok = any(
        ("cluster" in key) and value in {"0x0500", "1280"}
        for key, value in scalars
    )
    status_ok = any(
        ("status" in key) and value in {"0x0021", "0x21", "33"}
        for key, value in scalars
    )

    # Fallback for tshark JSON variants where field names differ.
    raw = json.dumps(layers, separators=(",", ":")).lower()
    cluster_ok = cluster_ok or ("0x0500" in raw)
    status_ok = status_ok or ("0x0021" in raw)

    return cluster_ok and status_ok


def dedupe_times(times: list[float], threshold: float = ZIGBEE_DEDUP_SECONDS) -> list[float]:
    result: list[float] = []
    for t in sorted(times):
        if not result or t - result[-1] > threshold:
            result.append(t)
    return result


def load_zigbee_motion_times(path: Path) -> list[float]:
    with path.open("r", encoding="utf-8-sig") as f:
        packets = json.load(f)

    times = []
    for packet in packets:
        if packet_is_active_motion(packet):
            t = packet_epoch(packet)
            if t is not None:
                times.append(t)
    return dedupe_times(times)


def load_labels(path: Path):
    data: dict[tuple[str, int], dict[str, float]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["scenario"].strip(), int(row["run"]))
            data.setdefault(key, {})[row["action"].strip()] = float(row["epoch"])
    return data


def load_longpoll(path: Path):
    latest_motion: list[float] = []
    incidents: list[dict] = []
    alarm_on_received: list[float] = []

    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            obj = json.loads(line)
            recv = float(obj["received_epoch"])

            has_alarm_on = False
            for d in recursive_items(obj.get("response", [])):
                if "latestMotionDetected" in d:
                    latest_motion.append(parse_epoch(d["latestMotionDetected"]))

                typ = d.get("type")
                if typ in {"SYSTEM_ARMED", "SYSTEM_DISARMED", "INTRUSION_DETECTED", "INTRUSION"}:
                    time_ms = d.get("time")
                    if time_ms is not None:
                        incidents.append({
                            "type": typ,
                            "time": float(time_ms) / 1000.0,
                            "id": d.get("id"),
                            "triggerName": d.get("triggerName"),
                            "received_epoch": recv,
                        })

                if d.get("value") == "ALARM_ON":
                    has_alarm_on = True

            if has_alarm_on:
                alarm_on_received.append(recv)

    latest_motion = dedupe_times(latest_motion, 0.05)

    unique_incidents = []
    seen = set()
    for x in sorted(incidents, key=lambda x: x["time"]):
        key = (x["type"], round(x["time"], 3), x.get("id"))
        if key not in seen:
            seen.add(key)
            unique_incidents.append(x)

    alarm_on_received = dedupe_times(alarm_on_received, 2.0)

    return {
        "latest_motion": latest_motion,
        "incidents": unique_incidents,
        "alarm_on_received": alarm_on_received,
    }


def first_between(times, start, end=float("inf")):
    return next((t for t in sorted(times) if start <= t < end), None)


def nearest(times, target, tolerance=API_MATCH_TOLERANCE):
    if not times:
        return None
    best = min(times, key=lambda x: abs(x - target))
    return best if abs(best - target) <= tolerance else None


def incident_times(lp, typ, sensor_only=False):
    values = []
    for x in lp["incidents"]:
        if x["type"] != typ:
            continue
        if sensor_only and x.get("id") != SENSOR_ID:
            continue
        values.append(x["time"])
    return sorted(values)


def fmt(value, digits=3):
    return "–" if value is None else f"{value:.{digits}f}"


def yesno(value):
    return "Yes" if value else "No"


def evaluate_sa01(session: Path, labels, lp):
    l = labels[("SA01", 1)]
    zb = load_zigbee_motion_times(session / "SA01/R01/SA01_R01_ZIGBEE.json")

    control_label = l["motion_control_attempt"]
    capture_end = l["capture_end"]

    z_control = first_between(zb, control_label, capture_end)
    api_control = nearest(lp["latest_motion"], z_control) if z_control else None

    armed = first_between(incident_times(lp, "SYSTEM_ARMED"), l["alarm_arm_attempt"] - 5, control_label)
    intrusion = first_between(
        incident_times(lp, "INTRUSION_DETECTED", sensor_only=True),
        control_label,
        capture_end,
    )
    alarm_on = first_between(lp["alarm_on_received"], control_label, capture_end)

    passed = all(x is not None for x in (z_control, api_control, armed, intrusion, alarm_on))

    return {
        "armed": armed,
        "control_label": control_label,
        "z_control": z_control,
        "api_control": api_control,
        "intrusion": intrusion,
        "alarm_on": alarm_on,
        "armed_before_motion": control_label - armed if armed else None,
        "label_to_zigbee": z_control - control_label if z_control else None,
        "passed": passed,
    }


def evaluate_sa02(session: Path, run: int, labels, lp):
    l = labels[("SA02", run)]
    zb_path = session / f"SA02/R{run:02d}/SA02_R{run:02d}_ZIGBEE.json"
    zb = load_zigbee_motion_times(zb_path)

    m1_label = l["motion_initial_attempt"]
    m2_label = l["motion_lockout_attempt"]
    recovery_label = l["motion_recovery_attempt"]
    capture_end = l["capture_end"]

    z_m1 = first_between(zb, m1_label, m2_label)
    z_m2 = first_between(zb, m2_label, recovery_label)
    z_recovery = first_between(zb, recovery_label, capture_end)

    api_m1 = nearest(lp["latest_motion"], z_m1) if z_m1 else None
    api_m2 = first_between(lp["latest_motion"], m2_label, recovery_label)
    api_recovery = nearest(lp["latest_motion"], z_recovery) if z_recovery else None

    armed = first_between(
        incident_times(lp, "SYSTEM_ARMED"),
        m1_label,
        m2_label,
    )

    intrusion_times = incident_times(lp, "INTRUSION_DETECTED", sensor_only=True)
    intrusion_m2 = first_between(intrusion_times, m2_label, recovery_label)
    intrusion_recovery = first_between(intrusion_times, recovery_label, capture_end)

    alarm_m2 = first_between(lp["alarm_on_received"], m2_label, recovery_label)
    alarm_recovery = first_between(lp["alarm_on_received"], recovery_label, capture_end)

    effective_m2_delta = m2_label - z_m1 if z_m1 else None
    recovery_attempt_delta = recovery_label - z_m1 if z_m1 else None
    recovery_zigbee_delta = z_recovery - z_m1 if z_m1 and z_recovery else None
    armed_before_m2 = m2_label - armed if armed else None

    within_prior_suppressed_region = (
        effective_m2_delta is not None
        and effective_m2_delta < LATEST_SUPPRESSED_ATTEMPT
    )

    passed = all([
        z_m1 is not None,
        api_m1 is not None,
        armed is not None,
        armed < m2_label,
        within_prior_suppressed_region,
        z_m2 is None,
        api_m2 is None,
        intrusion_m2 is None,
        alarm_m2 is None,
        z_recovery is not None,
        api_recovery is not None,
        intrusion_recovery is not None,
        alarm_recovery is not None,
    ])

    return {
        "z_m1": z_m1,
        "api_m1": api_m1,
        "armed": armed,
        "m2_label": m2_label,
        "effective_m2_delta": effective_m2_delta,
        "armed_before_m2": armed_before_m2,
        "z_m2": z_m2,
        "api_m2": api_m2,
        "intrusion_m2": intrusion_m2,
        "alarm_m2": alarm_m2,
        "recovery_label": recovery_label,
        "recovery_attempt_delta": recovery_attempt_delta,
        "z_recovery": z_recovery,
        "api_recovery": api_recovery,
        "intrusion_recovery": intrusion_recovery,
        "alarm_recovery": alarm_recovery,
        "recovery_zigbee_delta": recovery_zigbee_delta,
        "within_prior_suppressed_region": within_prior_suppressed_region,
        "passed": passed,
    }


def print_results(sa01, sa02):
    print("\n=== SA01 POSITIVE CONTROL ===")
    print(f"SYSTEM_ARMED before control motion : {yesno(sa01['armed'] is not None)}")
    print(f"Control Zigbee motion              : {yesno(sa01['z_control'] is not None)}")
    print(f"Control LatestMotion               : {yesno(sa01['api_control'] is not None)}")
    print(f"INTRUSION_DETECTED                 : {yesno(sa01['intrusion'] is not None)}")
    print(f"ALARM_ON                           : {yesno(sa01['alarm_on'] is not None)}")
    print(f"Label -> Zigbee                    : {fmt(sa01['label_to_zigbee'])} s")
    print(f"RESULT                             : {'PASS' if sa01['passed'] else 'FAIL'}")

    print("\n=== SA02 SECURITY RUNS ===")
    print(
        f"{'Run':<8}{'Eff M2 Δ':>12}{'Armed→M2':>12}"
        f"{'M2 ZB':>9}{'M2 API':>9}{'M2 Intr':>10}{'M2 Alarm':>11}"
        f"{'Rec ZBΔ':>11}{'Rec Alarm':>11}{'Result':>10}"
    )
    for run, r in sa02.items():
        print(
            f"{f'R{run:02d}':<8}"
            f"{fmt(r['effective_m2_delta']):>12}"
            f"{fmt(r['armed_before_m2']):>12}"
            f"{yesno(r['z_m2'] is not None):>9}"
            f"{yesno(r['api_m2'] is not None):>9}"
            f"{yesno(r['intrusion_m2'] is not None):>10}"
            f"{yesno(r['alarm_m2'] is not None):>11}"
            f"{fmt(r['recovery_zigbee_delta']):>11}"
            f"{yesno(r['alarm_recovery'] is not None):>11}"
            f"{('PASS' if r['passed'] else 'FAIL'):>10}"
        )

    print("\n=== RESULT CONFIRMATION ===")
    checks = [
        ("SA01 positive control valid", sa01["passed"]),
        ("SA02 R01 security pattern reproduced", sa02[1]["passed"]),
        ("SA02 R02 security pattern reproduced", sa02[2]["passed"]),
    ]
    for text, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {text}")

    overall = sa01["passed"] and all(r["passed"] for r in sa02.values())
    if overall:
        print("\nOVERALL: PASS")
        print(
            "Observed in both SA02 runs: the alarm system was armed before Motion 2, "
            "but Motion 2 produced no Zigbee/API motion event and no intrusion alarm. "
            "The later recovery motion was detected and triggered the alarm."
        )
    else:
        print("\nOVERALL: FAIL / REVIEW REQUIRED")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("session_directory", type=Path)
    args = parser.parse_args()

    session = args.session_directory.resolve()
    print(f"evaluate_security_alarm.py VERSION {VERSION}")
    print(f"Session: {session}")

    labels_path = session / "labels.csv"
    longpoll_path = session / "longpoll_events.jsonl"

    if not labels_path.is_file():
        raise SystemExit(f"Missing: {labels_path}")
    if not longpoll_path.is_file():
        raise SystemExit(f"Missing: {longpoll_path}")

    labels = load_labels(labels_path)
    for expected in [("SA01", 1), ("SA02", 1), ("SA02", 2)]:
        if expected not in labels:
            raise SystemExit(f"Missing label run: {expected}")

    lp = load_longpoll(longpoll_path)
    sa01 = evaluate_sa01(session, labels, lp)
    sa02 = {
        1: evaluate_sa02(session, 1, labels, lp),
        2: evaluate_sa02(session, 2, labels, lp),
    }

    print_results(sa01, sa02)


if __name__ == "__main__":
    main()
