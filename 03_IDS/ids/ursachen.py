#!/usr/bin/env python3
"""FF2.3: Fehlerursachen je IDS-Entscheidung (Protokoll v2, Abschnitt 14).

Trennt fuer jede Entscheidung (Root mit A1-Alert) und fuer jedes unterdrueckte Ziel:
    physische Referenz      Zielklasse (gt_klasse) oder Art des Nicht-Ziels (bericht_2h,
                            ohne_referenz, folge_restore, folge_induziert)
    A1                      korrekt | klasse_falsch | fehlalarm (kein physisches Zielereignis)
                            | fehlen (Ziel unterdrueckt, keine Entscheidung)
    A3                      Oracle-Zellen: klartext (Referenz selbst). Detektor-Zellen: Vergleich
                            der gepaarten Meldungsart mit den Meldungsarten, die der Client fuer
                            DIESEN ROOT tatsaechlich im Klartext empfangen hat (api_events im
                            Paarungsfenster [-0,5; +1,5] s, sonst die erste spaete Zustellung, wenn
                            ref_zustellung = verspaetet): korrekt | korrekt_kein_nachweis (unknown,
                            und es gab keine Zustellung) | unknown | falsch | fremder_block
                            (bekannte Meldung an einem Root ohne eigene Zustellung) | kein_eintrag.
                            Massstab ist die zugestellte Meldung, nicht die physische Klasse: A3 soll
                            erkennen, welche Meldung verschickt wurde.
                            Nicht verwendet wird die zeitliche Block-Referenz (kandidaten_gt, +-0,5 s
                            um den Anker): sie kennt spaete Zustellungen nicht und ordnet
                            Fehlerantwortbloecke (E7) einem Ereignis zu; sie steht nur als Spalte
                            a3_block_referenz zur Nachvollziehbarkeit.
    Zustellung (R)          ref_zustellung (Client-Klartext): ja | verspaetet | nein
    Kette konsistent (R)    nein nur, wenn eine Sensormeldung (ja/unsicher) vorliegt und keine
                            Zustellung (ref_zustellung = nein); sonst ja. Die Kette ist auch bei
                            A1-Fehlern konsistent: "A1 falsch" ist kein Kettenfehler.
    a1_funk (beschreibend)  Indikator aus der Entscheidung (Counter-Sprung beim Root-Knoten in den
                            letzten 60 s); nur Spalte und Zaehlung, keine Ursache und keine Regel
    Klassenkonflikt         bekannt (A3-Meldungsart bekannt und != A1-Klasse) | unknown | nein | -
    Ursache                 eine Hauptursache je Fall, feste Prioritaet (siehe ursache())
Nichts wird gelernt, keine Regel wird geaendert; es werden nur vorhandene Entscheidungen und
Referenzen gelesen. Ein hypothetischer klassenbasierter Abgleich ("A1-Klasse != A3-Meldungsart
-> Alarm") wird nur als Zaehlung ausgewiesen, nicht als Entscheider.
"""
from __future__ import annotations

import pandas as pd

from .konfig import FENSTER_NACH_NS, FENSTER_VOR_NS

ERWARTET_AUS_GT = {"ziel:window_open": "window_open", "ziel:window_close": "window_close", "ziel:motion": "motion",
                   "ziel:shock": "shock", "folge_restore": "restore", "folge_induziert": "shock"}
BEKANNT = {"window_open", "window_close", "motion", "shock", "restore"}


def a3_erwartet(gt_typ: str) -> str:
    """Meldungsart, die der Block laut Referenz traegt ('' = keine Sensormeldung im Block)."""
    g = str(gt_typ)
    if g.startswith("ziel_unsicher:"):
        return g.split(":", 1)[1]
    return ERWARTET_AUS_GT.get(g, "")


def a1_status(r: pd.Series) -> str:
    gt = str(r["gt_typ"])
    if not gt.startswith("ziel"):
        return "fehlalarm"
    if str(r["IDS0"]) == "keine_entscheidung":
        return "fehlen"
    return "korrekt" if str(r["a1_klasse"]) == str(r["gt_klasse"]) else "klasse_falsch"


