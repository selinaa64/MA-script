# Analyse E-W-B-GEN run01

## Ergebnis

**Die Aufnahme ist gültig und verwendbar.** QC gesamt `OK`, alle fünf Trials `OK`, beide Kanäle vollständig. Zigbee-Anker und Long-Poll-Meldungen stimmen 1:1 überein (22 zu 22).

Der Run erfüllt seinen Zweck als Generalisierungslauf: die Halte- und Pausenzeiten sind neu und liegen bei den Pausen bewusst **außerhalb** des Wertebereichs der Trainingsruns.

## Aufnahme

- 2026-09-15, 10:57:54 bis 11:16:09 UTC
- Ethernet: 2498 Pakete über 1081,0 s, 633 560 Byte
- Zigbee: 1141 Frames über 1084,8 s
- Config B: App geschlossen, lokaler API-Client **an**

Einordnung in die B-Familie:

| | E-W-B run02 | E-W-B run03 | E-W-B-GEN run01 |
|---|---:|---:|---:|
| ETH-Pakete | 2634 | 2589 | 2498 |
| Zigbee-Frames | 1192 | 1175 | 1141 |
| 52-B-Anker | 27 | 24 | 22 |
| Pakete auf 8444 | 1860 | 1826 | 1782 |

Die Aufnahme liegt in allen vier Größen im Bereich der bestehenden B-Runs. 586,1 Byte/s auf eth0 passen in das bekannte B/D-Band von 460–606 Byte/s; Config A liegt bei 76–109 Byte/s.

## Ethernet

```text
2470 TCP, davon 1007 TLS-Records
  12 DNS, 2 NTP, 14 ARP

1185 × ACK
 956 × PSH+ACK
 126 × RST
 101 × FIN-ACK
  51 × SYN
  51 × SYN-ACK
   0 Retransmissions
```

Mittlere Paketgröße 253,6 Byte, größtes Paket 1514 Byte.

**1782 der 2498 Pakete (71 %) und 546 272 der 633 560 Byte (86 %) liegen auf Port 8444**, also auf der lokalen API-Verbindung zwischen Raspberry Pi und Controller. Der Rest verteilt sich auf 688 Pakete zur Bosch-Cloud über Port 443.

Gegenstellen außerhalb des Testnetzes:

| Adresse | Pakete |
|---|---:|
| 139.15.9.199 | 436 |
| 18.159.29.175 | 106 |
| 3.67.219.152 | 72 |
| 63.183.45.32 | 40 |
| 18.199.196.115 | 34 |
| 91.99.137.1 | 2 |

### Verbindungsmuster des API-Clients

48 der 51 SYN-Pakete gehen an `192.168.4.25:8444`. Alle 126 RST kommen von `192.168.4.1` und gehen an Port 8444, jeweils drei pro Verbindung. Der lokale Client baut also im Mittel alle 22,5 s eine neue TLS-Verbindung auf und beendet sie mit RST statt mit sauberem FIN.

Das passt zum Leerlauf-Zyklus des Long-Polls: aufeinanderfolgende leere Antworten liegen **31,31 s** auseinander (14 von 21 Abständen exakt auf diesem Wert, weitere 14 innerhalb von 0,02 s). Meldungen verkürzen den Zyklus, weil die Antwort sofort zurückkommt.

Für den P1-Angreifer ist das relevant: RST-Häufigkeit und ein festes 31,3-s-Raster sind auch ohne Entschlüsselung sichtbar und identifizieren den lokalen Client.

### K35 bestätigt: 300-s-Raster auch unter Config B

Betrachtet man nur den Cloud-Verkehr auf Port 443 in 30-s-Bins, treten drei Spitzen hervor:

| Zeit im Run | 443-Pakete im Bin |
|---:|---:|
| +180 s | 47 |
| +480 s | 50 |
| +780 s | 49 |

Abstand exakt 300 s. Damit ist das in `E-W-A/run01` gefundene Muster **nicht an Config A gebunden**, sondern ein periodischer Cloud-Kontakt des Controllers, der unabhängig vom lokalen API-Client durchläuft. Offener Punkt 174 ist damit für die Fenster-Runs erledigt; die Baselines stehen noch aus.

