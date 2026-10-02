#!/usr/bin/env python3
"""Problem B, Stufe 1: Kandidatenstrom aus dem Zigbee-Verkehr (Sicht A1).

Problem B fragt: kann ein Beobachter die Aktionen im LAUFENDEN Verkehr
finden, ohne die Ereigniszeitpunkte zu kennen? Dieser Schritt erzeugt dafuer
den Roh-Kandidatenstrom und zu jedem Kandidaten den Kontext und die Merkmale.

WAS DIESER SCHRITT LIEST - UND WAS NICHT
    Gelesen werden der Run-Index (welche Runs, Gueltigkeitsfenster) und die
    aufbereiteten Zigbee-Frames. NICHT gelesen wird irgendeine Referenz:
    keine Ground Truth, keine API-Zeiten, keine Labels, keine Ankertabelle,
    keine Sperrintervalle, keine Fensterliste von Problem A. Die Referenz
    wird erst in eval_candidates.py an den fertigen Strom gehaengt, und nur
    zum Bewerten.
    E-W-B-GEN (Holdout) und E-COMBI (Stresstest) werden nicht gelesen.

KANDIDAT
    Jeder Datenframe (IEEE 802.15.4 Rahmenart 'Daten') der Laenge
    KANDIDAT_LAENGEN_B (52 B) von einem Sensorknoten an den Koordinator, der
    keine Funkwiederholung ist.
        Sensorknoten    jeder Sender ausser dem Koordinator (Kurzadresse
                        0x0000, per Spezifikation fest) und Broadcast
        Wiederholung    is_retransmission aus der Aufbereitung: der
                        unverschluesselt uebertragene Frame-Counter war schon
                        einmal da. Die Wiederholung eines Kandidaten ist kein
                        zweiter Kandidat
    Das ist dieselbe Bedingung wie beim Hard Negative hn_bericht_52b von
    Problem A, nur ohne jede Filterung:
        - keine Sperrintervalle, keine Ueberschneidungspruefung
        - ereignisnahe Folgekandidaten bleiben (induzierte Erschuetterung,
          Rueckstellung, zweiter Bewegungsaustausch)
        - der 2-h-Bericht bleibt
    Jeder Kandidat steht in zeitlicher Reihenfolge im Strom; aufeinander
    folgende Kontexte duerfen sich ueberlappen.

KONTEXT UND MERKMALE (eingefroren, docs/problem_a_freeze.md)
    Kontext: Kandidat -0,5 s bis +4,5 s (VOR_NS, NACH_NS aus build_windows).
    Merkmale: die 13 Spalten der Variante 'kern+abstand', gerechnet mit
    build_features.funkmerkmale und build_features.Funkverkehr - denselben
    Funktionen wie in Problem A, unveraendert. Es gibt keine zweite
    Implementierung der Merkmale.

    FOKUS. In Problem B liefert der Kandidat den Fokus: funkmerkmale bekommt
    Knoten und Zeitpunkt des Kandidaten uebergeben (Parameter fokus) und
    wendet die Fokus-Regel von Problem A nicht an. Zeitmerkmale beziehen sich
    auf den Kandidaten; zweiter_52_vorhanden und zweiter_52_abstand_s meinen
    einen 52-B-Frame desselben Knotens NACH dem Kandidaten. Die Zaehler
    gelten fuer den ganzen Kontext.
    Zur Kontrolle rechnet der Schritt je Kandidat auch, was die Regel von
    Problem A als Fokus gewaehlt haette (regel_fokus_ist_kandidat). Sie
    weicht bei 3 von 457 Kandidaten ab: zweimal liegt in den 0,5 s davor ein
    Frame des anderen Knotens, einmal ein frueherer 52-B-Frame desselben
    Knotens.

ROOT UND IMMEDIATE FOLLOW-UP (D2, Regel R1, entschieden 02.10.2026)
    Je Knoten im Run, nur aus kandidat_ns und knoten_im_run:
        - der erste Kandidat ist Root-Kandidat
        - ein Kandidat, der weniger als NACH_NS (4,5 s) nach dem letzten
          Root-Kandidaten liegt, ist immediate_followup
        - ein immediate_followup verschiebt den Root-Zeitpunkt NICHT
        - sobald ein Kandidat mindestens NACH_NS nach dem letzten Root liegt,
          ist er wieder Root
    R1 ist KEINE Zuordnung zu einem Elternereignis: sie sagt nur, dass ein
    Kandidat im Kontext eines frueheren liegt und deshalb nicht eigens
    klassifiziert wird. Dass ein Vorgaenger fehlt, unterdrueckt nichts: der
    Kandidat ist dann selbst Root.
    Entwicklungsbefund (eval_candidates.py): R1 markiert 118 Kandidaten -
    68 induzierte Erschuetterungen, 49 zweite Bewegungsaustausche, 1
    Rueckstellung, kein Zielereignis. Es bleiben 339 Root-Kandidaten.
    Eine zeitbasierte Regel fuer die Rueckstellung gibt es nicht.

    Die Kurzadresse dient nur intern zum Gruppieren. Ausgegeben wird je
    Kandidat knoten_im_run: eine Nummer in der Reihenfolge des ersten
    Auftretens im Run (k1, k2 ...). Sie gilt nur innerhalb des Runs, ist
    keine Geraeteidentitaet und kein Merkmal; die spaetere Verknuepfung von
    Folgekandidaten (D2) braucht sie, um 'derselbe Knoten' zu sagen.

    kontext_vollstaendig ist False, wenn der Kontext ueber das
    Gueltigkeitsfenster des Runs hinausragt. Solche Kandidaten bleiben im
    Strom.

AUSGABE
    problem_b/kandidaten_roh.csv      der Strom: Run, Zeit, Knoten im Run,
                                      Kontextgrenzen, QC-Spalten, 13 Merkmale
    problem_b/kandidaten_runs.csv     je Run: Dauer, Kandidaten, je Stunde
Keine Spalte dieser Dateien stammt aus einer Referenz.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, OUTPUT_ROOT, PREPARED_ZIGBEE_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import KANDIDAT_LAENGEN_B, KOORDINATOR, lade_kanal, schreibe_csv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_features import KEIN_SENSOR, Funkverkehr, funkmerkmale
from build_windows import AUSGESCHLOSSEN, NACH_NS, VOR_NS, lade_runs

AUS_DIR = OUTPUT_ROOT / "problem_b"
KANDIDATEN_CSV = AUS_DIR / "kandidaten_roh.csv"
RUNS_CSV = AUS_DIR / "kandidaten_runs.csv"

# Die eingefrorene Variante 'kern+abstand' (docs/problem_a_freeze.md,
# Abschnitt 4). Aus dem Manifest gelesen, nicht noch einmal aufgezaehlt.
MANIFEST_A1 = FEATURES_DIR / "a1_pooled" / "manifest.json"
VARIANTE = "kern+abstand"


def merkmalsspalten() -> list[str]:
    import json
    spalten = json.loads(MANIFEST_A1.read_text(encoding="utf-8"))["varianten"][VARIANTE]
    if len(spalten) != 13:
        raise ValueError(f"Variante {VARIANTE} hat {len(spalten)} statt 13 Spalten")
    return spalten


def kandidaten_eines_runs(zigbee: pd.DataFrame) -> pd.DataFrame:
    """Zeit und Sender der Kandidaten eines Runs, nach Zeit sortiert. Benutzt
    nur Felder, die ein Beobachter ohne Schluessel sieht."""
    ist = ((zigbee["wpan_frame_type"] == "0x0001")
           & (zigbee["wpan_dst16"] == KOORDINATOR)
           & ~zigbee["wpan_src16"].isin(KEIN_SENSOR)
           & zigbee["frame_len"].isin(KANDIDAT_LAENGEN_B)
           & (zigbee["is_retransmission"] != "True"))
    k = zigbee.loc[ist, ["epoch_ns", "wpan_src16"]].sort_values("epoch_ns")
    return k.reset_index(drop=True)


def main() -> None:
    runs = lade_runs()
    runs = runs[runs["rolle"] == "entwicklung"]
    if set(runs["condition"]) & set(AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Runliste")
    spalten = merkmalsspalten()

    zeilen, je_run = [], []
    for r in runs.itertuples(index=False):
        zigbee = lade_kanal(PREPARED_ZIGBEE_DIR / r.condition / r.run
                            / f"{r.condition}_{r.run}_ZIGBEE.csv")
        funk = Funkverkehr(zigbee)
        kand = kandidaten_eines_runs(zigbee)
        # Knoten im Run: Nummer nach erstem Auftreten als Sender irgendeines
        # Sensor-Datenframes (nicht nur der Kandidaten), damit sie nicht davon
        # abhaengt, ob ein Knoten in diesem Run einen Kandidaten sendet
        reihenfolge = list(dict.fromkeys(funk.k2c_knoten))
        for i, (t, adresse) in enumerate(zip(kand["epoch_ns"], kand["wpan_src16"])):
            t, start, ende = int(t), int(t) - VOR_NS, int(t) + NACH_NS
            m = funkmerkmale(funk, start, ende, t, r.valid_from_ns, fokus=(adresse, t))
            regel = funkmerkmale(funk, start, ende, t, r.valid_from_ns)["fokus_ns"]
            zeilen.append({
                "kandidat_id": f"{r.condition}_{r.run}_k{i + 1:05d}",
                "condition": r.condition, "run": r.run, "konfiguration": r.konfiguration,
                "aufnahmeart": r.art,
                "kandidat_ns": t, "t_rel_s": round((t - r.valid_from_ns) / 1e9, 3),
                "knoten_im_run": f"k{reihenfolge.index(adresse) + 1}",
                "start_ns": start, "end_ns": ende,
                "kontext_vollstaendig": bool(start >= r.valid_from_ns
                                             and ende <= r.valid_to_ns),
                "fokus_quelle": m["focus_source"],
                "regel_fokus_ist_kandidat": bool(regel == t),
            } | {s: m[s] for s in spalten})
        dauer_h = (r.valid_to_ns - r.valid_from_ns) / 3.6e12
        je_run.append({"condition": r.condition, "run": r.run,
                       "konfiguration": r.konfiguration, "aufnahmeart": r.art,
                       "dauer_h": round(dauer_h, 4), "kandidaten": len(kand),
                       "kandidaten_pro_h": round(len(kand) / dauer_h, 3),
                       "knoten_mit_kandidat": kand["wpan_src16"].nunique()})

    k = pd.DataFrame(zeilen)
    # --- Invarianten ---
    if k["kandidat_id"].duplicated().any():
        raise ValueError("kandidat_id nicht eindeutig")
    if not all(k.groupby(["condition", "run"])["kandidat_ns"].apply(
            lambda x: x.is_monotonic_increasing)):
        raise ValueError("Kandidatenstrom nicht zeitlich sortiert")
    if k.duplicated(["condition", "run", "kandidat_ns", "knoten_im_run"]).any():
        raise ValueError("Derselbe Frame zweimal im Strom")
    if (k["n_k2c_52"] < 1).any() or (k["fokus_quelle"] != "kandidat").any():
        raise ValueError("Kandidat ohne 52-B-Frame im eigenen Kontext oder Fokus nicht "
                         "der Kandidat")

    # --- R1: Root / immediate_followup, nur aus kandidat_ns und knoten_im_run ---
    k["r1_rolle"] = "root"
    for _, g in k.groupby(["condition", "run", "knoten_im_run"], sort=False):
        letzter_root = None
        for idx, t in zip(g.index, g["kandidat_ns"]):
            if letzter_root is not None and t - letzter_root < NACH_NS:
                k.at[idx, "r1_rolle"] = "immediate_followup"
            else:
                letzter_root = t
    spalten_vorn = [s for s in k.columns if s not in spalten + ["r1_rolle"]]
    k = k[spalten_vorn + ["r1_rolle"] + spalten]
    verboten = [s for s in k.columns
                if any(x in s for x in ("src16", "dst16", "addr", "eui", "gt_", "label",
                                        "event", "klasse"))]
    if verboten:
        raise ValueError(f"Adress- oder Referenzspalte im Kandidatenstrom: {verboten}")

    schreibe_csv(KANDIDATEN_CSV, k.to_dict("records"))
    schreibe_csv(RUNS_CSV, je_run)

    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    j = pd.DataFrame(je_run)
    print(f"Kandidatenstrom Problem B (Zigbee/A1): {len(k)} Kandidaten in {len(j)} Runs, "
          f"{len(spalten)} Merkmale ({VARIANTE})")
    print(f"   {KANDIDATEN_CSV}")
    print("\n1. Kandidaten je Aufnahmeart und Konfiguration (Kandidaten / Stunden = je Stunde)")
    g = j.groupby(["aufnahmeart", "konfiguration"]).agg(
        runs=("run", "size"), kandidaten=("kandidaten", "sum"), stunden=("dauer_h", "sum"))
    g["je_stunde"] = (g["kandidaten"] / g["stunden"]).round(2)
    drucke(g.round(2))
    print("\n2. Baselines je Run")
    drucke(j[j["aufnahmeart"] == "baseline"].set_index(["condition", "run"])[
        ["konfiguration", "dauer_h", "kandidaten", "kandidaten_pro_h"]])
    print("\n3. Kontext und Fokus")
    print(f"   Kontext nicht ganz im Gueltigkeitsfenster: "
          f"{int((~k['kontext_vollstaendig']).sum())}")
    print(f"   Fokus ist der Kandidat (uebergeben): {len(k)} von {len(k)}; die Regel von "
          f"Problem A haette ihn bei {int(k['regel_fokus_ist_kandidat'].sum())} gewaehlt")
    print(f"   R1: {k['r1_rolle'].value_counts().to_dict()}")
    print(f"   Knoten im Run: {k['knoten_im_run'].value_counts().to_dict()}")
    print(f"\n4. Nicht gelesen: {', '.join(sorted(AUSGESCHLOSSEN))}; keine Referenzdatei. "
          f"Bedingungen im Strom: {sorted(set(k['condition']))}")


if __name__ == "__main__":
    main()
