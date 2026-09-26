#!/usr/bin/env python3
"""Invarianten-/Regressionstests der Pipeline (Audit Teil H).

Prueft die Sauberkeits-EIGENSCHAFTEN, auf denen die Ergebnisse der Arbeit
stehen - GEN-Holdout, verbotene Spalten, Fenstergrenzen, Zeitschnitt,
Schema-Paritaet zwischen Training und Online-Anwendung, Heartbeat-Filter.

Laeuft mit pytest ODER direkt:

    python tests/test_invarianten.py          (aus 02_BL_events/)

Die Tests lesen nur; sie schreiben und aendern nichts.
"""
from __future__ import annotations

import collections
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import DATASET_ROOT, FEATURES_DIR, PREPARED_DIR, MODELS_DIR
from features.zigbee_merkmale import feat_zigbee, A_ZB_SPALTEN, merkmalsvektor

NS = 10 ** 9
GT = PREPARED_DIR / "ground_truth"
WINDOWS_CSV = FEATURES_DIR / "_windows" / "windows.csv"
FEATURE_SETS = ["A-ZB", "A-ZB-strikt", "A-ETH", "A-BOTH", "B-ZB", "B-ALL"]
META = {"group", "condition", "run", "config", "start_ns", "end_ns", "anchor_ns",
        "event_class", "trial", "is_attack", "kind", "split"}
VERBOTEN_ANGREIFER = {"eth_p8444", "eth_rst"}
VERBOTEN_IMMER = {"trial", "label_action", "label_epoch_ns", "epoch_ns", "event_id"}


