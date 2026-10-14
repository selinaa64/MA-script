#!/usr/bin/env python3
"""Invariantenpruefung der entschluesselten Zigbee-Ground-Truth (Stufe 2, A6).

Die entscheidende Pruefung ist Z4, das Abnahmekriterium: In allen Runs mit
Long-Poll-Referenz muss jede API-Sensormeldung 1:1 einer aus dem Funkverkehr
abgeleiteten Meldung entsprechen - Ausnahmen nur dort, wo eine Luecke im
Security-Counter belegt, dass der Sniffer den Frame nicht empfangen hat.
Erst wenn Z4 erfuellt ist, darf die Quelle in den A-/C-Runs ohne Long-Poll
als Referenz dienen.

Die beiden zurueckgehaltenen Aufnahmen (E-W-B-GEN, E-COMBI) bleiben aussen
vor: sie sind Holdout und werden fuer keine Entwurfsentscheidung verwendet,
auch nicht fuer diese (ABNAHME_AUSSCHLUSS im Builder, seit 14.10.2026).

Das Skript schreibt nichts und endet mit Code 1, wenn eine Invariante
verletzt ist.
"""

from __future__ import annotations

import collections
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from utils.configs import PREPARED_DIR
from prepare.build_zigbee_ground_truth import (ABNAHME_DT_MIN_S, ABNAHME_DT_MAX_S,
                                               ABNAHME_AUSSCHLUSS)

NS = 10 ** 9
GT_DIR = PREPARED_DIR / "ground_truth"
HOLDOUT = ABNAHME_AUSSCHLUSS

# Zuordnungstoleranz: API-Zustellung relativ zum Funkframe (Begruendung im
# Builder bei ABNAHME_DT_*).
DT_MIN_S, DT_MAX_S = ABNAHME_DT_MIN_S, ABNAHME_DT_MAX_S

# Eine API-Meldung ohne Funkgegenstueck gilt als erklaert, wenn beim selben
# Geraet in diesem Zeitraum davor eine Counter-Luecke liegt. 65 s deckt die
# laengste Erschuetterungsepisode (60,05 s) ab: geht der Onset verloren,
# wird auch die Rueckstellung unsichtbar, weil der Zustand sich bis zum
# naechsten empfangenen Frame nicht mehr aendert.
LOSS_LOOKBACK_S = 65.0

ROLE_OF = {"ShutterContact": "contact_vibration",
           "VibrationSensor": "contact_vibration",
           "LatestMotion": "motion"}

_failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK    ' if ok else 'FEHLER'}  {name}" + (f"   {detail}" if detail else ""))
    if not ok:
        _failures.append(name)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def truthy(v: str) -> bool:
    return str(v).strip().lower() == "true"


zb = read_csv(GT_DIR / "zigbee_events.csv")
gaps = read_csv(GT_DIR / "zigbee_counter_gaps.csv")
zb_runs = {(r["condition"], r["run"]): r for r in read_csv(GT_DIR / "zigbee_run_gt.csv")}
api = [a for a in read_csv(GT_DIR / "api_events.csv") if a["kind"] == "sensor_report"]
run_gt = {(r["condition"], r["run"]): r for r in read_csv(GT_DIR / "run_gt.csv")}
labels = [e for e in read_csv(GT_DIR / "events.csv") if e["kind"] == "sensor_event"]
runs = {(r["condition"], r["run"]) for r in read_csv(PREPARED_DIR / "run_index.csv")
        if truthy(r["usable"])}

print("=== Vollstaendigkeit der Entschluesselung ===\n")

fehlend = sorted(runs - set(zb_runs))
check("Z1  jeder auswertbare Run hat eine Zigbee-Ground-Truth",
      not fehlend, ", ".join(c + "/" + r for c, r in fehlend))

unvollstaendig = [f"{k[0]}/{k[1]}" for k, r in zb_runs.items()
                  if r["n_aps_entschluesselt"] != r["n_frames_gesichert"]]
check("Z2  jeder gesicherte Endgeraete-Frame ist entschluesselt",
      not unvollstaendig, ", ".join(unvollstaendig[:5]))

check("Z3  keine unbekannten Geraete, keine Counter-Spruenge",
      all(r["n_unbekanntes_geraet"] == "0" and r["n_counter_spruenge"] == "0"
          for r in zb_runs.values()))