def zugestellt(r: pd.Series, api: pd.DataFrame) -> str:
    """Meldungsarten der Klartext-Zustellungen fuer diesen Root ('+'-verbunden, '' = keine)."""
    if str(r["ref_zustellung"]) not in ("ja", "verspaetet"):
        return ""
    a = api[(api["condition"] == r["condition"]) & (api["run"] == r["run"])]
    root = int(r["root_ns"])
    im = a[(a["a3_ns"] >= root - FENSTER_VOR_NS) & (a["a3_ns"] <= root + FENSTER_NACH_NS)]
    if im.empty:
        im = a[a["a3_ns"] > root + FENSTER_NACH_NS].sort_values("a3_ns").head(1)
    return "+".join(sorted(set(im["meldungsart"].astype(str))))


def a3_status(r: pd.Series, oracle: bool) -> str:
    if str(r["IDS0"]) == "keine_entscheidung":
        return "-"
    if str(r["a3_id"]) == "":
        return "kein_eintrag"
    if oracle:
        return "klartext"
    art, soll = str(r["a3_meldungsart"]), str(r["a3_referenz_meldungsart"])
    if art == "unknown":
        return "unknown" if soll else "korrekt_kein_nachweis"
    if art in soll.split("+"):
        return "korrekt"
    return "fremder_block" if not soll else "falsch"


def konflikt(r: pd.Series) -> str:
    if str(r["IDS0"]) == "keine_entscheidung" or str(r["a3_id"]) == "":
        return "-"
    art = str(r["a3_meldungsart"])
    if art == "unknown":
        return "unknown"
    return "nein" if art == str(r["a1_klasse"]) else "bekannt"


def kette_konsistent(r: pd.Series) -> bool:
    return not (str(r["ref_sensormeldung"]) in ("ja", "unsicher") and str(r["ref_zustellung"]) == "nein")


def ursache(r: pd.Series) -> str:
    """Hauptursache einer Abweichung von 'Kette richtig beurteilt und A1-Ereignis richtig';
    Prioritaet: reale Kettenabweichung > Referenz unsicher > A1 > A3 > IDS1-Enthaltung > keine."""
    a1, a3 = r["a1"], r["a3"]
    if not r["kette_konsistent"]:
        return "kette_fehlende_korrespondenz_real"
    if str(r["gt_typ"]).startswith("ziel_unsicher"):
        return "referenz_zeitunsicher"
    if a1 == "fehlen":
        return "a1_ziel_unterdrueckt"
    if a1 == "fehlalarm":
        return {"bericht_2h": "a1_fehlalarm_statusbericht", "ohne_referenz": "a1_fehlalarm_statusbericht",
                "folge_restore": "a1_fehlalarm_rueckstellung", "folge_induziert": "a1_fehlalarm_induziert"}.get(str(r["gt_typ"]), "a1_fehlalarm_sonst")
    if a1 == "klasse_falsch":
        return "a1_klassenverwechslung"
    if a3 in ("unknown", "kein_eintrag", "falsch", "fremder_block"):
        return f"a3_{a3}"
    if str(r["IDS1"]) == "nicht_entscheidbar":
        return "ids1_enthaltung"
    return "keine"


def analysiere(ent: pd.DataFrame, a3_gt: dict[str, str], api: pd.DataFrame) -> pd.DataFrame:
    """Eine Zeile je Entscheidung und je unterdrueckter Zielmeldung (A1-Fehlen).
    api: Klartext-Zustellungen (condition, run, a3_ns, meldungsart) wie eingaben.a3_oracle."""
    e = ent[(ent["IDS0"] != "keine_entscheidung") | ent["gt_typ"].astype(str).str.startswith("ziel")].copy()
    oracle = e["zelle"].astype(str).str.endswith("xoracle")
    e["referenz_klasse"] = [str(k) if str(g).startswith("ziel") else str(g) for k, g in zip(e["gt_klasse"], e["gt_typ"])]
    e["a1"] = [a1_status(r) for _, r in e.iterrows()]
    e["a3_referenz_meldungsart"] = [zugestellt(r, api) for _, r in e.iterrows()]
    e["a3"] = [a3_status(r, bool(o)) for (_, r), o in zip(e.iterrows(), oracle)]
    e["a3_block_referenz"] = ["" if o or str(i) == "" else a3_gt.get(str(i), "") for o, i in zip(oracle, e["a3_id"])]
    e["klassenkonflikt_art"] = [konflikt(r) for _, r in e.iterrows()]
    e["kette_konsistent"] = [kette_konsistent(r) for _, r in e.iterrows()]
    e["ursache"] = [ursache(r) for _, r in e.iterrows()]
    spalten = ["zelle", "condition", "run", "root_id", "root_ns", "referenz_klasse", "gt_typ", "a1_klasse", "a1", "a1_funk", "a3_id",
               "a3_ns", "a3_meldungsart", "a3_referenz_meldungsart", "a3_block_referenz", "a3", "ref_sensormeldung", "ref_zustellung", "ref_pfad",
               "kette_konsistent", "klassenkonflikt_art", "IDS0", "IDS0_naiv", "IDS1", "IDS1_grund",
               "bewertung_IDS0", "bewertung_IDS1", "ursache"]
    if "phase" in e:
        spalten.insert(3, "phase")
    return e[spalten].reset_index(drop=True)


