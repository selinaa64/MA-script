# Analyse E-M-C run01

## Ergebnis

**Ja, alles wie erwartet.** QC gesamt `OK`, alle fünf Trials `OK`, 10 Eventanker — genau zwei je Auslösung, alle vom Bewegungsmelder `0x7995`. Keine Retransmissions, 0 Pakete auf Port 8444, Nachlauf 565 s.

Die Bewegungszeile ist damit in der C-Spalte gefüllt.

Zwei Befunde bestätigen unabhängig, was heute in `E-W-C run01` gefunden wurde: der **20-Sekunden-Takt der geöffneten App** und die Tatsache, dass **Ereignisse in Config C auf dem IP-Kanal sichtbar sind** — hier 5 von 5.

## Aufnahme

- 2026-09-15, 14:12:24 bis 14:37:39 UTC
- Ethernet: 2180 Pakete über 1501,1 s, 378 385 Byte, 252,1 Byte/s
- Zigbee: 1261 Frames über 1506,1 s
- Config C: App **offen**, lokaler API-Client **aus**
- Nachlauf nach der letzten Bewegung: 565,3 s

### Zum Gap-Plan

Der Run ist mit dem unveränderten Skript gestartet worden und hat deshalb die **konstanten 220-s-Pausen**. Sein zeitgleicher Partner ist damit `E-M-D run01` (ebenfalls 220 konstant), nicht `run02`.

Für die Client-Ablation ist das die bestmögliche Paarung — identische Zeiten auf beiden Seiten:

| | E-M-C run01 (dieser Run) | E-M-D run01 (Partner) |
|---|---:|---:|
| App | offen | offen |
| API-Client | **aus** | **an** |
| ETH-Pakete | 2180 | 3824 |
| Pakete auf 8444 | **0** | 1740 |
| Zigbee-Frames | 1261 | 1138 |

Der Unterschied von 1644 ETH-Paketen entspricht fast genau dem 8444-Verkehr des Partners. Der API-Client ist also additiv — er ersetzt nichts, sondern kommt obendrauf.

## Zigbee

- 1261 Frames, 0,84 Frames/s
- Absender: `0x7995` 267, `0x0000` 248, `0x748c` 213
- MAC-Typen: 533 Bestätigungen, 428 Polls, 300 NWK-Frames
- **10 rohe 52-B-Anker**, alle von `0x7995`, exakt zwei je Trial
- 0 Retransmissions

| Trial | erster Anker | zweiter Anker | Abstand im Paar |
|---|---:|---:|---:|
| 1 | −0,674 s | +3,181 s | **3,854 s** |
| 2 | −0,417 s | +3,424 s | **3,841 s** |
| 3 | −0,202 s | +3,623 s | **3,825 s** |
| 4 | −0,102 s | +3,680 s | **3,782 s** |
| 5 | +0,142 s | +4,000 s | **3,857 s** |

Der Paarabstand liegt zwischen 3,782 und 3,857 s und damit vollständig im bekannten Band von 3,774 bis 3,887 s (K27). Das ist der stabilste Wert im ganzen Datensatz — der Bewegungsmelder meldet reproduzierbar zwei Frames in knapp vier Sekunden Abstand.

Die Label-Genauigkeit ist besser als beim Partnerlauf:

| | Abweichung Label ↔ Anker |
|---|---|
| **E-M-C run01** | −0,674 bis +0,142 s |
| E-M-D run02 | −1,785 bis +1,833 s |

## Ethernet

```text
2074 TCP, davon 1136 TLS-Records — alle auf Port 443
  20 DNS, 2 NTP, 84 ARP

1131 × PSH+ACK
 923 × ACK
  10 × FIN-ACK
   5 × SYN
   5 × SYN-ACK
   0 Retransmissions
```

Mittlere Paketgröße 173,6 Byte, größtes Paket 1466 Byte.
**0 Pakete auf Port 8444** — korrekt für Config C.

Gegenstellen: 63.183.45.32 (1147), 139.15.9.199 (604), 18.159.29.175 (148), 3.73.110.61 (98), 18.199.196.115 (77), 192.168.4.1 (20), 91.99.137.1 (2).

252,1 Byte/s reiht sich neben `E-W-C run01` mit 279,9 Byte/s ein — beide Config C, beide deutlich über Config A (76 Byte/s) und deutlich unter Config B (586 Byte/s).

### K45 unabhängig bestätigt: der App-Takt liegt bei 20,1 s

Der Verkehr zu `63.183.45.32` zerfällt in 76 Blöcke. Ohne Ereignis:

```text
Abstand:  min 20,07 s   Median 20,14 s   p95 20,25 s   max 20,25 s
Groesse:  10 bis 16 Pakete, Median 15, p95 15
```

67 von 71 Leerlauf-Abständen runden auf 20 s. In `E-W-C run01` lag derselbe Wert bei 20,15 s — zwei unabhängige Runs, praktisch identisch. Der Takt ist damit eine Eigenschaft der geöffneten App und kein Zufall eines einzelnen Laufs.

