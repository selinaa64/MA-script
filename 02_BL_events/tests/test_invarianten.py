#!/usr/bin/env python3
"""Invarianten-/Regressionstests der Pipeline (Neustart ab Stufe 3).

Die Tests der alten Pipeline (Merkmale v01, Modelle, Live-Tracker) liegen in
archiv_test_invarianten_v01.py - bewusst ohne test_-Praefix, damit pytest
sie nicht mehr einsammelt: sie importieren aus den archivierten Ordnern
_features/ und _models/.

Geprueft werden hier die Eigenschaften, auf denen alles Weitere steht:
Rohdaten, schluessellose Stufe 1, Ground Truth mit beiden Quellen,
Sperrintervalle. Tests fuer Fenster und Feature-Sets laufen, sobald die neue
Stufe 3 sie erzeugt hat; bis dahin werden sie uebersprungen, nicht bestanden.

Laeuft mit pytest ODER direkt:

    python tests/test_invarianten.py          (aus 02_BL_events/)

Die Tests lesen nur; sie schreiben und aendern nichts.
"""
from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from utils.configs import (CAPTURE_META_CSV, DATASET_ROOT, E7_BEDINGUNGEN, EXTRACTED_ETH_DIR, FF2_BEDINGUNGEN,
                           EXTRACTED_ZIGBEE_DIR, FEATURES_DIR, PREPARED_DIR,
                           PREPARED_ZIGBEE_DIR)

NS = 10 ** 9
GT = PREPARED_DIR / "ground_truth"
HOLDOUT = {"E-W-B-GEN"}

# Wo die neue Stufe 3 ihre Fensterliste ablegt. Bei einer anderen Ablage
# hier anpassen.
WINDOWS_CSV = FEATURES_DIR / "_windows" / "windows.csv"

# Spalten, die nie Merkmal sein duerfen: Ground Truth und die einzige
# Stufe-1-Spalte, die nur mit Netzwerkschluessel befuellt waere.
VERBOTEN_IMMER = {"trial", "label_action", "label_epoch_ns", "epoch_ns", "event_id",
                  "reference_source", "zbee_nwk_cmd_id"}
VERBOTEN_ANGREIFER = {"eth_p8444", "eth_rst"}


class Uebersprungen(Exception):
    pass


def ueberspringen(grund: str) -> None:
    if "pytest" in sys.modules:
        import pytest
        pytest.skip(grund)
    raise Uebersprungen(grund)


