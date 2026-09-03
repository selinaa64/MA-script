#!/usr/bin/env python3
"""Vergleich der beiden Ground-Truth-Quellen (Stufe 2, Teil A2 gegen A3).

labels.csv zaehlt HANDLUNGEN, der Long-Poll zaehlt MELDUNGEN. Beide muessen
denselben Sachverhalt beschreiben. Dieses Skript prueft das in zwei Richtungen:

  Anzahl - stimmt die Zahl der Meldungen zu der Zahl der Handlungen?
  Art    - passt zu jeder Handlung eine Meldung des richtigen Dienstes mit
           dem richtigen Zustand, zeitlich in der Naehe?

Runs ohne longpoll_events*.jsonl (A- und C-Bedingungen) werden uebersprungen,
nicht als Fehler gewertet - siehe K18/K22.

Das Skript schreibt nichts und endet mit Code 1, wenn eine Pruefung scheitert.
"""

from __future__ import annotations

import collections
import csv
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import PREPARED_DIR

NS = 10 ** 9
GT_DIR = PREPARED_DIR / "ground_truth"

# Welcher Dienst meldet welche Handlung, und mit welchem Zustandswert.
MAPPING = {
    "motion":       ("LatestMotion",   "MOTION"),
    "window_open":  ("ShutterContact", "OPEN"),
    "window_close": ("ShutterContact", "CLOSED"),
}

# Eine Meldung gilt als zu einer Handlung gehoerig, wenn sie zeitlich naeher
# als dieser Abstand liegt. Der beobachtete Maximalabstand ist 7,5 s; der
# Wert ist bewusst grosszuegig, weil der Label-Zeitstempel von Hand gesetzt
# wurde und nicht die Zustellzeit der API misst.
MATCH_TOLERANCE_S = 15.0

_failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK    ' if ok else 'FEHLER'}  {name}" + (f"   {detail}" if detail else ""))
    if not ok:
        _failures.append(name)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- Einlesen

events = read_csv(GT_DIR / "events.csv")
api_events = read_csv(GT_DIR / "api_events.csv")
run_gt = read_csv(GT_DIR / "run_gt.csv")
api_run_gt = read_csv(GT_DIR / "api_run_gt.csv")

# Runs, fuer die beide Quellen vorliegen.
runs_with_api = {(r["condition"], r["run"]) for r in run_gt
                 if r["has_longpoll_gt"] == "True"}

labels_per_run = collections.defaultdict(collections.Counter)
for e in events:
    labels_per_run[(e["condition"], e["run"])][e["action"]] += 1

api_per_run = {(r["condition"], r["run"]): r for r in api_run_gt}


# --------------------------------------------------------- 1. Abdeckung

print("=== 1. Welche Runs haben beide Quellen ===\n")

only_labels = sorted({(r["condition"], r["run"]) for r in run_gt} - runs_with_api)
only_api = sorted(set(api_per_run) - runs_with_api)

print(f"Runs mit beiden Quellen : {len(runs_with_api)}")
print(f"nur labels.csv          : {len(only_labels)}"
      + (f"  ({', '.join(c + '/' + r for c, r in only_labels)})" if only_labels else ""))

check("V1  kein Run hat API-Meldungen ohne labels.csv",
      not only_api,
      ", ".join(c + "/" + r for c, r in only_api))


# ------------------------------------------------------------ 2. Anzahl

print("\n=== 2. Anzahl der Meldungen je Handlung ===\n")
print(f"   {'Run':<18}{'mot':>4}{'op':>4}{'cl':>4}{'sh':>4}   "
      f"{'Latest':>7}{'Shutter':>8}{'Vibr':>6}   Befund")

for key in sorted(runs_with_api):
    lab = labels_per_run[key]
    api = api_per_run.get(key)
    if api is None:
        check(f"V2  {key[0]}/{key[1]}: API-Zeile vorhanden", False)
        continue

    n_motion = lab["motion"]
    n_open, n_close, n_shock = lab["window_open"], lab["window_close"], lab["shock"]
    n_latest = int(api["n_LatestMotion"])
    n_shutter = int(api["n_ShutterContact"])
    n_vibr = int(api["n_VibrationSensor"])

    befund = []

    # Bewegung: genau eine Meldung je Handlung.
    if n_latest != n_motion:
        befund.append(f"motion {n_motion} != LatestMotion {n_latest}")

    # Fensterkontakt: jede Bewegung des Fensters ist genau ein Zustandswechsel.
    if n_shutter != n_open + n_close:
        befund.append(f"open+close {n_open + n_close} != ShutterContact {n_shutter}")

    # Erschuetterung: je Episode zwei Meldungen (DETECTED und NO_VIBRATION).
    if n_vibr % 2 != 0:
        befund.append(f"VibrationSensor {n_vibr} ist ungerade")
    episoden = n_vibr // 2
    # Untergrenze: jede gelabelte Erschuetterung ist eine Episode.
    # Obergrenze: zusaetzlich kann jeder Kontaktwechsel eine ausloesen (K25).
    if not n_shock <= episoden <= n_shock + n_open + n_close:
        befund.append(f"{episoden} Erschuetterungsepisoden ausserhalb "
                      f"[{n_shock}, {n_shock + n_open + n_close}]")

    print(f"   {key[0] + '/' + key[1]:<18}{n_motion:>4}{n_open:>4}{n_close:>4}{n_shock:>4}   "
          f"{n_latest:>7}{n_shutter:>8}{n_vibr:>6}   "
          + ("; ".join(befund) if befund else "ok"))

    if befund:
        _failures.append(f"Anzahl {key[0]}/{key[1]}")

