#!/usr/bin/env python3
"""Invariantenpruefung der Bewertungsreferenz (Stufe 2, Teil A4).

Prueft eval_events.csv gegen die Quellen, aus denen sie gebaut wurde: je Run
genau eine Meldungsquelle - api_events.csv, wo Long-Poll vorliegt, sonst
zigbee_events.csv (W18). Die Herkunftsklassifikation wird dabei NICHT aus
der Datei uebernommen, sondern unabhaengig aus diesen Quellen neu berechnet
und Zeile fuer Zeile verglichen - sonst waere es eine Selbstbestaetigung.

Das Skript schreibt nichts und endet mit Code 1, wenn eine Invariante
verletzt ist.
"""

from __future__ import annotations

import collections
import csv
import statistics
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from utils.configs import EXTRACTED_ZIGBEE_DIR, PREPARED_DIR
from prepare.build_eval_reference import COUPLING_WINDOW_S, EVENT_CLASSES, MATCH_TOLERANCE_S, ZIGBEE_REFERENZ

# Kurzadressen der beiden Sensorknoten. Sie stehen im Klartext im Frame und
# sind damit auch ohne Netzwerkschluessel lesbar.
NODE_WINDOW = "0x748c"   # Fensterkontakt und Erschuetterungssensor, ein Geraet
NODE_MOTION = "0x7995"   # Bewegungsmelder

# Groesse der Ereignisframes beider Knoten. Alle vier Zustaende (OPEN, CLOSED,
# VIBRATION_DETECTED, NO_VIBRATION) sind gleich gross - ueber die Framegroesse
# sind die Dienste nicht trennbar.
EVENT_FRAME_LEN = "52"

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


rows = read_csv(GT_DIR / "eval_events.csv")
labels = [e for e in read_csv(GT_DIR / "events.csv") if e["kind"] == "sensor_event"]
mit_api = {(r["condition"], r["run"]) for r in read_csv(GT_DIR / "run_gt.csv")
           if r["has_longpoll_gt"].strip().lower() == "true"
           and r["condition"] not in ZIGBEE_REFERENZ}  # E7: Zigbee-Referenz erzwungen

# Soll-Quelle, hier unabhaengig vom Build-Skript zusammengestellt: API, wo
# Long-Poll vorliegt, sonst die entschluesselte Zigbee-Ground-Truth. Die Zeit
# steht bei beiden unter "t_ns".
api = [{**a, "t_ns": int(a["received_epoch_ns"]), "quelle": "api"}
       for a in read_csv(GT_DIR / "api_events.csv") if a["kind"] == "sensor_report"
       and a["condition"] not in ZIGBEE_REFERENZ]  # E7: Zigbee-Referenz erzwungen
zigbee = [{**z, "t_ns": int(z["frame_epoch_ns"]), "quelle": "zigbee"}
          for z in read_csv(GT_DIR / "zigbee_events.csv")
          if z["kind"] == "sensor_report" and (z["condition"], z["run"]) not in mit_api]
quellen = api + zigbee

print("=== Vollstaendigkeit gegen die Quellen ===\n")

check("W1  eine Zeile je Sensormeldung", len(rows) == len(quellen),
      f"{len(rows)} gegen {len(quellen)} ({len(api)} api, {len(zigbee)} zigbee)")

soll_quelle = {(q["condition"], q["run"]): q["quelle"] for q in quellen}
ist_quelle = collections.defaultdict(set)
for r in rows:
    ist_quelle[(r["condition"], r["run"])].add(r["reference_source"])
falsch = [f"{c}/{r}" for (c, r), s in ist_quelle.items()
          if s != {soll_quelle.get((c, r))}]
check("W18 je Run genau eine Quelle: api mit Long-Poll, sonst zigbee",
      not falsch, ", ".join(falsch[:5]) or
      f"api {sum(1 for s in soll_quelle.values() if s == 'api')} Runs, "
      f"zigbee {sum(1 for s in soll_quelle.values() if s == 'zigbee')} Runs")

