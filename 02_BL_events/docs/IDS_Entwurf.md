# Wie das IDS vorgehen sollte

Stand 15.09.2026.

## Kurze Antwort

**Nein, das IDS braucht nicht in erster Linie ein trainiertes Modell.** Ein Modell ist die zweite Schicht, nicht die erste.

Der Grund liegt in deinem System: es ist kein offenes Netz mit unvorhersehbarem Nutzerverhalten, sondern ein **deterministischer Automat mit festen Zeitgebern**. Du hast heute selbst gemessen, wie fest:

| Größe | gemessener Wert | Streuung |
|---|---|---|
| Polling `0x748c` | 7,49 s | zwei feste Raten, Basis und Fast-Poll |
| Polling `0x7995` | 15,01 s | ebenso |
| Long-Poll-Leerlauf | 31,31 s | 31,25–31,35 s |
| App-Takt | 20,14 s | 20,07–20,25 s |
| Cloud-Kontakt | 300 s | exakt |
| Haltezeit Erschütterungssensor | 30,0 s | 30,002–30,019 s |
| Bewegungsmelder-Paar | 3,82 s | 3,78–3,89 s |
| längste Funkstille Zigbee | — | **maximal 9,58 s über 38 Runs** |
| längste Funkstille eth0 | — | **maximal 9,99 s** |

Das sind keine Verteilungen, die man schätzen müsste — das sind **Konstanten mit vier signifikanten Stellen**. Ein Modell, das daraus lernen soll, „was normal ist", lernt etwas, das du bereits exakt aufgeschrieben hast.

## Was die drei IDS-Familien hier leisten

| Familie | Prinzip | Passt hier? |
|---|---|---|
| **Signaturbasiert** | bekannte Angriffsmuster wiedererkennen | Nein. Du hast bis auf `A3-PILOT` keine Angriffsdaten, und Signaturen wären auf deine drei Szenarien überangepasst. |
| **Spezifikationsbasiert** | erlaubtes Verhalten beschreiben, Verstöße melden | **Ja, das ist der Kern.** Deterministische eingebettete Systeme sind genau der Fall, für den diese Familie gemacht ist. |
| **Anomaliebasiert** | Normalverhalten lernen, Abweichung melden | Ja, aber als **Ergänzung** — für das, was die Spezifikation nicht aufzählt. |

Für Feldbus-, Gebäudeautomations- und IoT-Systeme ist die Kombination aus spezifikationsbasierter Erkennung mit einer Anomalieschicht die gängige Empfehlung, gerade weil diese Systeme so vorhersehbar sind. Ein reines Lernverfahren verschenkt die Vorhersehbarkeit und handelt sich Fehlalarme ein, die eine Regel nicht hätte.

## Der Vorschlag: zwei Schichten

### Schicht 1 — spezifikationsbasiert, aus deinen Baselines abgeleitet

Keine Trainingsdaten, keine Modellparameter. Die Schwellen stehen in `traffic_volume.csv` und in den Einzelanalysen.

| Regel | Schwelle aus den Daten | Deckt ab |
|---|---|---|
| **Watchdog je Knoten** — kein Frame von `0x748c` bzw. `0x7995` länger als T | gemessenes Maximum 9,58 s, T großzügig auf 30 s | Gerät verstummt, Batterie raus, außer Reichweite, Jamming |
| **Watchdog eth0** — kein Paket vom Controller länger als T | gemessenes Maximum 9,99 s | Controller offline, Netzunterbrechung |
| **Frame-Counter monoton** je `zbee_sec_src64` | heute 35 Lücken über 38 Runs, alle ≤ 2, nie rückwärts | Replay, eingespielte Frames |
| **Sicherheitsheader vorhanden** bei jedem Datenframe | ausnahmslos erfüllt | unverschlüsselte Einspielung |
| **Beitritt außerhalb des Commissioning** — Beacon Request, Association Request, Transport Key | im Normalbetrieb null Vorkommen | unerwarteter Beitritt |
| **Adressfelder vorhanden** | die drei Beacon-Frames aus `E-W-C run01` verletzen das (K46) | verfälschte Frames, auch als Datenqualitätsprüfung |
| **PAN-ID und Kanal konstant** | `0x3dda`, Kanal 11 | Fremdnetz, Umkonfiguration |

