# Feature-Sets: Entwurf für `build_features.py`

Stand 15.09.2026. Grundlage: der geprüfte Pipeline-Lauf mit 38 Runs.

## 1. Deine Überlegung, geordnet

Zwei Rollen mit **verschiedenen Fragen, verschiedenen Datenzugängen und verschiedenen Labels**:

| | Angreifer (P1) | Betreiber (IDS) |
|---|---|---|
| Wer ist das | fremde Person in Funkreichweite oder am Netz | Admin des eigenen Systems |
| Was will er wissen | *Welches Ereignis ist passiert?* | *Ist der Verkehr normal?* |
| Positivklasse | Sensorereignisse | Angriffe / Störungen |
| Sensorereignisse sind für ihn | das Ziel | **normaler Betrieb** |
| Zugang zum lokalen API-Client | **nein** | ja |
| Zugang zur Long-Poll-Meldung | nein | ja, aber siehe Abschnitt 4 |
| Forschungsfrage | RQ1, RQ2, RQ3 | RQ4 |

**Wichtig und leicht zu übersehen:** die beiden Rollen brauchen nicht nur andere Merkmale, sondern **andere Labels**. Für den Angreifer ist ein Fensterereignis die Positivklasse, für den Betreiber gehört es zur Normalität. Dieselbe Merkmalsmatrix kann deshalb nicht für beide Aufgaben verwendet werden — die Trennung muss schon in `build_features.py` stattfinden und nicht erst beim Training.

Beim Angreifer kommen zwei Dimensionen dazu:

**Kanalzugang** — was kann er überhaupt mitschneiden?

1. nur Zigbee (Funk-Sniffer in Reichweite)
2. nur eth0 (Zugang zum Netzsegment des Controllers)
3. beide, zeitlich korreliert

**Zustand beim Opfer** — App offen oder geschlossen. Er kann ihn weder wählen noch kennen. Der API-Client läuft beim Opfer **nicht**, also darf er auch nicht in seinen Trainingsdaten vorkommen. Für den Angreifer sind damit nur **Config A** (App zu) und **Config C** (App offen) zulässig.

## 2. Was die Daten dazu sagen

Drei Befunde aus dem geprüften Datensatz, die den Entwurf tragen.

### Befund 1: Der Zigbee-Kanal ist unabhängig von der Config

Paketrate auf Zigbee, je Ereignistyp und Config:

| Typ | A | B | C | D |
|---|---|---|---|---|
| Fenster | 1,06 | 1,07–1,10 | 1,06 | 1,06–1,09 |
| Bewegung | 0,88 | 0,82–0,84 | 0,84 | 0,85–0,86 |
| Erschütterung | 1,15 | 1,00–1,14 | 1,22 | 1,12 |

Die Streuung **zwischen** den Configs ist so groß wie die **innerhalb** einer Config. Der API-Client und die App verändern den Funkverkehr nicht — sie sind IP-seitige Abonnenten und greifen nicht in die Sensor-Controller-Kommunikation ein.

**Konsequenz:** für ein reines Zigbee-Modell darf der Angreifer auf **alle 38 Runs** trainieren, obwohl sein Opfer keinen API-Client hat. Das ist keine Annahme, sondern belegbar — und der Beleg ist gleichzeitig ein Experiment: auf B/D trainieren, auf A/C testen. Hält die Leistung, ist die Invarianz gezeigt und das Angreifermodell validiert.

Ohne diesen Befund stünden dem Angreifer 40 Positivbeispiele zur Verfügung. Mit ihm sind es 182.

### Befund 2: Der eth0-Kanal ist vollständig von der Config bestimmt

Byterate auf eth0, dieselbe Aufteilung:

| Typ | A | C | B | D |
|---|---|---|---|---|
| Fenster | 76 | 280 | 586–646 | 765–776 |
| Bewegung | 93 | 252 | 466–493 | 640–651 |
| Erschütterung | 113 | 260 | 535–588 | 683–706 |

Vier Bänder **ohne jede Überlappung**, Faktor 10 zwischen A und D. Ein eth0-Modell, das auf B/D trainiert wurde, sieht bei einem Opfer ohne API-Client einen Verkehr, den es nie gesehen hat.

**Konsequenz:** für eth0 gilt deine Regel ohne Abstriche — nur A und C.