soll = collections.Counter((a["service"], a["state_value"]) for a in quellen)
ist = collections.Counter((r["service"], r["state"]) for r in rows)
check("W2  Dienst und Zustand unveraendert uebernommen", soll == ist,
      "" if soll == ist else f"{soll} gegen {ist}")

check("W3  jede Zeile hat eine Klasse",
      all(r["event_class"] in EVENT_CLASSES for r in rows),
      ", ".join(sorted({r["event_class"] for r in rows if r["event_class"] not in EVENT_CLASSES})))


print("\n=== Episoden ===\n")

rollen = collections.Counter(r["event_role"] for r in rows)
# Frueher gegen die feste Zahl 66 geprueft (Stand 32 Runs, nur API); die
# Invariante ist die Gleichheit, nicht die Anzahl.
check("W4  gleich viele Ausloesungen wie Rueckstellungen",
      rollen["onset"] == rollen["restore"] > 0,
      f"onset {rollen['onset']}, restore {rollen['restore']}, single {rollen['single']}")

# Jede episode_id: genau eine onset- und hoechstens eine restore-Zeile.
je_episode = collections.defaultdict(list)
for r in rows:
    if r["event_role"] in ("onset", "restore"):
        je_episode[r["episode_id"]].append(r["event_role"])
kaputt = {k: v for k, v in je_episode.items() if sorted(v) != ["onset", "restore"]}
check("W5  jede Episode besteht aus genau einer Ausloesung und einer Rueckstellung",
      not kaputt, "; ".join(f"{k}: {v}" for k, v in list(kaputt.items())[:5]))

erbt_falsch = []
for episode, gruppe in collections.defaultdict(list, {
        k: [r for r in rows if r["episode_id"] == k] for k in je_episode}).items():
    klassen = {r["event_class"] for r in gruppe}
    if len(klassen) > 1:
        erbt_falsch.append(f"{episode}: {klassen}")
check("W6  die Rueckstellung traegt die Klasse ihrer Ausloesung",
      not erbt_falsch, "; ".join(erbt_falsch[:5]))

# Episodendauer gegen die unabhaengig gemessene Spanne des 30-s-Timers.
dauern = []
for episode in je_episode:
    zeiten = sorted(int(r["event_epoch_ns"]) for r in rows if r["episode_id"] == episode)
    if len(zeiten) == 2:
        dauern.append((zeiten[1] - zeiten[0]) / NS)
check("W7  Episodendauer im Bereich des 30-Sekunden-Timers",
      dauern and 28.0 <= min(dauern) and max(dauern) <= 61.0,
      f"n={len(dauern)}  {min(dauern):.2f} bis {max(dauern):.2f} s, "
      f"Median {statistics.median(dauern):.2f} s")

# Strikte Abwechslung je Run: nie zwei Ausloesungen ohne Rueckstellung dazwischen.
verletzt = []
je_run = collections.defaultdict(list)
for r in rows:
    if r["event_role"] in ("onset", "restore"):
        je_run[(r["condition"], r["run"])].append((int(r["event_epoch_ns"]), r["event_role"]))
for key, folge in je_run.items():
    erwartet = "onset"
    for _, rolle in sorted(folge):
        if rolle != erwartet:
            verletzt.append(f"{key[0]}/{key[1]}")
            break
        erwartet = "restore" if erwartet == "onset" else "onset"
check("W8  Ausloesung und Rueckstellung wechseln sich streng ab",
      not verletzt, ", ".join(sorted(set(verletzt))))


print("\n=== Herkunft, unabhaengig nachgerechnet ===\n")

# Zweite, andersherum gebaute Implementierung: je Erschuetterung rueckwaerts
# nach der letzten Kontaktmeldung suchen, statt vorwaerts mitzuschreiben.
api_je_run = collections.defaultdict(list)
for a in quellen:
    api_je_run[(a["condition"], a["run"])].append(a)