Diese Schicht ist erklärbar, prüfbar, hat eine Fehlalarmrate nahe null und lässt sich in der Arbeit Zeile für Zeile begründen. Sie erkennt zwei deiner drei geplanten Angriffsszenarien **direkt** — Meldeausfall und unerwarteter Beitritt.

Der Frame-Counter ist dabei der stärkste Einzelwert. Du extrahierst ihn bereits, und er ist kryptografisch geschützt: ein Angreifer kann ihn ohne Netzwerkschlüssel nicht plausibel fortschreiben.

### Schicht 2 — Anomalieerkennung auf Fenstermerkmalen

Genau dieselben Fenster und Merkmale wie beim Angreifer-Klassifikator, nur mit anderem Label. **Einklassenmodell:** nur auf Normalverkehr trainiert, Ausschlag bei Abweichung.

Sie fängt, was Schicht 1 nicht aufzählt — veränderte Takte, ungewöhnliche Volumina, Reihenfolgeverschiebungen, Dinge, die du beim Schreiben der Regeln nicht bedacht hast. Genau das ist ihr Daseinszweck, und das ist auch die ehrliche Begründung in der Arbeit: **Regeln finden nur, was man aufgezählt hat.**

Verfahren: etwas Einfaches und Begründbares. Isolation Forest, One-Class-SVM oder eine robuste Mahalanobis-Hülle über die Fenstermerkmale. Bei rund 5000 Normalfenstern und zwei Dutzend Merkmalen ist alles Tiefere nicht zu rechtfertigen und wäre im Vortrag auch nicht zu verteidigen.

## Warum die Angriffe nur zur Bewertung dienen

Drei Szenarien à drei Runs ergeben neun Angriffsaufnahmen. Darauf zu **trainieren** hätte zwei Folgen: das Modell überanpasst sich an genau diese drei Szenarien, und es könnte per Definition keinen unbekannten Angriff mehr finden — womit der einzige Vorteil der Anomalieschicht weg wäre.

Also: **auf Normalverkehr trainieren, die Angriffe ausschließlich zur Bewertung verwenden.** Das ist auch der übliche Weg und macht aus der kleinen Angriffszahl kein Problem, sondern eine bewusste Entscheidung.

## Die Metrik: Alarme pro Tag, nicht F1

Das ist der Punkt, an dem IDS-Arbeiten am häufigsten unehrlich werden. Der Angreifer-Klassifikator bekommt ein Fenster, von dem bekannt ist, dass ein Ereignis darin liegt. Das IDS läuft **durchgehend** und sieht fast nur Normalverkehr.

Bei 35-s-Fenstern sind das **2469 Fenster pro Tag**:

| Fehlalarmrate | Alarme pro Tag |
|---:|---:|
| 5 % | 123 |
| 1 % | 25 |
| 0,5 % | 12 |
| **0,1 %** | **2,5** |
| 0,05 % | 1,2 |

Ein Modell mit 99 % Genauigkeit klingt gut und erzeugt 25 Fehlalarme am Tag — nach einer Woche schaut niemand mehr hin. **Brauchbar wird es erst unterhalb von etwa 0,1 %.** Deshalb gehört in die Ergebnisse die Zahl der Alarme pro Tag, und die ROC- oder PR-Kurve wird über diesen Bereich gelesen, nicht über den ganzen.

Und daraus folgt eine harte Grenze deiner Messung:

| Baseline-Material | Fenster | kleinste messbare FP-Rate |
|---|---:|---:|
| 24 h (heute) | 2469 | 0,041 % |
| 48 h (nach heute Nacht) | 4937 | **0,020 %** |

Mit einer einzigen Langzeitaufnahme kannst du „null Fehlalarme" nur bis 0,04 % belegen. Die zweite Nacht halbiert das. Das ist ein weiteres, unabhängiges Argument für die Aufnahme heute Abend.

## Bewertung je Episode, nicht je Fenster

Ein Angriff, der fünf Minuten dauert, überdeckt rund neun Fenster. Zählt man jedes einzeln, sehen sowohl Treffer als auch Fehlalarme künstlich aufgebläht aus.

