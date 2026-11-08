#!/usr/bin/env python3
"""Invariantenpruefung der aufbereiteten Paketdaten (Stufe 2, Teil B).

Prueft alle Dateien unter pipeline_output/prepared/ gegen ihre Quellen.
Mehrere Pruefungen rechnen gegen capture_meta.csv und die Stufe-1-CSVs,
nicht gegen das Manifest - sonst waere es eine Selbstbestaetigung.

Das Skript schreibt nichts und endet mit Code 1, wenn eine Invariante
verletzt ist.

Pruefungen P1-P15; P12/P14 und die INFO-Zeilen dahinter (Verteilung der
Wiederholungen, Abstaende) belegen Ergebnis und Plausibilisierung der
Retransmissionsmarkierung in Abschnitt 5.2.5; der Block Funkverlust (K28,
P15) belegt die Zaehlerluecken je Knoten (Makros NFunkverlust*).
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
from utils.configs import (ANALYSIS_DIR, CAPTURE_META_CSV, FF2_BEDINGUNGEN, PREPARED_DIR,
                           PREPARED_ETH_DIR, PREPARED_ZIGBEE_DIR)
from prepare.build_zigbee_ground_truth import DEVICES as ZIGBEE_GERAETE

NS = 10 ** 9

# Obergrenze fuer den Anteil verworfener Pakete je Run.
#
# Das ist keine logische Invariante, sondern eine Plausibilitaetsgrenze gegen
# Regressionen: waere die Fensterberechnung kaputt, wuerde hier ein Vielfaches
# stehen. Beobachtetes Maximum ist 1,93 % (B-B/run04).
#
# Der Paketanteil darf den Zeitanteil deutlich uebersteigen - in B-B/run04
# gehen 1,93 % der Pakete auf 0,49 % der Zeit verloren, weil der Verkehr in
# Schueben kommt und am Ende der Aufnahme ein solcher Schub liegt. Ein
# Vergleich beider Anteile taugt deshalb nicht als Pruefung.
MAX_VERWORFEN_JE_RUN = 0.05

# Groesste Sendepause auf eth0 im gesamten Datensatz laut Stufe-1-QC.
# Sie entspricht dem 10-Sekunden-Takt des Hintergrundverkehrs und ist der
# empfindlichste Ausfalldetektor der Pipeline (K10). FF2-Bestaetigungslaeufe
# (utils.configs.FF2_BEDINGUNGEN) sind ausgenommen: dort ist der Client absichtlich
# gestoppt (E1, 02.11.2026: 59,98 s ohne eth0-Paket), ihre Pause wird nur berichtet.
ETH_MAX_PAUSE_S = 10.5

_failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"{'OK    ' if ok else 'FEHLER'}  {name}" + (f"   {detail}" if detail else ""))
    if not ok:
        _failures.append(name)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


manifest = read_csv(PREPARED_DIR / "prepare_manifest.csv")
meta = read_csv(CAPTURE_META_CSV)
windows = {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
           for r in read_csv(PREPARED_DIR / "run_index.csv")
           if str(r["usable"]).strip().lower() == "true"}

print("=== Vollstaendigkeit ===\n")

# Soll aus dem Run-Index statt einer festen Zahl: die fruehere 64 stammte aus
# dem Stand mit 32 Runs und schlug nach neuen Aufnahmen faelschlich an.
check("P1  eine Datei je Kanal und Run", len(manifest) == 2 * len(windows),
      f"{len(manifest)} gegen {2 * len(windows)}")

# Gegen capture_meta.csv, also gegen capinfos und nicht gegen Stufe 1.
soll = {(r["condition"], r["run"], r["channel"].lower()): int(r["packet_count"])
        for r in meta}
abweichung = []
for m in manifest:
    key = (m["condition"], m["run"], m["channel"])
    if soll.get(key) != int(m["n_eingelesen"]):
        abweichung.append(f"{key}: {m['n_eingelesen']} gegen {soll.get(key)}")
check("P2  eingelesene Paketzahl stimmt mit capinfos ueberein",
      not abweichung, "; ".join(abweichung[:5]))

bilanz = [m for m in manifest
          if int(m["n_geschrieben"]) + int(m["n_vor_fenster"]) + int(m["n_nach_fenster"])
          != int(m["n_eingelesen"])]
check("P3  geschrieben + vor + nach Fenster = eingelesen",
      not bilanz, "; ".join(f"{m['condition']}/{m['run']}" for m in bilanz[:5]))

print("\n=== Inhalt der aufbereiteten Dateien ===\n")

unsortiert, negative_iat, ausserhalb, ns_falsch, trel_falsch, index_falsch = [], [], [], [], [], []
retrans_abweichend: list[str] = []
retrans_abstaende_ms: list[float] = []
# Security-Counter je Datei und Quellgeraet (EUI-64) fuer die Zaehlerluecken (K28)
zaehler_je_datei_eui: dict[tuple[str, str], set[int]] = collections.defaultdict(set)
retrans_wiederholungen: collections.Counter = collections.Counter()
retrans_je_knoten = collections.Counter()
retrans_gesamt = 0
max_pause_eth = 0.0
max_pause_eth_ff2 = 0.0
geschrieben_gesamt = 0

for ordner, endung, kanal in ((PREPARED_ETH_DIR, "ETH0", "eth0"),
                              (PREPARED_ZIGBEE_DIR, "ZIGBEE", "zigbee")):
    for pfad in sorted(ordner.glob(f"*/*/*_{endung}.csv")):
        condition, run = pfad.parent.parent.name, pfad.parent.name
        valid_from, valid_to = windows[(condition, run)]
        zeilen = read_csv(pfad)
        geschrieben_gesamt += len(zeilen)
        name = f"{condition}/{run}"

        vorheriges = None
        zuletzt_je_frame: dict[tuple[str, str], dict] = {}
        for index, z in enumerate(zeilen):
            ns = int(z["epoch_ns"])

            # K2: der Integerwert muss exakt dem Text entsprechen.
            if ns != int(Decimal(z["frame_time_epoch"]) * NS):
                ns_falsch.append(name)
            # K12
            if not valid_from <= ns <= valid_to:
                ausserhalb.append(name)
            # K1
            if vorheriges is not None and ns < vorheriges:
                unsortiert.append(name)
            if z["iat_s"] and float(z["iat_s"]) < 0:
                negative_iat.append(name)
            if abs(float(z["t_rel_s"]) - (ns - valid_from) / NS) > 1e-9:
                trel_falsch.append(name)
            if int(z["pkt_index"]) != index:
                index_falsch.append(name)
            if kanal == "eth0" and z["iat_s"]:
                if condition in FF2_BEDINGUNGEN:
                    max_pause_eth_ff2 = max(max_pause_eth_ff2, float(z["iat_s"]))
                else:
                    max_pause_eth = max(max_pause_eth, float(z["iat_s"]))
            if z.get("is_retransmission") == "True":
                retrans_je_knoten[z.get("wpan_src16", "")] += 1
                retrans_gesamt += 1
            # K29, Plausibilitaet: eine MAC-Wiederholung traegt dieselbe
            # Sequenznummer und dieselbe Laenge wie die vorangehende Aussendung
            # desselben Frames (gleiche Kurzadresse, gleicher Security-Counter).
            if kanal == "zigbee" and z.get("zbee_sec_counter"):
                schluessel = (z.get("wpan_src16", ""), z["zbee_sec_counter"])
                if z.get("is_retransmission") == "True":
                    vorige = zuletzt_je_frame[schluessel]
                    if (vorige["wpan_seq_no"], vorige["frame_len"]) != (z["wpan_seq_no"], z["frame_len"]):
                        retrans_abweichend.append(name)
                    retrans_abstaende_ms.append((ns - int(vorige["epoch_ns"])) / 1e6)
                    retrans_wiederholungen[(name, schluessel)] += 1
                zuletzt_je_frame[schluessel] = z
                if z.get("zbee_sec_src64"):
                    zaehler_je_datei_eui[(name, z["zbee_sec_src64"])].add(int(z["zbee_sec_counter"]))
            vorheriges = ns

check("P4  Zeitstempel in jeder Datei aufsteigend (K1)",
      not unsortiert, ", ".join(sorted(set(unsortiert))[:5]))
check("P5  kein negativer Paketabstand",
      not negative_iat, ", ".join(sorted(set(negative_iat))[:5]))
check("P6  epoch_ns entspricht exakt frame_time_epoch (K2)",
      not ns_falsch, ", ".join(sorted(set(ns_falsch))[:5]))
check("P7  jedes Paket liegt im Gueltigkeitsfenster (K12)",
      not ausserhalb, ", ".join(sorted(set(ausserhalb))[:5]))
check("P8  t_rel_s entspricht epoch_ns minus valid_from",
      not trel_falsch, ", ".join(sorted(set(trel_falsch))[:5]))
check("P9  pkt_index ist lueckenlos ab 0",
      not index_falsch, ", ".join(sorted(set(index_falsch))[:5]))
check("P10 Gesamtzahl stimmt mit dem Manifest ueberein",
      geschrieben_gesamt == sum(int(m["n_geschrieben"]) for m in manifest),
      f"{geschrieben_gesamt}")

print("\n=== Erhaltene Eigenschaften aus Stufe 1 ===\n")

check("P11 groesste Sendepause auf eth0 unveraendert klein (K10; ohne FF2-Laeufe)",
      max_pause_eth <= ETH_MAX_PAUSE_S, f"{max_pause_eth:.2f} s; FF2-Laeufe (Client-Stopp) {max_pause_eth_ff2:.2f} s")

print(f"   Retransmissions je Knoten (K29): "
      f"{dict(sorted(retrans_je_knoten.items()))}  Summe {retrans_gesamt}")
check("P12 Retransmissions gefunden und markiert", retrans_gesamt > 0)
check("P14 jede Retransmission traegt Sequenznummer und Framelaenge der vorangehenden Aussendung",
      not retrans_abweichend, ", ".join(sorted(set(retrans_abweichend))[:5]))
# Zahlen fuer Abschnitt 5.2.5 (Ergebnis der Markierung); dieselbe Rechnung wie in
# make_thesis_numbers.py, hier damit die Thesiszahlen im Pruefskript sichtbar sind.
je_anzahl = collections.Counter(retrans_wiederholungen.values())
print(f"   {retrans_gesamt} Retransmissions von {len(retrans_wiederholungen)} Ursprungsframes: "
      f"einmal {je_anzahl.get(1, 0)}, zweimal {je_anzahl.get(2, 0)}, dreimal {je_anzahl.get(3, 0)}, "
      f"hoechstens {max(je_anzahl) if je_anzahl else 0} Wiederholungen"
      f"   -> \\NRetransmissions, \\NRetransFrames, \\NRetransFramesEinmal/Zweimal/Dreimal, "
      f"\\NRetransMaxWiederholungen")
if retrans_abstaende_ms:
    print(f"   Abstand zur vorangehenden Aussendung: min {min(retrans_abstaende_ms):.1f} ms | "
          f"Median {statistics.median(retrans_abstaende_ms):.1f} ms | max {max(retrans_abstaende_ms):.1f} ms"
          f"   -> \\RetransAbstandMinMs, \\RetransAbstandMedianMs, \\RetransAbstandMaxMs")

print("\n=== Beschnitt durch das Gueltigkeitsfenster (K12) ===\n")

print(f"   {'Run':<16}{'eth vor':>9}{'eth nach':>10}{'zb vor':>9}{'zb nach':>9}")
je_run = collections.defaultdict(dict)
for m in manifest:
    je_run[(m["condition"], m["run"])][m["channel"]] = m
verworfen = 0
for key in sorted(je_run):
    e, z = je_run[key].get("eth0", {}), je_run[key].get("zigbee", {})
    summe = sum(int(x.get(k, 0)) for x in (e, z) for k in ("n_vor_fenster", "n_nach_fenster"))
    verworfen += summe
    if summe:
        print(f"   {key[0] + '/' + key[1]:<16}{e.get('n_vor_fenster', 0):>9}"
              f"{e.get('n_nach_fenster', 0):>10}{z.get('n_vor_fenster', 0):>9}"
              f"{z.get('n_nach_fenster', 0):>9}")
ein = sum(int(m["n_eingelesen"]) for m in manifest)
je_kanal = {k: sum(int(m["n_vor_fenster"]) + int(m["n_nach_fenster"])
                   for m in manifest if m["channel"] == k) for k in ("eth0", "zigbee")}
print(f"\n   {ein} Pakete eingelesen, {geschrieben_gesamt} geschrieben, "
      f"{verworfen} verworfen ({100 * verworfen / ein:.3f} %)"
      f"   -> \\NPaketeGesamt, \\NPaketeAufbereitet, \\NPaketeBeschnitten, \\NPaketeBeschnittenAnteil")
print(f"   davon eth0 {je_kanal['eth0']}, zigbee {je_kanal['zigbee']}")

je_run_anteil = []
for key, kanaele in je_run.items():
    run_ein = sum(int(x["n_eingelesen"]) for x in kanaele.values())
    run_weg = sum(int(x["n_vor_fenster"]) + int(x["n_nach_fenster"])
                  for x in kanaele.values())
    je_run_anteil.append((run_weg / run_ein, key))
je_run_anteil.sort(reverse=True)
schlimmster, wo = je_run_anteil[0]
check("P13 kein Run verliert mehr als 5 % seiner Pakete am Fensterrand",
      schlimmster < MAX_VERWORFEN_JE_RUN,
      f"Maximum {100 * schlimmster:.2f} % ({wo[0]}/{wo[1]})")

print("\n=== Funkverlust: Luecken im Security-Counter je Quellgeraet (K28) ===\n")

# Dieselbe Rechnung wie counter_gaps() in analyze_traffic.py und die Aufteilung
# nach Rolle aus make_thesis_numbers.py: fehlende Zaehlerstaende zwischen zwei
# beobachteten Werten desselben Geraets innerhalb des Fensters. Untere Schranke:
# nur gesicherte Frames tragen einen Zaehler.
rolle_je_eui = {eui: d["role"] for eui, d in ZIGBEE_GERAETE.items()}
fehlend_je_rolle: collections.Counter = collections.Counter()
fehlend_je_run: collections.Counter = collections.Counter()
groesste_luecke = 0
for (run_name, eui), werte in zaehler_je_datei_eui.items():
    w = sorted(werte)
    for a, b in zip(w, w[1:]):
        if b - a - 1 > 0:
            fehlend_je_rolle[rolle_je_eui.get(eui, "coordinator")] += b - a - 1
            fehlend_je_run[run_name] += b - a - 1
            groesste_luecke = max(groesste_luecke, b - a - 1)
n_runs_zigbee = len({k[0] for k in zaehler_je_datei_eui})
funkverlust = sum(fehlend_je_rolle.values())
print(f"   {funkverlust} nicht beobachtete Frames in {len(fehlend_je_run)} Aufnahmen, "
      f"{n_runs_zigbee - len(fehlend_je_run)} Aufnahmen ohne Luecke, groesste Luecke {groesste_luecke}"
      f"   -> \\NFunkverlustFrames, \\NFunkverlustRuns, \\NFunkverlustRunsOhne, \\FunkverlustMaxLuecke")
print(f"   davon Koordinator {fehlend_je_rolle['coordinator']}, Bewegungsmelder {fehlend_je_rolle['motion']}, "
      f"Fenster-/Erschuetterungssensor {fehlend_je_rolle['contact_vibration']}"
      f"   -> \\NFunkverlustKoordinator, \\NFunkverlustBewegung, \\NFunkverlustKontakt")
traffic_csv = ANALYSIS_DIR / "traffic_volume.csv"
if traffic_csv.exists():
    tv = [r for r in read_csv(traffic_csv) if r["channel"] == "ZIGBEE"]
    check("P15 Funkverlust je Knoten summiert sich zu loss_frames aus analyze_traffic.py",
          funkverlust == sum(int(r["loss_frames"] or 0) for r in tv)
          and groesste_luecke == max(int(r["loss_max_gap"] or 0) for r in tv),
          f"{funkverlust} gegen {sum(int(r['loss_frames'] or 0) for r in tv)}")
else:
    print("   INFO  traffic_volume.csv fehlt, kein Abgleich mit analyze_traffic.py")

print()
if _failures:
    print(f"{len(_failures)} Invariante(n) verletzt:")
    for f in _failures:
        print(f"   - {f}")
    sys.exit(1)
print("Alle Invarianten erfuellt.")
