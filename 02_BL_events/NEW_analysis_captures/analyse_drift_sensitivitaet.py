#!/usr/bin/env python3
"""QC: aendert die Uhrendrift eine der bisherigen Cross-Layer-Aussagen?

NUR LESEND, reine Sensitivitaetsanalyse. Kein Zeitstempel der Daten wird
korrigiert, D6 (+-0,5 s) bleibt, keine bestehende Ausgabe wird
ueberschrieben, kein Modell neu angepasst. E-W-B-GEN und E-COMBI werden nicht
verwendet. Aus dem Ergebnis wird kein Driftwert und keine Toleranz gewaehlt.

FRAGE
    Die Zigbee-Zeit laeuft der Systemzeit des Pi voraus (analyse_clock_drift.py:
    rund -165 ppm). Alle Aussagen, die einen Zigbee-Zeitpunkt mit eth0, der
    API oder einem Intervall auf Systemzeit vergleichen, wurden ohne diese
    Kenntnis gerechnet. Hier werden dieselben Aussagen mit denselben
    Funktionen noch einmal gerechnet, nachdem die beiden Zeitachsen im
    Speicher aufeinander umgerechnet wurden, und mit dem Ist-Zustand
    verglichen.

UMRECHNUNG (nur im Speicher)
    offset = Referenzzeit - Zigbee-Zeit = drift * (t - t0), t0 = erster
    Zigbee-Frame der rohen Aufnahme (dort setzt der Sniffer seine Uhr).
        zu_systemzeit(t_zigbee) = t + drift * (t - t0)
        zu_zigbeezeit(t_system) = t0 + (t_system - t0) / (1 + drift)
    Welche Seite umgerechnet wird, ist gleichwertig; je Pruefpunkt wird die
    Seite genommen, bei der die Originalfunktion unveraendert aufgerufen
    werden kann. Was auf derselben Uhr liegt, wird nie gegeneinander
    verschoben: Zigbee gegen Zigbee (Fenster, Funkmerkmale, Counter-Luecken)
    und eth0 gegen API bleiben, wie sie sind.

VARIANTEN (drift_quelle steht in varianten.csv je Run)
    V0  keine Umrechnung. Muss die bestehenden Ergebnisse zahlengleich
        wiedergeben; sonst bricht das Skript ab, weil es dann nicht dieselben
        Definitionen benutzt.
    V1  belastbarer Ereignisrun      -> eigener Theil-Sen-Wert (measured_run)
        nicht belastbarer Ereignisrun -> Median der belastbaren Fits
                                         (median_imputed)
        Baseline                      -> derselbe Median, als ANNAHME
                                         (assumed_global); dort gibt es
                                         keinen Fit
    V2  ueberall die kleinste belastbar gemessene Drift (assumed_global)
    V3  ueberall die groesste belastbar gemessene Drift (assumed_global)
    VH, VA  nur Baseline-Teile (S4, S5): wie V1, aber B-LONG und B-LONG-A mit
        der harten bzw. der angenommenen Schranke aus dem Aufnahmeende
    Die Werte kommen aus qc/clock_drift/drift_je_run.csv und
    drift_aufnahmeende.csv, nicht aus diesem Skript.

PRUEFPUNKTE
    S1  D6 und A1<->A3 in den Ereignisruns      f_folgeverkehr (unveraendert
    S2  A1<->A2 in C und D                       aufgerufen, Anker umgerechnet)
    S3  Vergleich Ereignis gegen Baseline        Formeln aus v_vergleich_baseline
    S4  K1, Koinzidenzen der Baseline            k1_kanalkopplung (unveraendert)
    S5  2-h-Bericht                              Abstand jedes Berichts zum
                                                 naechsten eth0-Kandidaten
        zusaetzlich DRIFT-SCAN (Diagnose): Zahl der Berichte mit Kandidat in
        +-0,5 s fuer jede angenommene Drift von SCAN_VON bis SCAN_BIS ppm. Es
        wird kein "bester" Wert daraus gelesen.
        Zum Lesen: a3_kandidat und a2_kandidat sind seltene Bloecke; dort
        waere eine verdeckte Kopplung als Spitze sichtbar. a3_jeder und
        a2_jeder sind periodischer Hintergrund (Long-Poll-Zyklus,
        Lebenszeichen). Ob ein Bericht bei einem solchen Block liegt, haengt
        von der Phase ab und wandert mit jeder angenommenen Drift durch den
        Zyklus; diese Zeilen zeigen das Zufallsniveau, keine Kopplung.
    S6  Cross-Layer-Merkmale aller Fenster       ethmerkmale (unveraendert),
        Stufe 1: aendert sich ein Merkmalswert? Nur dann waere eine
        Neubewertung der A2-/Fusions-/A3-Sichten noetig (Stufe 2, nicht hier).
    S7  Datenauswahl: Negativfenster gegen Sperr- und Sonderintervalle
        negativfenster (unveraendert). Umgerechnet werden nur Intervalle auf
        Systemzeit; Zigbee-eigene bleiben (s7_intervalle_zeitbasis.csv).

AUSGABE: pipeline_output/qc/clock_drift/sensitivitaet/
    varianten.csv, v0_reproduktion.csv, urteil.csv,
    s1_s2_s3_ereignis.csv, s4_k1.csv, s4_k1_aenderungen_je_run.csv,
    s5_bericht_2h.csv, s5_drift_scan.csv, s5_drift_scan.png,
    s6_merkmale.csv, s6_geaenderte_fenster.csv,
    s7_intervalle_zeitbasis.csv, s7_datenauswahl.csv, s7_geaenderte_fenster.csv
    Was die aufgerufenen Analyseschritte selbst schreiben, wird nach
    arbeit/ umgelenkt und am Ende geloescht.

Aufruf: python NEW_analysis_captures/analyse_drift_sensitivitaet.py   (aus 02_BL_events/)
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, OUTPUT_ROOT, PREPARED_DIR, PREPARED_ZIGBEE_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyse_kern as kern
import analyze_baseline as bl
import analyze_events as ev
from analyse_kern import KOPPLUNG_TOLERANZ_S, KOPPLUNG_TOLERANZEN_S, lade_kanal, lies_tabelle, plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
import build_features as bf
import build_windows as bw

DRIFT_DIR = QC_DIR / "clock_drift"
AUS_DIR = DRIFT_DIR / "sensitivitaet"
ARBEIT_DIR = AUS_DIR / "arbeit"
ANALYSE = OUTPUT_ROOT / "analysis_new"
GT_DIR = PREPARED_DIR / "ground_truth"

HAUPTVARIANTEN = ("V0", "V1", "V2", "V3")
SCHRANKENVARIANTEN = ("VH", "VA")        # nur Baseline-Teile
LANGZEIT = ("B-LONG", "B-LONG-A")
SCAN_VON, SCAN_BIS = -300, 50            # ppm, Schritt 1; 0 = Ist-Zustand
# Sonderintervalle, deren Grenzen aus Zigbee-Zeitstempeln stammen
ZIGBEE_EIGENE_ARTEN = {"sniffer_loss"}
ETH_MERKMALE = ["a2_n_kandidaten", "a2_kandidat_in_toleranz", "a2_nutzlast_vom",
                "a2_nutzlast_zum", "fusion_a2_bei_fokus", "fusion_a3_bei_fokus",
                "a3_nutzlast_bei_fokus"]


# ---------------------------------------------------------------- Umrechnung
def zu_systemzeit(t, t0: int, ppm: float):
    """Zigbee-Zeit -> Systemzeit (ns). ppm = 0 gibt die Eingabe zurueck."""
    t = np.asarray(t, dtype="int64")
    return t + np.rint((t - t0) * (ppm * 1e-6)).astype("int64")


def zu_zigbeezeit(t, t0: int, ppm: float):
    """Systemzeit -> Zigbee-Zeit (ns). ppm = 0 gibt die Eingabe zurueck."""
    t = np.asarray(t, dtype="int64")
    if ppm == 0:
        return t.copy()
    return t0 + np.rint((t - t0) / (1 + ppm * 1e-6)).astype("int64")


def still(funktion, *argumente):
    """Einen Analyseschritt aufrufen und seine Konsolenausgabe verwerfen."""
    with contextlib.redirect_stdout(io.StringIO()):
        return funktion(*argumente)


def als_text(zeilen: list[dict]) -> list[dict]:
    """Zeilen so, wie schreibe_csv und lies_tabelle sie zurueckgeben wuerden."""
    return [{k: str(v) for k, v in z.items()} for z in zeilen]


def schreibe(name: str, zeilen: list[dict] | pd.DataFrame) -> None:
    pd.DataFrame(zeilen).to_csv(AUS_DIR / name, index=False, lineterminator="\n")


def sicheres_schreibe_csv(pfad: Path, zeilen: list[dict]) -> None:
    """Ersetzt schreibe_csv in den aufgerufenen Modulen: alles, was ein
    Analyseschritt selbst schreibt, landet unter arbeit/. Ein Pfad ausserhalb
    ist ein Fehler dieses Skripts und bricht ab."""
    pfad = Path(pfad)
    if ARBEIT_DIR not in pfad.parents:
        raise RuntimeError(f"Schreibversuch ausserhalb des Arbeitsordners: {pfad}")
    pd.DataFrame(zeilen).to_csv(pfad, index=False, lineterminator="\n")


# ------------------------------------------------------------------ Varianten
def lade_varianten(runs: pd.DataFrame) -> tuple[dict, list[dict], dict]:
    """(condition, run) -> {Variante: ppm}; dazu die Tabelle fuer
    varianten.csv und die drei Kennwerte der belastbaren Fits."""
    t = pd.read_csv(DRIFT_DIR / "drift_je_run.csv")
    haupt = t[t["hauptquelle"]]
    gut = haupt[haupt["belastbar"]]
    werte = gut["drift_theilsen_ppm"].astype(float)
    median, klein, gross = float(werte.median()), float(werte.max()), float(werte.min())
    eigen = dict(zip(gut["run_name"], gut["drift_theilsen_ppm"].astype(float)))
    ende = pd.read_csv(DRIFT_DIR / "drift_aufnahmeende.csv").set_index("condition")
    drift, tabelle = {}, []
    for r in runs.itertuples():
        name = f"{r.condition}/{r.run}"
        if r.art == "baseline":
            v1, quelle = median, "assumed_global"
        elif name in eigen:
            v1, quelle = eigen[name], "measured_run"
        else:
            v1, quelle = median, "median_imputed"
        d = {"V0": 0.0, "V1": v1, "V2": klein, "V3": gross, "VH": v1, "VA": v1}
        if r.condition in LANGZEIT:
            d["VH"] = float(ende.loc[r.condition, "drift_schranke_hart_ppm"])
            d["VA"] = float(ende.loc[r.condition, "drift_schranke_annahme_ppm"])
        drift[(r.condition, r.run)] = d
        tabelle.append({"condition": r.condition, "run": r.run, "art": r.art,
                        "drift_quelle_v1": quelle} | {f"{v}_ppm": round(p, 1)
                                                      for v, p in d.items()})
    return drift, tabelle, {"median": median, "kleinste": klein, "groesste": gross}


# ------------------------------------------------------- S4, S5: Baseline
def baseline_kette() -> list:
    """Die Schritte der Baseline-Analyse bis K1 auf den unveraenderten Daten,
    Ausgaben nach arbeit/. Der Bezug wird wie im Original gelernt."""
    kern.BEZUG, kern.GELERNT = None, {}
    kern.setze_ausgabe(ARBEIT_DIR / "baseline", "baseline_")
    aufnahmen = still(bl.lade_baselines)
    for kuerzel, schritt, _ in bl.SCHRITTE:
        if kuerzel == "F2":                  # folgt auf K1, wird nicht gebraucht
            continue
        kern.ERGEBNISSE[kuerzel] = still(schritt, aufnahmen)
    return aufnahmen


def verschobene_baseline(a, t0: int, ppm: float):
    """Kopie der Aufnahme, in der alles auf Zigbee-Zeit (Kandidaten der
    Funkseite, Austausche, Zigbee-eigene Sonderintervalle) auf Systemzeit
    umgerechnet ist. eth0 und Intervalle auf Systemzeit bleiben."""
    kand = a.kandidaten.copy()
    funk = (kand["generator"] == "zigbee_laenge").to_numpy()
    zeiten = kand["von_ns"].to_numpy(dtype="int64").copy()
    zeiten[funk] = zu_systemzeit(zeiten[funk], t0, ppm)
    kand["von_ns"] = zeiten
    austausch = a.austausch.copy()
    austausch["von_ns"] = zu_systemzeit(austausch["von_ns"].to_numpy(dtype="int64"), t0, ppm)
    sonder = [i | {"von_ns": int(zu_systemzeit(i["von_ns"], t0, ppm)),
                   "bis_ns": int(zu_systemzeit(i["bis_ns"], t0, ppm))}
              if i["art"] in ZIGBEE_EIGENE_ARTEN else i for i in a.sonderintervalle]
    return dataclasses.replace(a, kandidaten=kand, austausch=austausch, sonderintervalle=sonder)


def k1_zusammenfassung(zeilen: list[dict], variante: str) -> pd.DataFrame:
    """Treffer und Anker ueber die Runs addiert, wie drucke_kopplung; der
    Anker heisst nach dem Knoten, die Rolle trennt kurze und lange Baselines."""
    k = pd.DataFrame(zeilen)
    k = k[k["anker"] != "zufall"].copy()
    for s in ("anker_n", "mit_folge"):
        k[s] = pd.to_numeric(k[s])
    g = (k.groupby(["umfang", "folge", "toleranz_s", "anker", "rolle"], sort=False)
         [["mit_folge", "anker_n"]].sum().reset_index())
    return g.rename(columns={"mit_folge": f"{variante}_mit_folge",
                             "anker_n": f"{variante}_anker_n"})


def naechster(t: np.ndarray, ziel: np.ndarray) -> np.ndarray:
    """Abstand MIT Vorzeichen (Ziel minus t) zum naechsten Ziel, in Sekunden."""
    if not len(ziel):
        return np.full(len(t), np.nan)
    i = np.clip(np.searchsorted(ziel, t), 1, len(ziel) - 1) if len(ziel) > 1 else np.zeros(
        len(t), dtype=int)
    if len(ziel) > 1:
        links, rechts = ziel[i - 1], ziel[i]
        wahl = np.where(np.abs(rechts - t) < np.abs(t - links), rechts, links)
    else:
        wahl = np.full(len(t), ziel[0])
    return (wahl - t) / 1e9


def baseline_teil(drift: dict, erster: dict) -> dict:
    aufnahmen = baseline_kette()
    v0 = als_text(kern.ERGEBNISSE["K1"])
    ist = lies_tabelle(ANALYSE / "baseline" / "baseline_koinzidenz.csv")
    reproduktion = [{"pruefpunkt": "S4 K1 (baseline_koinzidenz.csv)", "zeilen": len(ist),
                     "identisch": v0 == ist}]

    # --- S4: K1 je Variante ---
    je_variante, zusammen, aenderungen = {}, None, []
    for variante in HAUPTVARIANTEN + SCHRANKENVARIANTEN:
        kopien = [verschobene_baseline(a, erster[(a.condition, a.run)],
                                       drift[(a.condition, a.run)][variante]) for a in aufnahmen]
        zeilen = still(kern.k1_kanalkopplung, kopien)
        je_variante[variante] = zeilen
        z = k1_zusammenfassung(zeilen, variante)
        zusammen = z if zusammen is None else zusammen.merge(
            z, on=["umfang", "folge", "toleranz_s", "anker", "rolle"])
    if als_text(je_variante["V0"]) != ist:
        reproduktion.append({"pruefpunkt": "S4 K1, Aufruf mit Kopien (V0)", "zeilen": len(ist),
                             "identisch": False})
    schluessel = ["condition", "run", "umfang", "folge", "toleranz_s", "anker"]
    basis = pd.DataFrame(je_variante["V0"])
    for variante in ("V1", "V2", "V3", "VH", "VA"):
        d = basis.merge(pd.DataFrame(je_variante[variante]), on=schluessel,
                        suffixes=("_v0", "_neu"))
        d = d[(d["anker"] != "zufall") & (d["mit_folge_v0"] != d["mit_folge_neu"])]
        for r in d.itertuples():
            aenderungen.append({"variante": variante, "condition": r.condition, "run": r.run,
                                "umfang": r.umfang, "folge": r.folge, "toleranz_s": r.toleranz_s,
                                "anker": r.anker, "anker_n": r.anker_n_v0,
                                "mit_folge_v0": r.mit_folge_v0, "mit_folge_neu": r.mit_folge_neu})
    zusammen["geaendert"] = [
        len({r[f"{v}_mit_folge"] for v in HAUPTVARIANTEN + SCHRANKENVARIANTEN}) > 1
        for _, r in zusammen.iterrows()]
    schreibe("s4_k1.csv", zusammen)
    schreibe("s4_k1_aenderungen_je_run.csv", aenderungen or [{"variante": "", "hinweis": "keine"}])

    # --- S5: jeder 2-h-Bericht gegen die eth0-Kandidaten ---
    berichte, scan = [], []
    zufall = {(z["condition"], z["run"], z["folge"]): float(z["rate"]) for z in ist
              if z["anker"] == "zufall" and z["umfang"] == "alles" and z["rate"] != ""
              and float(z["toleranz_s"]) == KOPPLUNG_TOLERANZ_S}
    tol_ns = int(KOPPLUNG_TOLERANZ_S * 1e9)
    scan_zahl = {ppm: dict.fromkeys(["a3_kandidat", "a3_jeder", "a2_kandidat", "a2_jeder"], 0)
                 for ppm in range(SCAN_VON, SCAN_BIS + 1)}
    n_berichte = dict.fromkeys(["a3", "a2"], 0)
    erwartet = dict.fromkeys(["a3_kandidat", "a3_jeder", "a2_kandidat", "a2_jeder"], 0.0)
    for a in aufnahmen:
        kand, bloecke = a.kandidaten, a.bloecke
        t = np.sort(kand.loc[kand["generator"] == "zigbee_laenge", "von_ns"]
                    .to_numpy(dtype="int64"))
        if not len(t):
            continue
        hat_lp = bool((bloecke["dienst"] == "tcp_8444").any())
        ziele = {
            "a2_kandidat": kand.loc[kand["generator"] == "cloud_block", "von_ns"],
            "a2_jeder": bloecke.loc[bloecke["dienst"].map(kern.DIENSTE_A2).fillna(False)
                                    .astype(bool), "von_ns"]}
        if hat_lp:
            ziele |= {"a3_kandidat": kand.loc[kand["generator"] == "lp_zyklus", "von_ns"],
                      "a3_jeder": bloecke.loc[bloecke["dienst"] == "tcp_8444", "von_ns"]}
        ziele = {n: np.sort(z.to_numpy(dtype="int64")) for n, z in ziele.items()}
        t0, key = erster[(a.condition, a.run)], (a.condition, a.run)
        n_berichte["a2"] += len(t)
        n_berichte["a3"] += len(t) if hat_lp else 0
        for name in ziele:
            erwartet[name] += len(t) * zufall.get((a.condition, a.run, name), 0.0)
        for variante in HAUPTVARIANTEN + SCHRANKENVARIANTEN:
            ts = zu_systemzeit(t, t0, drift[key][variante])
            abstand = {n: naechster(ts, z) for n, z in ziele.items()}
            for i in range(len(t)):
                berichte.append({
                    "condition": a.condition, "run": a.run, "bericht": i + 1,
                    "t_seit_erstem_frame_s": round((int(t[i]) - t0) / 1e9, 1),
                    "variante": variante, "drift_ppm": round(drift[key][variante], 1)}
                    | {f"abstand_{n}_s": round(float(abstand[n][i]), 3)
                       if not np.isnan(abstand[n][i]) else "" for n in
                       ("a3_kandidat", "a3_jeder", "a2_kandidat", "a2_jeder") if n in abstand})
        for ppm in scan_zahl:
            ts = zu_systemzeit(t, t0, ppm)
            for n, z in ziele.items():
                scan_zahl[ppm][n] += int((np.abs(naechster(ts, z)) <= KOPPLUNG_TOLERANZ_S).sum())
    scan = [{"drift_ppm": ppm} | zahl for ppm, zahl in scan_zahl.items()]
    schreibe("s5_bericht_2h.csv", berichte)
    schreibe("s5_drift_scan.csv", scan)
    plot_scan(pd.DataFrame(scan), n_berichte, erwartet)
    return {"reproduktion": reproduktion, "k1": zusammen, "k1_aenderungen": aenderungen,
            "berichte": pd.DataFrame(berichte), "scan": pd.DataFrame(scan),
            "n_berichte": n_berichte, "erwartet": erwartet, "aufnahmen": aufnahmen}


def plot_scan(scan: pd.DataFrame, n: dict, erwartet: dict) -> None:
    fig, achsen = plt.subplots(1, 2, figsize=(11, 3.6), sharex=True)
    for ax, (sicht, namen) in zip(achsen, (("a3", ("a3_kandidat", "a3_jeder")),
                                           ("a2", ("a2_kandidat", "a2_jeder")))):
        for name, farbe in zip(namen, ("tab:red", "tab:blue")):
            ax.step(scan["drift_ppm"], scan[name], where="mid", color=farbe,
                    label=f"{name} (Zufall erwartet {erwartet[name]:.1f})")
        ax.axvline(0, color="grey", lw=0.8)
        ax.axvspan(-180, -156, color="grey", alpha=0.2)
        ax.set_ylim(-0.3, n[sicht] + 0.3)
        ax.set_title(f"{sicht.upper()}: Berichte mit eth0-Block in +-{KOPPLUNG_TOLERANZ_S} s, "
                     f"von {n[sicht]}", fontsize=9)
        ax.set_xlabel("angenommene Drift (ppm); grau: gemessener Bereich, Linie: Ist-Zustand")
        ax.legend(fontsize=7)
    fig.suptitle("Drift-Scan 2-h-Bericht (Diagnose unter Annahmen, keine Auswahl eines Werts)",
                 fontsize=9)
    fig.tight_layout()
    fig.savefig(AUS_DIR / "s5_drift_scan.png", dpi=130)
    plt.close(fig)


# ------------------------------------------------- S1, S2, S3: Ereignisruns
def ereignis_kette() -> list:
    """Die Schritte der Ereignisanalyse bis F auf den unveraenderten Daten."""
    kern.setze_ausgabe(ARBEIT_DIR / "events", "events_")
    ev.BEOBACHTUNGEN_CSV = ARBEIT_DIR / "events" / "events_beobachtungen.csv"
    aufnahmen = still(ev.lade_ereignisse)
    ev.lade_bezug(ev.BEZUG_JSON)
    for kuerzel, schritt, _ in ev.SCHRITTE:
        if kuerzel in ("P", "N", "V"):       # ohne Cross-Layer-Bezug bzw. nach F
            continue
        kern.ERGEBNISSE[kuerzel] = still(schritt, aufnahmen)
    return aufnahmen


def f_kennzahlen(zeilen: list[dict]) -> dict:
    """Die Zahlen, auf denen D6 und die Kopplungsaussagen stehen, aus den
    Zeilen von F. Nur Anker mit Status ok."""
    f = pd.DataFrame(zeilen)
    f = f[f["anchor_status"] == "ok"]
    aus = {}
    a3 = f[f["a3_sicht_vorhanden"] == True]                                  # noqa: E712
    ref = pd.to_numeric(a3["a3_ref_versatz_s"], errors="coerce").dropna()
    aus["A3 Anker mit Referenzblock"] = len(ref)
    for tol in KOPPLUNG_TOLERANZEN_S:
        aus[f"A3 Referenzblock in +-{tol} s"] = int((ref.abs() <= tol).sum())
    aus["A3 Referenz-Versatz Median s"] = round(float(ref.median()), 4)
    aus["A3 Referenz-Versatz Min s"] = round(float(ref.min()), 4)
    aus["A3 Referenz-Versatz Max s"] = round(float(ref.max()), 4)
    aus["A3 Referenz-Versatz Anteil negativ"] = round(float((ref < 0).mean()), 3)
    mit_ref = a3[a3["a3_ref_versatz_s"] != ""]
    aus["A3 naechster Kandidat ist nicht der Referenzblock"] = int(
        (mit_ref["a3_naechster_richtig"] == False).sum())                    # noqa: E712
    a2 = f[f["konfiguration"].isin(["C", "D"])]
    v2 = pd.to_numeric(a2["a2_versatz_s"], errors="coerce")
    eigen = a2["a2_eigener"] == True                                         # noqa: E712
    aus["A2 Anker in C und D"] = len(a2)
    for tol in KOPPLUNG_TOLERANZEN_S:
        aus[f"A2 naechster Block in +-{tol} s"] = int((v2.abs() <= tol).sum())
        aus[f"A2 naechster Block in +-{tol} s, eigener"] = int(((v2.abs() <= tol) & eigen).sum())
    # V: Kandidat bei Anker, je Konfiguration (Formel aus v_vergleich_baseline)
    for sicht in ("a3", "a2"):
        da = f[f[f"{sicht}_sicht_vorhanden"] == True]                        # noqa: E712
        versatz = pd.to_numeric(da[f"{sicht}_versatz_s"], errors="coerce")
        for konf, g in versatz.groupby(da["konfiguration"]):
            aus[f"V {sicht.upper()}-Kandidat bei Anker +-{KOPPLUNG_TOLERANZ_S} s, {konf}"] = (
                f"{int((g.abs() <= KOPPLUNG_TOLERANZ_S).sum())} von {len(g)}")
    return aus


def v_kopplung(aufnahmen: list, drift: dict, erster: dict, variante: str) -> dict:
    """V: 'kopplung A1>A3' und 'A1>A2' der Ereignisseite - Anteil der
    A1-Kandidaten mit eth0-Kandidat in der Toleranz (Formel aus
    v_vergleich_baseline)."""
    aus = {}
    for ziel, generator, konfs in (("A3", "lp_zyklus", ("B", "D")),
                                   ("A2", "cloud_block", ("A", "B", "C", "D"))):
        zahl: dict = {}
        for a in aufnahmen:
            if a.konfiguration not in konfs:
                continue
            k = a.kandidaten
            t1 = zu_systemzeit(k.loc[k["generator"] == "zigbee_laenge", "von_ns"]
                               .to_numpy(dtype="int64"), erster[(a.condition, a.run)],
                               drift[(a.condition, a.run)][variante])
            t2 = k.loc[k["generator"] == generator, "von_ns"].to_numpy(dtype="int64")
            for t in t1:
                abstand = np.abs(t2 - t).min() / 1e9 if len(t2) else np.inf
                for tol in KOPPLUNG_TOLERANZEN_S:
                    n, m = zahl.get((a.konfiguration, tol), (0, 0))
                    zahl[(a.konfiguration, tol)] = (n + int(abstand <= tol), m + 1)
        for (konf, tol), (n, m) in sorted(zahl.items()):
            aus[f"V kopplung A1>{ziel} +-{tol} s, {konf}"] = f"{n} von {m}"
    return aus


def ereignis_teil(drift: dict, erster: dict) -> dict:
    aufnahmen = ereignis_kette()
    reproduktion = []
    for kuerzel, datei in (("A", "events_anker.csv"), ("F", "events_folgeverkehr.csv")):
        ist = lies_tabelle(ANALYSE / "events" / datei)
        reproduktion.append({"pruefpunkt": f"S1/S2 Schritt {kuerzel} ({datei})",
                             "zeilen": len(ist),
                             "identisch": als_text(kern.ERGEBNISSE[kuerzel]) == ist})
    original = {name: tabelle.copy() for name, tabelle in ev.ANKER.items()}
    kennzahlen = {}
    for variante in HAUPTVARIANTEN:
        for a in aufnahmen:
            t = original[a.name].copy()
            t0, ppm = erster[(a.condition, a.run)], drift[(a.condition, a.run)][variante]
            t["anker_ns"] = [str(int(zu_systemzeit(int(x), t0, ppm))) if x != "" else ""
                             for x in t["anker_ns"]]
            ev.ANKER[a.name] = t
        zeilen = still(ev.f_folgeverkehr, aufnahmen)
        if variante == "V0" and als_text(zeilen) != lies_tabelle(
                ANALYSE / "events" / "events_folgeverkehr.csv"):
            reproduktion.append({"pruefpunkt": "S1/S2 F, Aufruf mit kopierter Ankertabelle (V0)",
                                 "zeilen": len(zeilen), "identisch": False})
        kennzahlen[variante] = f_kennzahlen(zeilen) | v_kopplung(aufnahmen, drift, erster,
                                                                 variante)
    ev.ANKER.update(original)

    # V0 der V-Formeln gegen events_vergleich.csv
    vergleich = {(z["kenngroesse"], z["konfiguration"]): z["ereignis_basis"]
                 for z in lies_tabelle(ANALYSE / "events" / "events_vergleich.csv")}
    ok = True
    for name, wert in kennzahlen["V0"].items():
        if not name.startswith("V "):
            continue
        kenn, konf = name[2:].rsplit(", ", 1)
        kenn = kenn.replace("A3-Kandidat bei Anker", "A3-kandidat bei anker/zufall").replace(
            "A2-Kandidat bei Anker", "A2-kandidat bei anker/zufall")
        soll = vergleich.get((kenn, konf), "")
        ok &= soll.startswith(wert)
    reproduktion.append({"pruefpunkt": "S3 Formeln aus V (events_vergleich.csv, Ereignisseite)",
                         "zeilen": sum(n.startswith("V ") for n in kennzahlen["V0"]),
                         "identisch": bool(ok)})
    tabelle = [{"kenngroesse": name} | {v: kennzahlen[v][name] for v in HAUPTVARIANTEN}
               | {"geaendert": len({str(kennzahlen[v][name]) for v in HAUPTVARIANTEN}) > 1}
               for name in kennzahlen["V0"]]
    schreibe("s1_s2_s3_ereignis.csv", tabelle)
    return {"reproduktion": reproduktion, "tabelle": pd.DataFrame(tabelle)}


# ----------------------------------------------------- S6: Merkmale (Stufe 1)
def merkmal_teil(drift: dict, erster: dict) -> dict:
    """Die Cross-Layer-Merkmale aller Fenster mit ethmerkmale, einmal je
    Variante. Umgerechnet werden die eth0-Kandidaten auf Zigbee-Zeit; Fenster
    und Fokus bleiben, wie die Funkseite sie bestimmt."""
    fenster = pd.DataFrame(lies_tabelle(bf.WINDOWS_CSV))
    for s in ("start_ns", "end_ns", "anker_ns"):
        fenster[s] = fenster[s].astype("int64")
    cloud, lp, mit_lp = bf.lade_kandidaten()
    gueltig = {(r["condition"], r["run"]): int(r["valid_from_ns"])
               for r in lies_tabelle(PREPARED_DIR / "run_index.csv")
               if (r["condition"], r["run"]) in erster}
    roh = pd.read_csv(bf.MATRIX_CSV, low_memory=False).set_index("window_id")
    werte = {v: [] for v in HAUPTVARIANTEN}
    for (cond, run), g in fenster.groupby(["condition", "run"], sort=False):
        funk = bf.Funkverkehr(lade_kanal(PREPARED_ZIGBEE_DIR / cond / run
                                         / f"{cond}_{run}_ZIGBEE.csv"))
        key, hat_lp = (cond, run), (cond, run) in mit_lp
        je_variante = {}
        for variante in HAUPTVARIANTEN:
            ppm, t0 = drift[key][variante], erster[key]
            c, l = cloud.get(key), lp.get(key)
            je_variante[variante] = (
                None if c is None else (zu_zigbeezeit(c[0], t0, ppm), c[1], c[2]),
                None if l is None else (zu_zigbeezeit(l[0], t0, ppm), l[1]))
        for w in g.itertuples(index=False):
            fokus = bf.funkmerkmale(funk, w.start_ns, w.end_ns, w.anker_ns, gueltig[key])[
                "fokus_ns"]
            for variante, (c, l) in je_variante.items():
                e = bf.ethmerkmale(c, l, hat_lp, w.start_ns, w.end_ns, fokus)
                werte[variante].append({"window_id": w.window_id} | {m: e[m]
                                                                    for m in ETH_MERKMALE})
    tabellen = {v: pd.DataFrame(z).set_index("window_id").astype(float)
                for v, z in werte.items()}

    def ungleich(a: pd.DataFrame, b: pd.DataFrame) -> pd.DataFrame:
        return ~((a == b) | (a.isna() & b.isna()))

    ist = roh.loc[tabellen["V0"].index, ETH_MERKMALE].astype(float)
    reproduktion = [{"pruefpunkt": "S6 Cross-Layer-Merkmale (merkmale_roh.csv)",
                     "zeilen": len(ist),
                     "identisch": not ungleich(tabellen["V0"], ist).to_numpy().any()}]
    meta = fenster.set_index("window_id")[["condition", "run", "konfiguration", "kind",
                                           "klasse", "herkunft"]]
    zusammen, geaendert = [], []
    for variante in ("V1", "V2", "V3"):
        anders = ungleich(tabellen[variante], tabellen["V0"])
        for merkmal in ETH_MERKMALE:
            ids = anders.index[anders[merkmal]]
            zusammen.append({"variante": variante, "merkmal": merkmal,
                             "fenster_gesamt": len(anders), "fenster_geaendert": len(ids),
                             "davon_ereignis": int((meta.loc[ids, "kind"] == "ereignis").sum()),
                             "davon_hn_bericht_52b": int(
                                 (meta.loc[ids, "herkunft"] == "hn_bericht_52b").sum()),
                             "davon_hn_austausch": int(
                                 (meta.loc[ids, "herkunft"] == "hn_austausch").sum()),
                             "davon_idle_raster": int(
                                 (meta.loc[ids, "herkunft"] == "idle_raster").sum())})
            for i in ids:
                geaendert.append({"variante": variante, "window_id": i}
                                 | meta.loc[i].to_dict()
                                 | {"merkmal": merkmal, "wert_v0": tabellen["V0"].at[i, merkmal],
                                    "wert_neu": tabellen[variante].at[i, merkmal]})
    schreibe("s6_merkmale.csv", zusammen)
    schreibe("s6_geaenderte_fenster.csv", geaendert or [{"variante": "", "hinweis": "keine"}])
    return {"reproduktion": reproduktion, "zusammen": pd.DataFrame(zusammen),
            "geaendert": pd.DataFrame(geaendert)}


# -------------------------------------------------- S7: Datenauswahl
def auswahl_teil(drift: dict, erster: dict, runs: pd.DataFrame) -> dict:
    """Negativfenster gegen Sperr- und Sonderintervalle. Die Fenster liegen
    auf Zigbee-Zeit; umgerechnet (auf Zigbee-Zeit) werden nur Intervalle und
    Meldungen, deren Zeit von der Systemuhr stammt."""
    dev = set(erster)
    ereignisse = {z["event_id"]: z for z in lies_tabelle(GT_DIR / "eval_events.csv")
                  if (z["condition"], z["run"]) in dev}
    busy = [z for z in lies_tabelle(bw.BUSY_INTERVALS_CSV) if (z["condition"], z["run"]) in dev]
    for z in busy:
        quelle = ereignisse.get(z["source_event_id"], {}).get("time_source", "")
        z["zeitbasis"] = ("zigbee" if z["reason"] == "sniffer_loss" or quelle == "zigbee_frame"
                          else "system" if quelle == "longpoll_delivery" else "unbekannt")
    if any(z["zeitbasis"] == "unbekannt" for z in busy):
        raise ValueError("Sperrintervall ohne bekannte Zeitbasis")
    sonder = {k: v for k, v in bw.sonderverkehr().items() if k in dev}
    zeitbasis = (pd.DataFrame(busy).groupby(["reason", "zeitbasis"]).size()
                 .rename("intervalle").reset_index().assign(tabelle="busy_intervals.csv")
                 .to_dict("records"))
    arten: dict = {}
    for liste in sonder.values():
        for _, _, art in liste:
            arten[art] = arten.get(art, 0) + 1
    zeitbasis += [{"reason": art, "zeitbasis": "system", "intervalle": n,
                   "tabelle": "Sonderverkehr (baseline_sonderintervalle, events_beobachtungen)"}
                  for art, n in sorted(arten.items())]
    schreibe("s7_intervalle_zeitbasis.csv", zeitbasis)

    # bekannte Meldungen, getrennt nach Uhr (nur Entwicklungssatz)
    meld_zigbee, meld_system = {}, {}
    for z in ereignisse.values():
        ziel = meld_zigbee if z["time_source"] == "zigbee_frame" else meld_system
        ziel.setdefault((z["condition"], z["run"]), []).append(int(z["event_epoch_ns"]))
    for z in lies_tabelle(bw.ZIGBEE_EVENTS_CSV):
        if (z["condition"], z["run"]) in dev:
            meld_zigbee.setdefault((z["condition"], z["run"]), []).append(int(z["frame_epoch_ns"]))
    for z in lies_tabelle(bw.API_EVENTS_CSV):
        if (z["condition"], z["run"]) in dev and z["kind"] == "sensor_report":
            meld_system.setdefault((z["condition"], z["run"]), []).append(
                int(z["received_epoch_ns"]))

    def lauf(variante: str) -> tuple[pd.DataFrame, int]:
        zeilen = []
        for z in busy:
            key = (z["condition"], z["run"])
            von, bis = int(z["from_ns"]), int(z["to_ns"])
            if z["zeitbasis"] == "system":
                von, bis = (int(x) for x in zu_zigbeezeit([von, bis], erster[key],
                                                          drift[key][variante]))
            zeilen.append({"condition": key[0], "run": key[1], "from_ns": von, "to_ns": bis})
        gesperrt = bw.je_run(pd.DataFrame(zeilen), "from_ns", "to_ns")
        sonder_v = {k: [(*(int(x) for x in zu_zigbeezeit([von, bis], erster[k],
                                                         drift[k][variante])), art)
                        for von, bis, art in liste] for k, liste in sonder.items()}
        meldungen = {}
        for key in dev:
            alle = meld_zigbee.get(key, []) + [int(x) for x in zu_zigbeezeit(
                meld_system.get(key, []), erster[key], drift[key][variante])]
            meldungen[key] = np.array(sorted(alle), dtype="int64")
        # die eingebaute Pruefung 'Negativfenster enthaelt Meldung' bricht ab;
        # fuer die Varianten wird sie hier gezaehlt statt ausgeloest
        negativ, _, _ = bw.negativfenster(runs, gesperrt,
                                          meldungen if variante == "V0" else {}, sonder_v)
        n = pd.DataFrame(negativ)
        mit_meldung = sum(
            int(((meldungen[(f["condition"], f["run"])] >= f["start_ns"])
                 & (meldungen[(f["condition"], f["run"])] < f["end_ns"])).any())
            for f in negativ)
        return n, mit_meldung

    spalten = ["condition", "run", "herkunft", "anker_ns", "start_ns", "end_ns", "sonderverkehr"]
    ist = pd.DataFrame(lies_tabelle(bw.WINDOWS_CSV))
    ist = ist[ist["kind"] == "negativ"][spalten].astype({"anker_ns": "int64",
                                                         "start_ns": "int64", "end_ns": "int64"})
    sortiert = ["condition", "run", "start_ns"]
    v0, _ = lauf("V0")
    gleich = (v0[spalten].sort_values(sortiert).reset_index(drop=True)
              .equals(ist.sort_values(sortiert).reset_index(drop=True)))
    reproduktion = [{"pruefpunkt": "S7 Negativfenster (windows.csv)", "zeilen": len(ist),
                     "identisch": bool(gleich)}]
    schluessel = ["condition", "run", "herkunft", "start_ns"]
    basis = v0.set_index(schluessel)
    zusammen, geaendert = [], []
    for variante in ("V1", "V2", "V3"):
        n, mit_meldung = lauf(variante)
        neu = n.set_index(schluessel)
        weg, dazu = basis.index.difference(neu.index), neu.index.difference(basis.index)
        beide = basis.index.intersection(neu.index)
        flag = beide[(basis.loc[beide, "sonderverkehr"] != neu.loc[beide, "sonderverkehr"])
                     .to_numpy()]
        for art, index, quelle in (("entfaellt", weg, basis), ("neu", dazu, neu),
                                   ("sonderverkehr_geaendert", flag, neu)):
            for i in index:
                geaendert.append({"variante": variante, "aenderung": art,
                                  "condition": i[0], "run": i[1], "herkunft": i[2],
                                  "start_ns": i[3],
                                  "sonderverkehr_v0": basis.at[i, "sonderverkehr"]
                                  if i in basis.index else "",
                                  "sonderverkehr_neu": neu.at[i, "sonderverkehr"]
                                  if i in neu.index else ""})
            for herkunft in ("hn_bericht_52b", "hn_austausch", "idle_raster"):
                zusammen.append({"variante": variante, "aenderung": art, "herkunft": herkunft,
                                 "fenster": int(sum(i[2] == herkunft for i in index))})
        zusammen.append({"variante": variante, "aenderung": "negativfenster_mit_bekannter_meldung",
                         "herkunft": "alle", "fenster": mit_meldung})
    schreibe("s7_datenauswahl.csv", zusammen)
    schreibe("s7_geaenderte_fenster.csv", geaendert or [{"variante": "", "hinweis": "keine"}])
    return {"reproduktion": reproduktion, "zusammen": pd.DataFrame(zusammen),
            "geaendert": pd.DataFrame(geaendert), "n_fenster": len(ist)}


# ---------------------------------------------------------------------- main
def main() -> None:
    runs = bw.lade_runs()
    runs = runs[runs["rolle"] == "entwicklung"].reset_index(drop=True)
    if set(runs["condition"]) & set(bw.AUSGESCHLOSSEN):
        raise ValueError("Ausgeschlossene Aufnahme in der Runliste")
    for ordner in (ARBEIT_DIR / "baseline", ARBEIT_DIR / "events"):
        ordner.mkdir(parents=True, exist_ok=True)
    kern.schreibe_csv = bl.schreibe_csv = ev.schreibe_csv = sicheres_schreibe_csv

    erster = {(r.condition, r.run): int(r.zigbee_first_ns) for r in runs.itertuples()}
    drift, varianten, kennwerte = lade_varianten(runs)
    schreibe("varianten.csv", varianten)
    print("Drift-Sensitivitaet der Cross-Layer-Aussagen (nur lesend)")
    print(f"   belastbare Fits: Median {kennwerte['median']:.1f} ppm, kleinste "
          f"{kennwerte['kleinste']:.1f}, groesste {kennwerte['groesste']:.1f}")
    v = pd.DataFrame(varianten)
    print(f"   V1 je Run: {v['drift_quelle_v1'].value_counts().to_dict()}")

    b = baseline_teil(drift, erster)
    e = ereignis_teil(drift, erster)
    m = merkmal_teil(drift, erster)
    s = auswahl_teil(drift, erster, runs)

    reproduktion = b["reproduktion"] + e["reproduktion"] + m["reproduktion"] + s["reproduktion"]
    schreibe("v0_reproduktion.csv", reproduktion)
    print("\nV0: Reproduktion des Ist-Zustands")
    for r in reproduktion:
        print(f"   {'identisch ' if r['identisch'] else 'ABWEICHUNG'}  {r['pruefpunkt']} "
              f"({r['zeilen']} Zeilen)")
    if not all(r["identisch"] for r in reproduktion):
        print("\nABBRUCH: V0 gibt den Ist-Zustand nicht wieder; die Varianten sind dann "
              "nicht aussagekraeftig.")
        sys.exit(1)

    breit = {"display.width": 250, "display.max_rows": 300, "display.max_colwidth": 70}
    with pd.option_context(*[x for kv in breit.items() for x in kv]):
        print("\nS1-S3 Ereignisruns (Anker mit Status ok); geaendert = Zahl weicht in einer "
              "Variante ab")
        print(e["tabelle"].to_string(index=False))

        k = b["k1"]
        haupt = k[(k["toleranz_s"] == KOPPLUNG_TOLERANZ_S)]
        print(f"\nS4 K1, Toleranz +-{KOPPLUNG_TOLERANZ_S} s: Treffer/Anker je Variante "
              f"(ueber die Runs addiert)")
        zeigen = haupt[["umfang", "folge", "anker", "rolle"]].copy()
        for variante in HAUPTVARIANTEN + SCHRANKENVARIANTEN:
            zeigen[variante] = (haupt[f"{variante}_mit_folge"].astype(str) + "/"
                                + haupt[f"{variante}_anker_n"].astype(str))
        zeigen["geaendert"] = haupt["geaendert"]
        print(zeigen.to_string(index=False))
        print(f"   Zeilen mit geaenderter Trefferzahl, alle Toleranzen: "
              f"{int(k['geaendert'].sum())} von {len(k)}")

        ber = b["berichte"]
        print(f"\nS5 2-h-Bericht: {b['n_berichte']['a2']} Berichte, davon "
              f"{b['n_berichte']['a3']} in Aufnahmen mit Sicht A3")
        for variante in HAUPTVARIANTEN + SCHRANKENVARIANTEN:
            g = ber[ber["variante"] == variante]
            teile = []
            for name in ("a3_kandidat", "a3_jeder", "a2_kandidat", "a2_jeder"):
                w = pd.to_numeric(g[f"abstand_{name}_s"], errors="coerce").dropna()
                teile.append(f"{name}: {int((w.abs() <= KOPPLUNG_TOLERANZ_S).sum())} in "
                             f"+-{KOPPLUNG_TOLERANZ_S} s, kleinster |Abstand| {w.abs().min():.1f} s")
            print(f"   {variante}  " + "; ".join(teile))
        sc = b["scan"]
        print(f"   Drift-Scan {SCAN_VON} bis {SCAN_BIS} ppm (Diagnose): groesste Zahl der "
              f"Berichte mit Block in +-{KOPPLUNG_TOLERANZ_S} s")
        for name in ("a3_kandidat", "a3_jeder", "a2_kandidat", "a2_jeder"):
            print(f"      {name:<12} Maximum {int(sc[name].max())} (bei 0 ppm: "
                  f"{int(sc.loc[sc['drift_ppm'] == 0, name].iloc[0])}; bei Zufall erwartet "
                  f"{b['erwartet'][name]:.1f})")

        print(f"\nS6 Cross-Layer-Merkmale, Stufe 1: geaenderte Werte gegen V0")
        print(m["zusammen"].to_string(index=False))

        print(f"\nS7 Datenauswahl: {s['n_fenster']} Negativfenster im Ist-Zustand")
        z = s["zusammen"]
        print(z[z["fenster"] > 0].to_string(index=False) if (z["fenster"] > 0).any()
              else "   keine Aenderung in keiner Variante")
        meldung = z[z["aenderung"] == "negativfenster_mit_bekannter_meldung"]
        print(f"   Negativfenster, in die eine bekannte Meldung faellt: "
              f"{dict(zip(meldung['variante'], meldung['fenster']))}")

    # --- Urteil je Aussage: nur, ob sich eine Zahl aendert. Ob sich damit die
    # Aussage aendert, steht im Bericht, nicht in dieser Tabelle. ---
    urteil = [{"pruefpunkt": "S1-S3", "aussage": r.kenngroesse,
               "V0": r.V0, "V1": r.V1, "V2": r.V2, "V3": r.V3,
               "zahl_aendert_sich": bool(r.geaendert)} for r in e["tabelle"].itertuples()]
    urteil.append({"pruefpunkt": "S4", "aussage": "K1: Zeilen mit geaenderter Trefferzahl",
                   "V0": 0, "V1": "", "V2": "", "V3": "",
                   "zahl_aendert_sich": bool(k["geaendert"].any())})
    for variante_merkmal, g in m["zusammen"].groupby("merkmal"):
        urteil.append({"pruefpunkt": "S6", "aussage": f"Fenster mit geaendertem {variante_merkmal}",
                       "V0": 0} | dict(zip(g["variante"], g["fenster_geaendert"]))
                      | {"zahl_aendert_sich": bool((g["fenster_geaendert"] > 0).any())})
    for art, g in s["zusammen"].groupby("aenderung"):
        je = g.groupby("variante")["fenster"].sum()
        urteil.append({"pruefpunkt": "S7", "aussage": f"Negativfenster: {art}", "V0": 0}
                      | je.to_dict() | {"zahl_aendert_sich": bool((je > 0).any())})
    schreibe("urteil.csv", urteil)
    # OneDrive haelt Ordner manchmal kurz fest; dann bleibt arbeit/ liegen
    shutil.rmtree(ARBEIT_DIR, ignore_errors=True)
    print(f"\nAusgabe: {AUS_DIR}")


if __name__ == "__main__":
    main()
