# nodes metadaten
## allgemein
- SnapLen
  - Snap Length, or snapshot length is the amount of data for each frame that is actually captured by the network capturing tool and stored into the CaptureFile. --> https://wiki.wireshark.org/SnapLen
  -  zigbee: spanlen 255 (max frame größe für IEEE 802.15.4 ist 127B) --> Grenze doppelt so hoch also nichts abgeschnitten
  -  eth0: not set, dh 1518B Ethernet --> keine Grenze, nichts abgeschnitten 
-  strict_time_order — sind die Zeitstempel streng aufsteigend?

   - capinfos läuft die Datei durch und prüft, ob jeder Zeitstempel größer als der vorherige ist. „Streng" ist wörtlich gemeint: zwei gleiche Zeitstempel genügen schon für ein False.

## QC der Aufnahmen: Zeitordnung und Zeitabdeckung
#TODO: werte anpassen, wenn alle aufnahmen da sind

Grundlage: `capture_meta.csv` (64 Dateien), Nachmessung mit
`tshark -e frame.time_epoch` und `Decimal`.

### 1. Zeitordnung der Pakete

`strict_time_order = False` in 5 von 64 Dateien — ausschließlich ETH0,
kein einziger Zigbee-Mitschnitt.

| Bedingung | Run | Kanal | Pakete | Rückwärtsschritte | gleiche Zeitstempel | größter Rücksprung |
|---|---|---|---:|---:|---:|---:|
| B-B | run04 | ETH0 | 1 783 | 1 | 0 | −3,389 µs |
| B-D | run01 | ETH0 | 2 530 | 1 | 0 | −0,037 µs |
| B-LONG | run01 | ETH0 | 202 446 | 15 | 0 | −3,426 µs |
| E-M-B | run04 | ETH0 | 3 084 | 1 | 0 | −1,482 µs |
| E-S-B | run02 | ETH0 | 1 380 | 2 | 0 | −0,666 µs |

Kein einziger Gleichstand — es sind echte, aber sehr kleine Rücksprünge.
Alle liegen unter 3,5 µs. B-LONG hat 15 Fälle auf 202 446 Pakete
(einer je 13 500) über 24 Stunden Aufnahmedauer.

Zum Vergleich die kleinsten ausgewerteten Zeitskalen: Zigbee-Poll 7,5 s,
Long-Poll-Zyklus 31 s, Cross-Layer-Verzögerung 12–24 ms. Die Abweichungen
liegen damit sechs Größenordnungen darunter.

Ursache sind mit hoher Wahrscheinlichkeit Zeitstempel, die der Kernel
für gebündelt aus dem Treiber geholte Pakete leicht versetzt vergibt.

### 2. Zeitabdeckung der beiden Kanäle

ETH0 und Zigbee wurden von getrennten Prozessen mitgeschnitten und decken
deshalb nicht exakt denselben Zeitraum ab.

| Versatz Zigbee − ETH0 | min | max |
|---|---:|---:|
| Startzeitpunkt | −5,01 s | +5,94 s |
| Endzeitpunkt | −4,54 s | +11,85 s |

In **20 von 32 Runs** endet der Zigbee-Mitschnitt früher als der
ETH0-Mitschnitt, im Extremfall 4,54 s (B-A/run01).

Der gemeinsame Zeitbereich beider Kanäle ist entsprechend kürzer als die
ETH0-Aufnahme. Der Verlust beträgt 0,0 bis 7,5 s je Run; das Maximum ist
E-M-B/run01 mit 7,5 s von 1317 s, also 0,6 %. Bei B-A/run02, B-C/run01,
E-S-B/run01 und E-S-D/run01 ist der Verlust exakt null.

### 3. Liegen Ereignisse außerhalb des gemeinsamen Fensters?

Gegenprobe direkt aus den PCAPs: erster und letzter Paketzeitstempel je
Kanal, verglichen mit allen Ereigniszeitpunkten aus den `labels.csv`.
Keine Zeitzonenannahme nötig, da beides in Epoch-Sekunden vorliegt.

| Prüfung | Ergebnis |
|---|---:|
| gelabelte Ereignisse gesamt | 141 |
| außerhalb des gemeinsamen Fensters | **0** |
| näher als 15 s an einem Fensterrand | **0** |

Die unterschiedliche Zeitabdeckung ist für den vorhandenen Datensatz
damit folgenlos.



## Konsequenzen für die weiteren Pipeline-Schritte

### K1 — Vor jeder Zeitdifferenz nach Zeitstempel sortieren

Aus Befund 1. Die Dateireihenfolge der Pakete ist in 5 Aufnahmen nicht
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

Aus Befund 2. Für jeden Run gilt:

    gueltig_von  = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
    gueltig_bis  = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel)

Dieses Fenster wird in Stufe 2 als zwei Spalten je Run geführt und in der
QC ausgegeben. Alle Fenster für Ereignisse und für die Nullverteilung
werden darauf beschnitten.

Aktueller Stand: 0 von 141 Ereignissen liegen außerhalb — die Prüfung
korrigiert also nichts, sondern belegt, dass nichts zu korrigieren ist.
Sie bleibt trotzdem in der Pipeline, weil sie bei künftigen Aufnahmen
greifen muss und weil das Fenster für die Nullverteilung ohnehin
gebraucht wird.

### K4 — Nullverteilung auf den gemeinsamen Bereich beziehen

Wenn Baseline-Fenster als Negativbeispiele gezogen werden, darf die
Grundgesamtheit nicht die ETH0-Dauer sein, sondern der gemeinsame
Bereich. Sonst entstehen Fenster ohne Zigbee-Abdeckung, in denen
zigbee-basierte Merkmale strukturell leer sind — das Modell würde
„kein Zigbee-Frame" als Signal lernen, obwohl es ein Aufnahmeartefakt ist.

Betroffene Runlängen: 0,0–7,5 s Abzug je Run, bei B-LONG 1,9 s von
86 400 s.

### K5 — Für künftige Aufnahmen: Sniffer-Start und -Stopp koppeln

Der Versatz von bis zu 5,9 s beim Start und 11,9 s beim Ende entsteht,
weil beide Mitschnitte unabhängig gestartet und beendet werden.
Im Aufnahmeskript sollte der Zigbee-Sniffer vor dem ETH0-Sniffer
gestartet und nach ihm beendet werden, damit der Zigbee-Kanal den
ETH0-Kanal immer vollständig überdeckt.

Keine Konsequenz für die vorhandenen Daten, nur für neue Aufnahmen.

### Keine Konsequenz

- Die Rücksprünge selbst müssen nicht korrigiert oder gefiltert werden.
  Sortieren genügt; die Größenordnung ist irrelevant.
- Es müssen keine Aufnahmen verworfen oder wiederholt werden.
- Ereignisse müssen aktuell nicht abstinent behandelt werden.