Sauberer:

- **Treffer**, wenn mindestens ein Alarm innerhalb des Angriffsintervalls liegt
- **Verzögerung** als zweite Kennzahl: wie lange vom Angriffsbeginn bis zum ersten Alarm
- **Fehlalarm**, wenn ein Alarm außerhalb jedes Angriffsintervalls liegt, entprellt über ein festes Zeitfenster, damit eine Alarmserie nicht als fünf Fehlalarme zählt

Die Verzögerung ist bei einem IDS oft die interessantere Zahl als die Trefferquote — ein Meldeausfall, der nach 30 s auffällt, ist etwas anderes als einer, der nach 20 Minuten auffällt.

## Was das für `build_features.py` heißt

Nicht viel, und das ist gut: die Fenster und Merkmale bleiben dieselben wie beim Angreifer. Drei Ergänzungen:

1. **Schicht 1 braucht keine Merkmalsmatrix**, sondern läuft direkt auf `prepared/` — als eigenes kleines Skript, nicht als Teil der Feature-Pipeline.
2. **Schicht 2 braucht ein Label je Fenster im Sinne „normal / nicht normal"**, nicht „welches Ereignis". Das ist die Trennung der Label-Räume, die im Feature-Set-Entwurf steht.
3. Für Schicht 2 dürfen **Sensorereignisse nicht als Anomalie zählen** — ein geöffnetes Fenster ist für den Betreiber Normalbetrieb. Die Positivklasse sind ausschließlich die Angriffsszenarien.

## Was sich daraus für die Arbeit ergibt

Der Vergleich der beiden Schichten ist selbst ein Ergebnis und trägt die Diskussion zu RQ4:

- Was findet Schicht 1 allein, bei welcher Fehlalarmrate?
- Was findet Schicht 2 allein?
- Was findet nur die Kombination?
- Und vor allem: **gibt es einen Angriff, den Schicht 2 findet und Schicht 1 nicht?** Wenn ja, ist der Aufwand für das Modell belegt. Wenn nein, ist auch das ein ehrliches und berichtenswertes Ergebnis — nämlich dass in einem so deterministischen System Regeln ausreichen.

Diese letzte Frage ist meiner Meinung nach die stärkste, die dein IDS-Teil stellen kann.

---

# Nachtrag 16.09.2026 — braucht der Betreiber überhaupt Feature-Sets und ein trainiertes Modell?

Die Frage lässt sich seit dem Prototyplauf **mit Zahlen** beantworten statt mit einer Einschätzung. Zwei getrennte Antworten.

## Feature-Sets: ja, aber sie kosten dich nichts mehr

Die Fenster und die Merkmalsmatrix existieren bereits — dieselben 499 Fenster, dieselben Spalten wie beim Angreifer. Der Betreiber braucht daran genau zwei Änderungen:

1. anderes Label: `is_attack` statt `event_class`
2. andere Normalklasse: Baselines **und** Ereignisruns (siehe unten)

Das ist ein Aufruf von Stufe C, kein zweiter Aufbau. Die Frage „brauche ich Feature-Sets" ist damit praktisch beantwortet: sie sind schon da.

## Trainiertes Modell: **nein, nicht zur Erkennung deiner drei Szenarien**

Alle drei geplanten Angriffe verletzen eine aufzählbare Regel, und die Schwellen haben gemessenen Abstand zum Normalbetrieb:

| Szenario | Regel, die zuerst auslöst | gemessener Normalwert | Schwelle | Abstand |
|---|---|---|---|---|
| Meldeausfall | Watchdog je Knoten | max. **7,77 s** über alle 499 Fenster | 30 s | Faktor 3,9 |
| Gerät verstummt | Watchdog je Knoten | dito | 30 s | Faktor 3,9 |
| unerwarteter Beitritt | Beacon Request / Association / Transport Key | **null Vorkommen** in 38 Runs | > 0 | absolut |

Dagegen das Einklassenmodell, gemessen, Leave-one-run-out:

| | Fehlalarme | Alarme/Tag |
|---|---:|---:|
| Watchdog 30 s | **0** | **0** |
| Isolation Forest, bestes contamination (0,005) | 1,4 % | **31,0** |

