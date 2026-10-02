#!/usr/bin/env python3
"""Stufe 5, Teil 2: gemeinsame Roh-Merkmalsmatrix fuer Problem A.

Eine Zeile je Fenster aus features/_windows/windows.csv (build_windows), eine
Spalte je Merkmal. Jedes Merkmal ist hier genau einmal definiert. Der Schritt
zieht keine Stichprobe, imputiert nichts und waehlt nichts aus: das tun
make_feature_set und die Trainingspipeline.

Arbeitsplan: docs/feature_sets_event_classifier_ids_aktualisiert_v3.md,
Abschnitt 5.1 (Merkmalsliste, D9) und Phase 4.

FOKUS-KNOTEN (entschieden 02.10.2026)
    Die Zigbee-Merkmale beziehen sich auf einen Knoten. Er wird fuer ALLE
    Fenster mit derselben Regel bestimmt, ohne Label, API oder Referenz:
        1. Sender des ersten nicht wiederholten Sensor-Datenframes im Fenster
        2. sonst Sender des ersten Data Requests im Fenster
        3. sonst kein Fokus
    Das FOKUSEREIGNIS ist dieser Frame; auf seine Zeit beziehen sich die
    Zeitmerkmale, nicht auf den Fensteranker. Die Kurzadresse dient nur
    intern zum Gruppieren und wird nicht gespeichert.
    focus_source (datenframe | data_request | kein) und focus_defined sind
    QC-Spalten und duerfen in kein Modell gelangen.

UNDEFINIERT BLEIBT NaN
    Ein Merkmal, das mangels Fokus oder mangels Folgeereignis nicht definiert
    ist, bleibt NaN. Kein Sentinelwert, keine Imputation. Zaehlmerkmale sind
    0, wenn nichts beobachtet wurde. Davon getrennt ist die Zensierung:
    nachlauf_zensiert sagt, dass ein Nachlauf bis ans Fensterende reicht und
    deshalb nicht vollstaendig beobachtet ist.

MERKMALE (Gruppe in Klammern; Spaltenverzeichnis in merkmale_spalten.csv)
    Sensor-Datenframe: Datenframe eines Knotens an den Koordinator, keine
    Funkwiederholung. Alle Zaehler gelten fuer den Fokus-Knoten im Fenster.

    a1_kern
        n_k2c_52, n_k2c_51, n_k2c_43, n_k2c_sonst
                              Datenframes Knoten -> Koordinator je Laenge
        n_c2k_43, n_c2k_48, n_c2k_sonst
                              Datenframes Koordinator -> Knoten je Laenge
        zweiter_52_vorhanden  mindestens zwei 52-B-Frames des Knotens
        n_polls               Data Requests des Knotens
        erster_poll_s         erster Data Request NACH dem Fokusereignis,
                              Abstand zu ihm
        poll_abstand_median_s Median der Abstaende zwischen aufeinander-
                              folgenden Data Requests (mindestens zwei)
        n_ack_pending         Bestaetigungen auf Data Requests des Knotens
                              mit Pending-Bit. Der ACK traegt keine Adresse;
                              er wird ueber MAC-Sequenznummer und Zeit
                              zugeordnet (erster passender in ACK_FRIST_NS).
                              Wie oft mehrere ACKs passen und ob sie sich im
                              Pending-Bit unterscheiden, steht in
                              features_ack.csv
    a1_nur_qc   (in der Matrix, aber fuer kein Modell freigegeben)
        nachlauf_ende_s       Nachlauf = Data Requests nach dem Fokusereignis
                              in kurzem Abstand (unter NACHLAUF_ABSTAND_NS):
                              Abstand vom Fokusereignis zum letzten
        nachlauf_zensiert     der letzte Data Request des Nachlaufs liegt
                              naeher am Fensterende als NACHLAUF_ABSTAND_NS;
                              ob er weitergeht, ist im Fenster nicht zu sehen
        Bei 4,5 s Fensterlaenge endet kein Nachlauf im Fenster: beide Groessen
        sind in allen Ereignis- und frame-verankerten Negativfenstern
        praktisch konstant und wuerden vor allem Raster gegen frame-verankert
        kodieren. Deshalb nicht im Kern (entschieden 02.10.2026).
    a1_ablation_abstand
        zweiter_52_abstand_s  Abstand vom Fokusereignis zum zweiten
                              52-B-Frame des Knotens im Fenster
    a1_history   (State/History, Rueckblick ueber das Fenster hinaus)
        dt_voriger_52_s       Zeit vom Fokusereignis zurueck zum vorigen
                              52-B-Frame des Fokus-Knotens, hoechstens
                              RUECKBLICK_NS
        voriger_52_im_rueckblick   es gab einen. NaN, wenn keiner gefunden
                              wurde und der Rueckblick ueber den Beginn des
                              Gueltigkeitsfensters hinausreicht (dann ist
                              'keiner' nicht beobachtet)
    a2   (nur aus eth0 und der Lage des Fensters; kein Zigbee)
        a2_n_kandidaten       Cloud-Kandidaten, die im Fenster beginnen
        a2_kandidat_in_toleranz   ein Kandidat beginnt hoechstens
                              KOPPLUNG_TOLERANZ_S vor oder nach dem
                              Fensteranker (Fensterbeginn + 0,5 s). In der
                              Sicht A2 gibt es keinen Funkframe; der Anker
                              ist dort die Oracle-Segmentierung (D3)
    a2_signatur   (in der Matrix, aber fuer LR und RF NICHT freigegeben)
        a2_nutzlast_vom, a2_nutzlast_zum   Nutzlast des Kandidaten in der
                              Toleranz je Richtung (der dem Anker naechste),
                              in Byte. Absolute Groessen auf eth0 haengen
                              stark von der Konfiguration ab (D5 im
                              Arbeitsplan) und sind deshalb kein Merkmal des
                              ML-Hauptsets. Sie bleiben fuer die QC und fuer
                              die eindimensionale Signaturbaseline D7 der
                              Sicht A2 (1-NN auf a2_nutzlast_vom), die
                              ausdruecklich NICHT belegt, dass die absolute
                              Nutzlast ein robustes Merkmal waere
    fusion   (Koinzidenz zwischen den Kanaelen, am Fokusereignis)
        fusion_a2_bei_fokus   Cloud-Kandidat hoechstens KOPPLUNG_TOLERANZ_S
                              vor oder nach dem Fokusereignis
        fusion_a3_bei_fokus   ebenso fuer den Long-Poll-Kandidaten; NaN in
                              Aufnahmen ohne lokalen Client. Wird getrennt
                              berichtet
    a3_regel   (Seitenkanal, nur fuer die Regeltabelle D7; kein ML-Merkmal)
        a3_nutzlast_bei_fokus Nutzlast vom Controller des Long-Poll-
                              Kandidaten, der dem Fokusereignis am naechsten
                              liegt, hoechstens KOPPLUNG_TOLERANZ_S entfernt.
                              NaN ohne Kandidat, ohne Fokus oder ohne lokalen
                              Client.
                              EINSCHRAENKUNG: der Fokus kommt vom beobachteten
                              Zigbee-Kandidaten. Die Spalte ist deshalb
                              live-tauglich nur fuer die Fusion A1 + A3. Fuer
                              einen Beobachter, der NUR A3 sieht, reicht
                              diese Fokusdefinition nicht: in Problem B wird
                              A3 allein am beobachtbaren 8444-Kandidaten
                              verankert (A3-Kandidat -> Nutzlast ->
                              Regeltabelle)
    A3 hat kein Merkmalsset: die Blockgroesse bleibt Regeltabelle (D7).

    VERFUEGBARKEIT (Spalte im Spaltenverzeichnis)
        offline_and_live     aus dem beobachteten Verkehr allein berechenbar,
                             sobald ein Kandidat bzw. Fokusereignis vorliegt
        offline_oracle_only  die jetzige Operationalisierung braucht einen
                             bekannten Fensteranker. Das betrifft die vier
                             a2-Merkmale: in der Sicht A2 gibt es keinen
                             Funkframe, der Anker stammt aus der
                             Oracle-Segmentierung von Problem A. Es heisst
                             NICHT, dass A2 live nichts sehen kann: fuer
                             Problem B bekommt A2 einen eigenen
                             Kandidatengenerator und daraus gegebenenfalls
                             eigene live-taugliche Merkmale

    Was ein Cloud- bzw. Long-Poll-Kandidat ist, legt der an der Baseline
    eingefrorene Bezug fest (KR in der Analyse). Die Kandidaten werden aus
    den Ausgaben der Analyse gelesen und nicht neu gebildet.

    REQUIRES_FOLD_FIT. Dieser Bezug ist an ALLEN Baselines gelernt, also
    auch an Aufnahmen, die in einer Kreuzvalidierung im Testteil liegen. Die
    Spalten der Gruppen a2 und fusion sind deshalb im Spaltenverzeichnis mit
    requires_fold_fit = True markiert: ihre Werte hier taugen fuer QC und
    Beschreibung, nicht direkt fuer eine Kreuzvalidierung. Dort wird die
    Kandidatendefinition je Trainingsfalte gelernt und unveraendert auf die
    Testfalte angewendet.

NICHT ENTHALTEN: absolute Bytes und Paketzahlen auf eth0, 'irgendein
eth0-Block', Latenzwerte zwischen den Kanaelen, Adresswerte, Zaehler und
Sequenznummern, alles aus der API, der Live-Zustand.

EINGABE (nur lesen)
    features/_windows/windows.csv, prepared/zigbee/...
    analysis_new/{baseline,events}/..._kandidaten_zeitpunkte.csv und
    ..._eth_bloecke.csv (Kandidaten und ihre Nutzlast)

AUSGABE
    features/_roh/merkmale_roh.csv       die Matrix: Metadaten, QC, Merkmale
    features/_roh/merkmale_spalten.csv   je Spalte Gruppe und Rolle
    qc/features/features_fokus.csv       Fokusquelle je Art, Herkunft, Konf.
    qc/features/features_nan.csv         Anteil NaN je Merkmal und Herkunft
    qc/features/features_uebersicht.csv  Kennwerte je Merkmal, Klasse,
                                         Herkunft
    qc/features/features_ack.csv         je Run: Data Requests mit keinem,
                                         einem, mehreren passenden ACKs
Der Ordner beginnt mit '_': die Matrix ist kein Feature-Set, sie enthaelt
Labels und Metadaten.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import FEATURES_DIR, OUTPUT_ROOT, PREPARED_ZIGBEE_DIR, QC_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import (ACK_FRIST_NS, KANDIDAT_LAENGEN_B, KOORDINATOR, KOPPLUNG_TOLERANZ_S,
                          MAC_DATA_REQUEST, lade_kanal, lies_tabelle, schreibe_csv)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_windows import VOR_NS, WINDOWS_CSV

ANALYSE = OUTPUT_ROOT / "analysis_new"
KANDIDATEN_CSV = [ANALYSE / "baseline" / "baseline_kandidaten_zeitpunkte.csv",
                  ANALYSE / "events" / "events_kandidaten_zeitpunkte.csv"]
BLOECKE_CSV = [ANALYSE / "baseline" / "baseline_eth_bloecke.csv",
               ANALYSE / "events" / "events_eth_bloecke.csv"]

MATRIX_CSV = FEATURES_DIR / "_roh" / "merkmale_roh.csv"
SPALTEN_CSV = FEATURES_DIR / "_roh" / "merkmale_spalten.csv"
QC_FEATURES_DIR = QC_DIR / "features"
FOKUS_CSV = QC_FEATURES_DIR / "features_fokus.csv"
ACK_CSV = QC_FEATURES_DIR / "features_ack.csv"
NAN_CSV = QC_FEATURES_DIR / "features_nan.csv"
UEBERSICHT_CSV = QC_FEATURES_DIR / "features_uebersicht.csv"

TOLERANZ_NS = int(KOPPLUNG_TOLERANZ_S * 1e9)

# Nachlauf: zwei Data Requests gehoeren zusammen, wenn sie hoechstens so weit
# auseinanderliegen. Gemessen (Z2, N): im Nachlauf 0,50 s, im Takt 7,5 s
# (Kontaktknoten) bzw. 15 s (Bewegungsmelder); dazwischen liegt fast nichts.
# Die Schwelle liegt in dieser Luecke und unter der Fensterlaenge. Anders als
# in der Analyse haengt sie nicht vom Takt des Runs ab: ein Fenster kennt
# seinen Run nicht.
NACHLAUF_ABSTAND_NS = 2 * 10**9

# Rueckblick fuer dt_voriger_52_s. Gemessen (N): die Rueckstellung kommt bis
# 62 s nach dem Anker; darueber hinaus traegt der Abstand nichts mehr.
RUECKBLICK_NS = 65 * 10**9

KEIN_SENSOR = ("", KOORDINATOR, "0xffff")

# Spalten der Matrix mit Gruppe. 'meta' und 'qc' gelangen in kein Modell.
META = ["window_id", "datensatz", "condition", "run", "konfiguration", "kind", "klasse",
        "herkunft", "clean_positive", "sonderverkehr"]
QC = ["focus_source", "focus_defined", "fokus_gleich_anker", "rueckblick_vollstaendig",
      "a3_sicht_vorhanden"]
MERKMALE = {
    "a1_kern": ["n_k2c_52", "n_k2c_51", "n_k2c_43", "n_k2c_sonst", "n_c2k_43", "n_c2k_48",
                "n_c2k_sonst", "zweiter_52_vorhanden", "n_polls", "erster_poll_s",
                "poll_abstand_median_s", "n_ack_pending"],
    "a1_nur_qc": ["nachlauf_ende_s", "nachlauf_zensiert"],
    "a1_ablation_abstand": ["zweiter_52_abstand_s"],
    "a1_history": ["dt_voriger_52_s", "voriger_52_im_rueckblick"],
    "a2": ["a2_n_kandidaten", "a2_kandidat_in_toleranz"],
    "a2_signatur": ["a2_nutzlast_vom", "a2_nutzlast_zum"],
    "fusion": ["fusion_a2_bei_fokus", "fusion_a3_bei_fokus"],
    "a3_regel": ["a3_nutzlast_bei_fokus"],
}
# Verfuegbarkeit je Gruppe (entschieden 02.10.2026), siehe Kopf.
VERFUEGBARKEIT = {"a1_kern": "offline_and_live", "a1_nur_qc": "offline_and_live",
                  "a1_ablation_abstand": "offline_and_live", "a1_history": "offline_and_live",
                  "a2": "offline_oracle_only", "a2_signatur": "offline_oracle_only",
                  "fusion": "offline_and_live",
                  "a3_regel": "offline_and_live"}
# Einschraenkungen zur Verfuegbarkeit, je Spalte (stehen im Spaltenverzeichnis).
HINWEIS = {"a2_nutzlast_vom": "nur QC und Signaturbaseline D7 (1-NN); absolute Groesse, "
                              "konfigurationsabhaengig (D5), kein ML-Merkmal",
           "a2_nutzlast_zum": "nur QC; absolute Groesse, konfigurationsabhaengig (D5), "
                              "kein ML-Merkmal",
           "a3_nutzlast_bei_fokus":
           "live nur in der Fusion A1+A3 (Fokus vom Zigbee-Kandidaten); fuer A3 allein "
           "in Problem B am 8444-Kandidaten verankern"}
# Gruppen, deren Spalten in kein Modell gelangen, und Gruppen, deren Werte von
# einem gelernten Bezug abhaengen (siehe REQUIRES_FOLD_FIT im Kopf).
NICHT_IM_MODELL = {"meta", "qc", "a1_nur_qc", "a2_signatur", "a3_regel"}
REQUIRES_FOLD_FIT = {"a2", "a2_signatur", "fusion", "a3_regel"}

ZAEHLER = ["n_k2c_52", "n_k2c_51", "n_k2c_43", "n_k2c_sonst", "n_c2k_43", "n_c2k_48",
           "n_c2k_sonst", "zweiter_52_vorhanden", "n_polls", "n_ack_pending", "a2_n_kandidaten",
           "a2_kandidat_in_toleranz"]
ZEITEN = ["erster_poll_s", "poll_abstand_median_s", "nachlauf_ende_s", "zweiter_52_abstand_s"]


# =============================================================================
# EINLESEN
# =============================================================================

def lade_kandidaten() -> tuple[dict, dict, set]:
    """Kandidaten auf eth0 je Run, aus den Ausgaben der Analyse (Bezug an
    allen Baselines gelernt)."""
    kand = pd.concat([pd.DataFrame(lies_tabelle(p)) for p in KANDIDATEN_CSV],
                     ignore_index=True)
    bloecke = pd.concat([pd.DataFrame(lies_tabelle(p))[
        ["condition", "run", "dienst", "von_ns", "nutzlast_vom_controller",
         "nutzlast_zum_controller"]] for p in BLOECKE_CSV], ignore_index=True)
    return kandidaten_aus_tabellen(kand, bloecke)


def kandidaten_aus_tabellen(kand: pd.DataFrame, bloecke: pd.DataFrame
                            ) -> tuple[dict, dict, set]:
    """Kandidaten- und Blocktabelle (Spalten condition, run, generator bzw.
    dienst, von_ns, Nutzlast) in die Form bringen, die die Merkmale brauchen.
    Dieselbe Funktion fuer die Tabellen der Analyse und fuer die je Falte neu
    gebildeten (models/fold_bezug.py).

    Rueckgabe:
        cloud   (condition, run) -> (Beginn in ns, Nutzlast vom Controller,
                                     Nutzlast zum Controller), nach Zeit
        lp      (condition, run) -> (Beginn in ns der Long-Poll-Kandidaten,
                                     Nutzlast vom Controller)
        mit_lp  Runs mit Verkehr auf tcp_8444 (Sicht A3 vorhanden)
    """
    kand = kand.assign(von_ns=kand["von_ns"].astype("int64"))
    bloecke = bloecke.assign(von_ns=bloecke["von_ns"].astype("int64"))
    mit_lp = set(map(tuple, bloecke.loc[bloecke["dienst"] == "tcp_8444",
                                        ["condition", "run"]].drop_duplicates().to_numpy()))
    cloud_bloecke = bloecke[bloecke["dienst"] == "tcp_443"].drop_duplicates(
        ["condition", "run", "von_ns"])
    c = kand[kand["generator"] == "cloud_block"].merge(
        cloud_bloecke, on=["condition", "run", "von_ns"], how="left")
    if c["nutzlast_vom_controller"].isna().any():
        raise ValueError("Cloud-Kandidat ohne Block in der Blocktabelle")
    cloud, lp = {}, {}
    for (cond, run), g in c.groupby(["condition", "run"]):
        g = g.assign(t=g["von_ns"].astype("int64")).sort_values("t")
        cloud[(cond, run)] = (g["t"].to_numpy(),
                              g["nutzlast_vom_controller"].astype(int).to_numpy(),
                              g["nutzlast_zum_controller"].astype(int).to_numpy())
    lp_bloecke = bloecke[bloecke["dienst"] == "tcp_8444"].drop_duplicates(
        ["condition", "run", "von_ns"])
    kand_lp = kand[kand["generator"] == "lp_zyklus"].merge(
        lp_bloecke, on=["condition", "run", "von_ns"], how="left")
    if kand_lp["nutzlast_vom_controller"].isna().any():
        raise ValueError("Long-Poll-Kandidat ohne Block in der Blocktabelle")
    for (cond, run), g in kand_lp.groupby(["condition", "run"]):
        g = g.assign(t=g["von_ns"].astype("int64")).sort_values("t")
        lp[(cond, run)] = (g["t"].to_numpy(),
                           g["nutzlast_vom_controller"].astype(int).to_numpy())
    return cloud, lp, mit_lp


class Funkverkehr:
    """Die Frames eines Runs, vorsortiert nach dem, was die Merkmale brauchen.
    Alle Felder sind nach Zeit sortierte Arrays."""

    def __init__(self, zigbee: pd.DataFrame) -> None:
        z = zigbee
        daten = (z["wpan_frame_type"] == "0x0001") & (z["is_retransmission"] != "True")
        vom_knoten = daten & (z["wpan_dst16"] == KOORDINATOR) & ~z["wpan_src16"].isin(KEIN_SENSOR)
        zum_knoten = daten & (z["wpan_src16"] == KOORDINATOR) & ~z["wpan_dst16"].isin(KEIN_SENSOR)
        polls = ((z["wpan_frame_type"] == "0x0003") & (z["wpan_cmd"] == MAC_DATA_REQUEST)
                 & ~z["wpan_src16"].isin(KEIN_SENSOR))

        self.k2c_t = z.loc[vom_knoten, "epoch_ns"].to_numpy()
        self.k2c_knoten = z.loc[vom_knoten, "wpan_src16"].to_numpy()
        self.k2c_laenge = z.loc[vom_knoten, "frame_len"].to_numpy()
        self.c2k_t = z.loc[zum_knoten, "epoch_ns"].to_numpy()
        self.c2k_knoten = z.loc[zum_knoten, "wpan_dst16"].to_numpy()
        self.c2k_laenge = z.loc[zum_knoten, "frame_len"].to_numpy()

        p = z.loc[polls, ["epoch_ns", "wpan_seq_no", "wpan_src16"]]
        acks = z.loc[z["wpan_frame_type"] == "0x0002",
                     ["epoch_ns", "wpan_seq_no", "wpan_pending"]]
        # erster ACK mit gleicher MAC-Sequenznummer innerhalb der Frist
        mit_ack = pd.merge_asof(p, acks, on="epoch_ns", by="wpan_seq_no", direction="forward",
                                tolerance=ACK_FRIST_NS, allow_exact_matches=False)
        self.poll_t = p["epoch_ns"].to_numpy()
        self.poll_knoten = p["wpan_src16"].to_numpy()
        self.poll_pending = (mit_ack["wpan_pending"] == "True").to_numpy()

        # QC: wie viele ACKs passen je Data Request, und sind sie sich einig?
        ack_t = acks["epoch_ns"].to_numpy()
        ack_seq = acks["wpan_seq_no"].to_numpy()
        ack_pending = (acks["wpan_pending"] == "True").to_numpy()
        zahl = {"data_requests": len(p), "ohne_ack": 0, "ein_ack": 0, "mehrere_acks": 0,
                "mehrere_mit_verschiedenem_pending": 0,
                "davon_erster_ohne_pending": 0}
        for t, seq in zip(self.poll_t, p["wpan_seq_no"].to_numpy()):
            a, b = np.searchsorted(ack_t, [t + 1, t + ACK_FRIST_NS + 1])
            passend = ack_pending[a:b][ack_seq[a:b] == seq]
            if len(passend) == 0:
                zahl["ohne_ack"] += 1
            elif len(passend) == 1:
                zahl["ein_ack"] += 1
            else:
                zahl["mehrere_acks"] += 1
                if passend.any() and not passend.all():
                    zahl["mehrere_mit_verschiedenem_pending"] += 1
                    zahl["davon_erster_ohne_pending"] += int(not passend[0])
        self.ack_qc = zahl

        ist_52 = np.isin(self.k2c_laenge, KANDIDAT_LAENGEN_B)
        self.t52 = {k: self.k2c_t[ist_52 & (self.k2c_knoten == k)]
                    for k in set(self.k2c_knoten)}


# =============================================================================
# MERKMALE EINES FENSTERS
# =============================================================================

def funkmerkmale(f: Funkverkehr, start: int, ende: int, anker: int, valid_from: int,
                 fokus: tuple[str, int] | None = None) -> dict:
    """Fokus-Knoten bestimmen und die Zigbee-Merkmale des Fensters rechnen.

    Ohne fokus (Problem A, eingefroren): die Fokus-Regel in drei Stufen.

    Mit fokus = (Knoten, Zeit in ns) (Problem B): der Kandidat ist der Fokus,
    die Regel wird nicht angewendet. Alle Zeitmerkmale beziehen sich dann auf
    den Kandidaten, und zweiter_52_vorhanden / zweiter_52_abstand_s meinen
    einen 52-B-Frame des Knotens NACH dem Kandidaten: ein 52-B-Frame in den
    0,5 s davor ist kein 'zweiter Frame nach dem Ereignis'. Die Zaehler
    gelten weiter fuer den ganzen Kontext [start, ende).
    Liegt der Fokus der Regel ohnehin auf dem Kandidaten und kein 52-B-Frame
    des Knotens davor, sind beide Aufrufe gleich.
    """
    nan = float("nan")
    a, b = np.searchsorted(f.k2c_t, [start, ende])
    pa, pb = np.searchsorted(f.poll_t, [start, ende])
    aus = {"focus_source": "kein", "focus_defined": False, "fokus_gleich_anker": "",
           "rueckblick_vollstaendig": "", "fokus_ns": None}
    aus |= dict.fromkeys(["n_k2c_52", "n_k2c_51", "n_k2c_43", "n_k2c_sonst", "n_c2k_43",
                          "n_c2k_48", "n_c2k_sonst", "zweiter_52_vorhanden", "n_polls",
                          "n_ack_pending"], 0)
    aus |= dict.fromkeys(["erster_poll_s", "poll_abstand_median_s", "nachlauf_ende_s",
                          "nachlauf_zensiert", "zweiter_52_abstand_s", "dt_voriger_52_s",
                          "voriger_52_im_rueckblick"], nan)

    # --- Fokus: uebergeben (Problem B) oder Regel in drei Stufen ---
    if fokus is not None:
        knoten, fokus_ns, quelle = fokus[0], int(fokus[1]), "kandidat"
    elif b > a:
        knoten, fokus_ns, quelle = f.k2c_knoten[a], int(f.k2c_t[a]), "datenframe"
    elif pb > pa:
        knoten, fokus_ns, quelle = f.poll_knoten[pa], int(f.poll_t[pa]), "data_request"
    else:
        return aus
    aus |= {"focus_source": quelle, "focus_defined": True, "fokus_ns": fokus_ns,
            "fokus_gleich_anker": fokus_ns == anker}

    # --- Datenframes des Knotens ---
    laengen = f.k2c_laenge[a:b][f.k2c_knoten[a:b] == knoten]
    zeiten = f.k2c_t[a:b][f.k2c_knoten[a:b] == knoten]
    ist_52 = np.isin(laengen, KANDIDAT_LAENGEN_B)
    aus |= {"n_k2c_52": int(ist_52.sum()), "n_k2c_51": int((laengen == 51).sum()),
            "n_k2c_43": int((laengen == 43).sum()),
            "n_k2c_sonst": int((~ist_52 & (laengen != 51) & (laengen != 43)).sum()),
            "zweiter_52_vorhanden": int(ist_52.sum() >= 2)}
    if fokus is not None:
        # kandidat-relativ: nur 52-B-Frames nach dem Kandidaten zaehlen als zweiter
        nach = zeiten[ist_52 & (zeiten > fokus_ns)]
        aus["zweiter_52_vorhanden"] = int(len(nach) >= 1)
        if len(nach):
            aus["zweiter_52_abstand_s"] = round((int(nach[0]) - fokus_ns) / 1e9, 6)
    elif ist_52.sum() >= 2:
        aus["zweiter_52_abstand_s"] = round((int(zeiten[ist_52][1]) - fokus_ns) / 1e9, 6)
    ca, cb = np.searchsorted(f.c2k_t, [start, ende])
    laengen = f.c2k_laenge[ca:cb][f.c2k_knoten[ca:cb] == knoten]
    aus |= {"n_c2k_43": int((laengen == 43).sum()), "n_c2k_48": int((laengen == 48).sum()),
            "n_c2k_sonst": int(((laengen != 43) & (laengen != 48)).sum())}

    # --- Data Requests des Knotens ---
    eigene = f.poll_knoten[pa:pb] == knoten
    polls = f.poll_t[pa:pb][eigene]
    aus |= {"n_polls": len(polls), "n_ack_pending": int(f.poll_pending[pa:pb][eigene].sum())}
    if len(polls) >= 2:
        aus["poll_abstand_median_s"] = round(float(np.median(np.diff(polls))) / 1e9, 6)
    danach = polls[polls > fokus_ns]
    if len(danach):
        aus["erster_poll_s"] = round((int(danach[0]) - fokus_ns) / 1e9, 6)
    # Nachlauf: Kette kurzer Abstaende ab dem Fokusereignis
    kette = np.concatenate(([fokus_ns], danach))
    kurz = np.diff(kette) < NACHLAUF_ABSTAND_NS
    n = int(np.argmin(kurz)) if not kurz.all() else len(kurz)   # Zahl der Glieder
    if n:
        letzter = int(kette[n])
        aus |= {"nachlauf_ende_s": round((letzter - fokus_ns) / 1e9, 6),
                "nachlauf_zensiert": int(ende - letzter < NACHLAUF_ABSTAND_NS)}
    else:
        aus["nachlauf_zensiert"] = 0

    # --- State/History: voriger 52-B-Frame des Fokus-Knotens ---
    t52 = f.t52.get(knoten, np.array([], dtype="int64"))
    i = int(np.searchsorted(t52, fokus_ns, side="left"))
    vollstaendig = fokus_ns - RUECKBLICK_NS >= valid_from
    aus["rueckblick_vollstaendig"] = vollstaendig
    if i > 0 and fokus_ns - int(t52[i - 1]) <= RUECKBLICK_NS:
        aus |= {"dt_voriger_52_s": round((fokus_ns - int(t52[i - 1])) / 1e9, 6),
                "voriger_52_im_rueckblick": 1}
    elif vollstaendig:
        aus["voriger_52_im_rueckblick"] = 0
    return aus


def ethmerkmale(cloud: tuple | None, lp: tuple | None, hat_lp: bool, start: int,
                ende: int, fokus_ns: int | None) -> dict:
    """Kandidaten auf eth0 im Fenster (a2) und am Fokusereignis (fusion)."""
    nan = float("nan")
    aus = {"a2_n_kandidaten": 0, "a2_kandidat_in_toleranz": 0, "a2_nutzlast_vom": nan,
           "a2_nutzlast_zum": nan,
           "fusion_a2_bei_fokus": nan if fokus_ns is None else 0,
           "fusion_a3_bei_fokus": nan if fokus_ns is None or not hat_lp else 0,
           "a3_nutzlast_bei_fokus": nan, "a3_sicht_vorhanden": hat_lp}
    anker = start + VOR_NS
    if cloud is not None:
        t, vom, zum = cloud
        a, b = np.searchsorted(t, [start, ende])
        aus["a2_n_kandidaten"] = int(b - a)
        a, b = np.searchsorted(t, [anker - TOLERANZ_NS, anker + TOLERANZ_NS + 1])
        if b > a:
            i = a + int(np.abs(t[a:b] - anker).argmin())
            aus |= {"a2_kandidat_in_toleranz": 1, "a2_nutzlast_vom": int(vom[i]),
                    "a2_nutzlast_zum": int(zum[i])}
        if fokus_ns is not None:
            a, b = np.searchsorted(t, [fokus_ns - TOLERANZ_NS, fokus_ns + TOLERANZ_NS + 1])
            aus["fusion_a2_bei_fokus"] = int(b > a)
    if lp is not None and hat_lp and fokus_ns is not None:
        t, vom = lp
        a, b = np.searchsorted(t, [fokus_ns - TOLERANZ_NS, fokus_ns + TOLERANZ_NS + 1])
        aus["fusion_a3_bei_fokus"] = int(b > a)
        if b > a:
            aus["a3_nutzlast_bei_fokus"] = int(vom[a + int(np.abs(t[a:b] - fokus_ns).argmin())])
    return aus


# =============================================================================
# DURCHLAUF
# =============================================================================

ACK_QC: list[dict] = []     # je Run, gefuellt von baue_matrix


def baue_matrix(kandidaten: tuple[dict, dict, set] | None = None) -> pd.DataFrame:
    """Die Matrix rechnen. kandidaten = (cloud, lp, mit_lp) wie von
    kandidaten_aus_tabellen; ohne Angabe die Kandidaten aus der Analyse. Mit
    Angabe rechnet die Trainingspipeline dieselbe Matrix mit dem Bezug einer
    Falte (Spalten mit requires_fold_fit)."""
    fenster = pd.DataFrame(lies_tabelle(WINDOWS_CSV))
    for spalte in ("start_ns", "end_ns", "anker_ns"):
        fenster[spalte] = fenster[spalte].astype("int64")
    cloud, lp, mit_lp = kandidaten if kandidaten is not None else lade_kandidaten()
    gueltig = {(r["condition"], r["run"]): int(r["valid_from_ns"])
               for r in lies_tabelle(WINDOWS_CSV.parents[2] / "prepared" / "run_index.csv")}

    zeilen = []
    for (cond, run), g in fenster.groupby(["condition", "run"], sort=False):
        funk = Funkverkehr(lade_kanal(PREPARED_ZIGBEE_DIR / cond / run
                                      / f"{cond}_{run}_ZIGBEE.csv"))
        ACK_QC.append({"condition": cond, "run": run} | funk.ack_qc)
        hat_lp = (cond, run) in mit_lp
        for w in g.itertuples(index=False):
            zeile = {spalte: getattr(w, spalte) for spalte in META}
            a1 = funkmerkmale(funk, w.start_ns, w.end_ns, w.anker_ns, gueltig[(cond, run)])
            fokus_ns = a1.pop("fokus_ns")
            if w.herkunft == "idle_raster":
                a1["fokus_gleich_anker"] = ""       # ein Rasterfenster hat keinen Frame-Anker
            zeilen.append(zeile | a1 | ethmerkmale(
                cloud.get((cond, run)), lp.get((cond, run)), hat_lp, w.start_ns, w.end_ns,
                fokus_ns))
    spalten = META + QC + [m for gruppe in MERKMALE.values() for m in gruppe]
    return pd.DataFrame(zeilen)[spalten]


def pruefe(m: pd.DataFrame, n_fenster: int) -> None:
    """Eigenschaften, die die Matrix haben MUSS. Verstoss = Abbruch."""
    fehler = []
    if len(m) != n_fenster or m["window_id"].duplicated().any():
        fehler.append("nicht genau eine Zeile je Fenster")
    for spalte in ZAEHLER:
        if m[spalte].isna().any() or (m[spalte] < 0).any() or (m[spalte] % 1 != 0).any():
            fehler.append(f"{spalte}: kein nichtnegativer ganzzahliger Zaehler")
    laenge_s = 5.0
    for spalte in ZEITEN:
        werte = m[spalte].dropna()
        if ((werte < 0) | (werte > laenge_s)).any():
            fehler.append(f"{spalte}: Zeit ausserhalb des Fensters")
    werte = m["dt_voriger_52_s"].dropna()
    if ((werte <= 0) | (werte > RUECKBLICK_NS / 1e9)).any():
        fehler.append("dt_voriger_52_s ausserhalb des Rueckblicks")
    ohne = m[m["focus_defined"] == False]                                   # noqa: E712
    a1 = (MERKMALE["a1_kern"] + MERKMALE["a1_nur_qc"] + MERKMALE["a1_ablation_abstand"]
          + MERKMALE["a1_history"])
    if ((ohne[[s for s in a1 if s in ZAEHLER]] != 0).any().any()
            or ohne[[s for s in a1 if s not in ZAEHLER]].notna().any().any()):
        fehler.append("Fenster ohne Fokus mit Funkmerkmal ungleich 0 bzw. NaN")
    verankert = m[m["herkunft"] != "idle_raster"]
    if (verankert["focus_source"] != "datenframe").any():
        fehler.append("frame-verankertes Fenster ohne Datenframe als Fokus")
    merkmale = {s for gruppe in MERKMALE.values() for s in gruppe}
    verboten = {"event_id", "anker_ns", "start_ns", "end_ns", "epoch_ns", "t_rel_s"}
    if merkmale & (set(META) | set(QC) | verboten):
        fehler.append("Merkmalsspalte ist zugleich Metadaten- oder verbotene Spalte")
    if any("addr" in s or "src16" in s or "dst16" in s for s in m.columns):
        fehler.append("Adressspalte in der Matrix")
    if fehler:
        raise ValueError("Merkmalsmatrix verletzt Invarianten:\n   " + "\n   ".join(fehler))


def main() -> None:
    def drucke(t: pd.DataFrame | pd.Series) -> None:
        print(t.to_string(na_rep="-").replace("\n", "\n   ").join(["   ", ""]))

    m = baue_matrix()
    pruefe(m, len(lies_tabelle(WINDOWS_CSV)))
    schreibe_csv(MATRIX_CSV, m.to_dict("records"))
    rolle = {s: "meta" for s in META} | {s: "qc" for s in QC}
    rolle |= {s: gruppe for gruppe, spalten in MERKMALE.items() for s in spalten}
    schreibe_csv(SPALTEN_CSV, [
        {"spalte": s, "gruppe": rolle[s],
         "im_modell_erlaubt": rolle[s] not in NICHT_IM_MODELL,
         "requires_fold_fit": rolle[s] in REQUIRES_FOLD_FIT,
         "verfuegbarkeit": VERFUEGBARKEIT.get(rolle[s], ""),
         "hinweis": HINWEIS.get(s, ""),
         "art": "zaehler" if s in ZAEHLER else "zeit_s" if s in ZEITEN + ["dt_voriger_52_s"]
         else "merkmal" if rolle[s] not in ("meta", "qc") else rolle[s]}
        for s in m.columns])
    alle = [s for gruppe in MERKMALE.values() for s in gruppe]
    print(f"Merkmalsmatrix: {len(m)} Fenster, {len(alle)} Merkmale in {len(MERKMALE)} Gruppen "
          f"{ {g: len(s) for g, s in MERKMALE.items()} }")
    print(f"   {MATRIX_CSV}")
    m["art"] = np.where(m["kind"] == "ereignis", m["klasse"], m["herkunft"])
    reihenfolge = ["window_open", "window_close", "motion", "shock", "hn_bericht_52b",
                   "hn_austausch", "idle_raster"]

    # --- 1. Fokus ---
    fokus = (m.groupby(["kind", "herkunft", "konfiguration", "focus_source"]).size()
             .rename("fenster").reset_index())
    schreibe_csv(FOKUS_CSV, fokus.to_dict("records"))
    print("\n1. Fokusquelle je Fensterart (QC, kein Merkmal)")
    drucke(pd.crosstab(m["art"], m["focus_source"]).reindex(reihenfolge))
    verankert = m[m["herkunft"] != "idle_raster"]
    print(f"   frame-verankerte Fenster, Fokusereignis = Ankerframe: "
          f"{int((verankert['fokus_gleich_anker'] == True).sum())} von {len(verankert)}")  # noqa: E712
    print(f"   Rasterfenster ohne Fokus je Konfiguration: "
          f"{m[(m['herkunft'] == 'idle_raster') & (m['focus_defined'] == False)].groupby('konfiguration').size().to_dict()}")  # noqa: E712,E501

    # --- 2. NaN ---
    nan = m.groupby("art")[alle].agg(lambda x: round(float(x.isna().mean()), 4)).T
    nan = nan[reihenfolge]
    schreibe_csv(NAN_CSV, nan.reset_index(names="merkmal").to_dict("records"))
    print("\n2. Anteil NaN je Merkmal und Fensterart (nur Merkmale, die NaN haben koennen)")
    drucke(nan[(nan > 0).any(axis=1)])

    # --- 3. Kennwerte ---
    teile = []
    for merkmal in alle:
        g = m.groupby("art")[merkmal]
        teile.append(pd.DataFrame({"merkmal": merkmal, "n": g.count(), "mittel": g.mean(),
                                   "median": g.median(), "min": g.min(), "max": g.max()})
                     .reset_index())
    schreibe_csv(UEBERSICHT_CSV, pd.concat(teile).round(4).to_dict("records"))
    print("\n3. Mittelwert je Merkmal und Fensterart (ohne NaN; beschreibend, kein Ergebnis)")
    drucke(m.groupby("art")[alle].mean().T[reihenfolge].round(3))

    # --- 4. Bestaetigungen ---
    schreibe_csv(ACK_CSV, ACK_QC)
    ack = pd.DataFrame(ACK_QC).drop(columns=["condition", "run"]).sum()
    print("\n4. Zuordnung der ACKs zu den Data Requests der Sensorknoten (alle Runs; "
          "gezaehlt wird der erste passende ACK)")
    drucke(ack.rename("anzahl").to_frame().T)

    print("\n5. Geprueft (Verstoss waere Abbruch): eine Zeile je Fenster; Zaehler ganzzahlig "
          "und nicht negativ; Zeiten im Fenster; ohne Fokus alle Funkzaehler 0 und alle "
          "Funkzeiten NaN; frame-verankerte Fenster haben einen Datenframe als Fokus; keine "
          "Adress-, Zeitstempel- oder Referenzspalte unter den Merkmalen")
    print(f"\n   {QC_FEATURES_DIR}")


if __name__ == "__main__":
    main()