### Ereignisse sind auf eth0 klar sichtbar

Grundrate auf Port 8444: 1,65 Pakete/s, also rund 16,5 Pakete in 10 s. Je zugestellter Zustandsänderung werden gemessen:

```text
34–38 Pakete, 11 354–11 588 Byte
```

Der Wert ist bemerkenswert stabil. Fallen zwei Änderungen dicht zusammen, addieren sich die Blöcke (45–70 Pakete, bis 22 762 Byte im Fenster ±1/+2 s).

Ausgezählt um jedes Label in [−2, +8] s:

| Label | Pakete gesamt | davon 8444 | Byte auf 8444 |
|---|---:|---:|---:|
| T1 open | 78 | 72 | 22 892 |
| T1 close | 42 | 38 | 11 540 |
| T2 open | 80 | 74 | 23 012 |
| T2 close | 78 | 74 | 23 014 |
| T3 open | 42 | 36 | 11 418 |
| T3 close | 74 | 70 | 22 774 |
| T4 open | 78 | 38 | 11 538 |
| T4 close | 112 | 106 | 33 963 |
| T5 open | 78 | 74 | 23 012 |
| T5 close | 77 | 36 | 11 420 |

**Das ist der direkte Gegensatz zu `E-W-A/run01`**, wo dieselbe Auszählung in jedem Trial exakt der Grundrate entsprach. Unter Config B trägt der IP-Kanal das Ereignis, unter Config A nicht. Als Ablationsbefund zu RQ3 ist das Paar aus beiden Runs damit belastbar.

Die Zahlen 36 / 74 / 106 sind keine zufällige Streuung, sondern zählen die im Fenster liegenden Long-Poll-Blöcke: ein Block, zwei Blöcke, drei Blöcke.

### Nachtrag (aus der Analyse von `E-S-B/run03`): der Block allein trägt keine Information

Der Verkehr auf 8444 zerfällt in 39 klar getrennte Blöcke von je 36–38 Paketen. **Ein Leerlauf-Zyklus ohne jedes Ereignis kostet genauso viele Pakete wie eine Ereigniszustellung** — von 55 Long-Poll-Antworten in diesem Run sind 33 leer.

Unterscheidend ist der Abstand zwischen den Blöcken:

```text
Abstand vor Leerlauf-Block:  31,25 – 31,35 s (20 von 22 Werten), zweimal 32,56
Abstand vor Ereignis-Block:  5,76 / 6,48 / 9,60 / 12,30 / 12,32 / 15,81 /
                             19,58 / 23,21 / 29,37 s — und 7 Werte nahe 31,3
```

Der Leerlauf-Zyklus des Long-Polls liegt bei **31,31 s**. Eine Zustellung antwortet sofort und bricht dieses Raster. Für den passiven Angreifer heißt das:

- die Anwesenheit eines Blocks trägt keine Information
- ein Block außerhalb des 31,3-s-Rasters zeigt ein Ereignis an
- ein Ereignis erzeugt zwei Ausreißer: die Meldung und die Rückstellung 30,0 s später
- fällt ein Ereignis zufällig ans Zyklusende, ist es nicht unterscheidbar — das betrifft hier **7 von 16 Ereignisblöcken**

Der letzte Punkt ist eine Obergrenze für die Erkennbarkeit über diesen Kanal und gehört in die Diskussion. Die oben stehende Aussage „34–38 Pakete je Zustandsänderung" bleibt als Messwert richtig, taugt aber nicht als Merkmal.

## Zigbee

- 1141 Frames, 1,05 Frames/s
- Absender: `0x748c` 355, `0x0000` 170, `0x7995` 114
- MAC-Typen: 502 Bestätigungen, 435 Polls, 204 NWK-Frames
- 22 rohe 52-B-Anker, alle von `0x748c`, 0 Retransmissions, 22 eindeutig
- alle Ankerabstände zum manuellen Label ≤ 0,27 s

### Abgleich mit dem Long-Poll

Die 22 Anker entsprechen exakt den 22 nicht-leeren Long-Poll-Zustellungen. Die Zuordnung ist eindeutig, es fehlt nichts und es ist nichts doppelt.

