#!/usr/bin/env python3
"""FF1-Verfahrensvalidierung: das ganze Verfahren innerhalb der Falten (26.10.2026).

Aufruf aus 02_BL_events/:
    python ff1_auswertung/ff1_verfahrensvalidierung.py                    alle 24 Teilungen (1-2 h)
    python ff1_auswertung/ff1_verfahrensvalidierung.py --nur-eingefroren  nur die eingefrorene Teilung
    ... --weiter   nach einem Abbruch die fertigen Teilungen aus arbeit_verfahrensvalidierung/ uebernehmen
Jede Teilung laeuft in einem eigenen Prozess und schreibt nach
pipeline_output/evaluation/ff1/arbeit_verfahrensvalidierung/; in einem einzigen Prozess wuchs der
Speicher ueber die Teilungen, bis der Lauf abbrach (26.10.2026, nach T17).

FRAGE
    Wie stark sind die eingefrorenen FF1-Kennzahlen dadurch geschoent, dass Variante
    (kern+abstand), Modell (LR) und B1-Rueckstellfenster (29,9-33,6 s) mit Kenntnis der
    OOF-Ergebnisse bzw. am ganzen Entwicklungssatz festgelegt wurden? Dazu wird jede dieser
    Entscheidungen je aeusserer Falte nur aus den Trainingsruns getroffen.

FESTGELEGT VOR DER ERSTEN RECHNUNG (nichts davon wird nach dem Ergebnis geaendert)
    Systeme, alle auf denselben aeusseren Falten:
        S0   eingefroren: kern+abstand, LR, B1 29,9-33,6 s
        S1   wie S0, B1-Fenster aber je Falte aus den Trainingsruns (Regel R-4')
        S2a  vollstaendig faltenintern: B1 wie S1, dazu Wahl von Modell und Variante aus
             KONFIGURATIONEN durch innere Kreuzvalidierung auf den Trainingsruns.
             Kriterium: Macro-F1 auf Ereignisebene nach B1_trigger (die FF1-Hauptgroesse)
        S2b  wie S2a, Kriterium: Macro-F1 Problem A (fuenf Klassen; das Kriterium der
             urspruenglichen Variantenwahl)
        K:*  jede Konfiguration mit dem B1-Fenster der Falte, nur beschreibend
    KONFIGURATIONEN = d7, lr/kern, lr/kern+abstand, rf/kern, rf/kern+abstand. Reihenfolge =
        Gleichstandsregel (einfacher zuerst). Die History-Varianten gehoeren nicht dazu: sie
        wurden am 02.10.2026 vor der Ablation als State/History eingestuft (koennen den
        Versuchsablauf kodieren, docs/feature_sets_event_classifier_ids_aktualisiert_v3.md);
        der Ausschluss haengt nicht am Ergebnis. Hyperparameter fest wie im Hauptlauf (deren
        verschachtelte Pruefung steht in models/robustheit.py).
    Regel R-4' (B1-Fenster): kleinster und groesster Abstand eines Rueckstellungs-Roots
        (gt_typ folge_restore) zum vorigen Root desselben Knotens in den Trainingsruns,
        -/+ 0,05 s, nach aussen auf 0,1 s gerundet. Das ist die dokumentierte Herleitung des
        eingefrorenen Fensters (regeln.py); auf allen Runs ergibt sie 29,9-33,6 s (Selbsttest).
    Innere Falten: models/robustheit.innere_falten (Ereignisruns einer Konfiguration und
        Runnummer zusammen, Trainingsbaselines reihum), innen B1-Fenster aus den inneren
        Trainingsruns.
    Aeussere Falten: alle 24 gleich gebauten Zwei-Falten-Teilungen wie models/build_folds.py
        (pooled): je Konfiguration A, C, D eine der beiden Runnummern in Falte 1, bei B zwei
        der vier mit run01 in Falte 1; Baselines nach derselben Regel wie dort. T00 ist die
        eingefrorene Teilung (Selbsttest gegen folds.csv). Gleiche Trainingsgroesse wie im
        Hauptlauf; die Teilungen zeigen die Streuung ueber die Faltenwahl.
    Unsicherheit: Cluster-Bootstrap ueber Runs (BOOTSTRAP Wiederholungen, SEED), geschichtet
        nach Fenster-, Bewegungs-, Erschuetterungsaufnahmen und Baselines, auf der
        eingefrorenen Teilung; gepaarte Differenz S2 - S0 auf denselben Ziehungen.
    Entscheidungsregel: Die wissenschaftliche Aussage zu FF1 gilt als unveraendert, wenn auf
        der eingefrorenen Teilung S2a hoechstens SCHWELLE (Macro-F1, Ereignisebene) unter S0
        liegt ODER das 95-%-Intervall der gepaarten Differenz 0 einschliesst, und wenn der
        Mittelwert ueber die 24 Teilungen ebenfalls hoechstens SCHWELLE unter S0 liegt.
        Sonst ist die eingefrorene Zahl als optimistisch zu berichten und S2a als die
        ehrlichere Schaetzung.

NICHT FALTENINTERN (offen zu berichten): Merkmalsliste, Fokusregel, D7-Blaetter, 52-B-Regel,
    R1 4,5 s und das Kontextfenster stammen weiter vom ganzen Entwicklungssatz; die
    Faltenstabilitaet (ff1_faltenstabilitaet.py) zeigt 52 B und 4,5 s als faltenstabil.

SELBSTTESTS (Abbruch bei Abweichung): S0 auf T00 wiederholt die eingefrorenen Problem-A-
    Kennzahlen (ablation_kern+abstand), die Root-Vorhersagen (klassifikation/vorhersagen.csv)
    und Macro-F1 und Fehlalarme je Falte (dedup/je_falte.csv); R-4' auf allen Runs ergibt
    29,9-33,6 s; T00 gleicht folds.csv. E-W-B-GEN, E-COMBI und E7 kommen in keiner Eingabe vor.
    Keine eingefrorene Ausgabe wird geschrieben; regeln.py wird nur im Prozess gepatcht.

AUSGABE unter pipeline_output/evaluation/ff1/
    ff1_verfahrensvalidierung.csv            Zusammenfassung je System und Entscheidung
    ff1_verfahrensvalidierung_teilungen.csv  je Teilung und System: Kennzahlen (beide Falten)
    ff1_verfahrensvalidierung_falten.csv     je Teilung, Falte und System: Wahl, B1-Fenster,
                                             Kennzahlen
    ff1_verfahrensvalidierung_innen.csv      je Teilung, Falte und Konfiguration: innere Werte
    ff1_verfahrensvalidierung_meldungen.csv  T00: Root-Kandidaten je System mit Vorhersage,
                                             unterdrueckt, gemeldet (zum Nachvollziehen)
"""
from __future__ import annotations

