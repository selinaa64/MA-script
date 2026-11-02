# Bestandsaufnahme FF1: Netzwerkanalyse, Ereignisrekonstruktion, Evaluation (Phase 1, 29.10.2026)

Zweck: überprüfbare, rein lesend erstellte Bestandsaufnahme der Implementierung in `02_BL_events/` als Grundlage für die Thesis-Kapitel „Analyse des Netzwerkverkehrs“ und „Methodik und Implementierung der Ereignisrekonstruktion (FF1)“ sowie das Ergebniskapitel. Grundlage sind der Code und die Ergebnisdateien im Arbeitsstand vom 29.10.2026 (HEAD `54060dc`, 26.10., plus uncommittete Änderungen vom 27.10.). Die vorhandenen Markdown-Dokumente (`MASTERARBEIT_PIPELINE_VERSTEHEN.md`, `docs/*.md`, README) wurden nur als Hypothesen benutzt und am Code geprüft; Abweichungen stehen in Abschnitt F.

Vorgehen: sechs parallele Teilprüfungen (Stufen 0–4a und Datensatz; Netzwerkanalyse; Problem A; Problem B inkl. Holdout; FF1-Nachauswertung und Thesis-Zahlen; Statusklassifikation und Aufrufgraph) plus eigene Stichproben an Konstanten, Pfaden, Versionierung und Ergebnis-CSVs. Nichts wurde geschrieben außer dieser Datei, kein Pipeline-Skript ausgeführt.

Kennzeichnung in diesem Dokument: **[N]** nachgewiesen (Code, Datei, Git), **[I]** begründete Interpretation, **[O]** offen.

Pfade ohne Präfix sind relativ zu `02_BL_events/`; Ausgaben liegen unter `pipeline_output/` (kurz `po/`). Thesis: `C:\Users\selin\OneDrive\masterarbeit\BA-latexNEW\BA-latexNEW\BA-latex\content\`.

---

## A. Technische Gesamtübersicht

### A.1 Das System in einem Absatz

Ein Raspberry Pi ist Router des Bosch-Controllers, Messpunkt und Long-Poll-Client zugleich. Er zeichnet parallel den verschlüsselten Zigbee-Funk (nRF-Sniffer, Kanal 11, DLT 230) und den TLS-Verkehr des Controllers auf eth0 auf. Die FF1-Pipeline extrahiert daraus **ohne Netzwerkschlüssel** Paketmetadaten (Stufe 1, Wireshark-Profil `angreifer`), bildet aus Tastendruck-Labels, Long-Poll-Klartext und entschlüsseltem Funk (Profil `zigbee_gt`, nur Stufe 3b') eine Bewertungsreferenz, charakterisiert den Verkehr (Blöcke, Takte, Hintergrund, Primärsignatur) und rekonstruiert Sensorereignisse an drei Beobachtungspositionen: **A1** Zigbee-Funk (52-B-Datenframe als Kandidat, 13 Metadatenmerkmale im Fenster −0,5/+4,5 s, logistische Regression, Nachverarbeitung R1/B1), **A3** lokaler Long-Poll tcp/8444 (Abweichung vom Leerlaufzyklus, Nutzlasttabelle) und **A2** Cloud tcp/443 (Blöcke außerhalb des Hintergrunds, nur mit verbundener App ereignisgekoppelt). Eine Fusion A1+A3 kombiniert beide. Die FF2-Implementierung (`03_IDS/`) liest ausschließlich eingefrorene FF1-Ausgaben.

### A.2 Verzeichnisse und Module mit Status

| Verzeichnis / Datei | Inhalt | Status (eigene Prüfung, Abschnitt D) |
|---|---|---|
| `dataset/` | Rohdaten, 46 Runs / 92 pcaps in `baselines/`, `events/`, `generalization/`; je Run `<cond>_<run>_ETH0.pcap` (intern pcapng, ns), `<cond>_<run>_ZIGBEE.pcap` (pcap, µs, Snaplen 255), `labels.csv`, `qc.csv`, in B/D `longpoll_events*.jsonl` | Daten, unveränderlich |
| `capture_baseline.sh`, `capture_event_final.sh` (v13), `start_longpoll.sh`, `sniffer_file/nrf802154_sniffer.py` | Aufnahme am Pi; Long-Poll-Client (curl, ein `RE/subscribe`, `RE/longPoll` 30 s, kein Retry, keine Erneuerung) | aktiv als Erhebungsbeleg |
| `capture_pilot.sh` | schreibt nach `dataset_pilots/` (existiert nicht) | unklar / verwaist |
| `run_pipeline.py` | führt Stufen 0–4a und Prüfer aus (`SCHRITTE`, `PRUEFUNGEN`) | aktiv |
| `extract_fields/` | Stufe 0 (`extract_metadata.py`), Stufe 1 (`extract_packets.py`) | aktiv, eingefroren |
| `prepare/` | Stufen 2a–3d: Run-Index, aufbereitete Pakete, Labels, API-Referenz, Zigbee-Referenz, Bewertungsreferenz, Sperrintervalle | aktiv, eingefroren (E7-Anpassungen 21.10.) |
| `analysis_pipeline/analyze_traffic.py` | Stufe 4a Verkehrskennzahlen | aktiv |
| `analysis_pipeline/**/helper_*.py`, `check_capture_meta.py`, `helper_clock_drift.py` | Prüfer je Stufe, nur lesend | aktiv (QC) |
| `analysis_pipeline/make_thesis_numbers.py` | `po/thesis/zahlen.tex` (LaTeX-Makros) nur aus Stufen 0–4a und Drift-QC | aktiv, uncommittet geändert |
| `analysis_pipeline/_analyze_*.py` | alte Analyse (JSONs in `po/_analysis`) | historisch |
| `NEW_analysis_captures/` | Verkehrsanalyse: `analyse_kern.py` (3749 Z., Bibliothek), `analyze_baseline.py`, `analyze_events.py`, Drift-QC | aktiv, eingefroren |
| `features/` | Problem A: Fenster, Merkmale, Feature-Sets | aktiv, eingefroren |
| `models/` | Problem A: Falten, Bezug je Falte, Training, Robustheit, Drift-Sensitivität Stufe 2 | aktiv, eingefroren |
| `problem_b/` | Problem B: Kandidatenströme A1/A2/A3, Regeln, Klassifikation OOF, Dedup, Fusion, Finalisierung, Holdout, Stresstest, Live | aktiv, eingefroren (Tag 06.10.) |
| `ff1_auswertung/` | FF1-Nachauswertung: 14 Skripte, 6 Testdateien (41 Tests) | aktiv; 5 Skripte, 2 Tests, 21 CSV **untracked** |
| `tests/test_invarianten.py` | 59 Invariantentests über alle Stufen | aktiv |
| `tests/archiv_test_invarianten_v01.py`, `_features/`, `_models/`, `po/_*` | Archivpipeline bis `freeze-angreifer-v2` (18.09.) | historisch, nicht mehr lauffähig |
| `utils/configs.py`, `fields.py`, `utils.py` | Pfade, Datensatzrollen (uncommittet), tshark-Feldlisten, Pfad-Parsing | aktiv |
| `docs/` | Freeze- und Belegdokumente (Abschnitt D.5) | Beleg / Pflege |
| `live_logs/` | vier Live-Läufe 02./04.10. (51 Dateien, versioniert) | Beleg, keine Evaluation |
| `03_IDS/` | FF2, liest FF1-Ausgaben (Abschnitt B.9) | außerhalb des Auftrags, nur Schnittstelle geprüft |

### A.3 Datensatz **[N]**

`po/prepared/run_index.csv`: 46 Runs, alle `usable=True`, 24 Spalten. Nachtrag 30.10.: der Datensatz enthält seit dem 29.10. zusätzlich `E-V-B/run03` (E7 Lauf 2), der noch nicht durch die Stufen 0–4a gelaufen ist (dann 47 Runs, 94 pcaps); die `configs.py`-Rollen sind seit Commit c358e2c (30.10.) versioniert. Bedingungen und Rollen (`utils/configs.py:270–309`):

| Gruppe | Bedingung | Runs | Bedeutung | Rolle |
|---|---|---|---|---|
| baselines | B-A 2, B-B 4, B-C 1, B-D 2 | 9 | 15 min, Konfiguration A–D | Entwicklung |
| | B-LONG 1, B-LONG-A 1 | 2 | 24 h (B), 12 h (A) | Entwicklung |
| | B-SESSION 2 | 2 | Client an, App nach 60 s geöffnet, nach 180 s geschlossen | Entwicklung |
| events | E-W/E-M/E-S × A, C, D je 2; × B je 4 | 30 | W = Fenster, M = Bewegung, S = Erschütterung | Entwicklung |
| | E-COMBI 1 | 1 | Fenster + Bewegung überlagert, Konfiguration B | Stresstest |
| | E-V-B 1 | 1 | E7 Abonnementverfall (22.10.), FF2 | E7 (nur Stufen 0–3) |
| generalization | E-W-B-GEN 1 | 1 | Holdout, OOD-Hold-/Gap-Plan | Holdout |

Konfigurationen: A = App zu / kein Client, B = App zu / Client, C = App offen / kein Client, D = App offen / Client (`capture_baseline.sh:43–49`, `capture_event_final.sh:200–216`). Aufnahmedaten: 13.–30.08.2026 (Kern), 15./16.09. (GEN, B-LONG-A, Ablationsruns), 22.10. (E-V-B) (`po/extracted/metadata/capture_meta.csv`). Entwicklungssatz = 43 Runs (13 Baselines + 30 Ereignisruns), gültige Dauer 47,22 h (Ereignis 8,50 h, Baseline 38,72 h).

Hinweis: Die Pflegedoku `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §3 nennt noch „45 Runs, 90 pcaps“; seit 22.10. sind es 46/92 (E-V-B).

---

## B. Verarbeitungskette

Jeder Schritt: Aufgabe · Eingaben · Umsetzung mit Parametern (Datei:Zeile) · Ausgaben (Zeilenzahl der vorhandenen Datei) · Konsument · Anmerkungen.

### B.1 Aufnahme am Pi (außerhalb der Pipeline) **[N]**

