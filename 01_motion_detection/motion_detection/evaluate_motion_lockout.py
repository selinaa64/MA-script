#!/usr/bin/env python3
"""Evaluate Bosch Motion Detector lockout characterization runs.

Expected experiment structure (example):

motion_detection/
├── longpoll_events.jsonl
└── captures/motion_lockout/
    └── 20260813_180950/
        ├── labels.csv
        ├── D160/R01/*_ZIGBEE.json
        ├── D160/R02/*_ZIGBEE.json
        ├── D180/R01/*_ZIGBEE.json
        ├── D180/R02/*_ZIGBEE.json
        ├── D190/R01/*_ZIGBEE.json
        └── D190/R02/*_ZIGBEE.json

The script:
1. selects a complete session (or uses one passed directly),
2. reads motion attempt labels,
3. extracts active IAS Zone motion reports (status 0x0021, alarm_1=1),
4. reads Bosch Local API LatestMotion events from longpoll_events.jsonl,
5. aligns all three observation layers,
6. prints a per-run result table and explicit consistency checks,
7. writes a Markdown result table.

Only Python's standard library is required.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

MOTION_SENSOR_IEEE = "00:0d:6f:00:13:66:cb:e4"
EXPECTED_SCENARIOS = {"D160", "D180", "D190"}
EXPECTED_RUNS = {(scenario, run) for scenario in EXPECTED_SCENARIOS for run in (1, 2)}


@dataclass
class Labels:
    scenario: str
    run: int
    capture_start: float
    motion1_label: float
    motion2_label: float
    capture_end: float


@dataclass
class Result:
    scenario: str
    run: int
    nominal_delta: int
    label_delta: float
    motion1_label: float
    motion1_zigbee: Optional[float]
    motion1_api: Optional[float]
    m1_label_to_zigbee: Optional[float]
    effective_attempt_delta: Optional[float]
    motion2_zigbee: Optional[float]
    motion2_api: Optional[float]
    zigbee_delta: Optional[float]
    api_delta: Optional[float]
    detected: bool
    valid: bool
    note: str = ""


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Evaluate Bosch Motion Detector lockout characterization."
    )
    p.add_argument(
        "base_dir",
        nargs="?",
        default=".",
        help="Session folder or parent motion_detection folder (default: current directory)",
    )
    p.add_argument(
        "--longpoll",
        type=Path,
        help="Path to longpoll_events.jsonl (auto-detected if omitted)",
    )
    p.add_argument(
        "--output",
        type=Path,
        help="Markdown output path (default: <session>/motion_lockout_results.md)",
    )
    p.add_argument(
        "--sensor-ieee",
        default=MOTION_SENSOR_IEEE,
        help=f"Motion sensor IEEE address (default: {MOTION_SENSOR_IEEE})",
    )
    p.add_argument(
        "--api-match-tolerance",
        type=float,
        default=3.0,
        help="Max Zigbee/API timestamp difference for cross-layer match in seconds (default: 3.0)",
    )
    return p.parse_args()


def epoch_from_value(value: Any) -> float:
    """Parse numeric epoch or ISO-8601 timestamp to UNIX epoch seconds."""
    if isinstance(value, (int, float)):
        return float(value)

    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        pass

    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def load_label_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def session_score(labels_path: Path) -> tuple[int, int, float]:
    """Prefer sessions containing the six expected scenario/run combinations."""
    try:
        rows = load_label_rows(labels_path)
    except Exception:
        return (-1, -1, 0.0)

    pairs = set()
    for row in rows:
        try:
            pairs.add((row["scenario"], int(row["run"])))
        except Exception:
            continue

    expected_count = len(pairs & EXPECTED_RUNS)
    return (expected_count, len(rows), labels_path.stat().st_mtime)


def find_session(base: Path) -> Path:
    base = base.resolve()
    if (base / "labels.csv").is_file():
        return base

    candidates = [p for p in base.rglob("labels.csv") if p.name == "labels.csv"]
    if not candidates:
        raise FileNotFoundError(f"No labels.csv found under {base}")

    best = max(candidates, key=session_score)
    return best.parent


def parse_labels(path: Path) -> dict[tuple[str, int], Labels]:
    grouped: dict[tuple[str, int], dict[str, float]] = {}
    for row in load_label_rows(path):
        scenario = row["scenario"].strip()
        run = int(row["run"])
        action = row["action"].strip()
        epoch = float(row["epoch"])
        grouped.setdefault((scenario, run), {})[action] = epoch

    required = {
        "capture_start",
        "motion_initial_attempt",
        "motion_test_attempt",
        "capture_end",
    }
    result: dict[tuple[str, int], Labels] = {}
    for (scenario, run), actions in grouped.items():
        missing = required - actions.keys()
        if missing:
            print(
                f"[WARN] {scenario} R{run:02d}: missing labels: {', '.join(sorted(missing))}",
                file=sys.stderr,
            )
            continue
        result[(scenario, run)] = Labels(
            scenario=scenario,
            run=run,
            capture_start=actions["capture_start"],
            motion1_label=actions["motion_initial_attempt"],
            motion2_label=actions["motion_test_attempt"],
            capture_end=actions["capture_end"],
        )
    return result


def recursive_get_values(obj: Any, key: str) -> Iterable[Any]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                yield v
            yield from recursive_get_values(v, key)
    elif isinstance(obj, list):
        for item in obj:
            yield from recursive_get_values(item, key)


def packet_frame_epoch(packet: dict[str, Any]) -> float:
    frame = packet.get("_source", {}).get("layers", {}).get("frame", {})
    for key in ("frame.time_epoch", "frame.time_utc", "frame.time"):
        if key in frame:
            return epoch_from_value(frame[key])
    raise KeyError("No frame timestamp found")


def packet_is_motion_active(packet: dict[str, Any], sensor_ieee: str) -> bool:
    layers = packet.get("_source", {}).get("layers", {})

    # Restrict to the known motion detector when IEEE address is present.
    src64_values = list(recursive_get_values(layers, "wpan.src64")) + list(
        recursive_get_values(layers, "zbee_nwk.src64")
    )
    if src64_values and sensor_ieee.lower() not in {str(v).lower() for v in src64_values}:
        return False

    clusters = {str(v).lower() for v in recursive_get_values(layers, "zbee_aps.cluster")}
    if "0x0500" not in clusters:
        return False

    statuses = {str(v).lower() for v in recursive_get_values(layers, "zbee_zcl_ias.zone.status")}
    alarms = {str(v) for v in recursive_get_values(layers, "zbee_zcl_ias.zone.status.alarm_1")}
    return "0x0021" in statuses and "1" in alarms


def dedupe_times(times: list[float], threshold: float = 0.5) -> list[float]:
    """Collapse duplicate IAS representations of one physical motion event."""
    out: list[float] = []
    for t in sorted(times):
        if not out or t - out[-1] > threshold:
            out.append(t)
    return out


def load_zigbee_motion_times(path: Path, sensor_ieee: str) -> list[float]:
    with path.open("r", encoding="utf-8-sig") as f:
        packets = json.load(f)

    times: list[float] = []
    for packet in packets:
        try:
            if packet_is_motion_active(packet, sensor_ieee):
                times.append(packet_frame_epoch(packet))
        except (KeyError, ValueError, TypeError):
            continue
    return dedupe_times(times)


def find_zigbee_file(session: Path, scenario: str, run: int) -> Path:
    run_dir = session / scenario / f"R{run:02d}"
    matches = sorted(run_dir.glob("*_ZIGBEE.json"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one *_ZIGBEE.json in {run_dir}, found {len(matches)}"
        )
    return matches[0]


def find_longpoll(base: Path, session: Path, explicit: Optional[Path]) -> Path:
    if explicit:
        path = explicit.resolve()
        if not path.is_file():
            raise FileNotFoundError(path)
        return path

    # Search the supplied base first, then ancestors of the selected session.
    candidates: list[Path] = []
    if base.is_dir():
        candidates.extend(base.rglob("longpoll_events.jsonl"))

    for parent in [session, *session.parents]:
        candidate = parent / "longpoll_events.jsonl"
        if candidate.is_file():
            candidates.append(candidate)

    unique = list(dict.fromkeys(p.resolve() for p in candidates if p.is_file()))
    if not unique:
        raise FileNotFoundError("Could not auto-detect longpoll_events.jsonl")

    # Prefer the largest log because it usually contains all runs.
    return max(unique, key=lambda p: p.stat().st_size)


def load_api_motion_times(path: Path) -> list[float]:
    times: list[float] = []
    with path.open("r", encoding="utf-8-sig") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                print(f"[WARN] Invalid JSONL line {line_no}: {e}", file=sys.stderr)
                continue

            for value in recursive_get_values(obj, "latestMotionDetected"):
                try:
                    times.append(epoch_from_value(value))
                except Exception:
                    pass
    return dedupe_times(times)


def events_in_window(times: list[float], start: float, end: float, margin: float = 1.0) -> list[float]:
    return [t for t in times if start - margin <= t <= end + margin]


def first_at_or_after(times: list[float], t0: float, max_delay: Optional[float] = None) -> Optional[float]:
    candidates = [t for t in times if t >= t0]
    if max_delay is not None:
        candidates = [t for t in candidates if t <= t0 + max_delay]
    return min(candidates) if candidates else None


def nearest(times: list[float], target: Optional[float], tolerance: float) -> Optional[float]:
    if target is None or not times:
        return None
    best = min(times, key=lambda t: abs(t - target))
    return best if abs(best - target) <= tolerance else None


def nominal_delta_from_scenario(scenario: str) -> int:
    m = re.fullmatch(r"D(\d+)", scenario)
    if not m:
        raise ValueError(f"Cannot derive nominal delta from scenario {scenario!r}")
    return int(m.group(1))


def evaluate_run(
    labels: Labels,
    zigbee_times: list[float],
    api_times_all: list[float],
    api_tolerance: float,
) -> Result:
    run_zigbee = events_in_window(zigbee_times, labels.capture_start, labels.capture_end)
    run_api = events_in_window(api_times_all, labels.capture_start, labels.capture_end, margin=2.0)

    # Motion 1: first active Zigbee event after the initial attempt and before M2 attempt.
    m1_candidates = [
        t for t in run_zigbee if labels.motion1_label <= t < labels.motion2_label
    ]
    m1_zigbee = min(m1_candidates) if m1_candidates else None

    # Motion 2: first active Zigbee event after second attempt.
    m2_zigbee = first_at_or_after(run_zigbee, labels.motion2_label)

    m1_api = nearest(run_api, m1_zigbee, api_tolerance)
    m2_api = nearest(run_api, m2_zigbee, api_tolerance)

    detected = m2_zigbee is not None
    valid = m1_zigbee is not None
    notes: list[str] = []

    # Additional active events in the gap would indicate protocol contamination.
    if m1_zigbee is not None:
        extra_between = [
            t
            for t in run_zigbee
            if m1_zigbee + 0.5 < t < labels.motion2_label - 0.5
        ]
        if extra_between:
            valid = False
            notes.append(f"extra motion event(s) before M2: {len(extra_between)}")

    if m1_zigbee is None:
        notes.append("Motion 1 not observed in Zigbee")
    if m1_zigbee is not None and m1_api is None:
        notes.append("Motion 1 missing/mismatched in API")
    if detected and m2_api is None:
        notes.append("Motion 2 missing/mismatched in API")

    label_delta = labels.motion2_label - labels.motion1_label
    m1_label_to_zigbee = (
        m1_zigbee - labels.motion1_label if m1_zigbee is not None else None
    )
    effective_attempt_delta = (
        labels.motion2_label - m1_zigbee if m1_zigbee is not None else None
    )
    zigbee_delta = (
        m2_zigbee - m1_zigbee
        if m1_zigbee is not None and m2_zigbee is not None
        else None
    )
    api_delta = (
        m2_api - m1_api if m1_api is not None and m2_api is not None else None
    )

    return Result(
        scenario=labels.scenario,
        run=labels.run,
        nominal_delta=nominal_delta_from_scenario(labels.scenario),
        label_delta=label_delta,
        motion1_label=labels.motion1_label,
        motion1_zigbee=m1_zigbee,
        motion1_api=m1_api,
        m1_label_to_zigbee=m1_label_to_zigbee,
        effective_attempt_delta=effective_attempt_delta,
        motion2_zigbee=m2_zigbee,
        motion2_api=m2_api,
        zigbee_delta=zigbee_delta,
        api_delta=api_delta,
        detected=detected,
        valid=valid,
        note="; ".join(notes),
    )


def fmt(x: Optional[float], decimals: int = 3) -> str:
    return "-" if x is None else f"{x:.{decimals}f}"


def yesno(value: bool) -> str:
    return "YES" if value else "NO"


def print_results(results: list[Result]) -> None:
    print("\n=== PER-RUN RESULTS ===")
    header = (
        f"{'Run':<10} {'Soll':>6} {'LabelΔ':>9} {'M1Lbl→ZB':>10} "
        f"{'EffAttemptΔ':>12} {'M2 ZB':>7} {'M2 API':>7} {'ZBΔ':>9} {'Valid':>7}"
    )
    print(header)
    print("-" * len(header))
    for r in results:
        print(
            f"{r.scenario + ' R' + str(r.run).zfill(2):<10} "
            f"{r.nominal_delta:>5}s "
            f"{fmt(r.label_delta):>9} "
            f"{fmt(r.m1_label_to_zigbee):>10} "
            f"{fmt(r.effective_attempt_delta):>12} "
            f"{yesno(r.motion2_zigbee is not None):>7} "
            f"{yesno(r.motion2_api is not None):>7} "
            f"{fmt(r.zigbee_delta):>9} "
            f"{yesno(r.valid):>7}"
        )
        if r.note:
            print(f"           note: {r.note}")


def print_confirmation(results: list[Result]) -> None:
    print("\n=== RESULT CONFIRMATION ===")

    by_scenario: dict[str, list[Result]] = {}
    for r in results:
        by_scenario.setdefault(r.scenario, []).append(r)

    expected_pattern = {"D160": 0, "D180": 0, "D190": 2}
    all_pattern_ok = True

    for scenario in sorted(by_scenario, key=nominal_delta_from_scenario):
        runs = by_scenario[scenario]
        valid_runs = [r for r in runs if r.valid]
        detections = sum(r.detected for r in valid_runs)
        total = len(valid_runs)
        expected = expected_pattern.get(scenario)
        status = "PASS" if expected is None or (detections == expected and total == 2) else "CHECK"
        if status != "PASS":
            all_pattern_ok = False
        print(f"[{status}] {scenario}: Motion 2 detected in {detections}/{total} valid runs")

    valid = [r for r in results if r.valid and r.effective_attempt_delta is not None]
    suppressed = [r for r in valid if not r.detected]
    detected = [r for r in valid if r.detected]

    if suppressed and detected:
        latest_suppressed = max(suppressed, key=lambda r: r.effective_attempt_delta or float("-inf"))
        earliest_detected = min(detected, key=lambda r: r.effective_attempt_delta or float("inf"))

        lo = latest_suppressed.effective_attempt_delta
        hi = earliest_detected.effective_attempt_delta
        assert lo is not None and hi is not None

        print(
            f"[INFO] Latest unsuccessful second attempt: {lo:.3f} s "
            f"({latest_suppressed.scenario} R{latest_suppressed.run:02d})"
        )
        print(
            f"[INFO] Earliest successful second attempt: {hi:.3f} s "
            f"({earliest_detected.scenario} R{earliest_detected.run:02d})"
        )

        if lo < hi:
            print(
                f"[PASS] Observed recovery boundary is bracketed between "
                f"{lo:.3f} s and {hi:.3f} s after the first observed Zigbee motion event."
            )
        else:
            print(
                "[CHECK] Successful/unsuccessful attempts overlap in time; "
                "the boundary cannot be bracketed monotonically."
            )
            all_pattern_ok = False

    cross_layer_ok = all(
        (r.motion1_zigbee is None or r.motion1_api is not None)
        and (r.motion2_zigbee is None or r.motion2_api is not None)
        and (r.motion2_zigbee is not None) == (r.motion2_api is not None)
        for r in results
        if r.valid
    )
    print(
        f"[{'PASS' if cross_layer_ok else 'CHECK'}] Zigbee/API agreement for detected Motion events"
    )

    print(
        f"\nOVERALL: {'PASS - expected lockout pattern reproduced.' if all_pattern_ok and cross_layer_ok else 'CHECK - inspect warnings above.'}"
    )


def markdown_table(results: list[Result]) -> str:
    lines = [
        "# Motion Detector Lockout Results",
        "",
        "| Run | Nominal Δ | Label Δ [s] | M1 Label→Zigbee [s] | Effective attempt Δ [s] | M2 Zigbee | M2 API | Zigbee Δ [s] | Result |",
        "|---|---:|---:|---:|---:|:---:|:---:|---:|---|",
    ]
    for r in results:
        lines.append(
            f"| {r.scenario} R{r.run:02d} | {r.nominal_delta} s | "
            f"{fmt(r.label_delta)} | {fmt(r.m1_label_to_zigbee)} | "
            f"{fmt(r.effective_attempt_delta)} | "
            f"{'Yes' if r.motion2_zigbee is not None else 'No'} | "
            f"{'Yes' if r.motion2_api is not None else 'No'} | "
            f"{fmt(r.zigbee_delta)} | "
            f"{'Detected' if r.detected else 'Suppressed'} |"
        )

    valid = [r for r in results if r.valid and r.effective_attempt_delta is not None]
    suppressed = [r for r in valid if not r.detected]
    detected = [r for r in valid if r.detected]

    lines += ["", "## Summary", ""]
    for scenario in sorted({r.scenario for r in results}, key=nominal_delta_from_scenario):
        runs = [r for r in results if r.scenario == scenario and r.valid]
        lines.append(f"- **{scenario}:** {sum(r.detected for r in runs)}/{len(runs)} second motions detected.")

    if suppressed and detected:
        latest_suppressed = max(suppressed, key=lambda r: r.effective_attempt_delta or -1)
        earliest_detected = min(detected, key=lambda r: r.effective_attempt_delta or float("inf"))
        lo = latest_suppressed.effective_attempt_delta
        hi = earliest_detected.effective_attempt_delta
        lines += [
            "",
            f"The latest unsuccessful second-motion attempt occurred **{lo:.3f} s** after the first observed Zigbee motion event "
            f"({latest_suppressed.scenario} R{latest_suppressed.run:02d}).",
            "",
            f"The earliest successful second-motion attempt occurred **{hi:.3f} s** after the first observed Zigbee motion event "
            f"({earliest_detected.scenario} R{earliest_detected.run:02d}).",
            "",
            f"Thus, within the temporal resolution of this experiment, recovery of motion detection is bracketed between **{lo:.3f} s and {hi:.3f} s**.",
        ]

    lines += [
        "",
        "> `Effective attempt Δ` is calculated as `T_M2,label - T_M1,zigbee`. "
        "It therefore measures when the second physical motion attempt was initiated relative to the first observed Zigbee motion event.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    args = parse_args()
    base = Path(args.base_dir).resolve()

    try:
        session = find_session(base)
        labels_path = session / "labels.csv"
        longpoll_path = find_longpoll(base, session, args.longpoll)

        print("=== INPUT SELECTION ===")
        print(f"Base directory : {base}")
        print(f"Session        : {session}")
        print(f"Labels         : {labels_path}")
        print(f"Long Poll      : {longpoll_path}")
        print(f"Sensor IEEE    : {args.sensor_ieee}")

        labels = parse_labels(labels_path)
        api_times = load_api_motion_times(longpoll_path)

        wanted = sorted(
            [key for key in labels if key[0] in EXPECTED_SCENARIOS],
            key=lambda k: (nominal_delta_from_scenario(k[0]), k[1]),
        )

        results: list[Result] = []
        for scenario, run in wanted:
            zigbee_file = find_zigbee_file(session, scenario, run)
            zigbee_times = load_zigbee_motion_times(zigbee_file, args.sensor_ieee)
            r = evaluate_run(labels[(scenario, run)], zigbee_times, api_times, args.api_match_tolerance)
            results.append(r)
            print(
                f"[LOAD] {scenario} R{run:02d}: {zigbee_file.name} -> "
                f"{len(zigbee_times)} deduplicated active motion event(s)"
            )

        if not results:
            raise RuntimeError("No D160/D180/D190 runs found")

        print_results(results)
        print_confirmation(results)

        output = args.output.resolve() if args.output else session / "motion_lockout_results.md"
        output.write_text(markdown_table(results), encoding="utf-8")
        print(f"\nMarkdown written to: {output}")
        return 0

    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
