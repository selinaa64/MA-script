# Pipeline `02_BL_events` — Ausführung und Reproduktion

Voraussetzungen: Python 3.12 mit `pip install -r requirements.txt`,
Wireshark-Werkzeuge (`tshark`, `capinfos`) im PATH. Aufruf **aus diesem
Ordner** (`02_BL_events/`). Eingaben liegen unveränderlich in `dataset/`,
alle Ausgaben entstehen unter `pipeline_output/`.

## Reihenfolge eines vollständigen Laufs

```bash
python extract_fields/extract_metadata.py     # 0  capture_meta.csv (wird neu geschrieben, idempotent)
python extract_fields/extract_packets.py      # 1  Paket-CSVs (überspringt Vorhandenes)
python prepare/build_run_index.py             # 2a Gültigkeitsfenster je Run
python prepare/build_prepared_packets.py      # 2b sortieren, beschneiden, indizieren
python prepare/build_ground_truth.py          # 3a manuelle Labels
python prepare/build_api_ground_truth.py      # 3b Long-Poll-Referenz
python prepare/build_eval_reference.py        # 3c Bewertungsreferenz (Join)
python prepare/build_busy_intervals.py        # 3d Sperrintervalle
python analysis/analyze_traffic.py            # 4a Verkehrskennzahlen
python features/build_windows.py              # 5a Fensterliste
python features/build_features.py             # 5b Merkmalsmatrix (dauert, B-LONG!)
python features/make_feature_set.py           # 5c die sechs Feature-Sets
python models/train_eval.py                   # 6  Metriken aller Sets
python models/invarianz_experiment.py         # 7a train B/D -> test A/C
python models/anker_validierung.py            # 7b Label- vs. Frame-Anker
python models/klassifikator_5klassen.py       # 7c Variante B (mit none)
python models/train_final_model.py            # 8a finales Modell
python models/online_klassifikator.py \
    pipeline_output/prepared/zigbee/E-W-B-GEN/run01/E-W-B-GEN_run01_ZIGBEE.csv \
    dataset/generalization/E-W-B-GEN/run01/labels.csv   # 8b Live-PoC am GEN-Holdout
python models/e2e_angreifer_eval.py                     # 8c End-to-End Ereignisebene (Baseline)
python models/e2e_angreifer_eval.py --segmentierung kandidaten   # 8c verbesserte Segmentierung
python analysis/make_thesis_numbers.py        # 9  LaTeX-Makros (zahlen.tex)
python check_capture_meta.py                  # QC Stufe 0
python tests/test_invarianten.py              # Invariantentests (auch: pytest tests/)
```

## Live-Tracking (`models/live_tracker.py`)

Der eingefrorene Erkennungspfad als Strom-Zustandsmaschine: Frames rein,
Ereigniszeilen raus („Aktivität erkannt" sofort, Klassifikation ~35 s
später). Replay: `python models/live_tracker.py <prepared_zigbee.csv>`
(optional `--echtzeit`, `--log <jsonl>`). Live vom Raspberry (ein Leser am
Sniffer, Strom verzweigt in pcap-Sicherung + Feldzeilen):

```bash
ssh pi@192.168.4.1 "dumpcap -i nrf802154 -w - | tee /home/pi/capture/LIVE_ZIGBEE.pcap | tshark -i - -l -T fields -E separator=, -e frame.time_epoch -e frame.len -e wpan.src16 -e wpan.frame_type -e zbee.sec.counter" | python models/live_tracker.py - --log pipeline_output/evaluation/live_log.jsonl
```

Die Strom-Segmentierung ist per Test gegen die Batch-Funktion abgesichert
(`test_live_tracker_strom_gleich_batch`).

## Eingefrorener Stand (18.09.2026, Git-Tag `freeze-angreifer-v2`)

Live-Tool-Standard ist die kandidatenbasierte Segmentierung inkl.
K29-Retransmission-Dedup (`online_klassifikator.py`; `--segmentierung
baseline40` nur für Vergleiche). v2 ersetzt v1 nach einem Live-Befund
(Geister-Kandidat durch doppelt gesendete Rückstellung, siehe
`E2E_Angreifer_Evaluation.md`); E2E-Kennzahlen unverändert. Modell, Merkmale
und Schwellen sind fixiert; der finale End-to-End-Test erfolgt auf einer
neuen, nie gesehenen Aufnahme.

## Grundsätze

- **Merkmalsberechnung nur in `features/zigbee_merkmale.py`** — Training,
  Validierungsexperimente und Online-Klassifikator importieren dieselbe
  Funktion und dieselbe Spaltenliste `A_ZB_SPALTEN`.
- **`E-W-B-GEN` ist Holdout**: durchläuft die Aufbereitung, ist ab Stufe 5c
  überall ausgeschlossen und wird genau einmal am Ende ausgewertet.
- **Alle Zahlen der Arbeit stammen aus Artefakten** unter
  `pipeline_output/evaluation/` bzw. `pipeline_output/thesis/zahlen.tex` —
  keine Zahl aus einer Konsole abschreiben.
- Ground Truth (Labels, Long-Poll, Netzwerkschlüssel) ist nie Teil des
  Erkennungspfads; Details in `Gesamtdokumentation.md`.

## Audit

Methodisches Audit vom 17.09.2026 mit Findings und Prioritäten:
`Audit_Pipeline_2026-09-17.md`. Die dort als P0/P1 markierten Punkte
(Heartbeat-Filter, Artefakt-Ausgaben, Schema-Parität, dedupliziertes
Feature-Modul) sind seit dem 17.09.2026 umgesetzt.
