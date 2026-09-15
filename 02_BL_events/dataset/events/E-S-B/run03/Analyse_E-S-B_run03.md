# Analyse E-S-B run03

## Ergebnis

**Ja, der Run hat wie erwartet funktioniert.** QC gesamt `OK`, beide Kanäle vollständig, alle fünf Erschütterungen erfasst, Ground Truth 10 zu 10 vollständig, keine Retransmissions.

Eine einzige Abweichung, technisch unkritisch: in Trial 3 dauerte die Erschütterungsphase 32,75 s statt der sonst exakten 30,0 s — die Bewegung wurde dort ein zweites Mal ausgelöst.

Ein neuer Befund geht über diesen Run hinaus und korrigiert eine Aussage aus der Analyse von `E-W-B-GEN/run01`: **die Paketblöcke auf Port 8444 sind kein Ereignissignal, ihr zeitlicher Abstand schon.** Siehe unten.

## Aufnahme

- 2026-09-15, 11:33:31 bis 11:43:42 UTC
- Ethernet: 1305 Pakete über 600,0 s, 326 241 Byte, 543,7 Byte/s
- Zigbee: 605 Frames über 601,4 s
- Config B: App geschlossen, lokaler API-Client an
- Nachlauf nach der letzten Erschütterung: 205,0 s (Zigbee), 211,2 s bis `capture_end`

Vergleich mit dem Vorgängerlauf:

| | E-S-B run02 | E-S-B run03 |
|---|---:|---:|
| ETH-Pakete | 1380 | 1305 |
| Zigbee-Frames | 600 | 605 |
| 52-B-Anker | 10 | 10 |
| Pakete auf 8444 | 856 | 896 |

## Zigbee

- 605 Frames, 1,01 Frames/s
- Absender: `0x748c` 188, `0x0000` 94, `0x7995` 60
- MAC-Typen: 263 Bestätigungen, 233 Polls, 109 NWK-Frames
- **10 rohe 52-B-Anker**, exakt zwei je Trial — Auslösung und Rückstellung
- 0 Retransmissions

| Trial | Auslösung nach Label | Rückstellung nach Auslösung |
|---|---:|---:|
| 1 | +1,419 s | 30,019 s |
| 2 | +3,233 s | 30,003 s |
| 3 | +0,093 s | **32,751 s** |
| 4 | +2,964 s | 30,013 s |
| 5 | +2,029 s | 30,002 s |

### Trial 3: die einzige Abweichung

Die Haltezeit des Erschütterungssensors beträgt sehr genau 30,0 s — in `run02` liegen alle fünf Werte zwischen 30,002 und 30,018 s, in diesem Run vier von fünf ebenso. Trial 3 fällt mit 32,751 s heraus.

Die Erklärung ist der bekannte Mechanismus: erneutes Rütteln in laufender Phase erzeugt keine neue Meldung, sondern startet den 30-s-Timer neu. Aus 32,751 s folgt eine zweite, nicht gemeldete Auslösung bei **+2,79 s** nach dem Label. Die Erschütterung wurde dort also etwas länger oder in zwei Schüben ausgeführt.

Für den Datensatz ist das unkritisch — das Ereignis ist vollständig erfasst, nur die Dauer weicht ab. Es zeigt aber erneut, dass die Dauer der Erschütterungsphase ein Merkmal der Ausführung ist und nicht des Ereignistyps.

### Versatz zwischen Label und Auslösung

Der Abstand vom manuellen Label bis zum ersten Zigbee-Frame liegt zwischen +0,09 s und +3,23 s, Spanne 3,14 s. Der Vorgängerlauf zeigt dasselbe Bild (+0,21 bis +3,11 s, Spanne 2,90 s). Das ist also **normal für Erschütterungs-Runs** und kein Fehler dieses Laufs.

Ursache ist die Auslöseschwelle: das Label markiert den Beginn der Bewegung, der Sensor meldet erst, wenn die Schwelle überschritten ist.

