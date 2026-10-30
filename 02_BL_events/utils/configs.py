from pathlib import Path


# =============================================================================
# PROJEKTPFADE
# =============================================================================

# configs.py liegt unter:
# 02_BL_events/utils/configs.py
#
# -> parents[1] = 02_BL_events
# 02_BL_events/
PROJECT_ROOT = Path(__file__).resolve().parents[1]


# =============================================================================
# EINGABEDATEN
# =============================================================================

# WICHTIGE REGEL:
# dataset/ enthält ausschließlich die unveränderten Rohdaten.
# Die Pipeline liest aus diesem Ordner, schreibt aber NIEMALS hinein.
DATASET_ROOT = PROJECT_ROOT / "dataset"


# =============================================================================
# PIPELINE-AUSGABEN
# =============================================================================

# Alle Ausgaben der Pipeline. Darf nie innerhalb von dataset/ liegen
# (validate_paths prüft das).
OUTPUT_ROOT = PROJECT_ROOT / "pipeline_output"


# -------------------------------------------------------------------------
# Metadaten
# -------------------------------------------------------------------------
#
# Beschreibt die Eingabedateien:
# - Dateiformat
# - Encapsulation
# - Hash
# - Paketzahl
# - Aufnahmedauer
# - Zeitbereich
#
# Keine ML-Features und keine Prüfergebnisse.
EXTRACTED_DIR = OUTPUT_ROOT / "extracted"
METADATA_DIR = EXTRACTED_DIR / "metadata"

CAPTURE_META_CSV = METADATA_DIR / "capture_meta.csv"

# -------------------------------------------------------------------------
# Stufe 1: Paketextraktion
# -------------------------------------------------------------------------
#
# Nicht "raw", da die eigentlichen Rohdaten die PCAP-Dateien in dataset/
# sind. Hier liegen bereits durch tshark extrahierte Paketdaten.


EXTRACTED_ETH_DIR = EXTRACTED_DIR / "eth"
EXTRACTED_ZIGBEE_DIR = EXTRACTED_DIR / "zigbee"

EXTRACTION_MANIFEST_CSV = METADATA_DIR / "extraction_manifest.csv"

# -------------------------------------------------------------------------
# Stufe 2: Aufbereitete Paketdaten
# -------------------------------------------------------------------------
PREPARED_DIR = OUTPUT_ROOT / "prepared"

PREPARED_ETH_DIR = PREPARED_DIR / "eth"
PREPARED_ZIGBEE_DIR = PREPARED_DIR / "zigbee"


# -------------------------------------------------------------------------
# Verkehrsanalysen
# -------------------------------------------------------------------------
#
# analysis/      traffic_volume.csv aus analyze_traffic.py (Schritt 4a).
#                Die Archiv-Skripte analysis_pipeline/_analyze_*.py
#                schreiben ihre *.json ebenfalls hierhin.
# analysis_new/  baseline/ (analyze_baseline.py) und events/
#                (analyze_events.py), z. B. events/events_anker.csv.
ANALYSIS_DIR = OUTPUT_ROOT / "analysis"
ANALYSIS_NEW_DIR = OUTPUT_ROOT / "analysis_new"


# -------------------------------------------------------------------------
# Stufe 5: Feature-Datensätze
# -------------------------------------------------------------------------
#
# Zwischenstufen mit Unterstrich, danach ein Ordner je Feature-Set:
#
# features/
# ├── _windows/          windows.csv (build_windows.py)
# ├── _roh/              merkmale_roh.csv (build_features.py)
# ├── _folds/            Falten und Kandidatenbezug (build_folds.py, fold_bezug.py)
# └── <sicht>_<konfig>/  z. B. a1_A, a2_pooled, fusion_a1a3_pooled_BD
#     ├── features.csv   (make_feature_set.py)
#     ├── fenster.csv
#     └── manifest.json
FEATURES_DIR = OUTPUT_ROOT / "features"


