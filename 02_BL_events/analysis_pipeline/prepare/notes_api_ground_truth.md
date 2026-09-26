# API-Ground-Truth aus dem Long-Poll (Stufe 2, Teil A3)

Erzeugt mit `prepare/build_api_ground_truth.py` aus den
`longpoll_events*.jsonl` des Datensatzes, nachgerechnet mit
`analysis_pipeline/prepare/helper_ground_truth.py`.

Ausgabe unter `pipeline_output/prepared/ground_truth/`:
`api_events.csv` (eine Zeile je API-Meldung) und `api_run_gt.csv`
(eine Zeile je Run).

> **Nur Ground Truth.** Der Long-Poll ist eine authentifizierte
> API-Verbindung, die ein Angreifer nicht hat. Er dient ausschließlich der
> Bewertung und darf in keinem Merkmal und in keinem Entscheidungspfad
> vorkommen.

## 1. Warum diese zweite Quelle nötig ist

`labels.csv` gibt wieder, **was die Versuchsperson getan hat**. Der
Long-Poll gibt wieder, **was das System gemeldet hat**. Das ist nicht
dasselbe, weil eine Handlung mehrere Meldungen auslöst:

| Ereignistyp | Labels | API-Sensormeldungen | Verhältnis |
|---|---:|---:|---:|
| motion (E-M-B, E-M-D) | 5 je Run | 5 | **1 : 1** |
| shock (E-S-B, E-S-D) | 5 je Run | 10 | **1 : 2** |
| window (E-W-B, E-W-D) | 10 je Run | 22–26 | **1 : 2,2–2,6** |
| kombiniert (E-COMBI) | 12 | 20 | 1 : 1,67 |

Ursache bei Fenster und Erschütterung: Fensterkontakt und
Erschütterungssensor sind **derselbe Zigbee-Knoten** `0x748c`. Eine
Fensterbewegung löst häufig zusätzlich den Erschütterungssensor aus, und
dessen Rücksetzung nach 30 s erzeugt eine weitere Meldung.

Der Ablauf je Durchgang, gemessen an E-COMBI/run01:

| Δt | Meldung |
|---|---|
| 0,0 s | `ShutterContact = OPEN` |
| +1,6–1,7 s | `VibrationSensor = VIBRATION_DETECTED` |
| +15,8 s | `ShutterContact = CLOSED` |
| +31,7–32,7 s nach dem Schließen | `VibrationSensor = NO_VIBRATION` |

**Es gibt in der Regel nur eine `VIBRATION_DETECTED` je Durchgang**, obwohl
zweimal am Fenster gehandelt wird. Die API meldet Zustandsänderungen; beim
Schließen ist der Sensor bereits ausgelöst, der 30-Sekunden-Timer wird
lediglich neu gestartet. Die Rücksetzmeldung kommt daher 30 s nach der
*letzten* Erschütterung.

## 2. Umfang

241 Meldungen in 26 Runs:

| Art | Dienst | Anzahl |
|---|---|---:|
| Sensormeldung | VibrationSensor | 132 |
| Sensormeldung | ShutterContact | 68 |
| Sensormeldung | LatestMotion | 34 |
| | **Summe** | **234** |
| Systemmeldung | SoftwareUpdate | 3 |
| Systemmeldung | BatteryLevel | 1 |
| unbekannt | drei UUID-Kennungen mit leerem Zustand | 3 |

Keine Meldung liegt außerhalb des Gültigkeitsfensters (0 von 241).

Sechs Runs haben keine Long-Poll-Datei: B-A ×2, B-C, E-M-A, E-S-A, E-S-C —
die A- und C-Bedingungen ohne lokalen API-Client.

## 3. Wie stark die Erschütterung an die Fensterbewegung gekoppelt ist

Gemessen über alle **68 Kontaktwechsel** (34 × OPEN, 34 × CLOSE): gilt eine
`VIBRATION_DETECTED` innerhalb von 10 s nach dem Kontaktwechsel als
zugehörig, ergibt sich

| Fall | Anzahl | Anteil |
|---|---:|---:|
| Erschütterungsmeldung vorhanden | 46 | 68 % |
| maskiert — der 30-s-Timer lief noch | 19 | 28 % |
| echt ohne Auslösung | **3** | 4 % |

