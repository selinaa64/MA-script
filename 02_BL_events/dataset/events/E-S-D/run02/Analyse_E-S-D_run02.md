# Analyse E-S-D run02

## Ergebnis

**E-S-D run02 ist vollständig und für den finalen Datensatz nutzbar.**

- 5 geplante Shock-Trials vorhanden
- 5 × `VIBRATION_DETECTED`
- 5 × `NO_VIBRATION`
- keine zusätzlichen Vibration-Events
- 10 passende Zigbee-52-B-Anker
- keine identischen 52-B-Retransmissionen
- alle 10 Eventanker besitzen einen passenden MAC-ACK
- ETH-/Local-API-Signaturen vollständig
- `qc.csv`: **OK**

---

## Aufnahmeplan / Gaps

Geplanter Gap-Plan:

`60 / 80 / 70 / 100 s`

Definition: manuelles Shock-Label eines Trials → Shock-Label des nächsten Trials.

| Gap | geplant | tatsächlich laut `gap_plan.csv` | Abweichung |
|---|---:|---:|---:|
| 1 | 60 s | 62,784 s | +2,784 s |
| 2 | 80 s | 82,644 s | +2,644 s |
| 3 | 70 s | 73,442 s | +3,442 s |
| 4 | 100 s | 104,876 s | +4,876 s |

Die geplante Variation wurde damit sauber umgesetzt.

Eventbasiert, gemessen zwischen den jeweiligen `VIBRATION_DETECTED`-API-Ereignissen:

| Gap | API-eventbasiert |
|---|---:|
| 1 | 62,842 s |
| 2 | 83,222 s |
| 3 | 71,199 s |
| 4 | 107,154 s |

---

## Ground Truth / Local API

Im `longpoll_events.jsonl` liegen genau die erwarteten zehn semantischen Vibration-Events:

- 5 × `VIBRATION_DETECTED`
- 5 × `NO_VIBRATION`

Es wurden **keine zusätzlichen Vibration-Events** beobachtet.

Jeder Trial erzeugt damit die erwartete Sequenz:

```text
Shock
→ VIBRATION_DETECTED
→ ca. 30 s später
→ NO_VIBRATION
```

Die API-Empfangszeiten ergeben für `VIBRATION_DETECTED → NO_VIBRATION`:

| Trial | API-Abstand |
|---|---:|
| 1 | 30,028 s |
| 2 | 30,033 s |
| 3 | 30,039 s |
| 4 | 30,008 s |
| 5 | 30,053 s |

Damit bestätigt auch Config D die bereits beobachtete natürliche Restore-Zeit von ungefähr 30 s.

---

## Manuelle Labels vs. semantisches Event

Zeit vom manuellen Shock-Label bis zum API-Event `VIBRATION_DETECTED`:

| Trial | Label → API |
|---|---:|
| 1 | 1,893 s |
| 2 | 1,951 s |
| 3 | 2,529 s |
| 4 | 0,286 s |
| 5 | 2,564 s |

Die Variation bestätigt erneut:

**Die manuellen Labels dienen als Trial-/Capture-QC und nicht als präzise semantische Ground Truth.**

Für die spätere semantische Zuordnung ist die Local-API-Ground-Truth bzw. die traffic-basierte Eventkorrelation maßgeblich.

---

## Zigbee

### Gesamt

- **674 Zigbee-Frames**
- Sensor: `0x748c`
- **10 × 52-B-Eventanker von `0x748c`**
- alle zehn 52-B-Anker besitzen unterschiedliche Sequence Numbers
- keine identischen 52-B-Frames / keine erkennbare 52-B-Retransmission

52-B-Sequence-Numbers:

`181, 196, 211, 226, 244, 3, 19, 34, 55, 70`

Alle zehn Eventanker wurden durch einen passenden MAC-ACK bestätigt.

Die ACK-Latenzen liegen jeweils bei ungefähr **0,543 ms**.

### Zuordnung zu den API-Events

Jedes der zehn semantischen API-Events besitzt genau einen zeitlich passenden 52-B-Anker.

