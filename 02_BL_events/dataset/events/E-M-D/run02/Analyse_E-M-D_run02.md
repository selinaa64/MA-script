# Analyse E-M-D run02

## Ergebnis

**E-M-D run02 ist vollständig und für den finalen Datensatz nutzbar.**

- 5 geplante Motion-Trials vorhanden
- 5 × `LatestMotion` in der Local API
- keine zusätzlichen `LatestMotion`-Events
- 10 × 52-B-Zigbee-Anker vom Motion-Sensor `0x7995`
- pro Trial genau zwei 52-B-Anker im Motion-QC-Fenster
- keine erkennbaren 52-B-Retransmissionen
- alle 10 52-B-Anker besitzen einen passenden MAC-ACK
- typische Motion-Doppelburst-Struktur in allen fünf Trials vorhanden
- 5 × ETH-Signatur `597 → 409`
- `motion_trial_qc.csv`: **OK**
- `qc.csv`: **OK**

---

## Aufnahmeplan / Gaps

Geplanter Gap-Plan:

`220 / 250 / 280 / 230 s`

Definition: manuelles Motion-Label eines Trials → Motion-Label des nächsten Trials.

| Gap | geplant | tatsächlich laut `gap_plan.csv` | Abweichung |
|---|---:|---:|---:|
| 1 | 220 s | 224,127 s | +4,127 s |
| 2 | 250 s | 254,622 s | +4,622 s |
| 3 | 280 s | 285,013 s | +5,013 s |
| 4 | 230 s | 233,905 s | +3,905 s |

Damit wurde der variable Gap-Plan sauber umgesetzt.

Eventbasiert, anhand der Bosch-API-Zeitstempel `latestMotionDetected`:

| Gap | tatsächlicher Sensor-Event-Abstand |
|---|---:|
| 1 | 224,987 s |
| 2 | 253,492 s |
| 3 | 285,419 s |
| 4 | 235,508 s |

Alle Abstände liegen deutlich über der vorgesehenen Mindestbedingung von 220 s.

---

## Ground Truth / Local API

Im `longpoll_events.jsonl` liegen genau **5 `LatestMotion`-Events**:

| Trial | `latestMotionDetected` UTC |
|---|---|
| 1 | `2026-08-30T13:17:27.166938Z` |
| 2 | `2026-08-30T13:21:12.153723Z` |
| 3 | `2026-08-30T13:25:25.645863Z` |
| 4 | `2026-08-30T13:30:11.065266Z` |
| 5 | `2026-08-30T13:34:06.573680Z` |

Es wurden **keine zusätzlichen Motion-Ereignisse** beobachtet.

Damit gilt:

```text
5 geplante Motion-Trials
→ 5 semantische LatestMotion-Events
```

---

## Manuelle Labels vs. Sensorzeit

Differenz zwischen manuellem Motion-Label und dem Bosch-Gerätezeitstempel:

| Trial | Sensorzeit relativ zum manuellen Label |
|---|---:|
| 1 | −2,041 s |
| 2 | −1,182 s |
| 3 | −2,312 s |
| 4 | −1,905 s |
| 5 | −0,302 s |

Das Sensorereignis lag hier also jeweils bereits vor dem manuellen ENTER-/Label-Zeitpunkt.

Damit bestätigt auch dieser Run:

**Die manuellen Motion-Labels sind Trial-/Capture-QC, aber keine präzise semantische Ground Truth.**

Für die spätere Eventzuordnung sollte `latestMotionDetected` bzw. die traffic-basierte Korrelation maßgeblich sein.

---

## Motion-Trial-QC

Das neue `motion_trial_qc.csv` hat für **alle fünf Trials Status `OK`**.

QC-Fenster:

```text
manuelles Motion-Label −10 s bis +15 s
```

Ergebnis:

| Trial | 52-B-Anker im QC-Fenster | nächster Anker zum Label | Status |
|---|---:|---:|---|
| 1 | 2 | +1,833 s | OK |
| 2 | 2 | −1,154 s | OK |
| 3 | 2 | +1,578 s | OK |
| 4 | 2 | −1,785 s | OK |
| 5 | 2 | −0,142 s | OK |

Wichtig: Der jeweils *nächste* 52-B-Anker zum manuellen Label ist nicht zwingend der erste Burst, weil das manuelle Label gegenüber dem Sensorereignis verzögert sein kann. Für die semantische Zuordnung ist deshalb die API-Zeit geeigneter.

---

## Zigbee

### Gesamt

- **1275 Zigbee-Frames**
- Motion-Sensor: `0x7995`
- **10 × 52 B**
- **10 × 51 B**
- **23 × 43 B**
- zusätzlich mehrere Hintergrund-/Statusframes anderer Längen
- keine identischen 52-B-Retransmissionen erkennbar

Die 52-B-Sequence-Numbers sind:

`127, 140, 167, 180, 215, 228, 15, 28, 56, 69`

Alle zehn 52-B-Anker besitzen einen passenden 3-B-MAC-ACK mit derselben Sequence Number.

ACK-Latenz:

