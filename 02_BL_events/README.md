# Pipeline `02_BL_events` — Ausführung und Reproduktion

Voraussetzungen: Python 3.12 mit `pip install -r requirements.txt`,
Wireshark-Werkzeuge (`tshark`, `capinfos`) im PATH und die beiden
Wireshark-Profile aus dem nächsten Abschnitt. Aufruf **aus diesem Ordner**
(`02_BL_events/`). Eingaben liegen unveränderlich in `dataset/`, alle
Ausgaben entstehen unter `pipeline_output/`.

## Wireshark-Profile (außerhalb des Repos)

| Profil | Inhalt | benutzt von |
|---|---|---|
| `angreifer` | Kopie des Standardprofils (gleiche Decode-As-Regeln), **ohne** `zigbee_pc_keys` | `extract_fields/extract_packets.py` (Stufe 1) |
| `zigbee_gt` | Kopie des Standardprofils **mit** Zigbee-Netzwerkschlüssel | nur `prepare/build_zigbee_ground_truth.py` (anderes Profil über `ZIGBEE_GT_PROFILE`) |

Der Schlüssel liegt ausschließlich in `%APPDATA%\Wireshark\profiles\zigbee_gt\`,
nie im Repo, in Ausgabedateien oder in der Arbeit. Das Standardprofil enthält
ihn nicht mehr. Stufe 1 enthält damit genau, was ein passiver Angreifer sieht.
Mit Schlüssel wäre nur `zbee_nwk_cmd_id` befüllt; alle anderen Felder sind
identisch. Das ist geprüft, siehe
`analysis_pipeline/prepare/notes_zigbee_ground_truth.md`.

## Reihenfolge eines vollständigen Laufs

Alles in einem Aufruf. Bricht beim ersten fehlerhaften Schritt ab.

```bash
python run_pipeline.py                 # alle Schritte
python run_pipeline.py --pruefen       # danach alle Helper und Tests
python run_pipeline.py --ab 3a         # ab einem Schritt, z. B. nach neuen Labels
python run_pipeline.py --nur-pruefen   # nur Helper und Tests
```

Die Schritte einzeln:

```bash
python extract_fields/extract_metadata.py     # 0  capture_meta.csv (wird neu geschrieben, idempotent)
python extract_fields/extract_packets.py      # 1  Paket-CSVs, Profil "angreifer" (überspringt, was zum Manifest passt)
python prepare/build_run_index.py             # 2a Gültigkeitsfenster je Run
python prepare/build_prepared_packets.py      # 2b sortieren, beschneiden, indizieren
python prepare/build_ground_truth.py          # 3a manuelle Labels
python prepare/build_api_ground_truth.py      # 3b Long-Poll-Referenz (B/D)
python prepare/build_zigbee_ground_truth.py   # 3b' entschlüsselte Zigbee-Referenz, Profil "zigbee_gt"
python prepare/build_eval_reference.py        # 3c Bewertungsreferenz: API, wo vorhanden, sonst Zigbee
python prepare/build_busy_intervals.py        # 3d Sperrintervalle inkl. sniffer_loss
python analysis_pipeline/analyze_traffic.py   # 4a Verkehrskennzahlen
# 5 ff. Merkmale und Modelle: Neuaufbau in features/ und models/ (noch leer)
python analysis_pipeline/extract_metadata/check_capture_meta.py   # QC Stufe 0
python tests/test_invarianten.py              # Invariantentests (auch: pytest tests/)
```

`analysis_pipeline/make_thesis_numbers.py` erst wieder gegen die
Thesis-`zahlen.tex` laufen lassen, wenn die neue Pipeline Ergebnisse
erzeugt hat. Vorher fehlen Makros.

## Prüfungen der Stufen 0–3

Jede Stufe hat einen Helper unter `analysis_pipeline/`, der nichts schreibt
und mit „Alle Invarianten erfüllt" enden muss. Vor dem Bau neuer Fenster
müssen alle grün sein:

```bash
python analysis_pipeline/prepare/helper_run_index.py
python analysis_pipeline/prepare/helper_prepared_packets.py
python analysis_pipeline/prepare/helper_ground_truth.py
python analysis_pipeline/prepare/helper_zigbee_ground_truth.py   # Abnahme Zigbee gegen API
python analysis_pipeline/prepare/helper_eval_reference.py
python analysis_pipeline/prepare/helper_busy_intervals.py
```

## Archiv (wird nicht mehr ausgeführt)

Die alte Pipeline ab Stufe 5 (Stand `freeze-angreifer-v2`, 18.09.2026)
liegt in `_features/` und `_models/`, ihre Ausgaben in
`pipeline_output/_features`, `_models`, `_evaluation` und `_analysis`. Die
zugehörigen Tests liegen in `tests/archiv_test_invarianten_v01.py`. Der
Dateiname hat bewusst kein `test_`-Präfix, damit pytest sie nicht
einsammelt, denn sie importieren aus den Archivordnern. Die Zigbee-Dateien
der Stufen 1/2 aus der Extraktion mit Schlüssel liegen unter
`pipeline_output/_archiv/`. Die alte Dokumentation (Audit vom 17.09.2026,
Gesamtdokumentation, Feature- und IDS-Entwürfe) wurde am 21.10.2026 gelöscht
und ist nur noch in der Git-Historie (`docs/evt-old/` bis Commit efc680a);
erhalten blieb `docs/evt-old/IDS_Projekt_Anmerkungen.md` (Messbefunde).

## Grundsätze

- **`E-V-B` sind E7-Bestätigungsläufe (FF2, 21.10.2026, R3 Option A):** sie liegen
  unter `dataset/events/`, durchlaufen nur die Stufen 0–3 (Referenz aus dem
  entschlüsselten Zigbee-Verkehr, `prepare/build_eval_reference.ZIGBEE_REFERENZ`)
  und sind über `utils/configs.E7_BEDINGUNGEN` aus Analyse, Fensterbildung,
  Modellen, Prüfungen und Thesis-Zahlen ausgeschlossen. Auswertung nur durch
  `03_IDS/scripts/run_e7.py` (Test: `test_e7_bedingungen_ausgeschlossen`).
- **`E-W-B-GEN` ist Holdout**: durchläuft Aufbereitung und Ground Truth, ist
  in allen Entwurfs- und Validierungsschritten ausgeschlossen und wird genau
  einmal am Ende ausgewertet.
- **Alle Zahlen der Arbeit stammen aus Artefakten** unter `pipeline_output/`
  bzw. `pipeline_output/thesis/zahlen.tex`. Keine Zahl wird aus einer Konsole
  abgeschrieben.
- **Ground Truth ist nie Teil des Erkennungspfads.** Das gilt für Labels,
  Long-Poll, die entschlüsselte Zigbee-Referenz und den Netzwerkschlüssel.
  Ebenso darf `zbee_nwk_cmd_id` nie Merkmal sein.
