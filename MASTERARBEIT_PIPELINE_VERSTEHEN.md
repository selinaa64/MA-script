# MASTERARBEIT_PIPELINE_VERSTEHEN – Implementierung von FF1 und FF2 vollständig erklärt (Stand 21.10.2026)

Zweck: Dieses Dokument rekonstruiert das Repository `MA-script` so, dass jedes Skript, jede Datei und jede Zahl der Masterarbeit eingeordnet werden kann. Es ersetzt keine Ergebnisdatei; jede Zahl ist mit ihrer Quelle im Repo angegeben. Die Forschungsnachweise stehen in `MASTERARBEIT_FF_NACHWEISE.md`, der Plan in `MASTERARBEIT_RESTPLAN.md`.

Grundlage: AST-Dump aller aktiven Skripte (Docstrings, Funktionen, Konstanten, Pfade), Lesen der Kernmodule, Ausführen der drei Testsammlungen am 21.10.2026 (`tests/test_invarianten.py` 58/58, `ff1_auswertung/test_ff1_auswertung.py` 14/14, `03_IDS/tests/test_ids.py` 6/6, alle grün) und Nachverfolgen eines realen Ereignisses durch alle Stufen.

**Statuslegende für Skripte**

| Status | Bedeutung |
|---|---|
| eingefroren | aktiver Hauptpfad von FF1; Ergebnisse fixiert (Tag `event-classifier-abgeschlossen`, 06.10.2026); wird nicht mehr verändert |
| aktiv | läuft und wird noch ergänzt (03_IDS, ff1_auswertung) |
| QC | nur lesend; prüft Ausgaben oder misst (Drift, Helper, Tests) |
| Live/Pi | Live-Test vom 02.10.2026 auf dem Raspberry Pi; Nachweis der Nachspielbarkeit, keine Evaluationsgrundlage |
| veraltet | Archiv; wird nicht mehr ausgeführt; Ergebnisse stammen aus einer früheren Pipeline |
| geplant | noch nicht geschrieben |

**Statuslegende für Ergebnisse** (gilt in allen drei Dokumenten): **I** implementiert · **T** getestet (Test grün) · **E** auf Entwicklungsdaten ausgewertet · **U** unabhängig bestätigt (Holdout/Stresstest/neue Aufnahme) · **G** geplant.

---

## 1. Repository-Karte

Zwei Teilbäume, ein Datenfluss: `02_BL_events` (FF1, Ereignisrekonstruktion) erzeugt die Ströme, Referenzen und Artefakte; `03_IDS` (FF2, Konsistenzprüfung) liest sie nur und schreibt ausschließlich nach `03_IDS/output/`. Die Thesis liegt in einem zweiten Repo (`BA-latexNEW/BA-latexNEW/BA-latex`, Kapitel in `content/`); Brücke ist `content/zahlen.tex` (229 Makros aus `analysis_pipeline/make_thesis_numbers.py`).

| Verzeichnis | Inhalt | Status |
|---|---|---|
| `02_BL_events/dataset/` | Rohdaten: `baselines/<cond>/<run>/`, `events/<cond>/<run>/` mit `*.pcap` (Zigbee), `*.pcapng` (eth0), `labels.csv`, `longpoll_events*.jsonl`; unveränderlich | Daten |
| `02_BL_events/sniffer_file/` | nRF-802.15.4-Sniffer-Anbindung (`nrf802154_sniffer.py`, setzt die Sniffer-Uhr beim ersten Frame) | Aufnahme |
| `02_BL_events/capture_baseline.sh`, `capture_event_final.sh`, `capture_pilot.sh`, `start_longpoll.sh` | Aufnahmeskripte auf dem Pi; Long-Poll-Client (curl, ein `RE/subscribe`, `RE/longPoll` 30 s, kein Retry, `set -euo pipefail`); `capture_pilot.sh` schreibt `pilot_timeline.csv` (Phase, Aktion, Epoche) | Aufnahme, produktiv, nicht verändern |
| `02_BL_events/extract_fields/` | Stufen 0–1: Metadaten, Paketextraktion ohne Schlüssel (Profil `angreifer`) | eingefroren |
| `02_BL_events/prepare/` | Stufen 2–3: Gültigkeitsfenster, aufbereitete Pakete, fünf Referenzdateien | eingefroren |
| `02_BL_events/analysis_pipeline/` | Stufe 4a (`analyze_traffic.py`), Helper-Prüfskripte je Stufe, `helper_clock_drift.py`, `make_thesis_numbers.py`; Dateien mit Unterstrich (`_analyze_eth_structure.py`, `_analyze_event_structure.py`, `_analyze_signatures.py`) sind Archiv | eingefroren / QC / veraltet (Unterstrich) |
| `02_BL_events/NEW_analysis_captures/` | Verkehrsanalyse mit gemeinsamem Kern: Baseline, Ereignisse, Generatoren, Drift-QC | eingefroren (Analyse), QC (Drift) |
| `02_BL_events/features/` | Stufe 5: Fensterliste, Roh-Merkmalsmatrix, Feature-Sets | eingefroren |
| `02_BL_events/models/` | Stufe 6: Falten, Bezug je Falte, Problem A (Training/Auswertung), Robustheit, Drift-Stufe 2 | eingefroren / QC |
| `02_BL_events/problem_b/` | Problem B: Kandidatenströme A1/A2/A3, Klassifikation, Deduplizierung, Fusionen, finale Artefakte, Holdout, Stresstest, Live-Tracker | eingefroren / Live |
| `02_BL_events/ff1_auswertung/` | FF1-Nachauswertungen auf eingefrorenen Ausgaben (5 Skripte, 12 CSV, 14 Tests) | aktiv (abgeschlossen 19.10.) |
| `02_BL_events/tests/test_invarianten.py` | 58 Invariantentests über alle Stufen inkl. Holdout-Integrität | QC |
| `02_BL_events/utils/` | `configs.py` (alle Pfade, `DATASET_ROOT`, `OUTPUT_ROOT`), `fields.py` (tshark-Feldlisten), `utils.py` | eingefroren |
| `02_BL_events/pipeline_output/` | alle Ausgaben: `extracted/`, `prepared/`, `analysis/`, `analysis_new/`, `features/`, `qc/`, `evaluation/`, `problem_b/`, `holdout/`, `thesis/` | Ergebnisse |
| `02_BL_events/docs/` | Entscheidungs- und Freeze-Dokumente (`problem_a_freeze.md`, `problem_b_freeze.md`, `problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md`, `clock_drift_qc.md`, `baseline_analyse_uebersicht.md`, `ereignis_analyse_uebersicht.md`, …); `evt-old/` (nur noch `IDS_Projekt_Anmerkungen.md`) und `generalisieren/` sind Archiv | Doku |
| `02_BL_events/_features/`, `_models/`, `live_logs/` | Archiv der alten Pipeline (Stand `freeze-angreifer-v2`, 18.09.2026) bzw. Logs der Live-Läufe vom 02.10. | veraltet / Live |
| `03_IDS/ids/` | FF2-Module: `konfig.py`, `eingaben.py`, `zustand.py`, `entscheider.py`, `referenz.py`, `metriken.py` | aktiv (Spezifikation v1 eingefroren) |
| `03_IDS/scripts/` | `run_e0_ff23.py` (E0/FF2.3), `make_thesis_material.py`, `phase2_statusreports.py`, `phase2_a3_nutzlast.py` | aktiv |
| `03_IDS/tests/test_ids.py` | 6 Tests (Paarung, Zeitanteile, Counter = GT, Reproduzierbarkeit) | QC |
| `03_IDS/docs/` | `SPEZIFIKATION_v1.md`, `DOKU_FF2.md` (Einstieg), `AUFNAHMEPLAN_E1_E7.md`, `FALLBEISPIELE.md`, `PHASE2_ANALYSEN.md`, `THESIS_ABGLEICH_KAP45.md` | Doku |
| `03_IDS/output/` | `e0_*.csv`, `manifest.json`, `thesis/` (3 Tabellen, 3 Abbildungen), `phase2/` | Ergebnisse |
| `MA-script/*.md` | Prüfberichte und zentrale Dokumente (`MA_STATUS.md`, `FF2_EVALUATIONSPROTOKOLL.md`, `FF1_*`, `FF2_*`, `METHODIK_AUDIT_*`, Literaturberichte) | Doku |

**Datensatz (Zahlen aus `prepared/run_index.csv`, `problem_b/a3/kandidaten_runs.csv`, `03_IDS/output/e0_population.csv`):** 45 Runs = 43 Entwicklungsruns (13 Baselines, 38,72 h; 30 Ereignisruns E-{W,M,S}-{A,B,C,D}, je 4 Runs in B, je 2 in A/C/D) + Holdout `E-W-B-GEN` (1 Run, 0,30 h, 10 Ziele) + Stresstest `E-COMBI` (1 Run, 11 Ziele). Konfigurationen: A nur Funk und Cloud; B zusätzlich lokaler Long-Poll-Client (A3); C zusätzlich verbundene App (A2 ereignisgekoppelt); D Client und App. FF2 nutzt die 27 B/D-Runs (18 Ereignisruns, 9 Baselines, 31,06 h Exposition, davon 25,98 h Baseline, 117 Sensormeldungen mit sicherem Anker).