import argparse
import contextlib
import io
import itertools
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ff1_gemeinsam import AUS_DIR, NICHT_ENTWICKLUNG, ZIELKLASSEN, schreibe  # noqa: I001

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "models"))
sys.path.insert(0, str(HIER.parent / "problem_b"))
with contextlib.redirect_stdout(io.StringIO()):
    import regeln  # noqa: E402
    from build_candidates import KANDIDATEN_CSV, merkmalsspalten  # noqa: E402
    from build_folds import BASELINE_HERKUNFT, FOLDS_CSV, KLASSEN, REIHENFOLGE_HERKUNFT  # noqa: E402
    from classify_candidates import KANDIDATEN_GT_CSV, KLASS_DIR, Modelle  # noqa: E402
    from dedup_eval import B1_EINGABEN, DEDUP_DIR, b1_zustand, kennwerte  # noqa: E402
    from robustheit import innere_falten  # noqa: E402
    from train_eval import kennwerte as kennwerte_a  # noqa: E402
    from utils.configs import EVALUATION_DIR, FEATURES_DIR  # noqa: E402

KONFIGURATIONEN = [("d7", "-"), ("lr", "kern"), ("lr", "kern+abstand"), ("rf", "kern"),
                   ("rf", "kern+abstand")]
EINGEFROREN_KONF = ("lr", "kern+abstand")
EINGEFROREN_B1 = (regeln.RESTORE_VON_NS / 1e9, regeln.RESTORE_BIS_NS / 1e9)
BOOTSTRAP, SEED, SCHWELLE = 2000, 20261026, 0.03
SCHICHT = {"E-W": "fenster", "E-M": "bewegung", "E-S": "erschuetterung"}

