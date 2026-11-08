#!/usr/bin/env python3
"""FF2.3: Konflikt- und Fehlerursachenanalyse auf E0 (primaere OOF-Zellen) und E7 (Fallstudie).

Liest nur vorhandene Ausgaben (Protokoll v2, Abschnitt 14; keine Regel-, Schwellen- oder Modellaenderung):
    output/e0_entscheidungen.csv, output/e7/E-V-B/e7_entscheidungen.csv
    zugestellte Meldung je Root: api_events.csv (ueber eingaben.a3_oracle bzw. e7.api_zustellungen)
    A3-Blockreferenz (nur Spalte a3_block_referenz): 02_BL_events/pipeline_output/problem_b/a3/kandidaten_gt.csv (E0, B+D combined, Testrolle)
                          output/e7/E-V-B/holdoutpfad/a3_kandidaten.csv (E7, Variante primary)
Ausgaben unter output/ff23/:
    ff23_e0_ursachen.csv        eine Zeile je Entscheidung bzw. unterdrueckter Zielmeldung und Zelle
    ff23_e0_zusammenfassung.csv je Zelle: A1-/A3-Status, Kettenkonsistenz, Klassenkonflikte, Ursachen
    ff23_e7_ursachen.csv, ff23_e7_zusammenfassung.csv   dasselbe fuer E7 (mit Phase)
    manifest.json               SHA-256 der Eingaben und Ausgaben
und output/thesis/tab_ff23_ursachen.tex (primaere E0-Zellen).
Die Diagnosezellen '*xdetektor_insample' stehen in den CSV mit rolle = diagnose, nicht in der Tabelle.

Aufruf aus 03_IDS/:  python scripts/ff23_ursachen.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.e7 import api_zustellungen  # noqa: E402
from ids.eingaben import a3_oracle, runs  # noqa: E402
from ids.ursachen import analysiere, zusammenfassung  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import ZELLEN_NAME, tex  # noqa: E402

OUT = konfig.OUTPUT_DIR
AUS = OUT / "ff23"
# E7: alle ausgewerteten Laeufe (01.11.2026: output/e7/E-V-B = run01, output/e7/E-V-B_run03 = run03);
# E1 (Client-Stopp, E-C-B): output/e1/E-C-B = run01-run03 (02.11.2026).
FALLSTUDIEN = {
    "e7": sorted(p for p in konfig.E7_OUTPUT_DIR.glob("E-V-B*") if (p / "e7_entscheidungen.csv").exists()),
    "e1": sorted(p for p in (konfig.OUTPUT_DIR / "e1").glob("E-C-B*") if (p / "e1_entscheidungen.csv").exists()),
    # E1S: Sensitivitaet E1 mit versetzter A3-Tabelle (kein Hauptergebnis).
    "e1s": sorted(p for p in (konfig.OUTPUT_DIR / "e1_sensitivitaet").glob("E-C-B*") if (p / "e1s_entscheidungen.csv").exists()),
    # EU (Uplink-Trennung, E-U-B): Platzhalter, gelesen sobald output/eu/E-U-B*/eu_entscheidungen.csv vorliegt.
    "eu": sorted(p for p in (konfig.OUTPUT_DIR / "eu").glob("E-U-B*") if (p / "eu_entscheidungen.csv").exists()),
}
PRIMAER_E0 = ["oraclexoracle", "classifier_lrxoracle", "oraclexdetektor", "classifier_lrxdetektor",
              "classifier_rfxdetektor", "classifier_d7xdetektor"]


def schreibe(name: str, df: pd.DataFrame) -> None:
    AUS.mkdir(parents=True, exist_ok=True)
    df.to_csv(AUS / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/ff23/{name} ({len(df)} Zeilen)")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    e0 = pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False)
    gt = pd.read_csv(konfig.A3_KANDIDATEN_GT, keep_default_na=False)
    gt = gt[(gt["auswertung"] == konfig.AUSWERTUNG) & (gt["rolle"] == "test")]
    a3_gt_e0 = dict(zip(gt["kandidat_id"], gt["gt_typ"]))
    u0 = analysiere(e0, a3_gt_e0, a3_oracle(runs()))
    u0.insert(1, "rolle", ["diagnose" if z.endswith("_insample") else "primaer" for z in u0["zelle"]])
    schreibe("ff23_e0_ursachen.csv", u0)
    z0 = zusammenfassung(u0)
    z0.insert(1, "rolle", ["diagnose" if z.endswith("_insample") else "primaer" for z in z0["zelle"]])
    schreibe("ff23_e0_zusammenfassung.csv", z0)

    eingaben = [OUT / "e0_entscheidungen.csv", konfig.A3_KANDIDATEN_GT, konfig.API_EVENTS]
    for kuerzel, dirs in FALLSTUDIEN.items():
        if not dirs:
            print(f"   {kuerzel}: keine ausgewerteten Laeufe gefunden (Platzhalter bleibt leer)")
            continue
        dateien = [d / f"{kuerzel}_entscheidungen.csv" for d in dirs]
        e7 = pd.concat([pd.read_csv(p, keep_default_na=False) for p in dateien], ignore_index=True)
        h = pd.concat([pd.read_csv(d / "holdoutpfad" / "a3_kandidaten.csv", keep_default_na=False) for d in dirs], ignore_index=True)
        h = h[h["variante"] == "primary"].drop_duplicates("kandidat_id")
        api7 = pd.concat([api_zustellungen(c, run) for c, run in e7[["condition", "run"]].drop_duplicates().itertuples(index=False)])
        u7 = analysiere(e7, dict(zip(h["kandidat_id"], h["gt_typ"])), api7)
        schreibe(f"ff23_{kuerzel}_ursachen.csv", u7)
        z7 = zusammenfassung(u7)
        z7.insert(1, "laeufe", ", ".join(sorted(e7["run"].unique())))
        schreibe(f"ff23_{kuerzel}_zusammenfassung.csv", z7)
        eingaben += dateien + [d / "holdoutpfad" / "a3_kandidaten.csv" for d in dirs]

    t = z0[z0["zelle"].isin(PRIMAER_E0)].copy()
    t["zelle"] = t["zelle"].map(ZELLEN_NAME)
    (OUT / "thesis").mkdir(parents=True, exist_ok=True)
    tex(t, "tab_ff23_ursachen.tex",
        "FF2.3 auf E0 (Entwicklungsdaten, A3 out of fold): Status der Vorstufen je Entscheidung, Kettenkonsistenz laut Referenz "
        "und Klassenkonflikte. A3 korrekt heißt: gleiche Meldungsart wie die Klartext-Zustellung an diesen Root. Klassenkonflikte "
        "mit bekannter A3-Meldungsart treten nur bei konsistenter Kette auf; bei sicherer Referenz ist jeweils A1 falsch und A3 "
        "korrekt. Ein Fall hat eine zeitunsichere Referenz (E-W-B run04 k00004: Schließen 2,4 s vor dem Root zugestellt, Root = "
        "Nachschwingen des Erschütterungssensors, von A1 als Schließen erkannt).",
        "tab:ff23_ursachen",
        {"zelle": "Zelle", "entscheidungen": "Entsch.", "kette_inkonsistent_real": "Kette inkons.", "a1_korrekt": "A1 korrekt",
         "a1_klasse_falsch": "A1 Klasse falsch", "a1_fehlalarm": "A1 Fehlalarm", "a1_fehlen": "A1-Fehlen", "a3_unknown": "A3 unknown",
         "a3_falsch": "A3 falsch", "konflikt_bekannt": "Konflikt bekannt", "konflikt_bekannt_bei_konsistenter_kette": "davon Kette konsistent",
         "konflikt_bekannt_a1_falsch_a3_korrekt": "davon A1 falsch, A3 korrekt", "konflikt_bekannt_a1_a3_korrekt": "davon beide korrekt", "konflikt_bekannt_referenz_unsicher": "davon Referenz zeitunsicher",
         "ids1_nicht_entscheidbar": "IDS1 nicht entscheidbar", "funkluecke": "Funklücke am Root"})

    manifest = {"protokoll": "FF2_EVALUATIONSPROTOKOLL.md Abschnitt 14 (v2)",
                "eingaben_sha256": {str(p.relative_to(konfig.IDS_ROOT.parent)): sha(p) for p in eingaben},
                "ausgaben_sha256": {p.name: sha(p) for p in sorted(AUS.glob("ff23_*.csv"))},
                "hinweis": "Nur Auswertung vorhandener Entscheidungen; keine Regel-, Schwellen- oder Modellaenderung."}
    (AUS / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    print(z0[["zelle", "rolle", "entscheidungen", "kette_inkonsistent_real", "a1_korrekt", "a1_klasse_falsch", "a1_fehlalarm", "a1_fehlen",
              "a3_unknown", "a3_falsch", "konflikt_bekannt", "konflikt_bekannt_bei_konsistenter_kette", "konflikt_unknown"]].to_string(index=False))


if __name__ == "__main__":
    main()
