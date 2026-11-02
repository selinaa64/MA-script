## configs
### Pfade
Alles hängt an `PROJECT_ROOT` = `02_BL_events/` (aus der Lage von `utils/configs.py` abgeleitet). Pfade unten relativ zu `02_BL_events/`.

| Konstante | Pfad | Inhalt / Erzeuger |
| --- | --- | --- |
| `DATASET_ROOT` | `dataset/` | Rohdaten (PCAPs, Labels, Long-Poll-Logs), wird nur gelesen |
| `OUTPUT_ROOT` | `pipeline_output/` | alle Ausgaben, nie innerhalb von `dataset/` |
| `EXTRACTED_DIR` | `pipeline_output/extracted/` | Schritt 0 und 1 |
| `METADATA_DIR` | `extracted/metadata/` | Metadaten der Eingabedateien |
| `CAPTURE_META_CSV` | `extracted/metadata/capture_meta.csv` | Schritt 0 |
| `EXTRACTION_MANIFEST_CSV` | `extracted/metadata/extraction_manifest.csv` | Schritt 1, Herkunft je Paket-CSV |
| `EXTRACTED_ETH_DIR` / `EXTRACTED_ZIGBEE_DIR` | `extracted/eth/`, `extracted/zigbee/` | Paket-CSVs aus Schritt 1 |
| `PREPARED_DIR` | `pipeline_output/prepared/` | Schritt 2–3: `run_index.csv`, `ground_truth/` |
| `PREPARED_ETH_DIR` / `PREPARED_ZIGBEE_DIR` | `prepared/eth/`, `prepared/zigbee/` | sortierte, beschnittene Paket-CSVs (2b) |
| `ANALYSIS_DIR` | `pipeline_output/analysis/` | `traffic_volume.csv` (4a) |
| `ANALYSIS_NEW_DIR` | `pipeline_output/analysis_new/` | `baseline/`, `events/` (u. a. `events_anker.csv`) |
| `FEATURES_DIR` | `pipeline_output/features/` | Stufe 5: `_windows/`, `_roh/`, `_folds/`, je Feature-Set ein Ordner |
| `QC_DIR` | `pipeline_output/qc/` | Prüfergebnisse (windows, features, folds, clock_drift …) |
| `EVALUATION_DIR` | `pipeline_output/evaluation/` | `problem_a/` |
| `PROBLEM_B_DIR` | `pipeline_output/problem_b/` | Kandidatenströme, Auswertungen, Live-Modell |
| `HOLDOUT_DIR` | `pipeline_output/holdout/` | GEN und COMBI, eingefroren |
| `THESIS_DIR` | `pipeline_output/thesis/` | `zahlen.tex` |
| `MODELS_DIR` | `pipeline_output/models/` | leer, nur Archiv-Skripte |
| `LOGS_DIR` | `pipeline_output/logs/` | leer, ungenutzt |

### `validate_paths() -> None`
- ob die erwarteten Eingabedaten vorhanden sind
  
### `ensure_dirs() -> None`
- Legt die benötigten Ausgabeordner an
## utils
### `identify_capture(pcap: Path) -> dict`
- group, condition, run und channel aus dem PCAP-Dateipfad
### `tool_version(tool: str)-> str`
- Automatische Ermittlung der Version eines externen Werkzeugs zb capinfos



## Schritt 0 – Extraktion der Aufnahmemetadaten

### 1. Ziel

Erfassung der technischen Eigenschaften sämtlicher Rohaufnahmen vor der weiteren Verarbeitung.

Die Metadaten dienen dazu, Unterschiede zwischen den Aufnahmekanälen zu identifizieren, die spätere Datenaufbereitung zu begründen und die Integrität der Rohdateien überprüfbar zu machen.

### 2. Eingaben und Ausgaben

- **Skript:** `extract_fields/extract_metadata.py`
- **Input:** Alle `.pcap`- und `.pcapng`-Dateien unter `dataset/` (rekursive Suche)
- **Umfang:** 90 Dateien (45 Runs × Ethernet und Zigbee) im FF1-Datensatz; zusätzlich die E7-Runs `E-V-B` (FF2), die ebenfalls durch die Stufen 0–4a laufen und in allen Ausschlusslisten stehen (`utils/configs.E7_BEDINGUNGEN`). Stand 30.10.2026: run01 (22.10.) verarbeitet, 92 Dateien; run03 (29.10.) noch nicht verarbeitet. Alle Zahlen in diesen Notizen und in `zahlen.tex` gelten für die 45 FF1-Runs.
- **Output:** `pipeline_output/extracted/metadata/capture_meta.csv`
- **Umfang der Ausgabe:** eine Zeile je Rohaufnahme (90 FF1 + 2 E-V-B run01 = 92)

### 3. Verarbeitung

Für jede Rohdatei wird folgender Befehl ausgeführt:

```bash
capinfos -T -m -Q -K -P <dateipfad>
```

- `-T`: tabellarische Ausgabe
- `-m`: Komma als Feldtrennzeichen
- `-Q`: Werte in doppelte Anführungszeichen setzen
- `-K`, `-P`: Capture- und Paketkommentare unterdrücken

Anschließend erfolgen folgende Schritte:

1. Auswahl und Umbenennung von 13 `capinfos`-Metadatenfeldern.
2. Ergänzung der Messzuordnung (`group`, `condition`, `run`, `channel`, `source_file`).
3. Ermittlung des Snaplen-Werts aus dem ersten Interface Description Block bei PCAPNG-Dateien (`idb_snaplen()`). Bei klassischen PCAP-Dateien steht dieser Wert im Dateikopf.
4. Normalisierung der Dezimaltrennzeichen und Konvertierung numerischer Werte.
5. Ergänzung der Werkzeugversion (`capinfos_version`) und des Extraktionszeitpunkts (`extracted_at`).
6. Schreiben der `capture_meta.csv`. Die Datei wird bei jedem Lauf vollständig neu erstellt, sodass keine doppelten Zeilen durch wiederholte Ausführung entstehen.

Ungültige numerische Werte führen zum Abbruch, statt unbemerkt übernommen zu werden.

### 4. Automatisierte Prüfung

**Prüfskript:** `analysis_pipeline/extract_metadata/check_capture_meta.py`

Geprüft werden (Exit-Code 1 bei mindestens einer Abweichung, sonst Schlusszeile „Alle Pruefungen bestanden.“):

- Vollständigkeit: 90 Metadatensätze für 90 Rohdateien; `source_file` ist genau die Menge der PCAP-Dateien in `dataset/` (keine fehlende, keine fremde Zeile)
- Eindeutigkeit: keine doppelten Datei-Einträge
- Ablage: `group/condition/run/channel` passen zu Ordner und Dateiname; je Run genau ein ETH0- und ein ZIGBEE-Eintrag
- SHA-256: keine identischen Datei-Hashes
- Einheitlichkeit der verwendeten `capinfos`-Version und des Extraktionszeitpunkts
- Erwartete technische Eigenschaften je Aufnahmekanal (ETH0: pcapng, ether, nanoseconds, snaplen „(not set)“; ZIGBEE: pcap, wpan-nofcs, microseconds, snaplen 255); `capture_os`/`capture_application` nur bei ETH0 und je ein Wert
- `duration_s` = `end_time_local` − `start_time_local` (Toleranz 1 ms)
- Übereinstimmung mit den festgelegten Referenzwerten (12 Paketzahl/Dauer-Paare aus Einzelanalysen)
- INFO: Liste der Dateien mit `strict_time_order = False` (derzeit 5, alle ETH0) und Summe `packet_count` (445 446)

**Zweites Prüfskript:** `analysis_pipeline/extract_metadata/helper_analysis.py` (seit 09.10.2026 in `run_pipeline.py --pruefen` enthalten; Exit-Code 1 bei Abweichung; Laufzeit etwa 15 s). Jede Behauptung des Thesis-Abschnitts ist dort eine eigene Prüfung:

1. Zeitordnung: tshark liest die 5 nicht strikt geordneten ETH0-Dateien neu; jede hat Rücksprünge oder Gleichstände; alle Rücksprünge < 3,5 µs; Rücksprünge je Datei = `extract_unsorted_packets` in `pipeline_output/analysis/traffic_volume.csv`
2. Kanalabdeckung: Start/Ende beider Kanäle für alle 45 Runs vorhanden (Versatz nur beschreibend)
3. IDB-Snaplen: `snaplen_interface` = 262144 in allen ETH0-Dateien; Gegenprobe `capinfos -I` (genau eine Schnittstelle, gleiche Capture length)
4. Ethernet-Kürzung: alle 322 773 ETH0-Pakete gelesen; `frame_len == frame_cap_len` überall; längstes Paket 2962 Byte; Pakete > 1514 Byte gezählt
5. Zigbee-Längen: alle 122 673 Frames gelesen; max ≤ 127 Byte; jeder ACK-Frame genau 3 Byte und kein anderer Frame ≤ 3 Byte (Beleg für wpan-nofcs)
6. SHA-256 aller 90 Rohdateien neu gerechnet und gegen `capture_meta.csv` verglichen

### 5. Manuelle Stichprobenprüfung

Exemplarischer Vergleich einer Ethernet-Rohdatei mit der erzeugten CSV:

```bash
capinfos -T -m -Q -K -P dataset/events/E-W-B/run01/E-W-B_run01_ETH0.pcap
```

Zusätzlicher Hash-Abgleich:

```bash
sha256sum dataset/events/E-W-B/run01/E-W-B_run01_ETH0.pcap
```

Die ausgegebenen Werte werden mit der entsprechenden Zeile in `capture_meta.csv` verglichen. Der Vergleich sollte mindestens eine Ethernet- und eine Zigbee-Aufnahme umfassen.

Durchgeführt am 09.10.2026 für E-W-B/run01 (beide Kanäle): capinfos-Werte (Format, Kapselung, Auflösung, Snaplen, Paketzahl 2448 bzw. 988, Dauer 904,835 s bzw. 903,149 s, Aufnahmewerkzeug) und `sha256sum` beider Dateien stimmen mit `capture_meta.csv` überein. Hinweis: capinfos gibt die Zeiten in Lokalzeit aus, die CSV ebenfalls (`start/end_time_local`); für die Dauer ist das unerheblich.

### 6. Analyse und wissenschaftlich relevante Befunde

**Analyseskript:** `analysis_pipeline/extract_metadata/check_capture_meta.py` und `helper_analysis.py`

Für das Thesis-Kapitel relevante Befunde:

| Eigenschaft | Ethernet | Zigbee |
|---|---|---|
| Dateiformat | PCAPNG | PCAP |
| Kapselung | Ethernet | IEEE 802.15.4 ohne gespeicherte FCS |
| Zeitstempelauflösung | Nanosekunden | Mikrosekunden |
| Snaplen | 262144 Byte (IDB) | 255 Byte (Dateikopf) |

Weitere Befunde (Stand 09.10.2026, `helper_analysis.py` und `check_capture_meta.py` beide bestanden):

- In 5 von 45 Ethernet-Aufnahmen (B-B/run04, B-D/run01, B-LONG/run01, E-M-B/run04, E-S-B/run02) treten insgesamt 20 Zeitstempelrücksprünge auf, davon 15 in B-LONG; größter Rücksprung 3,426 µs; keine identischen Zeitstempel. Alle Zigbee-Dateien sind strikt aufsteigend.
- Alle 90 Rohdateien besitzen unterschiedliche SHA-256-Prüfsummen; die Re-Verifikation nach der Aufbereitung ergibt dieselben Werte.
- Aufnahme mit `Dumpcap (Wireshark) 4.4.15` unter `Linux 6.12.75+rpt-rpi-v8` (nur in den pcapng-Dateien hinterlegt); Auswertung mit capinfos/tshark 4.6.6.
- Keine Kürzung: `frame_len == frame_cap_len` in allen 322 773 Ethernet-Paketen. Zwei Pakete sind länger als 1514 Byte (maximal 2962 Byte, B-B/run02); Erklärung Kernel-Offloading, nicht am Pi verifiziert (`ethtool -k eth0` wurde nicht erfasst).
- Zigbee: 122 673 Frames, Längen 3–57 Byte; 50 206 ACK-Frames haben genau 3 Byte (5-Byte-ACK ohne 2-Byte-FCS), kein anderer Frame ist so kurz.
- Kette der Makros `\NDateienUnsortiert` = 5 und `\NPaketeUnsortiert` = 20: `build_prepared_packets.py` zählt `n_rueckwaertsschritte` je Datei in `prepare_manifest.csv` → `analyze_traffic.py` (Schritt 4a) übernimmt sie als `extract_unsorted_packets` in `pipeline_output/analysis/traffic_volume.csv` → `make_thesis_numbers.py` summiert. `helper_analysis.py` [1] prüft diese Werte unabhängig mit tshark auf den PCAPs.

**Konsequenzen für die Pipeline:**

- Einheitliche interne Zeitdarstellung in ganzzahligen Nanosekunden.
- Stabile chronologische Sortierung der Pakete vor zeitabhängigen Analysen.
- Berücksichtigung der unterschiedlichen Link-Layer-Formate.
- Keine zusätzliche Snaplen-bedingte Korrektur erforderlich, sofern die Prüfung auf abgeschnittene Pakete erfolgreich ist.

### 7. Grenzen

- SHA-256 ermöglicht die Überprüfung der Dateiintegrität, belegt jedoch weder die Vollständigkeit noch die Qualität der Aufzeichnung.
- Die Zeitstempelauflösung entspricht nicht automatisch der tatsächlichen Zeitmessgenauigkeit.
- Die Snaplen-Extraktion berücksichtigt bei PCAPNG den ersten Interface Description Block. Die Eignung setzt voraus, dass dieser für die jeweilige Aufnahme maßgeblich ist.
- Eine Prüfung mit `capinfos` und `tshark` ist keine vollständig unabhängige Validierung, da beide Werkzeuge zur Wireshark-Werkzeugfamilie gehören.
- Die Spalte `snaplen` aus capinfos ist bei pcapng „(not set)“; der wirksame Wert steht je Schnittstelle in `snaplen_interface` (IDB). Bei klassischem pcap steht er im Dateikopf (Spalte `snaplen`).
- `duration_s` ist die Spanne erster bis letzter Paketzeit der Datei, nicht die gemeinsame Fensterdauer (Schritt 2a). Raten in der Thesis nutzen das Fenster.
- Die Offloading-Erklärung der zwei Pakete > 1514 Byte ist eine plausible Deutung; die NIC-Einstellungen des Pi wurden nicht gesichert.

### 8. Bezug zur Thesis

**Abschnitt:** `Technische Eigenschaften der Rohaufnahmen`

Zu dokumentieren sind:
- Auswahl und Zweck der technischen Metadaten
- Unterschiede zwischen Ethernet- und Zigbee-Aufnahmen
- Ergebnisse der Prüfung auf zeitliche Reihenfolge und Paketkürzung
- Konsequenzen für die nachfolgende Datenaufbereitung

Implementierungsdetails wie Dezimaltrennzeichen, CSV-Parsing und Byteorder-Verarbeitung bleiben Bestandteil der technischen Dokumentation.

### 9. Abschlusscheck

- [ ] Code verstanden und fachlich überprüft
- [ ] Extraktionsskript erfolgreich ausgeführt
- [ ] Automatisierte Prüfungen erfolgreich
- [ ] Manuelle Stichproben dokumentiert
- [ ] Alle quantitativen Aussagen reproduzierbar
- [ ] Befunde mit den aktuellen Analyseergebnissen abgeglichen
- [ ] Thesis-Abschnitt fertiggestellt
- [ ] Git-Commit und verwendete Werkzeugversion dokumentiert

### Warum der Schritt nötig ist:

- Sollwert für Schritt 1: dort muss pro Datei die Zahl der CSV-Zeilen gleich packet_count sein.
- Randbedingungen für Stufe 2:
  - µs gegenüber ns → Zeit als ganzzahlige Nanosekunden (K2).
  - strict_time_order = False → vor jeder Zeitdifferenz sortieren (K1).
  - Snaplen und Kapselung → keine Kürzung, keine FCS.
- Herkunft: Hashwerte und Werkzeugversionen.

### Spalten aus output 
| Spalte                                        | Bedeutung                             | wird verwendet in                                                                                                  |
| --------------------------------------------- | ------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `group, condition, run, channel, source_file` | Identität aus dem Pfad                | Schlüssel für Joins in Schritt 1 und 4a                                                                            |
| `packet_count`                                | Paketzahl laut capinfos               | **Sollwert in Schritt 1**, 4a `pcap_packets`; Summe 445 446 = `\NPaketeGesamt`                                     |
| `time_precision`                              | nanoseconds bzw. microseconds         | 4a; Text `sec:zeitaufloesung` (zwischen den Kanälen gilt die µs-Auflösung)                                         |
| `strict_time_order`                           | 5 ETH0-Dateien `False`                | begründet das Sortieren (K1)                                                                                       |
| `encapsulation`                               | `ether` / `wpan-nofcs`                | Text: ohne FCS, ohne RSSI/LQI                                                                                      |
| `snaplen` / `snaplen_interface`               | Zigbee 255 (Dateikopf) / ETH0 „(not set)“ im Dateikopf, 262144 je Schnittstelle (IDB) | Text: keine Kürzung; `helper_analysis.py` [3]/[4]                                                                 |
| `duration_s`                                  | letzte minus erste Paketzeit          | 4a, nur zum Abgleich mit Wireshark. **Die Raten in der Thesis nutzen die Fensterdauer aus 2a, nicht diese Spalte** |
| `start/end_time_local`                        | Lokalzeit (08:56 CEST = 06:56 UTC)    | nirgends; nicht als UTC zitieren                                                                                   |
| `sha256`                                      | Fingerabdruck der Datei               | Prüfung auf Dubletten und auf unveränderte Rohdaten                                                                |
| `capture_os/application`                      | nur bei ETH0 gefüllt (Dumpcap 4.4.15) | Text                                                                                                               |
| `capinfos_version`, `extracted_at`            | Auswertungswerkzeug 4.6.6, Zeitpunkt  | Reproduzierbarkeit                                                                                                 |
| `file_type`, `file_size`                      | Dateiformat, Größe                    | `file_type` nur im Text, `file_size` nirgends                                                                      |



## schritt 1 extract packets
### Inputs
- 90 PCAPs unter dataset/< group>/< condition>/< run>/, gesucht in genau dieser Tiefe.
- capture_meta.csv: packet_count ist der Sollwert je Datei.
- utils/fields.py: die Feldlisten, 24 Felder für ETH0 und 28 für Zigbee.
- Das Wireshark-Profil angreifer. Es liegt außerhalb des Repos.
  
### Warum der Schritt nötig ist:
- Aus den PCAPs wird eine Tabelle mit einer Zeile je Paket. Alle späteren Schritte arbeiten auf diesen CSVs, die PCAPs bleiben unberührt.
- Durch die Feldauswahl und das Profil ohne Schlüssel ist das Angreifermodell technisch erzwungen.
- Weil eine Zeile genau ein Paket ist, lassen sich die Zeilenzahlen gegen capinfos prüfen, und Zeit und Länge je Paket sind direkt nutzbar.

### build_cmd()

Der Befehl baut die tshark-Kommandozeile für Stufe 1: tshark -r <pcap> [Optionen] -T fields -e <feld1> -e <feld2> … — also „lies die Datei, gib pro Paket eine Zeile mit genau diesen Feldern aus". Die Optionen im Einzelnen, mit Begründung und ehrlicher Einschätzung, was davon verzichtbar wäre:

-C angreifer: Profil ohne Zigbee-Schlüssel, also genau das, was ein passiver Angreifer sieht. 

-o tcp.desegment_tcp_streams:FALSE (nur ETH0)

Was: Schaltet Wiresharks TCP-Reassemblierung ab. Standardmäßig setzt tshark TLS-Records, die über mehrere TCP-Segmente verteilt sind, wieder zusammen und hängt die TLS-Felder an das letzte Segment des Records.

Warum: Deine Messgrößen sind Zeitstempel und Länge einzelner Pakete — eine CSV-Zeile muss einem Paket entsprechen. Mit Reassemblierung würde eine Zeile plötzlich Felder tragen, die zu Bytes aus früheren Paketen gehören; Zeitbezug und Paketzählung (Zeilenzahl == capinfos-Paketzahl!) wären kaputt.

Begründbarkeit: methodisch zwingend, gehört in die Thesis — inklusive des ehrlichen Tradeoffs (1 von 111 874 Records bekommt den undefinierten Typ 25, weil ein Segment mitten in einem Record beginnt). Nur für ETH0, weil es auf dem Zigbee-Kanal kein TCP gibt.

-T fields

Ausgabeformat „Feldtabelle" statt Paket-Dump/PDML/JSON. Ohne das gibt es keine tabellarische Ausgabe — zwingend.

-E header=n

