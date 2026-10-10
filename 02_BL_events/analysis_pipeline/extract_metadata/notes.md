# nodes metadaten

> **Archivnotiz (Stand 32 Runs / 64 Dateien).** Nicht aktuell und keine
> Thesis-Quelle. Maßgeblich sind `pipeline_output/extracted/metadata/capture_meta.csv`,
> `check_capture_meta.py`, `helper_analysis.py` und `docs/selina_notes_pipeline.md`
> (Schritt 0). Insbesondere: Snaplen eth0 ist im Dateikopf „(not set)“, je
> Schnittstelle (IDB) 262144 Byte, nicht 1518 Byte.

## allgemein
- SnapLen
  - Snap Length, or snapshot length is the amount of data for each frame that is actually captured by the network capturing tool and stored into the CaptureFile. --> https://wiki.wireshark.org/SnapLen
  -  zigbee: spanlen 255 (max frame größe für IEEE 802.15.4 ist 127B) --> Grenze doppelt so hoch also nichts abgeschnitten
  -  eth0: not set, dh 1518B Ethernet --> keine Grenze, nichts abgeschnitten 
-  strict_time_order — sind die Zeitstempel streng aufsteigend?

   - capinfos läuft die Datei durch und prüft, ob jeder Zeitstempel größer als der vorherige ist. „Streng" ist wörtlich gemeint: zwei gleiche Zeitstempel genügen schon für ein False.

## QC der Aufnahmen (Stufe 0)
#TODO: werte anpassen, wenn alle aufnahmen da sind

Grundlage: `capture_meta.csv` (64 Dateien), erzeugt mit
`extract_fields/extract_metadata.py`, ausgewertet mit
`analysis_pipeline/extract_metadata/helper_analysis.py`.

> **Arbeitsteilung der Notizdateien.** Diese Datei enthält nur, was aus
> `capture_meta.csv` selbst folgt: Aufnahmeformate, Snaplen, Zeitordnung als
> capinfos-Spalte, und die daraus abgeleiteten Konsequenzen K1–K5.
> Die Zahlen im Einzelnen stehen dort, wo sie gemessen werden:
> - Zeitordnung je Datei → `analysis_pipeline/extract_fields/notes.md`, Abschnitt 7
> - Gültigkeitsfenster und Verlust je Run → `analysis_pipeline/prepare/notes_run_index.md`

### 1. Aufnahmeformate

| Kanal | Format | Zeitauflösung | Snaplen | Linktyp |
|---|---|---|---:|---|
| ETH0 | PCAPNG | Nanosekunden (`if_tsresol = 9`) | 262 144 | 1 (Ethernet) |
| ZIGBEE | klassisches PCAP | Mikrosekunden | 255 | 230 (IEEE802_15_4_NOFCS) |

Die beiden Kanäle haben unterschiedliche Zeitauflösung. Für Vergleiche
zwischen den Kanälen ist die gröbere Auflösung maßgeblich, also
Mikrosekunden — was gegenüber den ausgewerteten Zeitskalen (kleinste:
Cross-Layer-Verzögerung 12–24 ms) unkritisch ist.

Der Linktyp `IEEE802_15_4_NOFCS` sagt bereits im Dateikopf, dass keine
Frame Check Sequence gespeichert ist. Unabhängig davon belegen es die
3-Byte-Acknowledgements (siehe `extract_fields/notes.md`, Abschnitt 3).

### 2. Zeitordnung der Pakete

`strict_time_order = False` in **5 von 64 Dateien** — ausschließlich ETH0,
kein einziger Zigbee-Mitschnitt.

Kein einziger Gleichstand; es sind echte, aber sehr kleine Rücksprünge,
alle unter 3,5 µs. B-LONG hat 15 Fälle auf 202 446 Pakete (einer je 13 500)
über 24 Stunden Aufnahmedauer.