### Alle fünf Bewegungen sind auf dem IP-Kanal sichtbar

Und zwar über **zwei verschiedene Mechanismen**, je nachdem wann das Ereignis im 20-s-Zyklus liegt:

| Trial | Block nahe dem Label | Pakete | Byte | Abstand | Mechanismus |
|---|---:|---:|---:|---:|---|
| 1 | −1,10 s | **33** | 6640 | 20,20 s | Block vergrößert |
| 2 | −2,45 s | **26** | 6037 | 20,13 s | Block vergrößert |
| 3 | −1,79 s | **25** | 5940 | 20,12 s | Block vergrößert |
| 4 | −1,23 s | **29** | 6363 | 20,21 s | Block vergrößert |
| 5 | +0,01 s | 14 | 3234 | **3,56 s** | zusätzlicher Block |

**Kein einziger ereignisferner Block überschreitet 16 Pakete** — die Werte 25 bis 33 sind eindeutig.

Die Erklärung für die zwei Mechanismen: fällt die Bewegung in einen gerade laufenden Austausch, werden die Daten an diesen angehängt und der Block wird größer, bleibt aber auf dem 20-s-Raster. Fällt sie in eine Lücke, öffnet die App einen zusätzlichen Austausch — dann bleibt die Blockgröße normal, aber der Abstand bricht das Raster.

In Trial 5 ist genau das zu sehen: ein regulärer Block bei −3,55 s mit 14 Paketen, und 3,56 s später ein zweiter mit 14 Paketen.

Dass die vergrößerten Blöcke **vor** dem Label beginnen (−1,1 bis −2,5 s), ist kein Widerspruch. Das Label wird nach der Handlung von Hand gesetzt, und ein Block umfasst mehrere Sekunden — der Blockbeginn ist der Zyklusstart, die Ereignisdaten liegen darin.

**Für die Merkmalsbildung heißt das: beide Merkmale werden gebraucht.** Blockgröße allein findet Trial 5 nicht, Blockabstand allein findet die Trials 1 bis 4 nicht.

### K35 ein sechstes Mal — und diesmal mit fünf Spitzen

Port 443 ohne den App-Peer, 30-s-Bins:

| Zeit im Run | Pakete |
|---:|---:|
| +240 s | 47 |
| +540 s | 49 |
| +840 s | 47 |
| +1140 s | 48 |
| +1440 s | 48 |

Fünf Spitzen, Abstand exakt 300 s, Höhe zwischen 47 und 49 Paketen. Durch die längere Aufnahmedauer ist das Raster hier so deutlich wie in keinem Run zuvor.

## Gap-Zeiten

| Gap | geplant | tatsächlich | Abweichung |
|---|---:|---:|---:|
| 1 | 220 s | 223,458 s | +3,46 s |
| 2 | 220 s | 223,062 s | +3,06 s |
| 3 | 220 s | 222,716 s | +2,72 s |
| 4 | 220 s | 224,887 s | +4,89 s |

Zum Vergleich die übrigen Bewegungs-Runs: `E-M-B run03` +2,47 bis +6,97 s, `E-M-B run04` +1,77 bis +5,61 s, `E-M-D run02` +3,91 bis +5,01 s. Dieser Run liegt also im üblichen Bereich und sogar etwas enger.

Der Versatz ist bei Bewegung generell größer als bei Fenster (+1,1 bis +2,0 s) und Erschütterung (+2,6 bis +3,1 s) — der Weg durchs Sichtfeld und zurück dauert eben länger.

## Capture / QC

- `qc.csv`: `E-M-C,1,2180,1261,10,0,NA,OK,OK` — **Gesamt-QC `OK`**
- alle fünf `motion_trial_qc`-Zeilen `OK`, je 2 Anker im Prüffenster
- `window_trial_qc` ist `NA`, korrekt für einen Bewegungslauf
- Synchronität: Paketspannen 1501,1 s (Ethernet) gegen 1506,1 s (Zigbee), Differenz 5,02 s bei 15 s Toleranz
- 0 Pakete auf 8444 — korrekt für Config C

## Schlussfolgerung

1. **Der Run ist gültig und ohne Einschränkung verwendbar.** Die Bewegungszeile hat damit einen C-Run.
2. **Der zeitgleiche Partner ist `E-M-D run01`**, nicht `run02` — beide mit konstanten 220-s-Pausen. Für die Client-Ablation ist das die sauberste Paarung, die es im Datensatz gibt.
3. **K45 ist unabhängig bestätigt:** 20,14 s hier gegen 20,15 s in `E-W-C run01`. Der App-Takt ist eine Geräteeigenschaft, kein Artefakt eines Laufs.
4. **In Config C sind auch Bewegungsereignisse auf dem IP-Kanal sichtbar**, 5 von 5 — aber nur, wenn Blockgröße **und** Blockabstand als Merkmale verwendet werden. Jedes für sich verpasst einen Teil.
5. **K27 ist erneut bestätigt:** der Paarabstand des Bewegungsmelders liegt in allen fünf Trials zwischen 3,782 und 3,857 s.
