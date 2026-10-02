#!/usr/bin/env python3
"""Problem B, Live: Streaming-Kern des A1-Trackers.

Verarbeitet Zigbee-Frames EINEN NACH DEM ANDEREN, in zeitlicher Folge, und
gibt je Root-Kandidat eine Entscheidung aus. Es ist dieselbe Pipeline wie in
der Offline-Auswertung, nur paketweise:

    Frame -> 52-B-Kandidat -> R1 -> 4,5 s Kontext abwarten -> 13 Merkmale
          -> Modell -> B0-Meldung und parallel B1_trigger-Meldung -> Log

Nichts hier ist neu entschieden:
    Kandidat    wie build_candidates.py: Datenframe, 52 B, Sensorknoten an
                Koordinator, keine Funkwiederholung
    R1, B1      die Klassen aus regeln.py (dieselben wie offline)
    Merkmale    build_features.Funkverkehr und funkmerkmale mit dem
                Kandidaten als Fokus, auf den gepufferten Frames. Keine
                zweite Implementierung der Merkmale
    Modell      wird uebergeben (klassifiziere: 13 Werte -> Klasse); fuer den
                Live-Betrieb das Artefakt aus train_final.py
Keine Schwelle auf Wahrscheinlichkeiten, kein D8, kein A2/A3.

WAS DER TRACKER SELBST BESTIMMT (offline macht das die Aufbereitung)
    Funkwiederholung   ein Frame mit Security-Header, dessen Paar (Quelle,
                       Frame-Counter) in diesem Lauf schon gesehen wurde.
                       Der Counter steht unverschluesselt im Frame. Dieselbe
                       Regel wie in prepare/build_prepared_packets.py
    Knoten im Lauf     k1, k2 ... in der Reihenfolge, in der ein Knoten zum
                       ersten Mal einen nicht wiederholten Datenframe an den
                       Koordinator sendet. Die Kurzadresse bleibt intern

ZEIT UND PUFFER
    Ein Root-Kandidat bei t0 wird entschieden, sobald die Zeit
    t0 + NACH_NS + ACK_FRIST_NS ueberschritten ist: dann sind alle Frames des
    Kontexts da, und auch die Bestaetigung eines Data Requests kurz vor dem
    Kontextende. Die Zeit schreitet mit jedem Frame fort (frame) oder durch
    zeit() von aussen (Uhr des Live-Betriebs), damit eine Entscheidung nicht
    auf den naechsten Frame warten muss.
    Der Puffer haelt die Frames ab VOR_NS vor dem aeltesten offenen
    Kandidaten, sonst die letzten VOR_NS; aeltere werden verworfen.
    abschluss() entscheidet am Ende des Stroms die noch offenen Kandidaten
    mit dem, was da ist.

EINGABE je Frame: ein dict mit den Schluesseln von FRAME_FELDER, in der
Schreibweise der aufbereiteten Dateien (z. B. wpan_frame_type '0x0001').
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from typing import Callable

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "NEW_analysis_captures"))
from analyse_kern import ACK_FRIST_NS, KANDIDAT_LAENGEN_B, KOORDINATOR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
from build_features import KEIN_SENSOR, Funkverkehr, funkmerkmale
from build_windows import NACH_NS, VOR_NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from regeln import B1Knoten, R1Knoten

# Was der Tracker von einem Frame braucht. Alle Felder stehen unverschluesselt
# im Frame; der Netzwerkschluessel wird nicht benoetigt.
FRAME_FELDER = ["epoch_ns", "frame_len", "wpan_frame_type", "wpan_cmd", "wpan_seq_no",
                "wpan_pending", "wpan_src16", "wpan_dst16", "zbee_sec_counter"]
ENTSCHEIDUNG_NACH_NS = NACH_NS + ACK_FRIST_NS


class LiveTracker:
    def __init__(self, klassifiziere: Callable[[list[float]], str], merkmale: list[str],
                 ausgabe: Callable[[dict], None] | None = None) -> None:
        self.klassifiziere = klassifiziere
        self.merkmale = merkmale
        self.ausgabe = ausgabe
        self.puffer: deque[dict] = deque()
        self.gesehen: set[tuple[str, str]] = set()
        self.knoten: dict[str, str] = {}                 # Kurzadresse -> k1, k2 ... (intern)
        self.r1: dict[str, R1Knoten] = {}
        self.b1: dict[str, B1Knoten] = {}
        self.offen: deque[dict] = deque()                # Root-Kandidaten ohne Entscheidung
        self.kandidaten: list[dict] = []                 # alle Kandidaten mit R1-Rolle
        self.entscheidungen: list[dict] = []
        self.jetzt_ns = 0

    # ------------------------------------------------------------------ Eingang
    def frame(self, f: dict) -> None:
        """Einen Frame verarbeiten. Frames muessen zeitlich geordnet kommen."""
        t = int(f["epoch_ns"])
        if t < self.jetzt_ns and self.puffer and t < self.puffer[-1]["epoch_ns"]:
            raise ValueError("Frames nicht in zeitlicher Folge")
        self.zeit(t)

        zeile = {s: f.get(s, "") for s in FRAME_FELDER}
        zeile["epoch_ns"], zeile["frame_len"] = t, int(f["frame_len"])
        counter = zeile["zbee_sec_counter"]
        if counter:
            schluessel = (zeile["wpan_src16"], counter)
            zeile["is_retransmission"] = "True" if schluessel in self.gesehen else "False"
            self.gesehen.add(schluessel)
        else:
            zeile["is_retransmission"] = ""
        self.puffer.append(zeile)

        vom_sensor = (zeile["wpan_frame_type"] == "0x0001"
                      and zeile["wpan_dst16"] == KOORDINATOR
                      and zeile["wpan_src16"] not in KEIN_SENSOR
                      and zeile["is_retransmission"] != "True")
        if not vom_sensor:
            return
        adresse = zeile["wpan_src16"]
        if adresse not in self.knoten:
            self.knoten[adresse] = f"k{len(self.knoten) + 1}"
        if zeile["frame_len"] not in KANDIDAT_LAENGEN_B:
            return

        # --- Kandidat: R1 ---
        k = self.knoten[adresse]
        rolle = self.r1.setdefault(k, R1Knoten(NACH_NS)).rolle(t)
        kandidat = {"kandidat_ns": t, "knoten_im_run": k, "r1_rolle": rolle, "_adresse": adresse}
        self.kandidaten.append(kandidat)
        if rolle == "root":
            self.offen.append(kandidat)

    def zeit(self, jetzt_ns: int) -> None:
        """Die Zeit ist bis jetzt_ns fortgeschritten: faellige Root-Kandidaten
        entscheiden, alte Frames verwerfen."""
        self.jetzt_ns = max(self.jetzt_ns, int(jetzt_ns))
        while self.offen and self.jetzt_ns > self.offen[0]["kandidat_ns"] + ENTSCHEIDUNG_NACH_NS:
            self._entscheide(self.offen.popleft(), vollstaendig=True)
        grenze = (self.offen[0]["kandidat_ns"] if self.offen else self.jetzt_ns) - VOR_NS
        while self.puffer and self.puffer[0]["epoch_ns"] < grenze - ACK_FRIST_NS:
            self.puffer.popleft()

    def abschluss(self) -> None:
        """Ende des Stroms: offene Root-Kandidaten mit dem Vorhandenen entscheiden."""
        while self.offen:
            self._entscheide(self.offen.popleft(), vollstaendig=False)

    # --------------------------------------------------------------- Entscheidung
    def _entscheide(self, kandidat: dict, vollstaendig: bool) -> None:
        t0, k = kandidat["kandidat_ns"], kandidat["knoten_im_run"]
        funk = Funkverkehr(pd.DataFrame(list(self.puffer)))
        m = funkmerkmale(funk, t0 - VOR_NS, t0 + NACH_NS, t0, 0,
                         fokus=(kandidat["_adresse"], t0))
        werte = [m[s] for s in self.merkmale]
        vorhersage = self.klassifiziere(werte)
        zweiter = int(m["zweiter_52_vorhanden"])
        b1 = self.b1.setdefault(k, B1Knoten("trigger")).schritt(t0, vorhersage, zweiter)
        entscheidung = {
            "timestamp_candidate": t0, "knoten_im_run": k,
            "raw_prediction": vorhersage,
            "B0_output": vorhersage if vorhersage != "idle" else "",
            "B1_output": (vorhersage if vorhersage != "idle" and not b1["unterdrueckt"]
                          else ""),
            "B1_unterdrueckt": b1["unterdrueckt"],
            "shock_active_davor": b1["shock_active_davor"],
            "state_trigger_ns": b1["bezug_ns"] if b1["bezug_ns"] is not None else "",
            "zweiter_52_vorhanden": zweiter,
            "candidate_to_prediction_latency_s": round((self.jetzt_ns - t0) / 1e9, 3),
            "kontext_vollstaendig": vollstaendig,
        } | dict(zip(self.merkmale, werte))
        self.entscheidungen.append(entscheidung)
        if self.ausgabe is not None:
            self.ausgabe(entscheidung)