**Konsequenz für die Fensterbildung:** bei `E-S`-Runs darf das Label nicht als Zeitanker verwendet werden. Bei Fenster-Runs liegt die Kontaktmeldung innerhalb von 0,27 s am Label, hier bis zu 3,2 s daneben. Die Fenster müssen am Zigbee-Anker ausgerichtet werden, sonst wandert der Ereignisbeginn um bis zu 3 s innerhalb des Fensters.

## Ethernet

```text
1287 TCP, davon 523 TLS-Records
   8 DNS, 2 NTP, 8 ARP

622 × ACK
497 × PSH+ACK
 64 × RST
 52 × FIN-ACK
 26 × SYN
 26 × SYN-ACK
  0 Retransmissions
```

Mittlere Paketgröße 250,0 Byte, größtes Paket 1514 Byte.
**896 Pakete (68,7 %) und 273 444 Byte (83,8 %) auf Port 8444.** 24 der 26 SYN gehen an `192.168.4.25:8444`, alle 64 RST kommen vom Raspberry Pi an Port 8444. Das entspricht dem in `E-W-B-GEN/run01` beschriebenen Verbindungsmuster des lokalen Clients.

Gegenstellen außerhalb des Testnetzes: 139.15.9.199 (241), 18.199.196.115 (62), 18.159.29.175 (58), 63.183.45.32 (22), 3.73.110.61 (8), 91.99.137.1 (2).

543,7 Byte/s liegen im bekannten B/D-Band von 460–606 Byte/s.

### K35 ein drittes Mal bestätigt

Nur Port 443, 30-s-Bins: Spitzen bei +150 s (47 Pakete) und +450 s (53 Pakete), Abstand exakt 300 s. Das periodische Cloud-Raster tritt damit in Config A, in Config B mit Fensterereignissen und jetzt auch in Config B mit Erschütterungsereignissen auf. Es ist ein Hintergrundmuster des Controllers.

## Der Long-Poll-Kanal: Korrektur zur GEN-Analyse

Der Verkehr auf Port 8444 zerfällt in klar getrennte Blöcke (Lücke > 2 s). In diesem Run sind es 21 Blöcke bei 25 Long-Poll-Antworten, davon **15 leer**.

```text
Blockgrößen: 38 Pakete (14×), 36 (4×), 74 (2×), 72 (1×)
```

Die großen Blöcke sind zwei verschmolzene Zyklen. **Ein Leerlauf-Zyklus ohne jedes Ereignis kostet genauso viele Pakete wie eine Ereigniszustellung.**

| Blockbeginn | Pakete | Abstand zum vorigen | Inhalt |
|---:|---:|---:|---|
| +15,95 s | 38 | – | leer |
| +47,27 s | 38 | 31,31 s | leer |
| +51,12 s | 36 | **3,86 s** | VIBRATION_DETECTED |
| +81,14 s | 38 | 30,01 s | NO_VIBRATION |
| +112,44 s | 38 | 31,30 s | leer |
| +143,75 s | 72 | 31,32 s | VIBRATION_DETECTED |
| +175,48 s | 38 | 31,73 s | NO_VIBRATION |
| +206,79 s | 74 | 31,31 s | VIBRATION_DETECTED |
| +241,35 s | 74 | 34,55 s | NO_VIBRATION |
| +274,02 s | 38 | 32,68 s | leer |
| +305,33 s | 38 | 31,31 s | leer |
| +325,96 s | 36 | **20,63 s** | VIBRATION_DETECTED |
| +355,96 s | 38 | 30,01 s | NO_VIBRATION |
| +387,27 s | 38 | 31,31 s | leer |
| +402,68 s | 36 | **15,41 s** | VIBRATION_DETECTED |
| +432,67 s | 38 | 30,00 s | NO_VIBRATION |
| +463,98 s | 38 | 31,31 s | leer |
| +495,29 s | 36 | 31,31 s | leer |
| +526,60 s | 38 | 31,31 s | leer |
| +557,92 s | 38 | 31,32 s | leer |
| +589,23 s | 38 | 31,32 s | leer |

**Der Leerlauf-Zyklus beträgt exakt 31,31 s.** Eine Zustellung antwortet sofort und bricht das Raster: die Abstände 3,86 s, 20,63 s und 15,41 s sind Ereignisse, ebenso die Rückstellungen bei 30,00–30,01 s.