ZUSAMMENFASSUNG_CSV = AUS_DIR / "ff1_verfahrensvalidierung.csv"
TEILUNGEN_CSV = AUS_DIR / "ff1_verfahrensvalidierung_teilungen.csv"
FALTEN_CSV = AUS_DIR / "ff1_verfahrensvalidierung_falten.csv"
INNEN_CSV = AUS_DIR / "ff1_verfahrensvalidierung_innen.csv"
MELDUNGEN_CSV = AUS_DIR / "ff1_verfahrensvalidierung_meldungen.csv"
ARBEIT = AUS_DIR / "arbeit_verfahrensvalidierung"
PA_EINGEFROREN = EVALUATION_DIR / "problem_a" / "ablation_kern+abstand"


def konf_name(k: tuple[str, str]) -> str:
    return k[0] if k[0] == "d7" else f"{k[0]}/{k[1]}"


# ----------------------------------------------------------------------------- Daten
def lade() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, list[str]]]:
    """Problem-A-Fenster (Sicht A1, pooled), Root-Kandidaten mit Referenz, Spalten je Variante."""
    fenster = pd.read_csv(FEATURES_DIR / "a1_pooled" / "features.csv")
    manifest = json.loads((FEATURES_DIR / "a1_pooled" / "manifest.json").read_text(encoding="utf-8"))
    spalten = {"kern": manifest["varianten"]["kern"], "kern+abstand": merkmalsspalten()}
    if spalten["kern+abstand"] != manifest["varianten"]["kern+abstand"]:
        raise ValueError("Spalten kern+abstand weichen vom Manifest ab")
    kand = pd.read_csv(KANDIDATEN_CSV)
    gt = pd.read_csv(KANDIDATEN_GT_CSV, usecols=["kandidat_id", "gt_typ", "gt_klasse", "gt_primaer_id"])
    for name, df in (("Fenster", fenster), ("Kandidaten", kand)):
        if set(df["condition"]) & set(NICHT_ENTWICKLUNG):
            raise ValueError(f"{name}: Holdout, Stresstest oder E7 in der Eingabe")
    roots = kand[kand["r1_rolle"] == "root"].merge(gt, on="kandidat_id", how="left", validate="one_to_one")
    roots = roots.sort_values(["condition", "run", "kandidat_ns"], ignore_index=True)
    roots["dt_root_1_s"] = roots.groupby(["condition", "run", "knoten_im_run"])["kandidat_ns"].diff() / 1e9
    roots["herkunft"] = np.where(roots["gt_typ"].str.startswith("ziel:"), "ziel",
                                 np.where(roots["gt_typ"].str.startswith("ziel_unsicher"), "ziel_unsicher",
                                          roots["gt_typ"]))
    return fenster, roots, spalten


def runs_tabelle(fenster: pd.DataFrame) -> pd.DataFrame:
    runs = fenster[["condition", "run", "konfiguration"]].drop_duplicates().sort_values(["condition", "run"])
    runs["ist_baseline"] = runs["condition"].str.startswith("B-")
    return runs.reset_index(drop=True)


def teilungen(runs: pd.DataFrame) -> list[dict[tuple[str, str], int]]:
    """Alle 24 Zwei-Falten-Teilungen mit dem Bau von build_folds.py (pooled). T00 = eingefroren."""
    basis = runs[runs["ist_baseline"]].copy()
    basis["rang"] = basis["condition"].map(BASELINE_HERKUNFT).map(REIHENFOLGE_HERKUNFT.index)
    basis = basis.sort_values(["rang", "condition", "run"])
    baseline_falte = {(c, r): i % 2 + 1 for i, (c, r) in enumerate(zip(basis["condition"], basis["run"]))}
    ereignis = runs[~runs["ist_baseline"]]
    aus = []
    b_paare = [p for p in itertools.combinations(["run01", "run02", "run03", "run04"], 2) if "run01" in p]
    for a, c, d in itertools.product(["run01", "run02"], repeat=3):
        for b in b_paare:
            in_eins = {("A", a), ("C", c), ("D", d), ("B", b[0]), ("B", b[1])}
            t = dict(baseline_falte)
            for cond, run, konf in zip(ereignis["condition"], ereignis["run"], ereignis["konfiguration"]):
                t[(cond, run)] = 1 if (konf, run) in in_eins else 2
            aus.append(t)
    eingefroren = pd.read_csv(FOLDS_CSV)
    eingefroren = eingefroren[(eingefroren["schema"] == "pooled") & (eingefroren["rolle"] == "test")]
    soll = {(c, r): int(f) for c, r, f in zip(eingefroren["condition"], eingefroren["run"], eingefroren["falte"])}
    passend = [i for i, t in enumerate(aus) if t == soll]
    if len(passend) != 1:
        raise ValueError("Selbsttest: die eingefrorene Teilung ist nicht genau einmal unter den 24")
    aus.insert(0, aus.pop(passend[0]))
    return aus