nachgerechnet = {}
for key, gruppe in api_je_run.items():
    gruppe.sort(key=lambda a: a["t_ns"])
    for i, a in enumerate(gruppe):
        if not (a["service"] == "VibrationSensor" and a["state_value"] == "VIBRATION_DETECTED"):
            continue
        t = a["t_ns"]
        davor = [b for b in gruppe[:i] if b["service"] == "ShutterContact"]
        if davor and (t - davor[-1]["t_ns"]) / NS <= COUPLING_WINDOW_S:
            klasse = ("shock_from_open" if davor[-1]["state_value"] == "OPEN"
                      else "shock_from_close")
        else:
            klasse = "shock_standalone"
        nachgerechnet[(key, t)] = klasse

abweichung = []
for r in rows:
    if r["event_role"] != "onset":
        continue
    key = ((r["condition"], r["run"]), int(r["event_epoch_ns"]))
    if nachgerechnet.get(key) != r["event_class"]:
        abweichung.append(f"{r['event_id']}: {r['event_class']} gegen {nachgerechnet.get(key)}")
check("W9  Herkunft stimmt mit unabhaengiger Nachrechnung ueberein",
      not abweichung, "; ".join(abweichung[:5]))

# Die schaerfste Probe: die zeitlich bestimmte Herkunft muss die Labelaufteilung treffen.
standalone = [r for r in rows if r["event_class"] == "shock_standalone" and r["event_role"] == "onset"]
induziert = [r for r in rows if r["event_class"].startswith("shock_from") and r["event_role"] == "onset"]
check("W10 jede eigenstaendige Erschuetterung ist gelabelt",
      all(r["origin"] == "labeled" for r in standalone), f"n={len(standalone)}")
check("W11 keine fensterinduzierte Erschuetterung ist gelabelt",
      all(r["origin"] == "unlabeled" for r in induziert), f"n={len(induziert)}")

soll_shock = sum(1 for e in labels if e["action"] == "shock"
                 and (e["condition"], e["run"]) in api_je_run)
check("W12 Zahl der eigenstaendigen Erschuetterungen gleich Zahl der shock-Labels",
      len(standalone) == soll_shock, f"{len(standalone)} gegen {soll_shock}")

deltas = [float(r["prev_contact_delta_s"]) for r in induziert]
check("W13 jede fensterinduzierte Erschuetterung hat einen gemessenen Abstand",
      len(deltas) == len(induziert) and all(0 < d <= COUPLING_WINDOW_S for d in deltas),
      f"n={len(deltas)}  {min(deltas):.2f} bis {max(deltas):.2f} s")

passt = all((r["prev_contact_state"] == "OPEN") == (r["event_class"] == "shock_from_open")
            for r in induziert)
check("W14 Kontaktzustand passt zur Herkunftsklasse", passt)


print("\n=== Handlungsebene gegen labels.csv ===\n")

gelabelt = collections.Counter(r["event_class"] for r in rows if r["origin"] == "labeled")
soll_labels = collections.Counter()
for e in labels:
    if (e["condition"], e["run"]) not in api_je_run:
        continue
    soll_labels[{"window_open": "window_open", "window_close": "window_close",
                 "motion": "motion", "shock": "shock_standalone"}[e["action"]]] += 1
check("W15 jede Klasse hat so viele gelabelte Zeilen wie es Labels gibt",
      gelabelt == soll_labels,
      "" if gelabelt == soll_labels else f"{dict(gelabelt)} gegen {dict(soll_labels)}")

print(f"\n   {'Klasse':<20}{'Zeilen':>8}{'gelabelt':>10}{'Labels':>8}")
for klasse in EVENT_CLASSES:
    n = sum(1 for r in rows if r["event_class"] == klasse)
    print(f"   {klasse:<20}{n:>8}{gelabelt.get(klasse, 0):>10}{soll_labels.get(klasse, 0):>8}")

print("\n=== Bezug zum Funkkanal ===\n")


