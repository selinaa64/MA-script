#!/usr/bin/env python3
"""Mengenbilanz der beiden Ground-Truth-Quellen (labels.csv vs. Long-Poll).

Belegt zwei Aussagen, die sich aus der Dienst-Logik ergeben:

  [1] Paritaet je Diensttyp:
        ShutterContact  = 1 Meldung je open/close-Handlung   -> 1:1 zu Labels
        LatestMotion    = 1 Meldung je Bewegung              -> 1:1 zu Labels
        VibrationSensor = 2 Meldungen je Episode             -> 2:1 zu Shock-
                          (VIBRATION_DETECTED + NO_VIBRATION)   Labels, in
                          Fenster-Runs zusaetzlich induzierte Episoden

  [2] Herkunft der VibrationSensor-Meldungen in Fenster-/Kombi-Runs:
      Jeder Kontaktwechsel (OPEN/CLOSED) wird klassifiziert als
        ausgeloest  neue VIBRATION_DETECTED-Meldung <= KOPPLUNG_S danach
        maskiert    zum Zeitpunkt des Kontaktwechsels lief noch eine
                    Vibrationsepisode (Restore der ~30 s noch nicht gemeldet);
                    der Retrigger startet die Episode neu, erzeugt aber KEINE
                    eigene Meldung
        ohne        Sensor war in Ruhe, aber es folgte keine Meldung
                    (der bekannte kleine Rest, in dem der Trigger ausbleibt)

Nur lesen, nichts schreiben. Aufruf aus 02_BL_events/:
    python analysis_pipeline/prepare/helper_gt_mengenbilanz.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from utils.configs import PREPARED_DIR

GT = PREPARED_DIR / "ground_truth"

# Kopplungsfenster Kontaktwechsel -> induzierte Erschuetterung. Gleicher Wert
# wie \FensterKopplung in der Bewertungsreferenz (gemessene Abstaende liegen
# bei 1,25-3,25 s, die 5 s liegen mittig im beobachtungsfreien Zwischenraum).
KOPPLUNG_S = 5.0


def typ(condition: str) -> str:
    if condition.startswith("E-S"):
        return "Shock"
    if condition.startswith("E-M"):
        return "Motion"
    if condition.startswith("E-W"):
        return "Window"
    if condition == "E-COMBI":
        return "Combi"
    return "Baseline"


def kopf(nr: int, text: str) -> None:
    print(f"\n=== [{nr}] {text} " + "=" * max(1, 62 - len(text)))


# ---------------------------------------------------------------------------
# [1] Paritaet je Diensttyp
# ---------------------------------------------------------------------------

def paritaet(run_gt: pd.DataFrame, api_run_gt: pd.DataFrame) -> None:
    kopf(1, "Paritaet Labels <-> API-Meldungen je Typ")
    m = run_gt.merge(api_run_gt, on=["condition", "run"], how="inner")
    m["typ"] = m.condition.map(typ)
    g = m.groupby("typ")[[
        "n_motion", "n_LatestMotion",
        "n_window_open", "n_window_close", "n_ShutterContact",
        "n_shock", "n_VibrationSensor",
    ]].sum()
    g["open+close"] = g.n_window_open + g.n_window_close
    print(g[["n_motion", "n_LatestMotion", "open+close", "n_ShutterContact",
             "n_shock", "n_VibrationSensor"]].to_string())

    ok_motion = int(g.n_motion.sum()) == int(g.n_LatestMotion.sum())
    ok_kontakt = int(g["open+close"].sum()) == int(g.n_ShutterContact.sum())
    shock = g.loc[g.index == "Shock"]
    ok_shock = int(shock.n_VibrationSensor.sum()) == 2 * int(shock.n_shock.sum())
    print(f"\n-> Motion 1:1        {'OK' if ok_motion else 'ABWEICHUNG!'}")
    print(f"-> Kontakt 1:1       {'OK' if ok_kontakt else 'ABWEICHUNG!'}")
    print(f"-> Shock 2:1 (E-S)   {'OK' if ok_shock else 'ABWEICHUNG!'} "
          f"(je Klopfer: VIBRATION_DETECTED + NO_VIBRATION)")


# ---------------------------------------------------------------------------
# [2] VibrationSensor-Bilanz: Meldungen -> Episoden
# ---------------------------------------------------------------------------

def episodenbilanz(api: pd.DataFrame) -> None:
    kopf(2, "VibrationSensor-Meldungen -> Episoden")
    vib = api[api.service == "VibrationSensor"].copy()
    vib["typ"] = vib.condition.map(typ)
    tab = vib.pivot_table(index="typ", columns="state_value",
                          values="run", aggfunc="count", fill_value=0)
    tab["Episoden"] = tab.get("VIBRATION_DETECTED", 0)
    print(tab.to_string())
    n_vib = int((vib.state_value == "VIBRATION_DETECTED").sum())
    n_restore = int((vib.state_value == "NO_VIBRATION").sum())
    print(f"\n-> {n_vib} Episoden, {n_restore} Restores "
          f"({'jede Episode hat genau einen Restore' if n_vib == n_restore else 'ABWEICHUNG!'})")


# ---------------------------------------------------------------------------
# [3] Klassifikation jedes Kontaktwechsels in Fenster-/Kombi-Runs
# ---------------------------------------------------------------------------

def klassifiziere_kontaktwechsel(api: pd.DataFrame) -> None:
    kopf(3, "Kontaktwechsel -> ausgeloest / maskiert / ohne")
    print(f"Kopplungsfenster: {KOPPLUNG_S} s | 'maskiert' = Episode lief noch "
          f"(kein NO_VIBRATION seit letztem Trigger)\n")

    faelle = []
    runs = api[api.condition.map(typ).isin(["Window", "Combi"])]
    for (cond, run), df in runs.groupby(["condition", "run"]):
        df = df.sort_values("received_epoch_ns")
        kontakte = df[df.service == "ShutterContact"]
        vibs = df[df.service == "VibrationSensor"]

        for _, k in kontakte.iterrows():
            t = k.received_epoch_ns
            # Lief zum Kontaktzeitpunkt eine Episode? Letzte Vib-Meldung davor:
            davor = vibs[vibs.received_epoch_ns < t]
            aktiv = (len(davor) > 0
                     and davor.iloc[-1].state_value == "VIBRATION_DETECTED")
            # Folgt eine NEUE Ausloesung im Kopplungsfenster?
            danach = vibs[(vibs.received_epoch_ns > t)
                          & (vibs.received_epoch_ns <= t + KOPPLUNG_S * 1e9)
                          & (vibs.state_value == "VIBRATION_DETECTED")]
            if len(danach):
                status = "ausgeloest"
                detail = f"VIB nach {(danach.iloc[0].received_epoch_ns - t) / 1e9:+.2f} s"
            elif aktiv:
                status = "maskiert"
                detail = (f"Episode seit {(t - davor.iloc[-1].received_epoch_ns) / 1e9:.1f} s "
                          f"aktiv (Restore stand noch aus)")
            else:
                status = "ohne"
                detail = "Sensor in Ruhe, keine Meldung gefolgt"
            faelle.append({
                "condition": cond, "run": run,
                "kontakt": k.state_value, "utc": k.received_utc[11:23],
                "status": status, "detail": detail,
            })

    f = pd.DataFrame(faelle)
    print(f.to_string(index=False))
    print(f"\nSumme: {len(f)} Kontaktwechsel -> "
          f"{dict(f.status.value_counts())}")
    print("Erwartung aus der Bewertungsreferenz: 78 Wechsel, "
          "52 ausgeloest / 21 maskiert / 5 ohne")


def main() -> None:
    run_gt = pd.read_csv(GT / "run_gt.csv")
    api_run_gt = pd.read_csv(GT / "api_run_gt.csv")
    api = pd.read_csv(GT / "api_events.csv")
    paritaet(run_gt, api_run_gt)
    episodenbilanz(api)
    klassifiziere_kontaktwechsel(api)


if __name__ == "__main__":
    main()