def zusammenfassung(u: pd.DataFrame) -> pd.DataFrame:
    """Je Zelle: Ursachen und die Wirkung eines hypothetischen klassenbasierten Abgleichs."""
    zeilen = []
    for zelle, g in u.groupby("zelle", sort=False):
        d = g[g["IDS0"] != "keine_entscheidung"]
        unsicher = d["gt_typ"].astype(str).str.startswith("ziel_unsicher")
        z = {"zelle": zelle, "entscheidungen": len(d), "a1_fehlen": int((g["a1"] == "fehlen").sum()),
             "kette_inkonsistent_real": int((~d["kette_konsistent"]).sum()),
             "a1_korrekt": int((d["a1"] == "korrekt").sum()), "a1_klasse_falsch": int((d["a1"] == "klasse_falsch").sum()),
             "a1_fehlalarm": int((d["a1"] == "fehlalarm").sum()),
             "a3_korrekt": int(d["a3"].isin(["korrekt", "korrekt_kein_nachweis", "klartext"]).sum()),
             "a3_unknown": int((d["a3"] == "unknown").sum()), "a3_falsch": int((d["a3"] == "falsch").sum()),
             "a3_fremder_block": int((d["a3"] == "fremder_block").sum()),
             "a3_kein_eintrag": int((d["a3"] == "kein_eintrag").sum()),
             "konflikt_bekannt": int((d["klassenkonflikt_art"] == "bekannt").sum()),
             "konflikt_unknown": int((d["klassenkonflikt_art"] == "unknown").sum()),
             "konflikt_bekannt_bei_konsistenter_kette": int(((d["klassenkonflikt_art"] == "bekannt") & d["kette_konsistent"]).sum()),
             "konflikt_bekannt_a1_falsch_a3_korrekt": int(((d["klassenkonflikt_art"] == "bekannt") & d["a1"].isin(["klasse_falsch", "fehlalarm"])
                                                           & d["a3"].isin(["korrekt", "klartext"]) & ~unsicher).sum()),
             "konflikt_bekannt_a1_a3_korrekt": int(((d["klassenkonflikt_art"] == "bekannt") & (d["a1"] == "korrekt")
                                                    & d["a3"].isin(["korrekt", "klartext"]) & ~unsicher).sum()),
             "konflikt_bekannt_referenz_unsicher": int(((d["klassenkonflikt_art"] == "bekannt") & unsicher).sum()),
             "konflikt_bekannt_a3_falsch": int(((d["klassenkonflikt_art"] == "bekannt") & (d["a3"] == "falsch")).sum()),
             "ids1_nicht_entscheidbar": int((d["IDS1"] == "nicht_entscheidbar").sum()),
             "funkluecke": int((d["a1_funk"] == "luecke").sum()),
             "funkluecke_a1_abweichend_oder_unsicher": int(((d["a1_funk"] == "luecke") & ((d["a1"] != "korrekt") | unsicher)).sum())}
        for k, n in g["ursache"].value_counts().items():
            z[f"ursache_{k}"] = int(n)
        zeilen.append(z)
    return pd.DataFrame(zeilen).fillna(0)
