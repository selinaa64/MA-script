#!/usr/bin/env python3
"""FF1, P0-3: Beobachtungspositionen auf gemeinsamen Ereignismengen (19.10.2026).

FF1.2 fragt nach der Erkennbarkeit DERSELBEN physischen Sensorereignisse an
A1 (Zigbee-Funk), A2 (Cloud-Verkehr tcp_443) und A3 (lokaler Long-Poll
tcp_8444). Die eingefrorenen Auswertungen stehen auf verschiedenen
Ereignismengen, weil nicht jeder Pfad in jeder Konfiguration existiert. Dieses
Skript stellt sie je Ereignismenge nebeneinander und nennt je Zeile die
Beobachtervoraussetzung. Kennzahlen aus VERSCHIEDENEN Ereignismengen sind
nicht miteinander vergleichbar; die Spalte ereignismenge trennt sie.

EREIGNISMENGEN (Zielereignisse mit anchor_status ok, Entwicklungssatz)
    D            39 Ziele, alle drei Pfade vorhanden (Client aktiv, App verbunden)
    B+D          117 Ziele, A1 und A3 (Client aktiv; A2 nur in D gekoppelt)
    C+D          79 Ziele, A1 und A2 (App verbunden; A3 nur in D)
    pooled       197 Ziele, nur A1 (Referenzzeile, keine Vergleichsbasis)

EBENEN
    Beobachtung   Kernanalyse events_folgeverkehr.csv: gibt es zum Referenz-
                  anker einen eigenen A3-Block / A2-Block (D6 +-0,5 s)?
    Erkennung     eingefrorene OOF-Auswertungen: A1 (B1_trigger), A3-Regel,
                  Fusion A1+A3 (strict, fallback), A2 (G1/G2/G3 + RegelA2),
                  Fusion A1+A2 (LR).

VORAUSSETZUNGEN
    A1   passiver Sniffer in Funkreichweite, kein Netzwerkschluessel
    A2   passiver Mitschnitt des Controller-Uplinks; ereignisgekoppelte
         Bloecke nur bei verbundener App (C, D); in A/B 0 von 118
    A3   authentifizierter, aktiv pollender lokaler API-Client (B, D); der
         Beobachter sieht nur Blockgroessen des verschluesselten Antwortverkehrs

EINGABEN (eingefroren): analysis_new/events/events_folgeverkehr.csv,
problem_b/fusion_a1a3/zusammenfassung.csv + latenz.csv,
problem_b/a3/zusammenfassung.csv, problem_b/a2/zusammenfassung.csv,
problem_b/fusion_a1a2/zusammenfassung.csv.

AUSGABE: pipeline_output/evaluation/ff1/ff1_positionen.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ff1_gemeinsam import (A2_ZUSAMMENFASSUNG, A3_ZUSAMMENFASSUNG, AUS_DIR, FOLGEVERKEHR, FUSION_A1A2, FUSION_A1A3,
                           FUSION_A1A3_LATENZ, nur_entwicklung, schreibe)

VORAUS = {"A1": "passiv, Funk, kein Schluessel",
          "A2": "passiv, eth0 Uplink; ereignisgekoppelt nur mit verbundener App",
          "A3": "authentifizierter lokaler Long-Poll-Client aktiv",
          "A1+A3": "A1 und A3 (Client aktiv)", "A1+A2": "A1 und A2 (App verbunden)"}
MENGEN = {"D": ["D"], "B+D": ["B", "D"], "C+D": ["C", "D"], "pooled": ["A", "B", "C", "D"]}
LATENZ_A1 = 4.6  # Kontext 4,5 s + ACK-Frist 0,1 s (live_tracker.ENTSCHEIDUNG_NACH_NS), Konstruktion, keine Messung


def beobachtung(fv: pd.DataFrame) -> list[dict]:
    """Ebene Beobachtung je Ereignismenge: eigener A3-/A2-Block am Anker."""
    aus = []
    for menge, konf in MENGEN.items():
        t = fv[fv["konfiguration"].isin(konf)]
        n = len(t)
        for pfad, col in (("A3", "a3_eigener"), ("A2", "a2_eigener")):
            eig = (t[col].astype(str) == "True")
            vers = t.loc[eig, f"{pfad.lower()}_versatz_s"]
            # 'eigener' (analyze_events.py, Schritt F) heisst: der naechste Kandidat liegt diesem Anker naeher als
            # jedem anderen - ohne Fensterbedingung. Bis 05.11.2026 war die Zeile als "(D6 +-0,5 s)" beschriftet;
            # die Fensterbedingung steht jetzt in einer zweiten Zeile (A2 C+D: 79/79 eigener, 73/79 in +-0,5 s).
            fenster = eig & (pd.to_numeric(t[f"{pfad.lower()}_versatz_s"], errors="coerce").abs() <= 0.5)
            for variante, treffer in (("eigener naechster Block (ohne Fensterbedingung)", eig),
                                      ("eigener Block in +-0,5 s (D6)", fenster)):
                aus.append({"ereignismenge": menge, "zielereignisse": n, "ebene": "Beobachtung", "pfad": pfad, "variante": variante,
                            "voraussetzung": VORAUS[pfad], "ereignisse_mit_sicht": int(treffer.sum()), "anteil_mit_sicht": round(treffer.mean(), 4) if n else np.nan,
                            "candidate_recall": np.nan, "macro_f1": np.nan, "alerts": np.nan, "alerts_richtig": np.nan, "fehlalarme": np.nan,
                            "baseline_h": np.nan, "alerts_baseline_je_h": np.nan,
                            "latenz_median_s": round(float(vers.median()), 3) if len(vers) else np.nan,
                            "latenz_definition": "Blockbeginn minus Zigbee-Anker (eigener Block), Median; Zeitbasis unkorrigiert (-165 ppm)",
                            "quelle": "analysis_new/events/events_folgeverkehr.csv", "hinweis": "Kernanalyse, kein Modell"})
        aus.append({"ereignismenge": menge, "zielereignisse": n, "ebene": "Beobachtung", "pfad": "A1", "variante": "52-B-Frame = Referenzanker",
                    "voraussetzung": VORAUS["A1"], "ereignisse_mit_sicht": n, "anteil_mit_sicht": 1.0 if n else np.nan, "candidate_recall": 1.0,
                    "macro_f1": np.nan, "alerts": np.nan, "alerts_richtig": np.nan, "fehlalarme": np.nan, "baseline_h": np.nan, "alerts_baseline_je_h": np.nan,
                    "latenz_median_s": np.nan, "latenz_definition": "-", "quelle": "problem_b/kandidaten_recall.csv", "hinweis": "definitorisch: der Anker ist selbst ein 52-B-Frame"})
    return aus


def erkennung() -> list[dict]:
    aus = []
    f13 = pd.read_csv(FUSION_A1A3)
    lat = pd.read_csv(FUSION_A1A3_LATENZ)
    lat = lat[lat["drift"] == "V0"]
    a3 = pd.read_csv(A3_ZUSAMMENFASSUNG)
    a2 = pd.read_csv(A2_ZUSAMMENFASSUNG)
    f12 = pd.read_csv(FUSION_A1A2)
    f12 = f12[f12["modell"] == "lr"]

    def zeile(menge, n, pfad, variante, cr, mf, alerts, richtig, fa, bh, fah, lat_s, lat_def, quelle, hinweis=""):
        return {"ereignismenge": menge, "zielereignisse": int(n), "ebene": "Erkennung (OOF)", "pfad": pfad, "variante": variante,
                "voraussetzung": VORAUS[pfad], "ereignisse_mit_sicht": np.nan, "anteil_mit_sicht": np.nan, "candidate_recall": cr,
                "macro_f1": mf, "alerts": alerts, "alerts_richtig": richtig, "fehlalarme": fa, "baseline_h": bh, "alerts_baseline_je_h": fah,
                "latenz_median_s": lat_s, "latenz_definition": lat_def, "quelle": quelle, "hinweis": hinweis}

    # A1 + A3 (B, D, B+D combined)
    for ausw, menge in (("D", "D"), ("B+D combined", "B+D")):
        g = f13[f13["auswertung"] == ausw].set_index("ausgang")
        r = g.loc["A1_B1_trigger"]
        aus.append(zeile(menge, r["zielereignisse"], "A1", "LR, B1_trigger", 1.0, r["macro_f1"], r["alerts"], r["alerts_richtig"], r["fehlalarme"], r["baseline_h"],
                         r["alerts_baseline_je_h"], LATENZ_A1, "Konstruktion: Kontext 4,5 s + ACK-Frist", "problem_b/fusion_a1a3/zusammenfassung.csv",
                         "Fehlalarm = Alert, der kein richtig gemeldetes Ziel ist (inkl. falsche Klasse am Ziel)"))
        a3r = a3[a3["auswertung"] == ausw].iloc[0]
        aus.append(zeile(menge, a3r["zielereignisse"], "A3", "Regeltabelle + Follow-up", a3r["candidate_recall"], a3r["macro_f1"], a3r["alerts"], a3r["alerts_richtig"],
                         a3r["fehlalarme"], a3r["baseline_h"], a3r["alerts_baseline_je_h"], a3r["latenz_median_s"], "entscheidbar_ns minus Zigbee-Anker (Blockende + 0,24 s Pause)",
                         "problem_b/a3/zusammenfassung.csv", f"unknown {a3r['unknown']}, davon {int(a3r['kandidaten_baseline'])} Kandidaten in Baselines ohne Alert"))
        for var in ("strict", "fallback"):
            r = g.loc[var]
            l = lat[(lat["auswertung"] == ausw) & (lat["variante"] == var)]
            aus.append(zeile(menge, r["zielereignisse"], "A1+A3", var, 1.0, r["macro_f1"], r["alerts"], r["alerts_richtig"], r["fehlalarme"], r["baseline_h"],
                             r["alerts_baseline_je_h"], float(l["latenz_median_s"].iloc[0]) if len(l) else np.nan,
                             "ueber A3 entscheidbar_ns, sonst (fallback) A1 4,6 s", "problem_b/fusion_a1a3/zusammenfassung.csv + latenz.csv",
                             "strict: ohne A3 kein Alert; fallback: ohne A3 der A1-Ausgang"))
    # A2 (D, C+D combined) und A1+A2 (LR)
    for ausw, menge in (("D", "D"), ("C+D combined", "C+D")):
        for gen in ("G1", "G2", "G3"):
            r = a2[(a2["sicht"] == ausw) & (a2["generator"] == gen)].iloc[0]
            aus.append(zeile(menge, r["zielereignisse"], "A2", f"{gen} + RegelA2", r["candidate_recall"], r["macro_f1"], r["alerts"], r["alerts_richtig"],
                             r["fehlalarme"], r["baseline_h"], r["alerts_baseline_je_h"], r["latenz_median_s"], "entscheidbar_ns minus Zigbee-Anker (Blockende + 1,78 s Pause tcp_443)",
                             "problem_b/a2/zusammenfassung.csv", f"Fehlkandidaten Baseline je h {r['fehlkandidaten_baseline_je_h']}; Baseline mit App nur {r['baseline_h']} h"))
        schema = "D" if menge == "D" else "C+D combined"
        g = f12[f12["schema"] == schema].set_index("ausgang")
        for var, pfad in (("A1_B1_trigger", "A1"), ("Fusion_B1_trigger", "A1+A2")):
            r = g.loc[var]
            aus.append(zeile(menge, r["zielereignisse"], pfad, "LR, B1_trigger" if pfad == "A1" else "Koinzidenzmerkmal, LR, B1_trigger", 1.0, r["macro_f1"], r["alerts"],
                             r["alerts_richtig"], r["fehlalarme"], r["baseline_h"], r["alerts_baseline_je_h"], LATENZ_A1, "Konstruktion: Kontext 4,5 s + ACK-Frist",
                             "problem_b/fusion_a1a2/zusammenfassung.csv", "A1-Zeile fuer C+D ist dieselbe wie in fusion_a1a2 (gleiche Roots)"))
    # pooled Referenz
    g = f12[f12["schema"] == "pooled"].set_index("ausgang").loc["A1_B1_trigger"]
    aus.append(zeile("pooled", g["zielereignisse"], "A1", "LR, B1_trigger", 1.0, g["macro_f1"], g["alerts"], g["alerts_richtig"], g["fehlalarme"], g["baseline_h"],
                     g["alerts_baseline_je_h"], LATENZ_A1, "Konstruktion", "problem_b/fusion_a1a2/zusammenfassung.csv", "Referenz: alle Konfigurationen; keine Vergleichsbasis fuer A2/A3"))
    return aus


def main() -> None:
    print("FF1 P0-3: Beobachtungspositionen auf gemeinsamen Ereignismengen")
    fv = nur_entwicklung(pd.read_csv(FOLGEVERKEHR), "events_folgeverkehr")
    fv = fv[(fv["ereignisart"] == "primaer") & (fv["anchor_status"] == "ok")]
    zeilen = beobachtung(fv) + erkennung()
    df = pd.DataFrame(zeilen)
    # Konsistenz: A1-Zeilen derselben Menge aus zwei Quellen muessen uebereinstimmen
    for menge in ("D",):
        a1 = df[(df["ereignismenge"] == menge) & (df["pfad"] == "A1") & (df["ebene"].str.startswith("Erkennung"))]
        if a1["macro_f1"].nunique() != 1 or a1["zielereignisse"].nunique() != 1:
            raise ValueError(f"A1-Zeilen fuer {menge} aus fusion_a1a3 und fusion_a1a2 stimmen nicht ueberein")
    # Beobachtungsebene: Zielzahlen muessen zu den Erkennungsmengen passen
    for menge, n_soll in (("D", 39), ("B+D", 117), ("C+D", 79), ("pooled", 197)):
        n = df[(df["ereignismenge"] == menge) & (df["ebene"] == "Beobachtung")]["zielereignisse"].iloc[0]
        if int(n) != n_soll:
            raise ValueError(f"Ereignismenge {menge}: {n} statt {n_soll} ok-Ziele")
    df = df.drop_duplicates(subset=["ereignismenge", "ebene", "pfad", "variante"]).reset_index(drop=True)
    schreibe(AUS_DIR / "ff1_positionen.csv", df)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print("\n" + df[["ereignismenge", "zielereignisse", "ebene", "pfad", "variante", "ereignisse_mit_sicht", "candidate_recall", "macro_f1",
                     "alerts_richtig", "fehlalarme", "alerts_baseline_je_h", "latenz_median_s"]].to_string(index=False))


if __name__ == "__main__":
    main()
