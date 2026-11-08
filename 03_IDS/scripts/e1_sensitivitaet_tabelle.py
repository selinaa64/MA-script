#!/usr/bin/env python3
"""Sensitivitaetsauswertung E1 mit versetzter A3-Nutzlasttabelle (02.11.2026).

Hintergrund: In den E1-Laeufen (E-C-B, 02.11.2026) sind alle 8444-Nutzlasten des Controllers um
einen konstanten Betrag kleiner als in der eingefrorenen Tabelle v1 (a3_tabelle_primary.csv), weil
der Controller zwischen dem 29.10. und dem 02.11. neu gestartet oder aktualisiert wurde (DOKU_FF2.md
E.20). Die Hauptauswertung (scripts/run_e1.py, output/e1/E-C-B/) bleibt praeregistriert und
unveraendert; sie zeigt den Befund (Fehlalarm Typ 2 ausserhalb des Stopps).

Diese Auswertung prueft, ob die Methode mit einer einzigen Kalibrierung wieder vergleichbar mit
E7 arbeitet:
  1. Versatz bestimmen, NUR am Kalibrierungslauf (Standard run01): fuer die Zielmeldungen Oeffnen
     und Schliessen (Referenzklasse aus dem Zigbee-Verkehr) die Differenz Tabellenwert minus
     beobachtete Nutzlast; sie muss fuer beide Klassen gleich sein, sonst Abbruch.
  2. Versatztabelle = jeder Eintrag der Tabelle v1 minus Versatz (nutzlast_vom - versatz), gespeichert
     als a3_tabelle_versatz.csv mit SHA-256 der Tabelle v1. Rueckstellungen und induzierte
     Erschuetterungen bleiben wie in E7 "unknown" (dort waren sie schon in E7 nicht tabellenbekannt).
  3. Dieselbe Auswertungskette wie run_e1.py (Regeln, Fenster, Indikatoren, Zellen, Hypothesen
     unveraendert), nur die Zuordnung nutzlast -> meldungsart laeuft ueber die Versatztabelle.
     Alle Laeufe werden ausgewertet; der Kalibrierungslauf ist in jeder Ausgabe als solcher
     gekennzeichnet (Spalte kalibrierungslauf), die uebrigen Laeufe sind out-of-sample.
Aufruf aus 03_IDS/:
    python scripts/e1_sensitivitaet_tabelle.py                       # Bedingung E-C-B, Kalibrierung run01
    python scripts/e1_sensitivitaet_tabelle.py --kalibrierung run02
Ausgaben nur unter 03_IDS/output/e1_sensitivitaet/<Bedingung>/ mit Praefix e1s_ (Hauptauswertung
output/e1/ bleibt unberuehrt). Status in der Thesis: Sensitivitaetsanalyse [A], kein Hauptergebnis.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids import konfig  # noqa: E402
import run_e1  # noqa: E402
sys.path.insert(0, str(konfig.BL_ROOT / "models"))
import eval_holdout as eh  # noqa: E402
from utils.configs import E1_BEDINGUNGEN  # noqa: E402

OUT = konfig.OUTPUT_DIR / "e1_sensitivitaet"
KALIBRIERKLASSEN = {"window_open": "window_open", "window_close": "window_close"}
PRAEFIX = "e1s"


def tabelle_v1() -> pd.DataFrame:
    t = pd.read_csv(konfig.A3_TABELLE)
    return t[["nutzlast_vom", "meldungsart"]].astype({"nutzlast_vom": int, "meldungsart": str})


def versatz_bestimmen(kandidaten: pd.DataFrame, run: str, tab: pd.DataFrame) -> tuple[int, pd.DataFrame]:
    """Versatz = Tabellenwert - beobachtete Nutzlast an den Zielmeldungen Oeffnen/Schliessen des Kalibrierungslaufs."""
    k = kandidaten[(kandidaten["run"] == run) & (kandidaten["gt_klasse"].isin(KALIBRIERKLASSEN))].drop_duplicates("kandidat_id")
    if k.empty:
        raise SystemExit(f"ABBRUCH: keine Zielmeldungen Oeffnen/Schliessen in {run} (Kalibrierung unmoeglich)")
    soll = {str(m): int(n) for n, m in zip(tab["nutzlast_vom"], tab["meldungsart"]) if m in KALIBRIERKLASSEN.values()}
    rows = []
    for _, z in k.iterrows():
        art = KALIBRIERKLASSEN[str(z["gt_klasse"])]
        rows.append({"run": run, "kandidat_id": z["kandidat_id"], "gt_klasse": art, "nutzlast_beobachtet": int(z["nutzlast_vom"]),
                     "nutzlast_tabelle_v1": soll[art], "versatz": soll[art] - int(z["nutzlast_vom"])})
    kal = pd.DataFrame(rows)
    werte = sorted(set(kal["versatz"]))
    if len(werte) != 1:
        raise SystemExit(f"ABBRUCH: Versatz nicht eindeutig im Kalibrierungslauf {run}: {werte} (siehe Kalibrierungstabelle)")
    return int(werte[0]), kal


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bedingung", default=sorted(E1_BEDINGUNGEN)[0])
    ap.add_argument("--kalibrierung", default="run01", help="Lauf, an dem der Versatz bestimmt wird (Standard run01)")
    ap.add_argument("--aus", default=None, help="Ausgabeordner (Standard output/e1_sensitivitaet/<Bedingung>)")
    args = ap.parse_args()
    bedingung = args.bedingung
    aus = Path(args.aus) if args.aus else OUT / bedingung
    print(f"FF2 E1 Sensitivitaet (versetzte A3-Tabelle), Spezifikation {konfig.SPEZIFIKATION_VERSION}, Bedingung {bedingung}, "
          f"Kalibrierung {args.kalibrierung}")
    if bedingung not in E1_BEDINGUNGEN:
        raise SystemExit(f"ABBRUCH: {bedingung} ist keine E1-Bedingung")

    manifest = json.loads(eh.MANIFEST_JSON.read_text(encoding="utf-8"))
    r = run_e1.laeufe_tabelle(bedingung, None)
    if args.kalibrierung not in set(r["run"]):
        raise SystemExit(f"ABBRUCH: Kalibrierungslauf {args.kalibrierung} nicht im Run-Index")
    pruef, zeitmarken = run_e1.readiness(bedingung, r, manifest)
    pr = pd.DataFrame(pruef)
    aus.mkdir(parents=True, exist_ok=True)
    pr.to_csv(aus / f"{PRAEFIX}_readiness.csv", index=False, lineterminator="\n")
    if not pr["bestanden"].all():
        raise SystemExit("ABBRUCH: Readiness nicht bestanden (dieselben Kriterien wie run_e1.py)")

    tab = tabelle_v1()
    zustand = {"versatz": None, "kalibrierung": None}

    def umsetzung(kandidaten: pd.DataFrame) -> pd.DataFrame:
        versatz, kal = versatz_bestimmen(kandidaten, args.kalibrierung, tab)
        zustand["versatz"], zustand["kalibrierung"] = versatz, kal
        tv = tab.copy()
        tv["nutzlast_v1"] = tv["nutzlast_vom"]
        tv["nutzlast_vom"] = tv["nutzlast_vom"] - versatz
        tv["versatz"] = versatz
        tv[["nutzlast_vom", "meldungsart", "nutzlast_v1", "versatz"]].to_csv(aus / "a3_tabelle_versatz.csv", index=False, lineterminator="\n")
        kal.to_csv(aus / f"{PRAEFIX}_kalibrierung.csv", index=False, lineterminator="\n")
        zu = {int(n): str(m) for n, m in zip(tv["nutzlast_vom"], tv["meldungsart"])}
        k = kandidaten.copy()
        k["meldungsart_v1"] = k["meldungsart"]
        k["meldungsart"] = [zu.get(int(n), "unknown") for n in k["nutzlast_vom"]]
        k["kalibrierungslauf"] = k["run"] == args.kalibrierung
        k.to_csv(aus / f"{PRAEFIX}_a3_kandidaten_umgesetzt.csv", index=False, lineterminator="\n")
        print(f"   Versatz {versatz} B aus {args.kalibrierung} ({len(kal)} Zielmeldungen); Zuordnung v1 -> Versatz: "
              f"{dict(k['meldungsart_v1'].value_counts())} -> {dict(k['meldungsart'].value_counts())}")
        return k

    run_e1.auswerten(bedingung, r, zeitmarken, manifest, aus, praefix=PRAEFIX, a3_umsetzung=umsetzung,
                     experiment="E1 Client-Stopp, Sensitivitaet: A3-Tabelle v1 mit konstantem Versatz (Kalibrierung an einem Lauf)",
                     zusatz_manifest={"sensitivitaet": {"versatz_b": zustand["versatz"], "kalibrierungslauf": args.kalibrierung,
                                                        "tabelle_v1_sha256": run_e1.sha(konfig.A3_TABELLE),
                                                        "tabelle_versatz": "a3_tabelle_versatz.csv",
                                                        "hauptauswertung": "output/e1/<Bedingung>/ (unveraendert, praeregistriert)"}},
                     hinweis="Sensitivitaetsauswertung: Regeln, Fenster, Indikatoren und Hypothesen wie v1; einzig die Zuordnung "
                             "nutzlast -> meldungsart laeuft ueber die um den kalibrierten Versatz verschobene Tabelle v1. "
                             "Kein Hauptergebnis; Kalibrierungslauf in-sample, uebrige Laeufe out-of-sample.")
    # Versatz (erst in der Umsetzung bestimmt) ins Manifest nachtragen
    mp = aus / "manifest.json"
    man = json.loads(mp.read_text(encoding="utf-8"))
    man["sensitivitaet"]["versatz_b"] = zustand["versatz"]
    man["sensitivitaet"]["kalibrierungstabelle"] = f"{PRAEFIX}_kalibrierung.csv"
    mp.write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Kalibrierungslauf in den Entscheidungen kennzeichnen
    e = pd.read_csv(aus / f"{PRAEFIX}_entscheidungen.csv", keep_default_na=False)
    e["kalibrierungslauf"] = e["run"] == args.kalibrierung
    e.to_csv(aus / f"{PRAEFIX}_entscheidungen.csv", index=False, encoding="utf-8", lineterminator="\n")
    print(f"   Kalibrierungslauf {args.kalibrierung} in {PRAEFIX}_entscheidungen.csv gekennzeichnet (Spalte kalibrierungslauf)")


if __name__ == "__main__":
    main()
