#!/usr/bin/env python3
"""FF2.2: Kennzahlen nach Protokoll v2 (Abschnitt 14) auf E0 und E7-Fallstudie.

Liest nur vorhandene Entscheidungen (keine Regel-, Fenster-, Schwellen- oder Modellaenderung):
    output/e0_entscheidungen.csv, output/e0_zusammenfassung.csv (Exposition), output/e7/E-V-B/e7_entscheidungen.csv
Ausgaben unter output/ff22/:
    ff22_e0_begriffe.csv      je Zelle, Root und Variante der Berichtsbegriff (+ Abweichung zur v1-Kategorie)
    ff22_e0_kennzahlen.csv    je Zelle und Variante: Zaehlungen, Abdeckung, Fehlerrate (Wilson deskriptiv),
                              Fehlalarme je h (Exposition und Baseline), Spanne je Run; Spalte rolle primaer/diagnose
    ff22_e7_ereignisse.csv    E7-Fallstudie: je Zelle und Entscheidung Phase, Klasse, Belegstufe, Referenzen,
                              Ausgang und Berichtsbegriff je Variante (keine Raten)
    ff22_e7_zaehlungen.csv    E7: Zaehlungen je Zelle und Variante, ohne Raten
    manifest.json             SHA-256 der Eingaben und Ausgaben
und output/thesis/tab_ff22_e0.tex (primaere Zellen), tab_ff22_e7.tex (Ereignistabelle).

Aufruf aus 03_IDS/:  python scripts/ff22_kennzahlen.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ids import konfig  # noqa: E402
from ids.kennzahlen_v2 import begriffe, belegstufe, kennzahlen  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_thesis_material import ZELLEN_NAME, tex  # noqa: E402

OUT = konfig.OUTPUT_DIR
AUS = OUT / "ff22"
# E7: alle ausgewerteten Laeufe (01.11.2026: output/e7/E-V-B = run01, output/e7/E-V-B_run03 = run03);
# E1 (Client-Stopp, Bedingung E-C-B): output/e1/E-C-B = run01-run03 (02.11.2026).
FALLSTUDIEN = {
    "e7": sorted(p for p in konfig.E7_OUTPUT_DIR.glob("E-V-B*") if (p / "e7_entscheidungen.csv").exists()),
    "e1": sorted(p for p in (konfig.OUTPUT_DIR / "e1").glob("E-C-B*") if (p / "e1_entscheidungen.csv").exists()),
    # E1S: Sensitivitaet E1 mit versetzter A3-Tabelle (scripts/e1_sensitivitaet_tabelle.py, 02.11.2026), kein Hauptergebnis.
    "e1s": sorted(p for p in (konfig.OUTPUT_DIR / "e1_sensitivitaet").glob("E-C-B*") if (p / "e1s_entscheidungen.csv").exists()),
    # EU (Uplink-Trennung, Bedingung E-U-B): Platzhalter, gelesen sobald output/eu/E-U-B*/eu_entscheidungen.csv vorliegt.
    "eu": sorted(p for p in (konfig.OUTPUT_DIR / "eu").glob("E-U-B*") if (p / "eu_entscheidungen.csv").exists()),
}
FALLSTUDIE_TITEL = {"e7": "E7 (Abonnementverfall)", "e1": "E1 (Client-Stopp)", "e1s": "E1 Sensitivitaet (versetzte A3-Tabelle)",
                    "eu": "EU (Uplink-Trennung)"}
PHASE_NAME = {"gueltig": "gültig", "verfallen": "verfallen", "erneuert": "erneuert", "gestoppt": "gestoppt",
              "vor_stopp": "vor Stopp", "nach_neustart": "nach Neustart",
              "vor_trennung": "vor Trennung", "getrennt": "getrennt", "nach_wiederherstellung": "nach Wiederherstellung"}
KURZ = {"korrekt_konsistent_a1_korrekt": "konsistent, korrekt", "korrekt_konsistent_a1_klasse_falsch": "konsistent, korrekt (A1-Klasse falsch)",
        "korrekt_konsistent_a1_fehlalarm_folgemeldung": "konsistent, korrekt (Folgemeldung)", "uebersehen": "übersehen",
        "fehlalarm_typ1": "Fehlalarm Typ 1", "fehlalarm_typ2": "Fehlalarm Typ 2",
        "fehlende_korrespondenz_korrekt": "fehlende Korrespondenz erkannt", "fehlende_korrespondenz_korrekt_pfad_gestoppt": "fehlende Korr. (Pfad gestoppt)",
        "ne_bei_pfadstoerung": "n. e. bei Pfadstörung", "ne_bei_zustellung": "n. e. bei Zustellung",
        "ne_bei_a1_fehlalarm": "n. e. bei A1-Fehlalarm", "ne_bei_verfuegbarem_pfad": "n. e. bei verfügbarem Pfad",
        "konsistent_ohne_zustellreferenz": "konsistent ohne Zustellreferenz"}


def schreibe(name: str, df: pd.DataFrame) -> None:
    AUS.mkdir(parents=True, exist_ok=True)
    df.to_csv(AUS / name, index=False, encoding="utf-8", lineterminator="\n")
    print(f"   geschrieben: output/ff22/{name} ({len(df)} Zeilen)")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> None:
    e0 = begriffe(pd.read_csv(OUT / "e0_entscheidungen.csv", keep_default_na=False))
    zus = pd.read_csv(OUT / "e0_zusammenfassung.csv")
    expo, bas = float(zus["exposition_h"].iloc[0]), float(zus["baseline_h"].iloc[0])
    rolle = lambda z: "diagnose" if z.endswith("_insample") else "primaer"  # noqa: E731
    sp = ["zelle", "aufnahmeart", "condition", "run", "root_id", "gt_typ", "gt_klasse", "a1_klasse", "ref_sensormeldung", "ref_zustellung",
          "ref_pfad"] + [c for v in konfig.VARIANTEN for c in (v, f"bewertung_{v}", f"begriff_{v}", f"abweichung_v1_{v}")]
    b0 = e0.loc[e0["IDS0"] != "keine_entscheidung", sp].copy()
    b0.insert(1, "rolle", b0["zelle"].map(rolle))
    schreibe("ff22_e0_begriffe.csv", b0)
    k0 = pd.DataFrame([z for zelle, g in e0.groupby("zelle", sort=False) for z in kennzahlen(g, zelle, expo, bas)])
    k0.insert(1, "rolle", k0["zelle"].map(rolle))
    k0["exposition_h"], k0["baseline_h"] = expo, bas
    schreibe("ff22_e0_kennzahlen.csv", k0)
    eingaben = [OUT / "e0_entscheidungen.csv", OUT / "e0_zusammenfassung.csv"]

    t = k0[k0["zelle"].isin(ZELLEN_NAME)].copy()
    t["zelle"] = t["zelle"].map(ZELLEN_NAME)
    for c in ("abdeckung", "fehlerrate_entschieden"):
        t[c] = [f"{100 * x:.1f}".replace(".", ",") for x in t[c]]
    tex(t, "tab_ff22_e0.tex",
        "FF2.2 auf E0 (Normalbetrieb und Entwicklung, 27 Runs B/D, 31,06 h; A3 out of fold): Berichtsbegriffe nach Protokoll v2. "
        "Fehlalarm Typ 1: kein physisches Zielereignis (A1-bedingt); Typ 2: Zustellung belegt (nachweisbedingt). "
        "Abdeckung = entschiedene Fälle (konsistent oder Alarm) je Entscheidung; Fehlerrate = (Typ 1 + Typ 2 + übersehen) je "
        "entschiedenem Fall, in Prozent. E0 enthält keine reale Nichtzustellung; Erkennung wird hier nicht gemessen.",
        "tab:ff22_e0",
        {"zelle": "Zelle", "variante": "Variante", "entscheidungen": "Entsch.", "korrekt_konsistent": "konsistent korrekt",
         "korrekt_konsistent_a1_klasse_falsch": "davon A1-Klasse falsch", "fehlalarm_typ1": "Typ 1", "fehlalarm_typ2": "Typ 2",
         "uebersehen": "übersehen", "nicht_entscheidbar": "n. e.", "ne_bei_zustellung": "davon bei Zustellung",
         "abdeckung": "Abdeckung %", "fehlerrate_entschieden": "Fehlerrate %", "fehlalarme_je_h": "Fehlalarme/h"})
    # Haupttabelle (Protokoll v2, 14.6): vier Zellen, Streuung ueber Runs statt Intervall
    haupt = ["oraclexoracle", "classifier_lrxoracle", "oraclexdetektor", "classifier_lrxdetektor"]
    h = t.assign(_o=k0.loc[t.index, "zelle"].map({z: i for i, z in enumerate(haupt)}))
    h = h[h["_o"].notna()].sort_values(["_o"], kind="stable")
    tex(h, "tab_ff22_e0_haupt.tex",
        "FF2.2 auf E0 (Normalbetrieb, 27 Runs B/D; A3 out of fold). Typ 1: Alarm ohne physisches Zielereignis (hier nur "
        "2-h-Statusberichte); Typ 2: Alarm trotz belegter Zustellung. Fehlerrate = (Typ 1 + Typ 2 + übersehen) je entschiedenem "
        "Fall in Prozent; Fehlalarme sind stark gebündelt (Spalten Runs, Maximum je Run). E0 enthält keine reale "
        "Nichtzustellung. Classifier RF und D7: Tabelle im Anhang.",
        "tab:ff22_e0_haupt",
        {"zelle": "Zelle", "variante": "Variante", "entscheidungen": "Entsch.", "korrekt_konsistent": "konsistent korrekt",
         "korrekt_konsistent_a1_klasse_falsch": "davon A1-Klasse falsch", "fehlalarm_typ1": "Typ 1", "fehlalarm_typ2": "Typ 2",
         "nicht_entscheidbar": "n. e.", "ne_bei_zustellung": "davon bei Zustellung", "fehlerrate_entschieden": "Fehlerrate %",
         "runs_mit_fehlalarm": "Runs mit Fehlalarm", "fehlalarme_max_je_run": "max. je Run"})

    for kuerzel, dirs in FALLSTUDIEN.items():
        if not dirs:
            print(f"   {FALLSTUDIE_TITEL[kuerzel]}: keine ausgewerteten Laeufe gefunden (Platzhalter bleibt leer)")
            continue
        dateien = [d / f"{kuerzel}_entscheidungen.csv" for d in dirs]
        e7 = begriffe(pd.concat([pd.read_csv(p, keep_default_na=False) for p in dateien], ignore_index=True))
        e7 = e7[e7["IDS0"] != "keine_entscheidung"].copy()
        e7["belegstufe"] = [belegstufe(r) for _, r in e7.iterrows()]
        sp7 = ["zelle", "condition", "run", "root_id", "root_ns", "phase", "gt_klasse", "a1_klasse", "a3_meldungsart", "belegstufe", "ref_zustellung",
               "ref_pfad", "a3_pfad", "a1_funk"] + [c for v in konfig.VARIANTEN for c in (v, f"begriff_{v}", f"abweichung_v1_{v}")] + ["IDS1_grund"]
        schreibe(f"ff22_{kuerzel}_ereignisse.csv", e7[sp7])
        k7 = pd.DataFrame([z for zelle, g in e7.groupby("zelle", sort=False) for z in kennzahlen(g, zelle, raten=False)])
        k7.insert(1, "laeufe", ", ".join(sorted(e7["run"].unique())))
        schreibe(f"ff22_{kuerzel}_zaehlungen.csv", k7)
        eingaben += dateien

        lr = e7[e7["zelle"] == "classifier_lrxdetektor"].copy()
        gleich = []
        for _, r in lr.iterrows():
            andere = e7[(e7["run"] == r["run"]) & (e7["root_ns"] == r["root_ns"])]   # Oracle- und Classifier-Roots: verschiedene IDs, derselbe Frame
            if andere["zelle"].nunique() < 4:
                # Root nur in den Classifier-Zellen (A1-Fehlalarm, z. B. Rueckstellung im Verfall, E7 run03 k00016):
                # kein Oracle-Gegenstueck, Vergleich ueber die vier Zellen nicht moeglich
                gleich.append("nur Classifier")
                continue
            gleich.append("ja" if all(andere[f"begriff_{v}"].nunique() == 1 for v in konfig.VARIANTEN) else "nein")
        lr["gleich"] = gleich
        lr["lauf"] = lr["run"].str.replace("run", "", regex=False)
        lr["root"] = lr["root_id"].str[-6:]
        lr["phase"] = lr["phase"].map(lambda p: PHASE_NAME.get(p, p))
        for v in konfig.VARIANTEN:
            lr[v] = lr[f"begriff_{v}"].map(KURZ)
        n_laeufe = lr["run"].nunique()
        if kuerzel == "e7":
            text = (f"FF2.2, E7 (Abonnementverfall, {n_laeufe} {'Lauf' if n_laeufe == 1 else 'Läufe'}, Fallstudie ohne Raten): Berichtsbegriff je "
                    "Entscheidung für Classifier (LR) × Detektor. Belegstufe der Nichtzustellung nach Protokoll v2, 14.4. „gleich“: derselbe "
                    "Berichtsbegriff in allen vier Zellen (Oracle/Classifier × Oracle/Detektor); in den Verfallsfällen unterscheidet sich nur "
                    "IDS0_naiv: mit Klartext-A3 erkannt, mit Detektor übersehen, weil der Fehlerantwortblock als Eintrag zählt. Die Enthaltung "
                    "von IDS1 bei Pfadstörung ist Kosten (K-1), kein Erfolg.")
        elif kuerzel == "eu":
            text = (f"FF2.2, EU (Cloud-/Uplink-Trennung, {n_laeufe} {'Lauf' if n_laeufe == 1 else 'Läufe'}, Fallstudie ohne Raten): Berichtsbegriff je "
                    "Entscheidung für Classifier (LR) × Detektor. Der lokale Client läuft durch, die Zustellungserwartung ist in allen Phasen „ja“; "
                    "eine Nichtzustellung trat nicht auf, daher keine Belegstufe. „gleich“: derselbe Berichtsbegriff in allen vier Zellen.")
        else:
            text = (f"FF2.2, E1 (Client-Stopp, {n_laeufe} {'Lauf' if n_laeufe == 1 else 'Läufe'}, Fallstudie ohne Raten): Berichtsbegriff je "
                    "Entscheidung für Classifier (LR) × Detektor. In der Stoppphase ist die Nichtzustellung durch den bestätigten Stopp belegt "
                    "(Zeitlinie), nicht durch das Client-Log; die Belegstufe nach 14.4 ist dort deshalb nicht anwendbar. „gleich“: derselbe "
                    "Berichtsbegriff in allen vier Zellen.")
        tex(lr, f"tab_ff22_{kuerzel}.tex", text, f"tab:ff22_{kuerzel}",
            {"lauf": "Lauf", "root": "Root", "phase": "Phase", "gt_klasse": "Klasse", "belegstufe": "Belegstufe", "IDS0": "IDS0",
             "IDS0_naiv": "IDS0_naiv", "IDS1": "IDS1", "gleich": "gleich"})

    manifest = {"protokoll": "FF2_EVALUATIONSPROTOKOLL.md Abschnitt 14 (v2)",
                "eingaben_sha256": {str(p.relative_to(konfig.IDS_ROOT.parent)): sha(p) for p in eingaben},
                "ausgaben_sha256": {p.name: sha(p) for p in sorted(AUS.glob("ff22_*.csv"))},
                "hinweis": "Nur Berichtsbegriffe vorhandener Entscheidungen; keine Regel-, Schwellen- oder Modellaenderung. "
                           "Wilson-Intervalle deskriptiv; E7 ohne Raten."}
    (AUS / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    print(k0[["zelle", "variante", "entscheidungen", "korrekt_konsistent", "fehlalarm_typ1", "fehlalarm_typ2", "uebersehen",
              "nicht_entscheidbar", "ne_bei_zustellung", "abdeckung", "fehlerrate_entschieden", "abweichung_v1"]].to_string(index=False))


if __name__ == "__main__":
    main()
