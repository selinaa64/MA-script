#!/usr/bin/env python3
"""FF1: Wilson-Intervalle (95 %) fuer die Anteilsgroessen, die bisher ohne Unsicherheit berichtet
werden (01.11.2026). Nur lesend auf eingefrorenen Ausgaben; keine Kennzahl wird neu gerechnet.

Eingaben:
    evaluation/ff1/ff1_positionen.csv         Positionstabelle A1/A2/A3/Fusion je Ereignismenge
                                              (alerts_richtig / zielereignisse = Recall gesamt;
                                              ereignisse_mit_sicht / zielereignisse = Anteil mit Sicht)
    problem_b/dedup/klassen.csv               Recall und Precision je Klasse (Entwicklungssatz, OOF)
    holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv, holdout/combi/kennzahlen.csv
                                              (dort stehen die Wilson-Spalten schon; hier nur zur
                                              Kontrolle nachgerechnet)
Ausgabe:
    evaluation/ff1/ff1_wilson.csv             eine Zeile je Anteil: quelle, menge, pfad/klasse,
                                              zaehler, nenner, anteil, wilson_von, wilson_bis
Aufruf aus 02_BL_events/:  python ff1_auswertung/ff1_wilson.py
Hinweis: Die Intervalle beschreiben die Unsicherheit eines Anteils bei n Ereignissen desselben
Testbeds; sie sind keine Aussage ueber andere Installationen (Ereignisse derselben Aufnahme sind
nicht unabhaengig).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ff1_gemeinsam import AUS_DIR, PROBLEM_B_DIR, schreibe, wilson  # noqa: E402
from utils.configs import HOLDOUT_DIR  # noqa: E402


def zeile(quelle: str, menge: str, einheit: str, groesse: str, k: int, n: int) -> dict:
    von, bis = wilson(k, n) if n else (float("nan"), float("nan"))
    return {"quelle": quelle, "menge": menge, "einheit": einheit, "groesse": groesse, "zaehler": int(k), "nenner": int(n),
            "anteil": round(k / n, 4) if n else float("nan"), "wilson_von": round(von, 4), "wilson_bis": round(bis, 4)}


def main() -> None:
    zeilen = []
    pos = pd.read_csv(AUS_DIR / "ff1_positionen.csv", keep_default_na=False)
    for _, r in pos.iterrows():
        n = int(r["zielereignisse"])
        einheit = f"{r['pfad']} {r['variante']}".strip()
        if str(r["ereignisse_mit_sicht"]) not in ("", "nan"):
            zeilen.append(zeile("ff1_positionen", r["ereignismenge"], einheit, "anteil_mit_sicht", int(float(r["ereignisse_mit_sicht"])), n))
        if str(r["alerts_richtig"]) not in ("", "nan"):
            zeilen.append(zeile("ff1_positionen", r["ereignismenge"], einheit, "recall_gesamt", int(float(r["alerts_richtig"])), n))
    kl = pd.read_csv(PROBLEM_B_DIR / "dedup" / "klassen.csv", keep_default_na=False)
    kl = kl[(kl["schema"] == "pooled") & (kl["modell"] == "lr") & (kl["variante"] == "B1_trigger")]
    for _, r in kl.iterrows():
        zeilen.append(zeile("dedup_klassen lr B1_trigger", "pooled", r["klasse"], "recall", int(r["richtig_gemeldet"]), int(r["zielereignisse"])))
        zeilen.append(zeile("dedup_klassen lr B1_trigger", "pooled", r["klasse"], "precision", int(r["richtig_gemeldet"]), int(r["meldungen_der_klasse"])))
    for name, pfad in (("holdout_gen", HOLDOUT_DIR / "gen_technischer_rerun_rohdatenpfad" / "kennzahlen.csv"),
                       ("holdout_combi", HOLDOUT_DIR / "combi" / "kennzahlen.csv")):
        if not pfad.exists():
            continue
        h = pd.read_csv(pfad, keep_default_na=False)
        for _, r in h.iterrows():
            zeilen.append(zeile(name, f"{r['sicht']} {r['variante']} {r['modell']} {r['ausgang']}", "alle", "recall_gesamt",
                                int(r["alerts_richtig"]), int(r["zielereignisse"])))
    aus = pd.DataFrame(zeilen)
    schreibe(AUS_DIR / "ff1_wilson.csv", aus)
    pd.set_option("display.width", 200)
    print(aus[aus["quelle"] != "holdout_combi"].head(40).to_string(index=False))


if __name__ == "__main__":
    main()