Verzögerung vom Zigbee-Frame bis zur Zustellung an den API-Client:

```text
Median 0,115 s   Minimum −0,004 s   Maximum 0,702 s
```

Der negative Minimalwert ist der bekannte Uhrenversatz von rund 20 ms zwischen Sniffer und Aufnahmerechner, kein Kausalitätsproblem.

### Ankerzahl: 22 statt 24 — und warum das systematisch ist

Je Trial verteilen sich die Anker so:

| Trial | Anker | Muster |
|---|---:|---|
| 1 | 4 | open, Erschütterung +1,8 s, close, Rückstellung |
| 2 | 6 | open, Erschütterung +1,9 s, Rückstellung +31,9 s, close, Erschütterung +2,4 s, Rückstellung +32,5 s |
| 3 | 4 | open, close, Erschütterung +2,7 s, Rückstellung +32,8 s |
| 4 | 4 | open, close, Erschütterung +2,5 s, Rückstellung +32,6 s |
| 5 | 4 | open, Erschütterung +1,9 s, close, Rückstellung |

Zwei unabhängige Mechanismen erklären die Unterschiede:

1. **Der Erschütterungssensor hat eine Haltezeit von rund 30 s.** Ein erneutes Rütteln während einer laufenden `VIBRATION_DETECTED`-Phase erzeugt **keine** neue Meldung, sondern verschiebt nur die `NO_VIBRATION`-Rückstellung. In den Trials 1 und 5 ist die Haltezeit des Fensters kürzer als 30 s, deshalb fällt das Schließen noch in die laufende Phase und die Erschütterung beim Schließen wird nicht gemeldet. In Trial 2 (68,9 s Haltezeit) ist die Phase abgelaufen, die zweite Erschütterung wird gemeldet.
2. **In den Trials 3 und 4 hat das Öffnen gar keine Erschütterung ausgelöst**, das Schließen dagegen schon. Das ist eine Frage der Ausführung, nicht der Technik.

Mechanismus 1 ist ein Geräteverhalten und tritt in allen Runs auf. Mechanismus 2 ist eine Abweichung — und dieser Run ist davon stärker betroffen als alle bisherigen:

| Run | Trials ohne induzierte Erschütterung beim Öffnen |
|---|---|
| E-W-A run01 | 0 von 5 |
| E-W-B run02 | 1 von 5 |
| E-W-B run03 | 0 von 5 |
| E-W-D run01 | 1 von 5 |
| **E-W-B-GEN run01** | **2 von 5** |

Über alle fünf Fenster-Runs gerechnet: 21 von 25 Öffnungen lösen eine Erschütterung aus, 4 nicht. In diesem Run sind es 2 von 5.

Das ist relevant, weil es sich um den Holdout-Lauf handelt: die Klasse `window_open` enthält hier zu 40 Prozent eine Variante (nur Kontaktmeldung, keine Erschütterung), die in den Trainingsruns nur zu 10 Prozent vorkommt. Bricht die Erkennung auf diesem Run ein, ist das nicht zwangsläufig ein Generalisierungsproblem der Zeitparameter, sondern kann an dieser Verschiebung liegen. Beim Auswerten getrennt betrachten.

Für die Merkmalsbildung folgt daraus: **die Zahl der Frames pro Ereignis ist keine Konstante.** Sie hängt von der Haltezeit und von der Ausführung ab. Ein Merkmal „Anzahl Datenframes im Fenster" trennt `open` und `close` deshalb nicht zuverlässig; die zeitliche Struktur (Abstand rund 2 s zwischen Kontakt und Erschütterung, rund 30 s bis zur Rückstellung) ist die stabilere Größe.

## Hold- und Gap-Zeiten

| Trial | Hold geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 11 s | 12,579 s | +1,58 s |
| 2 | 67 s | 68,851 s | +1,85 s |
| 3 | 36 s | 37,718 s | +1,72 s |
| 4 | 93 s | 94,530 s | +1,53 s |
| 5 | 18 s | 19,492 s | +1,49 s |