print("\n=== Baselines: es darf keine Meldung geben ===\n")

baseline_meldungen = collections.Counter(
    (e["condition"], e["run"]) for e in zb if e["condition"].startswith("B-"))
baselines = sorted(k for k in runs if k[0].startswith("B-"))
check("Z4  keine Sensormeldung in den Baselines",
      not baseline_meldungen,
      f"{len(baselines)} Baselines geprueft, davon ohne API-Referenz: "
      + ", ".join(f"{c}/{r}" for c, r in baselines
                  if not truthy(run_gt[(c, r)]["has_longpoll_gt"])))

print("\n=== Abnahmekriterium: Abgleich mit der API ===\n")

# Referenzruns: Long-Poll vorhanden, nicht Holdout.
ref_runs = sorted(k for k in runs if truthy(run_gt[k]["has_longpoll_gt"])
                  and k[0] not in HOLDOUT)
print(f"   {len(ref_runs)} Runs mit Long-Poll-Referenz (ohne {', '.join(sorted(HOLDOUT))})\n")

gap_je_rolle = collections.defaultdict(list)
for g in gaps:
    gap_je_rolle[(g["condition"], g["run"], g["device_role"])].append(
        (int(g["t_vorher_ns"]), int(g["t_nachher_ns"])))

zugeordnet, deltas = 0, []
api_offen, zb_offen = [], []
for key in ref_runs:
    a_run = [a for a in api if (a["condition"], a["run"]) == key]
    z_run = [z for z in zb if (z["condition"], z["run"]) == key]
    for sv in {(x["service"], x["state_value"]) for x in a_run + z_run}:
        aa = [a for a in a_run if (a["service"], a["state_value"]) == sv]
        zz = [z for z in z_run if (z["service"], z["state_value"]) == sv]
        paare = sorted(
            (abs(dt), i, j, dt)
            for i, a in enumerate(aa) for j, z in enumerate(zz)
            for dt in [(int(a["received_epoch_ns"]) - int(z["frame_epoch_ns"])) / NS]
            if DT_MIN_S <= dt <= DT_MAX_S)
        ua, uz = set(), set()
        for _, i, j, dt in paare:
            if i in ua or j in uz:
                continue
            ua.add(i); uz.add(j); deltas.append(dt)
        zugeordnet += len(ua)
        api_offen += [(key, aa[i]) for i in range(len(aa)) if i not in ua]
        zb_offen += [(key, zz[j]) for j in range(len(zz)) if j not in uz]

n_api = sum(1 for a in api if (a["condition"], a["run"]) in set(ref_runs))
n_zb = sum(1 for z in zb if (z["condition"], z["run"]) in set(ref_runs))
print(f"   API-Sensormeldungen {n_api}   abgeleitet {n_zb}   1:1 zugeordnet {zugeordnet}"
      f"   -> \\NAbnahmeRuns, \\NAbnahmeApi, \\NAbnahmeAbgeleitet, \\NAbnahmeZugeordnet")
print(f"   ohne Gegenstueck: API {n_api - zugeordnet} (\\NAbnahmeApiOhneFrame), "
      f"abgeleitet {n_zb - zugeordnet} (\\NAbnahmeAbgeleitetOhneApi)")
print(f"   Verzoegerung Frame -> API: min {min(deltas):.3f}  median "
      f"{statistics.median(deltas):.3f}  max {max(deltas):.3f} s"
      f"   -> \\AbnahmeVerzugMin, \\AbnahmeVerzugMedian, \\AbnahmeVerzugMax\n")


def durch_luecke_erklaert(key, a) -> bool:
    t = int(a["received_epoch_ns"])
    return any(t - LOSS_LOOKBACK_S * NS <= von <= t
               for von, _ in gap_je_rolle.get((key[0], key[1], ROLE_OF[a["service"]]), []))


unerklaert_api = [(k, a) for k, a in api_offen if not durch_luecke_erklaert(k, a)]
for k, a in api_offen:
    print(f"      API ohne Funkgegenstueck: {k[0]}/{k[1]} {a['service']} "
          f"{a['state_value']} {a['received_utc'][11:23]}  "
          f"{'durch Counter-Luecke erklaert' if (k, a) not in unerklaert_api else 'UNERKLAERT'}")
