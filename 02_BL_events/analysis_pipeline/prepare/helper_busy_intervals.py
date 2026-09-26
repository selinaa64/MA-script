#!/usr/bin/env python3
"""Invariantenpruefung der Sperrintervalle (Stufe 2, Teil A5).

Die entscheidenden Pruefungen sind B6, B7 und B9: KEIN gelabeltes Ereignis,
KEINE Meldung aus irgendeiner Quelle (API oder entschluesselter Zigbee-
Verkehr, in allen Runs) und KEINE Luecke im Security-Counter darf in freier
Zeit liegen. B6 prueft gegen alle Labels aus events.csv, nicht nur gegen die
in eval_events.csv vertretenen - ein Run ohne jede Referenz faellt so
sofort auf (Sperrart no_reference).

Das Skript schreibt nichts und endet mit Code 1, wenn eine Invariante
verletzt ist.
"""

from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from utils.configs import PREPARED_DIR
from prepare.build_busy_intervals import PRE_ROLL_S, POST_ROLL_S

NS = 10 ** 9
GT_DIR = PREPARED_DIR / "ground_truth"

_failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK    ' if ok else 'FEHLER'}  {name}" + (f"   {detail}" if detail else ""))
    if not ok:
        _failures.append(name)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def vereinigen(intervalle: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Ueberlappende Intervalle zu disjunkten zusammenfassen."""
    vereint: list[tuple[int, int]] = []
    for von, bis in sorted(intervalle):
        if vereint and von <= vereint[-1][1]:
            vereint[-1] = (vereint[-1][0], max(vereint[-1][1], bis))
        else:
            vereint.append((von, bis))
    return vereint


busy = read_csv(GT_DIR / "busy_intervals.csv")
events = read_csv(GT_DIR / "eval_events.csv")
api_meldungen = [a for a in read_csv(GT_DIR / "api_events.csv") if a["kind"] == "sensor_report"]
zigbee_meldungen = read_csv(GT_DIR / "zigbee_events.csv")
luecken = read_csv(GT_DIR / "zigbee_counter_gaps.csv")
mit_zigbee_gt = {(r["condition"], r["run"]) for r in read_csv(GT_DIR / "zigbee_run_gt.csv")
                 if r["has_zigbee_gt"].strip().lower() == "true"}
labels = [e for e in read_csv(GT_DIR / "events.csv") if e["kind"] == "sensor_event"]
run_gt = {(r["condition"], r["run"]): r for r in read_csv(GT_DIR / "run_gt.csv")}
windows = {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
           for r in read_csv(PREPARED_DIR / "run_index.csv")
           if str(r["usable"]).strip().lower() == "true"}

je_run = collections.defaultdict(list)
for b in busy:
    je_run[(b["condition"], b["run"])].append((int(b["from_ns"]), int(b["to_ns"])))

print("=== Form der Intervalle ===\n")

check("B1  jedes Intervall hat positive Dauer",
      all(int(b["to_ns"]) > int(b["from_ns"]) for b in busy))

ausserhalb = [b["interval_id"] for b in busy
              if not (windows[(b["condition"], b["run"])][0] <= int(b["from_ns"])
                      and int(b["to_ns"]) <= windows[(b["condition"], b["run"])][1])]
check("B2  jedes Intervall liegt im Gueltigkeitsfenster seines Runs",
      not ausserhalb, ", ".join(ausserhalb[:5]))

# Ein Meldungsintervall ist genau PRE+POST lang, ausser es wurde am Rand
# des Gueltigkeitsfensters beschnitten.
soll = PRE_ROLL_S + POST_ROLL_S
volle = beschnitten = 0
for b in busy:
    if b["reason"] != "sensor_report":
        continue
    von, bis = int(b["from_ns"]), int(b["to_ns"])
    valid_from, valid_to = windows[(b["condition"], b["run"])]
    if abs((bis - von) / NS - soll) < 1e-6:
        volle += 1
    elif von == valid_from or bis == valid_to:
        beschnitten += 1
    else:
        _failures.append(f"Laenge {b['interval_id']}")
check("B3  Meldungsintervalle sind voll lang oder am Fensterrand beschnitten",
      not any(f.startswith("Laenge ") for f in _failures),
      f"{volle} voll, {beschnitten} beschnitten")

check("B4  ein Meldungsintervall je Meldung",
      sum(1 for b in busy if b["reason"] == "sensor_report") == len(events),
      f"{sum(1 for b in busy if b['reason'] == 'sensor_report')} gegen {len(events)}")

print("\n=== Vollstaendige Sperrung, wo jede Referenz fehlt ===\n")

soll_gesperrt = {k for k, r in run_gt.items()
                 if int(r["n_sensor_events"]) > 0
                 and str(r["has_longpoll_gt"]).strip().lower() != "true"
                 and k not in mit_zigbee_gt}
ist_gesperrt = {(b["condition"], b["run"]) for b in busy
                if b["reason"] == "no_reference"}
check("B5  jeder Run mit Ereignissen ohne jede Referenz ist ganz gesperrt",
      soll_gesperrt == ist_gesperrt,
      ", ".join(sorted(c + "/" + r for c, r in soll_gesperrt))
      or "kein Run betroffen (alle haben Long-Poll- oder Zigbee-Referenz)")

print("\n=== Die eigentliche Sicherheitspruefung ===\n")

frei_liegend = []
for e in labels:
    key = (e["condition"], e["run"])
    if key not in windows:
        continue
    t = int(e["epoch_ns"])
    if not any(von <= t <= bis for von, bis in je_run.get(key, [])):
        frei_liegend.append(f"{key[0]}/{key[1]} {e['action']}")
check("B6  kein gelabeltes Ereignis liegt in freier Zeit",
      not frei_liegend,
      f"alle {len(labels)} geprueft" if not frei_liegend
      else "; ".join(frei_liegend[:8]))

# Gegen BEIDE Quellen in ALLEN Runs, nicht nur gegen die in eval_events.csv
# gewaehlte: auch in B/D darf keine entschluesselte Meldung frei liegen.
nicht_gedeckt = []
for quelle, meldungen, zeit in (("api", api_meldungen, "received_epoch_ns"),
                                ("zigbee", zigbee_meldungen, "frame_epoch_ns"),
                                ("eval", events, "event_epoch_ns")):
    for m in meldungen:
        key = (m["condition"], m["run"])
        if key not in windows:
            continue
        t = int(m[zeit])
        if not (windows[key][0] <= t <= windows[key][1]):
            continue
        if not any(von <= t <= bis for von, bis in je_run.get(key, [])):
            nicht_gedeckt.append(f"{quelle} {key[0]}/{key[1]} {m['service']}")
check("B7  keine Meldung (API oder Zigbee) liegt in freier Zeit",
      not nicht_gedeckt,
      f"{len(api_meldungen)} api, {len(zigbee_meldungen)} zigbee, "
      f"{len(events)} eval geprueft" if not nicht_gedeckt
      else "; ".join(nicht_gedeckt[:8]))

# Jede Counter-Luecke muss ueber ihre volle Spanne gesperrt sein: in ihr
# kann eine Meldung verloren sein, die keine Quelle kennt.
offen = []
for g in luecken:
    key = (g["condition"], g["run"])
    if key not in windows:
        continue
    von = max(int(g["t_vorher_ns"]), windows[key][0])
    bis = min(int(g["t_nachher_ns"]), windows[key][1])
    if bis < von:
        continue
    if not any(a <= von and bis <= b for a, b in vereinigen(je_run.get(key, []))):
        offen.append(f"{key[0]}/{key[1]} {g['device_role']} {g['counter_vorher']}-{g['counter_nachher']}")
check("B9  jede Counter-Luecke liegt vollstaendig in gesperrter Zeit",
      not offen, f"{len(luecken)} Luecken geprueft" if not offen else "; ".join(offen))

print("\n=== Verbleibende Nullflaeche ===\n")

print(f"   {'Run':<16}{'Dauer':>9}{'Meldungen':>10}{'gesperrt':>10}{'frei':>9}{'frei %':>8}")
frei_gesamt = dauer_gesamt = 0.0
frei_baselines = 0.0
for key in sorted(windows):
    valid_from, valid_to = windows[key]
    dauer = (valid_to - valid_from) / NS
    gesperrt = sum(bis - von for von, bis in vereinigen(je_run.get(key, []))) / NS
    frei = dauer - gesperrt
    n = sum(1 for b in busy if (b["condition"], b["run"]) == key
            and b["reason"] == "sensor_report")
    dauer_gesamt += dauer
    frei_gesamt += frei
    if int(run_gt[key]["n_sensor_events"]) == 0:
        frei_baselines += frei
    print(f"   {key[0] + '/' + key[1]:<16}{dauer:>9.0f}{n:>10}{gesperrt:>10.0f}"
          f"{frei:>9.0f}{100 * frei / dauer:>7.0f}%")

print(f"\n   Gesamtdauer     {dauer_gesamt:>10.0f} s = {dauer_gesamt / 3600:5.1f} h")
print(f"   davon frei      {frei_gesamt:>10.0f} s = {frei_gesamt / 3600:5.1f} h"
      f"  ({100 * frei_gesamt / dauer_gesamt:.0f} %)")
print(f"   aus Baselines   {frei_baselines:>10.0f} s = {frei_baselines / 3600:5.1f} h"
      f"  ({100 * frei_baselines / frei_gesamt:.0f} % der freien Zeit)")

check("B8  die Nullflaeche stammt ueberwiegend aus ereignisfreien Runs",
      frei_baselines / frei_gesamt > 0.9,
      f"{100 * frei_baselines / frei_gesamt:.1f} %")

print()
if _failures:
    print(f"{len(_failures)} Invariante(n) verletzt:")
    for f in _failures:
        print(f"   - {f}")
    sys.exit(1)
print("Alle Invarianten erfuellt.")