- `capture_event_final.sh`: Long-Poll-Start nur in B/D (`:587–641`), API-Check, parallele Aufnahme `tshark -i eth0` und nRF-Sniffer, Trials per ENTER mit `date +%s.%N` (`:805–831`), Post-Roll 60 s, Live-QC: nächster 52-B-Frame von `0x748c` binnen ±1,5 s um Open/Close-Label (`:117`, `:1088ff.`). Hold-Pläne je Run fest (E-W-B run01 = 5/15/28/40/120 s, `:247–270`), Gap-Pläne E-W 90–150 s, E-S 60–110 s, E-M 220–290 s. Sensor-Kurzadressen 0x748c (Kontakt/Erschütterung), 0x7995 (Bewegung).
- `start_longpoll.sh`: `RE/subscribe` liefert POLL_ID, Endlosschleife `RE/longPoll [POLL_ID, 30]`, Antwort als JSON-Zeile mit `received_epoch = time.time()`; **keine Erneuerung, kein Retry**, Fehlerantworten werden als normale Zeile protokolliert.
- `nrf802154_sniffer.py` (Nordic): Systemzeit nur beim ersten Frame, danach nRF-Timer (`:102–145`) → lineare Drift zur Pi-Uhr (gemessen ≈ −165 ppm, Abschnitt B.4).
- Baselines: `capture_baseline.sh` startet **keinen** Long-Poll-Client; die `longpoll_events_baseline.jsonl` in B-B/B-D/B-LONG/B-SESSION und vier frühen Ereignisruns tragen den Default-Dateinamen aus `start_longpoll.sh:14` und wurden offenbar von Hand abgelegt **[I]**.
- E-V-B wurde mit `03_IDS/scripts/pi/capture_e7.sh`/`e7_lib.sh` aufgenommen (kein `qc.csv`, dafür `e7_timeline.csv`).

### B.2 Stufen 0–4a (`run_pipeline.py`) **[N]**

| Stufe | Skript (letzte Änderung) | Eingabe | Kernregeln / Parameter | Ausgabe (Zeilen) | Konsument |
|---|---|---|---|---|---|
| 0 | `extract_fields/extract_metadata.py` (09.10.) | alle pcaps | `capinfos -T -m -Q -K -P`, 13 Felder, SHA-256; Datei wird komplett neu geschrieben | `po/extracted/metadata/capture_meta.csv` (92) | Stufe 1, Helper, 4a |
| 1 | `extract_fields/extract_packets.py` (10.10.) | pcaps | tshark, Profil `angreifer` (`:41`), `tcp.desegment_tcp_streams:FALSE`; ETH0 24 Felder, Zigbee 29 Felder (`utils/fields.py:11–75`); Idempotenz über Manifest | `po/extracted/{eth,zigbee}/<cond>/<run>/*.csv` (46+46), `extraction_manifest.csv` (92; 90 vom 28.09., 2 E-V-B vom 22.10., TShark 4.6.6) | 2a, 2b |
| 2a | `prepare/build_run_index.py` (28.09.) | extracted | `valid_from = max(erste)`, `valid_to = min(letzte)` beider Kanäle (`:110–111`); fehlender Kanal → `usable=False` | `po/prepared/run_index.csv` (46) | alle folgenden |
| 2b | `prepare/build_prepared_packets.py` (28.09.) | extracted, run_index | stabil nach `epoch_ns` sortieren, auf Fenster beschneiden, `t_rel_s`, `iat_s`, `pkt_index`; Zigbee `is_retransmission` = zweites Vorkommen von (`wpan_src16`, `zbee_sec_counter`) (`:74–94`) | `po/prepared/{eth,zigbee}/…` (46+46), `prepare_manifest.csv` (92) | Analyse, Fenster, Problem B |
| 3a | `prepare/build_ground_truth.py` (24.09.) | `labels.csv` | Sensor-Labels window_open/close, motion, shock; Marker app_open/close; keine Toleranz | `ground_truth/events.csv` (234: 230 Sensor + 4 Marker), `run_gt.csv` (46; `has_longpoll_gt` = Datei existiert) | 3c, 3d |
| 3b | `prepare/build_api_ground_truth.py` (21.10.) | `longpoll_events*.jsonl` | je `result[]` eine Zeile, Zeit = `received_epoch`; Dienste ShutterContact/VibrationSensor/LatestMotion; **`error`-Antworten werden still übersprungen** (`:109–110`) | `api_events.csv` (302: 288 Sensor), `api_run_gt.csv` (30) | 3c, Analyse, IDS |
| 3b' | `prepare/build_zigbee_ground_truth.py` (21.10.) | pcaps via tshark Profil `zigbee_gt` | Filter `zbee.sec.counter && wpan.src16 != 0x0000`; Meldung = Bitwechsel im IAS-ZoneStatus (Cluster 0x0500) (`:227–258`); Startzustand 0 (`startannahme`); Counter-Lücke bis `COUNTER_JUMP=100` setzt `zeit_unsicher` (`:215–225`); Abnahme gegen API `ABNAHME_DT −0,1…1,5 s` (`:113`), Ausschluss GEN/COMBI/E7 (`:114`) | `zigbee_events.csv` (451), `zigbee_counter_gaps.csv` (12, alle 1 Frame), `zigbee_run_gt.csv` (46) | 3c, 3d, Analyse (Anker) |
| 3c | `prepare/build_eval_reference.py` (21.10.) | 3a, 3b, 3b' | genau eine Quelle je Run: `api` wenn `has_longpoll_gt` und nicht E7, sonst `zigbee` (`:239–263`); Label↔Meldung gierig nach kleinstem Δt ≤ `MATCH_TOLERANCE_S = 15` (`:89`); Episoden: `shock_from_open/close` bei Kontaktwechsel ≤ `COUPLING_WINDOW_S = 5` davor (`:104`), sonst `shock_standalone`; NO_VIBRATION = restore | `eval_events.csv` (453; api 276 in 20 Runs, zigbee 177 in 13 Runs; 230 Labels zugeordnet) | 3d, Fenster, Problem B, IDS |
| 3d | `prepare/build_busy_intervals.py` (26.09.) | 3c, Counter-Lücken | `sensor_report` [t−60 s, t+150 s] (`PRE_ROLL_S`, `POST_ROLL_S` `:73–74`), `sniffer_loss` um Counter-Lücken, `no_reference` ganzer Run | `busy_intervals.csv` (465: 453 + 12 + 0) | Negativfenster (`features/build_windows.py`) |
| 4a | `analysis_pipeline/analyze_traffic.py` (09.10.) | prepared, capture_meta | Pakete, Bytes, Spanne, Counter-Lücken je Datei; eth0-Pause > 12,0 s als Hinweis (`:87`; Helper nutzt 10,5 s) | `po/analysis/traffic_volume.csv` (92) | `make_thesis_numbers`, Analysekern |

Beobachtbarkeit ohne Schlüssel (Stufe 1): alle Zigbee-Felder außer `zbee_nwk_cmd_id` (laut `analysis_pipeline/extract_fields/helper.py:13–15` durchgehend leer; auch `wpan_src64/dst64` leer). Keine APS-/ZCL-Felder. Richtungen/Geräte werden erst nachgelagert über `wpan_src16/dst16` (0x0000 Koordinator) und Ports 8444/443 zugeordnet; eine Rollen-Tabelle für eth-Adressen existiert nicht.

Zeitverknüpfung: Labels, API-Empfang, eth0 teilen die Pi-Uhr; Zigbee hängt am Sniffer-Timer. **In den Stufen 0–4a gibt es keine Driftkorrektur und keinen expliziten Offset**; die Verknüpfung erfolgt ausschließlich über Toleranzen (15 s, 5 s, −0,1…1,5 s, 60/150 s). Für Runs ≤ 25 min bleibt der Drift < 0,25 s.

Ausschlüsse: In den Stufen 0–4a wird **kein Run ausgeschlossen**; Ausschlüsse wirken erst in `build_zigbee_ground_truth.py:114` (Abnahme), `build_eval_reference.py:59` (E7 → Zigbee-Quelle), `helper_clock_drift.py:40–41`, `features/build_windows.py:175–176`, `NEW_analysis_captures/analyze_events.py:146–153`.

### B.3 Verkehrsanalyse (`NEW_analysis_captures/`) **[N]**

Architektur: alle Analyseschritte liegen im Kern `analyse_kern.py`; `analyze_baseline.py` (13 Baselines, Reihenfolge U1, S3, Z2–Z4, E2, E3, T, KR, K1, F2, `:798–810`) und `analyze_events.py` (30 Ereignisruns, Reihenfolge U1, S, A, Z2–Z4, E2, E3, KR, P, N, F, V, `:1773–1787`) liefern Laden, Prüfung und Durchlauf. Jede Kennzahl ab Z2 in zwei Umfängen `alles` / `ohne_sonderintervalle`. GEN, COMBI, E7 sind nachgewiesen nicht in den Analyseausgaben (`baseline_runs.csv` 13, `events_runs.csv` 30 Zeilen).

| Schritt | Frage | Methode / Parameter (Datei:Zeile) | Herkunft des Parameters | Ausgabe |
|---|---|---|---|---|
| U1 | Inventar | Senderrolle via EUI-64, Rahmenart, Dienst/Sicht; Zeitverlauf 10/60-s-Raster | gesetzt | `*_zigbee_inventar`, `*_eth_inventar`, `auffaelligkeiten`, `zeitverlauf/` |
| S3 / S | Sonder-/Störintervalle | sniffer_loss (Counter-Lücke), systemmeldung, update_download, app_sitzung, client_fehlerschleife, cloud_neuaufbau, verbindung_ausser_takt (`ak:1444–1584`) | DNS-Vorlauf datenbegründet; 30 s/1 s/60 s gesetzt | `baseline_sonderintervalle` (29), `events_stoerintervalle` (6, nur sniffer_loss) |
| Z2 | Pollverhalten je Knoten | Takt = Median der Abstände ≥ 0,5·Q75 (`ak:283–285`) | 0,5 datenbegründet (zweigipflig) | `*_zigbee_knoten`, `*_zigbee_pollfolgen` |
| Z3 | Längen, Austausch-Signaturen | Austausch = Datenframes Knoten↔Koordinator mit Lücke ≤ 2 s (`ak:291`) | datenbegründet | `*_zigbee_laengen`, `*_zigbee_austausch` |
| Z4 | Zähler/Sequenzen | security_counter, mac_seq, nwk_seq; Wiederholungsfenster 10 s | datenbegründet | `*_zigbee_zaehler`, `*_zigbee_wiederholungen` |
| E2 | Blockstruktur eth0 | Blockpause je Dienst = geometrische Mitte des breitesten leeren Tals im log-Histogramm (4 Klassen/Dekade, leer < 0,1 %) (`ak:308–309`, `1735–1772`); Blockklassen exakt und robust (Nutzlast ±1 B) | **TAL_KANTEN/TAL_ANTEIL gesetzt ohne Herleitung**; 1 B datenbegründet | `*_eth_bloecke` (49 922 / 9 233), `*_eth_blockklassen` |
| E3 | Verbindungsverhalten | Aufbau/Abbau/RST/FIN/TLS-Typen je Dienst | – | `*_eth_verbindungen` |
| T | Taktkatalog | Reihen mit ≥ 3 Ereignissen, taktfest = IQR/Median ≤ 0,05 (`ak:330–333`) | **5 % gesetzt** | `baseline_takte` (420) |
| KR | Kandidatenraten je Generator | A1 `zigbee_laenge` (Sensor-Datenframe, `frame_len ∈ (52,)`, `ak:340`); A3 `lp_zyklus` (8444-Verbindung ≠ Leerlaufzyklus `4226|1551 > 781|1457 > 787|31`); A2 `cloud_block` (443-Block nicht Takt, Nutzlast > 0, Klasse nicht Hintergrund) | **52 B aus der Referenz der Ereignisruns** (Kommentar `ak:336–340`) | `*_kandidaten`, `*_kandidaten_zeitpunkte` |
| K1 | Zufallskopplung Funk→eth0 | Anker zufall/kandidat/austausch, Folge a2/a3, ±0,5/1/2/5 s | 0,5 s aus F (D6) | `baseline_koinzidenz` (1328) |
| F2 | Welche Größe verrät die Konfiguration? | 32 Kenngrößen, trennt = disjunkte Wertebereiche und Median-Δ ≥ 5 % | 5 % gesetzt | `baseline_konfiguration` |
| A | Ankertabelle | je `eval_events`-Zeile der nächste freie Frame aus `zigbee_events.csv` mit gleichem service/state, ≤ 10 s (`ae:166`); Status ok / zeit_unsicher / kein_zigbee; Kontext −10/+40 s (`ae:159–160`) | 10 s gesetzt (max. Abweichung 2,38 s) | `events_anker.csv` (390 Zeilen, 37 Spalten) |
| P | Primärsignatur | Ankerframe, ACK ≤ 100 ms gleicher MAC-Seq (`ak:367`), Signatur bis `p_bis_ns` | 100 ms datenbegründet (max 21,3 ms) | `events_primaersignatur` (388) |
| N | Episode | Pollnachlauf, induzierte Erschütterung, Rückstellung | wie Z2 | `events_episode` (388) |
| F | Folgeverkehr | nächster Kandidat je Sicht in ±5 s; A3 zusätzlich 1:1-Paarung Kandidat↔API (bijektiv, sonst Abbruch, `ae:1297–1320`); Toleranztabelle für D6 | 5 s gesetzt | `events_folgeverkehr` (388) |
| V | Ereignis vs. Baseline | Kandidaten/h, A3 mit Ereignisnutzlast, Kopplung A1>A3/A2, Pollfolgen | – | `events_vergleich` (58) |

