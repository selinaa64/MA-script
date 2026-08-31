# Analyse E-W-B run04

## Ergebnis

**E-W-B run04 ist grundsätzlich nutzbar, enthält aber einen einzelnen Zigbee-Capture-Verlust.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 7 × `Erschuetterung_An`
- 7 × `Erschuetterung_Aus`
- Insgesamt **24 semantische Local-API-Events**
- Keine zusätzlichen Fensterereignisse

## Hold- und Gap-Zeiten

Hold-Zeiten:

| Trial | geplant | Label-basiert tatsächlich |
|---|---:|---:|
| 1 | 40 s | 40,012 s |
| 2 | 120 s | 122,906 s |
| 3 | 5 s | 6,797 s |
| 4 | 15 s | 16,177 s |
| 5 | 28 s | 29,150 s |

Inter-Trial-Gaps:

| Gap | geplant | tatsächlich |
|---|---:|---:|
| 1 | 110 s | 111,914 s |
| 2 | 150 s | 152,032 s |
| 3 | 90 s | 91,622 s |
| 4 | 135 s | 136,940 s |

## Zigbee

- 1163 Frames insgesamt
- Fensterkontakt: `0x748c`
- **23 × 52-B-Frames**
- Keine identischen 52-B-Retransmissions

Damit gilt:

```text
24 API-Events
23 Zigbee-Eventanker
→ 1 semantisches Event fehlt im Zigbee-Capture
```

Betroffen ist **Trial 1: `Fenster_Zu`**.

- Local API meldet das `CLOSED`-Event vollständig.
- Der zugehörige 52-B-Datenframe fehlt im Zigbee-PCAP.
- Kurz vor dem API-Event ist jedoch ein ACK mit Sequence Number `156` sichtbar.
- Danach läuft die Sequenz mit `157`, `158`, ... weiter.

Das spricht stark dafür, dass der Datenframe übertragen und vom Controller empfangen wurde, aber vom Zigbee-Sniffer nicht mitgeschnitten wurde.
--> vlt Für den Zigbee-only Event-Classifier solltest du genau dieses eine Event nicht als normal vollständiges Trainingsbeispiel verwenden.
Alle übrigen **23 API-Events lassen sich eindeutig einem 52-B-Zigbee-Frame zuordnen**.

## Eventsequenzen

- Trial 1 (40 s): 6 Events
- Trial 2 (120 s): 6 Events
- Trial 3 (5 s): 4 Events
- Trial 4 (15 s): 4 Events
- Trial 5 (28 s): 4 Events

Die unterschiedlichen Hold-Zeiten erzeugen damit erwartungsgemäß unterschiedliche Vibration-Sequenzen.

## Ethernet / Local API

- 2624 Ethernet-Pakete
- 1778 Pakete auf TCP/8444

Direkte 8444-Signaturen:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

Im ETH-Capture:

- 24 × `597 -> 159`
- 5 × `597 -> 376`
- 5 × `597 -> 378`
- 7 × `597 -> 432`
- 7 × `597 -> 426`

Damit sind **alle 24 semantischen Events im ETH-/Local-API-Kanal vollständig vorhanden**.

## Capture / QC

- Alle 5 physischen Trials vollständig enthalten
- Zigbee-Nachlauf nach letztem Close: ca. **333 s**
- ETH-/Zigbee-Capturedauern unterscheiden sich nur um ca. **0,26 s**
- `window_trial_qc`: `WARN`
- Gesamt-QC: `WARN`

Der WARN-Status entsteht durch Trial 1:
- manueller Open-Zeitpunkt liegt ca. 3,1 s vom nächsten 52-B-Anker entfernt
- beim Close fehlt der eigentliche 52-B-Datenframe

Die API-Ground-Truth bestätigt den Trial trotzdem vollständig.

## Schlussfolgerung

Der Run kann verwendet werden, aber das fehlende Zigbee-Event in Trial 1 muss bei der späteren Event-/Cross-Layer-Auswertung explizit berücksichtigt werden.

Für dieses einzelne `Fenster_Zu`-Event liegt keine vollständige Zigbee-Beobachtung vor. Es sollte daher **nicht wie ein normal vollständig beobachtetes Zigbee-Event behandelt werden**.

Die übrigen 23 Events sowie sämtliche ETH-/Local-API-Events sind konsistent.