def rd(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def truthy(v: str) -> bool:
    return str(v).strip().lower() == "true"


def gueltig() -> dict[tuple[str, str], tuple[int, int]]:
    return {(r["condition"], r["run"]): (int(r["valid_from_ns"]), int(r["valid_to_ns"]))
            for r in rd(PREPARED_DIR / "run_index.csv") if truthy(r["usable"])}


# ---------------------------------------------------------------------------
# 1. Rohdaten und Stufe 0
# ---------------------------------------------------------------------------

def test_rohdaten_vollstaendig():
    pcaps = [p for p in DATASET_ROOT.rglob("*")
             if p.is_file() and p.suffix.lower() in {".pcap", ".pcapng"}]
    runs = {p.parent for p in pcaps}
    assert len(pcaps) == 2 * len(runs), "je Run genau ETH0 + ZIGBEE erwartet"
    assert len(rd(CAPTURE_META_CSV)) == len(pcaps), "capture_meta.csv deckt nicht alle Aufnahmen"


def test_capture_meta_eindeutig():
    dubletten = [k for k, n in collections.Counter(
        r["source_file"] for r in rd(CAPTURE_META_CSV)).items() if n > 1]
    assert not dubletten, f"doppelte Eintraege (Append-Bug?): {dubletten[:3]}"


# ---------------------------------------------------------------------------
# 2. Stufe 1 und 2 enthalten nur, was ein passiver Angreifer sieht
# ---------------------------------------------------------------------------

def test_extraktion_ohne_schluessel():
    from extract_fields.extract_packets import TSHARK_PROFILE
    assert TSHARK_PROFILE == "angreifer", "Stufe 1 muss ohne Zigbee-Schluessel laufen"
    for basis in (EXTRACTED_ZIGBEE_DIR, PREPARED_ZIGBEE_DIR):
        for p in basis.glob("*/*/*_ZIGBEE.csv"):
            befuellt = sum(1 for r in rd(p) if r["zbee_nwk_cmd_id"])
            assert befuellt == 0, (f"{p.name}: zbee_nwk_cmd_id befuellt - Extraktion "
                                   "lief mit Schluessel")


def test_extraktion_einheitlich():
    """Alle Paket-CSVs stammen aus denselben Einstellungen: jede hat einen
    Manifest-Eintrag mit dem aktuellen Profil, den aktuellen Optionen und der
    aktuellen Feldliste, und alle wurden mit derselben tshark-Version erzeugt.
    Faengt den gemischten Stand ab, der bis 28.09. vorlag (eth0 ohne, Zigbee
    mit Profil "angreifer")."""
    from extract_fields.extract_packets import build_args, load_manifest
    from utils.fields import ETH0_FIELDS, ZIGBEE_FIELDS

    manifest = load_manifest()
    versionen = set()
    for kanal, basis, felder in (("ETH0", EXTRACTED_ETH_DIR, ETH0_FIELDS),
                                 ("ZIGBEE", EXTRACTED_ZIGBEE_DIR, ZIGBEE_FIELDS)):
        erwartet = " " + " ".join(build_args(felder, kanal))
        for p in basis.glob(f"*/*/*_{kanal}.csv"):
            eintrag = manifest.get((p.parent.parent.name, p.parent.name, kanal))
            assert eintrag, f"{p.name}: kein Eintrag in extraction_manifest.csv"
            assert eintrag["tshark_cmd"].endswith(erwartet), (
                f"{p.name}: mit anderem Profil, anderen Optionen oder anderer "
                "Feldliste extrahiert")
            versionen.add(eintrag["tshark_version"])
    assert len(versionen) <= 1, f"gemischte tshark-Versionen: {sorted(versionen)}"


# ---------------------------------------------------------------------------
# 3. Ground Truth
# ---------------------------------------------------------------------------

def test_zigbee_gt_vollstaendig_entschluesselt():
    zb = {(r["condition"], r["run"]): r for r in rd(GT / "zigbee_run_gt.csv")}
    fehlend = set(gueltig()) - set(zb)
    assert not fehlend, f"Runs ohne Zigbee-Ground-Truth: {sorted(fehlend)}"
    for key, r in zb.items():
        assert r["n_aps_entschluesselt"] == r["n_frames_gesichert"], \
            f"{key}: nicht alle gesicherten Frames entschluesselt"


def test_zigbee_gt_ohne_nutzdaten():
    """Die Ausgabe traegt nur Semantik - keinen Schluessel, keinen Nutzinhalt."""
    erlaubt = {"group", "condition", "run", "service", "kind", "device_role",
               "state_value", "frame_epoch_ns", "frame_utc", "frame_number",
               "sec_counter", "zone_status", "zcl_frame", "zeit_unsicher",
               "startannahme", "time_source", "in_valid_window",
               "margin_start_s", "margin_end_s"}
    with (GT / "zigbee_events.csv").open(encoding="utf-8") as fh:
        spalten = set(next(csv.reader(fh)))
    assert spalten <= erlaubt, f"unerwartete Spalten: {spalten - erlaubt}"


def test_baselines_ereignisfrei():
    n = [z for z in rd(GT / "zigbee_events.csv") if z["condition"].startswith("B-")]
    assert not n, f"Sensormeldung in einer Baseline: {n[:3]}"


def test_eval_reference_eine_quelle_je_run():
    mit_api = {(r["condition"], r["run"]) for r in rd(GT / "run_gt.csv")
               if truthy(r["has_longpoll_gt"])}
    quellen = collections.defaultdict(set)
    for e in rd(GT / "eval_events.csv"):
        quellen[(e["condition"], e["run"])].add(e["reference_source"])
    for key, q in quellen.items():
        # FF2-Bestaetigungslaeufe (E7, E1, EU): Zigbee-Referenz trotz Long-Poll (build_eval_reference.ZIGBEE_REFERENZ)
        soll = {"api"} if key in mit_api and key[0] not in FF2_BEDINGUNGEN else {"zigbee"}
        assert q == soll, f"{key}: Quelle {q}, erwartet {soll}"


def test_kein_run_mit_ereignissen_ohne_referenz():
    mit_zigbee = {(r["condition"], r["run"]) for r in rd(GT / "zigbee_run_gt.csv")
                  if truthy(r["has_zigbee_gt"])}
    for r in rd(GT / "run_gt.csv"):
        key = (r["condition"], r["run"])
        if int(r["n_sensor_events"]) > 0:
            assert truthy(r["has_longpoll_gt"]) or key in mit_zigbee, \
                f"{key}: Ereignisse ohne jede Referenz"


def test_counter_luecken_gesperrt():
    sperre = collections.defaultdict(list)
    for b in rd(GT / "busy_intervals.csv"):
        if b["reason"] == "sniffer_loss":
            sperre[(b["condition"], b["run"])].append((int(b["from_ns"]), int(b["to_ns"])))
    fenster = gueltig()
    for g in rd(GT / "zigbee_counter_gaps.csv"):
        key = (g["condition"], g["run"])
        if key not in fenster:
            continue
        von = max(int(g["t_vorher_ns"]), fenster[key][0])
        bis = min(int(g["t_nachher_ns"]), fenster[key][1])
        if bis < von:
            continue
        assert any(a <= von and bis <= b for a, b in sperre.get(key, [])), \
            f"Counter-Luecke ohne sniffer_loss-Sperre: {key} {g['device_role']}"


# ---------------------------------------------------------------------------
# 4. Fensterliste (sobald die neue Stufe 3 sie erzeugt hat)
# ---------------------------------------------------------------------------

def fensterliste() -> list[dict]:
    if not WINDOWS_CSV.exists():
        ueberspringen(f"{WINDOWS_CSV} fehlt - neue Stufe 3 noch nicht gelaufen")
    return rd(WINDOWS_CSV)


def test_fenster_im_gueltigkeitsbereich():
    fenster = gueltig()
    for w in fensterliste():
        von, bis = fenster[(w["condition"], w["run"])]
        assert von <= int(w["start_ns"]) and int(w["end_ns"]) <= bis, w


def test_negativfenster_disjunkt():
    je_run = collections.defaultdict(list)
    for w in fensterliste():
        if w["kind"] == "negativ":
            je_run[(w["condition"], w["run"])].append((int(w["start_ns"]), int(w["end_ns"])))
    for lst in je_run.values():
        lst.sort()
        for (_, b1), (a2, _) in zip(lst, lst[1:]):
            assert a2 >= b1, "Negativfenster ueberlappen"


def test_keine_negativfenster_in_runs_ohne_referenz():
    """Ersetzt test_keine_negativen_aus_ac_eventruns: seit der Zigbee-Referenz
    duerfen A/C-Ereignisruns Negativfenster liefern - aber kein Run, der
    Ereignisse ohne jede Referenz hat."""
    mit_zigbee = {(r["condition"], r["run"]) for r in rd(GT / "zigbee_run_gt.csv")
                  if truthy(r["has_zigbee_gt"])}
    ohne = {(r["condition"], r["run"]) for r in rd(GT / "run_gt.csv")
            if int(r["n_sensor_events"]) > 0 and not truthy(r["has_longpoll_gt"])
            and (r["condition"], r["run"]) not in mit_zigbee}
    for w in fensterliste():
        assert not (w["kind"] == "negativ" and (w["condition"], w["run"]) in ohne), \
            f"Negativfenster aus Run ohne Referenz: {w['condition']}/{w['run']}"


def test_negativfenster_ohne_meldung_und_ohne_luecke():
    """Gegen BEIDE Quellen in allen Runs und gegen jede Counter-Luecke."""
    meldungen = collections.defaultdict(list)
    for a in rd(GT / "api_events.csv"):
        if a["kind"] == "sensor_report":
            meldungen[(a["condition"], a["run"])].append(int(a["received_epoch_ns"]))
    for z in rd(GT / "zigbee_events.csv"):
        meldungen[(z["condition"], z["run"])].append(int(z["frame_epoch_ns"]))
    luecken = collections.defaultdict(list)
    for g in rd(GT / "zigbee_counter_gaps.csv"):
        luecken[(g["condition"], g["run"])].append((int(g["t_vorher_ns"]), int(g["t_nachher_ns"])))
    for w in fensterliste():
        if w["kind"] != "negativ":
            continue
        key, s, e = (w["condition"], w["run"]), int(w["start_ns"]), int(w["end_ns"])
        assert not any(s <= t <= e for t in meldungen.get(key, [])), \
            f"Negativfenster enthaelt eine Meldung: {key}"
        assert not any(a <= e and s <= b for a, b in luecken.get(key, [])), \
            f"Negativfenster ueberlappt eine Counter-Luecke: {key}"


# ---------------------------------------------------------------------------
# 5. Feature-Sets (sobald die neue Stufe 3 sie erzeugt hat)
# ---------------------------------------------------------------------------

def feature_sets() -> list[tuple[str, list[dict]]]:
    pfade = sorted(p for p in FEATURES_DIR.glob("*/features.csv")
                   if not p.parent.name.startswith("_"))
    if not pfade:
        ueberspringen(f"keine Feature-Sets unter {FEATURES_DIR}")
    return [(p.parent.name, rd(p)) for p in pfade]


def test_verbotene_spalten():
    for name, rows in feature_sets():
        spalten = set(rows[0]) if rows else set()
        assert not (VERBOTEN_IMMER & spalten), \
            f"{name}: verbotene Spalten {VERBOTEN_IMMER & spalten}"
        if name.startswith("A-"):
            assert not (VERBOTEN_ANGREIFER & spalten), \
                f"{name}: Betreiber-Spalten beim Angreifer {VERBOTEN_ANGREIFER & spalten}"


def test_gen_nie_in_feature_sets():
    for name, rows in feature_sets():
        assert not any(r.get("condition") in HOLDOUT for r in rows), \
            f"GEN-Holdout im Feature-Set {name}"


# ---------------------------------------------------------------------------
# 6. Problem B: Kandidatenstrom (sobald problem_b/build_candidates.py lief)
# ---------------------------------------------------------------------------

KANDIDATEN_ROH = FEATURES_DIR.parent / "problem_b" / "kandidaten_roh.csv"
KANDIDATEN_GT = FEATURES_DIR.parent / "problem_b" / "kandidaten_gt.csv"
NICHT_IM_ENTWICKLUNGSSATZ = {"E-W-B-GEN", "E-COMBI"}


def kandidaten() -> list[dict]:
    if not KANDIDATEN_ROH.exists():
        ueberspringen(f"{KANDIDATEN_ROH} fehlt - Problem B noch nicht gelaufen")
    return rd(KANDIDATEN_ROH)


def test_kandidaten_ohne_holdout_und_stresstest():
    assert not any(k["condition"] in NICHT_IM_ENTWICKLUNGSSATZ for k in kandidaten()), \
        "GEN oder COMBI im Kandidatenstrom"


def test_kandidatenstrom_ohne_referenz_und_adressen():
    """Der Roh-Strom entsteht ohne Referenz: keine Spalte darf daraus stammen,
    und keine darf einen Adresswert tragen."""
    spalten = set(kandidaten()[0])
    verboten = {s for s in spalten
                if s.startswith("gt_") or any(x in s for x in (
                    "src16", "dst16", "addr", "eui", "label", "event", "klasse", "trial"))}
    assert not (verboten | (VERBOTEN_IMMER - {"epoch_ns"}) & spalten), verboten


def test_kandidaten_im_gueltigkeitsbereich_und_sortiert():
    fenster = gueltig()
    letzter = {}
    for k in kandidaten():
        key, t = (k["condition"], k["run"]), int(k["kandidat_ns"])
        von, bis = fenster[key]
        assert von <= t <= bis, k["kandidat_id"]
        assert letzter.get(key, 0) <= t, f"Strom nicht zeitlich sortiert: {key}"
        letzter[key] = t


def test_bewertung_aendert_den_kandidatenstrom_nicht():
    """kandidaten_gt.csv enthaelt genau die Kandidaten des Roh-Stroms, in
    derselben Reihenfolge und mit denselben Werten; neu sind nur Spalten."""
    roh = kandidaten()
    if not KANDIDATEN_GT.exists():
        ueberspringen(f"{KANDIDATEN_GT} fehlt")
    bewertet = rd(KANDIDATEN_GT)
    assert len(roh) == len(bewertet)
    for a, b in zip(roh, bewertet):
        assert all(b[s] == a[s] for s in ("kandidat_id", "kandidat_ns", "start_ns", "end_ns",
                                          "knoten_im_run")), a["kandidat_id"]


PROBLEM_B = FEATURES_DIR.parent / "problem_b"


def problem_b(datei: str) -> list[dict]:
    pfad = PROBLEM_B / datei
    if not pfad.exists():
        ueberspringen(f"{pfad} fehlt - Problem-B-Stufe noch nicht gelaufen")
    return rd(pfad)


def test_r1_unterdrueckt_kein_zielereignis():
    for k in problem_b("kandidaten_gt.csv"):
        assert not (k["r1_rolle"] == "immediate_followup" and k["gt_typ"].startswith("ziel")), \
            k["kandidat_id"]


def test_jeder_root_genau_einmal_out_of_fold():
    roots = collections.defaultdict(set)
    for k in kandidaten():
        if k["r1_rolle"] == "root":
            roots[k["konfiguration"]].add(k["kandidat_id"])
    gesehen = collections.Counter()
    for v in problem_b("klassifikation/vorhersagen.csv"):
        gesehen[(v["schema"], v["modell"], v["kandidat_id"])] += 1
    assert set(gesehen.values()) == {1}, "Root-Kandidat mehrfach vorhergesagt"
    je = collections.defaultdict(set)
    for schema, modell, kid in gesehen:
        je[(schema, modell)].add(kid)
    for (schema, modell), ids in je.items():
        soll = set().union(*roots.values()) if schema == "pooled" else roots[schema]
        assert ids == soll, f"{schema} {modell}: nicht genau die Root-Kandidaten"


def test_ziel_unsicher_in_keiner_hauptmetrik():
    """Die zusammengefassten Tabellen zaehlen nur Ziele mit sicherem Anker
    (gepoolt 197), und ziel_unsicher ist keine Nicht-Ziel-Gruppe."""
    sicher = sum(1 for k in problem_b("kandidaten_gt.csv")
                 if k["r1_rolle"] == "root" and k["gt_typ"].startswith("ziel:"))
    for datei, spalte in (("klassifikation/ziele_klasse.csv", "zielkandidaten"),
                          ("dedup/klassen.csv", "zielereignisse")):
        summen = collections.Counter()
        for z in problem_b(datei):
            if z["schema"] == "pooled":
                summen[(z["modell"], z.get("variante", ""))] += int(z[spalte])
        assert set(summen.values()) == {sicher}, (datei, dict(summen), sicher)
    assert not any(z["herkunft"] == "ziel_unsicher"
                   for z in problem_b("klassifikation/nichtziele.csv"))


def test_b1_nur_beobachtbare_groessen():
    """B1 nimmt genau vier Spalten an (Zeit, Knoten im Run, Vorhersage,
    zweiter_52_vorhanden) und liefert damit die gespeicherte Unterdrueckung."""
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import dedup_eval
    assert dedup_eval.B1_EINGABEN == ["kandidat_ns", "knoten_im_run", "vorhersage",
                                      "zweiter_52_vorhanden"]
    m = pd.read_csv(PROBLEM_B / "dedup" / "meldungen.csv")
    assert set(m["variante"]) == {"B0", "B1_trigger", "B1_previous_root"}
    for variante, bezug in dedup_eval.B1_VARIANTEN.items():
        t = m[(m["variante"] == variante) & (m["schema"] == "pooled") & (m["modell"] == "lr")]
        for _, g in t.groupby(["condition", "run"]):
            neu = dedup_eval.b1_zustand(g[dedup_eval.B1_EINGABEN], bezug)
            assert (neu["unterdrueckt"].to_numpy() == g["unterdrueckt"].to_numpy()).all()
    m = m[(m["variante"] == "B1_trigger") & (m["schema"] == "pooled") & (m["modell"] == "lr")]
    try:
        dedup_eval.b1_zustand(m[dedup_eval.B1_EINGABEN + ["gt_typ"]])
    except ValueError:
        pass
    else:
        raise AssertionError("B1 nimmt eine Referenzspalte an")


def test_problem_b_ohne_holdout_und_stresstest():
    for datei in ("kandidaten_gt.csv", "klassifikation/vorhersagen.csv", "dedup/meldungen.csv"):
        assert not any(z["condition"] in NICHT_IM_ENTWICKLUNGSSATZ for z in problem_b(datei)), \
            f"GEN oder COMBI in {datei}"


def test_b1_zeitfenster_eingefroren():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import regeln
    assert (regeln.RESTORE_VON_NS, regeln.RESTORE_BIS_NS) == (29_900_000_000, 33_600_000_000)
    assert regeln.B1_VARIANTEN["B1_trigger"] == "trigger"


def test_live_modell_passt_zum_manifest():
    import hashlib
    import json
    ordner = PROBLEM_B / "live_modell"
    if not (ordner / "manifest.json").exists():
        ueberspringen("Live-Modell noch nicht erzeugt")
    manifest = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    artefakt = (ordner / manifest["artefakt"]).read_bytes()
    assert hashlib.sha256(artefakt).hexdigest() == manifest["sha256"]
    assert len(manifest["merkmale"]) == 13
    assert not any(r.split("/")[0] in NICHT_IM_ENTWICKLUNGSSATZ
                   for r in manifest["trainingsruns"])
    assert manifest["b1_trigger"]["restore_von_ns"] == 29_900_000_000


def test_replay_streaming_gleich_offline():
    """Das Ergebnis des letzten Replay-Tests (problem_b/replay_test.py): der
    Streaming-Kern muss die Offline-Pipeline ohne Abweichung wiedergeben."""
    import json
    pfad = PROBLEM_B / "live" / "replay_vergleich.json"
    if not pfad.exists():
        ueberspringen("Replay-Test noch nicht gelaufen")
    ergebnis = json.loads(pfad.read_text(encoding="utf-8"))
    assert ergebnis["identisch"], ergebnis["abweichungen"]
    assert not any(ergebnis["abweichungen"].values())
    assert ergebnis["parser"]["abweichungen"] == 0
    assert ergebnis["umfang"]["roots"] == sum(
        1 for k in kandidaten() if k["r1_rolle"] == "root")
    if "parameterdatei_gegen_pickle_abweichungen" in ergebnis["finales_modell"]:
        assert ergebnis["finales_modell"]["parameterdatei_gegen_pickle_abweichungen"] == 0


def test_live_parameterdatei_ist_das_pickle():
    """Die Parameterdatei fuer den Raspberry Pi (live_modell.py) enthaelt genau
    die Zahlen des joblib-Artefakts: dasselbe Modell, nichts neu angepasst."""
    import json
    ordner = PROBLEM_B / "live_modell"
    pfad = ordner / "lr_kern_abstand_parameter.json"
    if not pfad.exists():
        ueberspringen("Parameterdatei noch nicht exportiert")
    import joblib
    import numpy as np
    manifest = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    p = json.loads(pfad.read_text(encoding="utf-8"))
    assert p["sha256_joblib"] == manifest["sha256"]
    assert p["merkmale"] == manifest["merkmale"] and p["klassen"] == manifest["klassen"]
    pipe = joblib.load(ordner / manifest["artefakt"])
    for name, soll in (("imputer_median", pipe.named_steps["imputer"].statistics_),
                       ("skala_mittel", pipe.named_steps["skala"].mean_),
                       ("skala_streuung", pipe.named_steps["skala"].scale_),
                       ("koeffizienten", pipe.named_steps["lr"].coef_),
                       ("achsenabschnitt", pipe.named_steps["lr"].intercept_)):
        assert np.array_equal(np.array(p[name], dtype=float), soll), name


def test_live_parser_schreibweisen():
    """Der Parser der Live-Anbindung bringt die Schreibweisen verschiedener
    tshark-Versionen auf dieselbe Form und weist Unlesbares als ParserFehler
    zurueck; das Fehlerprotokoll zeigt keine Adresse."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from live_pi import ParserFehler, maskiert, parse_zeile
    a = parse_zeile('"1787900683.609831000","52","0x0001",,"93","False","0x1A2b","0x0000","77"')
    b = parse_zeile('1787900683.609831000,52,1,,0x5d,0,6699,0,0x4d')
    assert a == b
    assert a["epoch_ns"] == 1787900683609831000 and a["wpan_src16"] == "0x1a2b"
    assert a["wpan_cmd"] == "" and a["wpan_pending"] == "False"
    ack = parse_zeile('"1.5","3","0x0002",,"40","True",,,')
    assert ack["wpan_src16"] == "" and ack["zbee_sec_counter"] == ""
    for schlecht in ('"1.5","3"', 'x,52,1,,,0,,,', '1.5,,1,,,0,,,', '1.5,52,Data,,,0,,,',
                     '1.5,52,1,,,vielleicht,,,'):
        try:
            parse_zeile(schlecht)
        except ParserFehler:
            continue
        raise AssertionError(f"kein ParserFehler: {schlecht}")
    assert "0x1a2b" not in maskiert('1.5,52,Data,,,0,0x1a2b,0x0000,').lower()


def test_live_selbsttest_erwartung_aktuell():
    """Die Erwartung, gegen die der Raspberry Pi sich prueft, stimmt mit dem
    ueberein, was Parser, Tracker und Parameterdatei hier liefern; sie stammt
    nur aus Entwicklungsruns und enthaelt keine Adresse."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    pfad = PROBLEM_B / "live_modell" / "selbsttest_erwartung.csv"
    if not pfad.exists():
        ueberspringen("Selbsttest-Erwartung noch nicht erzeugt")
    import contextlib
    import io
    import live_pi
    assert not any(cond in NICHT_IM_ENTWICKLUNGSSATZ for cond, _ in live_pi.SELBSTTEST_RUNS)
    assert "0x" not in pfad.read_text(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        live_pi.selbsttest()          # endet mit SystemExit, wenn etwas abweicht


# ---------------------------------------------------------------------------
# Problem B, Sicht A3
# ---------------------------------------------------------------------------

A3 = PROBLEM_B / "a3"


def a3_tabelle(name: str) -> list[dict]:
    pfad = A3 / name
    if not pfad.exists():
        ueberspringen(f"A3: {name} noch nicht erzeugt")
    with pfad.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_a3_strom_ohne_referenz_und_ohne_holdout():
    """Der A3-Kandidatenstrom kennt keine Referenz, nur Aufnahmen mit lokalem
    Client aus dem Entwicklungssatz, und keine Adresse."""
    strom = a3_tabelle("kandidaten_roh.csv")
    assert strom
    spalten = set(strom[0])
    assert not {s for s in spalten if s.startswith("gt_") or "label" in s or "api" in s
                or "event" in s}, spalten
    assert not spalten & {"src", "dst", "ip", "mac", "wpan_src16", "wpan_dst16"}
    assert not {z["condition"] for z in strom} & NICHT_IM_ENTWICKLUNGSSATZ
    assert {z["konfiguration"] for z in strom} <= {"B", "D"}
    assert {z["auswertung"] for z in strom} == {"B", "D", "B+D combined"}   # nie 'pooled'


def test_a3_regeln():
    """Follow-up-Regel: restore nie Alert, unknown nie Alert, shock nur dann
    Follow-up, wenn hoechstens 4,5 s davor ein open/close lag (auch mit einem
    anderen Kandidaten dazwischen); sonst wird nichts unterdrueckt."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "features"))
    from build_windows import NACH_NS
    from eval_a3 import FOLGE_NS
    from regeln_a3 import A3Folge
    assert FOLGE_NS == NACH_NS == 4_500_000_000
    s = 10**9
    r = A3Folge(FOLGE_NS)
    assert r.schritt(0, "shock")["alert"] == "shock"                       # ohne Fenster davor
    assert r.schritt(10 * s, "window_close")["alert"] == "window_close"
    assert r.schritt(12 * s, "restore")["rolle"] == "restore"              # dazwischen
    assert r.schritt(13 * s, "shock")["rolle"] == "followup"               # 3 s nach close
    assert r.schritt(14 * s, "window_open")["alert"] == "window_open"      # Naehe allein zaehlt nicht
    assert r.schritt(int(18.6 * s), "shock")["alert"] == "shock"           # 4,6 s nach open
    assert r.schritt(19 * s, "unknown") == {"rolle": "abstain", "alert": "",
                                            "fenster_davor_s": 5.0}
    assert r.schritt(20 * s, "motion")["alert"] == "motion"
    assert r.schritt(21 * s, "shock")["alert"] == "shock"                  # motion ist kein Fenster


def test_a3_tabelle_nur_aus_training():
    """Jede Regeltabelle enthaelt genau die Nutzlasten, die in den
    Trainingsruns ihrer Falte mit Referenz beobachtet wurden - keine
    abgeleitete und keine aus einem Testrun."""
    gt = a3_tabelle("kandidaten_gt.csv")
    tabelle = a3_tabelle("tabelle.csv")
    gelernt = collections.defaultdict(set)
    for z in gt:
        if z["rolle"] == "train" and (z["gt_typ"].startswith("ziel:")
                                      or z["gt_typ"] in ("folge_induziert", "folge_restore")):
            gelernt[(z["auswertung"], z["falte"])].add(z["nutzlast_vom"])
    in_tabelle = collections.defaultdict(set)
    for z in tabelle:
        in_tabelle[(z["auswertung"], z["falte"])].add(z["nutzlast_vom"])
    assert set(in_tabelle) == set(gelernt) and len(in_tabelle) == 8
    for falte, nutzlasten in in_tabelle.items():
        assert nutzlasten == gelernt[falte], falte
    assert "1787" not in {z["nutzlast_vom"] for z in tabelle}              # nichts Synthetisches
    # Trainings- und Testruns einer Falte sind disjunkt
    for falte in in_tabelle:
        rollen = collections.defaultdict(set)
        for z in gt:
            if (z["auswertung"], z["falte"]) == falte:
                rollen[z["rolle"]].add((z["condition"], z["run"]))
        assert not rollen["train"] & rollen["test"], falte


def test_a3_alerts():
    """Jeder Kandidat der Testruns steht je Auswertung genau einmal; ein
    Alert ist immer eine Zielklasse; restore und unknown loesen nie aus."""
    alerts = a3_tabelle("alerts.csv")
    schluessel = collections.Counter((z["auswertung"], z["condition"], z["run"], z["kandidat_ns"])
                                     for z in alerts)
    assert max(schluessel.values()) == 1
    assert all(z["rolle"] == "test" for z in alerts)
    for z in alerts:
        assert z["alert"] in ("", "window_open", "window_close", "motion", "shock")
        assert (z["alert"] != "") == (z["a3_rolle"] == "alert")
        if z["meldungsart"] in ("restore", "unknown"):
            assert z["alert"] == ""
    # jeder Kandidat des Stroms in den Testruns ist bewertet
    strom = [z for z in a3_tabelle("kandidaten_roh.csv") if z["rolle"] == "test"]
    assert len(strom) == len(alerts)


def test_a3_zielereignisse_ohne_api_bestimmt():
    """Die Zielereignisse und ihre Zigbee-Anker ergeben sich auch ohne die
    API-Meldungen (Label -> Zigbee-Ereignis)."""
    pruefung = a3_tabelle("label_zigbee_pruefung.csv")
    assert len(pruefung) == 18
    assert all(z["identisch"] == "True" for z in pruefung)
    assert sum(int(z["labels"]) for z in pruefung) == 120
    # die Auswertung selbst bricht ab, wenn das nicht gilt
    quelle = (Path(__file__).resolve().parents[1] / "problem_b" / "eval_a3.py").read_text(
        encoding="utf-8")
    assert 'if not pruefung["identisch"].all():\n        raise SystemExit(' in quelle


def test_a3_folgemeldungen_allein_aus_zigbee():
    """Art jeder Referenzmeldung in B und D (Ziel, induzierte Erschuetterung,
    Rueckstellung) ergibt sich auch allein aus den entschluesselten
    Zigbee-Ereignissen, am selben Frame."""
    pruefung = a3_tabelle("folge_zigbee_pruefung.csv")
    assert all(z["gleich"] == "True" and z["frame_in_zigbee_referenz"] == "True"
               for z in pruefung)
    zahl = collections.Counter(z["ereignisart_ankertabelle"] for z in pruefung)
    assert zahl["folge_induziert"] and zahl["folge_restore"] and zahl["primaer"] == 120


def fusion_tabelle(name: str) -> list[dict]:
    pfad = PROBLEM_B / "fusion_a1a3" / name
    if not pfad.exists():
        ueberspringen(f"Fusion A1+A3: {name} noch nicht erzeugt")
    with pfad.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_fusion_regeln():
    """Zuordnung eins zu eins, engstes Paar zuerst, nur in der Toleranz; die
    beiden Varianten strict und fallback."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from regeln_fusion import a3_fall, ausgang, paare
    ms = 10**6
    # zwei Roots, ein Kandidat naeher am zweiten; ein Kandidat ausserhalb
    assert paare([0, 400 * ms], [300 * ms, 2000 * ms], 500 * ms) == {1: 0}
    # zwei Kandidaten an einem Root: nur der naehere, der andere bleibt frei
    assert paare([0], [-100 * ms, 50 * ms], 500 * ms) == {0: 1}
    assert paare([0], [501 * ms], 500 * ms) == {}
    assert paare([0], [500 * ms], 500 * ms) == {0: 0}          # Grenze zaehlt dazu
    klar = {"meldungsart": "window_close", "a3_rolle": "alert", "alert": "window_close"}
    unbekannt = {"meldungsart": "unknown", "a3_rolle": "abstain", "alert": ""}
    restore = {"meldungsart": "restore", "a3_rolle": "restore", "alert": ""}
    folge = {"meldungsart": "shock", "a3_rolle": "followup", "alert": ""}
    assert a3_fall(None) == "kein_a3" and a3_fall(folge) == "followup"
    for variante in ("strict", "fallback"):
        assert ausgang(variante, "shock", klar) == "window_close"   # A3 ueberschreibt A1
        assert ausgang(variante, "shock", restore) == ""            # restore nie Alert
        assert ausgang(variante, "shock", folge) == ""              # Follow-up nie Alert
    assert ausgang("strict", "shock", None) == "" and ausgang("strict", "shock", unbekannt) == ""
    assert ausgang("fallback", "shock", None) == "shock"
    assert ausgang("fallback", "shock", unbekannt) == "shock"
    assert ausgang("fallback", "", None) == ""                      # A1 unterdrueckt -> bleibt so


def test_fusion_zuordnung_kausal():
    """Die Zuordnung in Zeitreihenfolge (ohne Wissen ueber spaetere Roots)
    ergibt im Entwicklungssatz dieselben Paare wie die gierige; es gibt
    keinen Wettbewerb um A3-Kandidaten. Die kausale Funktion kann abweichen,
    wo Wettbewerb besteht - sonst waere der Vergleich nichts wert."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from regeln_fusion import paare, paare_kausal
    qc = fusion_tabelle("zuordnung_qc.csv")
    assert {z["auswertung"] for z in qc} == {"B", "D", "B+D combined"}
    for z in qc:
        assert z["kausal_identisch"] == "True"
        for s in ("a3_kandidaten_bei_mehreren_roots",
                  "roots_im_wettbewerb_um_einen_a3_kandidaten",
                  "roots_mit_mehreren_a3_kandidaten", "runs_kausal_abweichend",
                  "runs_kausal_sofort_abweichend"):
            assert z[s] == "0", (z["auswertung"], s)
    ms = 10**6
    r, a = [0, 400 * ms], [300 * ms]                      # ein Kandidat, zwei Roots
    assert paare(r, a, 500 * ms) == {1: 0}                # gierig: der naehere Root
    assert paare_kausal(r, a, 500 * ms) == {0: 0}         # kausal: der fruehere Root
    assert paare_kausal(r, a, 500 * ms, sofort=True) == {0: 0}
    r, a = [0], [-400 * ms, 100 * ms]                     # zwei Kandidaten, ein Root
    assert paare_kausal(r, a, 500 * ms) == {0: 1}         # nach der Wartezeit: der naehere
    assert paare_kausal(r, a, 500 * ms, sofort=True) == {0: 0}   # sofort: der davor


def test_fusion_roots():
    """Jeder A1-Root steht je Auswertung genau einmal, jeder A3-Kandidat ist
    hoechstens einem Root zugeordnet und liegt in +-0,5 s; die Ausgaenge
    folgen aus den Spalten nach den festen Regeln; die Zuordnung ist die
    gierige ueber alle Roots und A3-Kandidaten des Runs."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from regeln_fusion import paare
    roots = fusion_tabelle("roots.csv")
    assert {z["auswertung"] for z in roots} == {"B", "D", "B+D combined"}
    assert not {z["condition"] for z in roots} & NICHT_IM_ENTWICKLUNGSSATZ
    assert {z["konfiguration"] for z in roots} <= {"B", "D"}
    assert max(collections.Counter((z["auswertung"], z["kandidat_id"])
                                   for z in roots).values()) == 1
    belegt = collections.Counter((z["auswertung"], z["condition"], z["run"], z["a3_kandidat_id"])
                                 for z in roots if z["a3_kandidat_id"])
    assert max(belegt.values()) == 1
    for z in roots:
        if z["a3_kandidat_id"]:
            assert abs(float(z["a3_versatz_s"])) <= 0.5
        fall, a1 = z["a3_fall"], z["A1_B1_trigger"]
        if fall in ("kein_a3", "unknown"):
            assert z["strict"] == "" and z["fallback"] == a1
        elif fall in ("restore", "followup"):
            assert z["strict"] == "" and z["fallback"] == ""
        else:
            assert z["strict"] == z["fallback"] == fall
    # die Zuordnung noch einmal aus den Zeiten
    a3 = a3_tabelle("alerts.csv")
    je_run_a3 = collections.defaultdict(list)
    for z in a3:
        je_run_a3[(z["auswertung"], z["condition"], z["run"])].append(z)
    je_run = collections.defaultdict(list)
    for z in roots:
        je_run[(z["auswertung"], z["condition"], z["run"])].append(z)
    for key, zeilen in je_run.items():
        zeilen.sort(key=lambda z: int(z["root_ns"]))
        kand = sorted(je_run_a3.get(key, []), key=lambda z: int(z["kandidat_ns"]))
        soll = paare([int(z["root_ns"]) for z in zeilen],
                     [int(z["kandidat_ns"]) for z in kand], 500_000_000)
        ist = {i: z["a3_kandidat_id"] for i, z in enumerate(zeilen) if z["a3_kandidat_id"]}
        assert ist == {i: kand[j]["kandidat_id"] for i, j in soll.items()}, key


def a1a2_tabelle(name: str) -> list[dict]:
    pfad = PROBLEM_B / "fusion_a1a2" / name
    if not pfad.exists():
        ueberspringen(f"Fusion A1+A2: {name} noch nicht erzeugt")
    with pfad.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_fusion_a1a2_selbsttest():
    """Das Verfahren der Fusion A1+A2 ist das eingefrorene von Problem A: mit
    der Variante 'kern' gibt es in jeder Falte die eingefrorenen
    Problem-A-Vorhersagen wieder, und das A2-Merkmal am Root gleicht dem des
    Fensters am selben Ankerframe."""
    import json
    st = a1a2_tabelle("selbsttest.csv")
    assert {z["schema"] for z in st} == {"A", "B", "C", "D", "pooled"}
    assert all(z["problem_a_vorhersagen_identisch"] == "True" for z in st)
    assert all(z["a2_merkmal_wie_im_fenster"] == z["roots_an_fensteranker"] for z in st)
    assert sum(int(z["roots_an_fensteranker"]) for z in st) > 0
    for schema in ("A", "B", "C", "D", "pooled"):
        with (FEATURES_DIR / f"fusion_a1a2_{schema}" / "manifest.json").open(
                encoding="utf-8") as fh:
            spalten = json.load(fh)["varianten"]["kern+abstand"]
        assert len(spalten) == 14 and spalten.count("fusion_a2_bei_fokus") == 1
        assert not [s for s in spalten if s.startswith(("a2_", "a3_", "fusion_"))
                    and s != "fusion_a2_bei_fokus"]


def test_fusion_a1a2_roots():
    """Die Fusion A1+A2 bewertet genau die Roots von A1, jeden einmal je
    Schema und Modell; die A1-Spalten sind die eingefrorene A1-Ausgabe; der
    Ausgang folgt aus der Fusionsvorhersage nach B0 und B1_trigger."""
    roots = a1a2_tabelle("roots.csv")
    assert {z["schema"] for z in roots} == {"A", "B", "C", "D", "pooled"}
    assert {z["modell"] for z in roots} == {"lr", "rf", "d7"}
    assert not {z["condition"] for z in roots} & NICHT_IM_ENTWICKLUNGSSATZ
    assert max(collections.Counter((z["schema"], z["modell"], z["kandidat_id"])
                                   for z in roots).values()) == 1
    a1 = {}
    for z in problem_b("dedup/meldungen.csv"):
        a1[(z["schema"], z["modell"], z["kandidat_id"], z["variante"])] = z
    assert len(roots) == sum(1 for k in a1 if k[3] == "B0")
    for z in roots:
        assert z["fusion_a2_bei_fokus"] in ("0.0", "1.0", "0", "1")
        for regel in ("B0", "B1_trigger"):
            soll = a1[(z["schema"], z["modell"], z["kandidat_id"], regel)]
            assert z["a1_klasse"] == soll["vorhersage"]
            assert z[f"A1_{regel}"] == (soll["vorhersage"] if truthy(soll["gemeldet"]) else "")
            assert z["gt_typ"] == soll["gt_typ"] and z["gt_klasse"] == soll["gt_klasse"]
        assert z["Fusion_B0"] == ("" if z["fusion_klasse"] == "idle" else z["fusion_klasse"])
        assert z["Fusion_B1_trigger"] in ("", z["Fusion_B0"])
        if z["Fusion_B1_trigger"] != z["Fusion_B0"]:
            assert z["b1_unterdrueckt"] == "True"
    # ohne A2-Kontext in der ganzen Konfiguration kann das Merkmal nichts tragen
    assert any(z["fusion_a2_bei_fokus"] in ("1.0", "1") for z in roots
               if z["konfiguration"] in ("C", "D"))


def a2_tabelle(name: str) -> list[dict]:
    pfad = PROBLEM_B / "a2" / name
    if not pfad.exists():
        ueberspringen(f"A2: {name} noch nicht erzeugt")
    with pfad.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_a2_historie_regeln():
    """Die Historie sieht nur fruehere Bloecke: jedes Merkmal an der Stelle i
    ist dasselbe, wenn alle spaeteren Bloecke fehlen oder anders sind.
    Berechtigt ab drei frueheren Abstaenden; G2 bei Quotient < 0,95."""
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from regeln_a2 import G3_MERKMALE, historienmedian, verbindungsmerkmale
    median, anzahl = historienmedian(np.array([np.nan, 20, 20, 10, 20, 20, 20, 5.0]))
    assert list(anzahl) == [0, 0, 1, 2, 3, 4, 5, 5]
    assert np.isnan(median[0]) and np.isnan(median[1]) and median[4] == 20 and median[7] == 20
    rng = np.random.default_rng(1)
    von = np.cumsum(rng.uniform(5, 25, 30) * 1e9).astype("int64")
    gr = {s: rng.integers(0, 2000, 30).astype(float)
          for s in ("nutzlast_vom", "nutzlast_zum", "pakete", "dauer_s", "tls23_bytes")}
    ganz = verbindungsmerkmale(von, gr)
    spalten = ["abstand_s", "n_hist", "berechtigt", "g2"] + G3_MERKMALE
    for i in range(30):
        teil = verbindungsmerkmale(von[:i + 1], {s: v[:i + 1] for s, v in gr.items()})
        anders = {s: np.concatenate([v[:i + 1], v[i + 1:] * 7 + 3]) for s, v in gr.items()}
        spaeter = verbindungsmerkmale(np.concatenate([von[:i + 1], von[i + 1:] + 10**9]), anders)
        for s in spalten:
            for vergleich in (teil, spaeter):
                assert np.array_equal(ganz[s][i:i + 1], vergleich[s][i:i + 1], equal_nan=True), (s, i)
    assert list(ganz["berechtigt"][:5]) == [False, False, False, False, True]
    # Takt 20 s, dann ein Block nach 9 s, dann wieder 20 s; Grenze 19,0 s zaehlt nicht
    von = (np.array([0, 20, 40, 60, 80, 89, 109, 128, 147.0]) * 1e9).astype("int64")
    eins = {s: np.ones(len(von)) for s in gr}
    m = verbindungsmerkmale(von, eins)
    assert list(m["g2"]) == [False] * 5 + [True, False, False, False]
    assert abs(m["rel_abstand"][5] - 0.45) < 1e-9 and abs(m["rel_abstand"][7] - 0.95) < 1e-9
    null = verbindungsmerkmale(von, eins | {"tls23_bytes": np.zeros(len(von))})
    assert np.isnan(null["rel_tls23"]).all()            # Median 0 -> nicht definiert


def test_a2_strom_ohne_referenz_und_historie_je_verbindung():
    """Der Blockstrom enthaelt keine Referenz, keine Adresse und keinen
    Holdout. Die Historie ist aus dem Strom nachrechenbar: nur fruehere
    Bloecke derselben Verbindung desselben Runs."""
    import statistics
    strom = a2_tabelle("bloecke_roh.csv")
    assert not {z["condition"] for z in strom} & NICHT_IM_ENTWICKLUNGSSATZ
    verboten = ("gt_", "anker", "label", "api", "event", "ip", "port", "adresse", "stream",
                "klasse_wahr")
    assert not [s for s in strom[0] if s.startswith(verboten) or s in ("verbindung", "mac")]
    assert {z["sicht"] for z in strom} == {"A", "B", "C", "D", "pooled", "C+D combined"}
    g23 = ("C", "D", "C+D combined")
    assert all(z["g1"] == "True" for z in strom if z["sicht"] not in g23)
    assert {z["konfiguration"] for z in strom if z["sicht"] == "C+D combined"} == {"C", "D"}
    je = collections.defaultdict(list)
    for z in strom:
        if z["sicht"] in g23:
            je[(z["sicht"], z["falte"], z["condition"], z["run"], z["verbindung_im_run"])].append(z)
    assert je
    for key, zeilen in je.items():
        zeilen.sort(key=lambda z: int(z["kandidat_ns"]))
        zeiten = [int(z["kandidat_ns"]) for z in zeilen]
        abstaende = [None] + [(b - a) / 1e9 for a, b in zip(zeiten, zeiten[1:])]
        for i, z in enumerate(zeilen):
            assert int(z["lage"]) == i, key
            davor = abstaende[1:i][-5:]                  # nur fruehere Abstaende
            assert int(z["n_hist"]) == len(davor) == min(5, max(0, i - 1))
            assert (z["berechtigt"] == "True") == (len(davor) >= 3) == (i >= 4)
            if i:
                assert abs(float(z["abstand_s"]) - abstaende[i]) < 1e-5
            if len(davor) >= 3:
                soll = abstaende[i] / statistics.median(davor)
                assert abs(float(z["rel_abstand"]) - soll) < 1e-4, key
                if abs(soll - 0.95) > 1e-5:              # die Tabelle ist auf 6 Stellen gerundet
                    assert (z["g2"] == "True") == (soll < 0.95)
            else:
                assert z["rel_abstand"] == "" and z["g2"] == "False"


def test_a2_g1_ist_der_generator_des_kerns():
    """G1 ist der unveraenderte Generator cloud_block: mit dem Bezug aller
    Baselines (Schema C, Falte 2) sind es die Kandidaten der Analyse."""
    bezug = [z for z in rd(FEATURES_DIR / "_folds" / "folds.csv")
             if z["schema"] == "C" and z["falte"] == "2" and z["art"] == "baseline"]
    assert bezug and all(z["fit_bezug"] == "True" for z in bezug)
    ist = collections.defaultdict(set)
    for z in a2_tabelle("bloecke_roh.csv"):
        if z["sicht"] == "C" and z["falte"] == "2" and z["g1"] == "True":
            ist[(z["condition"], z["run"])].add(int(z["kandidat_ns"]))
    analyse = FEATURES_DIR.parent / "analysis_new"
    soll = collections.defaultdict(set)
    for ordner in ("baseline", "events"):
        for z in rd(analyse / ordner / f"{ordner}_kandidaten_zeitpunkte.csv"):
            if z["generator"] == "cloud_block" and (z["condition"], z["run"]) in ist:
                soll[(z["condition"], z["run"])].add(int(z["von_ns"]))
    assert ist and ist == soll


def test_a2_training_ohne_testruns():
    """G3 und RegelA2 lernen nur aus Trainingsruns der Falte; RegelA2 ist die
    eingefrorene Regel aus Problem A."""
    for z in a2_tabelle("g3_training.csv"):
        assert z["trainingsrun_im_test"] == "0"
        assert not set(z["trainingsruns"].split()) & set(z["testruns"].split())
        assert int(z["positiv"]) > 0 and int(z["negativ"]) > 0
    regel = a2_tabelle("regel_a2.csv")
    assert len(regel) == 12
    for z in regel:
        assert z["trainingsrun_im_test"] == "0"
        assert z["problem_a_vorhersagen_identisch"] == "True"
    rolle = {(z["sicht"], z["falte"], z["condition"], z["run"]): z["rolle"]
             for z in a2_tabelle("bloecke_runs.csv")}
    kand = a2_tabelle("kandidaten_gt.csv")
    assert not {z["condition"] for z in kand} & NICHT_IM_ENTWICKLUNGSSATZ
    for z in kand:
        assert rolle[(z["sicht"], z["falte"], z["condition"], z["run"])] == "test" == z["rolle"]
        assert z["generator"] in ("G1", "G2", "G3")
        if z["generator"] != "G1":
            assert z["sicht"] in ("C", "D", "C+D combined") and z["berechtigt"] == "True"
        assert z[z["generator"]] == "True"
        assert z["alert"] in ("", "window_open", "window_close", "motion", "shock")
        assert (z["alert"] == "") == (z["regel_a2"] == "idle")
        if z["gt_versatz_s"] != "":
            assert abs(float(z["gt_versatz_s"])) <= 0.5
    # jeder Block je Sicht und Generator hoechstens einmal, jeder Anker hoechstens einmal
    assert max(collections.Counter((z["sicht"], z["generator"], z["block_id"])
                                   for z in kand).values()) == 1
    assert max(collections.Counter((z["sicht"], z["generator"], z["gt_event_id"])
                                   for z in kand if z["gt_event_id"]).values()) == 1


HOLDOUT_DIR = FEATURES_DIR.parent / "holdout"


def holdout_manifest() -> dict:
    import json
    pfad = HOLDOUT_DIR / "manifest.json"
    if not pfad.exists():
        ueberspringen("Holdout: Manifest noch nicht erzeugt")
    return json.loads(pfad.read_text(encoding="utf-8"))


def test_holdout_manifest_und_artefakte():
    """Jedes finale Artefakt hat die Pruefsumme des Manifests und stammt nur
    aus Entwicklungsruns; primary = pooled, secondary = Konfiguration des
    Holdouts; keine Artefakte fuer G2 oder G3."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from eval_holdout import sha256
    manifest = holdout_manifest()
    assert manifest["holdout"] == {"bedingung": "E-W-B-GEN", "konfiguration": "B"}
    assert set(manifest["nicht_enthalten"]) == NICHT_IM_ENTWICKLUNGSSATZ
    assert manifest["varianten"] == {"primary": "pooled", "secondary": "B"}
    gesehen = set()
    for a in manifest["artefakte"]:
        pfad = HOLDOUT_DIR / "artefakte" / a["datei"]
        assert sha256(pfad) == a["sha256"], a["datei"]
        assert not {r.split("/")[0] for r in a["trainingsruns"]} & NICHT_IM_ENTWICKLUNGSSATZ
        assert a["trainingsruns"]
        gesehen.add((a["sicht"], a["variante"]))
    assert gesehen == {(s, v) for s in ("A1", "A1+A2", "A2", "A3")
                       for v in ("primary", "secondary")}
    assert {p.name for p in (HOLDOUT_DIR / "artefakte").iterdir()} == {
        a["datei"] for a in manifest["artefakte"]}
    b = [a for a in manifest["artefakte"] if a["variante"] == "secondary" and a["sicht"] != "A3"]
    assert all({r.split("/")[0] for r in a["trainingsruns"]}
               <= {"B-B", "B-SESSION", "B-LONG", "E-W-B", "E-M-B", "E-S-B"} for a in b)
    assert manifest["konstanten"]["kopplungstoleranz_d6_s"] == 0.5
    assert manifest["konstanten"]["b1_trigger_ns"] == {"von": 29_900_000_000,
                                                       "bis": 33_600_000_000}


def test_holdout_skript_lernt_nichts():
    """Der Auswertungspfad passt nichts an: im Quelltext steht kein Aufruf,
    der ein Modell, eine Regel oder eine Tabelle lernt, und der Holdout ist
    nur ueber den einen Schalter erreichbar."""
    quelle = (Path(__file__).resolve().parents[1] / "problem_b" / "eval_holdout.py").read_text(
        encoding="utf-8")
    code = quelle.split('"""', 2)[2]                      # ohne den Kopfkommentar
    for verboten in (".fit(", "lerne(", "Modelle(", "A3Tabelle(", "RegelA2(", "RegelFusion(",
                     "G3Modell(", "LogisticRegression", "RandomForest", "fit_transform",
                     "E-COMBI", "E-W-B-GEN"):
        assert verboten not in code, verboten
    assert code.count("werte_aus([holdout]") == 1          # der einzige Weg zum Holdout
    assert "g2" not in code.lower().replace("g23", "") and "g3" not in code.lower()


def test_holdout_sperren():
    """--oeffnen ist gesperrt ohne Trockenlauf-Protokoll, mit anderem
    Manifest, ohne Wiederholung, mit unsauberem Arbeitsstand oder ohne
    Markierung; das Wilson-Intervall stimmt an bekannten Werten."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from eval_holdout import HOLDOUT_TAG, hindernisse_oeffnung, wilson
    gut = {"bestanden": True, "manifest_sha256": "a" * 64, "wiederholung_bytegleich": True}
    assert hindernisse_oeffnung("a" * 64, gut, True, [HOLDOUT_TAG]) == []
    assert len(hindernisse_oeffnung("a" * 64, None, True, [HOLDOUT_TAG])) == 1
    assert len(hindernisse_oeffnung("b" * 64, gut, True, [HOLDOUT_TAG])) == 1
    assert len(hindernisse_oeffnung("a" * 64, gut | {"bestanden": False}, True,
                                    [HOLDOUT_TAG])) == 1
    assert len(hindernisse_oeffnung("a" * 64, gut | {"wiederholung_bytegleich": False}, True,
                                    [HOLDOUT_TAG])) == 1
    assert len(hindernisse_oeffnung("a" * 64, gut, False, [HOLDOUT_TAG])) == 1
    assert len(hindernisse_oeffnung("a" * 64, gut, True, ["anderer-tag"])) == 1
    assert len(hindernisse_oeffnung("b" * 64, None, False, [])) == 3
    # der Ordner eines Runs wird im Datensatz gefunden, nicht festgeschrieben
    from eval_holdout import fehlende_eingaben, rohdaten_verzeichnis
    ordner = rohdaten_verzeichnis("E-W-B", "run01")
    assert ordner.parent.name == "E-W-B" and ordner.parents[1].name == "events"
    assert (ordner / "labels.csv").is_file()
    assert fehlende_eingaben(["E-W-B", "E-M-B", "E-S-B"]) == []
    assert fehlende_eingaben(["E-GIBT-ES-NICHT"])
    try:
        rohdaten_verzeichnis("E-GIBT-ES-NICHT", "run01")
        raise AssertionError("unbekannter Run gefunden")
    except ValueError:
        pass
    von, bis = wilson(5, 10)
    assert abs(von - 0.2366) < 1e-4 and abs(bis - 0.7634) < 1e-4
    assert wilson(0, 10)[0] == 0.0 and wilson(10, 10)[1] == 1.0
    # Pruefsummen von Textdateien haengen nicht am Zeilenende
    import tempfile
    from eval_holdout import sha256
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "a.csv").write_bytes(b"x,y\n1,2\n")
        (Path(tmp) / "b.csv").write_bytes(b"x,y\r\n1,2\r\n")
        (Path(tmp) / "a.joblib").write_bytes(b"x\n")
        (Path(tmp) / "b.joblib").write_bytes(b"x\r\n")
        assert sha256(Path(tmp) / "a.csv") == sha256(Path(tmp) / "b.csv")
        assert sha256(Path(tmp) / "a.joblib") != sha256(Path(tmp) / "b.joblib")


def test_holdout_trockenlauf_und_ungeoeffnet():
    """Der Trockenlauf besteht alle Gleichheitspruefungen, enthaelt nur
    Entwicklungsruns der Konfiguration B und alle eingefrorenen Varianten
    ohne G2 und G3. Solange der Holdout nicht geoeffnet ist, gibt es keine
    Holdout-Ausgabe; danach gehoert sie zum aktuellen Manifest."""
    import json
    trocken = HOLDOUT_DIR / "trockenlauf"
    if not (trocken / "protokoll.json").exists():
        ueberspringen("Holdout: Trockenlauf noch nicht gelaufen")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from eval_holdout import sha256
    manifest_sha = sha256(HOLDOUT_DIR / "manifest.json")
    protokoll = json.loads((trocken / "protokoll.json").read_text(encoding="utf-8"))
    assert protokoll["bestanden"] and protokoll["manifest_sha256"] == manifest_sha
    assert not {l.split("/")[0] for l in protokoll["laeufe"]} & NICHT_IM_ENTWICKLUNGSSATZ
    pruefungen = rd(trocken / "pruefungen.csv")
    assert {z["pruefung"] for z in pruefungen} >= {"1a", "1b", "1c", "1d", "2a", "2b", "2c",
                                                   "2d", "2e", "3a", "3b", "3c", "3d", "4",
                                                   "6"}
    assert all(z["bestanden"] == "True" for z in pruefungen)
    laeufe = rd(trocken / "laeufe.csv")
    assert {z["konfiguration"] for z in laeufe} == {"B"}
    assert not {z["condition"] for z in laeufe} & NICHT_IM_ENTWICKLUNGSSATZ
    kz = rd(trocken / "kennzahlen.csv")
    zeilen = collections.Counter(z["sicht"] for z in kz)
    assert zeilen == {"A1": 12, "A1+A2": 12, "A3": 2, "A1+A3": 4, "A2": 2}
    assert {z["ausgang"] for z in kz} == {"B0", "B1_trigger", "A3", "strict", "fallback",
                                          "G1+RegelA2"}
    for z in kz:
        assert z["klassensatz"]
        assert int(z["fehlalarme"]) == int(z["alerts"]) - int(z["alerts_richtig"])
        assert int(z["fehlalarme"]) == sum(int(z[s]) for s in z if s.startswith("fehlalarme_"))
        # Latenz fuer jede Sicht mit richtig gemeldeten Zielen; A1 und A1+A2 mit der
        # eingefrorenen Wartezeit des Live-Trackers (4,5 s Kontext + ACK-Frist)
        assert (z["latenz_median_s"] != "") == (int(z["alerts_richtig"]) > 0)
        if z["sicht"] in ("A1", "A1+A2") and int(z["alerts_richtig"]):
            assert float(z["latenz_median_s"]) == float(z["latenz_max_s"]) == 4.6
    for z in rd(trocken / "a1a3_roots.csv"):
        root = int(z["kandidat_ns"])
        if z["a3_fall"] == "kein_a3":
            assert int(z["strict_entscheidung_ns"]) == root + 500_000_000
            assert int(z["fallback_entscheidung_ns"]) == root + 4_600_000_000
            assert z["fallback_quelle"] == "a1" and z["a3_entscheidbar_ns"] == ""
        else:
            a3_zeit = max(int(z["a3_entscheidbar_ns"]), root)
            assert int(z["strict_entscheidung_ns"]) == a3_zeit
            assert int(z["fallback_entscheidung_ns"]) == (
                root + 4_600_000_000 if z["a3_fall"] == "unknown" else a3_zeit)
            assert z["fallback_quelle"] == ("a1" if z["a3_fall"] == "unknown" else "a3")
    geoeffnet = HOLDOUT_DIR / "gen" / "oeffnung.json"
    if geoeffnet.exists():
        assert json.loads(geoeffnet.read_text(encoding="utf-8"))["manifest_sha256"] == manifest_sha
    else:
        assert not [p for p in HOLDOUT_DIR.iterdir() if p.name.startswith("gen")]


def test_holdout_oeffnungspfad_mit_stellvertreter():
    """Der Zweig --oeffnen laeuft mit einer Entwicklungsbedingung als
    Stellvertreter (E-W-B, ohne Baselines, wie der Holdout) in einem
    temporaeren Verzeichnis: erste Oeffnung, bytegleiche Reproduktion,
    technischer Rerun, und die Sperre greift vor dem Laden. Der Holdout
    selbst wird dabei nicht beruehrt."""
    import contextlib
    import io
    import json
    import tempfile
    if not (HOLDOUT_DIR / "trockenlauf" / "protokoll.json").exists():
        ueberspringen("Holdout: Trockenlauf noch nicht gelaufen")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import eval_holdout as eh
    echt = {n: getattr(eh, n) for n in ("HOLDOUT_DIR", "GEN_DIR", "OEFFNUNG_JSON",
                                        "pruefe_manifest", "git", "lade",
                                        "kandidaten_der_aufnahmen", "bloecke_der_aufnahmen")}
    manifest, manifest_sha = eh.pruefe_manifest()
    stellvertreter = "E-W-B"
    assert stellvertreter not in NICHT_IM_ENTWICKLUNGSSATZ
    manifest = manifest | {"holdout": manifest["holdout"] | {"bedingung": stellvertreter}}
    geladen = []

    def lade(bedingungen, konfiguration, mit_baselines):
        assert not set(bedingungen) & NICHT_IM_ENTWICKLUNGSSATZ
        geladen.append((tuple(bedingungen), mit_baselines))
        return echt["lade"](bedingungen, konfiguration, mit_baselines)

    def lauf(*argumente, sauber=True):
        eh.git = lambda *a: ("" if sauber else " M datei") if a[0] == "status" else (
            "stellvertreter" if a[0] == "rev-parse" else eh.HOLDOUT_TAG)
        alt = sys.argv
        sys.argv = ["eval_holdout.py", *argumente]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                eh.main()
        finally:
            sys.argv = alt

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        eh.HOLDOUT_DIR, eh.GEN_DIR = tmp, tmp / "gen"
        eh.OEFFNUNG_JSON = tmp / "gen" / "oeffnung.json"
        eh.pruefe_manifest = lambda *a, **k: (manifest, manifest_sha)
        eh.lade = lade
        try:
            try:                                           # Sperre: unsauberer Arbeitsstand
                lauf("--oeffnen", sauber=False)
                raise AssertionError("Oeffnen trotz unsauberem Arbeitsstand")
            except SystemExit as e:
                assert "bleibt zu" in str(e)
            assert not geladen and not (tmp / "gen").exists()
            lauf("--oeffnen")                              # erste Oeffnung
            erste = json.loads((tmp / "gen" / "oeffnung.json").read_text(encoding="utf-8"))
            assert erste["art"] == "erste Oeffnung" and erste["status"] == "abgeschlossen"
            assert {l.split("/")[0] for l in erste["laeufe"]} == {stellvertreter}
            lauf("--oeffnen")                              # Reproduktion, bytegleich
            zweite = json.loads((tmp / "gen_reproduktion" / "lauf.json").read_text(
                encoding="utf-8"))
            assert zweite["art"] == "Reproduktion"
            assert zweite["ausgaben_sha256"] == erste["ausgaben_sha256"]
            assert json.loads((tmp / "gen" / "oeffnung.json").read_text(
                encoding="utf-8")) == erste                # die erste Oeffnung bleibt
            lauf("--oeffnen", "--technischer-rerun", "probe")
            dritte = json.loads((tmp / "gen_technischer_rerun_probe" / "lauf.json").read_text(
                encoding="utf-8"))
            assert dritte["art"] == "technischer Rerun"
            assert dritte["ausgaben_sha256"] == erste["ausgaben_sha256"]
            assert geladen == [((stellvertreter,), False)] * 3
            kz = rd(tmp / "gen" / "kennzahlen.csv")
            assert {z["klassensatz"] for z in kz} == {"window_open, window_close"}
            assert all(z["baseline_h"] in ("0.0", "0") for z in kz)
            # --- leere Stroeme (kein A3-Kandidat, kein Block auf tcp_443): die Sichten
            #     bleiben in den Kennzahlen, A1+A3 rechnet 'kein A3' ---
            eh.HOLDOUT_DIR, eh.GEN_DIR = tmp / "leer", tmp / "leer" / "gen"
            eh.OEFFNUNG_JSON = tmp / "leer" / "gen" / "oeffnung.json"
            eh.kandidaten_der_aufnahmen = lambda aufnahmen, pause: \
                echt["kandidaten_der_aufnahmen"]([], pause)
            eh.bloecke_der_aufnahmen = lambda aufnahmen, pause: \
                echt["bloecke_der_aufnahmen"]([], pause)
            lauf("--oeffnen")
            leer = rd(tmp / "leer" / "gen" / "kennzahlen.csv")
            assert collections.Counter(z["sicht"] for z in leer) == collections.Counter(
                z["sicht"] for z in kz)
            a3 = [z for z in leer if z["sicht"] in ("A3", "A2")]
            assert {(z["sicht"], z["variante"]) for z in a3} == {
                (s, v) for s in ("A3", "A2") for v in ("primary", "secondary")}
            for z in a3:
                assert int(z["zielereignisse"]) > 0 and z["candidate_recall"] == "0.0"
                assert z["alerts"] == z["alerts_richtig"] == z["fehlalarme"] == "0"
                assert z["recall_gesamt"] == "0.0" and z["einheiten"] == "0"
            klassen = [z for z in rd(tmp / "leer" / "gen" / "klassen.csv")
                       if z["sicht"] == "A3" and z["im_klassensatz"] == "True"]
            assert klassen and all(z["recall"] == "0.0" and z["alerts_der_klasse"] == "0"
                                   for z in klassen)
            roots = rd(tmp / "leer" / "gen" / "a1a3_roots.csv")
            assert roots and all(z["a3_fall"] == "kein_a3" and z["strict"] == ""
                                 and z["fallback"] == z["A1_B1_trigger"] for z in roots)
            # A1 selbst ist davon unberuehrt
            schluessel = lambda z: (z["sicht"], z["variante"], z["modell"], z["kandidat_id"])
            mit = {schluessel(z): (z["vorhersage"], z["B0"], z["B1_trigger"])
                   for z in rd(tmp / "gen" / "a1_roots.csv")}
            ohne = {schluessel(z): (z["vorhersage"], z["B0"], z["B1_trigger"])
                    for z in rd(tmp / "leer" / "gen" / "a1_roots.csv")}
            assert mit == ohne
        finally:
            for n, wert in echt.items():
                setattr(eh, n, wert)


def test_holdout_gen_eingefroren():
    """Die Auswertung des Holdouts ist eingefroren: Die Ergebnistabellen des
    abgeschlossenen technischen Reruns haben die Pruefsummen aus lauf.json
    und aus docs/problem_b_gen.md, der Lauf gehoert zum aktuellen Manifest,
    und die erste Oeffnung ist unveraendert vermerkt. Liest nur die
    Ausgaben; der Holdout wird nicht neu gerechnet."""
    import json
    lauf_dir = HOLDOUT_DIR / "gen_technischer_rerun_rohdatenpfad"
    if not (lauf_dir / "lauf.json").exists():
        ueberspringen("Holdout: noch nicht ausgewertet")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    from eval_holdout import sha256
    lauf = json.loads((lauf_dir / "lauf.json").read_text(encoding="utf-8"))
    assert lauf["art"] == "technischer Rerun" and lauf["status"] == "abgeschlossen"
    assert lauf["laeufe"] == ["E-W-B-GEN/run01"]
    assert lauf["manifest_sha256"] == sha256(HOLDOUT_DIR / "manifest.json")
    summen = {p.name: sha256(p) for p in sorted(lauf_dir.glob("*.csv"))}
    assert summen == lauf["ausgaben_sha256"]
    assert summen["kennzahlen.csv"] == \
        "9807497c8cb69d0a40a80914fbe6c67f7f51ab035562f07951b03117fcccf387"
    doku = (Path(__file__).resolve().parents[1] / "docs" / "problem_b_gen.md").read_text(
        encoding="utf-8")
    assert all(summe in doku for summe in summen.values())
    erste = json.loads((HOLDOUT_DIR / "gen" / "oeffnung.json").read_text(encoding="utf-8"))
    assert erste["art"] == "erste Oeffnung" and erste["status"] == "begonnen"
    assert erste["manifest_sha256"] == lauf["manifest_sha256"]
    assert not list((HOLDOUT_DIR / "gen").glob("*.csv"))


def test_combi_skript_lernt_nichts_und_laesst_gen_unberuehrt():
    """Der Stresstest-Pfad passt nichts an, kennt den Holdout nicht, rechnet
    kein G2 und kein G3, und E-COMBI ist nur ueber den einen Schalter
    erreichbar. eval_holdout.py kennt E-COMBI weiterhin nicht."""
    ordner = Path(__file__).resolve().parents[1] / "problem_b"
    code = (ordner / "eval_combi.py").read_text(encoding="utf-8").split('"""', 2)[2]
    for verboten in (".fit(", "lerne(", "Modelle(", "A3Tabelle(", "RegelA2(", "RegelFusion(",
                     "G3Modell(", "LogisticRegression", "RandomForest", "fit_transform",
                     "E-W-B-GEN", "joblib"):
        assert verboten not in code, verboten
    assert code.count('"E-COMBI"') == 1 and code.count("werte_aus([COMBI]") == 1
    assert "E-COMBI" not in (ordner / "eval_holdout.py").read_text(encoding="utf-8").split(
        '"""', 2)[2]
    sys.path.insert(0, str(ordner))
    import eval_combi as ec
    assert ec.COMBI == "E-COMBI" and ec.ERWARTETE_RUNS == ("run01",) and ec.KONFIGURATION == "B"
    assert ec.ABSTAND_GRENZEN_S == (4.5, 34.0)
    assert set(ec.SICHTEN) == {"A1", "A1+A2", "A3", "A1+A3", "A2"}
    assert ec.SICHTEN["A2"]["ausgaenge"] == ["G1+RegelA2"]
    assert all(s["varianten"] == ["primary", "secondary"] for s in ec.SICHTEN.values())
    assert ec.SICHTEN["A1+A3"]["ausgaenge"] == ["strict", "fallback"]


def test_combi_sperren_und_zusatzanalysen():
    """Die Sperren des Stresstests; die Vorpruefung erkennt falsche Runs und
    einen fehlenden lokalen Client; Abstand und Vibrationszustand der
    Zusatzanalysen an einem kleinen Beispiel (Abstand zur vorigen
    Zielhandlung gleich welchen Sensors, feste Grenzen 4,5 s und 34 s)."""
    import pandas as pd
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import eval_combi as ec
    a = {"x": 1}
    gut = {"bestanden": True, "combi_manifest": a, "wiederholung_bytegleich": True}
    assert ec.hindernisse_oeffnung(a, a, gut, True, [ec.COMBI_TAG]) == []
    assert len(ec.hindernisse_oeffnung(a, None, gut, True, [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, {"x": 2}, gut, True, [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, None, True, [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, gut | {"bestanden": False}, True,
                                       [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, gut | {"combi_manifest": {"x": 2}}, True,
                                       [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, gut | {"wiederholung_bytegleich": False}, True,
                                       [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, gut, False, [ec.COMBI_TAG])) == 1
    assert len(ec.hindernisse_oeffnung(a, a, gut, True, ["holdout-gen-bereit"])) == 1
    # Vorpruefung und Konfiguration an Entwicklungsruns als Stellvertreter
    echt = (ec.COMBI, ec.ERWARTETE_RUNS)
    try:
        ec.COMBI, ec.ERWARTETE_RUNS = "E-W-B", ("run01", "run02", "run03", "run04")
        assert ec.vorpruefung() == []
        ec.ERWARTETE_RUNS = ("run01",)
        assert len(ec.vorpruefung()) == 1                 # andere Runs als erwartet
        ec.COMBI, ec.ERWARTETE_RUNS = "E-W-A", ("run01", "run02")
        assert ec.vorpruefung() and all("Long-Poll" in h for h in ec.vorpruefung())
    finally:
        ec.COMBI, ec.ERWARTETE_RUNS = echt
    assert ec.hat_lokalen_client("E-W-B", "run01") and not ec.hat_lokalen_client("E-W-A", "run01")
    # Zusatzanalysen 1 und 2
    s = 10**9

    def zeile(i, t, klasse, rolle="single", status="ok"):
        return {"condition": "X", "run": "r", "event_id": f"e{i}", "event_class": klasse,
                "event_role": rolle, "anchor_status": status, "anker_ns": str(int(t * s)),
                "t_rel_s": str(t), "ist_ziel": klasse in ("window_open", "window_close", "motion"),
                "klasse": klasse}
    anker = pd.DataFrame([
        zeile(1, 100.0, "window_open"),                   # erste Handlung
        zeile(2, 101.5, "shock_from_open", "onset"),      # Vibration beginnt
        zeile(3, 104.4, "motion"),                        # 4,4 s nach OPEN, anderer Sensor
        zeile(4, 108.9, "window_close"),                  # genau 4,5 s nach MOTION
        zeile(5, 133.6, "shock_from_open", "restore"),    # Vibration endet
        zeile(6, 142.9, "window_open"),                   # genau 34,0 s nach CLOSE
        zeile(7, 177.0, "motion"),                        # 34,1 s danach
    ])
    z = ec.zielereignisse(anker).set_index("event_id")
    assert list(z["abstand_gruppe"]) == ["erste Handlung", "unter 4,5 s", "4,5 bis 34 s",
                                         "4,5 bis 34 s", "ueber 34 s"]
    assert list(z["vibration_aktiv"]) == [False, True, True, False, False]
    assert z.loc["e3", "abstand_vorige_zielhandlung_s"] == 4.4


def test_combi_trockenlauf_und_ungeoeffnet():
    """Der Trockenlauf des Stresstest-Pfads besteht alle Pruefungen (unter
    anderem: Basistabellen bytegleich mit dem eingefrorenen Trockenlauf des
    Holdout-Pfads), gehoert zum aktuellen Code und hat nur Entwicklungsruns
    geladen. Solange E-COMBI nicht geoeffnet ist, gibt es keine Ausgabe."""
    import json
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import eval_combi as ec
    if not ec.PROTOKOLL_JSON.exists():
        ueberspringen("COMBI: Trockenlauf noch nicht gelaufen")
    aktuell = ec.combi_manifest(ec.sha256(HOLDOUT_DIR / "manifest.json"))
    assert json.loads(ec.COMBI_MANIFEST_JSON.read_text(encoding="utf-8")) == aktuell
    protokoll = json.loads(ec.PROTOKOLL_JSON.read_text(encoding="utf-8"))
    assert protokoll["bestanden"] and protokoll["wiederholung_bytegleich"]
    assert protokoll["combi_manifest"] == aktuell
    assert not {l.split("/")[0] for l in protokoll["laeufe"]} & NICHT_IM_ENTWICKLUNGSSATZ
    assert protokoll["ausgaben_sha256"] == ec.ausgaben_summen(ec.TROCKEN_DIR)
    pruefungen = rd(ec.TROCKEN_DIR / "pruefungen.csv")
    assert {z["pruefung"] for z in pruefungen} == {"K1", "K2", "K3a", "K3b", "K3c", "K4", "K5",
                                                   "K6", "K7", "K8"}
    assert all(z["bestanden"] == "True" for z in pruefungen)
    # dieselben neun Tabellen wie der eingefrorene Trockenlauf des Holdout-Pfads
    eingefroren = json.loads((HOLDOUT_DIR / "trockenlauf" / "protokoll.json").read_text(
        encoding="utf-8"))["ausgaben_sha256"]
    for name, summe in eingefroren.items():
        if name != "pruefungen.csv":
            assert protokoll["ausgaben_sha256"][name] == summe, name
    assert not {z["condition"] for z in rd(ec.TROCKEN_DIR / "laeufe.csv")} \
        & NICHT_IM_ENTWICKLUNGSSATZ
    if ec.OEFFNUNG_JSON.exists():
        erste = json.loads(ec.OEFFNUNG_JSON.read_text(encoding="utf-8"))
        assert erste["basis_manifest_sha256"] == aktuell["basis_manifest_sha256"]
    else:
        assert not [p for p in HOLDOUT_DIR.iterdir()
                    if p.name.startswith("combi") and p.name not in ("combi_trockenlauf",
                                                                     "combi_manifest.json")]


def test_combi_oeffnungspfad_mit_stellvertreter():
    """Der Zweig --oeffnen des Stresstest-Pfads mit E-W-B als Stellvertreter
    in einem temporaeren Verzeichnis: Sperren vor dem Laden, erste Oeffnung
    mit Zusatztabellen, bytegleiche Reproduktion, technischer Rerun. Weder
    E-COMBI noch der Holdout wird beruehrt."""
    import contextlib
    import io
    import json
    import tempfile
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import eval_combi as ec
    import eval_holdout as eh
    if not ec.PROTOKOLL_JSON.exists():
        ueberspringen("COMBI: Trockenlauf noch nicht gelaufen")
    echt_ec = {n: getattr(ec, n) for n in ("COMBI", "ERWARTETE_RUNS", "AUSGABE_WURZEL",
                                           "COMBI_DIR", "OEFFNUNG_JSON", "combi_manifest")}
    echt_eh = {n: getattr(eh, n) for n in ("git", "lade")}
    gespeichert = json.loads(ec.COMBI_MANIFEST_JSON.read_text(encoding="utf-8"))
    stellvertreter, runs = "E-W-B", ("run01", "run02", "run03", "run04")
    geladen = []

    def lade(bedingungen, konfiguration, mit_baselines):
        assert not set(bedingungen) & NICHT_IM_ENTWICKLUNGSSATZ
        geladen.append((tuple(bedingungen), mit_baselines))
        return echt_eh["lade"](bedingungen, konfiguration, mit_baselines)

    def lauf(*argumente, sauber=True):
        eh.git = lambda *a: ("" if sauber else " M datei") if a[0] == "status" else (
            "stellvertreter" if a[0] == "rev-parse" else ec.COMBI_TAG)
        alt = sys.argv
        sys.argv = ["eval_combi.py", *argumente]
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ec.main()
        finally:
            sys.argv = alt

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        ec.COMBI, ec.ERWARTETE_RUNS = stellvertreter, runs
        ec.AUSGABE_WURZEL, ec.COMBI_DIR = tmp, tmp / "combi"
        ec.OEFFNUNG_JSON = tmp / "combi" / "oeffnung.json"
        ec.combi_manifest = lambda basis_sha: gespeichert
        eh.lade = lade
        try:
            for fall in ({"sauber": False}, {"runs": ("run01",)}):
                ec.ERWARTETE_RUNS = fall.get("runs", runs)
                try:
                    lauf("--oeffnen", sauber=fall.get("sauber", True))
                    raise AssertionError(f"Oeffnen trotz Hindernis: {fall}")
                except SystemExit as e:
                    assert "bleibt zu" in str(e)
                assert not geladen and not (tmp / "combi").exists()
            ec.ERWARTETE_RUNS = runs
            lauf("--oeffnen")                              # erste Oeffnung
            erste = json.loads((tmp / "combi" / "oeffnung.json").read_text(encoding="utf-8"))
            assert erste["art"] == "erste Oeffnung" and erste["status"] == "abgeschlossen"
            assert erste["laeufe"] == [f"{stellvertreter}/{r}" for r in runs]
            erwartet = {"laeufe", "anker", "a1_roots", "a3_kandidaten", "a1a3_roots",
                        "a2_kandidaten", "kennzahlen", "klassen", "fehlalarme", "ziele",
                        "ziel_ausgaenge", "zusatz_abstand", "zusatz_vibration", "zusatz_r1",
                        "zusatz_b1", "zusatz_fusion_zuordnung", "zusatz_a3_folge"}
            assert {n.removesuffix(".csv") for n in erste["ausgaben_sha256"]} == erwartet
            lauf("--oeffnen")                              # Reproduktion, bytegleich
            zweite = json.loads((tmp / "combi_reproduktion" / "lauf.json").read_text(
                encoding="utf-8"))
            assert zweite["art"] == "Reproduktion"
            assert zweite["ausgaben_sha256"] == erste["ausgaben_sha256"]
            lauf("--oeffnen", "--technischer-rerun", "probe")
            dritte = json.loads((tmp / "combi_technischer_rerun_probe" / "lauf.json").read_text(
                encoding="utf-8"))
            assert dritte["art"] == "technischer Rerun"
            assert dritte["ausgaben_sha256"] == erste["ausgaben_sha256"]
            assert geladen == [((stellvertreter,), False)] * 3
            kz = {tuple(z[s] for s in ("sicht", "variante", "modell", "ausgang")): z
                  for z in rd(tmp / "combi" / "kennzahlen.csv")}
            assert len(kz) == 32 and not [k for k in kz if "G2" in k[3] or "G3" in k[3]]
            # die Zusatzanalysen zerlegen die Kennzahlen
            for name in ("zusatz_abstand", "zusatz_vibration"):
                summe = collections.Counter()
                for z in rd(tmp / "combi" / f"{name}.csv"):
                    summe[tuple(z[s] for s in ("sicht", "variante", "modell", "ausgang"))] += \
                        int(z["richtig"])
                assert all(summe[k] == int(z["alerts_richtig"]) for k, z in kz.items()), name
        finally:
            for n, wert in echt_ec.items():
                setattr(ec, n, wert)
            for n, wert in echt_eh.items():
                setattr(eh, n, wert)


def test_combi_eingefroren():
    """Der Stresstest ist eingefroren: Die Ergebnistabellen der ersten
    Oeffnung haben die Pruefsummen aus oeffnung.json und aus
    docs/problem_b_combi.md, der Lauf gehoert zum aktuellen Manifest und zum
    Code des Trockenlaufs. Liest nur die Ausgaben; nichts wird neu gerechnet."""
    import json
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "problem_b"))
    import eval_combi as ec
    if not ec.OEFFNUNG_JSON.exists():
        ueberspringen("COMBI: noch nicht geoeffnet")
    lauf = json.loads(ec.OEFFNUNG_JSON.read_text(encoding="utf-8"))
    assert lauf["art"] == "erste Oeffnung" and lauf["status"] == "abgeschlossen"
    assert lauf["laeufe"] == ["E-COMBI/run01"] and lauf["konfiguration"] == "B"
    assert lauf["basis_manifest_sha256"] == ec.sha256(HOLDOUT_DIR / "manifest.json")
    aktuell = ec.combi_manifest(lauf["basis_manifest_sha256"])
    assert lauf["code_sha256"] == aktuell["code_sha256"]
    summen = ec.ausgaben_summen(ec.COMBI_DIR)
    assert summen == lauf["ausgaben_sha256"] and len(summen) == 17
    assert summen["kennzahlen.csv"] == \
        "63c81e36f58b37b96355d66cec994388585b2076d9e7bf481b8820208f09e68c"
    doku = (Path(__file__).resolve().parents[1] / "docs" / "problem_b_combi.md").read_text(
        encoding="utf-8")
    assert all(summe in doku for summe in summen.values())
    laeufe = rd(ec.COMBI_DIR / "laeufe.csv")
    assert [(z["condition"], z["run"], z["konfiguration"]) for z in laeufe] == [
        ("E-COMBI", "run01", "B")]


def test_a3_latenz_sensitivitaet_aendert_nichts():
    """Die Driftvarianten der Latenz sind reine Sensitivitaet: V0 ist die
    Latenz der Zusammenfassung, und die Zahl der Alerts ist in jeder Variante
    dieselbe."""
    latenz = a3_tabelle("latenz_drift.csv")
    zusammen = {z["auswertung"]: z for z in a3_tabelle("zusammenfassung.csv")}
    for z in latenz:
        assert z["alerts"] == zusammen[z["auswertung"]]["alerts_richtig"]
        if z["variante"] == "V0":
            for s in ("latenz_median_s", "latenz_q90_s", "latenz_max_s"):
                assert float(z[s]) == float(zusammen[z["auswertung"]][s])


# ---------------------------------------------------------------------------
# Direktaufruf ohne pytest
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 13. E7-Bestaetigungslaeufe (FF2, R3 Option A, 21.10.2026)
# ---------------------------------------------------------------------------

def test_e7_bedingungen_ausgeschlossen():
    """E7-Bedingungen (utils.configs.E7_BEDINGUNGEN) durchlaufen nur die Stufen 0-3.
    Sie duerfen in keiner eingefrorenen FF1-Ausgabe stehen, und jede Stelle, die
    neue Ereignisbedingungen abweist oder den Entwicklungssatz abzaehlt, muss
    sie ausdruecklich kennen."""
    assert E7_BEDINGUNGEN and all(c.startswith("E-V-B") for c in E7_BEDINGUNGEN)
    assert not E7_BEDINGUNGEN & NICHT_IM_ENTWICKLUNGSSATZ
    import json
    ROOT = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(ROOT / "NEW_analysis_captures"))
    sys.path.insert(0, str(ROOT / "features"))
    sys.path.insert(0, str(ROOT / "prepare"))
    sys.path.insert(0, str(ROOT / "analysis_pipeline"))
    import analyze_events as ae
    import build_windows as bw
    import build_zigbee_ground_truth as bz
    import build_eval_reference as be
    import helper_clock_drift as hc
    assert E7_BEDINGUNGEN <= set(ae.AUSGESCHLOSSEN) and not E7_BEDINGUNGEN & ae.ENTWICKLUNGSSATZ
    assert E7_BEDINGUNGEN <= set(bw.AUSGESCHLOSSEN) and not E7_BEDINGUNGEN & bw.ENTWICKLUNG_EREIGNIS
    assert E7_BEDINGUNGEN <= bz.ABNAHME_AUSSCHLUSS
    assert E7_BEDINGUNGEN <= be.ZIGBEE_REFERENZ
    assert E7_BEDINGUNGEN <= set(hc.NICHT_IM_ENTWICKLUNGSSATZ)
    # eingefrorene Ausgaben: nirgends eine E7-Bedingung
    for datei in (KANDIDATEN_ROH, KANDIDATEN_GT, FEATURES_DIR / "_windows" / "windows.csv",
                  FEATURES_DIR / "_folds" / "folds.csv",
                  FEATURES_DIR.parent / "analysis_new" / "events" / "events_anker.csv",
                  FEATURES_DIR.parent / "problem_b" / "a3" / "kandidaten_runs.csv",
                  FEATURES_DIR.parent / "problem_b" / "dedup" / "meldungen.csv"):
        if datei.exists():
            assert not {r["condition"] for r in rd(datei)} & E7_BEDINGUNGEN, datei.name
    manifest = json.loads((HOLDOUT_DIR / "manifest.json").read_text(encoding="utf-8"))
    for a in manifest["artefakte"]:
        assert not {r.split("/")[0] for r in a["trainingsruns"]} & E7_BEDINGUNGEN
    # Thesis-Zahlen und Referenz-Helper filtern E7 heraus
    quelle = (ROOT / "analysis_pipeline" / "make_thesis_numbers.py").read_text(encoding="utf-8")
    assert "E7_BEDINGUNGEN" in quelle
    quelle = (ROOT / "analysis_pipeline" / "prepare" / "helper_eval_reference.py").read_text(encoding="utf-8")
    assert "ZIGBEE_REFERENZ" in quelle


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_")]
    fehler = uebersprungen = 0
    for name, func in tests:
        try:
            func()
            print(f"  OK    {name}")
        except Uebersprungen as e:
            uebersprungen += 1
            print(f"  SKIP  {name}: {e}")
        except AssertionError as e:
            fehler += 1
            print(f"  FEHL  {name}: {e}")
        except Exception as e:
            fehler += 1
            print(f"  FEHL  {name}: {type(e).__name__}: {e}")
    print(f"\n{len(tests) - fehler - uebersprungen}/{len(tests)} bestanden, "
          f"{uebersprungen} uebersprungen, {fehler} fehlgeschlagen")
    raise SystemExit(1 if fehler else 0)