Die Kopplung ist also **nicht ausnahmslos**. Zwei Drittel der Wechsel
erzeugen eine sichtbare Meldung; gut ein Viertel wird durch den noch
laufenden, nachtriggerbaren Timer verdeckt; drei Wechsel lösen den Sensor
tatsächlich nicht aus. Das erklärt unter anderem E-W-B/run01, wo zwischen
Öffnen und Schließen keine Erschütterungsmeldung erscheint.

### Rückstellung

| Bezug | n | min | Median | max |
|---|---:|---:|---:|---:|
| nach der letzten Erschütterung | 66 | 28,93 s | **30,05 s** | 60,05 s |
| nach dem Schließen | 35 | 1,89 s | 32,55 s | 32,61 s |

Der Timer läuft ab der letzten Erschütterung, nicht ab dem Kontaktwechsel:
gegen die letzte Erschütterung gemessen ist die Verteilung eng um 30 s,
gegen das Schließen gemessen streut sie stark. Die Maxima von 60 s sind
Fälle, in denen eine zweite Erschütterung den Timer neu gestartet hat.

## 4. Der Kontakt-Erschütterungs-Abstand trennt Öffnen von Schließen

Bisher im **Zigbee-Kanal** gemessen, also aus angreifersichtbaren Daten —
nicht aus der API. Verwendet wird der Abstand zwischen dem
Kontakt-Frame und dem darauffolgenden Erschütterungs-Frame desselben
Knotens `0x748c` (beide 52 B).

| Zustand | n | min | Median | max |
|---|---:|---:|---:|---:|
| nach OPEN | 27 | 1,550 s | **1,786 s** | 2,123 s |
| nach CLOSED | 11 | 2,258 s | **2,402 s** | 2,507 s |

**Die beiden Verteilungen überlappen nicht**: größter OPEN-Wert 2,123 s,
kleinster CLOSED-Wert 2,258 s, Lücke 0,135 s. Eine Schwelle bei etwa 2,15 s
trennt die Fälle auf diesem Datensatz vollständig.

Das ist der bisher stärkste Befund für das schwierigste Teilproblem der
Arbeit: Öffnen und Schließen erzeugen im verschlüsselten Verkehr identisch
lange Frames und sind über die Paketgröße nicht unterscheidbar. Der
zeitliche Abstand zum Folgeframe ist es offenbar doch.

**Validierung über den NWK-Frame-Counter.** Ein Paar wird nur gewertet,
wenn der Sicherheitsheader des Erschütterungs-Frames den unmittelbar
folgenden Frame-Counter trägt (`counter_vib == counter_kontakt + 1`).
Liegt dazwischen ein verlorener Frame, ist nicht belegbar, dass die beiden
Frames wirklich zusammengehören; solche Paare werden verworfen. Aktuell
betrifft das **2 Paare** (beide CLOSED). Der Test hat einen Ausreißer von
10,269 s in E-W-B/run04 als Folge eines verlorenen Frames entlarvt
(Counter-Sprung 47298 → 47300) — ohne diese Prüfung wäre die
CLOSED-Verteilung falsch weit erschienen.

Vorbehalte, die in der Arbeit mitgeschrieben werden müssen:

- kleine Stichprobe, besonders CLOSED mit n = 11;
- alle Messungen stammen aus einem Testbed mit einem Fenster und einer
  bedienenden Person; Öffnungs- und Schließbewegung unterscheiden sich
  mechanisch, das Ergebnis ist damit möglicherweise personen- und
  fensterspezifisch;
- die Trennung ist auf diesem Datensatz vollständig, nicht auf einem
  unabhängigen Testsatz bestätigt.

## 5. Zustellverzögerung Zentrale → Long-Poll-Client

Gemessen über alle 34 `LatestMotion`-Meldungen als Abstand zwischen dem
Zigbee-Frame des Melders und der Long-Poll-Zustellung:

| n | min | Median | max |
|---:|---:|---:|---:|
| 34 | 0,116 s | **0,151 s** | 0,626 s |

Die Verzögerung ist klein gegenüber der Zykluszeit des Long-Polls (31 s)
und gegenüber den Merkmalsfenstern. Sie ist relevant, wenn ein
API-Zeitstempel als Anker für ein Zigbee-Fenster genutzt wird — dann ist
der API-Zeitpunkt systematisch ein bis sechs Zehntelsekunden zu spät.

