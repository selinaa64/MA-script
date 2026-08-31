# Analyse E-W-D run01

## Ergebnis

**E-W-D run01 ist grundsätzlich nutzbar, enthält aber einen klar dokumentierbaren Zigbee-Capture-Verlust.**

## Ground Truth

- 5 × `Fenster_Auf`
- 5 × `Fenster_Zu`
- 7 × `Erschuetterung_An`
- 7 × `Erschuetterung_Aus`
- Insgesamt **24 semantische API-Events**

## Zigbee

- 1181 Frames insgesamt
- Fensterkontakt: `0x748c`
- **23 × 52-B-Eventanker**
- Keine 52-B-Retransmission

Damit gilt:

```text
24 API-Events
23 Zigbee-Eventanker
-> 1 semantisches Event fehlt im Zigbee-Capture
```

Betroffen ist **Trial 4 nach dem Schließen**:
- API: `Erschuetterung_An`
- erwarteter Zeitpunkt: ca. 2,2 s nach `Fenster_Zu`
- kein zugehöriger 52-B-Datenframe im Zigbee-PCAP

Am erwarteten Zeitpunkt ist jedoch ein **3-B-ACK mit Sequence Number 8** sichtbar, während der zugehörige Datenframe fehlt. Das spricht stark dafür, dass der Sensor/Controller das Ereignis erfolgreich ausgetauscht hat, der Sniffer aber genau diesen Datenframe nicht mitgeschnitten hat.

## Ethernet / Local API

- 3359 Ethernet-Pakete
- 1792 Pakete auf TCP/8444
- Alle 24 semantischen Events sind über die Local API vorhanden

Direkte 8444-Signaturen:

```text
kein Event:          597 -> 159
Fenster_Auf:         597 -> 376
Fenster_Zu:          597 -> 378
Erschuetterung_An:   597 -> 432
Erschuetterung_Aus:  597 -> 426
```

## Capture / QC

- Alle 5 physischen Fenster-Trials vollständig enthalten
- `window_trial_qc`: `OK`
- Gesamt-QC des Capture-Skripts: `OK`
- Zigbee-Nachlauf nach letztem Close: ca. **329 s**

## Schlussfolgerung

Der Run kann verwendet werden, aber das fehlende Zigbee-Event muss explizit markiert werden. Für eine Cross-Layer- oder Event-Classifier-Auswertung sollte dieses einzelne API-Event **nicht als vollständig beobachtetes Zigbee-Ereignis behandelt werden**.
