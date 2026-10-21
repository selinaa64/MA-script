#!/usr/bin/env python3
"""G2: Populations- und Ausschlussbilanz des FF2-Abgleichs auf E0 (bidirektionale Abdeckung).

Freigabe 21.10.2026. Nur lesend auf den eingefrorenen E0-Ausgaben; keine neue Regel, keine
Entscheidung wird veraendert. Drei getrennte Nenner, die nie vermischt werden:
    HANDLUNGEN      gelabelte Zielhandlungen (labels.csv -> events.csv) in den 27 B/D-Runs
    SENSORMELDUNGEN referenzierte Meldungen der Zielklassen (Ankertabelle, primaer):
                    sicher (anchor_status ok, 117), zeitunsicher, ohne Funkframe
    ENTSCHEIDUNGEN  A1-Alerts des Classifiers (143), davon an Zielen, an Rueckstellungen,
                    an 2-h-Berichten und ohne Referenz (falsch positive Alerts)
Kette je Zielmeldung: Handlung -> Zigbee-Meldung -> sicherer Anker -> 52-B-Kandidat ->
R1-Root -> Alert (B1_trigger) -> Entscheidung -> Ausgang. Jede Stufe nennt, was ausfaellt
(zeitunsicher, immediate_followup, idle, unterdrueckt).
Vierfeldertafel je Zelle (A1-Quelle x A3-Quelle) ueber die 117 sicheren Zielmeldungen.
EINE Definition fuer alle vier Felder (Revision 21.10.2026, vorher uneinheitlich):
    A1+  die A1-Quelle der Zelle liefert an dieser Zielmeldung einen Alert (Oracle: immer;
         Classifier: R1-Root mit B1_trigger-Alert)
    A3+  die A3-Quelle der Zelle hat im Fenster [-0,5; +1,5] s um den Zigbee-Anker einen
         Eintrag mit TABELLENBEKANNTER Meldungsart (Zielklasse oder restore). Eintraege
         'unknown' zaehlen NICHT als A3+, in keinem Feld; sie werden getrennt ausgewiesen
         (A1+: 'A1+A3-_unknown', A1-: 'A1-_nur_unknown_im_fenster').
    Bedeutung von A3+ haengt an der A3-Quelle der Zelle und wird nicht vermischt:
         Oracle   = Klartext-Zustellung an den Client (api_events, tatsaechlicher Empfang)
         Detektor = Metadatensignatur (8444-Block mit Nutzlast aus der Tabelle), KEIN
                    Empfangsnachweis
Der IDS0-Ausgang wird daneben als eigene Spalte gefuehrt (ausgang_IDS0/IDS1) und gegen A3+
geprueft: bei A1+ muss IDS0 'konsistent' genau dann sein, wenn A3+ (Spalte ids0_abweichung;
auf E0 in allen Zellen 0, weil Anker und A1-Root zeitgleich sind und IDS0 denselben
Bekanntheitsbegriff verwendet).
Anker vs. Root: Der Anker ist der 52-B-Zigbee-Frame der Meldung; der A1-Root des Classifiers
ist derselbe Frame (auf E0 117/117 mit Abstand 0, Spalte anker_minus_root_s). Das Fenster
um den Anker ist damit das Fenster des Entscheiders. Einschraenkung: bei einem Root, der
nicht auf dem Ankerframe liegt (R1-Rolle an einem Folgeframe), wuerde das Ankerfenster vom
Entscheiderfenster abweichen; das kommt auf E0 nicht vor und wird je Lauf geprueft.
A3-Eintraege ohne A1-Alert (Rueckstellungen, induzierte Erschuetterungen, Fehlerantworten,
Systemmeldungen) sind kein Alarmfall; sie werden gezaehlt und nach Referenz benannt.
Candidate Recall von A1 ist tautologisch 1,0: der Anker IST ein 52-B-Frame; ein Verlust des
Frames nimmt die Meldung aus der Referenz (kein_zigbee).
"""
from __future__ import annotations

import pandas as pd

from .konfig import (A3_KANDIDATEN_ROH, AUSWERTUNG, FENSTER_NACH_NS, FENSTER_VOR_NS, KANDIDATEN_GT, NICHT_ENTWICKLUNG, PREPARED_DIR,
                     PROBLEM_B_DIR, VARIANTEN, ZIELKLASSEN)