print()
check("V2  Anzahl der Meldungen passt in allen Runs zu den Handlungen",
      not any(f.startswith("Anzahl ") for f in _failures))


# --------------------------------------------------------------- 3. Art

print("\n=== 3. Art und Zeitpunkt: passt zu jeder Handlung eine Meldung? ===\n")

# API-Sensormeldungen nach (Run, Dienst) gruppieren.
by_service = collections.defaultdict(list)
for a in api_events:
    if a["kind"] == "sensor_report":
        by_service[(a["condition"], a["run"], a["service"])].append(
            (int(a["received_epoch_ns"]), a["state_value"]))

abstaende = collections.defaultdict(list)
ohne_meldung = []
falscher_zustand = []
geprueft = 0

for e in events:
    key = (e["condition"], e["run"])
    if key not in runs_with_api or e["action"] not in MAPPING:
        continue
    service, erwarteter_zustand = MAPPING[e["action"]]
    kandidaten = by_service.get((key[0], key[1], service), [])
    geprueft += 1

    if not kandidaten:
        ohne_meldung.append((key, e["action"], "kein Dienst " + service))
        continue

    t_label = int(e["epoch_ns"])
    t_api, zustand = min(kandidaten, key=lambda c: abs(c[0] - t_label))
    abstand = (t_api - t_label) / NS

    if abs(abstand) > MATCH_TOLERANCE_S:
        ohne_meldung.append((key, e["action"], f"naechste Meldung {abstand:+.1f} s entfernt"))
    elif zustand != erwarteter_zustand:
        falscher_zustand.append((key, e["action"], f"{zustand} statt {erwarteter_zustand}"))
    else:
        abstaende[e["action"]].append(abstand)

print(f"   {'Handlung':<14}{'n':>4}{'min':>8}{'Median':>9}{'max':>8}   erwarteter Zustand")
for action in MAPPING:
    werte = abstaende[action]
    if not werte:
        continue
    print(f"   {action:<14}{len(werte):>4}{min(werte):>8.2f}{statistics.median(werte):>9.2f}"
          f"{max(werte):>8.2f}   {MAPPING[action][1]}")
print("\n   (Abstand Label -> API-Meldung in Sekunden; negativ = Meldung kam vor dem"
      "\n    handgesetzten Label-Zeitstempel)")

print()
check("V3  jede gelabelte Handlung hat eine passende API-Meldung",
      not ohne_meldung,
      "; ".join(f"{c}/{r} {a}: {d}" for (c, r), a, d in ohne_meldung))
check("V4  der gemeldete Zustand passt zur Handlung",
      not falscher_zustand,
      "; ".join(f"{c}/{r} {a}: {d}" for (c, r), a, d in falscher_zustand))
# Kein Test, sondern eine bewusste Luecke: shock wird nicht zeitlich gematcht.
# Der Sensor meldet Episoden mit nachtriggerbarem 30-s-Timer, keine
# Einzelschlaege - ein 1:1-Match waere hier sachlich falsch. Die Erschuetterung
# wird stattdessen ueber die Anzahl geprueft (Teil 2, gerade Zahl + Bereich).
print("Hinweis  shock wird nicht zeitlich gematcht - der Sensor meldet Episoden,")
print("         keine Einzelschlaege. Geprueft wird er nur ueber die Anzahl.")

print(f"\nGeprueft: {geprueft} Handlungen in {len(runs_with_api)} Runs.")


# ------------------------------------------------------------- Ergebnis

print()
if _failures:
    print(f"{len(_failures)} Pruefung(en) verletzt:")
    for f in _failures:
        print(f"   - {f}")
    sys.exit(1)
print("Beide Ground-Truth-Quellen sind konsistent.")
