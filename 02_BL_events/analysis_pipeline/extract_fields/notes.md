# QC der Paketextraktion (Stufe 1)

Grundlage: 64 Paket-CSVs unter `pipeline_output/extracted/`,
geprüft mit `analysis_pipeline/extract_fields/helper.py`.

## 1. Formale Unversehrtheit

| Prüfung | ETH0 | Zigbee |
|---|---:|---:|
| Dateien | 32 | 32 |
| Datenzeilen | 270 407 | 82 747 |
| Sollwert aus `capture_meta.csv` | 270 407 | 82 747 |
| Header-Varianten | 1 | 1 |
| Zeilen mit falscher Feldzahl | 0 | 0 |
| `frame_number` lückenlos je Datei | ja | ja |
| Provenienz stimmt mit Pfad überein | ja | ja |

Die Zeilenzahl entspricht in jeder einzelnen Datei der von capinfos
gemeldeten Paketzahl. Da capinfos und tshark demselben Wireshark-Paket
entstammen, ist das eine Konsistenz- und keine unabhängige Prüfung; sie
schließt abgebrochene Ausgaben, Pfadfehler und verlorene Zeilen aus.

## 2. Keine Aufnahmeaussetzer

Die größte Sendepause auf eth0 beträgt über den **gesamten Datensatz**
9,98 s — einschließlich der 24-Stunden-Aufnahme B-LONG. Das entspricht
exakt dem bekannten 10-Sekunden-Takt des Hintergrundverkehrs. Ein
zwischenzeitlicher Ausfall des Mitschnitts hätte sich als Lücke von
Minuten gezeigt und ist damit ausgeschlossen.

## 3. Funkseitige Sauberkeit

| Größe | Wert |
|---|---|
| PAN-IDs im gesamten Mitschnitt | **eine** (`0x3dda`) |
| Kurzadressen | **drei**: `0x748c`, `0x7995`, `0x0000` |
| Acknowledgement-Frames | 33 824, **alle exakt 3 Byte** |

Kein fremdes Zigbee-Netz und kein Fremdgerät im Erfassungsbereich. Die
3-Byte-ACKs bestätigen unabhängig vom Dateikopf, dass die Frame Check
Sequence nicht Teil der Aufnahme ist (mit FCS wären es 5 Byte).

## 4. Aufnahmeverlust auf dem Funkkanal

Zuordnung der Kurzadressen zu den Geräten über die EUI-64 im
Sicherheitsheader:

| `wpan_src16` | `zbee_sec_src64` (Ende) | Gerät |
|---|---|---|
| `0x0000` | …25:21:17 | Koordinator (Zentrale) |
| `0x7995` | …66:cb:e4 | Bewegungsmelder |
| `0x748c` | …0e:1c:50 | Fensterkontakt **und** Erschütterungssensor |

Der Verlust wird aus Lücken im NWK-Frame-Counter des Sicherheitsheaders
bestimmt. Der Zähler ist auch ohne Netzwerkschlüssel im Klartext lesbar.

| Gerät | Frames | Retransmissions | Lücken | Verlust |
|---|---:|---:|---:|---:|
| Koordinator `0x0000` | 16 813 | 46 | 22 | 0,13 % |
| `0x7995` (Bewegungsmelder) | 1 366 | 2 | 9 | 0,65 % |
| `0x748c` (Fensterkontakt) | 411 | 7 | 3 | 0,72 % |

Zwei Vorbehalte zu diesen Zahlen:

1. Die Quote bezieht sich nur auf die **18 590 NWK-Datenframes** mit
   Sicherheitsheader, nicht auf alle 82 747 Zigbee-Frames. Für ACKs und
   Beacons gibt es keinen Zähler, ihr Verlust ist so nicht messbar.
2. Es ist eine **untere Schranke**. Gehen 256 aufeinanderfolgende Frames
   verloren oder fällt der Sniffer zwischen zwei Zählerwerten aus, bleibt
   die Lücke unentdeckt. Als Gegenprobe dient die größte Sendepause
   (Abschnitt 2).

## 5. Strukturell leere Spalten

Über alle 64 Dateien durchgehend leer:

| Spalte | Ursache |
|---|---|
| `tls_record_opaque_type` | TLS 1.3 wird nicht eingesetzt |
| `wpan_src64`, `wpan_dst64` | durchgehend Kurzadressierung; die EUI-64 steht im Sicherheitsheader (`zbee_sec_src64`) |
| `tcp_analysis_retransmission` | keine Retransmissions vorhanden; per Anzeigefilter `tcp.analysis.retransmission` gegengeprüft (ebenfalls 0) |

## 6. Verkehrszusammensetzung