| Event | Zigbee-52B relativ zum API-Empfang |
|---|---:|
| Trial 1 `VIBRATION_DETECTED` | −0,124 s |
| Trial 1 `NO_VIBRATION` | −0,147 s |
| Trial 2 `VIBRATION_DETECTED` | −0,112 s |
| Trial 2 `NO_VIBRATION` | −0,133 s |
| Trial 3 `VIBRATION_DETECTED` | −0,098 s |
| Trial 3 `NO_VIBRATION` | −0,121 s |
| Trial 4 `VIBRATION_DETECTED` | −0,130 s |
| Trial 4 `NO_VIBRATION` | −0,112 s |
| Trial 5 `VIBRATION_DETECTED` | −0,068 s |
| Trial 5 `NO_VIBRATION` | −0,111 s |

Der Zigbee-Datenframe liegt damit konsistent kurz **vor** dem entsprechenden Local-API-Empfang.

### Restore-Abstand direkt im Zigbee-Capture

Zwischen den beiden 52-B-Ankern jedes Shock-Trials:

| Trial | erster 52B-Anker → zweiter 52B-Anker |
|---|---:|
| 1 | 30,005 s |
| 2 | 30,012 s |
| 3 | 30,015 s |
| 4 | 30,026 s |
| 5 | 30,010 s |

Das Shock-/Restore-Muster ist damit auch in diesem D-Run sehr stabil.

---

## Ethernet / Local API

- **1812 Ethernet-Pakete**
- **820 Pakete auf TCP/8444**

Es liegen **22 vollständige `597 → X`-Signaturen** vor:

| Signatur | Bedeutung | Anzahl |
|---|---|---:|
| `597 → 159` | leerer / Timeout-Zyklus | 12 |
| `597 → 432` | `VIBRATION_DETECTED` | 5 |
| `597 → 426` | `NO_VIBRATION` | 5 |

Damit stimmen ETH und Ground Truth exakt überein:

```text
5 × VIBRATION_DETECTED
5 × NO_VIBRATION
12 × leerer Long-Poll-Zyklus
```

Die Zeit zwischen dem 597-B-Paket und dem nachfolgenden Event-Signaturpaket liegt bei den zehn Eventzyklen ungefähr zwischen **41,6 und 45,1 ms**.

Wie bei den bisherigen Runs gilt: Die direkten ETH-Signaturen sind eine separate Bosch-spezifische Signaturbaseline und sollen nicht als triviale Eventmerkmale in den normalen ML-Classifier eingehen.

---

## Capture / Nachlauf / Synchronität

- Label-basierte Capture-Dauer: ca. **615,0 s**
- ETH-PCAP-Dauer: ca. **608,0 s**
- Zigbee-PCAP-Dauer: ca. **602,4 s**
- Differenz der PCAP-Dauern: ca. **5,6 s**
- damit unter der vorgesehenen 15-s-Sync-Warnschwelle
- nach dem letzten `NO_VIBRATION` liegen noch ca. **200,7 s Zigbee** bzw. **203,8 s Ethernet** vor

Der letzte Restore ist damit vollständig erfasst und der Nachlauf ist deutlich ausreichend.

---

## Vergleich zum geplanten D-Run

E-S-D run02 sollte denselben Gap-Plan wie E-S-B run02 verwenden:

```text
60 / 80 / 70 / 100 s
```

Das wurde korrekt umgesetzt.

Damit eignet sich der Run später gut für den kontrollierten Vergleich:

```text
E-S-B run02
App geschlossen + API aktiv

vs.

E-S-D run02
App offen + API aktiv
```

bei identischem geplanten physischen Stimulus-/Gap-Plan.

---

## Schlussfolgerung

**E-S-D run02 ist ein sauberer und vollständig nutzbarer Run.**

Besonders relevant:

1. Alle fünf Shock-Trials sind vollständig in der Ground Truth vorhanden.
2. Alle zehn semantischen Events besitzen einen passenden Zigbee-52-B-Anker.
3. Keine erkennbare 52-B-Retransmission und kein fehlender Eventanker.
4. `VIBRATION_DETECTED → NO_VIBRATION` liegt sehr stabil bei ungefähr 30 s.
5. Die ETH-Signaturen `432` und `426` treten jeweils exakt fünfmal auf.
6. Der geplante Gap-Plan entspricht dem von E-S-B run02 und wurde korrekt realisiert.
7. `qc.csv` bewertet den Run mit **OK**.

Der Run kann daher ohne besondere Ausschlussmarkierung in die spätere Pipeline bzw. den finalen Eventdatensatz aufgenommen werden.