**Die Regel ist kostenlos, parameterfrei und perfekt. Das Modell kostet 31 Alarme am Tag und hat bisher nichts gefunden, was die Regel nicht auch findet.** Das ist kein Zwischenstand, der sich mit mehr Daten dreht — es ist die direkte Folge davon, dass das System ein deterministischer Automat mit Zeitkonstanten auf vier signifikante Stellen ist.

Zur Fairness: die 1,4 % sind auf nur 487 Normalfenstern ohne `B-LONG` gemessen, also pessimistisch. Mit 24 h Baseline wären es rund 2600 Fenster. Aber selbst eine Halbierung landet bei 15 Alarmen am Tag, und brauchbar wird es erst unter 0,1 % ≈ 2 Alarme am Tag.

## Trotzdem bauen — aus einem anderen Grund

RQ4 fragt nicht „baue ein funktionierendes IDS", sondern ob der Betreiber Anomalien erkennen kann. Die stärkste Aussage, die dein IDS-Teil treffen kann, ist:

> In einem derart deterministischen System genügen spezifikationsbasierte Regeln; ein gelerntes Modell findet nichts zusätzlich und erzeugt dabei 31 Fehlalarme am Tag.

Dieser Satz ist **nur zulässig, wenn du das Modell gebaut und gemessen hast.** Ohne Schicht 2 hast du dieselbe Behauptung ohne Beleg — und das ist genau die Stelle, an der im Kolloquium nachgefragt wird. Ein negatives Ergebnis ist ein Ergebnis, aber nur ein gemessenes.

Der Aufwand dafür ist gering, weil Fenster und Merkmale stehen: Schicht 2 ist ein `IsolationForest` auf `B-ALL` und eine Tabelle Fehlalarmrate gegen Alarme pro Tag.

## Ein Szenario fehlt — und es ist das interessanteste

Alle drei geplanten Angriffe sind **aufzählbar**, deshalb gewinnt Schicht 1 per Konstruktion. Das macht den Vergleich schwach: man hat Schicht 2 keine faire Chance gegeben.

Vorschlag für ein viertes Szenario, das Schicht 1 **prinzipiell nicht sehen kann**:

> **Sensor blind gemacht.** Magnet am Türkontakt fixieren bzw. Bewegungsmelder abkleben, dann das Fenster öffnen bzw. durch den Raum gehen.

Der Knoten pollt weiter im 7,49-s-Takt, der Frame-Counter läuft monoton, niemand tritt bei, die Sicherheitsheader stimmen. **Keine einzige Regel wird verletzt** — es fehlt nur das 52-Byte-Frame, das hätte kommen müssen. Das ist der klassische Einbrecherangriff auf eine Alarmanlage und liegt damit genau im Threat Model deiner Arbeit.

Ob Schicht 2 das findet, ist offen und ehrlicherweise fraglich: das Modell müsste die *Abwesenheit* eines erwarteten Ereignisses bemerken, und wie oft ein Fenster normalerweise geöffnet wird, ist keine Systemkonstante, sondern Nutzerverhalten. **Genau deshalb ist es das lehrreichste Szenario.** Findet Schicht 2 es, ist der Modellaufwand belegt. Findet sie es nicht, hast du eine saubere, belegte Grenze der metadatenbasierten Erkennung — und das ist für eine Masterarbeit das bessere Ergebnis als ein weiterer Treffer.

Aufnahmeaufwand: ein Run wie ein normaler Ereignisrun, nur mit Magnet bzw. Klebeband. Etwa 10 Minuten.

## Zusammengefasst

| | brauchen? | warum |
|---|---|---|
| Fenster + Merkmalsmatrix | **ja** | existieren bereits, zwei Zeilen Konfiguration |
| Schicht 1, Regeln | **ja, das ist der Kern** | null Fehlalarme, erklärbar, deckt alle drei geplanten Szenarien |
| Schicht 2, Einklassenmodell | **ja, aber als Vergleichsmaßstab** | ohne sie ist „Regeln genügen" eine Behauptung statt eines Ergebnisses |
| Viertes Szenario „Sensor blind" | **empfohlen** | erst damit hat Schicht 2 eine faire Chance, und die Grenze wird messbar |
