#!/usr/bin/env python3
"""Offline-Tests des Firmware-Vergleichs (python tests/test_firmware_vergleich.py; pytest-kompatibel).

Friert die am 03.11.2026 mit scripts/firmware_vergleich.py reproduzierten Befunde ein
(output/firmware/): Long-Poll-Antworten nach der Controller-Aktualisierung 27 B kleiner
(Oeffnen 1004 -> 977, Schliessen 1006 -> 979, leere Antwort 787 -> 760), Handshake 4226 und
Subscribe-Antwort 781 unveraendert; E7 (22./29.10.) noch mit alten Zustellbloecken, aber
Rueckstellung/induzierte Erschuetterung +3 B durch die laengere Sensorempfindlichkeit
(MEDIUM -> VERY_HIGH); 443-Hintergrund: 10-s-Takt bis E7, danach Luecken bis 95 s;
Subscription-Praefixe g5891k2l2 / g5ika84md / g6nieim25. Ergaenzt 04.11.2026: Periode des
Leerlaufzyklus 31,3 s in allen drei Zeitraeumen; 443-Vergleich innerhalb Konfiguration B
(E7 innerhalb der Spanne der B-Laeufe). Ohne Ausgaben: Tests uebersprungen.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
from ids import konfig  # noqa: E402

FW = konfig.OUTPUT_DIR / "firmware"


def _lies(name: str) -> pd.DataFrame:
    return pd.read_csv(FW / name, keep_default_na=False)


def _vorhanden() -> bool:
    return (FW / "fw_zusammenfassung.csv").exists()


def test_nutzlast_zustellbloecke():
    if not _vorhanden():
        return
    v = _lies("fw_nutzlast_vergleich.csv").set_index("klasse")
    v = v.apply(pd.to_numeric, errors="coerce")
    assert int(v.loc["window_open", "entwicklung"]) == 1004 and int(v.loc["window_close", "entwicklung"]) == 1006
    assert int(v.loc["window_open", "e7"]) == 1004 and int(v.loc["window_close", "e7"]) == 1006
    assert int(v.loc["window_open", "e1"]) == 977 and int(v.loc["window_close", "e1"]) == 979
    assert int(v.loc["folge_restore", "entwicklung"]) == 1054 and int(v.loc["folge_restore", "e7"]) == 1057 and int(v.loc["folge_restore", "e1"]) == 1030
    assert int(v.loc["folge_induziert", "entwicklung"]) == 1060 and int(v.loc["folge_induziert", "e7"]) == 1063 and int(v.loc["folge_induziert", "e1"]) == 1036
    assert int(v.loc["window_open", "diff_e1_minus_entwicklung"]) == -27 and int(v.loc["folge_restore", "diff_e7_minus_entwicklung"]) == 3


def test_leerlaufzyklus_8444():
    if not _vorhanden():
        return
    le = _lies("fw_leere_antwort_8444.csv")
    le = le[le["gruppe"].isin(["entwicklung", "e7", "e1"])]
    assert (pd.to_numeric(le.loc[le["gruppe"] != "e1", "leere_antwort_b"]) == 787).all()
    assert (pd.to_numeric(le.loc[le["gruppe"] == "e1", "leere_antwort_b"]) == 760).all()
    e1 = le[le["gruppe"] == "e1"]
    assert (e1["aufbau_block_n"].astype(int) >= 18).all() and (e1["subscribe_block_n"].astype(int) >= 17).all()   # 4226 und 781 unveraendert
    assert (e1["leere_antwort_bezug_n"].astype(int) == 0).all()                                                      # 787 kommt nicht mehr vor
    e7 = le[le["gruppe"] == "e7"]
    assert (e7["fehlerantwort_1630_n"].astype(int) >= 247).all() and (e7["leere_antwort_bezug_n"].astype(int) == 27).all()
    # Periode des Leerlaufzyklus unveraendert (Thesis: rund 31,3 s), in jedem Lauf mit mindestens einem vollstaendigen Zyklus
    mit = le[le["leerzyklus_n"].astype(int) > 0]
    assert set(mit["gruppe"]) == {"entwicklung", "e7", "e1"}
    assert pd.to_numeric(mit["leerzyklus_median_s"]).between(31.0, 31.6).all()


def test_hintergrund_443():
    if not _vorhanden():
        return
    h = _lies("fw_hintergrund_443.csv")
    alt = h[h["gruppe"].isin(["entwicklung", "entwicklung_ac", "e7"])]
    assert (pd.to_numeric(alt["groesste_luecke_443_s"]) <= 10.0).all()                     # 10-s-Takt bis einschliesslich E7
    assert pd.to_numeric(alt.loc[alt["gruppe"] == "entwicklung", "pakete_443_je_min"]).median() > 50
    neu = h[h["gruppe"] == "e1"]
    assert (pd.to_numeric(neu["groesste_luecke_443_s"]) > 90).all() and (pd.to_numeric(neu["pakete_443_je_min"]) < 5).all()
    assert (neu["luecken_ueber_30s"].astype(int) >= 6).all()
    # Vergleich innerhalb Konfiguration B (E7 und E1 sind B-Laeufe): E7 liegt in der Spanne der B-Entwicklungslaeufe
    b = h[(h["gruppe"] == "entwicklung") & (h["condition"].str.endswith("-B") | h["condition"].isin(["B-LONG", "B-SESSION"]))]
    pb = pd.to_numeric(b["pakete_443_je_min"])
    pe7 = pd.to_numeric(h.loc[h["gruppe"] == "e7", "pakete_443_je_min"])
    assert len(b) == 19 and pb.min() < 40 and pb.max() > 80 and pe7.between(pb.min() - 1, pb.max()).all()


def test_clientlog():
    if not _vorhanden():
        return
    c = _lies("fw_clientlog.csv")
    z = _lies("fw_zusammenfassung.csv").set_index("gruppe")
    assert z.loc["entwicklung", "subscription_praefixe"] == "g5891k2l2;g5ika84md"
    assert z.loc["e7", "subscription_praefixe"] == "g5ika84md" and z.loc["e1", "subscription_praefixe"] == "g6nieim25"
    assert z.loc["entwicklung", "vibrationsensor_sensitivity"] == "MEDIUM" and z.loc["e7", "vibrationsensor_sensitivity"] == "VERY_HIGH"
    assert z.loc["e1", "vibrationsensor_sensitivity"] == "VERY_HIGH"
    ff2 = c[c["gruppe"].isin(["e7", "e1"])]
    assert set(ff2["json_laenge_ShutterContact"]) == {"217;219"} and set(ff2["json_laenge_VibrationSensor"]) == {"269;275"}
    assert set(ff2["vibrationsensor_felder_gegen_referenz"]) == {"laenge:/state/sensitivity(6->9)"}
    assert "UPDATE_AVAILABLE" in str(c.loc[(c["condition"] == "E-V-B") & (c["run"] == "run01"), "softwareupdate_meldungen"].iloc[0])
    # Versionszeitlinie aus den Client-Logs
    bl = c[(c["condition"] == "B-LONG")].iloc[0]
    assert bl["sw_swInstalledVersion"] == "10.35.5820-5158" and bl["sw_activationDate"].startswith("2026-08-26T10:24")
    e7 = c[(c["condition"] == "E-V-B") & (c["run"] == "run01")].iloc[0]
    assert e7["sw_swInstalledVersion"] == "10.35.5876-5372" and "10.36.6123-5928" in e7["sw_swUpdateAvailableVersion"]
    assert "2026-10-29T11:11" in e7["sw_activationDate"]
    # activationDate ist eine Ankuendigung: 10.36.6098-5807 (activationDate 13.10.) war am 22.10. nicht installiert
    assert "10.36.6098-5807" in e7["sw_swUpdateAvailableVersion"] and "2026-10-13" in e7["sw_activationDate"]
    # Doppelzaehlung E-V-B run01 (zwei Ausgabeordner) ist behoben: jeder FF2-Lauf genau einmal in fw_nutzlast_klassen.csv
    nk = _lies("fw_nutzlast_klassen.csv")
    ff2k = nk[nk["gruppe"].isin(["e7", "e1"])]
    assert ff2k.groupby(["gruppe", "run"])["quelle"].nunique().eq(1).all()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    fehler = 0
    for t in tests:
        try:
            t()
            print(f"ok    {t.__name__}")
        except Exception as ex:  # noqa: BLE001
            fehler += 1
            print(f"FEHL  {t.__name__}: {type(ex).__name__}: {ex}")
    print(f"{len(tests) - fehler}/{len(tests)} bestanden")
    sys.exit(1 if fehler else 0)