tshark schreibt keine eigene Kopfzeile. Nötig, weil das Skript die Kopfzeile selbst schreibt: mit den eigenen Spaltennamen aus fields.py (z. B. frame_time_epoch statt frame.time_epoch) plus den fünf Provenienzspalten (group, condition, run, channel, source_file), die tshark gar nicht kennt. Zwingend im gegebenen Design.

-E separator=,

Komma als Trennzeichen (tshark-Default wäre Tab). Inhaltlich beliebig — begründbar schlicht damit, dass die Ausgabe eine reguläre CSV sein soll, die pandas/csv ohne Sonderkonfiguration liest. Reines Implementierungsdetail, gehört nicht in die Thesis.

-E occurrence=a — die wichtigste der drei E-Optionen

Was: Gibt alle Vorkommen eines Felds im Paket aus, nicht nur das erste (Default f = first).

Warum: Ein einzelnes ETH-Paket kann mehrere TLS-Records enthalten — in deinem Datensatz betrifft das 13 019 Pakete. Mit dem Default würde je Paket stillschweigend nur der erste Record-Typ und die erste Record-Länge überleben; jede Aussage über Record-Größenverteilungen wäre verzerrt, und zwar unsichtbar. Empirisch begründbar, gehört als „Extraktion vor Aggregation"-Entscheidung in die Thesis.

-E aggregator=|

Was: Verbindet diese Mehrfachwerte mit | statt mit dem Default — und der Default-Aggregator ist ausgerechnet das Komma.

Warum: Zusammen mit separator=, wäre der Default fatal: Ein Paket mit drei TLS-Records würde drei zusätzliche Kommas in die Zeile injizieren → Spaltenverschiebung, still korrupte CSV. aggregator=| ist also keine Geschmacksfrage, sondern die zwingende Konsequenz aus occurrence=a + Komma-Separator. Beide gehören als Paar begründet.

-E quote=d

Was: Setzt jeden Feldwert in doppelte Anführungszeichen.