# ----------------------------------------------------------------------------- Bausteine
def b1_regel(roots_train: pd.DataFrame) -> tuple[float, float]:
    """R-4': Rueckstellungsabstaende zum vorigen Root der Trainingsruns, -/+ 0,05 s, nach aussen gerundet."""
    d = roots_train.loc[roots_train["herkunft"] == "folge_restore", "dt_root_1_s"].dropna()
    if d.empty:
        raise ValueError("R-4': keine Rueckstellung in den Trainingsruns")
    return (math.floor(round((d.min() - 0.05) * 10, 6)) / 10, math.ceil(round((d.max() + 0.05) * 10, 6)) / 10)


@contextlib.contextmanager
def b1_fenster(von_s: float, bis_s: float):
    """Fenster nur im Prozess setzen (wie ff1_sensitivitaet.b1_anwenden); regeln.py bleibt unveraendert."""
    alt = (regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS)
    regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS = int(round(von_s * 1e9)), int(round(bis_s * 1e9))
    try:
        yield
    finally:
        regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS = alt


def melde(roots: pd.DataFrame, vorhersage: np.ndarray, fenster_s: tuple[float, float]) -> pd.DataFrame:
    """B1_trigger je Run auf die Roots (zeitlich sortiert) mit dem gegebenen Fenster."""
    t = roots.assign(vorhersage=vorhersage)
    t["unterdrueckt"] = False
    with b1_fenster(*fenster_s):
        for _, g in t.groupby(["condition", "run"], sort=False):
            t.loc[g.index, "unterdrueckt"] = b1_zustand(g[B1_EINGABEN], "trigger")["unterdrueckt"].astype(bool)
    t["gemeldet"] = (t["vorhersage"] != "idle") & ~t["unterdrueckt"].astype(bool)
    return t


def ereignis_kennzahlen(m: pd.DataFrame) -> dict:
    """Wie dedup_eval: ohne ziel_unsicher; Macro-F1 ueber die vier Zielklassen."""
    a = m[m["herkunft"] != "ziel_unsicher"]
    kw = kennwerte(a)
    return {"macro_f1": round(float(np.mean([z["f1"] for z in kw])), 4),
            "richtige_ziele": int(sum(z["richtig_gemeldet"] for z in kw)),
            "ziele": int((a["herkunft"] == "ziel").sum()),
            "fehlalarme": int(a.loc[a["herkunft"] != "ziel", "gemeldet"].sum()),
            "ziele_unterdrueckt": int(a.loc[a["herkunft"] == "ziel", "unterdrueckt"].sum()),
            **{f"recall_{z['klasse']}": z["recall"] for z in kw}}


def vorhersagen(tr: pd.DataFrame, te_f: pd.DataFrame, te_r: pd.DataFrame,
                spalten: dict[str, list[str]]) -> dict[tuple[str, str], tuple[np.ndarray, np.ndarray]]:
    """Konfiguration -> (Vorhersage der Testfenster, Vorhersage der Test-Roots)."""
    aus = {}
    for variante in ("kern", "kern+abstand"):
        m = Modelle(tr, spalten[variante])
        a = m.sage(te_f)
        b = m.sage(te_r) if len(te_r) else {k: (np.array([], dtype=object), None) for k in a}
        for name in ("lr", "rf"):
            aus[(name, variante)] = (a[name][0], b[name][0])
        if variante == "kern":
            aus[("d7", "-")] = (a["d7"][0], b["d7"][0])
    return aus


def in_runs(df: pd.DataFrame, runs: set) -> pd.Series:
    return pd.Series([x in runs for x in zip(df["condition"], df["run"])], index=df.index)


def waehle(werte: dict[tuple[str, str], float]) -> tuple[str, str]:
    """Groesster Wert; bei Gleichstand die erste Konfiguration in KONFIGURATIONEN."""
    bestes = max(werte.values())
    return next(k for k in KONFIGURATIONEN if np.isclose(werte[k], bestes))