| Größe | Wert |
|---|---|
| EtherType | 268 581 IPv4 · 1 664 ARP · 162 IPv6 |
| IP-Protokoll | 266 759 TCP · 1 816 UDP · 6 IGMP |
| TCP-Ports | ausschließlich 8444 (142 601) und 443 (124 158) |
| TCP-Streams je Run | 6 bis 3 142 |
| TLS-Record-Typen | 22 Handshake 36 500 · 23 AppData 59 009 · 21 Alert 7 987 · 20 CCS 8 377 |
| Pakete mit mehreren TLS-Records | 13 019 |

Die Runs mit den wenigsten Streams sind die A- und C-Bedingungen, in denen
kein lokaler API-Client lief und daher nur Port 443 auftritt.

## 7. Zeitordnung

Fünf ETH0-Dateien enthalten nicht streng monotone Zeitstempel:

| Datei | Pakete | Rückwärtsschritte | Gleichstände | größter Rücksprung |
|---|---:|---:|---:|---:|
| B-B run04 | 1 783 | 1 | 0 | −3,389 µs |
| B-D run01 | 2 530 | 1 | 0 | −0,037 µs |
| B-LONG run01 | 202 446 | 15 | 0 | −3,426 µs |
| E-M-B run04 | 3 084 | 1 | 0 | −1,482 µs |
| E-S-B run02 | 1 380 | 2 | 0 | −0,666 µs |

Die Prüfung wurde hier aus den extrahierten CSVs berechnet und liefert
dieselben Werte wie die Messung direkt am PCAP. Damit ist zugleich belegt,
dass die Nanosekunden-Auflösung durch die Extraktion unverändert erhalten
bleibt.

## 8. Bekannte Artefakte

Unter 111 874 TLS-Records trägt **einer** den Typ 25, der im Standard nicht
definiert ist. Ursache ist die bewusst abgeschaltete TCP-Desegmentierung:
an dieser Stelle beginnt ein Segment innerhalb eines Records, dessen erste
Bytes als Record-Header gelesen werden.

## 9. Gültigkeitsfenster

Der gemeinsame Zeitbereich beider Kanäle ist je Run kürzer als die
ETH0-Aufnahme. Er wird in Stufe 2, Teil A berechnet und ist dort
dokumentiert: `analysis_pipeline/prepare/notes_run_index.md`.

## Konsequenzen aus der Stufe-1-QC

### K6 — Strukturell leere Spalten von der Merkmalsbildung ausschließen
`tls_record_opaque_type`, `wpan_src64`, `wpan_dst64` und
`tcp_analysis_retransmission` sind über den gesamten Datensatz leer. Sie
bleiben in den Stufe-1-CSVs erhalten, werden im Merkmalsmanifest aber mit
`excluded_reason = structurally_empty` geführt. Erneut prüfen, sobald neue
Aufnahmen dazukommen — ob eine Spalte leer ist, ist eine Eigenschaft des
Datensatzes, nicht des Feldes.

### K7 — TLS-Record-Typen auf 20–24 einschränken
Nur im Standard definierte Typen zulassen, verworfene Zahl in die QC
schreiben (aktuell 1 von 111 874).

### K8 — Nicht-TCP-Verkehr bewusst behandeln
1 664 ARP-, 162 IPv6-, 6 IGMP- und 1 816 UDP-Pakete werden aus
TCP-basierten Merkmalen ausgeschlossen, ihre Zahl je Fenster aber als
eigene Größe geführt. So bleibt die Paketsumme je Fenster nachvollziehbar.

### K9 — `tcp_stream` von tshark übernehmen
Die Streamzuordnung stammt aus dem Dissector. Eine eigene Schlüsselung
über Portpaare wäre bei langen Aufnahmen falsch, weil Ports wiederverwendet
werden — in B-LONG ergäbe das rund 300 Streams weniger als vorhanden.

### K10 — Die 10-Sekunden-Grenze als Prüfgröße behalten
Die größte Sendepause je Run ist der empfindlichste Ausfalldetektor der
Pipeline. Überschreitet sie auf eth0 deutlich 10 s, ist der Mitschnitt zu
prüfen, bevor er ausgewertet wird.

### K11 — Frame-Counter-QC je Run statt aggregiert
Die Verlustquoten sind derzeit über alle 32 Runs summiert. Ein einzelner
schlechter Run verschwindet darin. Die Kennzahl gehört je Run in die
QC-Tabelle; die Gesamtzahl bleibt als Zusammenfassung.

### K11b — Zeitabstände nur über lückenlose Zähler bilden
Ein verlorener Frame sieht in einer Zeitdifferenz wie eine echte, viel
längere Verzögerung aus. Jede Differenz zwischen zwei Frames desselben
Knotens wird deshalb nur gebildet, wenn der Frame-Counter lückenlos ist
(siehe K24 in `analysis_pipeline/prepare/notes_api_ground_truth.md`).