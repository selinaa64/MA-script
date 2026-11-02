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
`02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_zigbee_ground_truth.md`).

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
python analysis_pipeline/extract_metadata/check_capture_meta.py   # QC Stufe 0
python tests/test_invarianten.py              # Invariantentests (auch: pytest tests/)
```

Die Stufen ab 5 (Verkehrsanalyse, Problem A, Problem B, Finalisierung, Nachauswertung) sind eingefroren und werden einzeln aufgerufen; Reihenfolge und Vorbedingungen in `../MASTERARBEIT_PIPELINE_VERSTEHEN.md` Abschnitt 4 C–D:

```bash
python NEW_analysis_captures/analyze_baseline.py      # Bezug (baseline_bezug.json)
python NEW_analysis_captures/analyze_events.py        # Ankertabelle
python features/build_windows.py; python features/build_features.py; python features/make_feature_set.py
python models/build_folds.py; python models/fold_bezug.py; python models/train_eval.py
python models/train_eval.py --variante kern+abstand --sichten a1   # Hauptvariante (ebenso kern+history, kern+abstand+history)
python models/robustheit.py
python problem_b/build_candidates.py; python problem_b/eval_candidates.py; python problem_b/classify_candidates.py; python problem_b/dedup_eval.py
python problem_b/build_candidates_a2.py; python problem_b/eval_a2.py
python problem_b/build_candidates_a3.py; python problem_b/eval_a3.py
python problem_b/fusion_a1a3.py; python problem_b/fusion_a1a2.py
python problem_b/train_final.py; python problem_b/live_modell.py --export; python problem_b/replay_test.py; python problem_b/train_final_holdout.py
# eval_holdout.py / eval_combi.py: GEN und COMBI sind einmalig geöffnet, nie erneut ausführen
python ff1_auswertung/ff1_zustand_haltezeit.py; python ff1_auswertung/ff1_stufen.py; python ff1_auswertung/ff1_positionen.py; python ff1_auswertung/ff1_sensitivitaet.py; python ff1_auswertung/ff1_haltezeit5.py
python ff1_auswertung/test_ff1_auswertung.py          # 14 Tests
```

`analysis_pipeline/make_thesis_numbers.py` schreibt `zahlen.tex` nur aus den Stufen 0–4a und der Drift-QC; Problem-B-, Holdout- und FF1-Auswertungszahlen transportiert es nicht (Option `--alte-behalten` übernimmt archivierte Makros unberechnet).

## Prüfungen der Stufen 0–3

Jede Stufe hat einen Helper unter `analysis_pipeline/`, der nichts schreibt
und mit „Alle Invarianten erfüllt" enden muss (`run_pipeline.py --pruefen` führt
zusätzlich `check_capture_meta.py`, `helper_analysis.py`, `extract_fields/helper.py`,
`helper_clock_drift.py` und `tests/test_invarianten.py` (59 Tests) aus):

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
erhalten blieb `docs/evt-old/IDS_Projekt_Anmerkungen.md` (Messbefunde). Die
Stufen-Notizen `analysis_pipeline/**/notes*.md` (Stand 32 Runs) wurden am
22.10.2026 durch `docs/PIPELINE_KONSEQUENZEN_K1-K36.md` ersetzt; aktuelle
Zahlen stehen in `docs/selina_notes_pipeline.md` und den Helpern.

## Grundsätze

- **`E-V-B` sind E7-Bestätigungsläufe (FF2, 21.10.2026, R3 Option A):** sie liegen
  unter `dataset/events/`, durchlaufen nur die Stufen 0–3 (Referenz aus dem
  entschlüsselten Zigbee-Verkehr, `prepare/build_eval_reference.ZIGBEE_REFERENZ`)
  und sind über `utils/configs.E7_BEDINGUNGEN` aus Analyse, Fensterbildung,
  Modellen, Prüfungen und Thesis-Zahlen ausgeschlossen. Auswertung nur durch
  `03_IDS/scripts/run_e7.py` (Test: `test_e7_bedingungen_ausgeschlossen`).
  Stand 30.10.2026: `run01` (22.10.) ist durch die Stufen 0–4a gelaufen
  (`run_index.csv` 46 Runs); `run03` (29.10.) liegt nur im Datensatz und
  muss noch durch `python run_pipeline.py` (dann 47 Runs, 94 Dateien).
  Stufe 3b liest je Run beide Long-Poll-Dateien (`longpoll_events.jsonl`,
  `longpoll_events_erneuert.jsonl`); die erneuerte Datei von `run01` enthält
  seit dem 29.10. den vollständigen Log des bis 27.10. weitergelaufenen
  Clients, Zeilen außerhalb des Gültigkeitsfensters tragen
  `in_valid_window=False`.
- **`E-W-B-GEN` ist Holdout**: durchläuft Aufbereitung und Ground Truth, ist
  in allen Entwurfs- und Validierungsschritten ausgeschlossen und wird genau
  einmal am Ende ausgewertet.
- **Alle Zahlen der Arbeit stammen aus Artefakten** unter `pipeline_output/`
  bzw. `pipeline_output/thesis/zahlen.tex`. Keine Zahl wird aus einer Konsole
  abgeschrieben.
- **Ground Truth ist nie Teil des Erkennungspfads.** Das gilt für Labels,
  Long-Poll, die entschlüsselte Zigbee-Referenz und den Netzwerkschlüssel.
  Ebenso darf `zbee_nwk_cmd_id` nie Merkmal sein.