# -------------------------------------------------------------------------
# Quality Control
# -------------------------------------------------------------------------
#
# Abgrenzung zu metadata:
#
# metadata = Was liegt als Eingabe vor?
# qc       = Sind die erzeugten Daten korrekt/plausibel?
#
# Unterordner: windows/, features/, feature_sets/, folds/, clock_drift/
QC_DIR = OUTPUT_ROOT / "qc"


# -------------------------------------------------------------------------
# Modelle
# -------------------------------------------------------------------------
#
# Derzeit leer. Nur Archiv-Skripte (_models/,
# tests/archiv_test_invarianten_v01.py) benutzen den Pfad. Problem A
# speichert keine Modelle; die Problem-B-Artefakte liegen unter
# problem_b/live_modell/ (train_final.py) und holdout/artefakte/
# (train_final_holdout.py).
MODELS_DIR = OUTPUT_ROOT / "models"


# -------------------------------------------------------------------------
# Evaluation
# -------------------------------------------------------------------------
#
# evaluation/
# └── problem_a/         train_eval.py, robustheit.py
#     ├── metriken_*.csv, konfusion.csv, vorhersagen.csv, lauf.json
#     ├── ablation_*/
#     └── robustheit/
EVALUATION_DIR = OUTPUT_ROOT / "evaluation"


# -------------------------------------------------------------------------
# Problem B und Holdout
# -------------------------------------------------------------------------
#
# problem_b/  Kandidatenströme, Auswertungen und Live-Modell
#             (Entwicklungssatz).
# holdout/    Holdout E-W-B-GEN und Stresstest E-COMBI: Manifest,
#             Artefakte, Trockenläufe, Ergebnisse. Eingefroren.
PROBLEM_B_DIR = OUTPUT_ROOT / "problem_b"
HOLDOUT_DIR = OUTPUT_ROOT / "holdout"


# -------------------------------------------------------------------------
# Thesis
# -------------------------------------------------------------------------
#
# zahlen.tex: LaTeX-Makros aus make_thesis_numbers.py
THESIS_DIR = OUTPUT_ROOT / "thesis"


# -------------------------------------------------------------------------
# Laufprotokolle
# -------------------------------------------------------------------------
#
# Für:
# - tshark stderr
# - Fehlermeldungen
# - Laufprotokolle
#
# Damit QC-Ergebnisse und technische Logs getrennt bleiben.
# Derzeit von keinem Skript benutzt, logs/ ist leer.
LOGS_DIR = OUTPUT_ROOT / "logs"


# =============================================================================
# VERZEICHNISSE
# =============================================================================

def ensure_dirs() -> None:
    """
    Legt die benötigten Ausgabeordner an.

    Wird bewusst aus main() eines Skripts aufgerufen und NICHT bereits
    beim Import von configs.py.

    Dadurch hat

        from utils.configs import DATASET_ROOT

    keine Nebenwirkungen auf das Dateisystem.
    """

    directories = (
        METADATA_DIR,

        EXTRACTED_DIR,
        EXTRACTED_ETH_DIR,
        EXTRACTED_ZIGBEE_DIR,

        PREPARED_DIR,
        PREPARED_ETH_DIR,
        PREPARED_ZIGBEE_DIR,

        ANALYSIS_DIR,
        ANALYSIS_NEW_DIR,

        FEATURES_DIR,
        QC_DIR,
        MODELS_DIR,
        EVALUATION_DIR,

        PROBLEM_B_DIR,
        HOLDOUT_DIR,
        THESIS_DIR,

        LOGS_DIR,
    )

    for directory in directories:
        directory.mkdir(
            parents=True,
            exist_ok=True,
        )


# =============================================================================
# KONFIGURATION PRÜFEN
# =============================================================================

def validate_paths() -> None:
    """
    Prüft, ob die erwarteten Eingabedaten vorhanden sind.

    Ausgabeordner dürfen fehlen, da ensure_dirs() sie anlegt.
    """

    if not DATASET_ROOT.is_dir():
        raise SystemExit(
            f"Datensatz nicht gefunden:\n{DATASET_ROOT}"
        )

    # Zusätzliche Absicherung:
    # Die Pipeline-Ausgaben dürfen niemals innerhalb von dataset/ liegen.
    try:
        OUTPUT_ROOT.resolve().relative_to(DATASET_ROOT.resolve())
    except ValueError:
        pass
    else:
        raise SystemExit(
            "Ungültige Konfiguration: OUTPUT_ROOT liegt innerhalb "
            "von DATASET_ROOT.\n"
            "Die Pipeline darf niemals in die Rohdaten schreiben."
        )