check("Z5  jede API-Meldung ist zugeordnet oder durch eine Counter-Luecke erklaert",
      not unerklaert_api, f"{len(api_offen)} ohne Gegenstueck, {len(unerklaert_api)} unerklaert")

unerklaert_zb = [(k, z) for k, z in zb_offen if not truthy(z["zeit_unsicher"])]
for k, z in zb_offen:
    print(f"      abgeleitet ohne API: {k[0]}/{k[1]} {z['service']} {z['state_value']} "
          f"{z['frame_utc'][11:23]}  zeit_unsicher={z['zeit_unsicher']}")
check("Z6  jede abgeleitete Meldung ist zugeordnet oder als zeit_unsicher markiert",
      not unerklaert_zb, f"{len(zb_offen)} ohne Gegenstueck, {len(unerklaert_zb)} unmarkiert")

start_offen = [z for _, z in zb_offen if truthy(z["startannahme"])]
check("Z7  keine Meldung aus der Startannahme bleibt ohne API-Gegenstueck",
      not start_offen,
      f"{sum(1 for z in zb if (z['condition'], z['run']) in set(ref_runs) and truthy(z['startannahme']))}"
      " Meldungen aus der Startannahme in Referenzruns")

print("\n=== Anwendung: Runs ohne Long-Poll-Referenz (keine Abnahme, nur Bilanz) ===\n")

LABEL_ZU = {"window_open": ("ShutterContact", "OPEN"),
            "window_close": ("ShutterContact", "CLOSED"),
            "motion": ("LatestMotion", "MOTION"),
            "shock": ("VibrationSensor", "VIBRATION_DETECTED")}
print(f"   {'Run':<16}{'open L/Z':>10}{'close L/Z':>11}{'motion L/Z':>12}"
      f"{'shock L / Erschuett. Z':>24}{'unsicher':>10}")
for key in sorted(k for k in runs if not truthy(run_gt[k]["has_longpoll_gt"])
                  and not k[0].startswith("B-")):
    lab = collections.Counter(e["action"] for e in labels if (e["condition"], e["run"]) == key)
    abg = collections.Counter((z["service"], z["state_value"]) for z in zb
                              if (z["condition"], z["run"]) == key)
    zellen = [f"{lab[l]}/{abg[LABEL_ZU[l]]}" for l in LABEL_ZU]
    unsicher = sum(1 for z in zb if (z["condition"], z["run"]) == key
                   and truthy(z["zeit_unsicher"]))
    print(f"   {key[0] + '/' + key[1]:<16}{zellen[0]:>10}{zellen[1]:>11}{zellen[2]:>12}"
          f"{zellen[3]:>24}{unsicher:>10}")

# Z8: in den Runs, in denen die Funkquelle die Bewertungsreferenz bildet,
# ist jedes Label einer abgeleiteten Meldung zugeordnet (eval_events.csv).
ev = read_csv(GT_DIR / "eval_events.csv")
zq = {(e["condition"], e["run"]) for e in ev if e["reference_source"] == "zigbee"}
n_lab = sum(1 for e in labels if (e["condition"], e["run"]) in zq)
n_zu = sum(1 for e in ev if (e["condition"], e["run"]) in zq and e["origin"] == "labeled")
check("Z8  in Runs mit Funkquelle ist jedes Label einer Meldung zugeordnet",
      n_lab == n_zu, f"{n_zu} von {n_lab} Labels in {len(zq)} Runs (\\NRunsQuelleZigbee)")

# Z9: in den Runs ohne Long-Poll-Referenz tritt keine Counter-Luecke auf. Nur
# dort ist die Funkquelle die Referenz; die Grenze 'Referenz und Zigbee-
# Erkennung haengen am selben Mitschnitt' ist damit im Datensatz ohne Wirkung.
ohne_lp = {k for k in runs if not truthy(run_gt[k]["has_longpoll_gt"])}
g_ohne = [g for g in gaps if (g["condition"], g["run"]) in ohne_lp]
check("Z9  keine Counter-Luecke in den Runs ohne Long-Poll-Referenz",
      not g_ohne, f"{len(g_ohne)} Luecken in {len(ohne_lp)} Runs ohne Long-Poll")

print()
if _failures:
    print(f"{len(_failures)} Invariante(n) verletzt:")
    for f in _failures:
        print(f"   - {f}")
    sys.exit(1)
print("Alle Invarianten erfuellt.")