**Eingefrorener Bezug** `po/analysis_new/baseline/baseline_bezug.json`: `blockpause_s` je Dienst (tcp_443 1,778 s; tcp_8444 0,237 s; dns 1,334 s), `klassen_vertreter` (61 für 443, 9 für 8444), 17 `wiederkehrende_klassen`, `leerlauf_zyklus`; bewusst ohne Zeitstempel (`ak:178–194`). Gelernt aus allen 13 Baselines **inklusive B-SESSION und der Sonderintervalle von B-LONG** (kein Filter in `ak:2550–2558`). Konsumenten: `analyze_events.py` (anwenden), `models/fold_bezug.py:75` (Selbsttest; je Falte neu gelernt), `problem_b/eval_holdout.py:665, 680–684`, `ff1_auswertung/ff1_blockpause_wirkung.py`. `03_IDS/` liest ihn nicht.

**Ankertabelle** `events_anker.csv`: 390 Referenzmeldungen = 200 primär + 120 Rückstellungen + 70 induziert; 384 ok, 4 zeit_unsicher, 2 kein_zigbee; 197 der 200 Primärmeldungen ok. Alle 388 Anker sind 52-B-Frames. API-minus-Zigbee (ok, n = 228): −0,020…1,299 s, Median 0,107 s. Mehrdeutigkeit wird nur als Zählspalte `anker_kandidaten` sichtbar, nicht als Status.

**Zentrale Inhalte der Analyse** (aus den CSVs gelesen): Poll-Takte Kontakt 7,502 s, Bewegung 15,024 s; Kontakt-Austausch `K>C:52 C>K:43` alle 7 201,3 s (2-h-Statusbericht; einzige Quelle von 52-B-Frames in der Baseline, 18 Fälle in B-LONG/B-LONG-A); tcp_443 `35|31` alle 10,0 s (Lebenszeichen); tcp_8444 Leerlaufzyklus 31,31 s; A1-Kandidaten 0,47/h Baseline vs. 51–53/h Ereignis; A3-Kandidaten 3,1/h (B-LONG, davon 74 aus der Fehlerschleife) vs. 46/h Ereignis; Kopplung A1>A3 ±0,5 s: 0/12 Baseline vs. 0,877 (B) / 0,875 (D); A1>A2 ±0,5 s: 0 (A, B) vs. 0,73 (C) / 0,795 (D); F2: nur die App-Achse trennt (5 A2- und 2 A3-Größen), die Client-Achse nirgends.

### B.4 Zeitbasis und Drift (`analyse_clock_drift.py`, `analyse_drift_sensitivitaet.py`, `models/drift_sensitivitaet_stufe2.py`) **[N]**

Theil-Sen über (Laufzeit seit erstem Zigbee-Frame, Versatz) je Run, Quellen a3_paket > a2_block > api; belastbar bei n ≥ 5, MAD ≤ 5 ms, KI ≤ 30 ppm. Ergebnis (`po/qc/clock_drift/drift_je_run.csv`): 14 belastbare Fits, Median −165,1 ppm (−179,5…−155,8); −0,15 s/15 min, −14,26 s/24 h; harte Schranke aus B-LONG-Ende −147 ppm. Sensitivität V0–V3: A3-Block in ±0,5 s 225/228 unverändert; Stufe 2 (04.10.): V0 reproduziert alle 487 272 Vorhersagen, max. Macro-F1-Verschiebung 0,022, nur Cross-Layer-Sichten. **Keine Korrektur im Erkennungspfad**; Toleranz ±0,5 s ist die implizite Behandlung.

### B.5 Problem A: referenzverankerte Fenster, Merkmale, Falten, Modelle **[N]**

- **Fenster** (`features/build_windows.py`): [anker − 0,5 s, anker + 4,5 s) (`:165–166`), nur `ereignisart == primaer` (`:297`); Klassen window_open, window_close, motion, shock (`:170–171`); verworfen bei `kein_zigbee_anker`, `anker_zeit_unsicher`, `ausserhalb_gueltigkeit`, `counter_luecke` (`:302–313`). Negativfenster ohne Sampling aus drei Herkünften mit Vorrang `hn_bericht_52b` (52-B-Frame in Baseline) > `hn_austausch` (Austausch anderer Länge) > `idle_raster` (5-s-Kacheln ab `valid_from_ns`) (`:430–439`), alle gegen `busy_intervals.csv` gesperrt und einzeln gegen alle Meldungen geprüft (Treffer = Abbruch, `:441–445`). Ausschlussliste `AUSGESCHLOSSEN` (`:175–176`) mit Abbruch bei Verstoß. Bestand: 28 158 Fenster = 194 Ereignis (49/48/47/50) + 27 964 negativ (18 / 637 / 27 309). Verlustfluss: 200 → 194 (3 zeit_unsicher, 3 counter_luecke); 457 52-B-Berichte → 18 (439 in Sperren).
- **Merkmale** (`features/build_features.py:215–226`): `a1_kern` 12 (n_k2c_52/51/43/sonst, n_c2k_43/48/sonst, zweiter_52_vorhanden, n_polls, erster_poll_s, poll_abstand_median_s, n_ack_pending), `a1_ablation_abstand` (zweiter_52_abstand_s), `a1_history` (dt_voriger_52_s, voriger_52_im_rueckblick; 65 s Rückblick `:206`), `a2` (a2_n_kandidaten, a2_kandidat_in_toleranz ±0,5 s), `fusion` (fusion_a2/a3_bei_fokus), nicht erlaubt: `a1_nur_qc`, `a2_signatur`, `a3_regel`. Fokus-Knoten = Sender des ersten nicht wiederholten Sensor-Datenframes im Fenster (`:396–404`). Verbotsprüfung `pruefe` (`:531–563`): Meta-, QC-, Zeit-, Adress-Spalten dürfen nicht Merkmal sein; `tests/test_invarianten.py:273–280 test_verbotene_spalten` prüft nur a1-`features.csv`. Varianten: `kern` 12, `kern+abstand` 13 (eingefroren), `kern+history` 14, `kern+abstand+history` 15. Matrix 28 158 × 39.
- **Feature-Sets** (`features/make_feature_set.py`): 18 Sets a1_{A,B,C,D,pooled}, a2_{…}, fusion_a1a2_{…}, fusion_a1a3_{B,D,pooled_BD}; Set enthält nur Fenster seiner Konfiguration.
- **Falten** (`models/build_folds.py:122–140`): run-gruppiert, A/C/D 2 Falten, B 4, pooled 2, pooled_BD 2; Baselines reihum; Prüfungen mit Abbruch (kein Run in Training und Test, kein Testrun im Bezug-Fit, jede Klasse im Training). Gewichte `1/(5·n_Klasse)` je Trainingsfalte (`:209–221`). `models/fold_bezug.py` lernt den eth0-Bezug je Falte nur aus Baselines ohne Testrun und prüft, dass der Bezug aus allen 13 Baselines `baseline_bezug.json` gleicht (`:168–183`); 12 Bezüge für 14 Falten; Unterschiede nur in a2-/Fusionsspalten (≤ 31 Fenster).
- **Modelle** (`models/train_eval.py`): D7 Entscheidungsliste (n52 = 0 / n51 ≥ 1 / n52 ≥ 2 / sonst, `:147–152`), LR `LogisticRegression(C=1.0, max_iter=5000)` mit StandardScaler (`:127`, multinomial/L2 implizit per sklearn-Default), RF 500 Bäume, min_samples_leaf 2, sqrt, Seed 20261002 (`:124–126`); Medianimputation je Trainingsfalte, leere Spalte → 0; `sample_weight = w·n_train`. Out of fold, jedes Testfenster genau einmal (`:398–400`); Macro-F1 = nanmean über 5 Klassen. `lauf.json` enthält **weder Zeitstempel noch Git-Hash noch Versionen** (`:439–443`). **Die Hauptvariante `kern+abstand`/LR steht nicht im Code (Default `VARIANTE = "kern"`, `:128`), sondern nur in `docs/problem_a_freeze.md`.**
- **Robustheit** (`models/robustheit.py`): RF-Seeds 1–5, verschachtelte CV (LR C ∈ {0,1; 1; 10}, RF leaf ∈ {1, 2, 5}) für B und pooled; nur beschreibend, keine Übernahme.
- **Ausgaben**: `po/features/_windows/windows.csv`, `_roh/merkmale_roh.csv`, `_folds/`, `<set>/{features.csv, fenster.csv, manifest.json}`, `po/qc/{windows,features,feature_sets,folds}/`, `po/evaluation/problem_a/{metriken_set,metriken_klasse,konfusion,vorhersagen,idle_gruppen}.csv`, `lauf.json`, `ablation_*/`, `robustheit/`.

### B.6 Problem B: fortlaufende Rekonstruktion im Strom **[N]**

