# Analyse E-M-A run02

Bewegungslauf, Config A (App zu, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 06:49–07:14 UTC.

## Ergebnis

Sauberer Lauf, alle fünf Bewegungsereignisse vollständig und korrekt erfasst. Zigbee ist einwandfrei. **Eine unerwartete Auffälligkeit auf eth0:** 32 TCP-Retransmissions (2,8 %) auf der Controller-Cloud-Verbindung, während vergleichbare Config-A-Runs 0–0,2 % haben. Das ist ein WAN-Artefakt (Paketverlust zur Bosch-Cloud), berührt die Ereigniserkennung nicht, gehört aber vermerkt.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 1251 | 1142 |
| Dauer | 1499,99 s | 1500,15 s |
| Startversatz eth0 nach Zigbee | +2,36 s | |
| Dumpcap | | 4.4.15 |
| Capture-Host | | Linux 6.12.75 rpi-v8 |

Dauer und Versatz im gewohnten Rahmen.

## Zigbee

- **Rahmenlängen:** 3 B (426 ACK), 10 B (426), 43/45/49 B (Poll/NWK-Grundrauschen), **52 B ×11** (Ereignis).
- **Pollrate `0x748c` = 7,50 s** — exakt die bekannte Invariante (7,49 s). Kein Config-Einfluss, wie erwartet.
- **Längste Funkstille 7,51 s** — innerhalb des Normalbands (7,49–7,77 s), keine Auffälligkeit.
- **Fünf Bewegungsereignisse**, alle vom Bewegungsmelder `0x7995`. Paarabstände: 3,83 · 3,80 · 3,87 · 3,80 · 3,89 s — alle im bekannten Bewegungspaar-Band (3,78–3,89 s).

### Erwartet, aber erklärungsbedürftig: 11 statt 10 Ereignisframes

Fünf Bewegungen erzeugen normalerweise fünf Paare = 10 Frames. Hier sind es 11. Der Zusatzframe liegt in Trial 5:

```
2477.110464   seq 21   nwk.seqno 185   sec.counter 128318
2477.113667   seq 21   nwk.seqno 185   sec.counter 128318   (+3,2 ms)
2481.000200   seq 34   nwk.seqno 191   sec.counter 128322
```

Die ersten beiden Frames haben **identische** MAC-Sequenznummer, NWK-Sequenznummer **und** Sicherheitszähler (128318). Das ist **eine MAC-Retransmission** desselben Frames (fehlende ACK-Bestätigung), kein zweites Ereignis. Es bleiben also fünf echte Bewegungspaare. Deine `motion_trial_qc.csv` weist Trial 5 korrekt mit 3 Roh-Ankern und Status OK aus, und `is_retransmission` in der Pipeline fängt das ab. **Nur der Roh-Zähler `raw_52b_event_anchors = 11` darf nicht als „11 Ereignisse" gelesen werden.**

## Ethernet

- **Byterate 94 B/s** — mitten im Config-A-Band (76–113 B/s). Bestätigt: App zu, kein API-Client.
- **Port 8444: 0 Pakete** — korrekt, kein API-Client. Passt zu `api8444_pkts = 0`.
- **RST-Flags: 0** — passt zu Config A (K39/K56: A hat ~0 RST, der RST-Fingerabdruck gehört zum API-Client).
- **Längste Stille 9,98 s** — innerhalb des bekannten eth0-Bands (9,63–9,99 s).
- **Dominante Gegenstelle 139.15.9.199** (Bosch-Cloud, 326 Pakete), daneben AWS-Endpunkte — Grundrauschen des Cloud-Kontakts.

### Unerwartet: 32 TCP-Retransmissions (2,8 %)

| Run | Config | TCP-Retransmissions |
|---|---|---:|
| E-M-A run01 | A | 0,0 % |
| E-W-A run01 | A | 0,0 % |
| E-S-A run01 | A | 0,2 % |
| **E-M-A run02** | **A** | **2,8 %** |

Die 32 Retransmissions verteilen sich über den **gesamten** Lauf (rund eine pro Minute), nicht als einzelner Aussetzer. Fast alle betreffen `192.168.4.25 ↔ 139.15.9.199` auf Port 46788↔443 — die dauerhafte TLS-Verbindung des Controllers zur Bosch-Cloud.

**Einordnung:** Das ist Paketverlust auf der **Internet-Anbindung** während dieser Aufnahme, kein Sensor-, Zigbee- oder Testbed-Fehler. Belege:

- Der Zigbee-Kanal ist völlig sauber (kein Frameverlust, Pollrate exakt, alle Ereignisse da).
- Die Retransmissions liegen ausschließlich auf der WAN-Strecke zur Cloud, nicht im lokalen Netz.
- Die Ereigniserkennung ist nicht betroffen — Bewegung wird über Zigbee erkannt, und auf eth0 trägt Config A ohnehin kein Ereignissignal.

**Warum es trotzdem festzuhalten ist:** Es ist genau die Art von eth0-Störgröße, die vom Ereignis unabhängig ist und rein aus der Internet-Anbindung stammt. Für die eth0-Merkmale (`eth_iat_max`, Burst-Merkmale, indirekt die Teilfenster) bedeutet es Rauschen, das zwischen zwei ansonsten gleichen Config-A-Läufen um Größenordnungen schwankt. Das untermauert den bisherigen Befund, dass der eth0-Angreifer in Config A auf tönernen Füßen steht — hier kommt zum fehlenden Signal noch laufabhängiges WAN-Rauschen hinzu. Für den **Betreiber** ist es ein Hinweis, dass eine reine Volumen-/IAT-Anomalie auf eth0 auch durch die Internetleitung ausgelöst werden kann, nicht nur durch einen Angriff.

## Hold- und Gap-Zeiten

Geplant `270 · 225 · 245 · 290` (= E-M-B run04). Gemessen (Label zu Label): `275,5 · 228,6 · 253,7 · 293,9 s`. Abweichungen 3–9 s durch manuelle Auslösung, wie in allen Läufen. Kein Nachbarereignis fällt in ein 40-s-Fenster (kürzester Abstand 228,6 s ≫ 40 s).

## Capture-QC

```
E-M-A,2,1142,1251,11,0,NA,OK,OK
```

Stimmig, mit der Lesehilfe von oben: die `11` sind 10 Ereignisframes + 1 MAC-Retransmission. `motion_trial_qc` aller fünf Trials auf OK, `nearest_52b_delta` zwischen −1,66 und +0,08 s — Label und Zigbee-Frame liegen erwartungsgemäß dicht beieinander.

## Schlussfolgerung

Für den Angreifer-Datensatz voll verwendbar — fünf saubere Bewegungspaare in Config A, ideal für `A-ZB-strikt`, `A-ETH` und `A-BOTH`. Der Zusatzframe ist eine reguläre MAC-Retransmission und wird von der Pipeline korrekt behandelt.

**Das einzig wirklich Unerwartete sind die 32 eth0-Retransmissions.** Nichts an der Aufnahme ist deswegen zu wiederholen — sie sind echt und gehören zum Verkehr —, aber sie sind ein gutes Beispiel für laufabhängiges WAN-Rauschen auf eth0 und sollten im Hinterkopf bleiben, wenn eth0-Volumenmerkmale interpretiert werden.
