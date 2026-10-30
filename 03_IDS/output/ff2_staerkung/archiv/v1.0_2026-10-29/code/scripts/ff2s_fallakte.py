#!/usr/bin/env python3
"""FF2-Staerkung, empirisch: Fallakte der IDS0/IDS1-abweichenden Sensormeldungen und der Kontrollfaelle.

Aufruf aus 03_IDS/ (nach ff2s_referenzstatus.py):  python scripts/ff2s_fallakte.py
Je Sensormeldung eine Zeile (nicht je Zelle), Faelle nach Praeregistrierung 1.0:
    F1  E0  E-M-B run01, erste Bewegung (IDS0 Alarm, IDS1 funk:luecke)
    F2-F5 E7 E-V-B run01 0007, 0010, 0013, 0015 (IDS1 pfad:fehlerschleife)
    F6  Pilot Schliessen +40,3 s nach dem Stopp (IDS1 pfad:inaktiv)
    K1  Pilot Oeffnen +23 s nach dem Stopp (IDS0 = IDS1 = Alarm)
    K2  E0  E-W-B run01, erstes Ereignis (zweiter Typ-2-Fall, IDS0 = IDS1 = Alarm)
Referenzgroessen je Meldung aus der Hauptzelle oraclexdetektor (V1/V2 haengen ueber t_dec an der Zelle;
Abweichungen zwischen Zellen werden in 'zellen_abweichend' genannt). Langform je Zelle: fallakte_zellen.csv.
Pilot und E7 werden nie zu Quoten zusammengefasst.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ids.kennzahlen_v2 import belegstufe  # noqa: E402
import ff2s_gemeinsam as gm  # noqa: E402

EMP = gm.FF2S / "empirisch"
ZELLEN = ["oraclexdetektor", "classifier_lrxdetektor", "oraclexoracle", "classifier_lrxoracle"]
# (Fall, Satz, Rolle, Root-ID in classifier_lrxdetektor bzw. Oracle-Root-ID)
FAELLE = [("F1", "e0", "empirisch (Entwicklungsdatensatz)", "E-M-B_run01_k00001"),
          ("F2", "e7", "praeregistriert", "E-V-B_run01_0007"), ("F3", "e7", "praeregistriert", "E-V-B_run01_0010"),
          ("F4", "e7", "praeregistriert", "E-V-B_run01_0013"), ("F5", "e7", "praeregistriert", "E-V-B_run01_0015"),
          ("F6", "pilot", "explorativ", "A3-PILOT_run01_z007"), ("K1", "pilot", "explorativ", "A3-PILOT_run01_z005"),
          ("K2", "e0", "empirisch (Entwicklungsdatensatz)", "E-W-B_run01_k00001")]
JE_MELDUNG = ["meldung_event_id", "gt_typ", "root_ns", "R1", "R1_zusatz", "empfang_versatz_s", "V3", "V3_regel", "U"]
JE_ZELLE = ["root_id", "t_dec_ns", "a3_meldungsart", "a3_versatz_s", "V1", "V1_beleg", "V2", "V2_beleg", "V4", "V4_beleg",
            "beobachtungsstatus", "anlass_enthaltung", "IDS0", "IDS0_naiv", "IDS1", "IDS1_grund", "T1_IDS0", "T1_IDS0_naiv", "T1_IDS1",
            "T2_IDS0", "T2_IDS0_naiv", "T2_IDS1", "T3a_IDS1", "T3b_IDS1", "T3c_IDS1", "begriff_IDS0", "begriff_IDS1"]


def main() -> None:
    sha_prae = gm.pruefe_praeregistrierung()
    vorher = gm.schnappschuss()
    rsd = {s: pd.read_csv(EMP / f"referenzstatus_{s}.csv", keep_default_na=False) for s in ("e0", "e7", "pilot")}
    zeilen, lang = [], []
    for fall, satz, rolle, rid in FAELLE:
        d = rsd[satz]
        kern = d[d["root_id"] == rid]
        if kern.empty:
            raise SystemExit(f"ABBRUCH: {fall} {rid} nicht in referenzstatus_{satz}.csv")
        eid = kern["meldung_event_id"].iloc[0]
        alle = d[(d["meldung_event_id"] == eid) & d["zelle"].isin(ZELLEN)]
        if alle["root_ns"].nunique() != 1:
            raise SystemExit(f"ABBRUCH: {fall}: Meldung {eid} hat verschiedene Roots je Zelle")
        haupt = alle[alle["zelle"] == "oraclexdetektor"].iloc[0]
        z = {"fall": fall, "satz": satz.upper() if satz != "pilot" else "Pilot", "rolle": rolle, "condition": haupt["condition"],
             "run": haupt["run"], **{k: haupt[k] for k in JE_MELDUNG},
             "belegstufe_e7": belegstufe(haupt) if satz == "e7" else "", "zellen": ";".join(alle["zelle"])}
        abw = [k for k in ("V1", "V2", "V4", "beobachtungsstatus") if alle[k].nunique() > 1]
        z["zellen_abweichend"] = ";".join(abw)
        for zelle in ("oraclexdetektor", "classifier_lrxdetektor"):
            r = alle[alle["zelle"] == zelle]
            kurz = "OxD" if zelle.startswith("oracle") else "LRxD"
            for k in JE_ZELLE:
                z[f"{kurz}_{k}"] = r[k].iloc[0] if len(r) else ""
        zeilen.append(z)
        for r in alle.to_dict("records"):
            lang.append({"fall": fall, "zelle": r["zelle"], **{k: r[k] for k in JE_MELDUNG + JE_ZELLE}})
    gm.schreibe(EMP, "fallakte.csv", pd.DataFrame(zeilen))
    gm.schreibe(EMP, "fallakte_zellen.csv", pd.DataFrame(lang))
    gm.pruefe_unveraendert(vorher)
    m = (EMP / "manifest.json").read_text(encoding="utf-8")
    print(f"   Praeregistrierung {sha_prae[:12]}; Manifest empirisch unveraendert ({len(m)} Zeichen)")


if __name__ == "__main__":
    main()