Drei Wireshark-Profile außerhalb des Repos: `angreifer` (ohne Netzwerkschlüssel, Stufe 1), `zigbee_gt` (mit Schlüssel, nur Stufe 3b'), Standard. Der Schlüssel erscheint in keiner Datei des Repos.

---

## 2. FF1: der Weg vom PCAP zur Kennzahl in zehn Schritten

Alle Pfade relativ zu `02_BL_events/`; Ausgaben unter `pipeline_output/`. Reihenfolge wie `run_pipeline.py` (Stufen 0–4a automatisiert) und `README.md`; die Stufen ab 5 werden einzeln aufgerufen.

### Schritt 1: Aufnahme auf dem Raspberry Pi (Rohdaten)

Der Pi ist Router und Messpunkt: Controller `192.168.4.25` ↔ Pi `192.168.4.1` (Gateway, Client-IP) ↔ Uplink. Zwei Prozesse schreiben gleichzeitig: `tshark` auf `eth0` (`*.pcapng`, Pi-Systemzeit je Paket) und der nRF-Sniffer auf Zigbee-Kanal 11 (`*.pcap`; Systemzeit nur beim ersten Frame, danach Timer des Sticks, daher Drift −165 ppm, `docs/clock_drift_qc.md`). `capture_event_final.sh` protokolliert Handlungen per Tastendruck in `labels.csv`; `start_longpoll.sh` schreibt jede Long-Poll-Antwort als JSON-Zeile mit `received_epoch` in `longpoll_events*.jsonl` (nur B/D). `capture_pilot.sh` (P-CLIENT-B, P-ZBOFF-B, P-ETHBLOCK-B, P-DELAY-B) ergänzt `pilot_timeline.csv` mit Störzeitpunkten; es wurde für Piloten verwendet und ist die Vorlage für E1.

### Schritt 2: Extraktion ohne Schlüssel (Stufen 0 und 1)

`extract_fields/extract_metadata.py` liest mit `capinfos` die Metadaten aller 90 Rohdateien → `extracted/capture_meta.csv` (idempotent, wird komplett neu geschrieben). `extract_fields/extract_packets.py` ruft `tshark -T fields` mit dem Profil `angreifer` und den Feldlisten aus `utils/fields.py` auf → je Rohdatei eine CSV mit einer Zeile je Paket unter `extracted/{eth,zigbee}/<cond>/<run>/`, Zeilenzahl gegen `packet_count` geprüft, Manifest je Extraktion. Damit enthält Stufe 1 genau das, was ein passiver Angreifer sieht: IEEE-802.15.4-Kopf, NWK-Kopf, Security-Header mit unverschlüsseltem Frame-Counter, Länge, Zeit; auf eth0 IP/TCP-Kopffelder, Längen, Flags.

### Schritt 3: Aufbereitung (Stufe 2)

`prepare/build_run_index.py` bestimmt je Run den Zeitbereich, den beide Kanäle abdecken (`valid_from_ns`, `valid_to_ns`, `usable`) → `prepared/run_index.csv`. `prepare/build_prepared_packets.py` sortiert nach Zeit, rechnet Zeitstempel in ganzzahlige Nanosekunden um, beschneidet auf das Gültigkeitsfenster und markiert Zigbee-Wiederholungen über den Frame-Counter (`is_retransmission`, nicht gelöscht) → `prepared/{eth,zigbee}/<cond>/<run>/<cond>_<run>_{ETH0,ZIGBEE}.csv` mit neuen Spalten `epoch_ns`, `t_rel_s`, `iat_s`, `pkt_index`; `prepared/prepare_manifest.csv`. Kein Merkmal, keine inhaltliche Filterung.

### Schritt 4: Referenzen (Stufe 3), ausschließlich zur Bewertung

Fünf Dateien unter `prepared/ground_truth/`, die der Detektor nie liest:
1. `build_ground_truth.py`: `labels.csv` → `events.csv` (eine Zeile je gelabelter Handlung: window_open, window_close, motion, shock, app_open/close), `run_gt.csv`.
2. `build_api_ground_truth.py`: `longpoll_events*.jsonl` → `api_events.csv` (eine Zeile je API-Meldung: Dienst ShutterContact/VibrationSensor/LatestMotion, Zustand, `received_epoch_ns`), `api_run_gt.csv`. Nur B/D.
3. `build_zigbee_ground_truth.py`: Profil `zigbee_gt`, nur feste Feldliste, Geräte über EUI-64, Bitwechsel im IAS-ZoneStatus (Bit 0 Kontakt, Bit 1 Erschütterung; Bewegungsmelder Bit 0) → `zigbee_events.csv` (eine Zeile je Statuswechsel mit Frame-Nummer und `zeit_unsicher`), `zigbee_counter_gaps.csv` (Lücken im Security-Counter je Gerät), `zigbee_run_gt.csv`. Statusreports ohne Bitwechsel sind keine Meldung. Abnahme gegen die API in 28 Referenzruns: 251 von 254 eins zu eins.
4. `build_eval_reference.py`: Join aus Handlung und Meldung → `eval_events.csv` (eine Zeile je Sensormeldung; `reference_source` api in B/D, zigbee in A/C; Episoden onset/restore; Herkunft der Erschütterung shock_from_open/close/standalone; Toleranz Label→Meldung 15 s, Kopplung 5 s).
5. `build_busy_intervals.py`: Sperrintervalle für Negativfenster (60 s vor bis 150 s nach jeder Meldung, Spanne jeder Counter-Lücke, ganze Runs ohne Referenz) → `busy_intervals.csv`.

### Schritt 5: Verkehrsanalyse und der eingefrorene Bezug (Stufe 4)

`analysis_pipeline/analyze_traffic.py` → `analysis/traffic_volume.csv` (Pakete, Raten, Verluste je Run und Kanal mit Präfixen pcap_/extract_/cut_/window_/loss_/check_). Die inhaltliche Analyse liegt in `NEW_analysis_captures/`:
- `analyse_kern.py` (3 749 Zeilen) ist der gemeinsame Kern: Klasse `Aufnahme`, Einordnung jedes Frames (Senderrolle, Rahmenart, Dienst, Richtung, Sicht A2/A3), die Schritte U1 (Überblick), Z2–Z4 (Knoten/Takte, Längen, Zählerkontinuität), E2 (Blockstruktur eth0), E3 (Verbindungen), T (Taktkatalog), KR (Kandidatenrate mit den Generatoren `cloud_block` für tcp/443 und `lp_zyklus` für tcp/8444), K1 (Kanalkopplung); dazu Sonderintervall-Bausteine.
- `analyze_baseline.py` (13 Baselines) → `analysis_new/baseline/baseline_*.csv` und **`baseline_bezug.json`**: Blockpause je Dienst, Klassenvertreter der robusten Blockklassen, Liste des wiederkehrenden Hintergrunds, Leerlaufzyklus des Long-Polls. Dieser Bezug definiert, was später auf eth0 „Kandidat“ heißt.
- `analyze_events.py` (30 Ereignisruns; GEN/COMBI brechen den Lauf ab) → `analysis_new/events/events_*.csv`, vor allem **`events_anker.csv`** (Ankertabelle: je Referenzmeldung der Zigbee-Frame, Klasse, Rolle primaer/folge_induziert/folge_restore, `anchor_status` ok/zeit_unsicher, `api_ns`, `primaer_event_id`), `events_primaersignatur.csv`, `events_folgeverkehr.csv`, `events_kandidaten_zeitpunkte.csv`.
- `analyse_clock_drift.py` (QC) → `qc/clock_drift/` (Drift −165 ppm, Theil-Sen je Run); `analyse_drift_sensitivitaet.py` und `models/drift_sensitivitaet_stufe2.py` (QC) zeigen, dass die Drift keine Aussage ändert (V0 reproduziert alles).

### Schritt 6: Fenster, Merkmale, Feature-Sets (Stufe 5)

- `features/build_windows.py` → `features/_windows/windows.csv`: Fenster D1 = [Anker − 0,5 s; Anker + 4,5 s). Ereignisfenster je Zielereignis mit Zigbee-Anker (Klassen window_open, window_close, motion, shock nur eigenständig); Folgemeldungen bekommen kein Fenster; verworfen bei `anker_zeit_unsicher`, Counter-Lücke, außerhalb Gültigkeit. Negativfenster (Klasse idle) außerhalb aller Sperrintervalle, mit Herkunft `hn_bericht_52b`, `hn_austausch`, `idle_raster`, `sonderverkehr`. QC unter `qc/windows/`.
- `features/build_features.py` → `features/_roh/merkmale_roh.csv`, `merkmale_spalten.csv`: Fokus-Knoten-Regel (erster nicht wiederholter Sensor-Datenframe, sonst erster Data Request, sonst kein Fokus), Gruppen `a1_kern` (n_k2c_52, n_k2c_51, n_k2c_43, n_k2c_sonst, n_c2k_43, n_c2k_48, n_c2k_sonst, zweiter_52_vorhanden, n_polls, erster_poll_s, poll_abstand_median_s, n_ack_pending), `a1_ablation_abstand` (zweiter_52_abstand_s), `a1_history`, `a2`, `a2_signatur` (a2_nutzlast_vom, nur D7), `fusion` (fusion_a2_bei_fokus u. a.), `a3_regel`; undefiniert bleibt NaN. Die 13 Spalten von `kern+abstand` sind die eingefrorene Merkmalsliste von FF1.
- `features/make_feature_set.py` → `features/<set>/features.csv`, `fenster.csv`, `manifest.json` für die Sets a1_{A,B,C,D,pooled}, a2_{…}, fusion_a1a2_{…}, fusion_a1a3_{B,D,pooled_BD}. Reine Definition, keine Rechnung.

### Schritt 7: Problem A, Separierbarkeit auf Oracle-Fenstern (Stufe 6)

- `models/build_folds.py` → `features/_folds/folds.csv`, `gewichte.csv`, `schemata.json`: Falten nach Run (A/C/D 2, B 4, pooled 2, pooled_BD 2), Baselines reihum, `fit_bezug` je Falte, Gewichte 1/(5 · Fenster der Klasse).
- `models/fold_bezug.py` → `features/_folds/bezug/<schema>_f<falte>.json`, `matrix/merkmale_<kennung>.csv`, `alle_baselines.json`: Bezug je Falte nur aus Baselines außerhalb des Tests; Selbsttest gegen `baseline_bezug.json` und `merkmale_roh.csv`.
- `models/train_eval.py` → `evaluation/problem_a/` (`vorhersagen.csv`, `metriken_set.csv`, `metriken_klasse.csv`, `konfusion.csv`, `d7_blaetter.csv`, `lauf.json`) sowie `ablation_kern+abstand/`, `ablation_kern+history/`, `ablation_kern+abstand+history/`: je Set und Falte Regelbaseline D7 (feste Blätter), logistische Regression (L2, C = 1, Skalierung) und Random Forest (500 Bäume, min_samples_leaf 2, Seed 20261002); Median-Imputation je Trainingsfalte; Vorhersagen out of fold.
- `models/robustheit.py` → `evaluation/problem_a/robustheit/`: Seeds 1–5 und verschachtelte Kreuzvalidierung (nur B, pooled); nichts wird gewählt.

Ergebnis (`ablation_kern+abstand/metriken_set.csv`, 28 158 Testfenster pooled): a1_pooled LR Macro-F1 0,866 (fünf Klassen), RF 0,834, D7 0,690; über vier Ereignisklassen 0,833 (`ff1_stufen.csv`). A2 allein ist ohne App unbrauchbar (a2_B LR 0,015), die Fusion A1+A2 bringt gegenüber A1 nichts. **Design-Leakage:** Variante `kern+abstand` und Hauptmodell LR wurden nach den OOF-Ergebnissen gewählt (`docs/problem_a_freeze.md`); deshalb sind die Zahlen Entwicklungskennzahlen.

### Schritt 8: Problem B, Sicht A1 im laufenden Strom

- `problem_b/build_candidates.py` → `problem_b/kandidaten_roh.csv`, `kandidaten_runs.csv`: jeder 52-B-Datenframe eines Sensorknotens an den Koordinator ohne Wiederholung ist Kandidat; Kontext [−0,5; +4,5] s; die 13 Merkmale mit `build_features.funkmerkmale` (Kandidat = Fokus); **R1** (`regeln.py`): ein Kandidat weniger als 4,5 s nach dem letzten Root desselben Knotens ist `immediate_followup`, sonst `root`. Keine Referenz.
- `problem_b/eval_candidates.py` → `kandidaten_gt.csv`, `kandidaten_recall.csv`, `kandidaten_d2.csv`: hängt die Ankertabelle nachträglich an (`gt_typ` ziel:<klasse> | ziel_unsicher | folge_induziert | folge_restore | folge_motion_2 | bericht_2h | ohne_referenz; `gt_primaer_id`). Candidate Recall ist definitorisch 1,0.
- `problem_b/classify_candidates.py` → `klassifikation/vorhersagen.csv`, `ziele_klasse.csv`, `ziele_konfusion.csv`, `nichtziele.csv`, `restore_analyse.csv`: Roots out of fold mit den Problem-A-Modellen (Selbsttest: identische Vorhersagen auf den Problem-A-Testfenstern); Wahrscheinlichkeiten gespeichert, keine Schwelle.
- `problem_b/dedup_eval.py` → `dedup/meldungen.csv`, `fehlalarme.csv`, `klassen.csv`, `je_falte.csv`, `restore.csv`, `mehrfach.csv`, `unsicher.csv`, `b1_fehlerfaelle.csv`: Varianten B0 (R1 allein) und **B1_trigger** (`regeln.B1Knoten`: Zustand `shock_active` ab einem shock-Root; ein weiterer Root 29,9–33,6 s danach gilt als Rückstellung und wird unterdrückt), B1_previous_root nur Sensitivität. Ereignisebene: Recall/Precision je Klasse, Fehlalarme eng (nur Nicht-Ziel-Meldungen) und weit (plus falsche Klasse am Ziel), Baseline-Meldungen je Stunde.

Ergebnis pooled LR B1_trigger (`fusion_a1a2/zusammenfassung.csv`, `ff1_positionen.csv`, `ff1_stufen.csv`): Macro-F1 0,807 auf Ereignisebene, 168 von 197 Zielen richtig, 232 Alerts, 64 Fehlalarme weit (37 eng), 0,465 Alerts je Baselinestunde (38,72 h; alle 18 Baseline-Meldungen sind 2-h-Berichte); B1_trigger unterdrückt 2 Ziele. Falten (`dedup/je_falte.csv`): 0,798 / 0,817.

### Schritt 9: Problem B, Sichten A2 und A3 und die Fusionen

- **A2 (tcp/443, Cloud):** `build_candidates_a2.py` → `a2/bloecke_roh.csv` (Grundmenge, Historie, G1 = `cloud_block`, G2 = feste Taktabweichung; `regeln_a2.py`); `eval_a2.py` → `a2/zusammenfassung.csv`, `generator.csv`, `klassenstufe.csv`, `g3_*.csv`: G3 (binäre LR auf sechs relativen Merkmalen) je Falte gelernt; Klassenstufe `RegelA2` (1-NN auf der Nutzlast). Ergebnis D (`ff1_positionen.csv`): G1 0,372 mit 176 Fehlalarmen, G2 0,469, G3 0,483; ohne verbundene App 0 von 118 Ereignissen gekoppelt. A2 ist damit für FF2 nur Kontext.
- **A3 (tcp/8444, Long-Poll):** `build_candidates_a3.py` → `a3/kandidaten_roh.csv`, `kandidaten_runs.csv`: Generator `lp_zyklus` (vollständige Verbindung, deren Blockklassenfolge vom Leerlaufzyklus abweicht; verankert am ersten abweichenden Block; `nutzlast_vom`, `entscheidbar_ns` = letztes Paket + Blockpause, `folge`, `sonderintervall`), je Schema B/D/pooled_BD und Falte für Train- und Testruns. `eval_a3.py` → `a3/alerts.csv`, `tabelle.csv`, `tabelle_alle_entwicklungsruns.csv`, `zusammenfassung.csv`, `klassen.csv`, `unknown.csv`, `label_zigbee_pruefung.csv`, `folge_zigbee_pruefung.csv`, `latenz_drift.csv`: `regeln_a3.A3Tabelle` (Mehrheit je exakter Nutzlast aus den Trainingsruns; alles andere `unknown`) und `A3Folge` (restore nie Alert; shock bis 4,5 s nach open/close ist Follow-up; unknown abstain). Zuordnung Kandidat↔Anker gierig mit D6 ±0,5 s, Zuordnung Label→Zigbee ein zweites Mal ohne API geprüft.
  Ergebnis B+D (`a3/zusammenfassung.csv`): Candidate Recall 0,983 (115/117), Macro-F1 0,975, 114 von 117 richtig, 3 Fehlalarme, 82 unknown-Kandidaten, Latenz Median 0,248 s, q90 0,294 s, max 0,799 s; 0 Baseline-Alerts. Tabelle aller Entwicklungsruns (= `holdout/artefakte/a3_tabelle_primary.csv`): 1004 open, 1006 close, 1037/1818 motion, 1054/1835 restore, 1060/1841 shock.
- **Fusion A1+A2:** `fusion_a1a2.py` → `fusion_a1a2/`: 13 Merkmale + `fusion_a2_bei_fokus`; Ergebnis identisch mit A1 (D 0,815).
- **Fusion A1+A3:** `fusion_a1a3.py` mit `regeln_fusion.py` → `fusion_a1a3/roots.csv`, `zusammenfassung.csv`, `latenz.csv`, `falltabelle.csv`, `a3_ohne_root.csv`, `zuordnung_qc.csv`: Paarung A1-Root ↔ A3-Kandidat (D6 ±0,5 s, engstes Paar zuerst, eins zu eins); `strict` (nur klassifizierbarer A3 gibt Alert), `fallback` (sonst A1 nach B1_trigger). Ergebnis B+D: strict Macro-F1 0,987, 114 Alerts alle richtig, 0 Fehlalarme, 3 Ziele ohne Alert; fallback 0,953, 117/117 richtig, 14 Fehlalarme (12 Rückstellungen, 2 ohne Referenz); Latenz über A3 0,248 s statt 4,6 s.

### Schritt 10: Finalisierung, Holdout, Stresstest, Live, Nachauswertung, Thesis-Zahlen

- `train_final.py` → `problem_b/live_modell/lr_kern_abstand.joblib`, `manifest.json`: LR auf allen Fenstern des Entwicklungssatzes (keine Evaluation). `live_modell.py --export` → `lr_kern_abstand_parameter.json` (dieselben Parameter ohne scikit-learn; Gleichheit nachgewiesen).
- `train_final_holdout.py` → `holdout/artefakte/` (`a1_pooled.joblib`, `a1_B.joblib`, `a1a2_*.joblib`, `regel_a2_*.joblib`, `a3_tabelle_primary.csv`, `a3_tabelle_secondary.csv`) und `holdout/manifest.json` mit SHA-256 aller Artefakte.
- `eval_holdout.py --trockenlauf | --oeffnen | --technischer-rerun NAME` → `holdout/trockenlauf/protokoll.json`, `holdout/gen/oeffnung.json` (Öffnung 05.10.2026, Commit 41ddebe, Tag `holdout-gen-bereit`), Kennzahlen des Holdouts in `holdout/gen_technischer_rerun_rohdatenpfad/` (`kennzahlen.csv`, `klassen.csv`, `a1_roots.csv`, `a1a3_roots.csv`, `a3_kandidaten.csv`, `a2_kandidaten.csv`, `fehlalarme.csv`, `anker.csv`, `laeufe.csv`, `lauf.json`; Dokumentation `docs/problem_b_gen.md`). Der Pfad ist generisch: `lade(bedingungen, konfiguration, mit_baselines)` und `werte_aus(bedingungen, mit_baselines, manifest, aus_dir)`; nur `main()` ist auf `E-W-B-GEN` festgelegt. `eval_combi.py` importiert genau diese Funktionen für `E-COMBI` → `holdout/combi/`.
- Live (02.10.2026, Status Live/Pi): `live_tracker.py` (Streaming-Kern: Frame → Kandidat → R1 → Kontext → 13 Merkmale → Modell → B0/B1_trigger; Entscheidung bei t0 + 4,5 s + ACK-Frist = 4,6 s), `live_pi.py` (tshark-Zeilen → Tracker), `live_start.sh`, `live_gt.py` (Ansageprotokoll), `live_auswertung.py` (Gegenüberstellung, keine Evaluation), `live_nachpruefung.py` (Nachspielbarkeit), `replay_test.py` (Pflicht vor Live: Tracker = Offline-Pipeline, exakt). Logs unter `live_logs/`.
- `ff1_auswertung/` (aktiv): `ff1_zustand_haltezeit.py`, `ff1_stufen.py`, `ff1_positionen.py`, `ff1_sensitivitaet.py`, `ff1_haltezeit5.py` → `evaluation/ff1/*.csv` (12 Dateien); Details in `ff1_auswertung/README.md`.
- `analysis_pipeline/make_thesis_numbers.py` → `pipeline_output/thesis/zahlen.tex` und Kopie `BA-latex/content/zahlen.tex` (229 `\newcommand`); Option `--alte-behalten` übernimmt Makros der Archivpipeline in einem gekennzeichneten Block, die **nicht** neu berechnet sind (Prüfpunkt für die Thesis).

---

## 3. Skripttabelle FF1 (`02_BL_events/`)

Spalten: Datei | Funktion | wichtige Helper | Input | Output | Bedeutung für FF1 | nachfolgendes Skript | Status.

| Datei | Funktion | wichtige Helper | Input | Output | Bedeutung | nachfolgend | Status |
|---|---|---|---|---|---|---|---|
| `extract_fields/extract_metadata.py` | Metadaten aller Rohdateien | `read_meta`, `idb_snaplen` | `dataset/**/*.pcap*` | `extracted/capture_meta.csv` | Vollständigkeitsprüfung (packet_count) | extract_packets | eingefroren |
| `extract_fields/extract_packets.py` | tshark-Extraktion ohne Schlüssel | `build_cmd`, `extract_to_csv`, `reextract_reason` | Rohdateien, `utils/fields.py` | `extracted/{eth,zigbee}/…csv`, Manifest | Angreifersicht (Stufe 1) | build_run_index | eingefroren |
| `prepare/build_run_index.py` | Gültigkeitsfenster je Run | `collect_bounds`, `build_rows` | extracted CSV | `prepared/run_index.csv` | Schnitt beider Kanäle | build_prepared_packets | eingefroren |
| `prepare/build_prepared_packets.py` | sortieren, ns, beschneiden, Wiederholungen | `markiere_retransmissions`, `aufbereiten` | extracted CSV, run_index | `prepared/{eth,zigbee}/…`, `prepare_manifest.csv` | Grundlage aller Merkmale | build_ground_truth | eingefroren |
| `prepare/build_ground_truth.py` | Labels → Ereignisse | `read_labels`, `build` | `labels.csv`, run_index | `ground_truth/events.csv`, `run_gt.csv` | Handlungsreferenz | build_api_ground_truth | eingefroren |
| `prepare/build_api_ground_truth.py` | Long-Poll → Meldungen | `iter_results`, `describe_state` | `longpoll_events*.jsonl` | `api_events.csv`, `api_run_gt.csv` | Zustellreferenz (B/D); FF2-Referenz R | build_zigbee_ground_truth | eingefroren |
| `prepare/build_zigbee_ground_truth.py` | entschlüsselte Statuswechsel | `analyse_run`, `mark_window`, Profil `zigbee_gt` | Rohdateien Zigbee, run_index | `zigbee_events.csv`, `zigbee_counter_gaps.csv`, `zigbee_run_gt.csv` | Funkreferenz (A/C), Ankerquelle, Counter-Lücken | build_eval_reference | eingefroren |
| `prepare/build_eval_reference.py` | Join Handlung ↔ Meldung | `match_labels`, `classify_episodes` | events, api_events, zigbee_events | `eval_events.csv` | Bewertungsreferenz mit Episoden | build_busy_intervals | eingefroren |
| `prepare/build_busy_intervals.py` | Sperrintervalle | `build` | eval_events, counter_gaps | `busy_intervals.csv` | Negativfenster ohne Ereignis | analyze_traffic | eingefroren |
| `analysis_pipeline/analyze_traffic.py` | Verkehrsumfang je Run/Kanal | `summarize_file`, `counter_gaps` | prepared, capture_meta | `analysis/traffic_volume.csv` | Kap. Aufbereitung (Verluste, Raten) | analyze_baseline | eingefroren |
| `analysis_pipeline/*/helper_*.py`, `check_capture_meta.py` | Prüfungen je Stufe | – | Ausgaben der Stufe | Konsole, Exit-Code | QC | – | QC |
| `analysis_pipeline/helper_clock_drift.py` | Prüfung Drift-Abschnitt | `pruefe` | `qc/clock_drift/*.csv` | Konsole | QC (erwartet 43 Entwicklungsruns) | – | QC |
| `analysis_pipeline/make_thesis_numbers.py` | LaTeX-Makros | `setze`, `de` | fast alle Ausgaben | `thesis/zahlen.tex` | Brücke zur Thesis | – | eingefroren (Makroliste erweiterbar) |
| `NEW_analysis_captures/analyse_kern.py` | gemeinsamer Analysekern | `Aufnahme`, `lade_kanal`, `u1_*`, `z2_…z4_*`, `e2_blockstruktur`, `t_taktkatalog`, `kr_kandidatenrate`, `k1_kanalkopplung`, `zerlege_in_bloecke` | prepared, run_index, GT (nur Prüfung) | Tabellen je Schritt | Definition von Block, Kandidat, Takt; Generatoren cloud_block/lp_zyklus | analyze_baseline/events | eingefroren |
| `NEW_analysis_captures/analyze_baseline.py` | Baseline-Analyse, Bezug | `lade_baselines`, `s2_ereignisfreiheit`, `s3_sonderintervalle`, `f2_konfigurationstest` | 13 Baselines | `analysis_new/baseline/baseline_*.csv`, `baseline_bezug.json` | eingefrorener Bezug (Blockpause, Klassen, Hintergrund, Leerlaufzyklus) | analyze_events, build_features | eingefroren |
| `NEW_analysis_captures/analyze_events.py` | Ereignisanalyse | `a_ankertabelle`, `p_primaersignatur`, `n_episode`, `f_folgeverkehr`, `v_vergleich_baseline`, `s_stoerintervalle` | 30 Ereignisruns, GT, Bezug | `analysis_new/events/events_*.csv` (Ankertabelle) | Anker, Primärsignatur, Folgeverkehr, Kandidatenzeitpunkte | build_windows, eval_candidates | eingefroren |
| `NEW_analysis_captures/analyse_clock_drift.py` | Drift messen | `schaetze` (Theil-Sen), `beurteile` | events_anker, events_folgeverkehr, live_logs | `qc/clock_drift/*.csv`, Plots | Zeitbasis (−165 ppm) | analyse_drift_sensitivitaet | QC |
| `NEW_analysis_captures/analyse_drift_sensitivitaet.py` | Drift-Sensitivität Stufe 1 | `zu_systemzeit`, `baseline_kette`, `ereignis_kette` | wie oben | `qc/clock_drift/sensitivitaet/` | keine Aussage driftabhängig | drift_sensitivitaet_stufe2 | QC |
| `NEW_analysis_captures/helper_baseline.py` | Hilfsfunktionen | – | – | – | – | – | QC |
| `features/build_windows.py` | Fensterliste Problem A | `ereignisfenster`, `negativfenster`, `sonderverkehr` | GT, events_anker, busy_intervals, prepared Zigbee | `features/_windows/windows.csv`, `qc/windows/` | Oracle-Segmentierung, Negativklasse | build_features | eingefroren |
| `features/build_features.py` | Roh-Merkmalsmatrix | `Funkverkehr`, `funkmerkmale`, `ethmerkmale`, `baue_matrix` | windows, prepared, Kandidatenzeitpunkte, Blöcke | `features/_roh/merkmale_roh.csv`, `merkmale_spalten.csv`, `qc/features/` | die 13 FF1-Merkmale (einzige Implementierung) | make_feature_set, build_candidates | eingefroren |
| `features/make_feature_set.py` | Feature-Sets definieren | `mit_auswertungsgruppe` | merkmale_roh | `features/<set>/…` | Pools je Sicht/Konfiguration | build_folds | eingefroren |
| `models/build_folds.py` | Falten und Gewichte | `testfalte_je_run` | feature sets | `features/_folds/folds.csv`, `gewichte.csv`, `schemata.json` | Cross-Run-Evaluation | fold_bezug | eingefroren |
| `models/fold_bezug.py` | Bezug je Falte | `lerne`, `wende_an` | folds, Baselines | `_folds/bezug/*.json`, `matrix/*.csv`, `alle_baselines.json` | faltenreiner Kandidatenbezug | train_eval, build_candidates_a2/a3 | eingefroren |
| `models/train_eval.py` | Problem A Training/Auswertung | `RegelA1`, `RegelA2`, `RegelA3`, `RegelFusion`, `kennwerte` | Sets, Falten, Matrizen | `evaluation/problem_a/`, `ablation_*/` | Separierbarkeit (Macro-F1) | classify_candidates | eingefroren |
| `models/robustheit.py` | Seeds, nested CV | `innere_falten` | wie train_eval | `evaluation/problem_a/robustheit/` | Robustheit ohne Auswahl | – | QC |
| `models/drift_sensitivitaet_stufe2.py` | Drift-Sensitivität bis Vorhersage | `baue_matrizen`, `bewerte` | Matrizen, train_eval | `qc/clock_drift/sensitivitaet/stufe2/` | V0 = eingefroren | – | QC |
| `problem_b/regeln.py` | R1, B1Knoten | `B1Knoten.schritt` | – | – | eingefrorene Regeln (29,9–33,6 s) | build_candidates, dedup_eval, live_tracker | eingefroren |
| `problem_b/build_candidates.py` | A1-Kandidatenstrom | `kandidaten_eines_runs`, `merkmalsspalten` | run_index, prepared Zigbee | `problem_b/kandidaten_roh.csv`, `kandidaten_runs.csv` | Strom ohne Referenz | eval_candidates | eingefroren |
| `problem_b/eval_candidates.py` | Referenz anhängen | – | kandidaten_roh, events_anker | `kandidaten_gt.csv`, `kandidaten_recall.csv`, `kandidaten_d2.csv` | gt_typ je Kandidat | classify_candidates | eingefroren |
| `problem_b/classify_candidates.py` | Roots klassifizieren (OOF) | `Modelle`, `prf` | kandidaten_gt, Sets, Falten | `klassifikation/*.csv` | Klassifikationsgüte vor Dedup | dedup_eval | eingefroren |
| `problem_b/dedup_eval.py` | B0/B1 Meldungen | `b1_zustand`, `kennwerte` | vorhersagen | `dedup/*.csv` | Ereignisebene A1 (0,807) | fusion_a1a2/a1a3, 03_IDS | eingefroren |
| `problem_b/regeln_a2.py`, `build_candidates_a2.py`, `eval_a2.py`, `qc_a2_historie.py` | Sicht A2 | `grundmenge`, `G3Modell`, `lerne_regel_a2` | Blöcke, Bezug je Falte, GT | `problem_b/a2/*.csv` | A2 nur mit App; Kontext | fusion_a1a2 | eingefroren / QC |
| `problem_b/regeln_a3.py`, `build_candidates_a3.py`, `eval_a3.py` | Sicht A3 | `A3Tabelle`, `A3Folge`, `kandidaten_der_aufnahmen`, `gierig`, `haenge_referenz_an` | prepared eth0, Bezug je Falte, GT | `problem_b/a3/*.csv` | Regeltabelle Nutzlast→Meldungsart (0,975) | fusion_a1a3, 03_IDS | eingefroren |
| `problem_b/regeln_fusion.py`, `fusion_a1a3.py` | Fusion A1+A3 | `paare`, `paare_kausal`, strict/fallback | dedup/meldungen, a3/alerts | `problem_b/fusion_a1a3/*.csv` | 0,987 / 0,953; Latenz 0,25 s | ff1_auswertung, 03_IDS (Selbsttest) | eingefroren |
| `problem_b/fusion_a1a2.py` | Fusion A1+A2 | `FusionsModelle` | kandidaten_roh, Matrizen | `problem_b/fusion_a1a2/*.csv` | = A1 | ff1_auswertung | eingefroren |
| `problem_b/train_final.py`, `live_modell.py` | finales Modell | – | a1_pooled | `live_modell/*.joblib`, `*_parameter.json` | Live und Logit-Zerlegung | live_tracker, ff1_haltezeit5 | eingefroren |
| `problem_b/train_final_holdout.py` | finale Artefakte | – | alle Entwicklungsruns | `holdout/artefakte/`, `manifest.json` | A3-Tabelle für FF2 | eval_holdout, eval_combi, 03_IDS | eingefroren |
| `problem_b/eval_holdout.py` | Holdout-Pfad | `lade`, `a1_strom`, `a3_folge`, `fusion_a1a3`, `ankertabelle`, `strom_referenz`, `kennzahlen`, `werte_aus` | Artefakte, Manifest, prepared, GT | `holdout/trockenlauf/`, `holdout/gen*/` | einmalige Öffnung GEN (05.10.) | eval_combi | eingefroren |
| `problem_b/eval_combi.py` | Stresstest-Pfad | importiert `eh.werte_aus` | wie oben | `holdout/combi/` | COMBI (04.10.) | – | eingefroren |
| `problem_b/live_tracker.py`, `live_pi.py`, `live_start.sh`, `live_gt.py`, `live_auswertung.py`, `live_nachpruefung.py`, `replay_test.py` | Live-Betrieb und Nachweis | `Tracker`, Parser, Replay | tshark-Zeilen, prepared | `live_logs/`, Konsole | Nachspielbarkeit; keine Evaluation | – | Live/Pi |
| `ff1_auswertung/ff1_gemeinsam.py` | Pfade, Helfer | `frames_pfad`, `polls_des_knotens` | – | – | – | alle ff1_* | aktiv |
| `ff1_auswertung/ff1_zustand_haltezeit.py` | Zustand, Haltezeit, Primärsignatur | `zustand_beleg` | kandidaten_gt, vorhersagen, meldungen, Rohframes | `evaluation/ff1/ff1_zustand_haltezeit*.csv`, `ff1_primaersignatur.csv` | FF1.1 Grenzen | ff1_stufen | aktiv |
| `ff1_auswertung/ff1_stufen.py` | Stufenbilanz | – | dedup, klassifikation | `ff1_stufen*.csv` | FF1 Fehlerzerlegung | ff1_positionen | aktiv |
| `ff1_auswertung/ff1_positionen.py` | Positionsvergleich | – | a3, a2, fusion | `ff1_positionen.csv` | FF1.2 | ff1_sensitivitaet | aktiv |
| `ff1_auswertung/ff1_sensitivitaet.py` | B1/D6-Raster | Monkeypatch `regeln.RESTORE_*`, `regeln_fusion.paare` | meldungen, alerts | `ff1_sensitivitaet_*.csv` | Robustheit der Schwellen | ff1_haltezeit5 | aktiv |
| `ff1_auswertung/ff1_haltezeit5.py` | Poll-Ketten, Logit | – | Rohframes, LR-Parameter | `ff1_haltezeit5*.csv` | 5-s-Stufe erklärt | test | aktiv |
| `tests/test_invarianten.py`, `ff1_auswertung/test_ff1_auswertung.py` | Tests | – | alle Ausgaben | pytest | Reproduzierbarkeit | – | QC |
| `run_pipeline.py` | Treiber Stufen 0–4a und Prüfungen | `ausfuehren` | – | – | – | – | eingefroren |
| `analysis_pipeline/_analyze_*.py`, `_features/`, `_models/` (Doku dazu am 21.10. gelöscht, Git-Historie) | alte Pipeline bis `freeze-angreifer-v2` (LSTM, 40-s-Fenster, initiale/angepasste Segmentierung) | – | – | Archiv | Quelle der Thesis-Abschnitte in `05_resultate`/`05c_evaluation` | – | veraltet |

---

## 4. Abhängigkeiten (Datenfluss)

```
dataset/  (pcap, pcapng, labels.csv, longpoll_events*.jsonl)        pilot_timeline.csv (nur Piloten)
   |
   |-0  extract_metadata ------------> extracted/capture_meta.csv
   |-1  extract_packets  ------------> extracted/{eth,zigbee}/<cond>/<run>/*.csv      [Profil angreifer]
   |-2a build_run_index  ------------> prepared/run_index.csv
   |-2b build_prepared_packets ------> prepared/{eth,zigbee}/<cond>/<run>/<cond>_<run>_{ETH0,ZIGBEE}.csv
   |-3a build_ground_truth ----------> prepared/ground_truth/events.csv, run_gt.csv
   |-3b build_api_ground_truth ------> prepared/ground_truth/api_events.csv                 (B/D)
   |-3b' build_zigbee_ground_truth --> prepared/ground_truth/zigbee_events.csv, zigbee_counter_gaps.csv  [Profil zigbee_gt]
   |-3c build_eval_reference --------> prepared/ground_truth/eval_events.csv
   |-3d build_busy_intervals --------> prepared/ground_truth/busy_intervals.csv
   '-4a analyze_traffic -------------> analysis/traffic_volume.csv

analysis_new/  (NEW_analysis_captures, Kern analyse_kern.py)
   analyze_baseline  -> baseline/baseline_*.csv, baseline_bezug.json  (Blockpause, Klassen, Hintergrund, Leerlaufzyklus)
   analyze_events    -> events/events_anker.csv (Ankertabelle), events_*.csv, events_kandidaten_zeitpunkte.csv
   analyse_clock_drift -> qc/clock_drift/ (QC)

features/
   build_windows ----> _windows/windows.csv
   build_features ---> _roh/merkmale_roh.csv  (13 Merkmale kern+abstand + a2/fusion/a3_regel)
   make_feature_set -> a1_*/, a2_*/, fusion_a1a2_*/, fusion_a1a3_*/

models/
   build_folds -> _folds/folds.csv ; fold_bezug -> _folds/bezug/*.json, matrix/*.csv, alle_baselines.json
   train_eval  -> evaluation/problem_a/ (+ ablation_kern+abstand/ ...) ; robustheit -> robustheit/

problem_b/                                                   (Regeln: regeln.py, regeln_a2.py, regeln_a3.py, regeln_fusion.py)
   build_candidates -> kandidaten_roh.csv -> eval_candidates -> kandidaten_gt.csv
        -> classify_candidates -> klassifikation/vorhersagen.csv -> dedup_eval -> dedup/meldungen.csv  (A1-Alerts, B1_trigger)
   build_candidates_a2 -> a2/bloecke_roh.csv -> eval_a2 -> a2/*.csv
   build_candidates_a3 -> a3/kandidaten_roh.csv -> eval_a3 -> a3/alerts.csv, a3/tabelle*.csv
   fusion_a1a2 -> fusion_a1a2/ ; fusion_a1a3 -> fusion_a1a3/roots.csv, zusammenfassung.csv
   train_final -> live_modell/ ; train_final_holdout -> holdout/artefakte/, holdout/manifest.json
   eval_holdout -> holdout/trockenlauf/, holdout/gen*/ ; eval_combi -> holdout/combi/
   live_* , replay_test -> live_logs/

ff1_auswertung/ -> evaluation/ff1/*.csv (12 Dateien)
analysis_pipeline/make_thesis_numbers -> thesis/zahlen.tex -> BA-latex/content/zahlen.tex

03_IDS/  (liest nur: dedup/meldungen.csv, kandidaten_gt.csv, a3/kandidaten_roh.csv, a3/kandidaten_runs.csv,
          holdout/artefakte/a3_tabelle_primary.csv, events_anker.csv, api_events.csv, run_index.csv,
          prepared/{eth,zigbee}, dataset/**/longpoll_events*.jsonl, problem_b/regeln_fusion.py)
   scripts/run_e0_ff23 -> output/e0_*.csv, manifest.json
   scripts/make_thesis_material -> output/thesis/ ; scripts/phase2_* -> output/phase2/
```

---

## 5. Eingefrorene Festlegungen von FF1 (wo sie stehen)

| Festlegung | Wert | Code | Dokument |
|---|---|---|---|
| Fenster D1 | [Anker − 0,5 s; + 4,5 s) | `build_windows.VOR_NS/NACH_NS` | `docs/problem_a_freeze.md` |
| Kandidat | 52-B-Datenframe Knoten→Koordinator, keine Wiederholung | `build_candidates.py`, `KANDIDAT_LAENGEN_B` | `docs/problem_b_freeze.md` |
| Merkmale | 13 Spalten `kern+abstand` | `build_features.MERKMALE` | problem_a_freeze |
| Modelle | D7 (feste Blätter), LR (L2, C = 1), RF (500, leaf 2, Seed 20261002); Hauptmodell LR | `train_eval.LR_PARAMETER/RF_PARAMETER` | problem_a_freeze |
| Gewichte/Imputation | 1/(5·n_Klasse); Median je Trainingsfalte | `train_eval.py` | problem_a_freeze |
| R1 | Folgekandidat < 4,5 s nach letztem Root des Knotens | `regeln.py` (NACH_NS) | problem_b_freeze |
| B1_trigger | Rückstellfenster 29,9–33,6 s ab auslösendem Root | `regeln.RESTORE_VON_NS/BIS_NS` | problem_b_freeze |
| D6 | Kopplungstoleranz ±0,5 s | `analyse_kern.KOPPLUNG_TOLERANZ_S` | problem_b_freeze |
| A3-Tabelle | exakte Nutzlast, Mehrheit; unknown sonst | `regeln_a3.A3Tabelle`, `train_eval.RegelA3` | `docs/problem_b_a3.md` |
| A3-Follow-up | shock ≤ 4,5 s nach open/close; restore nie | `regeln_a3.A3Folge` | problem_b_a3 |
| Fusion | strict / fallback, engstes Paar zuerst | `regeln_fusion.py` | `docs/problem_b_a1a3.md` |
| Entscheidungszeit A1 | t0 + 4,5 s + ACK-Frist (0,1 s) = 4,6 s | `live_tracker.ENTSCHEIDUNG_NACH_NS` | problem_b_live |
| Holdout/Stresstest | GEN einmal (05.10.), COMBI einmal (04.10.) | `eval_holdout.py`, `eval_combi.py` | `docs/problem_b_gen.md`, `problem_b_combi.md`, `holdout_protokoll.md` |

---

## 6. Maßgebliche FF1-Ergebnisse mit Quelle und Status

| Ergebnis | Wert | Quelle | Status |
|---|---|---|---|
| Problem A, Separierbarkeit (pooled, kern+abstand) | LR 0,866 / RF 0,834 / D7 0,690 (fünf Klassen); 0,833 (vier Klassen) | `evaluation/problem_a/ablation_kern+abstand/metriken_set.csv`, `evaluation/ff1/ff1_stufen.csv` | E (Design-Leakage dokumentiert) |
| Problem B, A1 Ereignisebene (pooled LR B1_trigger) | Macro-F1 0,807; 168/197; 232 Alerts; 64 FA weit, 37 eng; 0,465 Alerts/h Baseline | `problem_b/fusion_a1a2/zusammenfassung.csv`, `dedup/fehlalarme.csv`, `ff1_positionen.csv` | E |
| A1 je Klasse (pooled LR B1_trigger) | Recall open 0,90/0,88, close 0,56/0,67, motion 1,0, shock 0,88/0,92 (Falte 1/2) | `dedup/je_falte.csv` | E |
| A3 (B+D) | 0,975; 114/117; 3 FA; Latenz 0,248 s; Candidate Recall 0,983 | `problem_b/a3/zusammenfassung.csv` | E |
| A2 (D) | G1 0,37 (176 FA), G2 0,47, G3 0,48; 0/118 ohne App | `problem_b/a2/zusammenfassung.csv`, `ff1_positionen.csv` | E |
| Fusion A1+A3 (B+D) | strict 0,987 / 0 FA / 3 Ziele ohne Alert; fallback 0,953 / 14 FA / 117/117 | `problem_b/fusion_a1a3/zusammenfassung.csv` | E |
| Holdout GEN (1 Run, 10 Ziele open/close) | A1 LR B1_trigger 6/10, 4 FA (falsche Klasse); A3 9/10, 1 FA; A1+A3 strict 9/9, 0 FA; fallback 10/10, 0 FA | `holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `docs/problem_b_gen.md` | U (klein) |
| Stresstest COMBI (1 Run, 11 Ziele) | A1 LR B1_trigger 7/11, 4 FA; A3 11/11, 0 FA; A1+A3 11/11, 0 FA; A2 0/11 | `holdout/combi/kennzahlen.csv`, `docs/problem_b_combi.md` | U (klein) |
| Primärsignatur | `K>C:52 C>K:43` identisch für 49/49/49 open/close/shock | `evaluation/ff1/ff1_primaersignatur.csv` | E |
| Schließen bei aktivem Erschütterungszustand | 26/27 ohne zweiten Frame; LR 9/27 richtig vs. 21/22 inaktiv | `ff1_zustand_haltezeit.csv` | E |
| 5-s-Stufe | nur durch Poll-Überlappung des Öffnens erkannt (n_polls ≥ 10 oder erster_poll < 0,45 s) | `ff1_haltezeit5*.csv` | E |
| Schwellen | B1 untere Grenze kritisch (+0,2 s → 0,752); D6 invariant 0,45–0,75 s | `ff1_sensitivitaet_*.csv` | E |
| Zeitbasis | Drift −165 ppm, keine Aussage ändert sich | `qc/clock_drift/`, `docs/clock_drift_qc.md` | QC |
| Live-Test 02.10. | Tracker = Offline-Pipeline (Replay exakt), Nachspielbarkeit | `live_logs/`, `docs/problem_b_live_beobachtungen.md` | T (kein Evaluationsnachweis) |

---

## 7. Beispiel FF1: E-W-B run02, Öffnen des Fensters (Trial 2), vom Frame bis zur Meldung

Alle Werte aus den genannten Dateien gelesen (21.10.2026).

| Schritt | Datei | Was dort steht |
|---|---|---|
| Rohframe | `dataset/events/E-W-B/run02/*.pcap` → `extracted/zigbee/E-W-B/run02/…csv` | Frame 217, `frame_time_epoch` 1787673302,771279 (2026-08-25 15:55:02,771 UTC), 52 B, `wpan_src16` 0x748c → 0x0000, NWK-Datenframe (0x0000), Security-Counter 46498, Sequenz 215, PAN 0x3dda. Nutzlast verschlüsselt. |
| Aufbereitung | `prepared/zigbee/E-W-B/run02/E-W-B_run02_ZIGBEE.csv` | `epoch_ns` 1787673302771279000, `t_rel_s` 160,931, `is_retransmission` False |
| Referenz Funk | `ground_truth/zigbee_events.csv` (Profil `zigbee_gt`) | ShutterContact OPEN (Bit 0: 0→1), Frame 217, Gerät contact_vibration, nicht zeitunsicher |
| Referenz API | `ground_truth/api_events.csv` | ShutterContact OPEN, `received_epoch_ns` 1787673302902615300 (+0,131 s) |
| Referenz Handlung | `ground_truth/events.csv`, `eval_events.csv` | Label window_open, Trial 2, innerhalb Toleranz |
| Ankertabelle | `analysis_new/events/events_anker.csv` | `event_id` E-W-B_run02_0005, `event_class` window_open, `ereignisart` primaer, `anchor_status` ok, `anker_ns` = Frame 217, `api_minus_zigbee_s` 0,1313; Folgen: shock_from_open onset +1,87 s (0006), restore +31,89 s (0008) |
| Fenster (Problem A) | `features/_windows/windows.csv` | `E-W-B_run02_w00003`, [anker − 0,5; + 4,5] s, Klasse window_open, kind ereignis |
| Merkmale | `features/_roh/merkmale_roh.csv`, `problem_b/kandidaten_roh.csv` | n_k2c_52 = 2, n_k2c_51 = 0, n_k2c_43 = 0, n_k2c_sonst = 0, n_c2k_43 = 2, n_c2k_48 = 0, n_c2k_sonst = 0, zweiter_52_vorhanden = 1, n_polls = 8, erster_poll_s = 0,503, poll_abstand_median_s = 0,501, n_ack_pending = 2, zweiter_52_abstand_s = 1,871 (der zweite 52-B-Frame ist die induzierte Erschütterung 0006) |
| Falte | `features/_folds/folds.csv` | Schema pooled, Falte 2 (E-W-B run02 im Test); Bezug `_folds/bezug/pooled_f2.json` |
| Problem A (OOF) | `evaluation/problem_a/ablation_kern+abstand/vorhersagen.csv` | LR, RF, D7: window_open |
| Problem B Kandidat | `problem_b/kandidaten_roh.csv` | `E-W-B_run02_k00005`, Knoten k1, `r1_rolle` root (voriger Root k00004 liegt 60,9 s davor), Kontext vollständig |
| Referenz am Kandidaten | `problem_b/kandidaten_gt.csv` | `gt_typ` ziel:window_open, `gt_primaer_id` E-W-B_run02_0005 |
| Klassifikation | `problem_b/klassifikation/vorhersagen.csv` | pooled/LR/Falte 2: window_open, p = 0,99998; RF window_open 0,887; D7 window_open |
| B1_trigger | `problem_b/dedup/meldungen.csv` | `shock_active_davor` False, `unterdrueckt` False, `gemeldet` True → Meldung window_open bei t0 + 4,6 s |
| A3-Kandidat | `problem_b/a3/kandidaten_roh.csv` | `E-W-B_run02_a3_0005`, Beginn 1787673302761167709 (−0,010 s vor dem Frame), `nutzlast_vom` 1004, `folge` „4226|1551 > 781|1457 > neu 1004|31“, `entscheidbar_ns` +0,272 s |
| A3-Regel | `problem_b/a3/alerts.csv`, `tabelle.csv` | 1004 → window_open (Tabelle der Trainingsruns), A3Folge: Alert window_open |
| Fusion A1+A3 | `problem_b/fusion_a1a3/roots.csv` | Paar (k00005, a3_0005), Versatz −0,0101 s, strict = fallback = window_open, Entscheidung bei `entscheidbar_ns` (+0,272 s statt +4,6 s) |
| Bewertung | `fusion_a1a3/zusammenfassung.csv` (B+D, strict) | zählt als richtig gemeldetes Zielereignis |

Nebenbefund derselben Kette: der nächste Root k00007 (Schließen bei +29,97 s, Haltezeit ≈ 30 s) wird von LR als window_open vorhergesagt (p ≈ 1,0) und zählt als falsche Klasse am Ziel; A3 meldet ihn über 1006 richtig als window_close. Das ist der Mechanismus hinter „Schließen bei aktivem Erschütterungszustand“ (`ff1_zustand_haltezeit.csv`).

---

## 8. FF2 (`03_IDS/`): Konsistenzprüfung A1 ↔ A3

### 8.1 Idee und Beobachterstellung

Der Betreiber sieht am Pi passiv den Funk (A1, ohne Schlüssel) und den Long-Poll-Verkehr seines eigenen Clients (A3, nur Metadaten). FF2 fragt, ob zu jedem aus A1 rekonstruierten Sensorereignis die erwartete lokale Zustellung (A3-Block mit tabellenbekannter Nutzlast) im Zeitfenster erscheint, unter welchen Beobachtungsbedingungen das beurteilbar ist, und wie Fehler von A1/A3 die Entscheidungen verändern. Referenzen (Klartext, Schlüssel, Labels, Client-Log) dienen nur der Bewertung. Spezifikation v1 (19.10.2026) ist eingefroren; Änderungen nur als v2.

### 8.2 Die Kette

1. **Eingaben (`ids/eingaben.py`, Schicht S und R):** `runs()` wählt die 27 B/D-Runs (`a3/kandidaten_runs.csv`, Auswertung „B+D combined“, Rolle test, ohne GEN/COMBI) und hängt das Gültigkeitsfenster an. `a1_classifier(r, modell)` liest die A1-Alerts der eingefrorenen Pipeline aus `dedup/meldungen.csv` (Schema pooled, B1_trigger; Roots mit `gemeldet`/`unterdrueckt`). `a1_oracle(r)` bildet aus `events_anker.csv` die ideale A1-Eingabe (Ziele mit sicherem Anker = Alert; induzierte Erschütterungen und Rückstellungen als Roots ohne Alert). `a3_detektor(r)` liest `a3/kandidaten_roh.csv` und ordnet über `holdout/artefakte/a3_tabelle_primary.csv` die Meldungsart zu (`unknown` sonst). `a3_oracle(r)` nimmt die Klartext-Zustellungen aus `api_events.csv`. `client_zyklen(r)` liest jede Long-Poll-Antwort aus `longpoll_events*.jsonl` (Fehlerantwort ja/nein). `eth_frames`, `zigbee_frames` laden die aufbereiteten Pakete über `analyse_kern.lade_kanal`.
2. **Beobachtungsqualität (`ids/zustand.py`, Klasse `Zustand`):** aus eth0 die Zeiten der 8444-SYN des Clients, aller 443-Pakete, aller Pakete; aus Zigbee die Counter-Sprünge je Knoten (Datenframes Knoten→Koordinator, Sprung > 1). `at(t, knoten)` liefert kausal (nur Daten ≤ t): `a3_pfad` aktiv (SYN ≤ 40 s) / fehlerschleife (≥ 4 Aufbauten in 10 s) / inaktiv; `eth0_still` (30 s); `a2_luecke` (30 s, nur Kontext); `a1_funk` luecke (Sprung ≤ 60 s zurück) / ok. `fehlausloesung(von, bis)` liefert Lückenmetriken und Zeitanteile je Run.
3. **Entscheider (`ids/entscheider.py`):** `paare_kausal_fenster` ordnet jedem A1-Alert in Zeitfolge den nächsten freien A3-Eintrag im Fenster [root − 0,5 s; root + 1,5 s] zu (eins zu eins). `t_dec = max(root + 4,6 s, entscheidbar_ns)`. Ausgänge: IDS0 `konsistent`, wenn der gepaarte Eintrag tabellenbekannt ist (open, close, motion, shock, restore), sonst `alarm`; IDS0_naiv `konsistent` bei irgendeinem gepaarten Eintrag; IDS1 wie IDS0, aber `nicht_entscheidbar` mit Grund `pfad:*` (a3_pfad ≠ aktiv oder eth0_still) bzw. `funk:luecke`, wenn kein Zustellnachweis vorliegt. `klassenkonflikt` (A1-Klasse ≠ A3-Meldungsart) nur als Spalte. Roots ohne Alert erhalten `keine_entscheidung`. `entferne_a3()` ist E2 (synthetische Nichtbeobachtung).
4. **Referenz (`ids/referenz.py`):** je Entscheidung drei unabhängige Referenzgrößen: `ref_sensormeldung` (ja | restore | induziert | unsicher | nein, aus `gt_typ`), `ref_zustellung` (ja im Fenster | verspaetet bis +60 s | nein, aus `api_events`), `ref_pfad` (verfuegbar | unzuverlaessig | gestoppt | unbekannt, aus dem Client-Log in den 40 s vor `t_dec`). `kategorie()` bildet daraus die 14 disjunkten Bewertungskategorien der Matrix (richtig, begruendet, uebersehen, uebersehen_durch_enthaltung, unbegruendet_a1_fehlalarm, unbegruendet_a1_fehlalarm_rueckstellung, unbegruendet_zustellung_vorhanden, alarm_bei_nicht_verfuegbarem_pfad, enthaltung_korrekt, enthaltung_unbegruendet, enthaltung_bei_a1_fehlalarm, konsistent_ohne_referenz, a1_fehlen, folgeereignis_ohne_alert).
5. **Metriken (`ids/metriken.py`):** `zusammenfassung` je Zelle und Variante (Entscheidungen, Ausgänge, Kategorien, unbegründete Alarme je Stunde über 31,06 h bzw. 25,98 h Baseline, Anteil nicht entscheidbar, Klassenkonflikte); `fehlerbilanz` je Sensormeldung (117 Ziele, `gt_typ` ziel:*) mit Stufe ok | a1_fehlen | a1_klasse_falsch | a3_fehlt | a3_nur_unknown | a3_ausserhalb_fenster (Priorität in dieser Reihenfolge).
6. **Treiber (`scripts/run_e0_ff23.py`):** vier Zellen (A1 Oracle/Classifier × A3 Oracle/Detektor) plus classifier_rf und classifier_d7 × Detektor; je Run Zustand aufbauen, entscheiden, bewerten; Ausgaben deterministisch, `manifest.json` mit SHA-256 der Eingaben, Spezifikationsversion und Konstanten.

### 8.3 Parameter (Spezifikation v1, `ids/konfig.py`)

| Parameter | Wert | Herkunft (Entwicklungsdaten) |
|---|---|---|
| Fenster Paarung | [−0,5; +1,5] s | A3-Latenz und +781-B-Fälle der Entwicklungsruns, Drift |
| Entscheidungszeit | root + 4,6 s bzw. `entscheidbar_ns` | FF1 Live-Tracker |
| Zustellnachlauf | bis +60 s = `verspaetet` | festgelegt |
| 8444-Pfad inaktiv | kein Client-SYN in 40 s | Takt 31,31 s (Baselines B) |
| Fehlerschleife | ≥ 4 Aufbauten in 10 s | 1,33-s-Takt in B-LONG |
| eth0-Stille, 443-Lücke | 30 s | 443-Lebenszeichen 10 s |
| Counter-Sprung | ≤ 60 s zurück | festgelegt |
| Client-Log-Referenz | Zyklus in den 40 s vor t_dec | wie Pfadindikator |
| Nutzlasttabelle | 8 Werte, alle 43 Entwicklungsruns | `train_final_holdout.py` |

Alle Schwellen sind an E0 entwickelt; E0-Kennzahlen sind Entwicklungskennzahlen. Unabhängig wären nur E1/E7.

---

## 9. Modultabelle FF2 (`03_IDS/`)

| Datei | Funktion | wichtige Helper | Input | Output | Bedeutung | nachfolgend | Status |
|---|---|---|---|---|---|---|---|
| `ids/konfig.py` | Pfade, Konstanten, `sys.path` auf `02_BL_events` | importiert `ACK_FRIST_NS`, `KOPPLUNG_TOLERANZ_S`, `NACH_NS`, `VOR_NS` | – | – | Spezifikation v1 in Code | alle | aktiv (eingefroren v1) |
| `ids/eingaben.py` | Loader S und R | `runs`, `a1_classifier`, `a1_oracle`, `a3_detektor`, `a3_oracle`, `anker`, `client_zyklen`, `eth_frames`, `zigbee_frames`, `eingabedateien` | eingefrorene FF1-Ausgaben, GT, Client-Logs | DataFrames | nur Entwicklungsruns (faltenbasierte Dateien) | run_e0_ff23 | aktiv |
| `ids/zustand.py` | Beobachtungsqualität | `Zustand.at`, `a3_pfad`, `eth0_still`, `a2_luecke`, `a1_funk`, `fehlausloesung`, `_zeitanteil` | eth0-, Zigbee-Frames | Zustand je t, Kennzahlen je Run | FF2.1 | entscheider, run_e0 | aktiv |
| `ids/entscheider.py` | Paarung, IDS0/IDS0_naiv/IDS1, E2 | `paare_kausal_fenster`, `entscheide`, `entferne_a3` | Roots, A3, Zustand | Entscheidungstabelle | FF2.2 | referenz | aktiv |
| `ids/referenz.py` | Bewertung | `_sensormeldung`, `_zustellung`, `_pfad`, `kategorie`, `bewerte` | Entscheidungen, api_events, Client-Zyklen | Kategorien je Variante | FF2.2/2.3 | metriken | aktiv |
| `ids/metriken.py` | Kennzahlen | `zusammenfassung`, `fehlerbilanz` | bewertete Entscheidungen | Tabellen | Nenner, Stufen | run_e0 | aktiv |
| `scripts/run_e0_ff23.py` | E0 und FF2.3 | – | alle Loader | `output/e0_entscheidungen.csv`, `e0_zusammenfassung.csv`, `e0_fehlerbilanz.csv`, `e0_indikatoren.csv`, `e0_indikatoren_zeitanteile.csv`, `e0_counter_spruenge.csv`, `e0_population.csv`, `manifest.json` | Hauptauswertung FF2 auf E0 | make_thesis_material | aktiv |
| `scripts/make_thesis_material.py` | LaTeX-Tabellen, Abbildungen | eigener Tabular-Writer (kein jinja2) | e0_* | `output/thesis/tab_e0_zellen.tex`, `tab_fehlerbilanz.tex`, `tab_indikatoren.tex`, `abb_architektur`, `abb_e0_bewertung`, `abb_counter_latenz` (.pdf/.png) | Thesis-Material | – | aktiv |
| `scripts/phase2_statusreports.py` | Statusreports ohne Wechsel | – | Rohframes aller 43 Runs, Roots | `output/phase2/sr_*.csv`, `abb_statusreports` | Ursache der 14 A1-Fehlalarme (Periode 7 201,3 s) | – | aktiv (explorativ) |
| `scripts/phase2_a3_nutzlast.py` | +781-B-Verschmelzung | – | A3-Kandidaten, Blöcke | `output/phase2/a3_nutzlast*.csv`, `abb_a3_phase` | Ursache tabellenfremder Nutzlast (Zyklusphase ≈ 1,04 s) | – | aktiv (explorativ) |
| `tests/test_ids.py` | 6 Tests | – | output, Module | pytest | Paarung ≡ `regeln_fusion.paare_kausal`, Zeitanteile, Counter = GT, byteidentische Wiederholung | – | QC |
| `scripts/run_e1e7.py`, `g1_pfadbaseline.py`, `g2_abdeckung.py`, `scripts/pi/*` | – | – | – | – | siehe `MASTERARBEIT_RESTPLAN.md` | – | geplant |

E0-Ergebnisse (`output/e0_zusammenfassung.csv`, Status E): Oracle×Oracle 117 Entscheidungen, alle richtig; Classifier LR×Detektor 143 Entscheidungen, 128 konsistent, 15 Alarme IDS0 (14 Statusreports ohne Wechsel = unbegruendet_a1_fehlalarm, 1 Zustellblock 1785 B = unbegruendet_zustellung_vorhanden), IDS0_naiv 14, IDS1 = IDS0 in allen Entscheidungen (0 Enthaltungen); 2 A1-Fehlen, 60 Roots ohne Alert (Folge/Rückstellung/unterdrückt), 29 Klassenkonflikte; 0,483 unbegründete Alarme je Stunde (0,462 auf Baseline). Fehlerbilanz LR×Detektor: 98 ok, 16 a1_klasse_falsch, 2 a1_fehlen, 1 a3_nur_unknown.

---

## 10. Beispiel FF2: derselbe Root E-W-B run02 k00005 bis zur bewerteten Entscheidung

Zeile aus `03_IDS/output/e0_entscheidungen.csv`, Zelle `classifier_lrxdetektor`:

| Schritt | Wert | Herkunft |
|---|---|---|
| Root (S, A1) | `E-W-B_run02_k00005`, `root_ns` 1787673302771279000, `a1_klasse` window_open, `a1_alert` True, Knoten 0x748c | `eingaben.a1_classifier` ← `dedup/meldungen.csv` |
| A3-Kandidaten im Fenster [−0,5; +1,5] s | `E-W-B_run02_a3_0005` bei −0,0101 s, Nutzlast 1004 → window_open, `entscheidbar_ns` +0,272 s | `eingaben.a3_detektor` ← `a3/kandidaten_roh.csv`, Tabelle |
| Paarung | eins zu eins, nächster freier Eintrag → a3_0005 | `entscheider.paare_kausal_fenster` |
| Entscheidungszeit | `t_dec` = max(root + 4,6 s; +0,272 s) = root + 4,6 s = 1787673307371279000 | `entscheider.entscheide` |
| Zustand bei t_dec | `a3_pfad` aktiv, `eth0_still` False, `a2_luecke` False, `a1_funk` ok | `Zustand.at` |
| Ausgänge | IDS0 konsistent, IDS0_naiv konsistent, IDS1 konsistent, `klassenkonflikt` nein | `entscheider` |
| Referenz | `ref_sensormeldung` ja (gt_typ ziel:window_open), `ref_zustellung` ja (API OPEN bei +0,131 s), `ref_pfad` verfuegbar (Client-Zyklus ohne Fehlerantwort in den 40 s vor t_dec) | `referenz.bewerte` |
| Bewertung | richtig / richtig / richtig | `referenz.kategorie` |
| Fehlerbilanz | Sensormeldung E-W-B_run02_0005: Stufe ok | `metriken.fehlerbilanz` |

Dieselbe Sensormeldung in der Zelle `oraclexoracle`: Root = Anker 0005, A3-Oracle = API-Ereignis bei +0,1313 s, t_dec identisch, konsistent, richtig. Die induzierte Erschütterung 0006 (+1,87 s) ist im Oracle ein Root ohne Alert (`folgeereignis_ohne_alert`), im Classifier wegen R1 kein Root (immediate_followup). Weitere vollständig nachverfolgte Fälle (A1-Fehlalarm durch Statusreport, 1785-B-Block, B-LONG-Fehlerschleife) stehen in `03_IDS/docs/FALLBEISPIELE.md`.

---

## 11. Veraltet, Archiv, experimentell: was nicht mehr zählt

- **Alte Pipeline bis `freeze-angreifer-v2` (18.09.2026):** `_features/`, `_models/`, `analysis_pipeline/_analyze_*.py`, `docs/generalisieren/`; die zugehörige Dokumentation in `docs/evt-old/` wurde am 21.10.2026 gelöscht (Git-Historie), erhalten ist nur `IDS_Projekt_Anmerkungen.md`. Dort stammen die Zahlen der Thesis-Abschnitte „Initiale Segmentierung“, „Angepasste ereignisbasierte Segmentierung“, „Online-Merkmalsbildung“, die LSTM-Anhänge und die alten Online-Kennzahlen (`online_E-W-B-GEN_run01.json`) her. Diese Zahlen gelangen nur über `make_thesis_numbers.py --alte-behalten` in `zahlen.tex` und sind nicht neu berechnet.
- **Live-Läufe vom 02.10.2026** (`live_logs/`, `docs/problem_b_live_beobachtungen.md`): Nachweis, dass der Tracker nachspielbar ist; keine Evaluationsgrundlage; Drift-Beobachtung.
- **Pilot-Aufnahmen** (`capture_pilot.sh`, P-*): Vorlage für E1; keine Pilotdaten im Entwicklungssatz.
- **Phase-2-Analysen** (`03_IDS/output/phase2/`): explorativ; sie erklären Ursachen, ändern keine Regel.
- **Prüfberichte in `MA-script/*.md`:** Entscheidungshistorie; Zahlen dort können älter sein als die CSV-Dateien. Verbindlich sind die Ausgaben und dieses Dokument mit `MASTERARBEIT_FF_NACHWEISE.md`.

---

## 12. Wo liegt was (Kurzreferenz)

| Frage | Datei |
|---|---|
| Welche Runs gibt es, wie lang, gültig? | `prepared/run_index.csv`, `03_IDS/output/e0_population.csv` |
| Alle Sensormeldungen mit Anker | `analysis_new/events/events_anker.csv` |
| Alle A1-Alerts (eingefroren) | `problem_b/dedup/meldungen.csv` (pooled, lr, B1_trigger) |
| Alle A3-Kandidaten und Alerts | `problem_b/a3/kandidaten_roh.csv`, `alerts.csv` |
| Fusionsentscheidungen | `problem_b/fusion_a1a3/roots.csv` |
| Holdout- und COMBI-Kennzahlen | `holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv`, `holdout/combi/kennzahlen.csv` |
| FF1-Nachauswertungen | `evaluation/ff1/*.csv` |
| FF2-Entscheidungen | `03_IDS/output/e0_entscheidungen.csv` |
| Thesis-Tabellen/Abbildungen FF2 | `03_IDS/output/thesis/`, `output/phase2/` |
| Thesis-Zahlen FF1 | `BA-latex/content/zahlen.tex` (aus `pipeline_output/thesis/zahlen.tex`) |
| Freeze-Entscheidungen | `02_BL_events/docs/problem_a_freeze.md`, `problem_b_freeze.md`, `03_IDS/docs/SPEZIFIKATION_v1.md` |
