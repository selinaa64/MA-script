from pathlib import Path


# =============================================================================
# PROJEKTPFADE
# =============================================================================

# config.py liegt unter:
# 02_BL_events/utils/config.py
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

# Bewusst außerhalb von OneDrive:
#
# Die extrahierten Paketdaten können schnell mehrere hundert MB groß werden.
# Würden sie innerhalb des Projekts/OneDrive erzeugt, würde OneDrive jede
# Änderung synchronisieren und könnte während Schreibvorgängen zusätzlich
# Probleme verursachen.
#
# Diesen Pfad einmal passend zum Rechner setzen.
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
# Stufe 3: Feature-Datensätze
# -------------------------------------------------------------------------
#
# Ab hier werden Ergebnisse versioniert.
#
# Beispiel:
#
# features/
# ├── event_v01/
# │   ├── features.csv
# │   └── manifest.json
# │
# └── event_v02/
#     ├── features.csv
#     └── manifest.json
#
# In manifest.json sollte später dokumentiert werden:
# - verwendete Features
# - Fensterdefinition
# - verwendete Runs
# - Filter/Ablationen
# - weitere Parameter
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
# Beispiele:
# - stage1_check.csv
# - Vergleich capinfos packet_count vs. Extraktion
# - Frame-Counter-Lücken
# - Zeitabdeckung ETH0/Zigbee
QC_DIR = OUTPUT_ROOT / "qc"


# -------------------------------------------------------------------------
# Modelle
# -------------------------------------------------------------------------
#
# Ebenfalls nach Feature-/Dataset-Version strukturieren:
#
# models/
# └── event_v01/
#     ├── random_forest/
#     ├── svm/
#     └── ...
MODELS_DIR = OUTPUT_ROOT / "models"


# -------------------------------------------------------------------------
# Evaluation
# -------------------------------------------------------------------------
#
# Analog zur verwendeten Dataset-Version strukturieren.
#
# evaluation/
# └── event_v01/
#     ├── metrics.csv
#     ├── predictions.csv
#     └── ...
EVALUATION_DIR = OUTPUT_ROOT / "evaluation"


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
LOGS_DIR = OUTPUT_ROOT / "logs"


# =============================================================================
# VERZEICHNISSE
# =============================================================================

def ensure_dirs() -> None:
    """
    Legt die benötigten Ausgabeordner an.

    Wird bewusst aus main() eines Skripts aufgerufen und NICHT bereits
    beim Import von config.py.

    Dadurch hat

        from utils.config import DATASET_ROOT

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

        FEATURES_DIR,
        QC_DIR,
        MODELS_DIR,
        EVALUATION_DIR,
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