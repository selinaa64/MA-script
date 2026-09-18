#!/usr/bin/env python3
"""Stufe 5b: Online-Klassifikator - das Modell "live" anwenden.

Simuliert den passiven Angreifer am Opfersystem: liest Zigbee-Frames in
Zeitreihenfolge, erkennt Ereignisse allein an der 52-Byte-Rahmenlaenge
(kein Label, keine Entschluesselung), verankert das Fenster am erkannten
Frame, rechnet DIESELBEN Merkmale wie im Training (Import aus
features/zigbee_merkmale.py, harte Schema-Pruefung statt stillem Auffuellen)
und ruft das gespeicherte Modell. Ausgabe: eine Zeitleiste "Ereignis X um
Zeit T" plus ein JSON-Artefakt unter pipeline_output/evaluation/.

2-h-STATUSTAKT (K56, Audit P0-1): Der Kontaktknoten sendet alle ~7201,35 s
einen 52-B-Statusbericht ohne Ereignis. Die fruehere Filterung nahm die
Taktphase relativ zum DATEIANFANG an und erkannte dadurch in echten
Langzeitstroemen 0 von 18 Heartbeats. Jetzt wird die Phase aus dem Strom
selbst gelernt: ein Anker gilt als Statustakt, wenn ein frueherer Anker
ungefaehr n * 7201,35 s (n >= 1) zurueckliegt. Ehrliche Grenze: das ERSTE
Vorkommen im Strom ist so nicht erkennbar (eine Fehldetektion pro Strom,
danach keine mehr) - der Angreifer braucht also bis zu ~2 h Beobachtung,
bevor der Takt gefiltert ist.

Eingabe ist eine aufbereitete Zigbee-CSV aus prepared/ (fuer die
Reproduktion / den GEN-Holdout) ODER - fuer den echten Live-Betrieb - der
gleiche Frame-Strom direkt aus dem nRF-Sniffer; nur die Quelle in
`frames_lesen()` muss dafuer getauscht werden.

WICHTIG (Rahmen der Arbeit): nur am EIGENEN Testbed bzw. an einer
zurueckgehaltenen eigenen Aufnahme demonstrieren, nicht gegen fremde Systeme.

SEGMENTIERUNG (eingefroren 18.09.2026): Standard ist die kandidatenbasierte
Regel `finde_anker_kandidaten` - sie ist der End-to-End-validierte Stand
(Event-Precision 0,986 / Recall 0,995, siehe E2E_Angreifer_Evaluation.md).
Die alte 40-s-Regel bleibt als `--segmentierung baseline40` fuer Vergleiche
aufrufbar.

Aufruf:
  python models/online_klassifikator.py \
      pipeline_output/prepared/zigbee/<COND>/<run>/<COND>_<run>_ZIGBEE.csv \
      [dataset/.../labels.csv] [--segmentierung kandidaten|baseline40]

Mit labels.csv als zweitem Argument (nur am eigenen Testbed) werden die
Vorhersagen automatisch gegen die wahren Ereignisse ausgewertet.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import joblib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import MODELS_DIR, EVALUATION_DIR, ensure_dirs
from features.zigbee_merkmale import EVENT_FRAME_LEN, merkmalsvektor

PRE, POST = 5.0, 35.0   # Fenster [Anker-5 s, Anker+35 s]
NEW_EVENT_GAP = 40.0    # neuer Ereignis-Anker, wenn > 40 s seit letztem 52-B-Frame
STATUS_PERIOD = 7201.35  # 2-h-Statustakt von 0x748c (K56)
STATUS_TOL = 5.0

MODEL_FILE = MODELS_DIR / "event_classifier_A-ZB.joblib"

EVENT_ACTIONS = {"window_open", "window_close", "motion", "shock"}


def frames_lesen(quelle: str) -> list[dict]:
    """Frame-Strom in Zeitreihenfolge. Hier: prepared-CSV. Fuer echten
    Live-Betrieb diese Funktion durch den nRF-Sniffer-Strom ersetzen -
    jedes Frame braucht nur frame_time_epoch, frame_len, wpan_src16,
    wpan_frame_type, zbee_sec_counter."""
    with open(quelle, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    rows.sort(key=lambda r: float(r["frame_time_epoch"]))
    return rows


def labels_lesen(quelle: str) -> list[tuple[str, float]]:
    """Wahre Ereignisse aus einer labels.csv (nur echte Ereignis-Aktionen,
    keine capture_start/_end). Nur fuer den Auswertungsmodus am eigenen
    Testbed."""
    ev = []
    with open(quelle, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("action") in EVENT_ACTIONS:
                ev.append((r["action"], float(r["epoch"])))
    return sorted(ev, key=lambda x: x[1])


def finde_anker(frames: list[dict]) -> list[float]:
    """Baseline-Segmentierung: 52-B-Frame startet ein neues Fenster;
    Folgeframes < NEW_EVENT_GAP gehoeren zum laufenden Fenster."""
    anchors, last = [], -1e18
    for r in frames:
        if int(r["frame_len"]) != EVENT_FRAME_LEN:
            continue
        t = float(r["frame_time_epoch"])
        if t - last > NEW_EVENT_GAP:
            anchors.append(t)
        last = t
    return anchors


# --- Kandidatenbasierte Segmentierung ---------------------------------------
#
# Die Baseline verschmilzt dichte Zustandswechsel (E2E-Evaluation: Recall
# 0,675; Close bei Hold < 90 s und Shock-Folgen mit Gap <= ~70 s verlieren
# ihren Anker, weil die 30-s-Rueckstellung die 40-s-Kette verlaengert).
# Diese Regel behandelt jeden 52-B-Frame als Ereigniskandidaten und schlaegt
# ihn nur dann einem laufenden Kandidaten DESSELBEN Quellknotens zu, wenn er
# als Begleitframe oder als erwartete Rueckstellung erklaerbar ist. Alle
# Konstanten sind an den Entwicklungs-Runs gemessene Firmware-Eigenschaften
# (GEN-Holdout unbenutzt):
#
#   MERGE_KURZ_S   Begleitframes zum selben Zustandswechsel:
#                  induzierter Shock 1,25-3,25 s nach Kontaktwechsel,
#                  Motion-Paar 3,78-3,89 s. Schwelle 4,5 s liegt in der
#                  Luecke zwischen 3,89 s und dem kleinsten Hold (5 s).
#   RESTORE-Band   Rueckstellung des Erschuetterungssensors 30,0-33,5 s nach
#                  dem Shock-Onset; Band [28; 38,5] s, je Onset hoechstens
#                  EINMAL konsumierbar - ein weiterer Frame im Band ist ein
#                  neuer Kandidat (rettet Close bei Hold 40, ohne echte
#                  Folge-Shocks zu verschlucken).
#
# Onset-Buchhaltung je Knoten: der Kandidatenstart ist selbst Onset-Kandidat,
# bis ein Begleitframe eintrifft (Kontaktwechsel ist kein Onset, sein
# induzierter Shock schon; ein alleinstehender Shock hat keinen Begleiter).
#
# Prinzipbedingtes Restrisiko ohne Entschluesselung: ein echtes Ereignis
# desselben Knotens exakt 28-38,5 s nach einem Onset kann als Rueckstellung
# verschluckt werden.
#
# RETRANSMISSIONS (Live-Befund 18.09., freeze-angreifer-v2): Eine MAC-
# Retransmission traegt denselben Sicherheitszaehler wie das Original und
# folgt im ms-Abstand (K29, wie in build_prepared_packets dokumentiert).
# Trifft die Wiederholung ein bereits konsumiertes Rueckstellband, wurde sie
# frueher zum Geister-Kandidaten (beobachtet im Live-Betrieb: Rueckstellung
# doppelt gesendet -> falsches "window_open"). Deshalb wird vor der
# Segmentierung dedupliziert: identischer (Knoten, Zaehler) innerhalb von
# RETRANS_S ist eine Wiederholung, kein Ereignis. Der Zaehler steht
# unverschluesselt im Header - reine Metadaten.

MERGE_KURZ_S = 4.5
RESTORE_LO_S, RESTORE_HI_S = 28.0, 38.5
RETRANS_S = 5.0


def finde_anker_kandidaten(frames: list[dict]) -> list[float]:
    anchors: list[float] = []
    kandidat: dict[str, dict] = {}      # Knoten -> {"start": t}
    onsets: dict[str, list[float]] = {}  # Knoten -> offene Rueckstell-Onsets
    zuletzt: dict[tuple[str, str], float] = {}  # (Knoten, Zaehler) -> Zeit
    for r in frames:
        if int(r["frame_len"]) != EVENT_FRAME_LEN:
            continue
        t = float(r["frame_time_epoch"])
        n = r.get("wpan_src16", "") or ""
        # K29: identischer Sicherheitszaehler kurz hintereinander = MAC-
        # Retransmission desselben Frames -> fuer die Segmentierung ignorieren.
        ctr = str(r.get("zbee_sec_counter", "") or "")
        if ctr:
            schluessel = (n, ctr)
            if schluessel in zuletzt and t - zuletzt[schluessel] <= RETRANS_S:
                continue
            zuletzt[schluessel] = t
        # abgelaufene Onsets vergessen
        onsets[n] = [o for o in onsets.get(n, []) if t - o <= RESTORE_HI_S]

        c = kandidat.get(n)
        if c is not None and t - c["start"] <= MERGE_KURZ_S:
            # Begleitframe: er (nicht der Kandidatenstart) ist der Onset.
            if c["start"] in onsets[n]:
                onsets[n].remove(c["start"])
            onsets[n].append(t)
            continue
        treffer = next((o for o in onsets[n]
                        if RESTORE_LO_S <= t - o <= RESTORE_HI_S), None)
        if treffer is not None:
            # erwartete Rueckstellung - einmal konsumieren, kein Ereignis.
            onsets[n].remove(treffer)
            continue
        kandidat[n] = {"start": t}
        onsets[n].append(t)
        anchors.append(t)
    return anchors


def ist_status(t: float, fruehere_anker: list[float]) -> bool:
    """Statustakt-Erkennung mit GELERNTER Phase (Audit P0-1).

    t ist Statustakt, wenn ein frueherer Anker ungefaehr n * STATUS_PERIOD
    zurueckliegt (n >= 1). Das erste Vorkommen im Strom ist prinzipiell
    nicht erkennbar und wird bewusst als Fehldetektion in Kauf genommen.
    """
    for t0 in fruehere_anker:
        d = t - t0
        if d < STATUS_PERIOD - STATUS_TOL:
            continue
        n = round(d / STATUS_PERIOD)
        if n >= 1 and abs(d - n * STATUS_PERIOD) <= STATUS_TOL:
            return True
    return False


def auswerten(emitted, events):
    """Vergleicht die emittierten Anker (anchor_epoch, pred) gegen die
    wahren Ereignisse. Ein Anker 'erfasst' ein wahres Ereignis, wenn dessen
    Zeit in [Anker-PRE, Anker+POST] faellt (dasselbe Fenster wie bei der
    Merkmalsberechnung). Klassifikation gilt als korrekt, wenn die
    Vorhersage einem der erfassten wahren Typen entspricht (bei
    verschmolzenem open+close genuegt einer der beiden)."""
    covered = [False] * len(events)
    n_type_ok = n_false = 0
    print("\n--- Auswertung gegen Ground Truth (labels.csv) ---")
    print(f"  {'Anker (UTC)':14s} {'Vorhersage':14s} {'wahr im Fenster':22s} Bewertung")
    for a, pred in emitted:
        lo, hi = a - PRE, a + POST
        idx = [i for i, (k, e) in enumerate(events) if lo <= e <= hi]
        for i in idx:
            covered[i] = True
        truth = sorted({events[i][0] for i in idx})
        ts = datetime.fromtimestamp(a, timezone.utc).strftime("%H:%M:%S")
        if not idx:
            verd = "Fehldetektion"; n_false += 1; truth_s = "-"
        elif pred in truth:
            verd = "korrekt"; n_type_ok += 1; truth_s = "+".join(truth)
        else:
            verd = "falsch (Typ)"; truth_s = "+".join(truth)
        print(f"  {ts:14s} {pred:14s} {truth_s:22s} {verd}")

    n_cov = sum(covered)
    n_anchor = len(emitted)
    print("\n  Detektion")
    print(f"    Anker gesamt (emittiert):        {n_anchor}")
    print(f"    davon auf echtem Ereignis:       {n_anchor - n_false}")
    print(f"    Fehldetektionen (kein Ereignis): {n_false}")
    print("  Segmentierung")
    print(f"    wahre Ereignisse:                {len(events)}")
    print(f"    von einem Anker erfasst:         {n_cov}")
    print(f"    verpasst (verschmolzen o. Rand): {len(events) - n_cov}")
    print("  Klassifikation (der emittierten Anker)")
    if n_anchor:
        print(f"    typ-korrekt:                     {n_type_ok}/{n_anchor}"
              f" = {n_type_ok / n_anchor * 100:.0f}%")
    print("\n  Hinweis: verschmolzene open+close-Episoden erklaeren die "
          "Untererfassung\n  (Segmentierungsgrenze), nicht ein verpasstes "
          "Schliessen des Sensors.")
    return {"n_anker": n_anchor, "n_auf_ereignis": n_anchor - n_false,
            "n_fehldetektion": n_false, "n_wahre_ereignisse": len(events),
            "n_erfasst": n_cov, "n_typ_korrekt": n_type_ok}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("zigbee_csv")
    ap.add_argument("labels_csv", nargs="?", default=None)
    ap.add_argument("--segmentierung", default="kandidaten",
                    choices=["kandidaten", "baseline40"],
                    help="eingefrorener Standard: kandidaten")
    args = ap.parse_args()

    ensure_dirs()
    art = joblib.load(MODEL_FILE)
    model, cols = art["model"], art["columns"]

    quelle = args.zigbee_csv
    frames = frames_lesen(quelle)
    segmentierer = (finde_anker_kandidaten if args.segmentierung == "kandidaten"
                    else finde_anker)
    anchors = segmentierer(frames)

    print(f"Online-Klassifikator  Modell={MODEL_FILE.name}  Merkmale={len(cols)}  "
          f"Segmentierung={args.segmentierung}")
    print(f"Quelle: {quelle}")
    print(f"Frames: {len(frames)}   erkannte Ereignisanker (52 B): {len(anchors)}\n")
    print(f"  {'Zeit (UTC)':20s} {'erkanntes Ereignis':16s}")
    emitted, gefiltert = [], 0
    for i, a in enumerate(anchors):
        if ist_status(a, anchors[:i]):
            gefiltert += 1
            continue
        win = [r for r in frames if a - PRE <= float(r["frame_time_epoch"]) <= a + POST]
        # merkmalsvektor() wirft, wenn das Modellschema nicht exakt bedient
        # werden kann - kein stilles Auffuellen mit 0,0 mehr.
        x = np.array([merkmalsvektor(win, PRE + POST, cols)])
        pred = model.predict(x)[0]
        ts = datetime.fromtimestamp(a, timezone.utc).strftime("%H:%M:%S")
        print(f"  {ts:20s} {pred:16s}")
        emitted.append((a, pred))
    print(f"\n{len(emitted)} Ereignisse klassifiziert "
          f"({gefiltert} als 2-h-Statustakt gefiltert).")

    ergebnis = {
        "quelle": str(quelle),
        "modell": MODEL_FILE.name,
        "segmentierung": args.segmentierung,
        "n_frames": len(frames),
        "n_anker": len(anchors),
        "n_status_gefiltert": gefiltert,
        "n_klassifiziert": len(emitted),
        "vorhersagen": [{"epoch": a, "klasse": p} for a, p in emitted],
        "erzeugt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }

    if args.labels_csv:
        events = labels_lesen(args.labels_csv)
        ergebnis["auswertung"] = auswerten(emitted, events)

    name = Path(quelle).stem.replace("_ZIGBEE", "")
    ausgabe = EVALUATION_DIR / f"online_{name}.json"
    ausgabe.parent.mkdir(parents=True, exist_ok=True)
    with ausgabe.open("w", encoding="utf-8") as fh:
        json.dump(ergebnis, fh, indent=2, ensure_ascii=False)
    print(f"\nArtefakt -> {ausgabe}")


if __name__ == "__main__":
    main()