ZELLEN = ["oraclexoracle", "classifier_lrxoracle", "oraclexdetektor", "classifier_lrxdetektor"]
LABEL_ZIEL = {"window_open": "window_open", "window_close": "window_close", "motion": "motion", "shock": "shock"}


def _nur(df: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    erlaubt = set(zip(r["condition"], r["run"]))
    return df[[x in erlaubt for x in zip(df["condition"], df["run"])]].copy()


def handlungen(r: pd.DataFrame) -> pd.DataFrame:
    ev = pd.read_csv(PREPARED_DIR / "ground_truth" / "events.csv", keep_default_na=False)
    ev = _nur(ev[~ev["condition"].isin(NICHT_ENTWICKLUNG)], r)
    return ev[ev["action"].isin(LABEL_ZIEL)].copy()


def kandidaten(r: pd.DataFrame) -> pd.DataFrame:
    k = pd.read_csv(KANDIDATEN_GT, keep_default_na=False)
    return _nur(k[~k["condition"].isin(NICHT_ENTWICKLUNG)], r)


def a3_referenz(r: pd.DataFrame) -> pd.DataFrame:
    """A3-Kandidaten mit Referenztyp (eval_a3), Auswertung B+D combined, Testruns."""
    k = pd.read_csv(PROBLEM_B_DIR / "a3" / "kandidaten_gt.csv", keep_default_na=False)
    k = k[(k["auswertung"] == AUSWERTUNG) & (k["rolle"] == "test")]
    return _nur(k[~k["condition"].isin(NICHT_ENTWICKLUNG)], r)


def bilanz_ziele(r: pd.DataFrame, ank: pd.DataFrame, roots_c: pd.DataFrame, ent: pd.DataFrame) -> pd.DataFrame:
    """Kette je Run (und gesamt): Handlungen -> Meldungen -> Anker -> Kandidaten -> Roots -> Alerts -> Entscheidungen."""
    la = handlungen(r)
    kd = kandidaten(r)
    e = ent[(ent["zelle"] == "classifier_lrxdetektor")]
    zeilen = []
    gruppen = [((c, run), r_) for (c, run), r_ in r.groupby(["condition", "run"], sort=True)] + [(("alle", ""), r)]
    for (c, run), _ in gruppen:
        def f(df):
            return df if c == "alle" else df[(df["condition"] == c) & (df["run"] == run)]
        a = f(ank[ank["ereignisart"] == "primaer"])
        a_ok = a[a["anchor_status"] == "ok"]
        k = f(kd)
        kz = k[k["gt_typ"].astype(str).str.startswith("ziel:")]
        ro = f(roots_c)
        rz = ro[ro["gt_typ"].astype(str).str.startswith("ziel:")]
        ee = f(e)
        ez = ee[ee["gt_typ"].astype(str).str.startswith("ziel:") & ee["a1_alert"].astype(bool)]
        zeilen.append({
            "condition": c, "run": run, "aufnahmeart": "" if c == "alle" else f(r)["aufnahmeart"].iloc[0],
            "handlungen": int(len(f(la))),
            "sensormeldungen_ziel": int(len(a)), "anker_ok": int(len(a_ok)),
            "anker_zeitunsicher": int((a["anchor_status"] == "zeit_unsicher").sum()),
            "anker_kein_zigbee": int((a["anchor_status"] == "kein_zigbee").sum()),
            "folge_induziert": int((f(ank)["ereignisart"] == "folge_induziert").sum()),
            "folge_restore": int((f(ank)["ereignisart"] == "folge_restore").sum()),
            "kandidaten_52b": int(len(k)), "kandidaten_ziel": int(len(kz)),
            "kandidaten_ziel_followup": int((kz["r1_rolle"] == "immediate_followup").sum()),
            "roots_gesamt": int(len(ro)), "roots_ziel": int(len(rz)),
            "roots_ziel_idle": int(((~rz["alert"].astype(bool)) & (~rz["unterdrueckt"].astype(bool))).sum()),
            "roots_ziel_unterdrueckt": int(rz["unterdrueckt"].astype(bool).sum()),
            "alerts_ziel": int(rz["alert"].astype(bool).sum()),
            "alerts_gesamt": int(ro["alert"].astype(bool).sum()),
            "alerts_nichtziel": int((ro["alert"].astype(bool) & ~ro["gt_typ"].astype(str).str.startswith("ziel:")).sum()),
            "entscheidungen_ziel": int(len(ez)),
            "ziel_konsistent": int((ez["IDS0"] == "konsistent").sum()), "ziel_alarm": int((ez["IDS0"] == "alarm").sum()),
            "ziel_klassenkonflikt": int((ez["klassenkonflikt"] == "ja").sum()),
        })
    return pd.DataFrame(zeilen)


def alerts_herkunft(ent: pd.DataFrame) -> pd.DataFrame:
    """Die A1-Alerts (Entscheidungen) nach Herkunft, je Zelle und Variante: Ausgang und Bewertung."""
    zeilen = []
    for zelle in ZELLEN:
        e = ent[(ent["zelle"] == zelle) & (ent["IDS0"] != "keine_entscheidung")]
        for herk, g in e.groupby("herkunft", sort=False):
            z = {"zelle": zelle, "herkunft": herk, "entscheidungen": int(len(g))}
            for v in VARIANTEN:
                z[f"{v}_konsistent"] = int((g[v] == "konsistent").sum())
                z[f"{v}_alarm"] = int((g[v] == "alarm").sum())
                z[f"{v}_nicht_entscheidbar"] = int((g[v] == "nicht_entscheidbar").sum())
                z[f"{v}_bewertung"] = "; ".join(f"{k} {n}" for k, n in g[f"bewertung_{v}"].value_counts().items())
            zeilen.append(z)
    return pd.DataFrame(zeilen)


BEKANNT = tuple(ZIELKLASSEN) + ("restore",)
NAH_NS = 5_000_000_000


def vierfelder(ent: pd.DataFrame, anker_ok: pd.DataFrame, a3q: dict[str, pd.DataFrame],
               roots_c: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Bidirektionale Abdeckung ueber die sicheren Zielmeldungen je Zelle, mit Zerlegung.
    A3+ := tabellenbekannter Eintrag der A3-Quelle im Fenster um den Anker (siehe Modulkopf)."""
    zeilen, detail = [], []
    rc = roots_c[roots_c["gt_typ"].astype(str).str.startswith("ziel:")].set_index("gt_primaer_id")
    for zelle in ZELLEN:
        a3n = zelle.split("x")[1]
        a3 = a3q[a3n]
        e = ent[ent["zelle"] == zelle]
        ez = e[e["gt_typ"].astype(str).str.startswith("ziel:")]
        e_alert = ez[ez["a1_alert"].astype(bool)].set_index("gt_primaer_id")
        z = {"zelle": zelle, "a3_quelle": a3n, "a3_plus_bedeutet": "klartext_zustellung" if a3n == "oracle" else "metadatensignatur",
             "sensormeldungen": int(len(anker_ok)), "A1+A3+": 0, "A1+A3-": 0, "A3+A1-": 0, "A1-A3-": 0,
             "A1+A3-_unknown": 0, "A1+A3-_ausserhalb": 0, "A1+A3-_kein_eintrag": 0,
             "A1-_nur_unknown_im_fenster": 0, "A1-_unterdrueckt": 0, "A1-_idle": 0, "A1-_kein_root": 0,
             "A1+A3+_klassenkonflikt": 0, "ids0_abweichung": 0, "anker_root_abstand_max_s": 0.0}
        for _, a in anker_ok.iterrows():
            eid, t = a["event_id"], int(a["anker_ns"])
            k = a3[(a3["condition"] == a["condition"]) & (a3["run"] == a["run"])]
            im = k[(k["a3_ns"] >= t - FENSTER_VOR_NS) & (k["a3_ns"] <= t + FENSTER_NACH_NS)]
            bekannt_im = im[im["meldungsart"].isin(BEKANNT)]
            nah = k[(k["a3_ns"] >= t - NAH_NS) & (k["a3_ns"] <= t + NAH_NS) & k["meldungsart"].isin(BEKANNT)]
            a3_plus = bool(len(bekannt_im))
            d = {"zelle": zelle, "event_id": eid, "klasse": a["klasse"], "anker_ns": t, "a1_alert": eid in e_alert.index,
                 "a3_plus": a3_plus, "a3_irgendein_im_fenster": bool(len(im)),
                 "a3_meldungsarten_im_fenster": ";".join(sorted(set(im["meldungsart"].astype(str)))),
                 "ausgang_IDS0": "keine_entscheidung", "ausgang_IDS1": "keine_entscheidung", "anker_minus_root_s": "", "zerlegung": "",
                 "ids0_abweichung": False}
            if d["a1_alert"]:
                row = e_alert.loc[eid] if not isinstance(e_alert.loc[eid], pd.DataFrame) else e_alert.loc[eid].iloc[0]
                d["ausgang_IDS0"], d["ausgang_IDS1"] = row["IDS0"], row["IDS1"]
                d["anker_minus_root_s"] = round((t - int(row["root_ns"])) / 1e9, 3)
                z["anker_root_abstand_max_s"] = max(z["anker_root_abstand_max_s"], abs(d["anker_minus_root_s"]))
                if (row["IDS0"] == "konsistent") != a3_plus:
                    z["ids0_abweichung"] += 1
                    d["ids0_abweichung"] = True
                if a3_plus:
                    z["A1+A3+"] += 1
                    d["feld"] = "A1+A3+"
                    if row["klassenkonflikt"] == "ja":
                        z["A1+A3+_klassenkonflikt"] += 1
                else:
                    z["A1+A3-"] += 1
                    d["feld"] = "A1+A3-"
                    if len(im):
                        z["A1+A3-_unknown"] += 1; d["zerlegung"] = "nur_unknown_im_fenster"
                    elif len(nah):
                        z["A1+A3-_ausserhalb"] += 1; d["zerlegung"] = "bekannt_ausserhalb_fenster_bis_5s"
                    else:
                        z["A1+A3-_kein_eintrag"] += 1; d["zerlegung"] = "kein_eintrag"
            else:
                if zelle.startswith("classifier") and eid in rc.index:
                    row = rc.loc[eid] if not isinstance(rc.loc[eid], pd.DataFrame) else rc.loc[eid].iloc[0]
                    d["anker_minus_root_s"] = round((t - int(row["root_ns"])) / 1e9, 3)
                    z["anker_root_abstand_max_s"] = max(z["anker_root_abstand_max_s"], abs(d["anker_minus_root_s"]))
                    if bool(row["unterdrueckt"]):
                        z["A1-_unterdrueckt"] += 1; d["zerlegung"] = "b1_unterdrueckt"
                    else:
                        z["A1-_idle"] += 1; d["zerlegung"] = "idle"
                else:
                    z["A1-_kein_root"] += 1; d["zerlegung"] = "kein_root"
                if a3_plus:
                    z["A3+A1-"] += 1; d["feld"] = "A3+A1-"
                else:
                    z["A1-A3-"] += 1; d["feld"] = "A1-A3-"
                    if len(im):
                        z["A1-_nur_unknown_im_fenster"] += 1; d["zerlegung"] += "+nur_unknown_im_fenster"
            detail.append(d)
        z["summe"] = z["A1+A3+"] + z["A1+A3-"] + z["A3+A1-"] + z["A1-A3-"]
        zeilen.append(z)
    return pd.DataFrame(zeilen), pd.DataFrame(detail)


def a3_ohne_a1(ent: pd.DataFrame, a3_det: pd.DataFrame, r: pd.DataFrame) -> pd.DataFrame:
    """A3-Detektor-Eintraege, die in der Zelle classifier_lr x detektor keinem A1-Alert zugeordnet
    wurden, nach Aufnahmeart, Meldungsart und Referenztyp (eval_a3). Kein Alarmfall."""
    e = ent[(ent["zelle"] == "classifier_lrxdetektor") & (ent["a3_id"].astype(str) != "")]
    gepaart = set(e["a3_id"])
    ref = a3_referenz(r)[["condition", "run", "kandidat_id", "gt_typ"]]
    k = a3_det.merge(ref, left_on=["condition", "run", "a3_id"], right_on=["condition", "run", "kandidat_id"], how="left")
    k["gepaart"] = k["a3_id"].isin(gepaart)
    k["aufnahmeart"] = k["condition"].map(dict(zip(r["condition"], r["aufnahmeart"])))
    u = k[~k["gepaart"]]
    aus = u.groupby(["aufnahmeart", "meldungsart", "gt_typ"], dropna=False).size().reset_index(name="anzahl")
    aus["anteil_an_a3_gesamt"] = (aus["anzahl"] / len(k)).round(4)
    return aus.sort_values(["aufnahmeart", "anzahl"], ascending=[True, False]).reset_index(drop=True)