Zum Vergleich die kleinsten ausgewerteten Zeitskalen: Zigbee-Poll 7,5 s,
Long-Poll-Zyklus 31 s, Cross-Layer-Verzögerung 12–24 ms. Die Abweichungen
liegen damit sechs Größenordnungen darunter.

Ursache sind mit hoher Wahrscheinlichkeit Zeitstempel, die der Kernel
für gebündelt aus dem Treiber geholte Pakete leicht versetzt vergibt.

*Die Tabelle je betroffener Datei steht in `extract_fields/notes.md`,
Abschnitt 7 — dort ist sie aus den extrahierten CSVs nachgerechnet.*

### 3. Zeitabdeckung der beiden Kanäle

ETH0 und Zigbee wurden von getrennten Prozessen mitgeschnitten und decken
deshalb nicht exakt denselben Zeitraum ab. Daraus folgt das
Gültigkeitsfenster je Run.

*Zahlen und Konsequenzen: `analysis_pipeline/prepare/notes_run_index.md`.*

## Konsequenzen für die weiteren Pipeline-Schritte

### K1 — Vor jeder Zeitdifferenz nach Zeitstempel sortieren

Aus Befund 2. Die Dateireihenfolge der Pakete ist in 5 Aufnahmen nicht
streng monoton. Ohne Sortierung entstehen negative Interarrival-Zeiten,
die Minimum und Mittelwert verzerren, und „letztes Paket vor dem
Ereignis" kann das falsche Paket treffen.

Umsetzung in Stufe 2: nach dem Einlesen jeder Paket-CSV
`sort_values("frame_time_epoch", kind="stable")`, danach erst IAT und
Fensterzuordnung.

Betrifft: alle Kanäle, nicht nur die fünf auffälligen Dateien — die
Sortierung ist billig und macht das Verhalten unabhängig von der Datei.

### K2 — Zeitstempel nicht als float führen

Der Rücksprung von 37 ns in B-D/run01 war in einer float-basierten
Messung als „gleicher Zeitstempel" erschienen. `float64` hat bei
Epoch-Werten um 1,79·10⁹ nur noch etwa 100 ns Auflösung, die ETH0-Daten
sind aber nanosekundengenau.

Umsetzung: `frame_time_epoch` als Text einlesen und in Integer-Nanosekunden
umrechnen, oder mit `Decimal` arbeiten. Für pandas ist
`pd.to_datetime(..., unit=None)` mit datetime64[ns] ebenfalls exakt.

### K3 — Gültigkeitsfenster je Run mitführen

Aus Befund 3. Für jeden Run gilt:

    gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
    gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel)

Umgesetzt in Stufe 2, Teil A (`prepare/build_run_index.py`). Alle Fenster
für Ereignisse und für die Nullverteilung werden darauf beschnitten.

### K4 — Nullverteilung auf den gemeinsamen Bereich beziehen

Wenn Baseline-Fenster als Negativbeispiele gezogen werden, darf die
Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame
Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen
zigbee-basierte Merkmale strukturell leer sind — das Modell würde
„kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

### K5 — Für künftige Aufnahmen: Sniffer-Start und -Stopp koppeln

Der Versatz beim Start und beim Ende entsteht, weil beide Mitschnitte
unabhängig gestartet und beendet werden. Im Aufnahmeskript sollte der
Zigbee-Sniffer vor dem ETH0-Sniffer gestartet und nach ihm beendet werden,
damit der Zigbee-Kanal den ETH0-Kanal immer vollständig überdeckt.

Keine Konsequenz für die vorhandenen Daten, nur für neue Aufnahmen.

### Keine Konsequenz

- Die Rücksprünge selbst müssen nicht korrigiert oder gefiltert werden.
  Sortieren genügt; die Größenordnung ist irrelevant.
- Es müssen keine Aufnahmen verworfen oder wiederholt werden.
- Ereignisse müssen aktuell nicht abstinent behandelt werden.