def rd(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def feature_set(name: str) -> tuple[list[dict], list[str]]:
    rows = rd(FEATURES_DIR / f"{name}_v01" / "features.csv")
    return rows, [c for c in rows[0] if c not in META]


# ---------------------------------------------------------------------------
# 1. Rohdaten und Stufe 0
# ---------------------------------------------------------------------------

def test_rohdaten_vollstaendig():
    pcaps = [p for p in DATASET_ROOT.rglob("*")
             if p.is_file() and p.suffix.lower() in {".pcap", ".pcapng"}]
    runs = {p.parent for p in pcaps}
    assert len(pcaps) == 2 * len(runs), "je Run genau ETH0 + ZIGBEE erwartet"
    meta = rd(Path(FEATURES_DIR).parent / "extracted" / "metadata" / "capture_meta.csv")
    assert len(meta) == len(pcaps), "capture_meta.csv deckt nicht alle Aufnahmen"


def test_capture_meta_eindeutig():
    meta = rd(Path(FEATURES_DIR).parent / "extracted" / "metadata" / "capture_meta.csv")
    dubletten = [k for k, n in collections.Counter(
        r["source_file"] for r in meta).items() if n > 1]
    assert not dubletten, f"doppelte Eintraege (Append-Bug?): {dubletten[:3]}"


# ---------------------------------------------------------------------------
# 2. Fensterliste
# ---------------------------------------------------------------------------

def test_fenster_im_gueltigkeitsbereich():
    run_index = {(r["condition"], r["run"]): r for r in rd(PREPARED_DIR / "run_index.csv")}
    for w in rd(WINDOWS_CSV):
        r = run_index[(w["condition"], w["run"])]
        assert int(w["start_ns"]) >= int(r["valid_from_ns"]), w
        assert int(w["end_ns"]) <= int(r["valid_to_ns"]), w


def test_negativfenster_disjunkt_und_ereignisfrei():
    win = rd(WINDOWS_CSV)
    neg = [w for w in win if w["kind"] == "negativ"]
    # untereinander disjunkt
    je_run = collections.defaultdict(list)
    for w in neg:
        je_run[(w["condition"], w["run"])].append((int(w["start_ns"]), int(w["end_ns"])))
    for lst in je_run.values():
        lst.sort()
        for (a1, b1), (a2, b2) in zip(lst, lst[1:]):
            assert a2 >= b1, "Negativfenster ueberlappen"
    # keine API-Sensormeldung im Fenster
    ev_je_run = collections.defaultdict(list)
    for e in rd(GT / "eval_events.csv"):
        ev_je_run[(e["condition"], e["run"])].append(int(e["event_epoch_ns"]))
    for w in neg:
        for t in ev_je_run.get((w["condition"], w["run"]), []):
            assert not (int(w["start_ns"]) <= t <= int(w["end_ns"])), \
                f"Negativfenster enthaelt Sensormeldung: {w['condition']}/{w['run']}"


def test_keine_negativen_aus_ac_eventruns():
    for w in rd(WINDOWS_CSV):
        if w["kind"] == "negativ" and w["condition"].startswith("E-"):
            assert w["config"] not in ("A", "C"), \
                f"Negativfenster aus A/C-Eventrun ohne API-Referenz: {w['condition']}"


# ---------------------------------------------------------------------------
# 3. Feature-Sets
# ---------------------------------------------------------------------------

def test_gen_nie_im_training():
    for name in FEATURE_SETS:
        rows, _ = feature_set(name)
        assert not any(r["condition"] == "E-W-B-GEN" for r in rows), \
            f"GEN-Holdout im Feature-Set {name}"
    import joblib
    art = joblib.load(MODELS_DIR / "event_classifier_A-ZB.joblib")
    assert "E-W-B-GEN" in art["trained_on"], "Modell-Metadatum ohne GEN-Ausschluss"


def test_verbotene_spalten():
    for name in FEATURE_SETS:
        _, cols = feature_set(name)
        schnitt = VERBOTEN_IMMER & set(cols)
        assert not schnitt, f"{name}: Ground-Truth-Spalten im Merkmalsraum: {schnitt}"
        if name.startswith("A-"):
            schnitt = VERBOTEN_ANGREIFER & set(cols)
            assert not schnitt, f"{name}: Betreiber-Spalten beim Angreifer: {schnitt}"


def test_split_zeitschnitt():
    rows, _ = feature_set("B-ZB")
    for cond in ("B-LONG", "B-LONG-A"):
        g = [r for r in rows if r["condition"] == cond and r["kind"] == "negativ"]
        train_ende = max(int(r["end_ns"]) for r in g if r["split"] == "train")
        holdout_start = min(int(r["start_ns"]) for r in g if r["split"] == "holdout_fp")
        assert holdout_start > train_ende, \
            f"{cond}: Fehlalarm-Messstrecke beginnt vor Trainingsende"


def test_azb_spalten_kanonisch():
    _, cols = feature_set("A-ZB")
    assert cols == A_ZB_SPALTEN, (
        "Spalten/Reihenfolge von A-ZB weichen von der kanonischen Liste "
        "in features/zigbee_merkmale.py ab")


# ---------------------------------------------------------------------------
# 4. Schema-Paritaet Offline <-> Online
# ---------------------------------------------------------------------------

def test_online_feature_schema():
    """DER zentrale Test: die Online-Merkmalsrechnung liefert exakt die Werte
    der Trainingsmatrix (window_features.csv), Spalte fuer Spalte."""
    import joblib
    art = joblib.load(MODELS_DIR / "event_classifier_A-ZB.joblib")
    assert art["columns"] == A_ZB_SPALTEN

    wf = rd(FEATURES_DIR / "_windows" / "window_features.csv")
    wf_index = {(r["condition"], r["run"], r["start_ns"]): r for r in wf}
    probe = [w for w in rd(WINDOWS_CSV) if w["kind"] == "positiv"][:20]
    cache: dict = {}
    for w in probe:
        key = (w["condition"], w["run"])
        if key not in cache:
            p = (PREPARED_DIR / "zigbee" / key[0] / key[1]
                 / f"{key[0]}_{key[1]}_ZIGBEE.csv")
            cache[key] = rd(p)
        s, e = int(w["start_ns"]) / NS, int(w["end_ns"]) / NS
        win = [r for r in cache[key] if s <= float(r["frame_time_epoch"]) <= e]
        vektor = merkmalsvektor(win, 40.0, A_ZB_SPALTEN)
        soll = wf_index[(w["condition"], w["run"], w["start_ns"])]
        for c, ist in zip(A_ZB_SPALTEN, vektor):
            assert abs(float(soll[c]) - ist) < 1e-9, \
                f"Schema-Drift in {c}: {soll[c]} != {ist}"


def test_merkmalsvektor_wirft_bei_fehlender_spalte():
    try:
        merkmalsvektor([], 40.0, ["gibt_es_nicht"])
    except KeyError:
        return
    raise AssertionError("fehlende Modellspalte wurde still mit 0.0 gefuellt")


# ---------------------------------------------------------------------------
# 5. Heartbeat-Filter (Audit P0-1)
# ---------------------------------------------------------------------------

def test_heartbeat_filter_beliebige_phase():
    """Synthetischer Strom: Heartbeats bei beliebiger Phase muessen ab dem
    zweiten Vorkommen erkannt werden; echte Ereignisse nicht."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "onl", Path(__file__).resolve().parents[1] / "models" / "online_klassifikator.py")
    onl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(onl)

    periode = onl.STATUS_PERIOD
    start = 1_000_000.0                      # beliebiger Stromanfang
    heartbeats = [start + 4321.0 + n * periode for n in range(4)]
    assert not onl.ist_status(heartbeats[0], []), "erstes Vorkommen ist nicht erkennbar"
    for i in range(1, 4):
        assert onl.ist_status(heartbeats[i], heartbeats[:i]), \
            f"Heartbeat {i} bei gelernter Phase nicht erkannt"
    ereignis = heartbeats[1] + 900.0         # deutlich neben dem Takt
    assert not onl.ist_status(ereignis, heartbeats[:2]), \
        "echtes Ereignis faelschlich als Statustakt gefiltert"


def test_kandidaten_segmentierung_zeitmuster():
    """Synthetische Frame-Muster der gemessenen Firmware-Zeitkonstanten:
    die kandidatenbasierte Segmentierung muss Open/Close ab Hold 5 s trennen,
    Begleitframes und Rueckstellungen verschlucken und Folge-Shocks mit
    Gap 60 s trennen."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "onl", Path(__file__).resolve().parents[1] / "models" / "online_klassifikator.py")
    onl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(onl)

    def fr(t, node="0x748c", laenge=52, ctr=""):
        return {"frame_time_epoch": str(t), "frame_len": str(laenge),
                "wpan_src16": node, "zbee_sec_counter": ctr}

    # Fenster Hold 5 s: open(0) + induziert(2) + close(5) + restore(32)
    frames = [fr(0), fr(2), fr(5), fr(32)]
    assert onl.finde_anker_kandidaten(frames) == [0.0, 5.0], \
        "Hold 5 s: erwartet Anker fuer open UND close"

    # K29-Dedup (Live-Befund 18.09.): Rueckstellung doppelt gesendet
    # (identischer Zaehler, 13 ms) - die Wiederholung darf KEIN neuer
    # Kandidat werden, obwohl das Rueckstellband schon konsumiert ist.
    frames = [fr(0, ctr="1"), fr(2.5, ctr="2"),
              fr(32.5, ctr="3"), fr(32.513, ctr="3")]
    assert onl.finde_anker_kandidaten(frames) == [0.0], \
        "Retransmission der Rueckstellung erzeugt Geister-Kandidaten"

    # Fenster Hold 40 s: open(0)+ind(2)+restore(32)+close(40)+ind(42)+restore(72)
    frames = [fr(0), fr(2), fr(32), fr(40), fr(42), fr(72)]
    assert onl.finde_anker_kandidaten(frames) == [0.0, 40.0], \
        "Hold 40 s: Rueckstellung darf close nicht verschlucken"

    # Drei Standalone-Shocks, Gap 60 s, je Rueckstellung nach 30 s
    frames = [fr(0), fr(30), fr(60), fr(90), fr(120), fr(150)]
    assert onl.finde_anker_kandidaten(frames) == [0.0, 60.0, 120.0], \
        "Shock-Folge Gap 60 s: jede Erschuetterung eigener Anker"

    # Bewegungspaar (3,8 s) auf dem anderen Knoten, unabhaengig vom Kontaktknoten
    frames = [fr(0, "0x7995"), fr(3.8, "0x7995"), fr(10, "0x748c"), fr(220, "0x7995")]
    assert onl.finde_anker_kandidaten(frames) == [0.0, 10.0, 220.0], \
        "Motion-Paar verschmilzt, Knoten sind unabhaengig"

    # Baseline zum Vergleich verschmilzt Hold 5 s zu EINEM Anker
    frames = [fr(0), fr(2), fr(5), fr(32)]
    assert onl.finde_anker(frames) == [0.0], "Baseline-Verhalten veraendert?"


def test_live_tracker_strom_gleich_batch():
    """Die inkrementelle Segmentierung des Live-Trackers muss dieselben
    Anker liefern wie die Batch-Funktion - auf synthetischen Mustern UND
    auf echten Aufnahmen."""
    import importlib.util
    basis = Path(__file__).resolve().parents[1]
    spec_o = importlib.util.spec_from_file_location(
        "onl", basis / "models" / "online_klassifikator.py")
    onl = importlib.util.module_from_spec(spec_o); spec_o.loader.exec_module(onl)
    spec_l = importlib.util.spec_from_file_location(
        "lt", basis / "models" / "live_tracker.py")
    lt = importlib.util.module_from_spec(spec_l); spec_l.loader.exec_module(lt)

    def strom_anker(frames):
        s = lt.KandidatenStrom()
        return [float(r["frame_time_epoch"]) for r in frames
                if int(r["frame_len"]) == 52
                and s.frame(float(r["frame_time_epoch"]),
                            r.get("wpan_src16") or "",
                            r.get("zbee_sec_counter") or "")]

    # synthetisch: die Muster aus test_kandidaten_segmentierung_zeitmuster
    def fr(t, node="0x748c", laenge=52, ctr=""):
        return {"frame_time_epoch": str(t), "frame_len": str(laenge),
                "wpan_src16": node, "zbee_sec_counter": ctr}
    for frames in ([fr(0), fr(2), fr(5), fr(32)],
                   [fr(0), fr(2), fr(32), fr(40), fr(42), fr(72)],
                   [fr(0), fr(30), fr(60), fr(90), fr(120), fr(150)],
                   [fr(0, "0x7995"), fr(3.8, "0x7995"), fr(10), fr(220, "0x7995")],
                   [fr(0, ctr="1"), fr(2.5, ctr="2"),
                    fr(32.5, ctr="3"), fr(32.513, ctr="3")]):
        assert strom_anker(frames) == onl.finde_anker_kandidaten(frames)

    # echte Aufnahmen (Entwicklungs-Runs)
    for cond, run in (("E-W-B", "run01"), ("E-S-B", "run01"), ("E-COMBI", "run01")):
        p = PREPARED_DIR / "zigbee" / cond / run / f"{cond}_{run}_ZIGBEE.csv"
        frames = sorted(rd(p), key=lambda r: float(r["frame_time_epoch"]))
        assert strom_anker(frames) == onl.finde_anker_kandidaten(frames), \
            f"Strom- und Batch-Segmentierung weichen ab: {cond}/{run}"


# ---------------------------------------------------------------------------
# Direktaufruf ohne pytest
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    fehler = 0
    for name, func in tests:
        try:
            func()
            print(f"  OK    {name}")
        except AssertionError as e:
            fehler += 1
            print(f"  FEHL  {name}: {e}")
        except Exception as e:
            fehler += 1
            print(f"  FEHL  {name}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - fehler}/{len(tests)} Tests bestanden")
    raise SystemExit(1 if fehler else 0)