- ungefähr **0,542–0,543 ms**
- bei allen zehn 52-B-Ankern konsistent

---

## Motion-Doppelburst-Struktur

Alle fünf realen Motion-Ereignisse zeigen diesmal vollständig die bereits aus E-M-B bekannte Doppelburst-Struktur.

Typisch:

```text
52 B
→ ca. 4–5 ms
51 B
→ ca. 0,53–0,55 s
43 B
43 B

→ ca. 3,8–3,9 s nach dem ersten 52-B-Frame:

52 B
→ 51 B
→ ca. 0,54 s
43 B
43 B
```

### Lage der beiden 52-B-Anker relativ zu `latestMotionDetected`

| Trial | erster 52B | zweiter 52B | Abstand Burst 1 → Burst 2 |
|---|---:|---:|---:|
| 1 | −0,009 s | +3,874 s | 3,883 s |
| 2 | +0,028 s | +3,842 s | 3,814 s |
| 3 | +0,069 s | +3,890 s | 3,821 s |
| 4 | +0,120 s | +3,928 s | 3,807 s |
| 5 | +0,159 s | +3,951 s | 3,792 s |

Damit ist die Struktur in diesem Run sehr stabil.

Das bestätigt erneut den wichtigen Pipeline-Punkt:

```text
2 Zigbee-Bursts
≠ 2 semantische Motion-Events

sondern:

2 Zigbee-Bursts
→ 1 LatestMotion-Event
```

Die Motion-Segmentierung muss daher beide Bursts zu **einem logischen Event** zusammenfassen.

---

## Ethernet / Local API

- **4300 Ethernet-Pakete**
- **1926 Pakete auf TCP/8444**

Es wurden **51 `597 → X`-Folgen** gefunden:

| Signatur | Bedeutung | Anzahl |
|---|---|---:|
| `597 → 159` | leerer / Timeout-Long-Poll | 45 |
| `597 → 409` | `LatestMotion` | 5 |
| `597 → 317` | anderes API-Ereignis (`BatteryLevel`) | 1 |

Die fünf Motion-Events besitzen damit exakt fünf passende:

```text
597 → 409
```

Der 597-B-Teil beginnt bei den Motion-Ereignissen ungefähr **9–13 ms nach `latestMotionDetected`**.

Der Abstand:

```text
597 → 409
```

beträgt etwa **41,7–44,4 ms**.

Die direkte `409`-Signatur bleibt weiterhin eine **separate Bosch-spezifische Signaturbaseline** und sollte nicht als triviales Feature in den normalen Event-Classifier eingehen.

Der zusätzliche `597 → 317`-Zyklus passt zeitlich zu einem `BatteryLevel`-API-Ereignis und ist kein zusätzliches Motion-Event.

---

## Capture / Nachlauf / Synchronität

- Label-basierte Aufnahme: `capture_start` bis `capture_end` ca. **1511,2 s**
- Zigbee-PCAP-Dauer: ca. **1500,7 s**
- ETH-PCAP-Dauer: ca. **1508,1 s**
- Differenz der PCAP-Dauern: ca. **7,4 s**
- damit unter der vorgesehenen 15-s-Sync-Warnschwelle

Nach dem letzten `LatestMotion`-Sensorereignis liegen noch ungefähr:

- **458,7 s Zigbee**
- **461,3 s Ethernet**

im Capture.

Der Nachlauf ist damit deutlich ausreichend.

---

## Vergleich zum geplanten D-Run

E-M-D run02 sollte bewusst denselben variablen Gap-Plan wie E-M-B run03 verwenden:

```text
220 / 250 / 280 / 230 s
```

Das wurde korrekt umgesetzt.

Damit eignet sich E-M-D run02 später gut für einen kontrollierten Vergleich:

```text
E-M-B run03
App geschlossen + API aktiv

vs.

E-M-D run02
App offen + API aktiv
```

bei gleichem geplanten Motion-Gap-Muster.

---

## Schlussfolgerung

**E-M-D run02 ist ein sauberer und vollständig nutzbarer Motion-Run.**

Besonders relevant:

1. Alle fünf geplanten Motion-Trials sind als `LatestMotion` in der Local API vorhanden.
2. Keine zusätzlichen Motion-Events wurden beobachtet.
3. Alle fünf Trials besitzen im neuen Per-Trial-QC jeweils zwei passende 52-B-Anker.
4. Insgesamt liegen genau 10 × 52 B und 10 × 51 B vom Motion-Sensor vor.
5. Alle fünf Trials zeigen die charakteristische Doppelburst-Struktur mit ungefähr 3,8–3,9 s Abstand.
6. Alle zehn 52-B-Anker besitzen einen passenden MAC-ACK.
7. ETH enthält exakt fünf `597 → 409`-Motion-Signaturen.
8. Der geplante variable Gap-Plan wurde korrekt realisiert.
9. `motion_trial_qc.csv = OK`.
10. `qc.csv = OK`.

Der Run kann daher **ohne besondere Ausschlussmarkierung** in die spätere Pipeline bzw. den finalen Eventdatensatz aufgenommen werden.
