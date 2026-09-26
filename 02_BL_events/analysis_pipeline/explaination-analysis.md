# `analysis_pipeline/analyze_traffic.py` — Teil 1: Umfang des Verkehrs

Das Skript zählt für jede Aufnahme, wie viele Pakete und Bytes im gemeinsam
gültigen Zeitfenster beider Kanäle liegen, stellt diesen Zahlen zum Abgleich die
Kennwerte der unveränderten pcap-Datei gegenüber und beziffert über Lücken in den
Frame-Zählern, wie viele Zigbee-Frames der Sniffer nicht empfangen hat.

Ausgabe: `pipeline_output/analysis/traffic_volume.csv`, eine Zeile je Run und Kanal.

## Namenskonvention

Der Präfix sagt, zu welcher Stufe der Verarbeitungskette eine Zahl gehört.

| Präfix | Stufe |
|---|---|
| `pcap_` | unveränderte Aufnahme, aus `capinfos` — dieselben Werte, die Wireshark unter *Statistik* anzeigt |
| `extract_` | nach der Paketextraktion (Stufe 1) |
| `cut_` | vom Beschnitt auf das Gültigkeitsfenster entfernt (Stufe 2) |
| `window_` | innerhalb des Gültigkeitsfensters — Grundlage aller weiteren Auswertungen |
| `loss_` | Frames, die der Sniffer nicht empfangen hat, erkannt an Lücken der Frame-Zähler; nur Zigbee |
| `check_` | Kontrolldifferenzen, die null sein müssen |

`check_` und `loss_` messen Verschiedenes: `check_extract_delta` belegt, dass die
Verarbeitungskette nichts verloren hat, sagt aber nichts darüber, was nie am
Sniffer ankam. Dafür sind die `loss_`-Spalten da.

Das Gültigkeitsfenster ist die zeitliche Schnittmenge beider Kanäle. Zigbee-Sniffer
und `tshark` auf eth0 starten und enden nicht gleichzeitig; ein Ereignis außerhalb
des gemeinsamen Bereichs hätte auf dem jeweils anderen Kanal keine Entsprechung.
Es wird in `prepare/build_run_index.py` bestimmt.

## Spalten

| Spalte | Bedeutung |
|---|---|
| `group` | `baselines` oder `events` |
| `condition` | Aufnahmebedingung, z. B. `B-A`, `E-W-B` |
| `run` | Durchlauf innerhalb der Bedingung |
| `channel` | `ZIGBEE` oder `ETH0` |
| `pcap_packets` | Pakete in der Original-pcap |
| `pcap_duration_s` | Dauer der Original-pcap in Sekunden |
| `pcap_rate_per_s` | Pakete je Sekunde der Original-pcap |
| `pcap_time_precision` | Zeitstempelauflösung der Aufnahme: eth0 `nanoseconds`, Zigbee `microseconds` |
| `extract_packets` | Paketzeilen nach der Extraktion |
| `extract_unsorted_packets` | Pakete, die in der extrahierten Datei nicht in Zeitreihenfolge standen; kein Fehler, Stufe 2 sortiert sie (K1) |
| `cut_before_window` | vor Fensterbeginn entfernte Pakete |
| `cut_after_window` | nach Fensterende entfernte Pakete |
| `cut_total` | gemessen entfernte Pakete (`extract_packets − window_packets`) |
| `window_packets` | Pakete im Gültigkeitsfenster |
| `window_bytes` | Summe der Paketlängen im Fenster |
| `window_mean_packet_bytes` | mittlere Paketlänge im Fenster; nur zum Abgleich mit Wireshark, da die Längenverteilung zweigipfelig ist |
| `window_duration_s` | Dauer des Gültigkeitsfensters; Bezugsgröße aller Raten |
| `window_span_s` | Zeit zwischen erstem und letztem Paket im Fenster |
| `window_edge_gap_s` | Abstand der Fensterränder zum ersten und letzten Paket (`window_duration_s − window_span_s`) |
| `window_rate_per_s` | Pakete je Sekunde Fensterdauer |
| `window_bytes_per_s` | Bytes je Sekunde Fensterdauer |
| `window_max_iat_s` | längste Pause zwischen zwei Paketen im Fenster |
| `window_first_ns` | Zeitstempel des ersten Pakets im Fenster, in Nanosekunden |
| `window_last_ns` | Zeitstempel des letzten Pakets im Fenster, in Nanosekunden |
| `loss_nodes` | Knoten, von denen im Fenster gesicherte Frames beobachtet wurden |
| `loss_gaps` | Anzahl der Lücken in den Frame-Zählern |
| `loss_frames` | daraus geschätzte Zahl nicht empfangener Frames |
| `loss_max_gap` | größte einzelne Lücke; ein sehr großer Wert deutet auf einen Zählerneustart nach Rejoin hin, nicht auf Verlust |
| `check_extract_delta` | `pcap_packets − extract_packets`; ungleich null bedeutet Paketverlust bei der Extraktion |
| `check_cut_delta` | gemessener Beschnitt minus protokollierter Beschnitt; ungleich null bedeutet eine Inkonsistenz zwischen Messung und Stufe-2-Protokoll |
| `note` | Klartextbegründung, sobald eine Prüfung anschlägt; sonst leer |

## Eingaben

| Datei | verwendet für |
|---|---|
| `prepared/zigbee/*/*/*.csv`, `prepared/eth/*/*/*.csv` | `window_`- und `loss_`-Größen |
| `prepared/run_index.csv` | Gültigkeitsfenster je Run |
| `prepared/prepare_manifest.csv` | `extract_packets`, `extract_unsorted_packets`, `cut_before_window`, `cut_after_window`, `window_max_iat_s` |
| `extracted/metadata/capture_meta.csv` | alle `pcap_`-Größen |

## Methodik der Verlustschätzung

Jeder Zigbee-Knoten zählt seine gesicherten Frames fortlaufend hoch
(`zbee_sec_counter`, Quelle über `zbee_sec_src64`). Fehlt ein Zählerstand, wurde
der Frame gesendet, aber nicht empfangen. Ausgewertet wird je Knoten getrennt und
nur innerhalb des Gültigkeitsfensters; verglichen werden ausschließlich
aufeinanderfolgende beobachtete Werte, sodass der abgeschnittene Vor- und Nachlauf
keine Scheinlücke erzeugt. Mehrfach auftretende Zählerstände sind Wiederholungen
desselben Frames und werden vor der Auswertung entfernt.

Auf eth0 gibt es keine entsprechende durchgehende Zählung in den extrahierten
Spalten; die `loss_`-Spalten bleiben dort leer beziehungsweise null.