**A1 (Zigbee)**
- Kandidat (`problem_b/build_candidates.py:132–140`): Datenframe (`wpan_frame_type == 0x0001`), `wpan_dst16 == 0x0000`, Sender nicht in `KEIN_SENSOR`, `frame_len == 52`, `is_retransmission != True`. Kein Zeitabstand, keine Sperrintervalle (bewusst, Docstring `:20–33`). Kontext [t − 0,5 s, t + 4,5 s] (`:158`). 13 Merkmale der Variante `kern+abstand` aus `features/a1_pooled/manifest.json` (`:118–124`), gerechnet mit `fokus = (adresse, t)` (`:159`).
- R1 (`problem_b/regeln.py:36–53`): je (Run, Knoten) erster Kandidat = Root; Kandidat < 4,5 s nach dem letzten Root = `immediate_followup`, verschiebt den Root nicht.
- Klassifikation (`problem_b/classify_candidates.py`): Modelle unverändert aus Problem A (`:105–140`), je äußerer Falte auf den Problem-A-Fenstern der Trainingsruns trainiert, Vorhersage nur auf Roots der Testruns (`:163`, `:174–214`); Selbsttest: identische Vorhersagen wie `evaluation/problem_a/ablation_kern+abstand/vorhersagen.csv`, sonst Abbruch (`:191–198`). Jeder Root genau einmal.
- B0/B1 (`regeln.py:56–109`, `dedup_eval.py:102–171`): B0 = jeder Root mit Vorhersage ≠ idle ist Meldung. B1_trigger: Zustand `shock_active` wird gesetzt durch Root mit Vorhersage shock oder open/close mit `zweiter_52_vorhanden == 1`; ein Root 29,9–33,6 s nach dem Trigger wird bei aktivem Zustand unterdrückt (`RESTORE_VON_NS = 29,9 s`, `RESTORE_BIS_NS = 33,6 s`, `:26–27`; Kommentar: aus dem Entwicklungssatz 30,00–33,52 s). Sensitivitätsvariante `B1_previous_root`.
- Entscheidungszeitpunkt: Root + 4,5 s + ACK-Frist 0,1 s = **4,6 s** (`live_tracker.py:70`, `analyse_kern.py:367`); Latenz A1 damit konstruktiv 4,6 s.

Pseudocode der A1-Entscheidung (aus `live_tracker.py:90–166`, offline identisch):

```
für jeden Frame f in Zeitordnung:
    if f hat sec_counter: f.retrans = (src, counter) schon gesehen; merke (src, counter)
    puffer.append(f)
    if not (Daten and dst == 0x0000 and src not in KEIN_SENSOR and not f.retrans): weiter
    k = knoten_id(src)                       # k1, k2, ... nach erstem Auftreten
    if f.len != 52: weiter
    rolle = R1[k].rolle(t)                   # root | immediate_followup
    if rolle == root: offen.append(t)
    # Zeit fortschreiten:
    while offen and jetzt > offen[0] + 4,5 s + 0,1 s:
        t0 = offen.pop(0)
        m  = funkmerkmale(puffer, t0 - 0,5 s, t0 + 4,5 s, fokus=(src, t0))   # 13 Merkmale
        y  = modell(m)                       # LR argmax, keine Schwelle
        unterdrueckt = B1[k].schritt(t0, y, m.zweiter_52_vorhanden)
        B0 = y if y != idle else keine Meldung
        B1 = y if y != idle and not unterdrueckt else keine Meldung
```

- Zuordnung zur Referenz (`problem_b/eval_candidates.py:112–131`): **exakte Frame-Gleichheit** (`kandidat_ns == anker_ns`), keine Toleranz, 1:1 je Frame. gt_typ: `ziel:<klasse>`, `ziel_unsicher`, `folge_induziert`, `folge_restore`, `folge_motion_2`, `bericht_2h`, `ohne_referenz`. Der Strom wird durch die Bewertung nicht verändert (`:157–158`, Test `test_bewertung_aendert_den_kandidatenstrom_nicht`).
- TP/FP/FN Ereignisebene (`dedup_eval.py:124–138`): TP = Zielroot (anchor ok) gemeldet mit richtiger Klasse; Recall = TP / Ziele der Klasse; Precision = TP / alle Meldungen der Klasse (Nenner enthält Rückstellungen, 2-h-Berichte, ohne_referenz, falsche Klassen); Fehlalarm = jede Meldung, die kein Ziel ist; Fehlalarmrate nur auf Baselines (38,72 h); Macro-F1 = Mittel der vier Ziel-F1. ziel_unsicher (3 Roots) in keiner Kennzahl.

**A2 (Cloud 443)** (`build_candidates_a2.py`, `regeln_a2.py`, `eval_a2.py`): Grundmenge = 443-Blöcke, nicht Takt-Verbindung, nicht angeschnitten, Nutzlast > 0 (`:107–113`); Blockpause aus dem Falten-Bezug (1,0 oder 1,778 s je Falte, `a2/bloecke_runs.csv`); Generatoren G1 = `cloud_block` des Kerns, G2 = Abstand/Median < 0,95, G3 = binäre LR je Falte (Positiv = Blockbeginn ±0,5 s an sicherem Anker); Klasse per `RegelA2` (nächste Trainings-Nutzlast). Koinzidenz = ±0,5 s gierig 1:1.

**A3 (lokal 8444)** (`build_candidates_a3.py`, `regeln_a3.py`, `eval_a3.py`): Kandidat = `lp_zyklus`-Generator (vollständige 8444-Verbindung, deren Blockfolge vom Leerlaufzyklus abweicht, verankert am ersten abweichenden Block); Merkmal `nutzlast_vom`; `entscheidbar_ns` = Blockende + 0,237 s. **Nutzlasttabelle** (`regeln_a3.py:135–156`): exaktes Nachschlagen Nutzlast → Mehrheitsart, **je Falte aus den Trainingsruns gelernt** (`eval_a3.py:325–331`); unbekannt → `unknown`. Werte der In-sample-Tabelle `a3/tabelle_alle_entwicklungsruns.csv`: 1004 open, 1006 close, 1037/1818 motion, 1054/1835 restore, 1060/1841 shock. Follow-up `A3Folge` (`:159–184`): restore nie Alert; shock ≤ 4,5 s nach open/close = followup. Paarung ±0,5 s gierig 1:1; API-unabhängige Gegenprüfung Label→Zigbee (18/18 Runs identisch).

**Unterschied Funk vs. IP**: A1 arbeitet frame-exakt (Kandidat = der Frame der Referenz), entscheidet nach 4,6 s Kontext, Klasse per 13-Merkmal-LR, Rückstellung per Zustandsregel. A2/A3 arbeiten blockweise (Blockpause), Zuordnung mit ±0,5-s-Toleranz, Entscheidung nach Blockende (≈ 0,24 s), Klasse per Nutzlast-Lookup (A3) bzw. nächster Trainingswert (A2); A3 kennt den Verbindungszyklus, A2 die Verbindungshistorie.

**Fusion** (`regeln_fusion.py`, `fusion_a1a3.py`, `fusion_a1a2.py`): A1-Root als Ausgangspunkt; A3-Kandidat zugeordnet, wenn Blockbeginn ±0,5 s um den Root, engstes Paar zuerst (`:237–250`). `strict`: A3-Ausgang, kein A3/unknown → kein Alert; `fallback`: kein A3/unknown → A1 nach B1_trigger (`:306–315`). A1+A2: 13 A1-Merkmale + `fusion_a2_bei_fokus`, Modelle je Falte neu angepasst.

**Finalisierung und Holdout** (`train_final.py`, `live_modell.py`, `train_final_holdout.py`, `eval_holdout.py`, `eval_combi.py`): finales LR auf allen 28 158 Fenstern `a1_pooled` → `po/problem_b/live_modell/lr_kern_abstand.joblib` (SHA-256 `71251366…`), Parameter-Export JSON; Holdout-Artefakte `po/holdout/artefakte/` mit `manifest.json` (SHA `0773f261…`, von der Teilprüfung nachgerechnet: stimmt). `eval_holdout.py`: Trockenlauf auf 19 B-Entwicklungsruns, Sperren (bytegleiche Wiederholung, sauberer Arbeitsstand, Tag auf HEAD, `:236–250`, `:1060–1095`), Referenz erst nach allen Entscheidungen (`werte_aus`, `:647–804`).

**Live/Pi** (`live_tracker.py`, `live_pi.py`, `live_start.sh`, `replay_test.py`, `live_logs/`): Streaming-Kern mit denselben Klassen aus `regeln.py`; vier Läufe 02./04.10.; Replay über 43 Runs: 120 025 Frames, 457 Kandidaten, 339 Roots, 0 Abweichungen zur Offline-Pipeline (`po/problem_b/live/replay_vergleich.json`). Alle Docstrings und Dokus deklarieren das als Funktions-/Smoke-Test, **keine Evaluation**.

### B.7 FF1-Nachauswertung (`ff1_auswertung/`) **[N]**

Gemeinsame Basis `ff1_gemeinsam.py`: Pfade aller eingefrorenen Eingaben, `NICHT_ENTWICKLUNG` mit Assert gegen `utils/configs.py` (`:26–27`), `wilson()` „nur deskriptiv“ (`:89–91`), Schreiben nur nach `po/evaluation/ff1/` (`:110–113`).