def frames_of(condition: str, run: str, node: str) -> tuple[list[int], int, list[str]]:
    """Ereignisframes eines Knotens in einem Run.

    Liefert (Zeitpunkte der Erstsendungen, Zahl aller Frames, Zaehlerluecken).
    Eine Retransmission traegt denselben NWK-Frame-Counter wie das Original und
    wird deshalb nur einmal gezaehlt. Die Luecken werden ueber ALLE gesicherten
    Frames des Knotens bestimmt, nicht nur ueber die 52 B grossen - sonst
    zaehlen andere Frames des Knotens faelschlich als Verlust.
    """
    path = EXTRACTED_ZIGBEE_DIR / condition / run / f"{condition}_{run}_ZIGBEE.csv"
    if not path.exists():
        return [], 0, []
    erst: dict[int, int] = {}
    alle: set[int] = set()
    gesamt = 0
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["wpan_src16"] != node or not row["zbee_sec_counter"]:
                continue
            counter = int(row["zbee_sec_counter"])
            alle.add(counter)
            if row["frame_len"] != EVENT_FRAME_LEN:
                continue
            gesamt += 1
            erst.setdefault(counter, int(Decimal(row["frame_time_epoch"]) * NS))
    sortiert = sorted(alle)
    luecken = [f"{a}->{b}" for a, b in zip(sortiert, sortiert[1:]) if b - a > 1]
    return [erst[c] for c in sorted(erst)], gesamt, luecken


meldungen_fenster = collections.Counter()
meldungen_bewegung = collections.Counter()
for r in rows:
    key = (r["condition"], r["run"])
    if r["report_level"] in ("contact", "vibration"):
        meldungen_fenster[key] += 1
    elif r["report_level"] == "motion":
        meldungen_bewegung[key] += 1

runs = sorted({(r["condition"], r["run"]) for r in rows})
ohne_frame, ohne_meldung, retrans, verzoegerung = [], [], [], []
paarabstand = []

print(f"   {'Run':<16}{'Frames':>7}{'eindeutig':>10}{'Meldungen':>10}   Befund")
for key in runs:
    zeiten, gesamt, luecken = frames_of(*key, NODE_WINDOW)
    n_meld = meldungen_fenster[key]
    if gesamt == 0 and n_meld == 0:
        continue
    doppelt = gesamt - len(zeiten)
    fehlend = n_meld - len(zeiten)
    befund = []
    if doppelt:
        befund.append(f"{doppelt} Retransmission(en)")
        retrans.append((key, doppelt))
    if fehlend > 0:
        befund.append(f"{fehlend} Meldung(en) ohne Frame, Luecke {', '.join(luecken)}")
        ohne_frame.append((key, fehlend, luecken))
    elif fehlend < 0:
        # Spiegelfall: ein Ereignisframe, zu dem die Zentrale nichts gemeldet
        # hat. Fuer einen Detektor auf dem Funkkanal ist das ein Anker ohne
        # Eintrag in der Referenz - also ein scheinbarer Fehlalarm.
        befund.append(f"{-fehlend} Frame(s) ohne Meldung")
        ohne_meldung.append((key, -fehlend))
    elif soll_quelle.get(key) == "api":
        # Nur bei lueckenloser Zuordnung ist die Verzoegerung sinnvoll messbar,
        # und nur bei API-Zeiten: bei der Quelle zigbee IST die Referenzzeit
        # der Funkframe, die Verzoegerung waere trivial null.
        zeitpunkte = sorted(int(r["event_epoch_ns"]) for r in rows
                            if (r["condition"], r["run"]) == key
                            and r["report_level"] in ("contact", "vibration"))
        verzoegerung += [(a - f) / NS for f, a in zip(zeiten, zeitpunkte)]
    print(f"   {key[0] + '/' + key[1]:<16}{gesamt:>7}{len(zeiten):>10}{n_meld:>10}   "
          + ("; ".join(befund) if befund else "1:1"))

print(f"\n   Ereignisframes ohne zugehoerige Meldung: {sum(n for _, n in ohne_meldung)}")
for (c, r), n in ohne_meldung:
    print(f"      {c}/{r}: {n}")

check("W16 jede Meldung ohne Frame hat eine Zaehlerluecke im selben Run",
      all(luecken for _, _, luecken in ohne_frame),
      f"{len(ohne_frame)} Run(s) betroffen: "
      + ", ".join(f"{c}/{r}" for (c, r), _, _ in ohne_frame))

print(f"\n   Ereignisse ohne Funkbeleg: {sum(n for _, n, _ in ohne_frame)} von "
      f"{sum(meldungen_fenster.values())}")