# ----------------------------------------------------------------------------- Innen und aussen
def innen(tr: pd.DataFrame, tr_r: pd.DataFrame, spalten: dict) -> dict[tuple[str, str], dict]:
    """Innere Kreuzvalidierung nur auf der aeusseren Trainingsfalte."""
    innere = innere_falten(tr)
    nummer = pd.Series([innere[x] for x in zip(tr["condition"], tr["run"])], index=tr.index)
    nummer_r = pd.Series([innere[x] for x in zip(tr_r["condition"], tr_r["run"])], index=tr_r.index)
    pa = {k: [] for k in KONFIGURATIONEN}
    ev = {k: [] for k in KONFIGURATIONEN}
    for k_in in sorted(set(innere.values())):
        i_tr, i_te = tr[nummer != k_in], tr[nummer == k_in]
        if set(KLASSEN) - set(i_tr["klasse"]):
            raise ValueError(f"innere Falte {k_in}: Klasse fehlt im inneren Training")
        r_tr, r_te = tr_r[nummer_r != k_in], tr_r[nummer_r == k_in]
        fenster_innen = b1_regel(r_tr)
        for konf, (v_f, v_r) in vorhersagen(i_tr, i_te, r_te, spalten).items():
            pa[konf].append(pd.DataFrame({"klasse": i_te["klasse"].to_numpy(), "vorhersage": v_f}))
            ev[konf].append(melde(r_te, v_r, fenster_innen))
    aus = {}
    for konf in KONFIGURATIONEN:
        p = pd.concat(pa[konf], ignore_index=True)
        aus[konf] = {"innen_problem_a_macro_f1": kennwerte_a(p["klasse"], p["vorhersage"])[0],
                     "innen_ereignis_macro_f1": ereignis_kennzahlen(pd.concat(ev[konf]))["macro_f1"],
                     "innere_falten": len(set(innere.values()))}
    return aus


def aussen(fenster: pd.DataFrame, roots: pd.DataFrame, spalten: dict, teilung: dict, name: str,
           zeilen_falten: list, zeilen_innen: list) -> tuple[dict[str, list], dict[str, list]]:
    """Eine Teilung: je Falte innen waehlen, aussen einmal auswerten. Rueckgabe: OOF je System."""
    oof_ev, oof_pa = {}, {}
    for falte in (1, 2):
        test = {x for x, f in teilung.items() if f == falte}
        train = {x for x, f in teilung.items() if f != falte}
        if test & train:
            raise ValueError("Run in Training und Test")
        tr, te = fenster[in_runs(fenster, train)], fenster[in_runs(fenster, test)]
        tr_r, te_r = roots[in_runs(roots, train)], roots[in_runs(roots, test)]
        b1_falte = b1_regel(tr_r)
        werte = innen(tr, tr_r, spalten)
        for konf, w in werte.items():
            zeilen_innen.append({"teilung": name, "falte": falte, "konfiguration": konf_name(konf)} | w)
        wahl_a = waehle({k: w["innen_ereignis_macro_f1"] for k, w in werte.items()})
        wahl_b = waehle({k: w["innen_problem_a_macro_f1"] for k, w in werte.items()})
        aus_v = vorhersagen(tr, te, te_r, spalten)
        systeme = {"S0": (EINGEFROREN_KONF, EINGEFROREN_B1), "S1": (EINGEFROREN_KONF, b1_falte),
                   "S2a": (wahl_a, b1_falte), "S2b": (wahl_b, b1_falte)}
        systeme |= {f"K:{konf_name(k)}": (k, b1_falte) for k in KONFIGURATIONEN}
        for system, (konf, fenster_s) in systeme.items():
            v_f, v_r = aus_v[konf]
            m = melde(te_r, v_r, fenster_s).assign(falte=falte, system=system, konfiguration=konf_name(konf))
            p = pd.DataFrame({"condition": te["condition"].to_numpy(), "run": te["run"].to_numpy(),
                              "klasse": te["klasse"].to_numpy(), "vorhersage": v_f})
            oof_ev.setdefault(system, []).append(m)
            oof_pa.setdefault(system, []).append(p)
            zeilen_falten.append({"teilung": name, "falte": falte, "system": system,
                                  "konfiguration": konf_name(konf), "b1_von_s": fenster_s[0], "b1_bis_s": fenster_s[1],
                                  "problem_a_macro_f1": kennwerte_a(p["klasse"], p["vorhersage"])[0]}
                                 | ereignis_kennzahlen(m))
    return oof_ev, oof_pa