Ist das die unnötige Option? In der Praxis fast: Bei deinen 24+28 Feldern (Zahlen, Adressen, Ports, Flags) enthält praktisch kein Einzelwert je ein Komma, und Mehrfachwerte sind schon per | entschärft. Der Datensatz würde vermutlich auch ohne quote=d identisch parsen. Trotzdem würde ich sie behalten: Sie ist die einzige Absicherung gegen den Restfall (z. B. ein exotischer dns_qry_name), ein einziges unquotiertes Komma würde die Spalten still verschieben, und dein Einlesecode verlässt sich explizit darauf („csv.reader versteht die Anführungszeichen von tshark", extract_packets.py). Kosten: null. Das ist defensive Redundanz, keine Notwendigkeit — und genau so würde ich es einordnen: verzichtbar im Erwartungsfall, billige Versicherung gegen den Fehlerfall, der sonst unentdeckt bliebe (die QC prüft Zeilenzahl gegen capinfos, aber eine Spaltenverschiebung innerhalb einer Zeile fiele erst viel später auf).

Für die Thesis

In den Text gehören nur zwei Entscheidungen: die abgeschaltete Desegmentierung (mit Begründung + Typ-25-Artefakt) und occurrence=a/aggregator (Mehrfach-Records bleiben vollständig erhalten, 13 019 betroffene Pakete). Separator, Quoting und Header-Unterdrückung sind Implementierungsdetails ohne methodische Bedeutung — nach deinem eigenen Kriterium nicht beschreiben. Vollständig reproduzierbar ist der Befehl ohnehin: Er steht je Datei wortwörtlich in der Spalte tshark_cmd der extraction_manifest.csv.


### Outputs
- extracted/eth/…/*_ETH0.csv: 45 Dateien, 322 773 Zeilen, 5 + 24 Spalten.
- extracted/zigbee/…/*_ZIGBEE.csv: 45 Dateien, 122 673 Zeilen, 5 + 28 Spalten.
- extracted/metadata/extraction_manifest.csv: eine Zeile je Datei mit Herkunft, output_csv, rows, expected_packets, extracted_at, tshark_version und tshark_cmd


### Spalten aus output 
### Zigbee-Spalten

| Spalten                                                                                 | Inhalt im Datensatz                                                                                                        | genutzt                                                                               |
| --------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `frame_number`                                                                          | 1…N, lückenlos                                                                                                             | nur QC                                                                                |
| `frame_time_epoch`                                                                      | Zeit in µs-Auflösung                                                                                                       | **2a** (Fenster), **2b** (`epoch_ns`)                                                 |
| `frame_len`, `wpan_frame_length`                                                        | in jeder Zeile gleich, 3–57 B, ohne FCS                                                                                    | `frame_len`: 4a, Baseline-Analyse, alt als Merkmal. `wpan_frame_length` ist redundant |
| `wpan_frame_type`                                                                       | ACK 50 206, MAC-Kommando 44 989, Daten 27 475, „Beacon" 3                                                                  | alt als Merkmal                                                                       |
| `wpan_cmd`                                                                              | nur `0x04` = Data Request, bei allen 44 989 Kommandos                                                                      | noch nirgends. Belegt aber, dass die Kommandos Polling sind                           |
| `wpan_security`                                                                         | überall False. MAC-Sicherheit ist aus, gesichert wird auf NWK-Ebene                                                        | –                                                                                     |
| `wpan_ack_request`, `pending`, `pan_id_compression`, `version`, `*_addr_mode`, `seq_no` | MAC-Header-Flags                                                                                                           | noch nirgends; Kandidaten für die Baseline-Analyse                                    |
| `wpan_dst_pan`                                                                          | nur `0x3dda`. ACKs haben keine PAN-ID                                                                                      | QC gegen fremde Netze                                                                 |
| `wpan_src16/dst16`                                                                      | `0x0000` Koordinator, `0x748c` Fenster-/Erschütterungssensor, `0x7995` Bewegungsmelder; als Ziel auch `0xffff` (Broadcast) | **2b** (Retransmission-Schlüssel), alt als Senderrolle                                |
| `wpan_src64/dst64`                                                                      | immer leer                                                                                                                 | –                                                                                     |
| `zbee_nwk_frame_type`, `radius`, `seqno`, `src`, `dst`                                  | 27 475 NWK-Frames (22 111 Kommandos, 5 364 Daten); NWK-Quelle = MAC-Quelle in allen                                        | noch nirgends                                                                         |
| `zbee_nwk_cmd_id`                                                                       | **immer leer, gewollt so** (mit Schlüssel waren es genau diese 22 111 Zellen)                                              | Test verbietet Befüllung                                                              |
| `zbee_sec_counter`                                                                      | Frame-Counter aus dem Security-Header                                                                                      | **2b** (`is_retransmission`), **4a** (`loss_*`), alt                                  |
| `zbee_sec_src64`                                                                        | EUI-64 bei allen 27 475 gesicherten Frames                                                                                 | **4a** (Verlust je Knoten), QC                                                        |
| `zbee_sec_key_id`                                                                       | `0x01` (Netzwerkschlüssel) bei allen gesicherten Frames                                                                    | –                                                                                     |

Die Herkunft der Short-Adressen: `0x0000` gehört zur EUI `f0:82:…:21:17`, `0x748c` zu `18:fc:…:1c:50`, `0x7995` zu `00:0d:…:cb:e4`. Das ergibt sich aus den gesicherten Frames.

### ETH0-Spalten

| Spalten                                                                | Inhalt                                                                                                        | genutzt                                  |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| `frame_number`, `frame_cap_len`                                        | lückenlos; `cap_len == len` überall                                                                           | QC (Kürzung)                             |
| `frame_time_epoch`, `frame_len`                                        | ns-Zeit, 54–2962 B                                                                                            | **2a/2b**, **4a**, Baseline-Analyse, alt |
| `eth_src/dst`, `eth_type`                                              | IPv4 318 098, ARP 4 454, IPv6 221                                                                             | QC                                       |
| `ip_src/dst`, `ip_proto`, `ip_len`                                     | TCP 315 425, UDP 2 664, IGMP 8; 1 ICMP-Fehlerpaket mit `1\|6`                                                 | `ip_src/dst` alt (Richtung)              |
| `tcp_srcport/dstport`, `tcp_stream`, `tcp_flags`, `tcp_len`, `tcp_seq` | Port 443 (Cloud): 169 251, Port 8444 (lokale API): 146 175; 6–3 142 Streams je Run                            | Ports und Flags alt, `tcp_stream` QC     |
| `tcp_analysis_retransmission`                                          | **1 178 Pakete in 17 Runs**, davon B-LONG-A 800 und B-LONG 234                                                | –                                        |
| `tls_record_content_type/length`                                       | 133 040 Records: 23 = 77 246, 22 = 38 485, 20 = 8 942, 21 = 8 366, 25 = 1; 14 172 Pakete mit mehreren Records | noch nirgends                            |
| `tls_record_opaque_type`                                               | immer leer; der ServerHello zeigt TLS 1.2 (`0x0303`, in zwei Runs stichprobenartig geprüft)                   | –                                        |
| `udp_*`, `dns_qry_name`                                                | Hintergrundverkehr; 168 DNS-Zellen mit mehreren Werten                                                        | –                                        |


Wichtig für die Weiterarbeit: Spalten mit | dürfen nicht blind in Zahlen umgewandelt werden. Das betrifft tls_*, dns_qry_name und das eine ICMP-Paket.

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Eine Zeile je Frame mit genau den Klartext-Metadaten, die ein passiver Beobachter ohne Schlüssel sieht; reproduzierbar über ein Manifest.

#### 2. Eingaben und Ausgaben
- **Skript:** `extract_fields/extract_packets.py`, Feldlisten `utils/fields.py` (24 ETH0-, 28 Zigbee-Felder), Pfade `utils/configs.py`
- **Input:** `dataset/*/*/*/*.pcap(ng)` (genau Tiefe 4; Schritt 0 sucht rekursiv, Schritt 1 nicht), `capture_meta.csv` (Sollwert `packet_count`)
- **Output:** `pipeline_output/extracted/{eth,zigbee}/<cond>/<run>/<cond>_<run>_<KANAL>.csv` (90 Dateien) und `extracted/metadata/extraction_manifest.csv` (Append, eine Zeile je Extraktion: `rows`, `expected_packets`, `tshark_version`, `tshark_cmd` wörtlich)
- **Stand:** 90 Zeilen im Manifest, eine Version (TShark 4.6.6), `extracted_at` 28.09.2026

#### 3. Verarbeitung
- `tshark -r <pcap> -C angreifer [-o tcp.desegment_tcp_streams:FALSE nur ETH0] -T fields -E header=n -E separator=, -E quote=d -E occurrence=a -E aggregator=| -e …` (`build_args`, Z. 57–85); Kopfzeile schreibt das Skript selbst (5 Provenienzspalten + Feldnamen).
- Überspringlogik (`reextract_reason`, Z. 178–214): neu extrahiert wird bei abweichender Kopfzeile, abweichender Zeilenzahl, fehlendem Manifesteintrag, anderer tshark-Version, anderem Profil oder anderer Kommandozeile (Pfad ausgenommen); sonst `SKIP`.
- Exit 1, wenn keine tshark-Version ermittelbar; Exit 2 bei Zeilenzahl ≠ `packet_count` oder fehlendem Sollwert.

#### 4. Automatisierte Prüfung
- Im Skript selbst: Zeilen je CSV = `packet_count` aus capinfos (Konsistenz, keine unabhängige Verifikation).
- `tests/test_invarianten.py`: `test_extraktion_ohne_schluessel` (Profil `angreifer` im Code **und** `zbee_nwk_cmd_id` in allen extracted- und prepared-Zigbee-CSVs leer), `test_extraktion_einheitlich` (jede CSV hat Manifesteintrag, Kommandozeile endet auf die aktuellen `build_args`, genau eine Version).
- `analysis_pipeline/extract_fields/helper.py` (umgebaut 10.10.2026, in `run_pipeline.py --pruefen`, Exit 1 bei Abweichung): [1] je Kanal eine CSV je Rohdatei, Kopfzeile = aktuelle Feldliste, keine verrutschten Zeilen, `frame_number` 1…n, Zeilen = `packet_count`, Provenienz je Zeile = `capture_meta.csv`; [2] durchgehend leer genau `tls_record_opaque_type` bzw. `wpan_src64`, `wpan_dst64`, `zbee_nwk_cmd_id`; [3] genau ein TLS-Record Typ 25, INFO Records (133 040), Pakete mit mehreren Records (14 172), Retransmissions je Aufnahme (1 178 in 17); [4] genau eine PAN-ID, genau drei Quell-Kurzadressen, max. Framelänge ≤ 127 B, alle 50 206 ACKs 3 B; [5] Vergleich mit `_archiv/extracted_zigbee_mit_schluessel`: alle Spalten außer `zbee_nwk_cmd_id` identisch (45/45), dort 22 111 Zellen befüllt. Frame-Counter-Lücken, Zeitordnung und Gültigkeitsfenster sind entfernt (Stufe 2 und `helper_analysis.py`).

#### 5. Manuelle Stichprobe
```bash
tshark -r dataset/events/E-W-B/run01/E-W-B_run01_ETH0.pcap -C angreifer -o tcp.desegment_tcp_streams:FALSE -T fields -e frame.number | wc -l   # 2448
tshark -r dataset/events/E-W-B/run01/E-W-B_run01_ZIGBEE.pcap -C angreifer -c 1 -T fields -e frame.time_epoch -e frame.len -e wpan.src16 -e zbee_nwk.cmd.id -e zbee.sec.counter -e zbee.sec.src64
```
```bash
PS C:\Users\selin\OneDrive\masterarbeit\00-doku-oder-so\MA-script> tshark -r C:\Users\selin\OneDrive\masterarbeit\00-doku-oder-so\MA-script\02_BL_events\dataset\baselines\B-A\run01\B-A_run01_ZIGBEE.pcap `
>> -C zigbee_gt `
>> -T fields `
>> -E 'header=n' `
>> -E 'separator=,' `
>> -E 'quote=d' `
>> -E 'occurrence=a' `
>> -E 'aggregator=|' `
>> -e frame.number `
>> -e frame.time_epoch `
>> -e frame.len `
>> -e wpan.frame_length `
>> -e wpan.frame_type `
>> -e wpan.cmd `
>> -e wpan.security `
>> -e wpan.ack_request `
>> -e wpan.pending `
>> -e wpan.pan_id_compression `
>> -e wpan.version `
>> -e wpan.src_addr_mode `
>> -e wpan.dst_addr_mode `
>> -e wpan.seq_no `
>> -e wpan.dst_pan `
>> -e wpan.src16 `
>> -e wpan.dst16 `
>> -e wpan.src64 `
>> -e wpan.dst64 `
>> -e zbee_nwk.frame_type `
>> -e zbee_nwk.cmd.id `
>> -e zbee_nwk.radius `
>> -e zbee_nwk.seqno `
>> -e zbee_nwk.src `
>> -e zbee_nwk.dst `
>> -e zbee.sec.counter `
>> -e zbee.sec.src64 `
>> -e zbee.sec.key_id `
>> | Select-Object -First 10 > test2.csv 
```

Erwartet (durchgeführt 09.10.2026): 2448 bzw. 988 Zeilen = CSV-Datenzeilen; Zeile 1 der Zigbee-CSV `1787584504.568873000 | 45 | 0x0000 | (leer) | 1828672 | f0:82:c0:ff:fe:25:21:17`. Profilprüfung nur per `ls %APPDATA%\Wireshark\profiles\angreifer` (darf keine `zigbee_pc_keys` enthalten); **nicht** `tshark -G currentprefs` benutzen, das könnte bei falschem Profil den Schlüssel ausgeben.

#### 6. Befunde
- 322 773 ETH0- und 122 673 Zigbee-Zeilen; `zbee_nwk_cmd_id` in 0 Zellen befüllt (pandas-Zählung über alle 45 Zigbee-CSVs; direkt am pcap mit `-C angreifer` ebenfalls 0).
- Durchgehend leer: ETH `tls_record_opaque_type` (kein TLS 1.3); Zigbee `wpan_src64`, `wpan_dst64` (nur Kurzadressen), `zbee_nwk_cmd_id` (ohne Schlüssel).
- `tcp_analysis_retransmission`: 1 178 Pakete in 17 ETH0-Dateien (B-LONG-A 800, B-LONG 234) mit tshark 4.6.6; mit 4.2.2 waren es 997 → Grund für die Versionsprotokollierung im Manifest.
- TLS: 133 040 Records, genau 1 mit undefiniertem Typ 25 (Folge der abgeschalteten Desegmentierung).
- Profilordner `angreifer` enthält keine `zigbee_pc_keys`; `zigbee_gt` enthält sie (nur Dateinamen geprüft).
- Bytegleiche Neuextraktion auf einem zweiten System mit derselben Version (Thesis-Aussage, Abschnitt Extraktion).

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Provenienzspalten `group/condition/run` stehen in jeder CSV; `condition` kodiert die Versuchsbedingung und darf nie Merkmal werden (geprüft erst in Stufe 3/Problem B, nicht in Stufe 1).
- `tcp_analysis_retransmission` ist ein Analysefeld von tshark, kein Header; versionsabhängig.
- Verwaiste CSVs (pcap entfernt) werden nie gelöscht; Manifest-Kopfzeile wird nur beim Anlegen geschrieben.
- Installationsunabhängig; nur der Profilname ist lokal. Kein Zugriff auf Labels, Long-Poll oder Schlüssel (Eingabe sind nur pcaps). Archiv `pipeline_output/_archiv/*_mit_schluessel` enthält die alte Extraktion mit Schlüssel und ist nicht Teil des aktiven Pfads.

#### 8. Bezug zur Thesis
Abschnitt „Paketextraktion“ (sec:extraktion): Profil ohne Schlüssel und Gegenprobe (nur `zbee_nwk_cmd_id` unterscheidet sich), Feldgruppen-Tabelle, Desegmentierung mit Typ-25-Artefakt, leere Spalten, Manifest und bytegleiche Neuextraktion. Nicht in die Thesis: Separator/Quote/Header-Optionen, Überspringlogik, absolute Pfade im Manifest.

#### 9. Abschlusscheck
- [x] Zeilen = capinfos für alle 90 Dateien (Skript, Exit 0)
- [x] Tests `test_extraktion_*` bestanden (58/58 am 06.10.2026)
- [x] Stichprobe E-W-B/run01 durchgeführt (09.10.2026)
- [x] `helper.py` mit Exit-Code versehen und in `--pruefen` aufgenommen (10.10.2026, alle Prüfungen bestanden)
- [x] veraltete Kommentare im Skriptkopf entfernt, Docstring und Importe bereinigt (10.10.2026; Lauf danach: 90 × SKIP, Manifest unverändert)
- [ ] Commit der Änderungen (offen)


## Schritt 2A
### Inputs
- Die 90 extrahierten Paket-CSVs aus Schritt 1, also extracted/{eth,zigbee}/< cond>/< run>/*.csv.
- Gelesen wird nur die Spalte frame_time_epoch. Condition und Run kommen aus dem Pfad.




end_offset = zigbee_last − eth_last beantwortet „wer hörte zuerst auf?" — negativ heißt: Zigbee endete 0,193 s vor ETH. loss_end beantwortet „wie viel gemeinsame Beobachtungszeit fehlt dadurch am Ende?"
### Was der Code macht
- file_bounds() geht jede Datei einmal durch und merkt sich die erste und letzte Zeile sowie die Zeilenzahl. Die Zeit wird dabei exakt als ganzzahlige Nanosekunden gerechnet (über Decimal).
  - Es wird bewusst nicht sortiert. Der Code nimmt an, dass die Rücksprünge aus Schritt 0 so klein sind, dass erste und letzte Zeile trotzdem Minimum und Maximum sind.
  - Geprüft: Die Annahme gilt in allen 90 Dateien.
- build_rows(), je Run:
  - Fehlt ein Kanal, bekommt der Run usable=False und einen Hinweis, fällt aber nicht stillschweigend weg.
  - Fenster: valid_from = max(erste Zeit ETH, erste Zeit Zigbee), valid_to = min(letzte Zeit ETH, letzte Zeit Zigbee).
  - Versatz (mit Vorzeichen, positiv heißt: Zigbee später): start_offset = zigbee_first − eth_first, end_offset = zigbee_last − eth_last.
  - Verlust: loss_start = max(0, start_offset), loss_end = max(0, −end_offset). Damit gilt loss_start + loss_end = eth_duration − valid_duration.
  - Frage	wer früher, um wie viel?	wie viel Beobachtungszeit weg (auf eth0 bezogen)?
- Die Datei prepared/run_index.csv wird bei jedem Lauf komplett neu geschrieben, eine Zeile je Run.
### Warum der Schritt nötig ist

- Die beiden Mitschnitte laufen getrennt. Außerhalb des gemeinsamen Bereichs fehlt ein Kanal. Ein Fenster dort würde „kein Zigbee-Frame" als Signal lernen, obwohl nur die Aufnahme noch nicht lief.

- Wichtig ist, dass dieser Schritt nichts beschneidet. Er legt nur die Grenzen fest. Beschnitten wird erst in 2b, und alle folgenden Schritte richten sich nach diesen Grenzen.

### Spalten von `run_index.csv` und ihre Verwendung

| Spalten                                    | Bedeutung                         | genutzt von                                                                                                                                                                        |
| ------------------------------------------ | --------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `condition, run`                           | Schlüssel                         | überall                                                                                                                                                                            |
| `usable, note`                             | auswertbar? (alle 45: `True`)     | alle Leser filtern darauf                                                                                                                                                          |
| **`valid_from_ns, valid_to_ns`**           | **gemeinsames Gültigkeitsfenster, exakt in ns** | **2b** (Beschnitt, `t_rel_s`), **3a/3b/3b'** (`in_valid_window`, Randabstände), **3d** (Sperrintervalle beschneiden), **4a** (Bezugsdauer für Raten), Tests, `analyze_baseline.py` |
| `valid_from_utc, valid_to_utc`             | dieselben Grenzen in lesbarer Form | nur Anzeige                                                                                                                                                                        |
| `eth_first_ns, eth_last_ns`                | Rohgrenzen des Ethernet-Kanals    | Nachvollziehbarkeit                                                                                                                                                                |
| `zigbee_first_ns, zigbee_last_ns`          | Rohgrenzen des Zigbee-Kanals      | Nachvollziehbarkeit                                                                                                                                                                |
| `eth_packets, zigbee_packets`              | Pakete vor dem Beschnitt          | nur Information                                                                                                                                                                    |
| `eth_duration_s, zigbee_duration_s, valid_duration_s` | Dauern, auf 6 Stellen gerundet | Prüfung I5 in `helper_ground_truth`; **4a** rechnet absichtlich mit der ns-Differenz und nicht mit dieser gerundeten Spalte                                                        |
| `start_offset_s, end_offset_s`             | Start-/Endversatz zwischen ETH0 und Zigbee | Prüfskript, Thesis-Text                                                                                                                                                            |
| `loss_start_s, loss_end_s, loss_total_s`   | durch das gemeinsame Fenster verlorene Randbereiche | `make_thesis_numbers` → `\VerlustMax`, `\VerlustMedian`, `\NRunsOhneVerlust`                                                                                                       |
| `zigbee_starts_later, zigbee_ends_earlier` | zeigt, welcher Kanal die jeweilige Grenze bestimmt | Zählungen 25/45 bzw. 27/45                                                                                                                                                         |

### was in thesis anpassen
sec:gueltigkeitsfenster

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Je Aufnahme den Zeitbereich festlegen, den beide Kanäle tatsächlich decken; nichts wird beschnitten, nur Grenzen werden bestimmt.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_run_index.py`; **Prüfung:** `analysis_pipeline/prepare/helper_run_index.py`
- **Input:** `extracted/{eth,zigbee}/*/*/*.csv`, nur Spalte `frame_time_epoch`
- **Output:** `pipeline_output/prepared/run_index.csv`, 45 Zeilen, alle `usable = True`, `note` leer
- **Einzelaufruf:** `python prepare/build_run_index.py` → „45 Runs, davon 45 auswertbar“, „Verlust an gemeinsamer Dauer: 0.0-7.5 s“, „Zigbee endet früher in 27 von 45 Runs“; dann `python analysis_pipeline/prepare/helper_run_index.py` → „Konsistenz … 45/45 OK“

#### 3. Verarbeitung (exakt)
- Grenzen je Datei = erste und letzte **Datenzeile in Dateireihenfolge** (`file_bounds`, Z. 59–70), nicht Minimum/Maximum. Annahme im Kommentar: Rücksprünge im µs-Bereich ändern erste/letzte Zeile nicht. Empirisch für alle 90 Dateien wahr; kein Helper prüft es.
- `valid_from = max(eth_first, zigbee_first)`, `valid_to = min(eth_last, zigbee_last)`; `usable = False` nur bei fehlendem Kanal oder `valid_to <= valid_from` (kein Mindestdauer- oder Verlustkriterium).
- `start_offset = zigbee_first − eth_first`, `end_offset = zigbee_last − eth_last` (positiv = Zigbee später); `loss_start = max(0, start_offset)`, `loss_end = max(0, −end_offset)`; Verlust ist immer verlorene **ETH0**-Zeit. Zigbee-Zeit außerhalb des ETH0-Mitschnitts zählt nicht als Verlust (`zigbee_duration_s − valid_duration_s` liefert sie).
- Umrechnung `int(Decimal(text) * 10**9)`, exakt; Ausgabe auf 6 Dezimalen gerundet.

#### 4. Automatisierte Prüfung
- `helper_run_index.py` (umgebaut 10.10.2026, OK/FEHLT mit Exit-Code, in `--pruefen`): [2] Kennzahlen als Quelle der Textzahlen (Verlust max/Median, Runs ohne Verlust, Zigbee-Zeit außerhalb max/Median, 25/27, Versatzbereiche, Zigbee-Framerate Median 0,88, 0,61–1,22); [3] Identität `loss_start + loss_end = eth_duration − valid_duration` (Toleranz 1e-5); [4] gegen die Quellen: erste/letzte Zeile jeder extrahierten CSV = Minimum/Maximum (Annahme der Fensterbestimmung), Run-Index-Grenzen = erste/letzte Zeile ns-genau, Paketzahl und Dauer je Datei = capinfos (±1e-6 s); [5] `valid_from = max(erste)`, `valid_to = min(letzte)`, kein leeres Fenster. Lauf 10.10.2026: alle Prüfungen bestanden, 90 Dateien gelesen.
- Indirekt: `helper_ground_truth.py` I5/J6 (Randabstände der Labels/Meldungen = `valid_duration_s`), `helper_prepared_packets.py` P7 (jedes Paket im Fenster).

#### 5. Manuelle Stichprobe
```bash
capinfos -a -e -c -u dataset/events/E-W-B/run01/E-W-B_run01_ETH0.pcap
capinfos -a -e -c -u dataset/events/E-W-B/run01/E-W-B_run01_ZIGBEE.pcap
```
Erwartet: ETH0 2448 Pakete, 904,835 s, 17:15:03,075 bis 17:30:07,910 lokal; ZIGBEE 988 Pakete, 903,149 s, 17:15:04,569 bis 17:30:07,718. In `run_index.csv` stehen dieselben Grenzen als ns-UTC (lokal −2 h); `valid_from` = Zigbee-Start (+1,494 s), `valid_to` = Zigbee-Ende (−0,193 s), `loss_total` 1,686 s.

#### 6. Befunde (45 Runs)
- Versatz Start −6,597 … +5,944 s, Ende −5,215 … +11,851 s; Verlust 0 … 7,514 s (E-M-B/run01), Median 2,183 s; größter Anteil 1,33 % (E-S-A/run01); 8 Runs ohne Verlust (B-A/run02, B-C/run01, E-M-C/run02, E-S-B/run01, E-S-D/run01, E-W-A/run02, E-W-C/run01, E-W-C/run02).
- Zigbee startet später in 25/45, endet früher in 27/45 Runs.
- Zigbee-Seite außerhalb des Fensters bis 11,85 s (B-LONG, Drift), Median 1,80 s.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Grenzen liegen auf zwei driftenden Uhren; bei 12/24 h bis 7/14 s Drift (nur für Langzeit relevant, Fensterlage trotzdem unkritisch).
- Weil Zigbee im Mittel nur etwa ein Frame pro Sekunde liefert, enthält der Versatz auf dieser Seite die Zeit bis zum ersten/nach dem letzten Frame.
- Installationsunabhängig; liest nur Zeitstempel. Kein Zugriff auf Labels, Long-Poll, Schlüssel.

#### 8. Bezug zur Thesis
Unterabschnitt „Gültigkeitsfenster“ (sec:gueltigkeitsfenster): Regel, Versatz vs. Verlust, Zahlen oben, „alle 45 auswertbar“, Hinweis auf Drift bei Langzeitaufnahmen. Nicht in die Thesis: utc-Anzeigespalten, Rundung, Flags.

#### 9. Abschlusscheck
- [x] Skript und Helper laufen (28.09.2026); Zahlen am 09.10.2026 gegen capinfos nachgerechnet
- [x] Helper um Prüfung first/last gegen CSVs und capinfos sowie Kennzahlen erweitert (10.10.2026, bestanden)
- [ ] Thesis-Satz „rund 14 Sekunden je Tag“ trägt die QC-Zahl direkt; Makro `\UhrDriftSekundenProTag` erst nach P0-3 wieder verwenden
- [ ] `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_run_index.md`) ist auf dem Stand 32 Runs und nicht mehr Quelle


## schritt 2B build_prepared_packets.py
### Inputs
- Die 90 extrahierten CSVs aus Schritt 1.
- run_index.csv aus 2a, daraus valid_from_ns und valid_to_ns der auswertbaren Runs.
### Was der Code macht

- Pro Datei, ohne ein Paket inhaltlich zu verändern oder zu filtern:

- Umrechnen: frame_time_epoch wird über Decimal exakt in ganzzahlige Nanosekunden umgerechnet und als Spalte epoch_ns gespeichert.
- Rücksprünge zählen: gezählt werden Paare benachbarter Pakete, bei denen das zweite früher liegt (n_rueckwaertsschritte).
- Sortieren: stabil nach epoch_ns. Bei gleicher Zeit bleibt die Dateireihenfolge erhalten.
- Beschneiden: Es bleiben nur Pakete mit valid_from ≤ t ≤ valid_to, die Grenzen zählen mit. Weggefallene Pakete werden als „vor" bzw. „nach dem Fenster" gezählt.
- Neue Spalten berechnen, erst danach:
  - t_rel_s: Sekunden seit valid_from.
  - iat_s: Abstand zum vorherigen Paket derselben Datei. Beim ersten Paket bleibt das Feld leer, Abstände über die Fenstergrenze entstehen also nicht.
  - pkt_index: laufende Nummer 0…n−1 nach dem Sortieren.
- Nur Zigbee, is_retransmission: Der Schlüssel ist (wpan_src16, zbee_sec_counter). Beim ersten Auftreten wird False gesetzt, bei jeder Wiederholung True. Frames ohne Security-Header (ACKs, Data Requests) bleiben leer. Die Frames werden markiert, nicht gelöscht.
- Schreiben: prepared/{eth,zigbee}/<cond>/<run>/*.csv bekommt die Originalspalten plus die neuen. Dazu kommt prepare_manifest.csv mit einer Zeile je Datei.
### Warum der Schritt nötig ist
- Ohne Sortieren gäbe es negative Paketabstände (K1).
- Mit float statt ganzzahligen Nanosekunden gingen bei Werten dieser Größe etwa 240 ns Genauigkeit verloren (K2).
- Außerhalb des Fensters fehlt ein Kanal (K12).
- Retransmissions tragen denselben Zähler wie das Original und würden sonst als zusätzliche Ereignisse zählen (K29).

### Was damit belegt ist
- 445 446 Pakete eingelesen, 532 außerhalb der Fenster entfernt, 444 914 geschrieben. Es gibt keine inhaltliche Filterung.
- 20 Rücksprünge in 5 ETH0-Dateien, in Zigbee keine.
- 73 Retransmissions: 57 vom Koordinator, 9 vom Bewegungsmelder, 7 vom Fenster-/Erschütterungssensor, verteilt auf 20 Runs.
  - Alle 73 haben dieselbe MAC-Sequenznummer und dieselbe Länge wie das Original. Das bestätigt, dass es echte MAC-Wiederholungen sind.
  - 41 Frames wurden einmal wiederholt, 1 zweimal und 10 dreimal. Mehr als drei Wiederholungen kommen nicht vor, das passt zum Standardwert macMaxFrameRetries = 3 in IEEE 802.15.4.
- Funkverlust im Fenster: 35 fehlende Frames, verteilt auf 23 beim Koordinator, 9 beim Bewegungsmelder und 3 beim Fenster-/Erschütterungssenso
#### Neue Spalten und Manifest

| Spalte | Bedeutung | genutzt von |
| --- | --- | --- |
| `epoch_ns` | exakte Zeit in Nanosekunden | **4a** (Zeitspanne und Raten), `analyze_baseline`, künftige Merkmale |
| `t_rel_s` | relative Zeit innerhalb des gemeinsamen Gültigkeitsfensters | künftige Fensterbildung |
| `iat_s` | Abstand zum vorherigen Paket innerhalb derselben Datei; gemischt über alle Geräte und Richtungen | Manifest (`max_iat_s`) → **4a** / Thesis (`\EthPauseMax` = 9,99 s) |
| `pkt_index` | Position des Pakets nach der Aufbereitung | Prüfung / Nachvollziehbarkeit |
| `is_retransmission` | Kennzeichnung einer Wiederholung (`ja` / `nein` / leer, je nach Kanal bzw. Verfügbarkeit) | alte Analyseskripte haben danach gefiltert; relevant für Zählungen in `analyze_baseline` |
| **Manifest:** `n_eingelesen` | Anzahl der vor der Aufbereitung eingelesenen Pakete | Bilanz je Datei; **4a** |
| **Manifest:** `n_geschrieben` | Anzahl der nach Beschnitt/Aufbereitung geschriebenen Pakete | Bilanz je Datei; **4a** |
| **Manifest:** `n_vor_fenster`, `n_nach_fenster` | Anzahl der Pakete außerhalb des gemeinsamen Gültigkeitsfensters am Anfang bzw. Ende | **4a** (`cut_*`), `make_thesis_numbers` |
| **Manifest:** `n_rueckwaertsschritte` | Anzahl erkannter Zeitrücksprünge vor der Sortierung | **4a** (`extract_unsorted_packets`), `make_thesis_numbers` → `\NPaketeUnsortiert` |
| **Manifest:** `n_retransmissions` | Anzahl erkannter Wiederholungen | `make_thesis_numbers` → `\NRetransmissions`, `analyze_baseline` |
| **Manifest:** `max_iat_s` | größter Interarrival-Abstand innerhalb der aufbereiteten Datei | **4a** / Thesis → `\EthPauseMax` |
| **Manifest:** `erstes_t_rel_s`, `letztes_t_rel_s` | relative Zeit des ersten bzw. letzten geschriebenen Pakets innerhalb des Gültigkeitsfensters | Prüfung der zeitlichen Abdeckung / Nachvollziehbarkeit |

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Einheitliche, zeitgeordnete Pakettabelle je Aufnahme und Kanal im Gültigkeitsfenster; keine Merkmale, keine inhaltliche Filterung.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_prepared_packets.py`; **Prüfung:** `analysis_pipeline/prepare/helper_prepared_packets.py` (P1–P13, Exit 1 bei Verstoß, läuft auf Modulebene)
- **Input:** `run_index.csv` (`condition, run, usable, valid_from_ns, valid_to_ns`), extracted-CSVs (genutzt: `frame_time_epoch`, bei Zigbee zusätzlich `zbee_sec_counter`, `wpan_src16`; alles andere wird durchgereicht)
- **Output:** `prepared/{eth,zigbee}/<cond>/<run>/*.csv` (Originalspalten + `epoch_ns, t_rel_s, iat_s, pkt_index` [+ `is_retransmission` nur Zigbee]), `prepared/prepare_manifest.csv`
- **Einzelaufruf:** `python prepare/build_prepared_packets.py` → 90 Zeilen „kanal cond/run n -> n“, Summe „445446 Pakete eingelesen, 444914 geschrieben (532 ausserhalb …)“; dann `python analysis_pipeline/prepare/helper_prepared_packets.py` → P1–P13 OK, Retrans `{0x0000: 57, 0x748c: 7, 0x7995: 9} Summe 73`, max. eth0-Pause 9,99 s, Maximum verworfen 1,93 % (B-B/run04), „Alle Invarianten erfuellt.“

#### 3. Verarbeitung (exakt)
- ns: `int(Decimal(text) * 10**9)`; ETH0 hat 9, Zigbee 6 Nachkommastellen (ns enden auf `000`).
- Rücksprünge werden **vor** der Sortierung über die ganze ungekürzte Datei gezählt (`n_rueckwaertsschritte`).
- Sortierung `list.sort(key=epoch_ns)`: stabil, einziger Schlüssel; Gleichstand behält Dateireihenfolge.
- Beschnitt inklusiv `valid_from <= epoch_ns <= valid_to`; `n_vor_fenster`, `n_nach_fenster` gezählt.
- `t_rel_s = (epoch_ns − valid_from)/1e9` (9 Dezimalen); `iat_s` = Abstand zum vorherigen Paket **derselben Datei**, geräte- und richtungsübergreifend, erstes Paket leer; `pkt_index` 0-basiert.
- `is_retransmission` (nur Zigbee, nach dem Beschnitt): Schlüssel `(wpan_src16, zbee_sec_counter)` je Datei; zweites und jedes weitere Vorkommen `True`, erstes `False`, Frames ohne Counter (ACKs, Data Requests, Beacons) leer. MAC-Ebene (`wpan_seq_no`) wird nicht betrachtet.
- Counter-**Lücken** werden hier nicht bestimmt (erst 3b').

#### 4. Automatisierte Prüfung
- P1 Manifestzeilen = 2 × usable-Runs; **P2** `n_eingelesen` = `packet_count` aus `capture_meta.csv` (einzige Prüfung gegen Rohdaten); P3 `geschrieben + vor + nach = eingelesen` (manifest-intern); P4 ns aufsteigend; P5 `iat_s ≥ 0`; P6 `epoch_ns = int(Decimal(frame_time_epoch)·1e9)` aus der prepared-Datei selbst; P7 im Fenster (gegen run_index); P8 `t_rel_s` ±1e-9; P9 `pkt_index` lückenlos; P10 Summe Zeilen = Σ `n_geschrieben`; P11 max. eth0-`iat_s` ≤ 10,5 s (`ETH_MAX_PAUSE_S`, aus Daten + Marge); P12 `retrans_gesamt > 0`; P13 verworfen je Run < 5 % (`MAX_VERWORFEN_JE_RUN`, aus Daten: Maximum 1,93 %).
- **Der Docstring sagt „gegen die Stufe-1-CSVs“; tatsächlich liest der Helper keine Stufe-1-CSV.** Fehlende Prüfungen: Zeilen prepared = extracted − vor − nach; Σ `is_retransmission == True` je Datei = Manifest `n_retransmissions`; `zbee_nwk_cmd_id` leer (nur der Test prüft es); Zigbee-Pausen (max. Zigbee-`iat_s` 7,50–7,77 s, Ausreißer E-S-B/run02 9,58 s und B-LONG-A 9,88 s, ungeprüft).
- Am 09.10.2026 einmalig per Skript geprüft: alle 90 prepared-Dateien sind in allen Stufe-1-Spalten identisch mit den beschnittenen, sortierten extracted-Dateien vom 28.09.

#### 5. Manuelle Stichprobe
- Zeilenbilanz E-W-B/run01: extracted ETH0 2448 − 8 vor − 2 nach = 2438 = prepared (`wc -l` = 2439 inkl. Kopf); ZIGBEE 988 − 0 − 0 = 988. Prepared ETH0 beginnt bei `frame_number 9`, `t_rel_s 2.233833746`, `iat_s` leer, `pkt_index 0`; max `iat_s` 9.978760321 = Manifest.
- Eine Retransmission: zwei Zeilen gleicher `(wpan_src16, zbee_sec_counter)`, Abstand 2,7–26 ms, gleiche `wpan_seq_no` und Länge.

#### 6. Befunde
- 445 446 eingelesen, 532 beschnitten (0,119 %), 444 914 geschrieben; 20 Rücksprünge in 5 ETH0-Dateien (B-B/run04 1, B-D/run01 1, B-LONG 15, E-M-B/run04 1, E-S-B/run02 2), Zigbee 0.
- 73 Retransmissions (0x0000 57, 0x748c 7, 0x7995 9), alle 2,7–26 ms nach dem Original; 52 Originale: 41 einmal, 1 zweimal, 10 dreimal wiederholt (max 3 = macMaxFrameRetries).
- Datenlage: 0 Frames mit Counter ohne `wpan_src16`, `wpan_src16 == zbee_nwk_src` überall (Single-Hop), nur `zbee_sec_key_id = 0x01`.
- **Zeitstempel der Ausgaben:** prepared/Manifest 26.09.2026, extracted und run_index 28.09.2026. Inhaltlich identisch (geprüft), formal sollte 2b einmal neu laufen (`python run_pipeline.py --ab 2b`), danach `git diff --stat pipeline_output/prepared` ansehen.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Wiederholungen von ACKs/Data Requests (ohne Counter) bleiben unmarkiert (in E-W-B/run01 812 von 988 Frames ohne Counter). Ein Original vor `valid_from` würde die Wiederholung im Fenster als Original erscheinen lassen.
- `iat_s` ist dateiweit, nicht je Gerät; Abstände je Gerät/Verbindung entstehen erst später.
- Installationsunabhängig; setzt 16-Bit-Kurzadressen voraus. Keine GT-Eingaben. 2b reicht `zbee_nwk_cmd_id` ungeprüft durch; wäre Stufe 1 mit Schlüssel gelaufen, fiele es nur im Test auf.

#### 8. Bezug zur Thesis
Abschnitt „Aufbereitete Paketdaten“ (sec:prepared) und Unterabschnitt „Zeitordnung“: ns-Darstellung, stabile Sortierung, Beschnitt, Definition von `iat`, Retransmission-Regel und Plausibilisierung (Abstände, gleiche MAC-Sequenznummer, max 3), Vollständigkeitsbilanz. Nicht in die Thesis: `pkt_index`, Manifestspalten, Toleranzen.

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden (26./28.09.2026), Bilanz nachgerechnet (09.10.2026)
- [ ] 2b neu laufen lassen und Bytegleichheit per `git diff` zeigen (offen)
- [ ] Helper um P14–P17 (prepared vs. extracted, Retrans-Summe, cmd_id leer, Zigbee-Pause) erweitern; Docstring korrigieren (offen)
- [ ] `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_prepared_packets.md`) (Stand 64 Dateien) nicht mehr als Quelle verwenden


## Schritt 3a: build_ground_truth.py
### Inputs
- dataset/*/*/*/labels.csv: 45 Dateien in zwei Formaten.
  - Kurzes Format action,epoch: die 13 Baselines. Sie enthalten nur capture_start/capture_end, B-SESSION zusätzlich app_open/app_close.
  - Langes Format id,run,trial,action,epoch,config: die 32 Ereignisaufnahmen.
- run_index.csv aus 2a, für die Fenstergrenzen.
- Nicht gelesen werden qc.csv, hold_plan.csv, gap_plan.csv und window_trial_qc.csv. Sie dienen nur der Kontrolle während der Aufnahme.
Wie ein Label entsteht (capture_event_final.sh): Das Skript fordert die Handlung an, z. B. „Fenster JETZT vollständig ÖFFNEN und direkt danach ENTER". Beim ENTER schreibt es date +%s.%N. Das Skript läuft auf dem Raspberry Pi, der auch eth0 mitschneidet. Die Labels tragen also die Systemuhr des Pi, dieselbe Uhr wie Ethernet, nicht die Uhr des Sniffers.
### Was der Code macht
- Einlesen: Pro labels.csv werden nur action, epoch und trial gelesen. Condition und Run kommen aus dem Pfad, id/run/config in der Datei werden ignoriert. Ich habe geprüft: Sie passen überall zum Pfad.
- Aussortieren: capture_start und capture_end fallen weg, ebenso Zeilen ohne epoch (es gibt keine).
- Einordnen:
  - window_open, window_close, motion, shock werden zu sensor_event.
  - app_open und app_close werden zu context_marker. Sie markieren einen Störfaktor und werden nie als Klasse behandelt.
  - Alles andere wird zu unknown und führt zu Exit 2.
- Zeit und Fenster: Die Zeit wird exakt in Nanosekunden umgerechnet. Dazu kommen in_valid_window sowie die Abstände zum Fensteranfang und Fensterende.
- Run-Bericht je Run: Anzahlen je Aktion, Ereignisse außerhalb des Fensters, der kleinste Randabstand und has_longpoll_gt.

### Warum der Schritt nötig ist

- Er liefert die Handlungsebene: was die Versuchsperson absichtlich getan hat, mit Durchgangsnummer. Er ist die einzige Quelle, die die Absicht kennt, zum Beispiel ob eine Erschütterung gewollt war. Und er belegt, dass alle Handlungen innerhalb des Fensters liegen.

#### Outputs und wer sie nutzt

| Datei / Spalte | Bedeutung | genutzt von |
| --- | --- | --- |
| `events.csv`: `group, condition, run, trial, action, kind` | eine Zeile je Handlung oder Marker (226) | **3c** (Zuordnung Label ↔ Meldung; nur `sensor_event`, zusätzlich `trial`), `make_thesis_numbers` |
| `events.csv`: `epoch_ns`, `epoch_utc` | Zeitpunkt des ENTER / protokollierten Ereignisses | **3c** (Zeitabstand zwischen Handlung und Meldung) |
| `events.csv`: `in_valid_window`, `margin_start_s`, `margin_end_s` | Lage des Eintrags relativ zum gemeinsamen Gültigkeitsfenster | Prüfung, `make_thesis_numbers` → `\LabelRandabstandMin` |
| `run_gt.csv`: `has_longpoll_gt` | gibt an, ob für den Run eine `longpoll_events*.jsonl` vorhanden ist | **3c:** entscheidet, ob API oder Zigbee als Meldungsquelle verwendet wird; **3d:** relevant für die Regel `no_reference` |
| `run_gt.csv`: `n_sensor_events`, `n_<aktion>`, `n_context_markers` | Anzahl der Sensorereignisse, Aktionen und Kontextmarker je Run | **3d** (`no_reference`), `make_thesis_numbers` |
| `run_gt.csv`: `n_outside_window`, `min_margin_s` | Prüfung, ob Labels außerhalb bzw. nahe am Rand des gültigen Fensters liegen | `make_thesis_numbers`, QC |
| `run_gt.csv`: `has_labels` | zeigt an, ob für den Run Labels vorhanden sind; aktuell überall `True` | aktuell nirgends weiterverwendet; konstante Spalte |




<!-- 
margin_start: wie nah am start vom fenster liegt event 
margin_end:wie nah am ende vom fenster liegt event
Was ginge bei margin 20 s schief (bei Fensterhälfte 35 s)?
Das Ereignisfenster [Anker−5 s, Anker+35 s] würde 15 s über valid_to hinausragen — in einen Bereich, in dem die prepared-Daten (K12-beschnitten) schlicht keine Pakete mehr enthalten. Zwei schlechte Optionen: Fenster verwerfen (Trainingsbeispiel verloren) oder gestutzt berechnen — dann fehlen systematisch die späten Anteile (z. B. der ~30-s-Restore des Erschütterungssensors, der für die Klassentrennung wichtig ist), und die effektive Fensterlänge würde selbst zum Klassensignal. Deshalb überwacht min_margin_s das (K13), und deshalb erzwingt dein Aufnahmeskript den 60-s-Post-Roll — die 37,8 s globales Minimum sind kein Glück, sondern Konstruktion.

Welche Fehler holt man sich mit Label-verankerten Fenstern ins Training?
Drei Schichten: (a) Jitter — Labels streuen um Reaktionszeit (hier +0,25 s, teils Sekunden), die Fenster lägen uneinheitlich relativ zum echten Frame-Burst, zeitaufgelöste Merkmale (Teilfenster-Profile!) verschmieren. (b) Systematik — das Modell lernt Eigenheiten deines Protokollierverhaltens statt Sensorphysik. (c) Am wichtigsten: Train/Deploy-Mismatch — im Live-Betrieb gibt es keine Labels; der Anker muss aus dem Verkehr selbst kommen. Trainiert man auf Label-Ankern, evaluiert man ein anderes System als das, das später läuft. Deine Pipeline hat das sogar quantifiziert: Das anker_validierung-Experiment misst Label- vs. Frame-Anker mit ΔF1 = \AnkerDelta{} (0,009) bei Median-Versatz 0,07 s — Frame-Anker sind der Standard, und die Zahl belegt, dass die Entscheidung wenig kostet und Konsistenz kauft. -->

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Handlungsebene als Tabelle: jede protokollierte Handlung mit exakter ns-Zeit, Durchgang und Lage im Gültigkeitsfenster.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_ground_truth.py`; **Prüfung:** `analysis_pipeline/prepare/helper_ground_truth.py` (I1–I10 Labels, J1–J10 API, Exit 1)
- **Input:** `dataset/*/*/*/labels.csv` (45; 30 im langen, 15 im kurzen Format: 13 Baselines + die Baseline-Formate von B-SESSION/B-LONG), `run_index.csv`
- **Output:** `ground_truth/events.csv` (226 = 222 `sensor_event` + 4 `context_marker`), `ground_truth/run_gt.csv` (`has_longpoll_gt` über Glob `longpoll_events*.jsonl`; **keine** Spalte `has_zigbee_gt`, obwohl `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_zigbee_ground_truth.md`) §7 sie ankündigt)
- **Einzelaufruf:** `python prepare/build_ground_truth.py` → „222 Sensorereignisse und 4 Kontextmarker in 45 Runs“, 0 außerhalb; `python analysis_pipeline/prepare/helper_ground_truth.py`

#### 3. Verarbeitung (exakt)
- Nur `action`, `epoch`, `trial` werden gelesen; `id`, `run`, `config` ignoriert; `run` kommt aus dem Ordnernamen.
- `epoch → ns` über `Decimal`, exakt (Stichprobe `1787584549.309067790` → `1787584549309067790`).
- `capture_start/end` und leere `epoch` übersprungen; vier Sensoraktionen → `sensor_event`; `app_open/close` → `context_marker`; sonst `unknown` + Exit 2 (nach dem Schreiben).
- `margin_start/end` in s (3 Dezimalen), `in_valid_window` = beide ≥ 0; Runs ohne Fenster bekommen leere Felder, keinen Fehler.
- `trial`: reine Durchreichung (1–4 je 45, 5: 42, leer: 4). **Nicht** für die Trainings-/Testaufteilung benutzt; die Falten gehen nach Aufnahme (`models/build_folds.py`).

#### 4. Automatisierte Prüfung
- I1 Rohzeilen aller labels.csv = events + Marker + leere epoch (**gegen Rohdaten**); I7 `epoch_ns` exakt aus labels.csv reproduzierbar (**gegen Rohdaten**); I8 `run_gt` deckt genau die Runs mit labels.csv (**gegen Rohdaten**); I2/I3 Zählsummen; I4 Ereignis-Runs im Run-Index; I5 `margin_start + margin_end = valid_duration_s` (±1 ms); I6 Flag ⇔ Margins; I9 jeder Ereignis-Run hat Fenster; I10 keine Dubletten.
- Kommentar I1 „32 Runs × 2 = 64“ ist veraltet (45 Runs).

#### 5. Manuelle Stichprobe
Label E-W-B/run01, Durchgang 1, `window_open`, `epoch 1787584549.309067790` → `events.csv` `epoch_ns 1787584549309067790`, `margin_start 44.74`, `margin_end 858.409`; mit `run_index` nachgerechnet 44,7402 / 858,4085 s (durchgeführt 09.10.2026).

#### 6. Befunde
- Alle 222 Sensorereignisse im Fenster; kleinster Randabstand 37,82 s (Anfang), 160,815 s (Ende) → `\LabelRandabstandMin` = 37,8.
- Long-Poll vorhanden in 29/45 Runs (inkl. GEN und COMBI), fehlt in 16 (B-A ×2, B-C, B-LONG-A, alle A/C-Ereignisruns).
- Zeitstempel entsteht beim ENTER nach der Handlung (`capture_event_final.sh`, `date +%s.%N`) auf der Pi-Uhr; Versatz zur Meldung bis 8,6 s (Erschütterung), siehe 3c.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Labels ohne Meldung werden in 3a nicht erkannt (erst W15 in 3c als Zählgleichheit).
- Keine Prüfung auf Vollständigkeit je Durchgang (z. B. 5 Durchgänge × 2 Handlungen bei Fenster).
- Nur Referenzpfad. `events.csv` wird von `build_windows.py` nicht gelesen; `trial`, `label_*`, `epoch_ns` stehen in `VERBOTEN_IMMER` (`tests/test_invarianten.py:42`).

#### 8. Bezug zur Thesis
Unterabschnitt „Manuelles Handlungsprotokoll“: zwei Dateiformate, Aktionen (Verweis auf Kapitel-4-Tabelle), Marker nie Klasse, Tastendruck/Pi-Uhr/Nachlauf, alle im Fenster, 37,8 s. **Streichen:** Satz „Durchgangsnummer für Trainings-/Testaufteilung“ (03b Z. 598, falsch).

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden; Stichprobe durchgeführt
- [ ] `run_gt.csv` um `has_zigbee_gt` ergänzen oder die Ankündigung in `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_zigbee_ground_truth.md`) streichen (offen)
- [ ] GT-Dateien sind vom 26.09., `run_index.csv` vom 28.09.: nach `--ab 2b` erneut I5/J6 prüfen (offen)



## Schritt 3b: build_api_ground_truth.py
### Inputs
- dataset/*/*/*/longpoll_events*.jsonl: 29 Dateien, zusammen 6 863 Zeilen. Das sind die 20 Ereignisaufnahmen der Konfigurationen B und D (einschließlich E-COMBI und GEN) sowie die 9 Baselines B-B, B-D, B-LONG und B-SESSION.
- run_index.csv aus 2a, für die Fenstergrenzen.

Wie die Datei entsteht: Das Aufnahmeskript startet auf dem Pi start_longpoll.sh. Das Skript fragt per curl die Zentrale (192.168.4.25:8444) mit RE/subscribe und anschließendem Long-Poll ab. Jede Antwort wird als Zeile gespeichert, mit received_epoch = time.time() auf dem Pi. Die meisten Zeilen haben ein leeres result: Der Long-Poll ist nach etwa 30 s abgelaufen, ohne dass etwas passiert ist. Nur 282 Zeilen enthalten Meldungen.

### Was der Code macht
- Zerlegen: Jede Zeile wird zerlegt, jedes Objekt in result ergibt eine Meldung. Leere Antworten fallen weg.
- Einordnen nach dem Dienstnamen (id):
  - ShutterContact, VibrationSensor, LatestMotion werden zu sensor_report.
  - SoftwareUpdate und BatteryLevel werden zu system_message.
  - Alles andere wird zu unknown. Diese Meldungen werden gezählt, nicht verworfen.
- Zustand: OPEN/CLOSED, VIBRATION_DETECTED/NO_VIBRATION oder MOTION. Bei LatestMotion kommt die Gerätezeit der Zentrale dazu (device_event_utc).
- Fensterprüfung: Umrechnung in Nanosekunden, Prüfung gegen das Fenster, Bericht je Run.

### Warum der Schritt nötig ist

Er liefert die Meldungsebene: was das System tatsächlich gemeldet hat. Diese Ebene ist vollständig, einschließlich Nebenwirkungen und Rückstellungen, kennt aber die Absicht nicht. Traffic-basierte Erkennung muss sich an diesen Meldungen messen lassen, denn nur sie erzeugen Verkehr.

#### Outputs und wer sie nutzt

| Datei / Spalte | Bedeutung | genutzt von |
| --- | --- | --- |
| `api_events.csv`: `service`, `kind`, `state_value` | eine Zeile je API-Meldung (283) | **3c** (nur `sensor_report`; dort Zuordnung zum Label, Episoden und Herkunft) |
| `api_events.csv`: `received_epoch_ns`, `received_epoch_utc` | Zeitpunkt, zu dem die Meldung beim lokalen Client eingegangen ist | **3c** (Referenzzeit der Meldung) → **3d** (Sperrintervalle) |
| `api_events.csv`: `device_event_utc` | Gerätezeit der Meldung; nur bei `LatestMotion` vorhanden | **3c** (Berechnung/Prüfung der Verzögerung) |
| `api_events.csv`: `device_id` | Gerätekennung der Meldung | Information / Zuordnung |
| `api_events.csv`: `in_valid_window`, `margin_start_s`, `margin_end_s` | Lage der Meldung relativ zum gemeinsamen Gültigkeitsfenster | Prüfung / QC |
| `api_run_gt.csv` | aggregierte Anzahlen je Run und Dienst sowie erste und letzte Meldung | Prüfung / QC, `make_thesis_numbers` |


Typ	Labels	API-Meldungen des Dienstes	Verhältnis
Motion	30 motion	30 LatestMotion	1:1 ✓ genau deine Erwartung
Window	70 open/close	70 ShutterContact	1:1 ✓ — plus 96 VibrationSensor obendrauf
Shock	30 shock	60 VibrationSensor	1:2 ✗
Schritt 1: Nicht jeder Kontaktwechsel löst eine Erschütterung aus.
Von den 70 open/close in den Fenster-Runs:

48 haben eine neue Erschütterungs-Episode ausgelöst
17 fielen in eine noch laufende Episode („maskiert" — die ~30 s seit dem letzten Trigger waren noch nicht um, der Sensor meldet dann nichts Neues)
5 haben gar nichts ausgelöst (Sensor hat schlicht nicht angeschlagen)

48 + 17 + 5 = 70 ✓

Schritt 2: Jede Episode erzeugt zwei Meldungen.
Der VibrationSensor meldet immer paarweise: einmal VIBRATION_DETECTED (Start) und ~30 s später einmal NO_VIBRATION (die automatische Rückstellung).

Schritt 3: Rechnung.
48 Episoden × 2 Meldungen = 96.

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Meldungsebene aus der lokalen Schnittstelle: welche Zustandsmeldungen die Zentrale wann an den Client zugestellt hat.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_api_ground_truth.py`; **Prüfungen:** `helper_ground_truth.py` J1–J10, `helper_compare_api_with_labels.py` V1–V4
- **Input:** `dataset/*/*/*/longpoll_events*.jsonl` (29 Runs; der Glob trifft auch `longpoll_events_baseline.jsonl`, der Name kommt auch in Ereignisruns vor), `run_index.csv`
- **Output:** `api_events.csv` (283: 276 `sensor_report`, 4 `system_message`, 3 `unknown`), `api_run_gt.csv`
- **Einzelaufruf:** `python prepare/build_api_ground_truth.py` → Zählungen je Dienst, Liste unbekannter Kennungen; dann beide Helper

#### 3. Verarbeitung (exakt)
- Je JSONL-Zeile `received_epoch` (Pi-Uhr, `time.time()` beim Empfang), dann alle `response[*].result[*]`: `id` → `service`, `deviceId` → `device_id`, `state.value` → `state_value`; `LatestMotion` aus `state.latestMotionDetected` → `MOTION` + `device_event_utc` (Gerätezeit der Zentrale); andere Zustände als JSON-String (SoftwareUpdate-Zeilen enthalten Firmwareversionen).
- Dienstklassen: Sensor `ShutterContact`, `VibrationSensor`, `LatestMotion`; System `SoftwareUpdate`, `BatteryLevel`; sonst `unknown` (3 UUID-Kennungen: B-LONG ×2, B-SESSION ×1).
- `received_epoch_ns = int(Decimal(str(received)) * 1e9)`; Quelle hat 6–7 Dezimalen.
- **Keine Deduplikation** im Builder; J8 fängt nur identische (Run, Dienst, Zustand, Empfangszeit).
- Unbekannte Dienste führen nicht zu Abbruch oder Fehlercode.

#### 4. Automatisierte Prüfung
- J1 Zeilen = `result`-Objekte in den JSONL (**gegen Rohdaten**); J2 `api_run_gt` = Runs mit JSONL (**gegen Rohdaten**); J3–J5 Zählsummen; J6 Margins = Fensterdauer; J7 Flag ⇔ Margins; J8 keine identischen Doppelmeldungen; J9/J10 ShutterContact bzw. VibrationSensor alternieren.
- V1 kein Run mit API-Meldungen ohne labels.csv; V2 Anzahlen (LatestMotion = motion, ShutterContact = open + close, VibrationSensor gerade); V3 jede Handlung außer shock hat API-Meldung des richtigen Dienstes innerhalb 15 s; V4 Zustand passt. shock wird bewusst nicht zeitlich gematcht.
- **Fehlt:** Prüfung `deviceId`-Suffix (`hdm:ZigBee:18fc2600000e1c50`) = EUI-64 aus `build_zigbee_ground_truth.DEVICES`.

#### 5. Manuelle Stichprobe
`dataset/events/E-W-B/run01/longpoll_events.jsonl`, erste nicht leere Zeile: `received_epoch 1787584550.861063`, `id ShutterContact`, `state.value OPEN`, `deviceId hdm:ZigBee:18fc2600000e1c50` → `api_events.csv` `received_epoch_ns 1787584550861063000`, Dienst/Zustand/Gerät identisch (durchgeführt 09.10.2026).

#### 6. Befunde
- 283 Meldungen in 29 Runs; alle im Fenster; Sensormeldungen nur in Ereignisaufnahmen, 0 in Baselines mit Client.
- Systemmeldungen: SoftwareUpdate ×3 in B-LONG (+7,77 h), BatteryLevel ×1 in E-M-D/run02; unbekannt: 2 bei der Firmwareaktualisierung, 1 in B-SESSION 5,3 s nach `app_open` (in run02 nicht; nicht entscheidbar).
- Zustellnachlauf LatestMotion (`received − device_event_utc`, n = 34): 0,116 / 0,151 / 0,626 s. **Achtung, drei verschiedene Verzögerungen in den Notizen:** gegen Gerätezeit 0,151 s; gegen Zigbee-Frame 0,001/0,080/0,637 s; Abnahme Frame → Zustellung über alle Dienste Median 0,107 s (3b'). In der Thesis jeweils sagen, welche Differenz gemeint ist.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Zeitbasis = Zustellung beim Client, nicht Ereignis; Nachlauf wie oben.
- Nicht rückwirkungsfrei: der Client erzeugt selbst Verkehr auf Port 8444 (Begründung des Faktors steht in Kapitel 4.1; hier nur als Grenze nennen).
- Bosch-API-Vokabular ist herstellerspezifisch; nur Referenzpfad. `api_events` wird von `build_windows.py` nur zum Sperren/Prüfen gelesen, nie als Merkmal.
- Mehrfachzustellung derselben Meldung würde zwei Zeilen erzeugen (J8 greift nur bei gleicher Zeit).

#### 8. Bezug zur Thesis
Unterabschnitt „Sensormeldungen der lokalen API“: Long-Poll, Dienste/Zustände, Empfangszeit auf Pi-Uhr, Systemmeldungen und unbekannte, 283/276/4/3, Nachlauf 0,116–0,626 s (gegen Gerätezeit), 16 Runs ohne Client → Funkquelle. Rückwirkung nur als Verweis auf Kapitel 4.

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden; Stichprobe durchgeführt
- [ ] J11 `deviceId` ↔ EUI ergänzen (offen)
- [ ] Docstring Z. 15 „26 von 32 Runs“ und `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_api_ground_truth.md`) (241/26, 68 Kontaktwechsel) veraltet


## Schritt 3b': build_zigbee_ground_truth.py
### Inputs
- Die 45 *_ZIGBEE.pcap direkt, nicht die CSVs aus Schritt 1.
- tshark mit Profil zigbee_gt, in dem der Netzwerkschlüssel hinterlegt ist. Ein anderes Profil lässt sich über ZIGBEE_GT_PROFILE wählen.
run_index.csv aus 2a.
### Was der Code macht
- Lesen (read_frames): tshark gibt nur Frames aus, die einen Security-Header haben und nicht vom Koordinator kommen (zbee.sec.counter && wpan.src16 != 0x0000). Dabei wird eine feste Feldliste gelesen:
- Zeit, Kurzadresse, EUI-64 und Security-Counter;
- aus dem entschlüsselten Teil: APS-Typ, Cluster, ZCL-Typ und IAS-Zone-Status.

- Es gibt keine Nutzdaten und keinen Schlüssel in der Ausgabe. Die Frames werden nach (Zeit, Frame-Nummer) sortiert.

- Auswerten je Gerät (analyse_run):
  - Gerät: über die EUI-64. Das sind zwei bekannte Geräte, ein unbekanntes Gerät führt zu Exit 2.
  - Wiederholung: (EUI, Counter) schon gesehen → überspringen.
  - Counter-Lücke: Der Counter springt um mehr als 1. Das wird als luecke, sprung (> 100) oder rueckwaerts protokolliert. Die nächste Meldung dieses Geräts bekommt zeit_unsicher=True.
  - Meldung: Nur APS-Datenframes im Cluster 0x0500 mit Zone-Status zählen. Verglichen wird mit dem vorherigen Status des Geräts. Jeder Wechsel eines Bits ergibt eine Meldung:
  - 
| Gerät                         | Bit | Dienst          | Zustand bei `1` / bei `0`                                    |
| ----------------------------- | --- | --------------- | ------------------------------------------------------------- |
| Fenster-/Erschütterungssensor | 0   | `ShutterContact`  | `OPEN` / `CLOSED`                                             |
| Fenster-/Erschütterungssensor | 1   | `VibrationSensor` | `VIBRATION_DETECTED` / `NO_VIBRATION`                         |
| Bewegungsmelder               | 0   | `LatestMotion`    | `MOTION` / Rückstellung wird von der Zentrale nicht gemeldet |
- Startannahme: Vor dem ersten Statusframe gilt der Ruhezustand. Meldungen, die auf dieser Annahme beruhen, bekommen startannahme=True.
- Schutz: Gibt es gesicherte Frames, aber keinen einzigen entschlüsselten, bricht der Schritt ab. Ein fehlender Schlüssel darf nicht aussehen wie „keine Ereignisse".
- Schreiben: Fensterprüfung, dann drei Dateien.
### Warum der Schritt nötig ist

In den 16 Runs ohne API-Client, also A und C, gab es vorher keine Meldungsreferenz. Die 12 A/C-Ereignisaufnahmen mussten deshalb komplett für Negativbeispiele gesperrt werden, und die durch Fensterbewegung ausgelösten Erschütterungen dort waren unbekannt. Die Meldungen stehen aber auch im Funkverkehr selbst. Sie sind nur mit dem Schlüssel des eigenen Netzes lesbar, und der Schlüssel wird ausschließlich hier verwendet.

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Dieselbe Meldungsebene für die 16 Runs ohne Long-Poll, abgeleitet aus dem entschlüsselten IAS-Zone-Status; einziger Schlüsselzugriff der Pipeline.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_zigbee_ground_truth.py`; **Prüfung:** `helper_zigbee_ground_truth.py` Z1–Z7
- **Input:** alle 45 `*_ZIGBEE.pcap` direkt (nicht die CSVs), tshark mit Profil aus `ZIGBEE_GT_PROFILE` (Default `zigbee_gt`), `run_index.csv`
- **Output:** `zigbee_events.csv` (430), `zigbee_counter_gaps.csv` (12), `zigbee_run_gt.csv` (45)
- **Einzelaufruf:** `python prepare/build_zigbee_ground_truth.py` → je Run „gesichert / entschl. / Meldungen / Luecken“, Summen; `python analysis_pipeline/prepare/helper_zigbee_ground_truth.py`

#### 3. Verarbeitung (exakt)
- tshark-Filter `zbee.sec.counter && wpan.src16 != 0x0000`, Felder `frame.number, frame.time_epoch, wpan.src16, zbee.sec.src64, zbee.sec.counter, zbee_aps.type, zbee_aps.cluster, zbee_zcl.type, zbee_zcl_ias.zone.status`; keine Nutzdaten, kein Schlüssel in der Ausgabe.
- Gerät über **EUI-64** (`DEVICES`: `18:fc:26:…:1c:50` contact_vibration, `00:0d:6f:…:cb:e4` motion); Kurzadresse nur als Rückfall. Unbekanntes Gerät → Exit 2.
- Meldung = Bitwechsel gegenüber dem vorherigen Statusframe desselben Geräts, nur APS-Typ 0x00, Cluster 0x0500, nicht leerer Zonenstatus. Bits: Fenster Bit 0 (OPEN/CLOSED), Bit 1 (VIBRATION_DETECTED/NO_VIBRATION); Bewegung Bit 0 nur 0→1 = MOTION (1→0 gezählt als `n_motion_rueckstellung`, keine Meldung). Bits 4/5 ignoriert. Beobachtete Statuswerte 0x0030, 0x0032, 0x0031, 0x0021, 0x0033.
- Start = Ruhezustand 0; Wechsel am ersten Frame → `startannahme = True` (abweichend vom Plan in `notes_zigbee` §6).
- Dedup `(EUI, counter)` (16 Retransmissions). Lücke `counter > prev + 1` (`luecke`; `sprung` bei > `COUNTER_JUMP` = 100; `rueckwaerts`); danach `zeit_unsicher = True` bis zum nächsten Statusframe (auch ohne Wechsel).
- Abbruch, wenn gesicherte Frames vorhanden, aber keiner entschlüsselt („Schlüssel fehlt“); teilweise Entschlüsselung bricht nicht ab (Z2 fängt sie).

#### 4. Automatisierte Prüfung
- Z1 jeder usable Run hat Zigbee-GT; Z2 `n_aps_entschluesselt == n_frames_gesichert` (2652/2652); Z3 keine fremden Geräte, keine Sprünge; Z4 keine Meldung in Baselines; Abnahme Z5–Z7 in Runs mit Long-Poll: Toleranz −0,1 … 1,5 s, gierige 1:1-Zuordnung je (Run, Dienst, Zustand); Z5 API ohne Frame nur bei Counter-Lücke innerhalb 65 s; Z6 abgeleitet ohne API nur bei `zeit_unsicher`; Z7 keine Startannahme ohne API.
- Tests: `test_zigbee_gt_vollstaendig_entschluesselt`, `test_zigbee_gt_ohne_nutzdaten` (erlaubte Spaltenmenge), `test_baselines_ereignisfrei`.
- **Referenzruns der Abnahme = `has_longpoll_gt` und nicht in `HOLDOUT = {E-W-B-GEN}`; E-COMBI ist enthalten (28 Runs).** Ohne COMBI: 27 Runs, 234/232/231, kein offener Fall in COMBI. Docstring-Zählung „Z4 = Abnahme“ ist falsch (Z4 = Baselines, Abnahme = Z5–Z7).

#### 5. Manuelle Stichprobe
```bash
tshark -r dataset/events/E-W-B/run01/E-W-B_run01_ZIGBEE.pcap -C zigbee_gt -Y "zbee.sec.counter && wpan.src16 != 0x0000" -T fields -e frame.number -e wpan.src16 -e zbee.sec.counter -e zbee_zcl_ias.zone.status
```
Erwartet (durchgeführt 09.10.2026): 29 Frames = `n_frames_gesichert`; #26 counter 46331 status 0x0031 (OPEN), #36 46332 0x0033 (VIBRATION_DETECTED), #63 46333 0x0032 (CLOSED), #105 46334 0x0030 (NO_VIBRATION) = erste vier Zeilen von `zigbee_events.csv`. Mit `-C angreifer` sind die APS-Felder leer. Nie den Schlüssel ausgeben lassen (nur die obige Feldliste verwenden).

#### 6. Befunde
- 430 Meldungen in 45 Runs, alle `change_notification`; 422 Statusframes ohne Wechsel (Supervision, 171 in B-LONG); 32 Startannahmen (19 in Referenzruns); 12 Lücken à 1 Frame (9 Bewegungsmelder, 3 Fensterknoten); 5 `zeit_unsicher` (E-M-D/run01 MOTION, E-W-B/run03 OPEN, E-W-B/run04 CLOSED + VIBRATION_DETECTED, 1 in E-COMBI).
- Abnahme (28 Runs): 254 API / 252 abgeleitet / 251 zugeordnet; Verzug Frame → Zustellung −0,020 / 0,107 / 1,314 s. Offene Fälle: E-W-B/run04 CLOSED (Lücke, +2,4 s), E-W-D/run01 Erschütterung + Rückstellung in der Lücke.
- Baselines: 0 Meldungen (auch B-A, B-C, B-LONG-A ohne Client). A/C-Ereignisruns: jede Handlung hat eine Meldung; zusätzlich 28 nicht protokollierte Erschütterungen durch Fensterbewegung.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Quelle ist unabhängig vom Long-Poll, nicht vom Zigbee-Kanal: ein nicht empfangener Frame fehlt Referenz und Erkennung gleichermaßen (A/C-Leistung auf Zigbee kann leicht zu günstig ausfallen).
- Puls in einer Lücke bleibt unsichtbar (E-W-D/run01); teilweiser Schlüsselverlust nur über Z2 erkennbar; `deviceId` ↔ EUI nicht geprüft.
- EUI-64 und Bitbelegung sind installations- und gerätespezifisch (Bosch-Firmware); nur Referenzpfad. `zigbee_events.csv` enthält Dienst, Zustand, Zonenstatus-Hex, Counter, Zeit; Spaltenmenge durch Test fixiert.

#### 8. Bezug zur Thesis
Unterabschnitt „Meldungen aus dem entschlüsselten Funkverkehr“ (sec:zigbee_gt): Profiltrennung, Bitbelegung (Tabelle), Ableitung, Startannahme, Dedup, Lücken/`zeit_unsicher`, Abnahme **ohne COMBI** (27 Runs, 234/232/231) oder mit Offenlegung, Verzug, Grenzen. **Anpassen:** 03b Z. 785 „Generalisierungsaufnahme bleibt ausgenommen“.

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden; tshark-Stichprobe durchgeführt
- [ ] `HOLDOUT` im Helper um E-COMBI ergänzen, Zahlen neu ausgeben, Vermerk in `docs/holdout_protokoll.md` (offen, Codeänderung)
- [ ] `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_zigbee_ground_truth.md`) §5/§6/§7 (Schlüsselort, Startannahme, `has_zigbee_gt`) nachziehen


## schritt 3c build_eval_reference.py


### Inputs
- events.csv aus 3a: die 222 Sensorereignisse.
- run_gt.csv aus 3a: has_longpoll_gt.
- api_events.csv aus 3b: nur Sensormeldungen.
- zigbee_events.csv aus 3b'.
### Was der Code macht
- Meldungsquelle je Run (load_reports):
  - Runs mit has_longpoll_gt: API-Meldungen. Zeitpunkt ist die Zustellung, von der Pi-Uhr.
  - Alle anderen Runs: Zigbee-Meldungen. Zeitpunkt ist der Funkframe, von der Sniffer-Uhr.
  - Die Zigbee-Zeilen werden auf dieselben Spalten gebracht, damit der restliche Code für beide Quellen identisch ist.
  - Kommen in einem Run Meldungen aus zwei Quellen vor, bricht der Schritt ab.
- Zuordnung Label ↔ Meldung (match_labels):
  - Mögliche Paare sind nur solche, bei denen Dienst und Zustand zur Handlung passen (Tabelle tab:meldung_handlung) und die höchstens 15 s auseinander liegen, in beide Richtungen.
  - Vergeben wird gierig, das engste Paar zuerst. Jede Meldung und jede Handlung wird höchstens einmal verwendet.
- Episoden und Herkunft (classify_episodes):
  - Kontakt- und Bewegungsmeldungen sind jeweils eine eigene Episode (single).
  - VIBRATION_DETECTED beginnt eine Episode (onset). Gab es höchstens 5 s vorher einen Kontaktwechsel, ist die Klasse shock_from_open bzw. shock_from_close, sonst shock_standalone.
  - NO_VIBRATION schließt die offene Episode (restore) und übernimmt deren Klasse.
- Ausgabe: eine Zeile je Meldung, mit der Handlung als zusätzlicher Spalte, falls zugeordnet.
### Warum der Schritt nötig ist

Das Protokoll kennt die Absicht, aber nicht alle Ereignisse. Die Meldungen sind vollständig, kennen aber die Ursache nicht. Die Bewertung braucht beides: was im Verkehr steht und was davon gewollt war.

#### Output `eval_events.csv` (432 Zeilen) und wer ihn nutzt

| Spalten | Bedeutung | genutzt von |
| --- | --- | --- |
| `event_id`, `service`, `state`, `report_level` | beschreibt die jeweilige Meldung auf Meldungsebene (`contact`, `vibration`, `motion`) | **3d:** Grundlage für ein Sperrintervall je Meldung |
| `event_epoch_ns`, `time_source`, `reference_source` | Zeitpunkt der Meldung sowie verwendete Zeit- und Referenzquelle (`api` / `zigbee`) | **3d**; Tests auf genau eine Referenzquelle je Run |
| `episode_id`, `event_role`, `event_class` | Zuordnung zu einer Episode, Rolle innerhalb der Episode (`single`, `onset`, `restore`) und Ereignisklasse | **3d:** `source_event_class`; künftig Klasseninformation für die nachfolgenden Stufen |
| `prev_contact_state`, `prev_contact_delta_s` | vorheriger Kontaktzustand und zeitlicher Abstand; dient zur Herleitung der Ereignisherkunft | `make_thesis_numbers` → `\KopplungAbstand…` |
| `label_action`, `label_trial`, `label_epoch_ns`, `match_delta_s`, `origin` | Zuordnung zur Handlungsebene: Aktion, Trial, Zeitpunkt, Zuordnungsabstand und Herkunft | `make_thesis_numbers` → u. a. `\NMitLabel`; `label_trial` künftig relevant für Run-/Trial-bezogene Auswertungen |
| `device_event_utc`, `in_valid_window` | Gerätezeit, soweit verfügbar (nur API), sowie Lage innerhalb des gemeinsamen Gültigkeitsfensters | Information / QC |


### Prüfungen
helper_eval_reference.py (läuft mit --pruefen) und der Test eine_quelle_je_run: OK.
Heute zusätzlich nachgerechnet:
Abstand Meldung − Label je Handlung:
Handlung	kleinster	Median	größter Wert
Bewegung	−2,97 s	−0,41 s	+7,46 s
Erschütterung	−0,20 s	+2,55 s	+8,64 s
Fenster öffnen	−2,65 s	+0,12 s	+3,26 s
Fenster schließen	−0,88 s	−0,07 s	+2,51 s

Das Maximum von 8,64 s liegt unter der Toleranz von 15 s. Der kleinste Abstand zweier Durchgänge ist 60,9 s (aus 3a) und liegt weit darüber.

Alle 130 Episoden sind vollständig, es gibt keine Rückstellung ohne Episode.
Die 50 eigenständigen Erschütterungen liegen alle in E-S-Runs, die überhaupt keine Kontaktmeldung haben. Die 80 gekoppelten haben einen Abstand von 1,25 bis 3,25 s. Die Schwelle von 5 s liegt also in einer echten Lücke.
Was damit belegt ist
432 Zeilen: 276 aus der API (20 Runs) und 156 aus Zigbee (12 Runs). Jede der 222 Handlungen ist einer Meldung zugeordnet. Nicht zugeordnet sind 210 Meldungen: 130 Rückstellungen und 80 Erschütterungen, die durch Fensterbewegungen ausgelöst wurden.
Herkunft: 50 eigenständig, 53 durch Öffnen, 27 durch Schließen. Alle 50 eigenständigen sind gelabelt, keine der 80 gekoppelten.
Neu, der Maskierungseffekt: 118 Kontaktwechsel verteilen sich so:
Wirkung	Anzahl	welche Kontaktwechsel
lösen eine Erschütterung aus	80	53 × OPEN, 27 × CLOSED
fallen in eine noch laufende Erschütterung	32	alle CLOSED
ohne Erschütterung	6	alle OPEN

Die 32 Schließvorgänge erzeugen keine eigene Erschütterungsmeldung, sondern verlängern die laufende Episode. Deshalb dauern 32 der 53 „durch Öffnen"-Episoden 37 bis 60 s statt rund 30 s. Eigenständige Episoden dauern 28,9 bis 33,5 s, „durch Schließen" 29,2 bis 30,1 s.

Konsequenz für die Klassifikation: Wird das Fenster innerhalb von etwa 30 s nach dem Öffnen geschlossen, entsteht keine shock_from_close-Episode. Die Makros \NKopplung… (80/32/6) rechnen bereits über alle 118 Kontaktwechsel beider Quellen. Die offene Frage im Kommentar Z. 950 ist damit erledigt.

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Je Sensormeldung eine Zeile mit zugeordneter Handlung, Episode, Klasse und Herkunft; Grundlage ist die Meldung, weil bewertet wird, was im Verkehr sichtbar ist.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_eval_reference.py`; **Prüfung:** `helper_eval_reference.py` W1–W18 (liest zusätzlich `extracted/zigbee/…` für W16/W17)
- **Input:** `events.csv` (nur `sensor_event`), `api_events.csv` (nur `sensor_report`), `zigbee_events.csv` (nur Runs ohne Long-Poll), `run_gt.csv`
- **Output:** `eval_events.csv`, 23 Spalten, 432 Zeilen (390 ohne GEN/COMBI)
- **Einzelaufruf:** `python prepare/build_eval_reference.py` → Zeilenzahl, Kreuztabellen Klasse × Rolle × gelabelt; `python analysis_pipeline/prepare/helper_eval_reference.py` → W1–W18, Funkkanal-Tabelle je Run

#### 3. Verarbeitung (exakt)
- Quelle je Run: `api`, wenn `run_gt.has_longpoll_gt`, sonst `zigbee` (nicht nach Vorhandensein von API-Zeilen); Mischung → `SystemExit`. Zigbee-Zeilen werden auf API-Spalten abgebildet (`received_epoch_ns := frame_epoch_ns`).
- Zuordnung `ACTION_OF_REPORT`: (ShutterContact, OPEN) → window_open; (ShutterContact, CLOSED) → window_close; (LatestMotion, MOTION) → motion; (VibrationSensor, VIBRATION_DETECTED) → shock; NO_VIBRATION ohne Handlung.
- Paarung: `MATCH_TOLERANCE_S = 15.0`, beidseitig; alle zulässigen Paare nach |Δ| sortiert, global gierig, jede Seite höchstens einmal; Gleichstand nach Sortierreihenfolge (kein Tie-Break-Kommentar).
- Episoden: Kontakt/Bewegung je `single`; VIBRATION_DETECTED `onset`, NO_VIBRATION `restore` (erbt `episode_id`, `event_class`); Restore ohne offene Episode bleibt ohne Episode/Klasse.
- Herkunft: letzter ShutterContact-Wechsel ≤ `COUPLING_WINDOW_S = 5.0` s zurück → `shock_from_open`/`shock_from_close` (nach Zustand des Kontakts), sonst `shock_standalone`; nur rückwärts.
- Flags: `in_valid_window` 1:1 aus der Quelle (nicht gefiltert, alle True); `zeit_unsicher` wird **nicht** übernommen (erst `analyze_events.a_ankertabelle` als `anchor_status`). System-/unbekannte Meldungen und Kontextmarker spielen in 3c keine Rolle.
- Zeitbasis: API-Zustellung (B/D) bzw. Funkframe (A/C), je Run konsistent; absolut ~0,1 s Unterschied.

#### 4. Automatisierte Prüfung
- W1/W2/W18 gegen Quellen (Zeilenzahl, Multiset Dienst/Zustand, eine Quelle je Run); W3 Klasse gültig; W4–W8 Episodenstruktur (Dauer 28–61 s, Abwechslung); W9 Herkunft rückwärts nachgerechnet (**importiert dieselbe Konstante**, prüft nur die Implementierung); W10–W15 Labels ↔ Klassen (jede standalone gelabelt, keine induzierte gelabelt, Zählgleichheit); W16 jede Meldung ohne 52-B-Frame hat Counter-Lücke (gegen extracted-Zigbee); W17 Bewegungsmelder 2 Frames je Meldung (±1).
- Tests: `test_eval_reference_eine_quelle_je_run`, `test_kein_run_mit_ereignissen_ohne_referenz`.
- **Fehlt:** Ausgabe der `match_delta_s`-Spanne je Handlung (Thesis-Zahlen); Prüfung einzelner Labels ohne Meldung (nur Zählgleichheit).

#### 5. Manuelle Stichprobe
- E-W-B/run01 Label `window_open` 1787584549309067790 → `E-W-B_run01_0001` ShutterContact/OPEN, `event_epoch_ns 1787584550861063000`, `match_delta_s 1.552` (nachgerechnet 1,552 s); Folgezeile `E-W-B_run01_0002` VibrationSensor `onset`, `shock_from_open`, `prev_contact_delta_s 1.251`, `origin unlabeled`.
- Zigbee-Quelle: E-S-A/run01 `shock` Durchgang 1 → `E-S-A_run01_0001` `shock_standalone`, `reference_source zigbee`, `match_delta_s 1.966`; Rückstellung `_0002` `restore`, Episodendauer 30,016 s.

#### 6. Befunde (Entwicklungssatz, ohne GEN/COMBI)
- 390 Zeilen: 18 Runs `api`, 12 Runs `zigbee`; 200 Labels, 200 `origin = labeled`; 0 Rückstellungen ohne Episode; alle `in_valid_window = True`.
- `match_delta_s` −2,94 … +8,64 s; Maxima |Δ| motion 7,46, shock 8,64, window_close 2,51, window_open 3,26 s. Kleinster Abstand gleicher Handlungen je Run 60,9 s.
- Herkunft: 50 standalone (alle gelabelt), 70 induziert (Kopplung 1,251–3,142 s); über alle 45 Runs 130/80 (1,25–3,25 s). Lücke zwischen Kopplung und „kein Kontakt“ ist real; 5 s liegt darin.
- Episodendauer standalone 28,9–33,5 s; verlängert bis 60,1 s bei Schließen innerhalb der laufenden Episode (32 Fälle über alle Runs).

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Labels ohne Meldung erscheinen nicht in der Datei; Herkunft nur rückwärts (Erschütterung vor dem Kontakt bliebe standalone); 15 s und 5 s sind aus den Daten mit Marge gesetzt (15 ≈ 1,7 × Maximum, unbegründeter Faktor).
- Dienstnamen herstellerspezifisch, 5 s gerätespezifisch (30-s-Timer). Nur Referenzpfad.
- `reference_source` korreliert mit der Konfiguration und ist in `VERBOTEN_IMMER`; `event_class/episode/origin` werden nur als Label benutzt. Die Fensterverankerung an Zigbee-Frames (Problem A) ist gewollte Referenznutzung und in Kapitel 7 zu benennen.
- `LABEL_TOLERANZ_S = 15` und `LABEL_ZU_ZIGBEE` in `problem_b/eval_a3.py` sind Kopien, kein Import (Doppelpflege).

#### 8. Bezug zur Thesis
Unterabschnitt „Zusammenführung zur Bewertungsreferenz“ (sec:eval_reference): Meldung als Grundlage, eine Quelle je Run, Zuordnungstabelle, 15 s/5 s mit Begründung, Episoden, Herkunft, Ergebniszahlen, Grenzen. **Anpassen:** Zahlen auf Entwicklungssatz (390/200/50/70) oder ausdrücklich „alle 45 Aufnahmen“; `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_eval_reference.md`) ist komplett auf dem Stand 32 Runs (234 Zeilen) und keine Quelle; K28 (`zigbee_frame_missing`) existiert nicht.

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden; zwei Stichproben nachgerechnet
- [ ] Helper um Ausgabe der Δ-Spanne je Handlung erweitern (offen)
- [ ] Docstring-Zahlen (46 ungelabelt, 34 LatestMotion, 130/80) auf Umfang kennzeichnen


## Stufe 3d: build_busy_intervals.py
### Inputs
- run_index.csv aus 2a: die Fenster.
- eval_events.csv aus 3c: alle 432 Meldungen.
- zigbee_counter_gaps.csv aus 3b': die 12 Lücken.
- run_gt.csv und zigbee_run_gt.csv: ob ein Run eine Referenz hat.
### Was der Code macht
Je Run werden Sperrintervalle angelegt und jeweils auf das Gültigkeitsfenster beschnitten:

- sensor_report: um jede Meldung der Bewertungsreferenz, von 60 s davor bis 150 s danach.
- sniffer_loss: um jede Counter-Lücke eines Sensorknotens, über die volle Spanne der Lücke plus denselben Rand (60 s davor, 150 s danach).
- no_reference: der ganze Run, wenn er gelabelte Ereignisse hat, aber weder Long-Poll- noch Funkreferenz. Das trifft derzeit auf keinen Run zu.

Die Intervalle werden einzeln geschrieben und nicht vereinigt.

### Warum der Schritt nötig ist

Negativbeispiele werden als zufällige Fenster gezogen. Fällt eines auf Ereignisverkehr, lernt das Modell Ereignisse als Normalzustand, und die gemessene Fehlalarmrate stimmt nicht. Die Datei legt fest, wo nicht gezogen werden darf.
#### Output `busy_intervals.csv` (444 Zeilen)

| Spalten | Bedeutung | genutzt von |
| --- | --- | --- |
| `condition`, `run`, `interval_id` | Zuordnung des Sperrintervalls zu Run und eindeutige Intervall-ID | – |
| `from_ns`, `to_ns`, `from_utc`, `to_utc`, `duration_s` | gesperrter Zeitbereich; auf das gemeinsame Gültigkeitsfenster des Runs beschnitten | **künftige Stufe 3:** Ziehung von Negativfenstern; `helper_busy_intervals` zur Bestimmung freier Zeit; `make_thesis_numbers` |
| `reason` | Grund der Sperre: `sensor_report`, `sniffer_loss` oder `no_reference` | `make_thesis_numbers` → z. B. `\NSperrenSnifferLoss` |
| `source_event_id`, `source_event_class` | verweist auf die zugrunde liegende Meldung bzw. den Ursprung der Sperre | Nachvollziehbarkeit / QC |

### Prüfungen
- helper_busy_intervals.py B1–B9 (läuft mit --pruefen), alles OK:
  - Jedes Intervall hat eine positive Dauer und liegt im Fenster.
  - Es gibt genau ein Intervall je Meldung.
  - Kein Label, keine Meldung und keine Lücke liegt in freier Zeit. Geprüft sind 222 Labels, 276 API-Meldungen, 430 Zigbee-Meldungen und 12 Lücken.
  - Die freie Zeit stammt überwiegend aus Baselines.
- Tests: test_counter_luecken_gesperrt und test_kein_run_mit_ereignissen_ohne_referenz sind OK.
  - Die Tests, die die Negativfenster gegen die Sperren prüfen, werden übersprungen, weil es für die neue Stufe 3 noch keine Fensterliste gibt.
- Heute zusätzlich nachgerechnet:
  - Summe aller Intervalle 25,9 h, Vereinigung 7,9 h. Wer die Datei nutzt, muss selbst vereinigen.
  - Die Sperre für Mitschnittverluste kostet insgesamt 29 min freie Zeit (40,45 h → 39,97 h).
  - Behauptung aus deinem Kommentar geprüft: In der alten Fensterliste (Fensterbreite 40 s) überlappten tatsächlich 22 Negativfenster eine Counter-Lücke: 13 in B-B/run01, 3 in B-B/run04 und 6 in B-LONG.
- Was damit belegt ist
  - 444 Intervalle: 432 um Meldungen und 12 wegen Mitschnittverlust. Es gibt keine Vollsperrung mehr.
  - Freie Zeit: 40,0 h von 47,9 h (83 %). Davon stammen 96 % aus Baselines.
  - Die A/C-Ereignisaufnahmen liefern jetzt ebenfalls freie Zeit. Vorher waren sie komplett gesperrt.
  - Der Preis der Mitschnittsperre: Eine einzelne Lücke des Bewegungsmelders kann bis zu 479 s überspannen. B-B/run01 ist deshalb zu 77 % gesperrt.
  - Bewusst nicht gesperrt: die 3 Software-Update-Meldungen und die 3 unbekannten Meldungen in B-LONG und B-SESSION. Sie liegen in freier Zeit und können also in Negativfenstern vorkommen. Das ist konsequent, weil sie zum Normalbetrieb gehören. Die Thesis sollte es aber ausdrücklich sagen. Die BatteryLevel-Meldung in E-M-D/run02 fällt zufällig in ein Ereignisintervall.
<!-- 
 Sperrintervalle für Negativbeispiele

 Warum −60 s (PRE_ROLL): Das ist die maximal vorgesehene Merkmalsfensterbreite. Gedanke: Ein Negativfenster, dessen Anker kurz vor einem Ereignis liegt, reicht nach vorn in das Ereignis hinein — und zwar höchstens um seine eigene Breite. 60 s wurde als Obergrenze für jede denkbare Fenstergeometrie gewählt (die tatsächlichen Fenster sind mit 40 s [−5, +35] schmaler — der Puffer deckt also auch Designänderungen ab, ohne dass die Sperrintervalle neu gerechnet werden müssten).

Warum +150 s (POST_ROLL), also asymmetrisch großzügiger: Nach einer Meldung ist nicht nur die Fensterbreite das Problem, sondern der nachlaufende Verkehr, der selbst keine eigene Meldung erzeugt: die Fast-Poll-Phase (~0,5-s-Takt) nach Ereignissen, Ereignisframes ohne API-Entsprechung (K30), verzögerte Zustellungen. 150 s ≈ Fensterbreite + reichlich Raum für diesen unbeobachteten Nachlauf. Wichtig, und im Kommentar explizit: Die ~30-s-Rückstellung des Erschütterungssensors muss der Nachlauf nicht abdecken — sie ist eine eigene Meldung in eval_events und bekommt ihr eigenes Sperrintervall.

e combi run1: erstes window open und danach motion gleiches from_ns wegen gültigkeitsfenster: 
Weil beide Intervalle am Gültigkeitsfenster-Anfang gekappt wurden — der Wert 1787030606323781000 ist exakt valid_from_ns von E-COMBI/run01 (bestätigt in run_index.csv: der Zigbee-Mitschnitt startete dort 2,18 s nach ETH, also definiert er den Fensterbeginn 05:23:26,32 UTC). 

Was wo tatsächlich herauskommt, steuern die Sperrintervalle:

Run-Typ	Negativquelle?	Warum
Baselines B/D (B-B, B-D, B-LONG, B-SESSION)	ja	freie Zeit + API-Referenz bestätigt „wirklich ereignisfrei"
Baselines A/C — inkl. B-LONG-A (12 h!) und B-A	ja	keine gelabelten Ereignisse → kein no_api_reference-Block; dort wurde nichts ausgelöst, und es läuft kein Client, dessen Fehlen etwas verbergen würde… genauer: es gibt schlicht keine Ereignisse laut Protokoll
Event-Runs B/D	ja, Restzeit	Ereignisse + Ränder (−60/+150) sind gesperrt, die Lücken dazwischen sind belegt frei (API-Referenz vorhanden)
Event-Runs A/C	nein, komplett gesperrt	no_api_reference: dort ist bekannt, wann gelabelt wurde, aber nicht, ob der Sensor zusätzlich ungelabelt ausgelöst hat — „keine Ereignisse bekannt" ≠ „keine vorhanden" -->

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Zeitbereiche festlegen, aus denen nie Negativbeispiele gezogen werden: um jede Meldung und um jede Mitschnittlücke eines Sensorknotens.

#### 2. Eingaben und Ausgaben
- **Skript:** `prepare/build_busy_intervals.py`; **Prüfung:** `helper_busy_intervals.py` B1–B9
- **Input:** `run_index.csv` (usable, Fenster), `eval_events.csv`, `run_gt.csv`, `zigbee_run_gt.csv`, `zigbee_counter_gaps.csv`
- **Output:** `busy_intervals.csv` (444 = 432 `sensor_report` + 12 `sniffer_loss`; Entwicklungssatz 401 = 390 + 11), Spalten `condition, run, interval_id, from_ns, to_ns, from_utc, to_utc, duration_s, reason, source_event_id, source_event_class`
- **Einzelaufruf:** `python prepare/build_busy_intervals.py` → Anzahl je `reason`; `python analysis_pipeline/prepare/helper_busy_intervals.py` → B1–B9, freie Zeit je Run

#### 3. Verarbeitung (exakt)
- `PRE_ROLL_S = 60`, `POST_ROLL_S = 150` (Z. 72–73): um **jede** Zeile von `eval_events.csv` `[t − 60, t + 150]` (inkl. Rückstellungen und induzierter Erschütterungen; nur die je Run gewählte Quelle).
- Counter-Lücken: `[t_vorher − 60, t_nachher + 150]` in allen Runs (auch B/D, auch Baselines), `source_event_id = device_role:counter_vorher-counter_nachher`.
- Vollsperrung `no_reference`: Run mit `n_sensor_events > 0` ohne Long-Poll- und ohne Zigbee-GT; aktuell 0 Fälle.
- Beschnitt auf das Fenster, leere Intervalle verworfen; keine Vereinigung in der Datei (Vereinigung erst beim Verbraucher: `helper_busy_intervals`, `build_windows.py`).
- System-/unbekannte Meldungen erzeugen keine Sperre (sie sind nicht in `eval_events`).

#### 4. Automatisierte Prüfung
- B1 positive Dauer; B2 im Fenster; B3 Länge = 210 s oder am Rand beschnitten (344 exakt 210 s, 46 beschnitten); B4 #sensor_report = #eval-Zeilen; B5 no_reference-Runs = Soll; **B6** kein Label in freier Zeit; **B7** keine Meldung aus api, zigbee, eval in freier Zeit (beide Quellen, alle Runs); **B9** jede Counter-Lücke vollständig gesperrt; B8 > 90 % der freien Zeit aus ereignisfreien Runs (Schwelle unbegründet). Nummerierung B7 → B9 → B8.
- Tests: `test_counter_luecken_gesperrt`, `test_negativfenster_ohne_meldung_und_ohne_luecke` (gegen api + zigbee, nicht gegen eval), `test_keine_negativfenster_in_runs_ohne_referenz`.

#### 5. Manuelle Stichprobe
- `E-W-B_run01_b0001` zu `_0001`: `to_ns` = t + 150 s; `from_ns` = `valid_from_ns` des Runs (am Fensterrand beschnitten), `duration_s 196.292` = 210 − 13,708 (B3-Fall „beschnitten“).
- `B-B_run01_b0001` (Lücke motion 100470 → 100472): from = t_vorher − 60 s, to = t_nachher + 150 s, Dauer 689,045 s von 894,4 s (77 % des Runs gesperrt).

#### 6. Befunde
- Entwicklungssatz: 401 Intervalle in 33 Runs; sniffer_loss-Dauern 190,5 … 689,0 s (Median 212,7). Alle 45: freie Zeit 40,0 h von 47,9 h (83 %), 96 % davon aus Baselines; Preis der Lückensperre 29 min.
- **Begründung „PRE_ROLL = Fensterbreite 60 s“ ist veraltet:** Fenster seit D1 (02.10.2026) 0,5 s vor / 4,5 s nach dem Anker (`features/build_windows.py:165–166`). 60/150 s sind jetzt Sicherheitsmargen; Docstring Z. 59–61 und Thesis 03b Z. 1021–1027 anpassen.
- Analyse (`analyze_baseline.py:417–434`) grenzt Lücken über die MAC-Sequenznummer ein, die Pipeline sperrt bewusst die volle Spanne.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Lückensperre kann bis 689 s überdecken (Bewegungsmelder sendet in Ruhe nur alle Minuten gesicherte Frames).
- Installationsunabhängig (nur Zeiten). Definiert nur Zeitfenster, keine Klasse; kein Skript in `features/build_features.py`, `models/`, `problem_b/build_candidates*.py` liest die Datei (grep 09.10.2026).

#### 8. Bezug zur Thesis
Unterabschnitt „Ausschlussbereiche für Negativbeispiele“ (sec:busy_intervals): Regel, 60/150 s als Festlegung mit Marge (nicht mehr „Fensterbreite“), Lückensperre in allen Konfigurationen, bewusst nicht gesperrte Systemmeldungen, Preis, freie Zeit. **Streichen:** 03b Z. 1066–1068 („frühere Fassung … 22 Negativfenster“, historisch). Die Herleitung über Negativfenster gehört nach Kapitel 7 mit Rückverweis.

#### 9. Abschlusscheck
- [x] Skript und Helper bestanden; zwei Intervalle nachgerechnet
- [ ] Docstring-Begründung (60 s) nachziehen (offen, nur Kommentar)
- [ ] `02_BL_events/docs/PIPELINE_KONSEQUENZEN_K1-K36.md` (ehemals `notes_busy_intervals.md`) (237 Intervalle, `no_api_reference`, K33) veraltet



## Querschnitt: Zeit-/Drift-QC (nur lesend, abgeschlossen 04.10.2026)

### Ergänzung aus dem Audit vom 09.10.2026 (Stand: aktueller Code und aktuelle Outputs)

#### 1. Ziel
Abweichung zwischen Sniffer-Zeit (nRF-Timer, übernimmt die Systemzeit nur beim ersten Frame) und Pi-Systemzeit (eth0, API, Labels) messen; nichts korrigieren, D6 = ±0,5 s unverändert.

#### 2. Eingaben und Ausgaben
- **Skripte:** `NEW_analysis_captures/analyse_clock_drift.py` (Messung), `analyse_drift_sensitivitaet.py` (Stufe 1), `models/drift_sensitivitaet_stufe2.py` (Stufe 2); Doku `docs/clock_drift_qc.md`
- **Input:** Ankertabellen der Kapitel-6-Analyse (`events_folgeverkehr.csv`: 8444-Paket, 443-Block; `events_anker.csv`: API), `run_index.csv`, Live-Logs; nur `rolle == entwicklung` (GEN/COMBI → Abbruch)
- **Output:** `pipeline_output/qc/clock_drift/drift_je_run.csv` (69 Zeilen), `drift_punkte.csv`, `drift_aufnahmeende.csv`, `drift_erwartung.csv`, `sensitivitaet/{urteil,v0_reproduktion,varianten}.csv`, `sensitivitaet/stufe2/`

#### 3. Verfahren
- Referenzquellen in fester Rangfolge (`a3_paket` 8444-Block nur B/D; `a2_block` 443-Block nur C/D; `api` zuletzt wegen Zustellverzug; `live_verzug`); Labels nie als Referenz; nur Anker mit `anchor_status == ok`.
- Theil-Sen mit 95-%-Sen-Intervall als Hauptschätzer; OLS nur Vergleich; Ausreißer markiert (max(5 · 1,4826 · MAD, 10 ms)), nie entfernt.
- Belastbar: n ≥ 5, ≥ 50 % der Dauer oder ≥ 300 s, Rest-MAD ≤ 5 ms, KI ≤ 30 ppm. Baselines nur Schranken aus dem Aufnahmeende.

#### 4. Automatisierte Prüfung
- Sensitivität V0 reproduziert den Ist-Zustand zahlengleich (6 Prüfpunkte; Stufe 2: 12 Matrizen × 28 158 Fenster identisch); Test `kopplungstoleranz_d6_s == 0.5` im Holdout-Manifest.

#### 5. Manuelle Stichprobe
`drift_je_run.csv` filtern auf `belastbar == True`: 14 Zeilen (10 a3_paket, 3 a2_block, 1 live); Median `drift_theilsen_ppm` −165,1; `drift_erwartung.csv`: −0,15 s/15 min, −14,26 s/24 h.

#### 6. Befunde
- 14 belastbare Fits, Median −165,1 ppm (−179,5 … −155,8), alle negativ (Zigbee läuft voraus). 11 Fits nicht belastbar (KI zu breit, E-M-C ±), 19 Runs ohne gemeinsame Referenz (6 A-Ereignisruns, 13 Baselines). B-LONG Schranke −147 … −237 ppm, B-LONG-A −38 … −267 ppm.
- D6 ± 0,5 s unverändert: S1 225/228 in allen Varianten, S2 130/153, Macro-F1-Änderung ≤ 0,022, keine Schlussfolgerung kippt.
- **Widerspruch zu `zahlen.tex`:** `\UhrDriftPpm` = 161 (13 Runs, 11 gleiche Richtung) stammt aus `make_thesis_numbers.py:406–431` (OLS auf API-Paaren, ≥ 8 Paare, inkl. E-COMBI); in der QC ist die API-Quelle in allen 18 Vergleichszeilen nicht belastbar. Makros auf `drift_je_run.csv` umstellen.

#### 7. Grenzen, Generalisierbarkeit, Leakage
- Anker stammen aus der Analyse (Kapitel 6); a3/a2/api sind keine unabhängigen Uhren. Drift ist sniffer-spezifisch. Rein lesend, keine GT in Merkmale.

#### 8. Bezug zur Thesis
Abschnitt „Zeitbasis und kanalübergreifende Vergleichbarkeit“: Mechanismus, −165 ppm, Erwartungstabelle, keine Korrektur, Konsequenz (Cross-Layer nur in Ereignisnähe; Langzeit-Fenstergrenzen unkritisch), Grenzen. Entscheidung offen: als 5.3 oder in Kapitel 6 (Anker aus der Analyse).

#### 9. Abschlusscheck
- [x] QC abgeschlossen und freigegeben (04.10.2026), Zahlen nachvollzogen (09.10.2026)
- [ ] `UhrDrift*`-Makros aus der QC-Datei berechnen (offen, Codeänderung)


## Schritt 4a
### Inputs
- capture_meta.csv aus Schritt 0: Paketzahl, Dauer und Zeitauflösung der Original-PCAPs.
- prepare_manifest.csv aus 2b: eingelesen, vor und nach dem Fenster, größte Pause, Rücksprünge.
- run_index.csv aus 2a: Fenstergrenzen als Bezugsdauer.
- Die 90 aufbereiteten CSVs aus 2b, gestreamt gelesen.
### Was der Code macht
- Zusammenfassung je Datei: Pakete, Bytes (frame_len), erstes und letztes Paket, und bei Zigbee die Zählerlücken je Quellgerät (zbee_sec_src64).
- Eine Zeile je Run und Kanal, die Spaltenpräfixe zeigen den Datenzustand:
  - Präfix	Stand der Daten
  - pcap_*	unveränderte Aufnahme
  - extract_*	nach Schritt 1
  - cut_*	durch das Fenster entfernt
  - window_*	im Fenster; Raten bezogen auf die Fensterdauer aus 2a, nicht auf die Paketspanne
  - loss_*	vom Sniffer verpasste Frames
  - check_*	muss null sein
Prüfungen: check_extract_delta = pcap − extrahiert und check_cut_delta = gemessener gegen protokollierten Beschnitt. Dazu Hinweise bei einem Zählersprung ab 100, einer eth0-Pause über 12 s, unsortierten Zigbee-Dateien und Zählerspalten auf ETH0. Am Ende wird geprüft, ob jeder Run eine ETH0- und eine Zigbee-Zeile hat.
### Warum der Schritt nötig ist

Er ist die Mengenbilanz über die ganze Kette, von der Original-PCAP bis zum Fenster, und liefert die ersten Kennzahlen zum Verkehrsumfang für Kapitel 6
#### Output `traffic_volume.csv` (90 × 31) und wer ihn nutzt

| Spalte | Bedeutung / abgeleiteter Wert | genutzt von / wo |
| --- | --- | --- |
| `cut_total` | Anzahl der durch den Beschnitt auf das gemeinsame Gültigkeitsfenster entfernten Pakete | `make_thesis_numbers` → `\NPaketeBeschnitten`; Kap. 5 **Aufbereitete Paketdaten** |
| `loss_frames`, `loss_gaps`, `loss_max_gap` | Kennzahlen zu erkannten Funkverlusten bzw. Counter-Lücken | `make_thesis_numbers` → `\NFunkverlust…`; Kap. 5 **Aufbereitete Paketdaten** |
| `extract_unsorted_packets` | Anzahl der vor der Sortierung nicht chronologisch eingeordneten Pakete | `make_thesis_numbers` → `\NDateienUnsortiert`, `\NPaketeUnsortiert`; Kap. 5 **Metadaten der Aufnahmen** |
| `window_rate_per_s` (Zigbee) | Paket-/Framerate innerhalb des gültigen Analysefensters | `make_thesis_numbers` → `\RateZigbee…`, `\RateZigbeeEreignis…`; Kap. 6 **Analyse des Baseline-Verkehrs** |
| `window_rate_per_s` (ETH0) | Ethernet-Paketrate innerhalb des gültigen Analysefensters | `make_thesis_numbers` → `\RateEth…`, `\RateEthMedianA–D`; derzeit noch nicht im Fließtext verwendet |
| `window_max_iat_s` (ETH0) | größter Interarrival-Abstand innerhalb des gültigen Analysefensters | `make_thesis_numbers` → `\EthPauseMax`, `\EthPauseMinJeRun`; Kap. 6 **Analyse des Baseline-Verkehrs** |
| `window_packets` | Anzahl der Pakete innerhalb des gemeinsamen Gültigkeitsfensters | `analyze_baseline.py` zur Konsistenzprüfung / zum Abgleich |


## Analysis
### allgemein 4 scripte
Die vier Analyse-Skripte (02_BL_events/analysis/)

Teil 1 — analyze_traffic.py → traffic_volume.csv
Misst: Mengenbilanz je Run und Kanal über alle Pipeline-Zustände (pcap → extract → cut → window), Paket-/Byte-Raten, größte Sendepausen, funkseitigen Verlust über Zählerlücken, plus die Null-Prüfungen (check_) und Fensterrand-/Paarungs-/K10-Kontrollen.
Warum wir es brauchen: Es ist der Beleg, dass alle nachfolgenden Merkmale auf vollständigen Daten rechnen (Pipeline verliert nachweislich nichts, Funkverlust beziffert als untere Schranke). Liefert die Kapitel-4-Datengrundlage und die Baseline-Raten, gegen die sich Ereignisse abheben müssen.

Teil 2 — analyze_event_structure.py → event_structure.json
Misst (Zigbee): Baseline-Zusammensetzung (Protokollanteil gesamt + je Run), Poll-Takte je Knoten, Fast-Poll nach Meldungen (jetzt: nur auslösender Knoten, alle IATs, <2 s als Kategorie), 2-h-Heartbeat, Kopplung Kontakt→Shock, Restore (standalone vs. Retrigger), Label→Frame-Versatz je Klasse, Motion-Doppelburst.
Warum: Die Zeitkonstanten sind die Herleitungsbasis von Kapitel 5 — Fensterbreite (Restore), Anker-Entscheidung (Versätze), Segmentierungskonstanten (Restore-Band 28–38,5 s, Heartbeat-Filter, Merge-Fenster). Ohne dieses Skript hingen all diese Konstanten an Notizen — von denen mehrere nachweislich falsch waren.

Teil 3 — analyze_eth_structure.py → eth_structure.json
Misst (ETH): Zuordnung des ~10-s-Grundtakts zum Cloud-Kanal, Long-Poll-Leerlaufzyklus (31,31 s / 38 Pakete), 443-Burst-Abstände (300-s-Behauptung widerlegt), Zustellblock- vs. Leerlaufblock-Größen, Label→Blockstart-Versatz (4,39 s → Fenster-Vorlauf), Port-Raten je Konfiguration (App verdoppelt Cloud, Client addiert ~1,3/s).
Warum: Begründet die ETH-Merkmalsregeln (keine reinen Zählmerkmale — Blockgrößen überlappen; Struktur statt Menge) und den 5-s-Fenster-Vorlauf; die Konfigurations-Mechanik ist zugleich das Leakage-Argument der Merkmalssätze.

Teil 4 — analyze_signatures.py → signatures.json
Misst: 52-B-Anker-Abdeckung (276/276 = 100 %), das 52-B-Inventar (außer 33 Motion-Zweitbursts und 20 Heartbeats kein Frame ohne Meldung), Framefolgen je Ereignisklasse (Motion-[52,51,…]-Signatur; Close mit sichtbarem induziertem Shock), Retransmission-Abstände (2,7–18,8 ms).
Warum: Das ist die empirische Rechtfertigung der Kandidaten-Segmentierung (warum 52 B der Anker ist, was der Heartbeat-Filter wegfiltern muss, warum das 5-s-Dedup-Band drei Größenordnungen Sicherheitsabstand hat) und der Stoff der Sensorereignis-Subsections.

Dazu als Verteiler: make_thesis_numbers.py macht aus allen vier Artefakten (plus Eval-Artefakten) die 147 zahlen.tex-Makros — kein Wert steht doppelt, keiner von Hand.

Was noch fehlt — die IDS-Analysen (Fahrplan 2A–2D, bewusst separater Zweig)

Diese vier bauen auf Teil 1–4 auf, gehören aber zum Defender-Zweig und kommen erst nach dessen Scope-Freeze:

2A — Δt_IDS-Kalibrierung: Zigbee-Anker → verschlüsselter 8444-Burst (nicht api_events!) je Ereignistyp, getrennt B/D, isoliert vs. gekoppelt. Braucht einen 8444-Burst-Detektor als Beobachtungsgröße (Teil 3 liefert die Blocklogik als Vorlage). → entscheidet die Delay-/Missing-Schwellen und empirisch die Frage, ob der Event-Classifier fürs IDS nötig ist.
2B — Poll-Normalprofil fürs IDS: Teil 2 liefert die Takte; fürs IDS fehlt die Lücken-Seite — längste legitime Poll-Pausen je Knoten, Idle getrennt von Ereignisumgebung, als Kalibrierung des Poll-Ausfall-Detektors (kontinuierlicher Pfad).
2C — Replay-Abgrenzungsregel: Teil 4 hat die Retransmission-Charakteristik (≤18,8 ms) gemessen — fehlt noch die daraus abgeleitete Counter-Monotonie-/Frequenzregel samt Negativkontrolle über die 73 echten Retransmissions.
2D — Calibration/Test-Inventur: die Zuordnung aller Runs zu Kalibrierung / benignem Test / Angriffstest (B-LONG-Zeitsplit), bevor irgendeine Schwelle gewählt wird.

Dazu später die Auswertung der Pilot-Aufnahmen (dataset_pilots/ — eigener Einleser, da bewusst außerhalb der Pipeline) und optional Lücke D aus Kapitel 4 (B-SESSION/On-Demand-Sync — reine Beschreib-Section, kein IDS-Blocker).

Kurz: Angreifer-Seite analytisch komplett; IDS-Seite hat ihren festgezogenen Analyseplan und wartet planmäßig auf den Startschuss — 2A wäre der erste Schritt, sobald du den IDS-Zweig öffnest.
### analysis traffic
- read_valid_windows() — aus run_index.csv

  - Holt je Run eine einzige Zahl: die Fensterdauer valid_to_ns − valid_from_ns daraus: 
    - window_duration_s und daraus window_rate_per_s (window_rate_per_s  = Pakete im Fenster  ÷  Bezugsdauer zb 988 Pakete ÷ 903,15 s  =  1,094 Pakete pro Sekunde)/ window_bytes_per_s (window_bytes_per_s = Bytes im Fenster   ÷  Bezugsdauer)
    - window_edge_gap_s = Fensterdauer − Paketspanne (Zeit (Sekunden) innerhalb des Fensters, in der an den Rändern keine Pakete liegen)
      - Das Fenster beginnt bei t = 0 (relativ), dauert 903,15 s. Nach dem Beschnitt ist das erste überlebende ETH-Paket bei t_rel = 2,234 s
      - Paketspanne  = 900,70 − 2,23 = 898,46 s
      - edge_gap     = 903,15 − 898,46 ≈ 4,7 s
      - Diese ~4,7 s sind leere Zeit im gültigen Fenster: 2,2 s am Anfang (zwischen Fensterstart und Frame 9) plus ~2,5 s am Ende. Die Pakete, die vor dem Fensterstart lagen (Frame 1–8), sind dagegen cut_before_window — die zählen hier nicht mit, die Zeit davor gehört gar nicht zum Fenster.
      - (leere Zeit vom Fensterstart bis zum ersten Paket) + (leere Zeit vom letzten Paket bis zum Fensterende).
      - Die Spalte trennt die beiden Seiten nicht — es ist eine Summe.
    - --> für bezugsdauer nimmt script nicht tatsächliche run time sondern run time von gültigskeitsfenster
- read_capture_meta() — aus capture_meta.csv
  - Holt je Datei den pcap-Zustand: packet_count, duration_s, time_precision. Gebraucht für:
  - Die pcap_*-Spalten — der Vergleichsanker „unveränderte Aufnahme", dieselben Zahlen, die Wireshark in der Statistik zeigt. Jeder kann die Zeile also gegen das Original-PCAP gegenprüfen.
  - Die eine Hälfte von check_extract_delta = pcap_packets − extract_packets — der Beweis, dass tshark beim Extrahieren nichts verworfen hat. Ohne capture_meta gäbe es keinen von der Pipeline unabhängig ermittelten Sollwert (mit der bekannten Einschränkung: Konsistenz-, keine unabhängige Prüfung).
  - pcap_time_precision — dokumentiert je Zeile die Auflösungsgrenze (ns vs. µs), relevant sobald jemand mit diesen Zahlen Kanäle vergleicht.
  
- read_prepare_manifest() — aus prepare_manifest.csv --> nur Sachen aus csv holen für spätere schritte, nichts ableien 
  - Holt je Datei den extract- und cut-Zustand, also was Stufe 2B protokolliert hat:
    - extract_packets (= n_eingelesen) — die zweite Hälfte von check_extract_delta und die Basis von cut_total = extract_packets − window_packets. Wichtig: cut_total wird gemessen (Differenz zur tatsächlich vorliegenden Datei), nicht einfach übernommen.
    - cut_before_window / cut_after_window — die Manifest-Angabe, wogegen die Messung geprüft wird: check_cut_delta = cut_total − (before + after). Ist das nicht 0, hat der Beschnitt etwas anderes entfernt, als er protokolliert hat.
    - window_max_iat_s — die längste Pause im Fenster; laut Kommentar später fürs „Budget an ereignisfreien Strecken" gebraucht (und praktisch der Ausfalldetektor: ~10 s = Hintergrundtakt).
    - extract_unsorted_packets — dokumentiert die Eingabe-Eigenschaft „wie viele Pakete standen unsortiert da" (die fünf bekannten ETH-Dateien). Der Kommentar erklärt die Präfix-Entscheidung: Es beschreibt die Eingabe von Stufe 2, nicht ein Prüfergebnis — deshalb extract_ und nicht check_

- counter_gaps() beantwortet die Frage: Wie viele Zigbee-Frames wurden gesendet, die der Sniffer nie empfangen hat?
  - Jeder Zigbee-Knoten nummeriert seine gesicherten Frames fortlaufend durch (der zbee_sec_counter im Security-Header, im Klartext lesbar): 4711, 4712, 4713, … Wenn der Sniffer die Stände 4711, 4712, 4715 gesehen hat, dann müssen 4713 und 4714 gesendet worden sein — sonst gäbe es die 4715 nicht. Der Sender vergibt keine Nummern für Frames, die er nicht funkt. Zwei fehlende Nummern = zwei Frames, die unterwegs verloren gingen
  - loss_nodes	wie viele Knoten überhaupt Zähler hatten
loss_gaps	Anzahl der Lücken
loss_frames	Summe der fehlenden Frames (im Beispiel: 2)
loss_max_gap	größte Einzellücke




## analyze_baseline
### u1_zigbee_einordnen
  - Zwei Nachschlagetabellen:
  - rolle_von: Kurzadresse → Rolle
  - quelle_von: Kurzadresse → woher die Rolle stammt

- Die Herkunft hat vier mögliche Werte:

  - Wert	Bedeutung
  - run	in dieser Aufnahme selbst gesehen
  - andere_runs	aus anderen Aufnahmen übernommen
  - spezifikation	0x0000, steht im Standard
  - keine	nicht bestimmbar

### u1_eth_einordnen
  - gegenstellen	verschiedene Partner in dieser Zeile (Dienst, Protokoll, Richtung)
  - gegenstellen_dienst	verschiedene Partner des Dienstes insgesamt, beide Richtungen zusammen
  - Was die Zahl dir sagt
    - 8444: genau 1 Gegenstelle, der lokale Client. Mehr wäre ein Befund.
    - DNS: genau 1, das Gateway.
    - 443: mehrere, weil die Zentrale mit verschiedenen Cloud-Servern spricht. In B-LONG habe ich vorhin rund zehn gesehen.
- auffälligkeit B-B run02 (503 statt 350, unklar).
  -  Neuaufbau der Cloud-Verbindung, ausgelöst von der Cloud, bei etwa 11,4 Minuten. Alles Weitere in dem Run folgt daraus.

### u1_auffaelligkeiten
- listet 9 auffälligkeiten
  - einordnen	Befunde aus Teil 1 und 2
  - unbekannter_sender, unbekannte_rahmenart	Zigbee-Frames ohne Rolle bzw. außer ACK, Data Request, Daten
  - unbekannte_laenge	Kombination Rolle × Rahmenart × Länge, die in keiner Langzeitaufnahme vorkommt
  - seltene_laenge	Kombination, die in jeder Langzeitaufnahme seltener als 1 pro Stunde ist; eine Zeile je Frame mit Zeitpunkt
  - sonstiger_verkehr	eth0 der Zentrale außerhalb der vier Dienste
  - gegenstelle_nur_hier	Gegenstelle, die in keiner anderen Aufnahme vorkommt; gezählt, nicht benannt
  - spitze	Abschnitt über dem 99. Perzentil seiner Reihe
  - stunde_ohne_frames	volle Stunde ohne Frame eines Knotens

| Art                                                        | Zeilen | Wo                                                             |
| ---------------------------------------------------------- | ------ | -------------------------------------------------------------- |
| spitze                                                     | 204    | alle Runs; 2 bis 9 je kurzem Run, 93 in B-LONG, 42 in B-LONG-A |
| seltene_laenge                                             | 61     | 55 in den Langzeitaufnahmen, 6 in drei kurzen Runs             |
| gegenstelle_nur_hier                                       | 14     | nur Langzeitaufnahmen                                          |
| einordnen                                                  | 10     | wie schon gemeldet                                             |
| sonstiger_verkehr                                          | 9      | nur Langzeitaufnahmen (DHCP, IGMP, mDNS, ein ICMP)             |
| stunde_ohne_frames, unbekannte Sender, Rahmenarten, Längen | 0      | –                                                              |


wofür long baselines rate pro stunde gebraucht wird: 

Weiter unten wird jeder Frame jeder Aufnahme in dieser Tabelle nachgeschlagen:

- Rate unter 1 pro Stunde → Zeile seltene_laenge, mit Zeitpunkt.
- Sorte steht gar nicht in der Tabelle → Zeile unbekannte_laenge.
- Sonst nichts.


### gegenstelle gegen_runs[paar]: 
Zu gegenstelle_nur_hier: die Regel vergleicht Adressen ueber die geladenen
    Aufnahmen und haengt deshalb davon ab, welche das sind. Cloud-Dienste
    wechseln ihre Adressen; eine Gegenstelle kann einmalig aussehen, nur weil
    sie an einem anderen Tag eine andere Adresse hatte. Die Treffer sind
    Hinweise zum Nachsehen, keine Kennzahl: aus ihnen wird weder eine Grenze
    fuer S3 noch ein Merkmal abgeleitet. In den Baselines stammen alle 14
    Treffer aus den beiden Langzeitaufnahmen; den Neuaufbau der
    Cloud-Verbindung in B-B run02 findet nicht diese Regel, sondern die
    SYN-Reihe.

  ('tcp_443', '139.15.9.199') = 13 heißt: Mit dieser Gegenstelle hat die Zentrale auf Port 443 in 13 der geladenen Aufnahmen Verkehr gehabt, also in jeder, unabhängig davon, wie viele Pakete es jeweils waren.
### zusammenfassung analyse nach eth0 und zigbee u1 nur erste zweite sch
Zusammengefasst: was das Inventar für den Klassifikator hergibt

Brauchbar, weil im Ruhezustand stabil und laut Vorwissen bei Ereignissen anders:

Poll-Rate des Kandidatenknotens im Fenster, bezogen auf seine Grundrate (Zigbee)
52-B-Frame eines Sensorknotens als Kandidatenanker, mit Kontext danach (Zigbee)
Paar 52 → 51 B für Bewegung (Zigbee)
Bytes und Pakete auf 443 im Fenster, relativ zur Grundlast des Runs (A2)
Richtungsanteil auf 443 im Fenster (A2)
Zahl der Gegenstellen im Fenster (A2)

Unbrauchbar als Merkmal, aber wichtig als Bezugswert oder für das IDS:

ACK- und Poll-Anteile über ganze Aufnahmen
45/49-B-Frames des Koordinators
DNS-Takt, ARP, mDNS
absolute Bytes auf 443 ohne Bezug zur Konfiguration (Leckage)

Was das Inventar nicht kann: Es kennt keine Zeit. Ob ein 52-B-Frame ein Ereignis oder der 2-Stunden-Bericht ist, ob ein 443-Block zum Ereignis gehört oder zum 5-Minuten-Takt, entscheidet erst der Zeitverlauf (Schritt 5) und die Blockstruktur (E2).

### sonderintervalle: 
Die Baselines liefern drei Dinge:

- Die Negativklasse für den Klassifikator (IDLE-Fenster): „So sieht es aus, wenn nichts passiert."
- Die Normalbasis für das IDS: „Diese Werte sind normal, alles darüber ist eine Abweichung."
- Die Vergleichswerte für die Ereignisanalyse: „Um wie viel steigt die Poll-Rate bei einem Ereignis gegenüber Ruhe?
- 
| Sonderintervall       | Was im Training schiefgehen würde |
| --------------------- | ---------------------------------- |
| Update-Download       | 11 MB in einer Minute würde als normal gelten. |
| Client-Fehlerschleife | Verkehr des kaputten Messinstruments würde als Normalverhalten der Zentrale gelernt. |
| Sniffer-Verlust       | Ein Fenster könnte ein verlorenes Ereignis enthalten; „keine Meldung bekannt“ heißt dort nicht „kein Ereignis“. |
| Systemmeldungen       | Verkehr, der kein Sensorereignis ist, aber auch kein Ruhezustand. |
| App öffnen            | Beim Öffnen der App treten in `B-SESSION run01` bei Minute 1 deutliche Verkehrsspitzen auf: 92 kB auf Port 443 innerhalb von 10 Sekunden statt normalerweise etwa 0,6 kB. Gleichzeitig sendet der Kontaktknoten 11 Frames und der Bewegungsmelder 9 Frames statt normalerweise jeweils 1 Frame. |




## CLAUDE ZU ANALYSE
## Notizen zu analyze_baseline.py (U1 Teil 4, S3, Z2)

### U1 Teil 4: Auffälligkeiten (`u1_auffaelligkeiten`)

Grundsatz: Die Liste filtert und deutet nichts. Sie sagt nur, wo man nachsehen muss.

#### Seltene und unbekannte Längen (`rate_lang`)

- `kombi` = eine „Sorte" Frame: Senderrolle + Rahmenart + Länge, z. B. `("kontakt", "daten", 52)`.
- `rate_lang` = Merkliste: wie oft kommt jede Sorte pro Stunde in den Langzeitaufnahmen vor (B-LONG, B-LONG-A). Je Sorte zählt die höhere der beiden Raten.
- Danach wird jeder Frame aller 13 Aufnahmen (auch der langen selbst) in der Merkliste nachgeschlagen:
  - Rate unter `SELTEN_PRO_H` (1 pro Stunde) → `seltene_laenge`
  - Sorte steht gar nicht in der Merkliste → `unbekannte_laenge`
- Warum nur die Langzeitaufnahmen als Maßstab: In 15 Minuten ergibt ein einzelner Frame rechnerisch schon 4 pro Stunde. „Selten" lässt sich dort nicht messen.
- Warum die Schwelle 1 pro Stunde passt: Die Raten haben eine Lücke.
  - selten: 0,04 bis 0,50 pro Stunde (50, 52, 53, 55, 57 B der Sensoren, 47 B des Koordinators)
  - Lücke: 0,50 bis 2,25 pro Stunde, dort liegt nichts
  - regelmäßig: ab 2,25 pro Stunde (43 und 46 B des Kontaktknotens, sein Check-in)
  - Jede Schwelle in der Lücke liefert dieselben 61 Zeilen. Die Schwelle ist ein Suchparameter, kein Ergebnis.
- Ergebnis:
  - 52 B und 50 B vom Kontaktknoten kommen genau alle 120 Minuten.
  - 57 B vom Kontaktknoten kommt alle 480 Minuten, zusammen mit 47 B vom Koordinator.
  - 52 B ist die Länge eines echten Ereignisses → in Ruhe 12 Fehlkandidaten pro Tag.

#### Sonstiger Verkehr

- `rest` = Pakete der Zentrale mit `dienst == "sonstige"` (alles außer 443, 8444, DNS, NTP).
- `ports` = Text „Quellport>Zielport"; TCP-Port, sonst UDP-Port; ohne Ports bleibt nur `>`.
- Gruppiert nach Protokoll und Portpaar; je Gruppe eine Zeile mit erstem und letztem Paket, Anzahl, Bytes.
- Ergebnis: nur DHCP, IGMP, mDNS und ein ICMP, rund 40 Pakete in 36 Stunden. Netzwerk-Kleinkram, für den Klassifikator egal. Kein unerwarteter Dienst.

#### Einmalige Gegenstellen (`gegen_runs`, `gegenstelle_nur_hier`)

- `gegen_runs` zählt je Paar (Dienst, Gegenstelle), in wie vielen **Aufnahmen** es vorkommt, nicht wie viele Pakete. `set(...)` sorgt dafür, dass jede Aufnahme höchstens einmal zählt.
  - Beispiel: `('tcp_443', '139.15.9.199') = 13` → diese Gegenstelle kommt in allen 13 Aufnahmen vor (Dauerverbindung zur Cloud).
- Gegenstelle = IP-Adresse der anderen Seite; bei ARP und IPv6 die MAC-Adresse. Sie wird nur intern zum Zählen benutzt und steht in keiner Ausgabe.
- Gemeldet wird ein Paar mit dem Wert 1: nur diese eine Aufnahme kennt die Gegenstelle.
- `len(aufnahmen) > 1` ist eine Absicherung: bei nur einer geladenen Aufnahme wäre sonst alles „einmalig".
- Schwäche: Cloud-Dienste wechseln ihre Adressen. Eine Gegenstelle kann einmalig aussehen, nur weil sie an einem anderen Tag eine andere Adresse hatte.
  - Nicht schwerwiegend, solange die Regel nur Suchhilfe bleibt.
  - Nicht als Grenze für S3, nicht als Zahl in der Thesis, nicht als Merkmal verwenden.
- Ergebnis: 14 Treffer, alle in den Langzeitaufnahmen. Einer ist eindeutig: der Update-Server in B-LONG (7,5 Minuten, 13,4 MB).
- Für Merkmale brauchbar ist nur die **Zahl** der Gegenstellen in einem Fenster, nicht die Adresse.

#### Spitzen im Zeitverlauf

- `tab` = Kopie der Zeitverlaufs-Tabelle (eine Zeile je 10 s bzw. 60 s). Kopie, damit die CSV aus Teil 3 unverändert bleibt.
- Neue Spalte `eth_syn_tcp_443`: wie viele neue Verbindungen zur Cloud die Zentrale je Abschnitt beginnt (`tcp_flags == 0x0002`, Dienst `tcp_443`, Richtung von der Zentrale).
  - Grund: Ein Neuaufbau der Cloud-Verbindung trägt wenig Bytes, fällt aber bei den SYN auf (normal 0, alle 5 Minuten 1, in B-B run02 einmal 3).
- Geprüft werden 15 Spalten: 6 Zigbee (Frames je Rolle + gesamt), 8 eth0 (Bytes je Dienst + gesamt), 1 SYN.
- Je Spalte: Schwelle = 99-%-Quantil der Spalte. Jeder Abschnitt darüber wird gemeldet, mit Wert, Schwelle und Median.
- Haken: Das oberste 1 % gibt es immer. Bei 90 Abschnitten wird fast immer genau einer je Spalte gemeldet, auch wenn nichts Besonderes war. Die Regel zeigt den höchsten Punkt, nicht automatisch etwas Ungewöhnliches.
- Größenordnungen auf 443 (je 10 s): normal 0,5 bis 3 kB, 5-Minuten-Transfer 13 kB, Cloud-Neuaufbau 30 kB, App öffnen 90 kB, Update 11 MB je Minute.

#### Stunden ohne Frames

- Je Gerät (Koordinator, Bewegung, Kontakt): in welchen vollen Stunden hat es mindestens einen Frame gesendet? Fehlt eine Stunde, wird sie gemeldet.
- Ergebnis: 0 bei 34 geprüften Stunden je Gerät.
- Kurze Runs haben keine volle Stunde → sie werden von dieser Regel nicht geprüft. „0" heißt dort „nicht geprüft".
- Die letzte angebrochene Stunde zählt absichtlich nicht.

#### Was die Auffälligkeiten für die Merkmale bedeuten

- 52 B kommt auch ohne Ereignis → Länge allein reicht nicht, Kontext nach dem Frame als Merkmal.
- Zigbee-Bursts kommen auch ohne Ereignis → Frame-Anzahl allein reicht nicht, Reihenfolge und Längen dazu.
- 13 kB alle 5 Minuten auf 443 → Byte-Merkmale gegen diesen Takt absichern.
- Grundlast auf 443 hängt von der Konfiguration ab (0,5 kB in A/B, 2 bis 3 kB in C/D je 10 s) → Merkmale relativ, nicht absolut.
- SYN-Zahl im Fenster ist ein einfaches Zusatzmerkmal.
- Die Zeitpunkte der seltenen Frames sind fertige Hard Negatives.

### S3: Sonderintervalle

#### Wozu

- Sonderintervalle sind Markierungen, keine Löschungen: „Hier war die Baseline kein Ruhezustand."
- Die Baseline liefert die Negativklasse (IDLE), die IDS-Normalbasis und die Vergleichswerte für die Ereignisanalyse. Alle drei stimmen nur, wenn wirklich Ruhe war.
- App-Sitzung: beim Öffnen 92 kB auf 443 in 10 s. Ungekennzeichnet als IDLE würde das Modell lernen, dass das Ruhe ist.
- Umgang je Art:
  - App-Sitzung: nicht als IDLE, aber getrennt als Hard Negative nutzbar.
  - Update-Download, Client-Fehlerschleife: ganz herauslassen (einmaliger Vorgang bzw. Artefakt des eigenen Clients).
  - Sniffer-Verlust: dort könnte ein Ereignis verloren sein.
- Grenzen der App-Sitzung kommen aus `events.csv` (Marker `app_open`, `app_close`), nicht aus dem Verkehr. Sonst wäre es ein Zirkelschluss.
- Befund: Der echte Nachlauf nach `app_close` dauert nur rund 30 s. Was früher als Vor- und Nachlauf galt, ist größtenteils der normale 13-kB-Transfer.

#### Eingrenzung von `sniffer_loss` (`grenze_luecke`, `LUECKE_EINGRENZEN`)

- Die Pipeline kennt nur: zwischen zwei gesicherten Frames fehlt einer. Gesicherte Frames sind selten, die Spanne kann Minuten lang sein.
- Eingrenzung: Jeder Frame trägt eine MAC-Sequenznummer, auch jeder Data Request. Springt sie in der Spanne an genau so vielen Stellen, wie Frames fehlen, lag der Verlust dort. Ist es nicht eindeutig, bleibt die ganze Spanne.
- Wirkung:

  | Lücke | ganze Spanne | eingegrenzt |
  |---|---|---|
  | B-B run01 | 479,0 s | 10,9 s |
  | B-B run04 | 61,1 s | 0,5 s |
  | B-LONG, Lücke 1 und 3 | je 0,5 s | 0,02 s |
  | B-LONG, Lücke 2 | 139,4 s | bleibt (nicht eindeutig) |

- Ohne Eingrenzung wären 54 % von B-B run01 Sonderintervall, wegen eines einzigen Frames.
- Entscheidung: in der Analyse eingrenzen, die Pipeline (`build_busy_intervals.py`) vorerst nicht ändern.
  - Gewinn in der Pipeline wäre unter 0,5 % der freien Baseline-Zeit.
  - Die Abweichung geht in die sichere Richtung: Die Pipeline sperrt mehr, als die Analyse markiert.
  - Die Abweichung muss im Docstring und in der Thesis stehen.
- Eine Übernahme in `prepare/` bräuchte: Eingrenzung in `zigbee_counter_gaps.csv` oder `build_busy_intervals.py`, Anpassung von `helper_busy_intervals.py` und `test_counter_luecken_gesperrt`, Neulauf ab Schritt 3d.

### Z2: Knoten und Takte

#### Poll-Verhalten

- Poll (Data Request) = der Sensor fragt den Koordinator, ob Daten anliegen.
- Normaler Takt: Bewegungsmelder 15,02 s, Kontaktknoten 7,50 s. Schwankung nur wenige Millisekunden.
- „Kurz" = Abstand unter der Hälfte des oberen Quartils (`POLL_SCHNELL_ANTEIL = 0.5`), also unter 7,5 s bzw. 3,75 s.
- Tatsächliche Länge der kurzen Abstände: rund 0,5 s. Dazwischen liegt fast nichts, die genaue Schwelle ist deshalb unkritisch.
- Schnelle Pollfolge = mindestens 3 kurze Abstände hintereinander (`FOLGE_MIN_ABSTAENDE`).
- Alle Folgen in der Baseline gehören zu periodischen Vorgängen:
  - Bewegungsmelder: Folge mit 9 Polls (46, 48, 43 B), 62 s später Folge mit 7 Polls (51, 43 B); das Paar alle 9 Minuten.
  - Kontaktknoten: 12 bis 14 Polls mit 46 und 43 B, sein Check-in.

#### App-Sitzung und Polls

- Die Polls werden auch in B-SESSION gemessen, mit und ohne App-Sitzung.
- Der Takt ist mit und ohne Sitzung gleich (15,02 s und 7,50 s).
- Der Überschuss an Polls während der Sitzung entspricht genau den schnellen Folgen; die des Bewegungsmelders sind seine planmäßigen Check-ins.
- Offen: In run01 kommt 7 s nach dem Öffnen eine Folge des Kontaktknotens, in run02 nicht. Mit zwei Runs nicht entscheidbar.
- Fazit: Die offene App ändert den Poll-Takt nicht messbar.

#### Spalten von `baseline_zigbee_knoten.csv`

Eine Zeile je Gerät, Aufnahme und Umfang.

- `condition`, `run`, `konfiguration`, `rolle`: welche Aufnahme
- `sender_rolle`: koordinator, bewegung, kontakt
- `umfang`: `alles` oder `ohne_sonderintervalle`
- `dauer_s`: Länge des betrachteten Zeitraums
- `frames`: alle Frames des Geräts
- `groesste_pause_s`, `groesste_pause_bei_s`: längste Zeit ohne irgendeinen Frame und wann (IDS-Normalwert)
- `data_requests`: Zahl der Polls
- `takt_s`, `takt_q25_s`, `takt_q75_s`: normaler Poll-Abstand und seine Streuung
- `anteil_kurz`: Anteil der kurzen an allen Poll-Abständen
- `kurz_median_s`, `kurz_q25_s`, `kurz_q75_s`, `kurz_min_s`, `kurz_max_s`: die kurzen Abstände selbst
- `laengster_poll_s`: längster Abstand zwischen zwei Polls; doppelter Takt = ein Poll fehlt
- `folgen`, `folgen_pro_h`: Zahl der schnellen Pollfolgen, auch pro Stunde
- `folge_polls_median`, `folge_dauer_median_s`: typische Größe und Dauer einer Folge
- `kurz_einzeln`: Häufungen mit nur 1 oder 2 kurzen Abständen

Beim Koordinator sind die Spalten ab `takt_s` leer: Er pollt nicht.
Raten aus kurzen Runs sind grob; belastbar sind die Langzeitwerte (13,4 Folgen pro Stunde beim Bewegungsmelder, 3,4 beim Kontaktknoten).

#### Spalten von `baseline_zigbee_pollfolgen.csv`

Eine Zeile je schneller Pollfolge.

- `von_ns`, `bis_ns`: erster und letzter Poll
- `t_rel_s`: Beginn in Sekunden ab Gültigkeitsfenster
- `dauer_s`, `polls`: Dauer und Zahl der Polls
- `abstaende_ms`: Abstände in der Folge, der Reihe nach
- `abstand_davor_s`, `abstand_danach_s`: normaler Abstand unmittelbar vor und nach der Folge
- `datenframes_knoten`, `laengen`: Datenframes des Geräts im Umfeld (±1 s) und ihre Längen
- `im_sonderintervall`: liegt die Folge in einem markierten Bereich

Ablesbar:
- Erster Abstand ist anders (Bewegungsmelder 8 ms, Kontaktknoten rund 2 s), danach gleichmäßig 500 ms.
- Nach der Folge beginnt der Takt neu (voller Abstand danach, verkürzter davor).

Nutzen: Zeitpunkte für Hard Negatives, Vergleich mit Folgen nach echten Ereignissen, Periode für den Taktkatalog.

### Prüfen in Wireshark

- Für alle ACKs: `wpan.frame_type == 0x2`. Nicht `wpan.fcf == 0x0002`, das lässt ACKs mit gesetztem Pending-Bit (`0x0012`) weg.
- Epochenzeit braucht den Dezimalpunkt: `1786665473.372736`, nicht die ns-Zahl aus der CSV.
- Wireshark zählt die Zeit ab dem ersten Frame der Datei, das Skript ab dem Gültigkeitsfenster. Der Unterschied steht in `run_index.csv`, Spalte `start_offset_s`.
- Beispiel, erste Zeile der Pollfolgen (B-A run01, Bewegungsmelder `0x7995`):

  ```text
  wpan.src16 == 0x7995 && wpan.cmd == 0x04 && frame.time_epoch >= 1786665473.3 && frame.time_epoch <= 1786665476.9
  ```

  - Erwartung: 9 Frames.
  - View → Time Display Format → Seconds Since Previous Displayed Packet zeigt die Abstände 0,008 / 0,496 / 0,503 …
  - Ohne `wpan.cmd == 0x04` und mit 1 s Rand: zusätzlich 3 Datenframes mit 46, 48, 43 B.
  - Mit 20 s Rand: Abstand davor 10,869 s, danach 15,019 s.
  - Relative Zeit in Wireshark: 391,789 + 2,753 = 394,542 s.
## Kapitel-4-Dopplungen (Stand 09.10.2026)

Entscheidung je Information, damit Kapitel 5 nichts wiederholt, was Kapitel 4 besitzt. Mögliche Entscheidungen: „K4 besitzt“, „K5 besitzt“, „K4 kündigt an, K5 erklärt“, „keine echte Dopplung“.

| Information | Kapitel 4 | Kapitel 5 (03b, Stand 09.10.) | Entscheidung |
|---|---|---|---|
| Zwei Referenzebenen; je Run genau eine Meldungsquelle | 4.1, ein Absatz | 5.1 Z. 27–31 und Ground-Truth-Einleitung | K4 kündigt an, K5 erklärt (5.1 auf einen Satz kürzen; Definition bleibt im Referenzpfad) |
| Aktionen `window_open … shock`, `app_open/close` | 4.3 Tabelle | Handlungsprotokoll Z. 587–592 | K4 besitzt; K5 verweist und beschreibt nur die Dateistruktur |
| Fensterkontakt = Erschütterungssensor, ein Knoten | 4.3 | Zusammenführung Z. 816–820 | K4 besitzt; K5 nur Verweis |
| API-Client erzeugt Verkehr auf 8444, deshalb Faktor | 4.1 (Begründung), 4.2 (Technik) | API-Abschnitt Z. 641–649 | K4 besitzt; K5 nennt nur „nicht rückwirkungsfrei“ als Grenze |
| Gemeinsames Aufnahmeskript, zwei Zeitquellen | 4.2 | Zeitauflösung (Mechanismus) | K4 kündigt an, K5 erklärt |
| Label per Tastendruck, Pi-Uhr, Nachlauf | 4.4.2 nur „Skript protokolliert“ | Handlungsprotokoll Z. 600–606 | K5 besitzt |
| Entwicklungssatz 43 / GEN / COMBI | 4.4.4 | nirgends explizit; Makros auf 45 | K4 besitzt; K5 sagt einmal „Aufbereitung für alle 45, Rollen wirken erst bei Verwendung“ |
| Dateiformate, Snaplen, Versionen | 4.2 verweist | Technische Eigenschaften | K5 besitzt |
| Rückstellzeit ~30 s, Sperrzeit 180 s | 4.3 (Herstellerangabe) | Herkunft der Erschütterungen (gemessen 28,9–33,5 s) | keine echte Dopplung (Annahme vs. Messung); K5 verweist zurück |
| Konfigurationen A–D; welche Runs Long-Poll haben | 4.4.1 | API-Abschnitt Z. 636–638 (16 Runs ohne) | keine echte Dopplung (K5 leitet aus K4 ab) |
| Hold/Gap, Durchgänge, Planwerte | 4.4.2/4.4.3 | – | K4 besitzt |
| Zigbee-Adressen, PAN-ID, Kanal | 4.2/4.3 | QC der Extraktion („nur die erwartete PAN-ID, drei Kurzadressen“) | keine echte Dopplung (K5 prüft, K4 dokumentiert) |


# TODOS
def to_ns auslagern in utils, in 3 Dateien drin 