# Pipeline für die neuen Aufnahmen nachziehen

Neu seit dem letzten Pipeline-Lauf sind **fünf Runs**:

| Run | ETH-Pakete / Dauer | Zigbee-Frames / Dauer |
|---|---|---|
| `events/E-W-A/run01` | 649 / 1085,1 s | 1147 / 1081,0 s |
| `events/E-W-C/run01` | 1696 / 1081,2 s | 1173 / 1084,9 s |
| `events/E-S-B/run03` | 1305 / 600,0 s | 605 / 601,4 s |
| `events/E-S-B/run04` | 1309 / 605,5 s | 627 / 604,1 s |
| `generalization/E-W-B-GEN/run01` | 2498 / 1081,0 s | 1141 / 1084,8 s |

Damit wächst der Datensatz von 32 auf **37 Runs**.

## Soll die GEN-Aufnahme mitlaufen?

**Ja, vollständig — in allen Stufen bis einschließlich Ground Truth.**

Die Trennung gehört an den **Split**, nicht an die Aufbereitung. Ein Holdout, der anders aufbereitet wurde als die Trainingsdaten, misst nicht mehr die Generalisierung des Modells, sondern den Unterschied der Aufbereitung. Er muss durch genau dieselbe Extraktion, dasselbe Gültigkeitsfenster und dieselbe Ground-Truth-Logik laufen wie alles andere.

Technisch passiert das von selbst: `extract_packets.py` globt `*/*/*/*.pcap` ab `DATASET_ROOT`, und `dataset/generalization/` liegt auf derselben Ebene wie `events/` und `baselines/`. `identify_capture()` schreibt `group = generalization` in `capture_meta.csv`.

**Zwei Dinge zum Aufpassen:**

1. **Ab `build_features.py` muss der GEN-Run ausgeschlossen werden** — aus dem Training, aus der Merkmalsauswahl, aus der Fenstergrößenentscheidung und aus jeder Schwellenwertkalibrierung. Er wird erst ganz am Ende einmal angefasst. Die Trennung gehört ins `manifest.json` der Feature-Version, damit sie dokumentiert ist und nicht im Code versteckt.

2. **`make_thesis_numbers.py` zählt ihn mit.** `\NRuns` wird 37 statt 32. Das ist nicht falsch, aber in Kapitel 4 muss dann dabeistehen, dass davon einer Holdout ist. Alternativ die Zahl später nach `group` aufteilen.

Nebenbefund: `capture_meta.csv` und `extraction_manifest.csv` haben eine Spalte `group`, `run_index.csv` und `prepare_manifest.csv` **nicht**. Für den Split lässt sich der GEN-Run über den Namen erkennen (`E-W-B-GEN`), sauberer wäre eine `group`-Spalte im Run-Index. Kein Blocker, aber irgendwann nachziehen.

## ⚠ Vorher: `capture_meta.csv` löschen

In `extract_metadata.py` ist die Überspring-Logik **auskommentiert**:

```python
# # Bereits vorhanden
# if source_file in existing:
#     print(f"[SKIP] {source_file}")
#     continue
```

Die Datei wird aber im Modus `"a"` geöffnet. Ein zweiter Lauf hängt also **alle** Aufnahmen erneut an — aus 64 Zeilen würden 138, mit Dubletten für jeden alten Run. `analyze_traffic.py` liest diese Datei und würde dann eine beliebige der beiden Zeilen erwischen.

Deshalb vor dem Lauf:

```bash
rm pipeline_output/extracted/metadata/capture_meta.csv
```

Das ist unkritisch — die Datei ist abgeleitet und wird in unter einer Minute neu erzeugt. Danach stehen dort 74 Zeilen (37 Runs × 2 Kanäle), alle mit derselben capinfos-Version und demselben Zeitstempel.

*(Alternative: die drei Zeilen wieder einkommentieren. Dann bleibt die Datei inkrementell. Löschen ist aber die verlässlichere Variante, weil sie auch alte Zeilen von wiederholten Aufnahmen entfernt.)*

## Reihenfolge

Alles aus dem Ordner `02_BL_events/` heraus aufrufen.

```bash
# --- Stufe 0/1: Metadaten und Paketextraktion -------------------------
rm pipeline_output/extracted/metadata/capture_meta.csv
python extract_fields/extract_metadata.py
python extract_fields/extract_packets.py

# --- Stufe 2: Gültigkeitsfenster und aufbereitete Pakete --------------
python prepare/build_run_index.py
python prepare/build_prepared_packets.py

# --- Stufe 3: Ground Truth --------------------------------------------
python prepare/build_ground_truth.py
python prepare/build_api_ground_truth.py
python prepare/build_eval_reference.py
python prepare/build_busy_intervals.py

# --- Stufe 4: Analyse und Thesis-Zahlen -------------------------------
python analysis/analyze_traffic.py
python analysis/make_thesis_numbers.py
```

Die Reihenfolge ergibt sich aus den Eingaben:

| Skript | liest | schreibt |
|---|---|---|
| `extract_metadata.py` | `dataset/` | `capture_meta.csv` |
| `extract_packets.py` | `dataset/`, `capture_meta.csv` | `extracted/{eth,zigbee}/`, Manifest |
| `build_run_index.py` | `extracted/` | `run_index.csv` |
| `build_prepared_packets.py` | `extracted/`, `run_index.csv` | `prepared/{eth,zigbee}/`, Manifest |
| `build_ground_truth.py` | `dataset/*/labels.csv`, `run_index.csv` | `events.csv`, `run_gt.csv` |
| `build_api_ground_truth.py` | `dataset/*/longpoll*.jsonl` | `api_events.csv`, `api_run_gt.csv` |
| `build_eval_reference.py` | `events.csv`, `api_events.csv` | `eval_events.csv` |
| `build_busy_intervals.py` | `run_index.csv`, `eval_events.csv`, `run_gt.csv` | `busy_intervals.csv` |
| `analyze_traffic.py` | `prepared/`, `run_index.csv`, beide Manifeste, `capture_meta.csv` | `traffic_volume.csv` |
| `make_thesis_numbers.py` | alles aus `prepared/ground_truth/` | `thesis/zahlen.tex` |

`extract_packets.py` überspringt bereits vorhandene CSVs — es verarbeitet also nur die fünf neuen Runs. Alle `build_*`-Skripte bauen ihre Ausgabe vollständig neu auf und brauchen deshalb nichts gelöscht zu bekommen.

**Hinweis für später:** dieses Überspringen wird zur Falle, wenn eine Aufnahme unter demselben Namen wiederholt wird. Dann liegt die alte Extraktion noch da und wird stillschweigend behalten. In dem Fall vorher den betroffenen Ordner unter `extracted/` löschen. Für diesen Lauf ist das kein Thema — keiner der fünf neuen Runs war je extrahiert.

## Stichproben zur Kontrolle

Sechs Prüfungen, nach jeder Stufe eine. Alle Erwartungswerte stammen aus den Einzelanalysen der fünf Runs, sind also unabhängig von der Pipeline ermittelt. **Wenn eine davon nicht passt, nicht weitermachen.**

### 1. Nach `extract_metadata.py`

```bash
wc -l pipeline_output/extracted/metadata/capture_meta.csv     # erwartet: 75 (74 + Kopfzeile)
grep "E-W-B-GEN" pipeline_output/extracted/metadata/capture_meta.csv | cut -d, -f1-4
```

Erwartet für den GEN-Run: **`generalization`** als erste Spalte — nicht `events`.

Und für zwei Runs die Paketzahlen gegen die Tabelle oben prüfen:

```bash
grep -E "E-W-C,run01|E-S-B,run04" pipeline_output/extracted/metadata/capture_meta.csv | cut -d, -f2,3,4,7,8,9,10,12
```

| erwartet | encapsulation | time_precision | snaplen | packet_count | duration_s |
|---|---|---|---|---|---|
| E-W-C run01 ETH0 | `ether` | ns | 262144 | **1696** | **1081,186** |
| E-W-C run01 ZIGBEE | `wpan-nofcs` | µs | 255 | **1173** | **1084,912** |
| E-S-B run04 ETH0 | `ether` | ns | 262144 | **1309** | **605,521** |
| E-S-B run04 ZIGBEE | `wpan-nofcs` | µs | 255 | **627** | **604,124** |

### 2. Nach `extract_packets.py`

Die Zahl der extrahierten Zeilen muss der Paketzahl entsprechen:

```bash
grep -E "E-W-C|E-S-B,run04|GEN" pipeline_output/extracted/metadata/extraction_manifest.csv | cut -d, -f2,3,4,7,8
```

In jeder neuen Zeile muss **`rows == expected_packets`** sein. Jede Abweichung heißt, dass tshark Pakete verloren hat.

### 3. Nach `build_run_index.py`

```bash
wc -l pipeline_output/prepared/run_index.csv                  # erwartet: 38 (37 + Kopf)
grep -E "^E-W-C|^E-W-B-GEN" pipeline_output/prepared/run_index.csv | cut -d, -f1,2,3,5,6,17
```

Erwartet:

| condition | run | usable | eth_packets | zigbee_packets | valid_duration_s |
|---|---|---|---|---|---|
| E-W-C | run01 | True | 1696 | 1173 | rund 1081 |
| E-W-B-GEN | run01 | True | 2498 | 1141 | rund 1081 |

Die `valid_duration_s` ist der überlappende Bereich beider Kanäle und muss **etwas kleiner** sein als die längere der beiden Aufnahmedauern. Ist sie größer, stimmt die Fensterlogik nicht.

### 4. Nach `build_prepared_packets.py`

```bash
grep -E "E-W-C,run01|E-S-B,run04" pipeline_output/prepared/prepare_manifest.csv
```

**Korrektur vom 15.09.:** hier stand vorher, `n_retransmissions` müsse für `E-W-C run01 ETH0` den Wert 1 haben. Das war falsch. In `build_prepared_packets.py` steht:

```python
retransmissions = markiere_retransmissions(zeilen) if ist_zigbee else 0
```