# ----------------------------------------------------------------------------- Selbsttests
def selbsttest(oof_ev: dict, oof_pa: dict, falten_t00: pd.DataFrame, roots: pd.DataFrame) -> None:
    if b1_regel(roots) != (29.9, 33.6):
        raise ValueError(f"Selbsttest R-4': alle Runs ergeben {b1_regel(roots)} statt (29.9, 33.6)")
    # Problem A, eingefrorene Variante: OOF-Macro-F1 je Modell
    soll = pd.read_csv(PA_EINGEFROREN / "metriken_set.csv")
    soll = soll[soll["set"] == "a1_pooled"].set_index("modell")["macro_f1"]
    for system, modell in (("S0", "lr"), ("K:rf/kern+abstand", "rf"), ("K:d7", "d7")):
        p = pd.concat(oof_pa[system], ignore_index=True)
        ist = kennwerte_a(p["klasse"], p["vorhersage"])[0]
        if abs(ist - float(soll[modell])) > 1e-9:
            raise ValueError(f"Selbsttest Problem A {modell}: {ist} statt {soll[modell]}")
    # Root-Vorhersagen S0 = klassifikation/vorhersagen.csv (pooled, lr)
    v = pd.read_csv(KLASS_DIR / "vorhersagen.csv")
    v = v[(v["schema"] == "pooled") & (v["modell"] == "lr")].set_index("kandidat_id")["vorhersage"]
    s0 = pd.concat(oof_ev["S0"]).set_index("kandidat_id")["vorhersage"]
    if not s0.sort_index().equals(v.reindex(s0.index).sort_index()) or len(s0) != len(v):
        raise ValueError("Selbsttest: Root-Vorhersagen S0 weichen von vorhersagen.csv ab")
    # Ereignisebene je Falte = dedup/je_falte.csv (pooled, lr, B1_trigger)
    j = pd.read_csv(DEDUP_DIR / "je_falte.csv")
    j = j[(j["schema"] == "pooled") & (j["modell"] == "lr") & (j["variante"] == "B1_trigger")].set_index("falte")
    ist = falten_t00[falten_t00["system"] == "S0"].set_index("falte")
    for falte in (1, 2):
        for spalte in ("macro_f1", "fehlalarme", "ziele_unterdrueckt"):
            if not np.isclose(float(ist.loc[falte, spalte]), float(j.loc[falte, spalte])):
                raise ValueError(f"Selbsttest dedup Falte {falte} {spalte}: {ist.loc[falte, spalte]} "
                                 f"statt {j.loc[falte, spalte]}")
    print("Selbsttests bestanden: S0 auf T00 wiederholt Problem A (d7, lr, rf), die Root-Vorhersagen "
          "und Macro-F1/Fehlalarme je Falte; R-4' auf allen Runs = 29,9-33,6 s")


# ----------------------------------------------------------------------------- Bootstrap
def zaehler_je_run(m: pd.DataFrame) -> pd.DataFrame:
    """Je Run und Zielklasse: richtig gemeldet, Zielereignisse, Meldungen der Klasse."""
    a = m[m["herkunft"] != "ziel_unsicher"]
    zeilen = []
    for (c, r), g in a.groupby(["condition", "run"]):
        z = {"condition": c, "run": r}
        for k in ZIELKLASSEN:
            ziele = (g["herkunft"] == "ziel") & (g["gt_klasse"] == k)
            z[f"tp_{k}"] = int((ziele & g["gemeldet"] & (g["vorhersage"] == k)).sum())
            z[f"n_{k}"] = int(ziele.sum())
            z[f"m_{k}"] = int((g["gemeldet"] & (g["vorhersage"] == k)).sum())
        zeilen.append(z)
    return pd.DataFrame(zeilen).set_index(["condition", "run"])


def macro_aus_zaehlern(s: pd.Series) -> float:
    f1 = []
    for k in ZIELKLASSEN:
        tp, n, mel = s[f"tp_{k}"], s[f"n_{k}"], s[f"m_{k}"]
        r = tp / n if n else np.nan
        p = tp / mel if mel else 0.0
        f1.append(2 * p * r / (p + r) if n and p + r else 0.0 if n else np.nan)
    return float(np.nanmean(f1))