| Skript (Datum) | FF | Art | Ausgaben | Kernbefund (Bestand) |
|---|---|---|---|---|
| `ff1_stufen.py` (20.10.) | FF1.1 Stufen | Nachauswertung | `ff1_stufen.csv` (132), `_uebersicht.csv` (6) | LR/B1: 197 Ziele → Stufe 2 169 richtig → Stufe 3 168 richtig, 27 falsche Klasse, 2 unterdrückt; 232 Meldungen; FA weit 64 / eng 37; 0,465/h Baseline; Macro-F1 0,8071 |
| `ff1_zustand_haltezeit.py` | FF1.1 Mehrdeutigkeit | Nachauswertung | `ff1_zustand_haltezeit.csv` (198), `_roots.csv` (200), `ff1_primaersignatur.csv` (16) | close LR: aktiv 9/27, inaktiv 21/22; Haltezeit 5 s 9/10, 15 s 0/10, 28 s 2/10, 40 s 9/9, 120 s 10/10; Signatur `K>C:52 C>K:43` 49/49/49 |
| `ff1_positionen.py` | FF1.2 | Nachauswertung | `ff1_positionen.csv` (30) | Beobachtung A3 116/117 (B+D), A2 79/79 mit App, 0/118 ohne; Erkennung B+D: A1 0,801, A3 0,975, strict 0,987, fallback 0,953 |
| `ff1_sensitivitaet.py` | FF1.1 Schwellen | Regel-Replay (Monkeypatch) | `_b1.csv` (123), `_d6.csv` (99), `_raender.csv` (6) | B1-Untergrenze +0,2 s → 0,752; 45/118 Rückstellungen < 30,1 s; D6 0,45–0,75 s identisch |
| `ff1_haltezeit5.py` | FF1.1 Folgeverkehr | Nachauswertung + Logit-Zerlegung mit finalem Modell | `ff1_haltezeit5.csv` (7), `_roots`, `_spezifitaet` | 5-s-Stufe: 10/10 Poll-Überlappung des Öffnens; Musterschwellen (≥ 10 Polls, < 0,45 s) **aus dem Befund abgeleitet** (`:89–90`), Gegenprobe n = 2 |
| `ff1_faltenstabilitaet.py` (25.10.) | Herkunft fester Werte | Regel-Replay | `ff1_faltenstabilitaet.csv` (181), `_wirkung.csv` (23) | 52 B, B1-Untergrenze 29,9 s, Kontext 4,5 s, Kopplung 0,4–0,5 s stabil; B1-Obergrenze, Austauschlücke, Nachlaufkette nicht regelbasiert reproduzierbar; **`_wirkung.csv` enthält noch die portweiten R-5-Zahlen 15 217/7, die seit 27.10. als irreführend gelten** |
| `ff1_framedrop.py` (25.10.) | FF1.1 fehlende Beobachtung | OOF-Replay mit Neutraining | `ff1_framedrop.csv` (237), `_manipulationen` (20 694), `_ereignisse` (591) | Verlust des Kandidaten ändert die Meldung immer (43 % verloren, 34 % Klasse geändert); zweiter 52-B-Frame 79 %; Sniffer-Ausfall 0,25 s 1,5 %, 0,5 s 35 %, 2 s 76 % |
| `ff1_verfahrensvalidierung.py` (26.10., uncommittet geändert) | Auswahl-Leakage | Replay mit Neutraining, 24 Teilungen, innere CV, Cluster-Bootstrap (Seed 20261026) | `ff1_verfahrensvalidierung*.csv` (**untracked**), `arbeit_verfahrensvalidierung/` (72) | S0 T00 0,8071 (CI 0,770–0,846), Mittel 0,805; S2a faltenintern 0,795 (0,758–0,822); Leakage ≈ 0,01; Entscheidung „Aussage unverändert“ (Schwelle 0,03 vorab, Herkunft unbegründet) |
| `ff1_a3_paarung.py` (27.10., untracked) | FF1.2 Referenz A3 | Nachauswertung | 4 CSV | 18 Runs 1:1, 235 = 235 = 235; nächste ≤ 0,432 s, zweitnächste ≥ 1,071 s; Baseline 74 Kandidaten ohne Partner (Fehlerschleife) |
| `ff1_referenzbilanz.py` (27.10., untracked) | Nenner | Nachauswertung | 3 CSV | 390 = 200 + 120 + 70; 388 Anker auf 387 Frames; 225/228, 130/153 bedingte Quoten |
| `ff1_kontrollverschiebung.py` (27.10., untracked) | FF1.2 Kontrolle | Nachauswertung | 3 CSV | A3-Kandidat echt 226/228 vs. verschoben 0/1 440; A2 C+D echt 130/153 vs. 5,0 % verschoben; A2 „irgendein Block“ A+B 20,3 % vs. 19,6 % |
| `ff1_zeitstabilitaet.py` (27.10., untracked) | Stabilität | Nachauswertung | 3 CSV | Poll-Takt 7,502 s in 43 Runs; Long-Poll-Zyklus 31,29–31,33 s in 24 Segmenten |
| `ff1_blockpause_wirkung.py` (27.10., untracked) | FF1.2 Parameterwirkung | Analyse-Replay (Bezug neu gelernt, 9 Paare) | 3 CSV | A3-Koinzidenz 224–225/228 robust; **A2-Koinzidenz C/D 122–147/153** parameterabhängig |

Reine Nachauswertung: `ff1_stufen`, `ff1_zustand_haltezeit`, `ff1_positionen`, `ff1_a3_paarung`, `ff1_referenzbilanz`, `ff1_kontrollverschiebung`, `ff1_zeitstabilitaet`. Regel-Replay: `ff1_sensitivitaet`, `ff1_faltenstabilitaet`. Modell-Replay: `ff1_framedrop`, `ff1_verfahrensvalidierung`. Analyse-Replay: `ff1_blockpause_wirkung`. Keines schreibt außerhalb `po/evaluation/ff1/`; Monkeypatches werden in `try/finally` zurückgesetzt; Tests hashen Eingaben vor/nach den Läufen. Einzige Zufallsquelle ist der geseedete Bootstrap.

Tests: `test_ff1_auswertung.py` 14, `test_ff1_framedrop.py` 8, `test_ff1_faltenstabilitaet.py` 4, `test_ff1_verfahrensvalidierung.py` 4, `test_ff1_bilanz_kontrolle.py` 7, `test_ff1_blockpause_wirkung.py` 4 = 41. Mehrere kodieren konkrete Befundwerte als Sollwerte (Regressionstests).

### B.8 Thesis-Brücke (`analysis_pipeline/make_thesis_numbers.py` → `zahlen.tex`) **[N]**

- Quellen: `run_index.csv`, `events.csv`, `api_events.csv`, `eval_events.csv`, `busy_intervals.csv`, `zigbee_*`, B-LONG-Rohframes (Takte), `qc/clock_drift/*`, `prepare_manifest.csv`, `traffic_volume.csv`. E7 wird beim Einlesen entfernt (`:76–81`), Entwicklung über `ist_entwicklung` (uncommittet seit 27.10.). 158 berechnete Makros.
- **Nicht in `zahlen.tex`**: nichts aus `problem_b/`, `holdout/`, `evaluation/ff1/`, `analysis_new/`. Keine FF1-Ergebniszahl wird automatisiert in die Thesis transportiert.
- 76 Makros stammen aus dem Block „NICHT NEU BERECHNET“ (Archivpipeline, `--alte-behalten`); ihre Quellen (`analysis/*.json`, `evaluation/metrics_v01.csv`, `online_E-W-B-GEN_run01.json`) existieren an den gesuchten Orten nicht mehr.
- **Thesis-Kopie `content/zahlen.tex` ist der alte committete Stand** (NRunsEntwicklung 44, NPaketeEntwicklung 441 282, RateZigbeeEreignisMedian 1,04 u. a.); die Repo-Fassung vom 27.10. (43, 6 neue Makros) ist uncommittet und nicht übernommen. In den Kapiteln sind 128 von 234 Makros benutzt, davon **15 aus dem Altblock** (u. a. `LongPollZyklus`, `AnkerDelta`, `AnkerVersatzMedian`, `LabelFrameKontaktMedian/Max`); `\NRunsEntwicklung` 2× in `04_implementierung.tex` (ergibt 44), während „43 Runs“ hart in `03b_aufbereitung.tex` und `03_Daten.tex` steht.

### B.9 Schnittstelle FF1 → FF2 **[N]**

`03_IDS/ids/konfig.py:31, 39–52` liest `po/problem_b/dedup/meldungen.csv` (A1-Alerts pooled/LR/B1_trigger), `problem_b/kandidaten_gt.csv`, `problem_b/a3/{kandidaten_roh,kandidaten_runs,tabelle,alerts,kandidaten_gt}.csv`, `holdout/artefakte/a3_tabelle_primary.csv`, `analysis_new/events/events_anker.csv`, `analysis_new/baseline/baseline_sonderintervalle.csv`, `prepared/ground_truth/api_events.csv`, `prepared/run_index.csv`; importiert Konstanten aus `analyse_kern` (`ACK_FRIST_NS`, `KOORDINATOR`, `KOPPLUNG_TOLERANZ_S`), `build_windows` (`VOR_NS`, `NACH_NS`), `regeln_a3.A3Tabelle`, `eval_a3.ART_AUS_GT`; `03_IDS/scripts/run_e7.py` nutzt `problem_b/eval_holdout.werte_aus` als Bibliothek. FF1 endet mit den A1-Alerts und den A3-Kandidaten; die FF1-Fusion ist nicht Teil von FF2.

---

## C. Relevanz von `02_BL_events`

`02_BL_events` ist die gesamte FF1-Implementierung einschließlich Datengrundlage, Referenzbildung, Verkehrsanalyse, Ereignisrekonstruktion, Evaluation und Nachauswertung; `03_IDS` hängt vollständig von seinen eingefrorenen Ausgaben ab.

Vier Ebenen, die in der Thesis nicht vermischt werden dürfen:

1. **Eigenschaften der aufgezeichneten Daten** (Stufen 0–3, `dataset/`, `po/prepared/`): 46 Runs, Konfigurationsmatrix, zwei Uhren, Referenzkette Label → API → entschlüsselter Funk → Bewertungsreferenz → Sperrintervalle, 12 Counter-Lücken, 33 Startannahmen.
2. **Empirische Ergebnisse der Netzwerkanalyse** (`NEW_analysis_captures/`, `po/analysis_new/`): Takte, Blockstruktur, Leerlaufzyklus, Hintergrundklassen, Primärsignatur identisch für open/close/shock, Folgeverkehr und Episoden, Versatz Funk→A3 (Median 0,107 s), A2 nur mit App gekoppelt, A1-Kandidatenrate 0,47/h in der Baseline (ausschließlich 2-h-Statusberichte).
3. **Daraus abgeleitete Designentscheidungen** (Kette Analyse → Code, Abschnitt B.3 letzte Tabelle): 52 B als Kandidatenlänge (`analyse_kern.py:340`), Toleranz ±0,5 s (`:356`), Kontextfenster −0,5/+4,5 s (`build_windows.py:165–166`), Blockpause/Bezug (je Falte gelernt), Nutzlasttabelle (je Falte gelernt), Negativfenster-Herkünfte, B1-Fenster 29,9–33,6 s (`regeln.py:26–27`). Nur Bezug und Nutzlasttabelle werden faltenweise gelernt; 52 B, ±0,5 s, 4,5 s und das B1-Fenster sind feste Werte aus den Entwicklungsdaten.
4. **Eigenschaften der Erkennungsverfahren** (`features/`, `models/`, `problem_b/`, `po/evaluation/`, `po/problem_b/`, `po/holdout/`): Kennzahlen aus Abschnitt E.

Vorhandene Ergebnisarten in `02_BL_events`: Referenz- und Datensatzbilanzen; deskriptive Verkehrsanalysen (Baseline, Ereignisse); QC (Drift, Invarianten); Problem-A-Metriken (OOF, Ablationen, Robustheit); Problem-B-Kandidatenströme und -Metriken (A1/A2/A3/Fusion, OOF); Holdout GEN und Stresstest COMBI (je einmal); Live-Nachspielbarkeit; FF1-Nachauswertungen (Stufen, Strata, Sensitivität, Frame-Drop, Verfahrensvalidierung, Bilanz, Kontrolle, Stabilität, Parameterwirkung); `zahlen.tex`.

---

## D. Aktuelle und veraltete Dateien

### D.1 Aktiv (nachweislich für aktuelle Ergebnisse benutzt)