Nachgerechnet für `E-W-B-GEN/run01` (39 Blöcke):

```text
Abstand vor Leerlauf-Block:  31,25 – 31,35 s (20 von 22 Werten), zweimal 32,56
Abstand vor Ereignis-Block:  5,76 / 6,48 / 9,60 / 12,30 / 12,32 / 15,81 /
                             19,58 / 23,21 / 29,37 s — und 7 Werte nahe 31,3
```

**Damit ist die Aussage aus der GEN-Analyse zu präzisieren.** Dort steht, jede Zustandsänderung koste 34–38 Pakete. Das stimmt, ist aber nicht das Unterscheidungsmerkmal: ein leerer Zyklus kostet dasselbe. Unterscheidend ist der **Abstand zwischen den Blöcken**. Für den passiven Angreifer heißt das:

- die reine Anwesenheit eines Blocks trägt keine Information
- ein Block, der nicht auf dem 31,3-s-Raster liegt, zeigt ein Ereignis an
- ein Ereignis erzeugt zwei solche Ausreißer: die Meldung und die Rückstellung 30,0 s später
- fällt ein Ereignis zufällig ans Ende eines Zyklus, ist es nicht unterscheidbar — in der GEN-Aufnahme trifft das auf 7 von 16 Ereignisblöcken zu

Das letzte Punkt ist die Obergrenze für die Erkennbarkeit über diesen Kanal und gehört in die Diskussion.

## Ground Truth

10 Zigbee-Anker, 10 nicht-leere Long-Poll-Zustellungen, eindeutig zuordenbar. Nichts fehlt, nichts doppelt.

Verzögerung Zigbee-Frame → Zustellung:

```text
Minimum 0,054 s   Median 0,111 s   Maximum 0,160 s
```

Deckt sich mit dem bisherigen Wert (Median 0,110 s) und ist enger als in den Fenster-Runs, weil hier kein einziger Ausreißer auftritt.

## Gap-Zeiten

| Gap | geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 90 s | 92,565 s | +2,57 s |
| 2 | 65 s | 67,698 s | +2,70 s |
| 3 | 110 s | 113,071 s | +3,07 s |
| 4 | 75 s | 77,669 s | +2,67 s |

Alle Abweichungen einseitig positiv, zwischen +2,57 und +3,07 s. Der Versatz ist etwas größer als bei den Fenster-Runs (+1,2 bis +2,0 s), was zum größeren Auslöseversatz der Erschütterung passt — die Ausführung dauert länger als ein Fenstergriff.

## Capture / QC

- `qc.csv`: `E-S-B,3,1305,605,10,896,NA,NA,OK` — **Gesamt-QC `OK`**
- `window_trial_qc` und `motion_trial_qc` sind `NA`, korrekt für einen Erschütterungslauf
- Synchronität: Paketspannen 600,0 s (Ethernet) gegen 601,4 s (Zigbee), Differenz 1,40 s bei 15 s Toleranz
- 896 Pakete auf 8444 — korrekt für Config B

## Schlussfolgerung

1. **Der Run ist gültig und verwendbar.** Keine offenen Punkte auf technischer Seite.
2. **Trial 3 ist als längere Erschütterung zu vermerken** (32,75 s statt 30,0 s), aber nicht auszuschließen.
3. **Bei `E-S`-Runs muss das Fenster am Zigbee-Anker ausgerichtet werden, nicht am Label** — der Versatz beträgt bis zu 3,2 s und ist in beiden Runs gleich groß. Das ist ein Unterschied zu den Fenster-Runs und gehört in die Aufbereitung.
4. **Die Merkmalsaussage zum Long-Poll-Kanal ist zu korrigieren:** nicht die Blockgröße, sondern der Abstand zum 31,3-s-Raster trennt Ereignis von Leerlauf. Die Analyse von `E-W-B-GEN/run01` ist entsprechend ergänzt worden.
5. **K35 gilt kanalübergreifend.** Drei Runs, drei Konfigurationen, dasselbe 300-s-Raster auf Port 443.