def bootstrap(oof_ev: dict, runs: pd.DataFrame, systeme: list[str]) -> pd.DataFrame:
    schicht = runs["condition"].str[:3].map(SCHICHT).fillna("baseline")
    gruppen = {s: list(zip(runs.loc[schicht == s, "condition"], runs.loc[schicht == s, "run"]))
               for s in sorted(set(schicht))}
    leer = {f"{a}_{k}": 0 for k in ZIELKLASSEN for a in ("tp", "n", "m")}
    tab = {s: zaehler_je_run(pd.concat(oof_ev[s])).reindex(
        pd.MultiIndex.from_tuples(list(zip(runs["condition"], runs["run"]))), fill_value=0)
        .fillna(leer) for s in systeme}
    rng = np.random.default_rng(SEED)
    werte = {s: [] for s in systeme}
    for _ in range(BOOTSTRAP):
        auswahl = [g[i] for g in gruppen.values() for i in rng.integers(0, len(g), len(g))]
        for s in systeme:
            werte[s].append(macro_aus_zaehlern(tab[s].loc[auswahl].sum()))
    aus = []
    for s in systeme:
        x = np.array(werte[s])
        d = x - np.array(werte["S0"])
        aus.append({"system": s, "bootstrap_ci_unten": round(float(np.quantile(x, 0.025)), 4),
                    "bootstrap_ci_oben": round(float(np.quantile(x, 0.975)), 4),
                    "differenz_zu_S0_ci_unten": round(float(np.quantile(d, 0.025)), 4),
                    "differenz_zu_S0_ci_oben": round(float(np.quantile(d, 0.975)), 4)})
    return pd.DataFrame(aus)


# ----------------------------------------------------------------------------- Ablauf
HAUPT = ["S0", "S1", "S2a", "S2b"]
MELDUNG_SPALTEN = ["system", "konfiguration", "falte", "kandidat_id", "condition", "run", "knoten_im_run",
                   "kandidat_ns", "vorhersage", "unterdrueckt", "gemeldet", "herkunft", "gt_klasse"]