Stufen 0–4a (`extract_fields/`, `prepare/`, `analysis_pipeline/analyze_traffic.py`, `run_pipeline.py`) und ihre Prüfer; `NEW_analysis_captures/analyse_kern.py`, `analyze_baseline.py`, `analyze_events.py`, `analyse_clock_drift.py`, `analyse_drift_sensitivitaet.py`; `features/build_windows.py`, `build_features.py`, `make_feature_set.py`; `models/build_folds.py`, `fold_bezug.py`, `train_eval.py`, `robustheit.py`, `drift_sensitivitaet_stufe2.py`; alle `problem_b/*.py` außer den unter D.3 genannten; `ff1_auswertung/ff1_*.py` und `test_ff1_*.py`; `tests/test_invarianten.py`; `utils/*`; `analysis_pipeline/make_thesis_numbers.py`. Aufnahme-Skripte als Erhebungsbeleg.

### D.2 Historisch

- Archivpipeline bis `freeze-angreifer-v2` (18.09.): `_features/` (4), `_models/` (8), `analysis_pipeline/_analyze_*.py` (3), `po/_analysis`, `po/_evaluation`, `po/_features`, `po/_models`, `tests/archiv_test_invarianten_v01.py`. Die Archivskripte importieren `features.zigbee_merkmale` und `models.online_klassifikator`, die nur noch unter `_features/`/`_models/` liegen → **nicht mehr lauffähig**. Kein aktives Skript importiert daraus; aber `analysis_pipeline/extract_fields/helper.py:70, 284` liest `po/_archiv/` (Prüfung „ohne Schlüssel identisch“) und `make_thesis_numbers.py --alte-behalten` übernimmt 76 Archiv-Makros.
- `po/_archiv/` (94): Zigbee-Extraktion mit Schlüssel (14.–26.09.), von `extract_fields/helper.py` als Vergleichsbasis genutzt.
- `docs/evt-old/IDS_Projekt_Anmerkungen.md` (22.08., 508 KB), `docs/feature_sets_event_classifier_ids_aktualisiert_v3.md` (Planungsstand 26.09., vor Freeze), `01_motion_detection/`, `04_anlernen_key/`, `live_files/`, `berichte/historie/`.
- Zip-Snapshots (ignoriert, redundant): `02_BL_events.zip` (102 MB, Repo-Wurzel, 27.10.), `ff1_auswertung.zip` (24.10.), `po/extracted/metadata.zip`, `po/features/feature_sets.zip`, `po/holdout/combi.zip`, `03_IDS_plus_berichte.zip`.

### D.3 Experimentell / verwaist (kein Eingang in Ergebnisse)

`NEW_analysis_captures/helper_baseline.py` (Ad-hoc, liest Referenz, hartkodierte IP/Port; Vorläufer der Nutzlasttabelle über TLS-Record), `problem_b/qc_a2_historie.py` (nur Konsole), `problem_b/live_gt.py`, `live_auswertung.py`, `live_nachpruefung.py` (Live-Beobachtung, „keine Evaluation“), `analysis_pipeline/prepare/helper_compare_api_with_labels.py`, `helper_gt_mengenbilanz.py` (nicht in `run_pipeline`/README), `capture_pilot.sh` (Zielordner existiert nicht), `notes-thesis-methodik.docx` (nicht gelesen).

### D.4 Zuordnung Ausgaben ↔ Code-Stand

| Ausgabe | Letzter Commit der Ausgabe | Code danach geändert? | Zuordnung |
|---|---|---|---|
| `po/extracted`, `po/prepared`, `po/analysis` | e82f17a 26.10. (nur E-V-B-Zeilen additiv; `capture_meta.csv` komplett neu geschrieben) | nein | **eindeutig** (Manifeste, 22.10. 16:05 UTC) |
| `po/analysis_new`, `po/qc/clock_drift` | 68d1964/8984e04 01.10., 386ec32 04.10. | nur Pfade/Ausschlusslisten/`LIVE_LAEUFE` | **byteidentisch zum Commit**; mtime 26.10. (Neulauf oder Sync, nicht entscheidbar **[O]**); kein Manifest, kein Zeitstempel in `baseline_bezug.json` (Absicht) |
| `po/features`, `po/evaluation/problem_a` | 01./02.10. | `bw`/`bf`/`fb` danach dreimal geändert (Pfade, `fokus`-Parameter, E7) | **md5 aller 14 in `docs/problem_a_freeze.md` §7 gelisteten Dateien und der 12 Faltenmatrizen identisch**; Vorstufen 09.10. neu gerechnet, byteidentisch; `lauf.json` ohne Zeitstempel/Hash; `ablation_kern+history`, `+abstand+history`, `robustheit/*` (01.10. 21:50/22:34) älter als letzte Commits an `train_eval.py`/`robustheit.py` (22:19, 22:51, 23:32) und nur dokumentarisch als unverändert belegt **[O]** |
| `po/problem_b` | 02./05.10. | nur Import-Umstellung (4843ecf 09.10., 15 Zeilen) | `git status` leer → byteidentisch; **mtimes 09.10. (a2/a3, Parameter-JSON) und 18.10. 17:15 (`kandidaten_*.csv`) ohne protokollierten Verursacher** **[O]**; kein Manifest außer `live_modell/manifest.json` |
| `po/holdout` | 06.10. | `eval_holdout.py` unverändert (SHA im `combi_manifest.json` stimmt) | **eindeutig** über `lauf.json`/`oeffnung.json` (Commit, Manifest-SHA, Ausgaben-SHA, alle nachgerechnet); GEN = `gen_technischer_rerun_rohdatenpfad/` (05.10. 18:22:06, Commit eee2cdb, `tags: []`); erste Öffnung (18:07:28, 41ddebe) abgebrochen, hat aber **Arbeitstabellen mit Holdout-Kandidatenzeiten in `gen/arbeit/`** hinterlassen (3 CSV, committet in eee2cdb); COMBI 06.10. 09:45:19, f0f7bee |
| `po/evaluation/ff1` | 22 versioniert (26.10.), 21 **untracked**, `arbeit_verfahrensvalidierung/` untracked | `ff1_verfahrensvalidierung.py` uncommittet geändert | Referenzstand unklar: versionierte `*_t00.csv` (27.10. 02:37) vs. untracked Vollauf (26.10. 18:49) **[O]**; README-Hashes stimmen (7/7) |
| `po/thesis/zahlen.tex` | modifiziert (27.10.) | – | Thesis-Kopie = alter Stand |

Git-Tags: `freeze-angreifer-v1/v2` 18.09., `holdout-gen-bereit` 05.10. (41ddebe), `problem-b-gen-ausgewertet` (ef9e07e), `problem-b-combi-bereit` (f0f7bee), `event-classifier-abgeschlossen` 06.10. (4245648). Nach dem Freeze-Tag am FF1-Code geändert: reine Pfadkonstanten (viele Dateien), E7-Ausschluss (`build_windows.py`, `analyze_events.py`, `build_eval_reference.py`, `build_zigbee_ground_truth.py`, `build_api_ground_truth.py`, `test_invarianten.py`, `utils.py`), `analyse_clock_drift.py` (feste Live-Liste), `extract_metadata.py` (Spaltenreihenfolge), Prüfer erweitert, `make_thesis_numbers.py` (+170), uncommittet `configs.py`-Rollen, `ff1_gemeinsam.py`, `ff1_verfahrensvalidierung.py`. Die eingefrorenen Stufen ≥ 5 wurden nach der E7-Codeänderung **nicht** neu erzeugt; dass der aktuelle Code dieselben Ergebnisse liefert, ist durch `test_e7_bedingungen_ausgeschlossen` und die unveränderten Artefakte plausibel, nicht durch einen Rerun belegt.

### D.5 Dokumente (eigene Einstufung)

Pflege: `README.md` (22.10., konsistent mit `run_pipeline.py`), `docs/PIPELINE_KONSEQUENZEN_K1-K36.md`, `docs/baseline_analyse_uebersicht.md` / `ereignis_analyse_uebersicht.md` (uncommittete Ergänzungen 27.10.; §6 der Baseline-Übersicht enthält verworfene IDS-Regeln ohne Kennzeichnung), `docs/holdout_protokoll.md`, `docs/selina_notes_pipeline.md` (142 KB, Notizcharakter), `ff1_auswertung/README.md` (+103 Zeilen uncommittet), Wurzel-Pflegedokumente (alle uncommittet geändert). Eingefroren/Beleg: `docs/problem_a_freeze.md`, `problem_b_freeze.md`, `problem_b_a2/a3/a1a2/a1a3.md`, `problem_b_gen.md`, `problem_b_combi.md` (beide testgesichert), `clock_drift_qc.md`, `problem_b_live_*.md`, `docs/ids/*.md` (17.10.), `berichte/*.md`. Veraltet: `docs/feature_sets_event_classifier_ids_aktualisiert_v3.md`.

---

## E. Überblick der vorhandenen Ergebnisse (Bestand mit Herkunft, ohne Interpretation)