**`n_retransmissions` ist per Definition eine reine Zigbee-Größe** — dieselbe NWK-Frame-Counter-Nummer ein zweites Mal gesehen (K29). Für ETH0 ist der Wert fest 0. TCP-Retransmissions stehen in der Extraktion, nicht hier. Auch `\NRetransmissions` in `zahlen.tex` summiert diese Spalte, zählt also ausschließlich Zigbee — das darf im Text nicht als „TCP-Retransmissions" bezeichnet werden.

Für alle neuen Runs ist die Zigbee-Spalte erwartungsgemäß **0**.

Prüfbar ist stattdessen:

**a) Die Paketbilanz muss aufgehen.** `n_geschrieben + n_vor_fenster + n_nach_fenster == n_eingelesen`, und `n_eingelesen` muss der Paketzahl aus Stufe 1 entsprechen.

**b) `max_iat_s` — die längste Funkstille.** Das ist der aussagekräftigste Wert in dieser Datei, weil er je Kanal in einem sehr engen Band liegt:

| Run | ETH0 | ZIGBEE |
|---|---:|---:|
| E-W-A run01 | 9,987 | 7,763 |
| E-W-C run01 | 9,983 | 7,772 |
| E-M-C run01 | 9,979 | 7,536 |
| E-S-B run03 | 9,980 | 7,769 |
| E-S-B run04 | 9,980 | 7,750 |
| E-W-B-GEN run01 | 9,982 | 7,770 |

ETH0 liegt überall bei **9,98 s**, Zigbee zwischen **7,54 und 7,77 s**. Das deckt sich mit dem bekannten Befund, dass die längste Stille gedeckelt ist (ETH0 9,7–10,0 s, Zigbee 7,5–7,8 s). Ein deutlich größerer Wert hieße, dass Pakete fehlen.

*(Die Werte gelten für die vollständige Datei. Wenn `n_vor_fenster` oder `n_nach_fenster` grösser als 0 sind, kann `max_iat_s` im aufbereiteten Ausschnitt geringfügig abweichen.)*

**c) TCP-Retransmissions prüfen — aber in der Extraktion, nicht hier:**

```bash
python -c "import csv,glob; [print(f, sum(1 for r in csv.DictReader(open(f,encoding='utf-8')) if r['tcp_analysis_retransmission'])) for f in glob.glob('pipeline_output/extracted/eth/*/run01/*_ETH0.csv')]"
```

Erwartet: **1** für `E-W-C run01`, **0** für alle anderen neuen Runs.

### 5. Nach den Ground-Truth-Skripten

**Handlungen** (`events.csv`) — die fünf neuen Runs bringen 40 Sensorereignisse mit:

```bash
grep -c "E-W-C,run01" pipeline_output/prepared/ground_truth/events.csv     # erwartet: 10 (5 open + 5 close)
grep -c "E-S-B,run04" pipeline_output/prepared/ground_truth/events.csv     # erwartet: 5 shock
```

**Meldungen** (`api_events.csv`) — hier ist die wichtigste Prüfung, dass die Runs **ohne** Long-Poll korrekt leer bleiben:

| Run | Config | erwartete `sensor_report`-Zeilen |
|---|---|---:|
| E-S-B run03 | B | 10 |
| E-S-B run04 | B | 10 |
| E-W-B-GEN run01 | B | 22 |
| **E-W-A run01** | **A** | **0** |
| **E-W-C run01** | **C** | **0** |

Die beiden Nullen sind kein Fehler — in A und C läuft kein API-Client. Wenn dort Zeilen auftauchen, stimmt die Zuordnung nicht.

**Bewertungsreferenz** (`eval_events.csv`) — für `E-W-C run01` müssen zehn Zeilen **mit Label und ohne Meldung** stehen. Das ist genau der Fall, für den die abstinente Behandlung gebaut wurde; wenn er hier nicht auftritt, greift sie nicht.

### 6. Nach `make_thesis_numbers.py`

Die Makros in `zahlen.tex` sind die kompakteste Gesamtprüfung, weil sie aus allen Stufen zusammenlaufen:

| Makro | vorher | erwartet |
|---|---:|---:|
| `\NRuns` | 32 | **37** |
| `\NRunsMitEreignissen` | 20 | **25** |
| `\NSensorereignisse` | 137 | **177** |
| `\NFensterAuf` | 34 | **49** |
| `\NFensterZu` | 34 | **49** |
| `\NErschuetterung` | 30 | **40** |
| `\NBewegung` | 39 | **39** (unverändert) |
| `\NRunsMitLongpoll` | 19 | **22** |
| `\NRunsOhneLongpoll` | 13 | **15** |
| `\NSensormeldungen` | 234 | **276** |

`\NBewegung` muss unverändert bleiben — unter den fünf neuen Runs ist kein Bewegungslauf. Ändert sich der Wert trotzdem, wird irgendwo doppelt gezählt.

### Wenn etwas nicht passt

Die häufigste Ursache wären Dubletten in `capture_meta.csv`. Prüfen mit:

```bash
cut -d, -f5 pipeline_output/extracted/metadata/capture_meta.csv | sort | uniq -d
```

Die Ausgabe muss leer sein.