### Befund 3: Unter Config A trägt eth0 überhaupt kein Ereignissignal

Aus den Einzelanalysen von heute:

| Config | Ereignisse auf eth0 erkennbar |
|---|---|
| A (App zu, kein Client) | **0 von 10** |
| C (App offen, kein Client) | **10 von 10** |
| B (App zu, Client an) | ja, über den Blockabstand |

Das ist kein Datenproblem, sondern ein Ergebnis: **der eth0-Angreifer ist vollständig davon abhängig, dass das Opfer die App offen hat.** Bei geschlossener App gibt es auf IP-Ebene nichts zu sehen — der Controller schickt nur seinen periodischen 300-s-Cloud-Kontakt.

Das beantwortet einen Teil von RQ3 unabhängig vom Modell und gehört so in die Arbeit.

## 3. Die Feature-Sets

### Angreifer

| ID | Kanäle | Trainingsdaten | Testdaten | Beantwortet |
|---|---|---|---|---|
| **A-ZB** | Zigbee | alle Configs (Invarianz nach Befund 1) | A/C | Reicht ein Funk-Sniffer? |
| **A-ZB-strikt** | Zigbee | nur A/C | A/C | Kontrollvariante ohne die Invarianzannahme |
| **A-ETH** | eth0 | nur A/C | A/C | Reicht der IP-Verkehr allein? |
| **A-BOTH** | beide, zeitlich korreliert | nur A/C | A/C | Bringt die Kombination etwas über Zigbee hinaus? |

`A-ZB-strikt` ist der Rückfall, falls die Invarianz im Test nicht hält. Er kostet fast nichts, weil er dieselbe Fensterdefinition verwendet.

Jedes dieser Sets wird in **drei Zuschnitten** ausgewertet:

| Zuschnitt | Bedeutung |
|---|---|
| **A+C gepoolt** | der realistische Fall — der Angreifer kennt den App-Zustand nicht |
| nur A | Ablation: App zu |
| nur C | Ablation: App offen |

Der gepoolte Zuschnitt ist der, der in die Ergebnisse gehört. Die beiden anderen zeigen, wie viel der unbekannte App-Zustand kostet.

### Betreiber

| ID | Kanäle | Daten | Beantwortet |
|---|---|---|---|
| **B-ZB** | Zigbee | alle Runs | Was sieht der Betreiber funkseitig? |
| **B-ALL** | Zigbee + eth0 **inklusive Port-8444-Metadaten** | alle Runs | Das bestmögliche Modell mit allen Rechten |

Der Vergleich `B-ZB` gegen `B-ALL` ist ein eigenes Ergebnis: er beziffert, **was der Admin-Zugang zum lokalen API-Verkehr tatsächlich bringt**.

Und der Vergleich `A-ZB` gegen `B-ZB` beziffert, **was der Angreifer gegenüber dem Betreiber verliert** — bei identischem Kanal, nur mit anderen erlaubten Trainingsdaten.

**Sechs Feature-Sets insgesamt**, davon vier für den Angreifer und zwei für den Betreiber. Jedes mit derselben Fensterdefinition, damit die Zahlen vergleichbar bleiben.

## 4. Zwei Dinge, die vorher entschieden sein müssen

### Wo verläuft die Grenze beim Long-Poll?

Es gibt drei verschiedene Dinge, die leicht durcheinandergehen:

| | Was es ist | Für den Betreiber |
|---|---|---|
| Long-Poll-**Inhalt** (`longpoll_events.jsonl`) | die Meldung im Klartext | **nie** als Merkmal — das ist die Ground Truth, sonst ist die Erkennung zirkulär |
| Port-8444-**Verkehrsmetadaten** (Paketzahlen, Blockgrößen, Blockabstände) | verschlüsselter Verkehr auf der Leitung | zulässig — der Betreiber sieht ihn auf seinem eigenen Netz |
| Long-Poll als **Label** | Zeitstempel der Meldung | zulässig und vorgesehen |

Die mittlere Zeile ist die, über die ein Prüfer stolpern wird. Ich halte sie für zulässig und sinnvoll: verschlüsselte Metadaten sind genau der Gegenstand der Arbeit, und der Betreiber sieht diesen Verkehr ohnehin. Aber es muss **explizit** in der Arbeit stehen, dass nur die Metadaten und nie der Inhalt verwendet werden.