| Bereich | Kennzahl | Quelle | Status der Herkunft |
|---|---|---|---|
| Datensatz | 46 Runs / 92 pcaps, alle usable; 43 Entwicklung; 47,89 h gesamt, 47,22 h Entwicklung | `po/prepared/run_index.csv` | vorhanden, konsistent mit Code |
| Referenz | 230 Sensor-Labels; API 288 Sensormeldungen (30 Runs mit JSONL); Zigbee 451 Meldungen, 12 Counter-Lücken; eval 453 (api 276 / zigbee 177); busy 465 | `po/prepared/ground_truth/*.csv` | vorhanden |
| Anker | 390 Referenzmeldungen, 384 ok / 4 zeit_unsicher / 2 kein_zigbee; 197/200 Ziele ok; alle Anker 52 B; API−Zigbee Median 0,107 s | `po/analysis_new/events/events_anker.csv` | vorhanden |
| Verkehrsanalyse | Takte 7,502 / 15,024 s; 2-h-Bericht 7 201,3 s; 443-Lebenszeichen 10,0 s; 8444-Zyklus 31,31 s; Blockpausen 1,778 / 0,237 s; 17 Hintergrundklassen; A1 0,47/h vs. 51–53/h; A3 3,1/h (0,04/h ohne Sonderintervalle) vs. 46/h; A1>A3 0/12 vs. 0,877; A2 nur mit App | `po/analysis_new/baseline/*`, `events/*` | vorhanden |
| Drift | −165,1 ppm (14 Fits); Sensitivität ändert D6-Abdeckung nicht; max Macro-F1-Δ 0,022 | `po/qc/clock_drift/*` | vorhanden |
| Problem A, Hauptlauf `kern` | a1_pooled lr 0,768 / rf 0,749 / d7 0,690 | `po/evaluation/problem_a/metriken_set.csv` | vorhanden |
| Problem A, `kern+abstand` (eingefroren) | a1_pooled lr **0,866** / rf 0,834; close-Recall 0,625; 2-h-Berichte 0/18 als idle; A 0,804, B 0,841, C 0,870, D 0,899 | `ablation_kern+abstand/metriken_set.csv`, `metriken_klasse.csv`, `idle_gruppen.csv` | vorhanden; Auswahl nach OOF (Design-Leakage) |
| Problem A, weitere | `kern+history` 0,891; `kern+abstand+history` 0,933 (verworfen); fusion_a1a3_pooled_BD d7_a3 0,986; RF-Seeds 0,838–0,842; nested lr 0,872 | `ablation_*/`, `robustheit/*` | vorhanden; Ablation-/Robustheitsausgaben nicht md5-gesichert |
| Problem B A1 | 457 Kandidaten, 339 Roots, 118 Follow-ups; 200/200 Kandidat am Anker; B0 Macro-F1 0,735 (139 FA); **B1_trigger 0,807, 168/197, 37 FA eng / 64 weit, 101/118 Rückstellungen unterdrückt, 2 Ziele fälschlich unterdrückt, 0,465 Baseline-Alerts/h**; B1_previous_root 0,818 | `po/problem_b/kandidaten_*.csv`, `dedup/klassen.csv`, `fehlalarme.csv`, `restore.csv`, `b1_fehlerfaelle.csv` | vorhanden; Byte-identisch zum Commit, mtime 18.10. unprotokolliert |
| A2 | Candidate Recall G1 C+D 0,949, A/B 0; Macro-F1 G1 0,329 (289 FA), G2 0,449, G3 0,410 | `po/problem_b/a2/zusammenfassung.csv` | vorhanden |
| A3 (B+D) | Candidate Recall 0,983 (115/117); **0,975**, 114/117, 3 FA, 0 Baseline-Alerts, 82 unknown; Latenz Median 0,248 s | `po/problem_b/a3/zusammenfassung.csv` | vorhanden |
| Fusion | A1+A3 **strict 0,987** (0 FA, 3 Ziele ohne Alert), **fallback 0,953** (14 FA); A1+A2 pooled 0,794 < A1 0,807 | `po/problem_b/fusion_a1a3/`, `fusion_a1a2/zusammenfassung.csv` | vorhanden |
| Holdout GEN (10 Ziele, 0,30 h) | A1 lr 6/10 (4 FA falsche Klasse), A3 9/10 (1 FA), strict 9/9, fallback 10/10, A2 0 Kandidaten | `po/holdout/gen_technischer_rerun_rohdatenpfad/kennzahlen.csv` | vorhanden, SHA-gesichert, einmalig |
| Stresstest COMBI (11 Ziele) | A1 7/11 (4 close → shock), A3 11/11, Fusion 11/11 | `po/holdout/combi/kennzahlen.csv` | vorhanden, SHA-gesichert, einmalig |
| Live | Replay 43 Runs 0 Abweichungen; finales Modell = OOF in 325/339 Roots; 4 Pi-Läufe | `po/problem_b/live/replay_vergleich.json`, `live_logs/` | vorhanden, keine Evaluation |
| FF1-Nachauswertung | siehe Tabelle B.7 | `po/evaluation/ff1/*.csv` | 22 versioniert, 21 untracked |
| Verfahrensvalidierung | 0,807 eingefroren vs. 0,795 faltenintern (CI 0,758–0,822), Leakage ≈ 0,01 | `ff1_verfahrensvalidierung.csv` (untracked) | vorhanden, Referenzstand unklar |
| Thesis-Zahlen | 234 Makros (158 berechnet, 76 Altblock); Thesis-Kopie veraltet | `po/thesis/zahlen.tex`, `content/zahlen.tex` | inkonsistent |

Zwei Fehlalarm-Definitionen (eng 37 / weit 64) und drei A3-Quoten mit verschiedenen Nennern (116/117 Zielereignisse mit eigenem Block; 225/228 Anker ok mit Sicht inkl. Folgemeldungen; 226/228 nächster Kandidat) existieren nebeneinander und müssen in der Thesis je benannt werden.

---

## F. Offene Fragen und Risiken

### F.1 Methodisch (für Methodik- und Diskussionskapitel relevant)

1. **In-sample-Zirkel fester Werte** **[N]**: 52 B (`analyse_kern.py:340`), ±0,5 s (`:356`), Kontext 4,5 s (`build_windows.py:166`), B1-Fenster 29,9–33,6 s (`regeln.py:26–27`) stammen aus denselben 30 Entwicklungsruns, auf denen Problem A/B kreuzvalidiert werden; nur Bezug (`fold_bezug.py`) und Nutzlasttabelle (`regeln_a3.py`) werden faltenweise gelernt. Candidate Recall A1 = 1,0 ist definitorisch (Anker ist ein 52-B-Frame). GEN/COMBI prüfen extern (n = 10/11).
2. **Design-Leakage Problem A** **[N]**: Variante `kern+abstand` und LR nach Einsicht in die OOF-Ablationen gewählt; D7-Blätter, Merkmalsliste, Längenklassen am ganzen Entwicklungssatz entworfen. 0,866 und alles davon Abgeleitete sind Entwicklungskennzahlen. Die Verfahrensvalidierung quantifiziert die Auswahl von Variante/Modell/B1 (≈ 0,01), nicht Merkmalsliste, Fokusregel, D7, 52 B, R1, Kontext.
3. **Konfundierung** **[N]**: Zustand aktiv/inaktiv und „zweiter 52-B-Frame“ sind beim Schließen praktisch dieselbe Partition (27/26, 22/21); Zustand folgt aus der Haltezeit; Konfiguration und Aufnahmemonat vermischt (B/D August); 16/30 Testruns mit Trainingsrun desselben Tages; Falten trennen Runs, nicht Tage oder Bediener.
4. **Imputation kodiert Klasse** **[N]**: `zweiter_52_abstand_s` ist bei shock und allen Negativen 100 % NaN, bei open 8 %, close 54 %; Medianimputation aus der Trainingsfalte ohne Missing-Indikator; Trennung läuft dann über `zweiter_52_vorhanden`.
5. **Negativfenster extrem schief** **[N]**: B-LONG 16 728 + B-LONG-A 8 438 von 27 964; `hn_bericht_52b` nur 18 Fenster aus 2 Runs; 2-h-Berichte in allen A1-Modellen 0/18 als idle. Baseline-Fehlalarmrate aus 38,72 h extrapoliert; keine Fehlalarmrate aus den Negativfenstern ableitbar.
6. **Bezug aus allen Baselines** **[N]**: inkl. B-SESSION (App-Sitzung) und Sonderintervallen (Fehlerschleife `1630|1488` ist taktfest); Blockpause tcp_443 je Falte 1,0 vs. 1,778 s; A2-Koinzidenz 122–147/153 parameterabhängig. Hintergrundliste „taktfest in ≥ 1 Aufnahme“ ist großzügig.
7. **Referenz** **[N]**: Referenz hängt am selben Sniffer wie die Erkennung (Anker = beobachteter Frame, nicht die physische Handlung); 33 Meldungen mit `startannahme`; 2 Meldungen teilen in E-W-B run04 einen Frame (beide zeit_unsicher); `error`-Antworten des Clients fehlen in `api_events.csv`; Mehrdeutigkeit `anker_kandidaten > 1` nicht als Status.
8. **Abhängigkeit innerhalb eines Runs** **[N]**: R1/B1 koppeln Entscheidungen kausal; Wilson-Intervalle überall „nur deskriptiv“; Cluster-Bootstrap nur in der Verfahrensvalidierung (T00, Micro-Pooling über Runs).
9. **Mehrfachauswertungen ohne Korrektur** **[N]**: 41 B1-Varianten × 3 Modelle, 11 D6-Werte, 9 Blockpause-Paare, 24 Teilungen, 6 898 Manipulationen × 3 Modelle; nirgends Hypothesentests, Risiko liegt in selektiver Hervorhebung. Schwellen `SCHWELLE = 0,03` (Verfahrensvalidierung) und Musterschwellen in `ff1_haltezeit5.py:89–90` sind gesetzt bzw. aus dem Befund abgeleitet.
10. **Holdout-Berührungen** **[N]**: erste GEN-Öffnung abgebrochen, Arbeitstabellen mit Holdout-Kandidatenzeiten blieben in `po/holdout/gen/arbeit/`; Rerun ohne Tag auf HEAD (`tags: []`); weitere Berührungen laut `docs/holdout_protokoll.md` (17.09., 29.09., bis 14.10.), hier nicht geprüft. Ob zwischen 18:07 und 18:22 etwas aus `gen/arbeit/` eingesehen wurde, belegt nur die Doku **[O]**.
11. **Keine Driftkorrektur** **[N]**: alle Cross-Layer-Vergleiche rechnen rohe Zeitstempel zweier Uhren; A3-Latenz 0,248 s ist unkorrigiert (Sensitivität V0–V3 zeigt Vorzeichenwechsel des Versatzes).
12. **Live-Läufe** sind keine Evaluation; der im Tag `freeze-angreifer-v2` genannte „Geister-Kandidat durch Retransmission“ gehört zur Archivpipeline, nicht zu Problem B **[N]**.

### F.2 Reproduzierbarkeit und Zuordnung

13. `lauf.json` (Problem A) ohne Zeitstempel/Git-Hash/Versionen; `baseline_bezug.json` ohne Zeitstempel; `po/problem_b/` ohne Manifest (außer Live-Modell). Zuordnung nur indirekt (md5-Liste der Freeze-Doku, Byteidentität, Selbsttests).
14. Ausgaben in `po/problem_b/` am 09.10. und 18.10. neu geschrieben (byteidentisch), Verursacher nicht protokolliert **[O]**.
15. `ablation_kern+history`, `+abstand+history`, `robustheit/*` älter als die letzten Commits an `train_eval.py`/`robustheit.py`; nur dokumentarisch als unverändert belegt **[O]**.
16. `po/features/_windows/windows_runs.csv` (09.10.) kennt E-V-B nicht; die Ausschlussliste im Code ist neuer als die Ausgabe (Ergebnis bliebe laut Code identisch).
17. Eingefrorene Stufen ≥ 5 nach E7-Codeänderung nicht neu gelaufen; Konsistenz nur über Test und unveränderte Artefakte.
18. Uncommittet (27.–29.10.): `configs.py`-Rollen, auf die `ff1_gemeinsam.py` und `03_IDS/ids/konfig.py` per Assertion angewiesen sind; 5 FF1-Skripte, 2 Tests, 21 CSV, `arbeit_verfahrensvalidierung/`, `zahlen.tex`, Pflegedokumente. Ein Commit-Stand ohne diese Dateien bricht Importe. Referenzstand der Verfahrensvalidierung (versionierte `_t00` vs. untracked Vollauf) unklar **[O]**.
19. `ff1_faltenstabilitaet_wirkung.csv` enthält weiterhin die portweiten R-5-Zahlen 15 217/7, die seit 27.10. als irreführend gelten; Code unverändert.
20. `extract_fields/helper.py` (Teil von `--pruefen`) hängt von `po/_archiv/` ab; `make_thesis_numbers.py` sucht Archiv-JSONs an Orten, wo sie nicht liegen.

### F.3 Thesis-Konsistenz