## 6. Die Systemmeldungen erklären die Detektor-Treffer in B-LONG

**Sieben** Nicht-Sensor-Meldungen in **sechs Long-Poll-Auslieferungen**,
verteilt auf **drei Runs**:

| Run | Offset | Inhalt |
|---|---|---|
| B-LONG/run01 | +7,765 h | SoftwareUpdate |
| B-LONG/run01 | +7,765 h | SoftwareUpdate |
| B-LONG/run01 | +7,791 h | SoftwareUpdate |
| B-LONG/run01 | +7,791 h | zwei UUID-Objekte |
| B-SESSION/run01 | +0,018 h | ein UUID-Objekt |
| E-M-D/run02 | +0,102 h | BatteryLevel |

Der regelbasierte ETH-Detektor feuert in B-LONG genau **viermal**, bei
denselben Offsets. Die vier Treffer sind damit vollständig erklärt: es sind
Firmware-Update-Meldungen der Zentrale, keine Sensorereignisse und keine
Fehlfunktion des Detektors.

## 7. Konsequenzen

### K20 — Anker gegen die API-Ground-Truth bewerten, nicht gegen die Labels

Ein aus dem Verkehr abgeleiteter Anker entspricht einer **Meldung**, nicht
einer Handlung. Gegen `events.csv` gemessen entstünden bei Fensterereignissen
zwei- bis dreimal so viele scheinbare Fehlalarme wie tatsächlich vorhanden.
Referenz für die Ankerbewertung ist `api_events.csv`.

### K21 — Detektion zweistufig: erkennen, dann auf Sensorsignatur prüfen

Die Systemmeldungen erzeugen denselben Verkehr wie Sensormeldungen. Nach der
Detektion muss geprüft werden, ob die Signatur zu einem bekannten
Sensordienst gehört. Ohne diese zweite Stufe werden Firmware- und
Batteriemeldungen mitklassifiziert.

### K22 — Ankerbewertung in A- und C-Bedingungen nur eingeschränkt möglich

Sechs Runs haben keine API-Ground-Truth. Dort bleibt nur `events.csv` als
Referenz, mit der bekannten 1:n-Unschärfe. Das ist zu dokumentieren, statt
die Ergebnisse dieser Runs mit denen der B- und D-Bedingungen zu vermischen.

### K23 — Das Verhältnis Labels zu Meldungen ist ein QC-Signal

Die Verhältnisse sind je Ereignistyp stabil (1:1 bei Bewegung, 1:2 bei
Erschütterung, 1:2,2–2,6 bei Fenster). Weicht ein Run davon ab, ist entweder
eine Meldung verlorengegangen oder ein Sensor hat unerwartet reagiert. Der
Wert gehört in die QC je Run.

### K24 — Zeitabstände nur über lückenlose Frame-Counter messen

Jede Zeitdifferenz zwischen zwei Zigbee-Frames desselben Knotens wird nur
gebildet, wenn der NWK-Frame-Counter lückenlos ist. Ein verlorener Frame
sieht sonst wie eine echte, viel längere Verzögerung aus. Die Zahl der
verworfenen Paare gehört in die QC.

### K25 — Die Erschütterungskopplung ist ein Hinweis, keine Regel

68 % der Kontaktwechsel erzeugen eine Erschütterungsmeldung, 28 % sind vom
laufenden Timer maskiert, 4 % lösen nicht aus. Ein Merkmal „Erschütterung
folgt auf Kontaktwechsel" darf deshalb nicht als notwendige Bedingung
formuliert werden. Umgekehrt ist die Maskierung vorhersagbar: liegt die
letzte Erschütterung weniger als 30 s zurück, ist keine neue Meldung zu
erwarten.

### Keine Konsequenz

- `labels.csv` bleibt unverändert. Sie ist die Handlungsreferenz und soll
  keine Meldungen enthalten.
- `build_ground_truth.py` bleibt unverändert; `n_shock = 0` in E-COMBI ist
  korrekt, weil dort kein `shock` gelabelt wurde.
- Die drei unbekannten UUID-Kennungen haben leeren Zustand und erfordern
  keine Behandlung; sie werden als `kind = unknown` mitgeführt.