| Gap | geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 72 s | 73,209 s | +1,21 s |
| 2 | 168 s | 169,801 s | +1,80 s |
| 3 | 78 s | 79,810 s | +1,81 s |
| 4 | 185 s | 186,977 s | +1,98 s |

Alle Abweichungen liegen zwischen +1,2 und +2,0 s und gehen auf die manuelle Auslösung zurück. Der Versatz ist einseitig positiv, also systematisch — die Handlung erfolgt stets etwas nach dem Sollzeitpunkt.

### Lage gegenüber den Trainingsruns

| | Trainingsruns (E-W-B/D) | GEN run01 |
|---|---|---|
| Haltezeiten | 5, 15, 28, 40, 120 s | 11, 18, 36, 67, 93 s |
| Pausen | 90–152 s | 72, 78, 168, 185 s |

Die Haltezeiten sind neu, liegen aber **innerhalb** des trainierten Bereichs — das prüft Interpolation. Die Pausen liegen bei zwei Werten **unterhalb** (72 s, 78 s) und bei zwei Werten **oberhalb** (168 s, 185 s) des trainierten Bereichs — das prüft Extrapolation.

Das ist beim Auswerten zu berücksichtigen: ein Einbruch der Erkennungsleistung auf diesem Run bedeutet für haltezeitabhängige Merkmale etwas anderes (echte Generalisierungslücke) als für pausenabhängige Merkmale (Extrapolation über den Trainingsbereich hinaus, erwartbar schwächer).

Ergänzend: **Trial 1 liegt mit 12,58 s Haltezeit direkt an der Untergrenze des gewählten Fensterbands (≥ 12 s).** Bei der kürzesten zulässigen Fenstergröße fallen `window_open` und `window_close` dieses Trials in dasselbe Fenster. Der Trial eignet sich damit als Härtefall für die Fenstergrößenentscheidung.

## Capture / QC

- `qc.csv`: `E-W-B-GEN,1,2498,1141,22,1782,OK,NA,OK` — **Gesamt-QC `OK`**
- alle fünf `window_trial_qc`-Zeilen `OK` in Label, Anker und Coverage
- Zigbee-Nachlauf nach dem letzten Close: **278,5 s**
- Synchronität: Paketspannen 1081,0 s (Ethernet) gegen 1084,8 s (Zigbee), Differenz 3,81 s bei 15 s Toleranz
- 1782 Pakete auf 8444 — korrekt für Config B, der lokale API-Client lief

## Schlussfolgerung

1. **Der Run ist gültig** und kann als Generalisierungslauf verwendet werden. Er darf nicht ins Training einfließen.
2. **Das Ablationspaar steht.** `E-W-A/run01` (kein IP-Signal) gegen `E-W-B-GEN/run01` (Long-Poll-Blöcke außerhalb des 31,3-s-Rasters) beantwortet RQ3 für den Fensterkontakt an einem Beispiel mit sauberer QC auf beiden Seiten. Merkmal ist der Blockabstand, nicht die Blockgröße — siehe Nachtrag oben.
3. **Die 1:1-Übereinstimmung von 22 Zigbee-Ankern und 22 Long-Poll-Zustellungen** belegt, dass die Ground Truth für diesen Run vollständig ist. Die Verzögerung von median 0,115 s bestätigt den bisherigen Wert.
4. **Die variable Ankerzahl je Ereignis gehört in die Merkmalsdiskussion.** Die 30-s-Haltezeit des Erschütterungssensors koppelt die Zahl der Frames an die Haltezeit des Fensters — ein reines Zählmerkmal ist deshalb ungeeignet.
5. **Beim Auswerten den Extrapolationsanteil der Pausen benennen**, sonst wird ein erwartbarer Effekt als Generalisierungsversagen gelesen.
6. **Einzige echte Abweichung: zwei von fünf Öffnungen ohne induzierte Erschütterung** (sonst 2 von 20). Technisch unkritisch, aber eine Verschiebung der Klassenzusammensetzung im Holdout-Lauf. Entweder beim Auswerten separat ausweisen oder — falls ein zweiter GEN-Lauf ohnehin geplant ist — dort auf gleichmäßige Ausführung achten.