21. `content/zahlen.tex` = alter Stand (44 Runs); Repo-Fassung (43) uncommittet; Thesis in sich widersprüchlich (43 hart vs. `\NRunsEntwicklung` = 44).
22. 15 in den Kapiteln benutzte Makros stammen aus dem nicht neu berechneten Altblock ohne existierende Quelle (u. a. `LongPollZyklus`, `AnkerDelta`, `AnkerVersatzMedian`).
23. Keine FF1-Ergebniszahl (0,807, 168/197, 0,975, 0,987, GEN/COMBI, Strata) wird automatisiert in die Thesis transportiert; `make_thesis_numbers.py` liest `problem_b/`, `holdout/`, `evaluation/ff1/` nicht.
24. `04_implementierung.tex` (Kapitel „Analyse des Netzwerkverkehrs“): Einleitung, Datengrundlage (Ankertabelle 384/4/2) und Baseline-Abschnitt ausgearbeitet; Abschnitte „Analyse der Sensorereignisse“, „Einfluss der Versuchskonfiguration“, „Vergleich der Kommunikationspfade“, „Zusammenfassung“ sind leer. `05_resultate.tex`/`05c_evaluation.tex` beschreiben die Vorgängerpipeline (40-s-Fenster, Segmentierung, XAI, IDS-Regeln).

### F.4 Abweichungen Code ↔ Dokumentation (Auswahl, neu gegenüber `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §9)

| Stelle | Aussage | Befund |
|---|---|---|
| `MASTERARBEIT_PIPELINE_VERSTEHEN.md` §3, §10 | „45 Runs, 90 pcaps“; „kein aktives Skript importiert aus dem Archiv“ | 46/92; Importe stimmen, aber `extract_fields/helper.py` liest `po/_archiv/`, `make_thesis_numbers` übernimmt Archiv-Makros |
| ebd. D.1 | „5-s-Kacheln ab Fensterbeginn“ | ab `valid_from_ns` des Runs (`build_windows.py:438`) |
| ebd. D.13, D.14 | „12 Dateien, 19.10.“; „95 von 229 Makros, kein Altblock-Makro benutzt“ | 44 CSV + 72 Arbeitsdateien; 128 von 234 benutzt, 15 Altblock-Makros |
| ebd. 5.1.3 | Blockpause 8444 „1,0 s“ | Bezug 0,237 s (1,0 s ist ein Faltenwert für 443) |
| `docs/problem_a_freeze.md` §7 | „Skripte in der Fassung des Commits“ | `bw`, `bf`, `fb` danach dreimal geändert (Problem A folgenlos, md5 identisch) |
| `build_api_ground_truth.py:15`, `build_eval_reference.py:7, 24–28`, `helper_ground_truth.py:90`, `extract_metadata.py:9`, `analyze_traffic.py:421` | veraltete Zahlen in Docstrings (26/32, 46-mal, 28/251/254, 32×2, 90, 45) | aktuell 30/46, 80, 27/231/234, 46, 92 |
| `build_zigbee_ground_truth.py:10`, `build_eval_reference.py:17` | Verweis `notes_zigbee_ground_truth.md` | Datei existiert nicht mehr (ersetzt durch `docs/PIPELINE_KONSEQUENZEN_K1-K36.md`) |
| `capture_event_final.sh` Kopf | `labeled_events.csv`; GEN-Runs 2, E-S/E-M-GEN | nie aufgenommen |
| `analyze_traffic.py:87` vs. `helper_prepared_packets.py:49` | eth0-Pausenschwelle 12,0 s vs. 10,5 s | zwei Schwellen für denselben Detektor |
| `build_prepared_packets.py:89` vs. `build_zigbee_ground_truth.py:205` | Retransmissionsschlüssel Kurzadresse vs. EUI-64 | Zählungen nicht vergleichbar |
| `docs/baseline_analyse_uebersicht.md` §6 | IDS-Regeln | laut Pflegedoku verworfen, dort nicht gekennzeichnet |

---

## G. Vorschlag für die weitere gemeinsame Analyse

Reihenfolge und je Schritt, was geprüft wird, welche Dateien wir gemeinsam öffnen und welche Entscheidung am Ende steht. Alle Schritte bleiben lesend; Ausnahmen sind markiert.

### Schritt 1: Netzwerkanalyse im Detail verstehen (Kapitel „Analyse des Netzwerkverkehrs“)

- Gemeinsam durchgehen: `analyse_kern.py` Abschnitte E2 (Blockbildung, Tal-Suche), T (Taktkatalog), KR (drei Generatoren), K1 (Zufallskopplung), F2; `analyze_events.py` A (Anker), P, N, F, V; an einem Beispielrun (E-W-B run02, Trial 2, bereits in `03_IDS/docs/FALLBEISPIELE.md` verfolgt) die Ausgabezeilen lesen.
- Klären: Welche Parameter sind datenbegründet (0,5·Q75, 2 s, 100 ms, 1 B), welche gesetzt (TAL_KANTEN/TAL_ANTEIL, 5 %, 10 s, 5 s, 60 s), und wie wir sie in der Thesis benennen.
- Ergebnis: Liste der Analyseergebnisse, die als empirische Befunde ins Kapitel gehören (Takte, Blöcke, Leerlaufzyklus, Primärsignatur, Folgeverkehr, Versatz, A2 nur mit App, Kandidatenraten mit beiden Umfängen), getrennt von den Designentscheidungen, die daraus folgen.

### Schritt 2: Analyseergebnisse überprüfen

- Nachrechnen ohne Pipeline-Lauf: Zählungen aus `events_anker.csv`, `events_primaersignatur.csv`, `events_folgeverkehr.csv`, `baseline_takte.csv`, `baseline_kandidaten.csv` (nur lesende Einzeiler), Vergleich mit den Werten in `04_implementierung.tex` (384/4/2, 1,78 s, 0,24 s, 18 Kandidaten, 79/25,98 h).
- Offene Punkte aus F: Mehrdeutigkeit `anker_kandidaten > 1`; die zwei `a3_naechster_richtig = False`; Herkunft der drei Zeitstempelgruppen vom 26.10.
- Entscheidung: ob die Baseline-Übersicht §6 gestrichen und die Blockpause-Sensitivität (122–147/153) als Parameterbereich ins Kapitel kommt.

### Schritt 3: Classifier-Implementierung verstehen (Kapitel Methodik FF1)

- Problem A: `build_windows.py` (Verwerf- und Negativregeln), `build_features.py` (13 Merkmale an einem Fenster per Hand nachrechnen), `build_folds.py`/`fold_bezug.py` (Leakage-Schutz), `train_eval.py` (Gewichte, Imputation, Macro-F1).
- Problem B: `build_candidates.py`, `regeln.py` (R1, B1 am Beispiel E-W-B run02: Öffnen k00005 gemeldet, Schließen k00007 fälschlich unterdrückt bei 29,969 s), `classify_candidates.py` (Selbsttest gegen Problem A), `regeln_a3.py` (Tabelle je Falte), `regeln_fusion.py` (strict/fallback).
- Ergebnis: Pseudocode R1/B1/A3/Fusion und Merkmalstabelle für die Thesis; Liste der zu begründenden Entscheidungen (52 B, Kontext, B1_trigger statt previous_root, History verworfen, LR statt RF, strict und fallback beide berichten).

### Schritt 4: Evaluation und Ergebnisse prüfen

- Nachrechnen aus den CSVs: 197/339/232, 168/27/2, 37/64, 0,465/h, A3 114/117, Fusion, GEN/COMBI; Nenner je Kennzahl festhalten.
- Leakage-Bilanz: welche Werte in-sample (Variante, Modell, B1-Fenster, Nutzlasttabelle für den Holdout), welche faltenweise (Bezug, Tabelle, Modell), welche extern (GEN, COMBI); Verfahrensvalidierung 0,795 vs. 0,807 als Berichtsform.
- Holdout-Protokoll vollständig lesen (`docs/holdout_protokoll.md`) und gegen `po/holdout/gen/arbeit/` sowie Git-Zeiten abgleichen.
- Klären (Entscheidung Selina): Referenzstand der Verfahrensvalidierung; Umgang mit `ff1_faltenstabilitaet_wirkung.csv` (R-5); ob Ablation-/Robustheitsausgaben per Rerun bestätigt werden sollen (rechenintensiv, nur auf Anweisung).

### Schritt 5: Wissenschaftlich relevante Inhalte für die Thesis auswählen

- Zuordnung nach `MASTERARBEIT_FF_NACHWEISE.md` §8 prüfen und auf Basis dieser Bestandsaufnahme korrigieren (Kap. 6 Analyse, Kap. 7 FF1 Methode + Ergebnisse, Diskussion, Anhang).
- Festlegen, welche Zahlen in Tabellen (B0/B1, Positionen, GEN/COMBI mit Wilson, Stufen, Strata, Merkmale, Ablation) und welche Abbildungen (Leerlaufzyklus, Versatz Funk→A3, Macro-F1 über B1-Untergrenze) nötig sind; welche Werte in den Anhang (Falten je Run, Feature-Set-Übersicht, Sensitivitätsraster).
- Transportweg der FF1-Zahlen in die Thesis festlegen (derzeit keiner): Erweiterung von `make_thesis_numbers.py` oder Tabular-Writer; `zahlen.tex`-Kopie aktualisieren; 15 Altblock-Makros ersetzen oder streichen.

Vorarbeiten, die ohne Rechnen und ohne Codeänderung möglich sind und die Thesis-Arbeit sofort entlasten: (a) Nenner-Glossar (197/200/230/339/232/117/228/153/38,72 h) mit Definition und Quelle; (b) Tabelle aller festen Werte mit Herkunftskategorie (datenbegründet / gesetzt / in-sample / faltenweise / extern geprüft), aufbauend auf `MASTERARBEIT_PIPELINE_VERSTEHEN.md` 5.1, aber am Code verifiziert; (c) Entscheidungsliste für Selina (Abschnitt F.2 Nr. 18, F.3 Nr. 21–23, Holdout-Berührungen, R-5-Datei).

---

## Anhang: Geprüft / nicht geprüft

Geprüft (Code vollständig gelesen, Ausgaben gezählt, Git verglichen): alle unter D.1 genannten Skripte; alle Ausgabeordner unter `po/`; `03_IDS/ids/konfig.py` (Schnittstelle); `01_einleitung.tex`, Struktur von `03_Daten`, `03b_aufbereitung`, `04_implementierung`, `05_resultate`, `05c_evaluation`; Nutzung der `zahlen.tex`-Makros in `content/*.tex`.

Nicht geprüft: Inhalte von `03_IDS/` jenseits der Schnittstelle; `docs/holdout_protokoll.md` auf Vollständigkeit; `notes-thesis-methodik.docx`; Abnahmezahlen Z4–Z7 der Zigbee-Referenz (nur per Skriptlauf nachrechenbar); ob die Testsuiten im aktuellen uncommitteten Zustand durchlaufen (nicht ausgeführt); Inhalt der Zip-Snapshots; `berichte/` inhaltlich.