### Die Positivklasse des Betreibers existiert noch nicht

`B-ZB` und `B-ALL` sollen Anomalien erkennen. Deren Positivklasse sind **Angriffe**, und davon gibt es bisher nur `A3-PILOT`. Bis die Angriffsszenarien aufgenommen sind, lassen sich die beiden Betreiber-Sets nur als **Einklassenmodell** bauen — Normalverhalten lernen, Abweichung melden — und mit der Fehlalarmrate auf den Langzeitbaselines bewerten.

Das ist machbar und sogar der übliche Weg für ein IDS. Aber es heißt: die Angriffsaufnahmen sind für RQ4 nicht optional.

## 5. Konsequenz für die Aufnahmen — ich korrigiere mich

Ich hatte heute gesagt, weitere Normal-Aufnahmen seien niedrig priorisiert. Für die A/C-Zellen stimmt das nicht mehr, und der Grund ist diese Aufteilung: **die A/C-Runs sind die einzige Datenbasis der Angreifer-Sets `A-ETH` und `A-BOTH`.**

Aktuell stehen dafür zur Verfügung:

| Klasse | A | C | gesamt |
|---|---:|---:|---:|
| window_open | 5 | 5 | 10 |
| window_close | 5 | 5 | 10 |
| motion | 5 | 5 | 10 |
| shock | 5 | 5 | 10 |
| **Summe** | **20** | **20** | **40** |

Vier Klassen à zehn Beispiele, aus sechs Runs. Für `A-ZB` spielt das dank Befund 1 keine Rolle (dort sind es 182). Für `A-ETH` und `A-BOTH` ist es knapp.

Die zweiten A/C-Runs stehen im Skript bereit (`E-W-A 2`, `E-W-C 2`, `E-M-A 2`, `E-M-C 2`) und würden die Basis auf 70 heben; für `E-S-A 2` und `E-S-C 2` müsste ich zwei Fälle ergänzen, dann sind es 80. Rund zwei Stunden Aufnahmezeit für eine Verdopplung der einzigen Datenbasis zweier Feature-Sets — das ist gut investiert.

**Ein Leak-Risiko dabei:** in den A/C-Runs korreliert das Pausenprotokoll mit dem Ereignistyp — Fenster variabel 90–150 s, Bewegung konstant 220 s, Erschütterung konstant 60 s. Bei Fenstermerkmalen über 35 s ist das unsichtbar. Sobald aber Merkmale wie „Zeit seit dem letzten Ereignis" oder Sequenzmerkmale über mehrere Trials dazukommen, würde das Modell den Ereignistyp am Takt ablesen statt am Ereignis. Solche Merkmale gehören in den A/C-Sets ausgeschlossen, oder die zweiten Runs bekommen abweichende Pausen.

## 6. Wie `build_features.py` das umsetzt

Eine Funktion, parametrisiert — nicht sechs Skripte:

```python
build(feature_set_id, channels, config_filter, label_space, runs)
```

Ausgabe je Set nach dem in `utils/configs.py` vorgesehenen Schema:

```
features/
├── A-ZB_v01/      features.csv + manifest.json
├── A-ZB-strikt_v01/
├── A-ETH_v01/
├── A-BOTH_v01/
├── B-ZB_v01/
└── B-ALL_v01/
```

Ins `manifest.json` gehört je Set:

- die Fensterdefinition (Anker, Länge, Schrittweite) — identisch über alle Sets
- die verwendeten Kanäle und die Liste der Merkmalsspalten
- der Config-Filter und die Begründung
- die verwendeten Runs, getrennt nach Training und Test
- **der Ausschluss des GEN-Runs**
- die Herkunftsregel der Negativbeispiele: Zeitschnitt je Langlauf, Schutzabstand, Deckelung je Run
- bei `B-ALL` ausdrücklich: Port-8444-**Metadaten** ja, Long-Poll-**Inhalt** nein

Die Fensterdefinition bleibt über alle sechs Sets gleich. Nur so ist der Vergleich `A-ZB` gegen `B-ZB` oder `B-ZB` gegen `B-ALL` eine Aussage über den Datenzugang und nicht über die Fensterung.