def rechne_teilung(i: int) -> None:
    """Eine Teilung in einem eigenen Prozess (sonst waechst der Speicher ueber die 24 Teilungen);
    das Ergebnis geht als CSV nach ARBEIT, main() fuehrt zusammen."""
    fenster, roots, spalten = lade()
    teilung = teilungen(runs_tabelle(fenster))[i]
    name = f"T{i:02d}"
    zeilen_falten, zeilen_innen, zeilen_teil = [], [], []
    oof_ev, oof_pa = aussen(fenster, roots, spalten, teilung, name, zeilen_falten, zeilen_innen)
    if i == 0:
        selbsttest(oof_ev, oof_pa, pd.DataFrame(zeilen_falten), roots)
    for system in oof_ev:
        p = pd.concat(oof_pa[system], ignore_index=True)
        wahl = sorted({z["konfiguration"] for z in zeilen_falten if z["system"] == system})
        zeilen_teil.append({"teilung": name, "system": system, "konfigurationen": "|".join(wahl),
                            "problem_a_macro_f1": kennwerte_a(p["klasse"], p["vorhersage"])[0]}
                           | ereignis_kennzahlen(pd.concat(oof_ev[system])))
    ARBEIT.mkdir(parents=True, exist_ok=True)
    for teil, zeilen in (("falten", zeilen_falten), ("innen", zeilen_innen), ("teilungen", zeilen_teil)):
        pd.DataFrame(zeilen).to_csv(ARBEIT / f"{name}_{teil}.csv", index=False, lineterminator="\n")
    if i == 0:
        m = pd.concat([x for s in HAUPT for x in oof_ev[s]], ignore_index=True)[MELDUNG_SPALTEN]
        m.to_csv(ARBEIT / f"{name}_meldungen.csv", index=False, lineterminator="\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--nur-eingefroren", action="store_true", help="nur Teilung T00")
    parser.add_argument("--teilung", type=int, help="intern: nur diese Teilung rechnen")
    parser.add_argument("--weiter", action="store_true",
                        help="vorhandene Arbeitsdateien eines abgebrochenen Laufs weiterverwenden")
    argumente = parser.parse_args()
    if argumente.teilung is not None:
        rechne_teilung(argumente.teilung)
        return
    t0 = time.time()
    fenster, _, _ = lade()
    runs = runs_tabelle(fenster)
    anzahl = 1 if argumente.nur_eingefroren else len(teilungen(runs))
    if not argumente.weiter and ARBEIT.exists():
        for i in range(anzahl):
            for p in ARBEIT.glob(f"T{i:02d}_*.csv"):
                p.unlink()
    for i in range(anzahl):
        name = f"T{i:02d}"
        if not (ARBEIT / f"{name}_teilungen.csv").exists():
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--teilung", str(i)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit(f"{name} abgebrochen:\n{r.stdout[-1500:]}\n{r.stderr[-3000:]}")
            if i == 0:
                print(r.stdout.strip().splitlines()[0])
        print(f"   {name} fertig, {time.time() - t0:.0f} s", flush=True)

    def lies(teil: str) -> pd.DataFrame:
        return pd.concat([pd.read_csv(ARBEIT / f"T{i:02d}_{teil}.csv") for i in range(anzahl)], ignore_index=True)

    falten_df, innen_df, teil_df = lies("falten"), lies("innen"), lies("teilungen")
    m = pd.read_csv(ARBEIT / "T00_meldungen.csv")
    haupt = HAUPT
    boot = bootstrap({s: [m[m["system"] == s]] for s in haupt}, runs, haupt)
    zus = []
    for s in teil_df["system"].unique():
        t = teil_df[teil_df["system"] == s].set_index("teilung")
        s0 = teil_df[teil_df["system"] == "S0"].set_index("teilung")
        diff = t["macro_f1"] - s0["macro_f1"]
        wahl_falten = falten_df[falten_df["system"] == s]["konfiguration"].value_counts()
        zus.append({"system": s, "teilungen": len(t),
                    "t00_macro_f1": t.loc["T00", "macro_f1"], "t00_richtige_ziele": t.loc["T00", "richtige_ziele"],
                    "t00_fehlalarme": t.loc["T00", "fehlalarme"],
                    "t00_problem_a_macro_f1": t.loc["T00", "problem_a_macro_f1"],
                    "mittel_macro_f1": round(float(t["macro_f1"].mean()), 4),
                    "sd_macro_f1": round(float(t["macro_f1"].std(ddof=1)), 4) if len(t) > 1 else np.nan,
                    "min_macro_f1": float(t["macro_f1"].min()), "max_macro_f1": float(t["macro_f1"].max()),
                    "mittel_differenz_zu_S0": round(float(diff.mean()), 4),
                    "min_differenz_zu_S0": round(float(diff.min()), 4),
                    "max_differenz_zu_S0": round(float(diff.max()), 4),
                    "mittel_problem_a_macro_f1": round(float(t["problem_a_macro_f1"].mean()), 4),
                    "gewaehlt_in_falten": "; ".join(f"{k} {n}" for k, n in wahl_falten.items())})
    zus = pd.DataFrame(zus).merge(boot, on="system", how="left")
    z = zus.set_index("system")
    t00_diff = z.loc["S2a", "t00_macro_f1"] - z.loc["S0", "t00_macro_f1"]
    unveraendert = ((t00_diff >= -SCHWELLE or z.loc["S2a", "differenz_zu_S0_ci_unten"] <= 0
                     <= z.loc["S2a", "differenz_zu_S0_ci_oben"])
                    and z.loc["S2a", "mittel_differenz_zu_S0"] >= -SCHWELLE)
    zus["entscheidung"] = ""
    zus.loc[zus["system"] == "S2a", "entscheidung"] = (
        "Aussage unveraendert" if unveraendert else "eingefrorene Zahl optimistisch, S2a berichten")
    for pfad, df in ((FALTEN_CSV, falten_df), (INNEN_CSV, innen_df), (TEILUNGEN_CSV, teil_df),
                     (ZUSAMMENFASSUNG_CSV, zus)):
        if argumente.nur_eingefroren:
            pfad = pfad.with_name(pfad.stem + "_t00.csv")
        schreibe(pfad, df)
    schreibe(MELDUNGEN_CSV.with_name(MELDUNGEN_CSV.stem + "_t00.csv") if argumente.nur_eingefroren
             else MELDUNGEN_CSV, m)
    for df in (falten_df, innen_df, teil_df, m):
        if "condition" in df.columns and set(df["condition"]) & set(NICHT_ENTWICKLUNG):
            raise ValueError("Holdout in der Ausgabe")
    print(zus[["system", "t00_macro_f1", "bootstrap_ci_unten", "bootstrap_ci_oben", "mittel_macro_f1",
               "mittel_differenz_zu_S0", "gewaehlt_in_falten", "entscheidung"]].to_string(index=False))
    print(f"Laufzeit {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