# =============================================================================
# E7-BESTAETIGUNGSLAEUFE (FF2), R3 Option A, 21.10.2026
# =============================================================================
#
# Bedingungen der kontrollierten E7-Laeufe (Abonnementverfall, Konfiguration B).
# Sie liegen wie Ereignisaufnahmen unter dataset/events/<condition>/<run>/ und
# durchlaufen nur die Stufen 0-3 (Extraktion, Aufbereitung, Referenz). Aus jeder
# FF1-Analyse, Fensterbildung, Modellierung, Pruefung und aus den Thesis-Zahlen
# des FF1-Datensatzes sind sie ausgeschlossen; ihre Referenz wird aus dem
# entschluesselten Zigbee-Verkehr gebildet (prepare/build_eval_reference.py),
# weil die API-Zustellung im Verfall gerade fehlt. Ausgewertet werden sie
# ausschliesslich von 03_IDS/scripts/run_e7.py ueber problem_b/eval_holdout.
# E-V-B-PROBE: Probeordner fuer Trocken-/Probelaeufe der Skripte, nie als E7 ausgewertet.
E7_BEDINGUNGEN = frozenset({"E-V-B", "E-V-B-PROBE"})


# =============================================================================
# ROLLEN DER AUFNAHMEN (einheitliche Definition, 27.10.2026)
# =============================================================================
#
# Jede Kennzahl der Arbeit braucht eine eindeutige Bezugsmenge. Die Rollen sind
# hier EINMAL definiert; Analysen, FF1-Nachauswertungen, IDS und Thesis-Zahlen
# lesen sie von hier (ff1_auswertung/ff1_gemeinsam.py, 03_IDS/ids/konfig.py
# pruefen ihre lokale Kopie gegen diese Definition).
#   Entwicklung   13 Baselines (B-*) und 30 Ereignisruns E-{W,M,S}-{A,B,C,D}
#                 (43 Runs): Analyse, Merkmale, Modelle, Faltenstabilitaet
#   Holdout       E-W-B-GEN, genau einmal ausgewertet (problem_b_gen.md)
#   Stresstest    E-COMBI, Ueberlagerungen (problem_b_combi.md)
#   E7            E-V-B (Abonnementverfall, FF2); E-V-B-PROBE nie ausgewertet
#   Gesamt        alle Runs in run_index.csv; make_thesis_numbers.py laesst E7
#                 schon beim Einlesen weg (FF1-Datensatz = Gesamt ohne E7)
HOLDOUT_BEDINGUNGEN = frozenset({"E-W-B-GEN"})
STRESSTEST_BEDINGUNGEN = frozenset({"E-COMBI"})
NICHT_ENTWICKLUNG = frozenset(HOLDOUT_BEDINGUNGEN | STRESSTEST_BEDINGUNGEN | E7_BEDINGUNGEN)


def ist_entwicklung(condition: str) -> bool:
    """True fuer die 43 Entwicklungsruns (Baselines und Ereignisruns)."""
    return condition not in NICHT_ENTWICKLUNG


def datensatzrolle(condition: str) -> str:
    """Rolle einer Bedingung: entwicklung_baseline, entwicklung_ereignis,
    holdout, stresstest, e7, e7_probe."""
    if condition in HOLDOUT_BEDINGUNGEN:
        return "holdout"
    if condition in STRESSTEST_BEDINGUNGEN:
        return "stresstest"
    if condition == "E-V-B-PROBE":
        return "e7_probe"
    if condition in E7_BEDINGUNGEN:
        return "e7"
    return "entwicklung_baseline" if condition.startswith("B-") else "entwicklung_ereignis"
