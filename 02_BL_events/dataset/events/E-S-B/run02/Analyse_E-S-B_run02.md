# Analyse E-S-B run02

## Ergebnis

**E-S-B run02 ist vollständig und für den finalen Datensatz nutzbar.**

- 5 geplante Shock-Trials vorhanden
- 5 × `VIBRATION_DETECTED`
- 5 × `NO_VIBRATION`
- keine zusätzlichen Vibration-Events
- 10 passende Zigbee-52-B-Anker
- keine 52-B-Retransmissionen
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
| 1 | 60 s | 63,313 s | +3,313 s |
| 2 | 80 s | 82,924 s | +2,924 s |
| 3 | 70 s | 73,268 s | +3,268 s |
| 4 | 100 s | 103,195 s | +3,195 s |

Die geplante Variation wurde damit sauber umgesetzt. Die zusätzlichen rund 3 s entstehen durch die manuelle Bedienung nach dem Countdown.

Eventbasiert, gemessen zwischen den jeweiligen `VIBRATION_DETECTED`-API-Ereignissen:

| Gap | API-eventbasiert |
|---|---:|
| 1 | 63,140 s |
| 2 | 83,632 s |
| 3 | 70,398 s |
| 4 | 105,235 s |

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
| 1 | 29,869 s |
| 2 | 30,062 s |
| 3 | 30,040 s |
| 4 | 29,991 s |
| 5 | 30,073 s |

Damit bestätigt der Run die bereits beobachtete natürliche Restore-Zeit von ungefähr 30 s.

---

## Manuelle Labels vs. semantisches Event

Zeit vom manuellen Shock-Label bis zum API-Event `VIBRATION_DETECTED`:

| Trial | Label → API |
|---|---:|
| 1 | 2,674 s |
| 2 | 2,501 s |
| 3 | 3,209 s |
| 4 | 0,338 s |
| 5 | 2,379 s |

Die deutliche Variation – besonders Trial 4 – bestätigt erneut:

**Die manuellen Labels sind Trial-/Capture-QC und keine präzise semantische Ground Truth.**

Für die spätere Zuordnung ist die Local-API-Ground-Truth bzw. die traffic-basierte Eventkorrelation maßgeblich.

---

## Zigbee

### Gesamt

- **600 Zigbee-Frames**
- Sensor: `0x748c`
- Coordinator: `0x0000`
- **10 × 52-B-Eventanker von `0x748c`**
- alle zehn 52-B-Anker besitzen unterschiedliche Sequence Numbers
- damit **keine 52-B-Retransmissionen**

52-B-Sequence-Numbers:

`139, 154, 169, 184, 202, 217, 233, 248, 13, 28`

Alle zehn Eventanker wurden vom Coordinator bestätigt. Die ACK-Latenz beträgt jeweils ungefähr **0,542–0,543 ms**.

### Zuordnung zu den API-Events

Jedes der zehn semantischen API-Events besitzt genau einen zeitlich passenden 52-B-Anker.

| Event | Zigbee-52B relativ zum API-Empfang |
|---|---:|
| Trial 1 `VIBRATION_DETECTED` | −0,288 s |
| Trial 1 `NO_VIBRATION` | −0,153 s |
| Trial 2 `VIBRATION_DETECTED` | −0,107 s |
| Trial 2 `NO_VIBRATION` | −0,155 s |
| Trial 3 `VIBRATION_DETECTED` | −0,096 s |
| Trial 3 `NO_VIBRATION` | −0,122 s |
| Trial 4 `VIBRATION_DETECTED` | −0,130 s |
| Trial 4 `NO_VIBRATION` | −0,119 s |
| Trial 5 `VIBRATION_DETECTED` | −0,065 s |
| Trial 5 `NO_VIBRATION` | −0,119 s |

Der Zigbee-Datenframe liegt erwartungsgemäß jeweils kurz **vor** dem Empfang des entsprechenden Local-API-Events.

### Restore-Abstand direkt im Zigbee-Capture

Zwischen dem ersten und zweiten 52-B-Anker jedes Shock-Trials:

| Trial | `VIBRATION_DETECTED`-Anker → `NO_VIBRATION`-Anker |
|---|---:|
| 1 | 30,003 s |
| 2 | 30,014 s |
| 3 | 30,015 s |
| 4 | 30,002 s |
| 5 | 30,018 s |

Das Muster ist damit im Zigbee-Capture äußerst stabil.

---

## Ethernet / Local API

- **1380 Ethernet-Pakete**
- **856 Pakete auf TCP/8444**

Es liegen **23 vollständige `597 → X`-Signaturen** vor:

| Signatur | Bedeutung | Anzahl |
|---|---|---:|
| `597 → 159` | leerer / Timeout-Zyklus | 13 |
| `597 → 432` | `VIBRATION_DETECTED` | 5 |
| `597 → 426` | `NO_VIBRATION` | 5 |

Damit stimmen ETH und Ground Truth exakt überein:

```text
5 × VIBRATION_DETECTED
5 × NO_VIBRATION
13 × leerer Long-Poll-Zyklus
```

Die Zeit zwischen dem 597-B-Paket und dem nachfolgenden Signaturpaket liegt bei den zehn Eventzyklen ungefähr bei **42–49 ms**.

Die direkten ETH-Signaturen bleiben weiterhin eine **separate Bosch-spezifische Signaturbaseline** und sollen nicht als triviale Eventmerkmale in den normalen ML-Classifier gelangen.

---

## Capture / Nachlauf / Synchronität

- Label-basierte Capture-Dauer: ca. **614,8 s**
- ETH-PCAP-Dauer: ca. **605,0 s**
- Zigbee-PCAP-Dauer: ca. **598,1 s**
- Differenz der PCAP-Dauern: ca. **6,9 s** und damit unter der vorgesehenen 15-s-Sync-Warnschwelle
- nach dem letzten `NO_VIBRATION` liegen noch ca. **201 s Zigbee** bzw. **204 s Ethernet** vor

Der letzte Restore ist damit vollständig erfasst; der Nachlauf ist mehr als ausreichend.

---

## Schlussfolgerung

**E-S-B run02 ist ein sauberer und vollständig nutzbarer Run.**

Besonders positiv:

1. Der variable Gap-Plan `60 / 80 / 70 / 100 s` wurde korrekt realisiert.
2. Alle fünf physischen Shock-Trials erscheinen vollständig in der Local API.
3. Alle zehn semantischen Vibration-Events besitzen einen passenden 52-B-Zigbee-Anker.
4. Keine 52-B-Retransmission und kein fehlender Eventanker.
5. Das natürliche `VIBRATION_DETECTED → NO_VIBRATION`-Intervall liegt im Zigbee-Capture sehr stabil bei etwa 30,00 s.
6. Die ETH-Signaturen `432` und `426` treten exakt fünfmal auf und stimmen mit der Ground Truth überein.
7. `qc.csv` bewertet den Run mit **OK**.

Der Run kann daher ohne besondere Ausschlussmarkierung in die spätere Pipeline bzw. den finalen Eventdatensatz aufgenommen werden.
