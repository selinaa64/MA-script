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


## schritt 0 extract meta_data
- Inputs: alle *.pcap und *.pcapng unter dataset/, also 90 Dateien (45 Runs × ETH0 + ZIGBEE)
- Für jede Datei läuft capinfos -T -m -Q -K -P
  - -T → Tabellenformat
  - -m → trennt die Spalten mit Kommas. Zusammen mit -T entsteht also CSV-artige Ausgabe
  - -Q → setzt die einzelnen Werte in doppelte Anführungszeichen. Das macht die CSV-Ausgabe robuster, falls Werte selbst Kommas oder Leerzeichen enthalten
  - -K → unterdrückt den Capture-Kommentar. Kommentare können freie Texte und sogar Zeilenumbrüche enthalten und würden die maschinelle Verarbeitung unnötig erschweren
  - -P → unterdrückt individuelle Paketkommentare
- 13 Spalten werden behalten und umbenannt.
- Dezimalkommas werden zu Punkten, damit die CSV auf jedem Rechner gleich aussieht.
- Die Zahlenspalten werden als int bzw. float eingelesen. Ist die capinfos-Ausgabe kaputt, bricht der Schritt sofort ab.
- idb_snaplen() liest in der pcapng-Datei den Snaplen aus dem ersten Interface Description Block. capinfos meldet bei pcapng nur „(not set)", weil der Wert dort je Schnittstelle steht und nicht im Dateikopf.
- capture_meta.csv wird bei jedem Lauf komplett neu geschrieben. Ein zweiter Lauf erzeugt also keine doppelten Zeilen.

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
| `snaplen` / `snaplen_interface`               | Zigbee 255 / ETH0 262144              | Text: keine Kürzung                                                                                                |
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
# TODOS
def to_ns auslagern in utils, in 3 Dateien drin 