for (c, r), n, luecken in ohne_frame:
    print(f"      {c}/{r}: {n}, Zaehlerluecke {', '.join(luecken)}")
if verzoegerung:
    verzoegerung.sort()
    print(f"\n   Verzoegerung Funkframe -> Long-Poll-Zustellung: n={len(verzoegerung)}  "
          f"{verzoegerung[0]:.3f} bis {verzoegerung[-1]:.3f} s, "
          f"Median {statistics.median(verzoegerung):.3f} s")
    print("      (leicht negative Werte sind Uhrenversatz zwischen Sniffer und Client)")

# --- Bewegungsmelder: zwei Frames je Meldung
print("\n   Bewegungsmelder:")
frames_bew = melde_bew = 0
for key in runs:
    if not meldungen_bewegung[key]:
        continue
    zeiten, gesamt, luecken = frames_of(*key, NODE_MOTION)
    frames_bew += len(zeiten)
    melde_bew += meldungen_bewegung[key]
    for a, b in zip(zeiten, zeiten[1:]):
        abstand = (b - a) / NS
        if abstand < 30:
            paarabstand.append(abstand)
    if len(zeiten) != 2 * meldungen_bewegung[key]:
        print(f"      {key[0]}/{key[1]}: {len(zeiten)} Frames zu "
              f"{meldungen_bewegung[key]} Meldungen, Luecke {', '.join(luecken) or '-'}")
print(f"      insgesamt {frames_bew} Frames zu {melde_bew} Meldungen "
      f"= {frames_bew / melde_bew:.2f} Frames je Meldung")
if paarabstand:
    paarabstand.sort()
    print(f"      Abstand der beiden Frames: n={len(paarabstand)}  "
          f"{paarabstand[0]:.3f} bis {paarabstand[-1]:.3f} s, "
          f"Median {statistics.median(paarabstand):.3f} s")

check("W17 der Bewegungsmelder sendet zwei Frames je Meldung",
      abs(frames_bew - 2 * melde_bew) <= 1,
      f"{frames_bew} gegen {2 * melde_bew} erwartet")

# ---------------------------------------------------------------------------
# W19: Abstand Label -> zugeordnete Meldung (match_delta_s = Meldung - Label).
# Belegt in 5.4.1 den Satz, dass der per Tastendruck gesetzte Zeitstempel um
# mehrere Sekunden von der Meldung abweichen kann; negativ heisst, die Meldung
# kam vor dem Tastendruck. Gleiche Rechnung wie in make_thesis_numbers.py.
# ---------------------------------------------------------------------------
print("\n=== Abstand Label -> Meldung (W19) ===\n")
_ev = read_csv(GT_DIR / "eval_events.csv")
_delta = [float(r["match_delta_s"]) for r in _ev if r["match_delta_s"] != ""]
_je_aktion = collections.defaultdict(list)
for r in _ev:
    if r["match_delta_s"] != "":
        _je_aktion[r["label_action"]].append(float(r["match_delta_s"]))
print(f"   n={len(_delta)}  min {min(_delta):.2f} s  median {statistics.median(_delta):.2f} s  "
      f"max {max(_delta):.2f} s; Meldung vor dem Label: {sum(1 for d in _delta if d < 0)}"
      f"   -> \\LabelMeldungAbstandMin, \\LabelMeldungAbstandMax, \\NLabelNachMeldung")
for _a, _v in sorted(_je_aktion.items()):
    print(f"      {_a:<13} n={len(_v):>3}  {min(_v):+.2f} bis {max(_v):+.2f} s")
check("W19 jeder Label-Meldungs-Abstand liegt innerhalb der Zuordnungstoleranz",
      all(abs(d) < MATCH_TOLERANCE_S for d in _delta),
      f"Toleranz {MATCH_TOLERANCE_S} s, groesster Betrag {max(abs(d) for d in _delta):.2f} s")


print()
if _failures:
    print(f"{len(_failures)} Invariante(n) verletzt:")
    for f in _failures:
        print(f"   - {f}")
    sys.exit(1)
print("Alle Invarianten erfuellt.")
