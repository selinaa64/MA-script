# `build_features.py` — Vorgehen

Stand 16.09.2026.

## 1. Architektur: einmal rechnen, sechsmal zusammenstellen

Die sechs Feature-Sets unterscheiden sich in genau drei Dingen: **welche Kanäle**, **welche Runs**, **welches Label**. Die Fenster selbst sind bei allen identisch — das ist die Voraussetzung dafür, dass `A-ZB` gegen `B-ZB` oder `B-ZB` gegen `B-ALL` überhaupt eine Aussage ist.

Deshalb drei Stufen statt sechs Skripte:

```
Stufe A   build_windows.py    -> features/_windows/windows.csv
          Welche Zeitintervalle gibt es, und was ist darin passiert?
          Unabhaengig vom Feature-Set.

Stufe B   build_features.py   -> features/_windows/window_features.csv
          Alle Merkmale, beide Kanaele, fuer JEDES Fenster.
          Spalten mit Praefix zb_ und eth_.
          Unabhaengig vom Feature-Set.

Stufe C   make_feature_set.py -> features/<ID>_v01/features.csv + manifest.json
          Spalten waehlen (Kanaele), Zeilen waehlen (Config, Split),
          Label setzen. Sechsmal aufgerufen.
```

Der Gewinn: die Zigbee-Merkmale werden **einmal** berechnet. Wenn sie in `A-ZB` und `B-ZB` unterschiedlich wären, wäre der Vergleich der beiden wertlos — und genau das passiert, wenn man sechs Skripte schreibt und eines später anfasst.

`window_features.csv` wird bei rund 3000 Fenstern und 40 Spalten etwa 1 MB groß. Das rechnet in Sekunden und passt bequem in den Speicher.

---

## 2. Der Anker — hier weiche ich von `sec:fensterrandbedingungen` ab

In 3b steht: Fenster am 52-B-Zigbee-Anker ausrichten, nicht am Label. **Für die Merkmalsfenster ist das falsch, und zwar aus einem Grund, den ich beim Schreiben nicht bedacht hatte.**

Der Zigbee-Anker ist eine **Größe aus dem Zigbee-Kanal**. Richtet man die Fenster daran aus, bekommt das Feature-Set `A-ETH` Fenster, deren Lage aus einem Kanal stammt, den der Angreifer dort gar nicht hat. Das ist ein Leck: die eth0-Merkmale würden über ein Intervall gerechnet, das jemand mit Funkzugang präzise gelegt hat.

Und es ist kein theoretisches Leck. Der ETH-Block liegt in Config C zwischen **−3,6 s und +0,01 s** relativ zum Label — bei drei Sekunden Verschiebung fällt er rein oder raus.

**Also: Anker ist das manuelle Label.** Es ist kanalneutral, für jedes Ereignis vorhanden und bevorzugt keinen Kanal.

Zwei Nebeneffekte, beide gut:

- Der Versatz Label → Sensormeldung schwankt (bei Erschütterung bis 3,2 s). Das Ereignis sitzt damit an einer **jitternden Position** im Fenster. Beim Zigbee-Anker läge es immer exakt gleich, und das Modell könnte „schau an Position X" lernen statt das Muster.
- Die Zahl aus 3b bleibt gültig: dort steht bereits, dass am Label verankert **≥ 37 s** nötig sind.

Die Regel in 3b bleibt richtig für die **deskriptive Analyse** — wenn man misst, wie lange die Rückstellung dauert, will man den präzisen Anker. Ich würde den Abschnitt entsprechend zweiteilen.

---

## 3. Fensterlänge: `[Label − 5 s, Label + 35 s]`, also 40 s

Hergeleitet aus drei Messwerten:

| Anforderung | Wert |
|---|---|
| längster gemessener Abstand Label → Rückstellung | **33,6 s** (E-S-B run04, Trial 3) |
| ETH-Block beginnt vor dem Label | bis **3,6 s** |
| kleinster Abstand eines Labels zum Rand des Gültigkeitsfensters | **37,8 s** (E-W-B run04) |

Daraus: nach dem Label mindestens 33,6 s, verfügbar sind 37,8 s → **+35 s**. Vor dem Label mindestens 3,6 s → **−5 s**.

Ein längeres Fenster geht nicht, ohne dass in zwei Runs Fenster abgeschnitten würden. Ein kürzeres schneidet die Rückstellung der Erschütterung ab.

Nachbarereignisse fallen nicht hinein: der kürzeste Abstand im Datensatz ist 60 s.

---

## 4. Zwei Aufgaben, ein Labelfeld

`windows.csv` bekommt beide Label-Räume nebeneinander:

| Spalte | Angreifer | Betreiber |
|---|---|---|
| `event_class` | `window_open` · `window_close` · `motion` · `shock` · `none` | ignoriert |
| `is_attack` | ignoriert | `0` / `1` |

Damit lassen sich aus derselben Matrix **drei** Aufgaben fahren:

1. **Detektion (Angreifer):** `event_class != none` — liegt überhaupt ein Ereignis im Fenster?
2. **Klassifikation (Angreifer):** welche der vier Klassen, nur auf Ereignisfenstern.
3. **Anomalie (Betreiber):** `is_attack` — Sensorereignisse gehören zur Normalklasse.

Aufgabe 1 und 2 getrennt zu führen ist wichtig, und warum, steht im nächsten Abschnitt.

---

## 5. Der Befund, der das Vorgehen ändert: 52 Byte ist fast eine Signatur

Ich habe die Rahmenlängen der vier Baselines gegen die Ereignisruns gehalten:

| Datei | Anzahl 52-Byte-Frames |
|---|---:|
| B-A run01 | **0** |
| B-B run01 | **0** |
| B-C run01 | **0** |
| B-D run01 | **0** |
| jeder Ereignisrun | **genau so viele wie Sensormeldungen** |

In keiner Baseline kommt ein einziges 52-Byte-Frame vor. In den Ereignisruns entspricht ihre Zahl exakt der Zahl der Long-Poll-Meldungen — in `E-W-C run01` 24 zu 24, in `E-M-C run01` 10 zu 10, im GEN-Run 22 zu 22.

**Damit ist Aufgabe 1 auf dem Zigbee-Kanal mit einem Schwellwert gelöst, ohne jedes Modell.** Das ist kein Problem, sondern ein starkes Ergebnis für RQ1: ein passiver Angreifer mit Funk-Sniffer erkennt, *dass* ein Ereignis stattfand, allein an der Rahmenlänge — ohne Entschlüsselung, ohne Training.

Es hat aber drei Konsequenzen für das Vorgehen:

**a) Die interessante Aufgabe ist die Klassifikation, nicht die Detektion.** Alle vier Ereignistypen erzeugen 52-Byte-Frames. Der Absender trennt nur grob: `0x7995` ist Bewegung, `0x748c` ist Fenster **oder** Erschütterung — beide Dienste sitzen auf demselben Knoten. `window_open` gegen `window_close` gegen `shock` auseinanderzuhalten geht nur über das zeitliche Muster. Dort verdient das Modell sein Geld.

**b) Zwei Zigbee-Varianten bauen: mit und ohne Längenhistogramm.** Sonst fragt der Prüfer zu Recht, ob das Modell mehr gelernt hat als „zähle die 52er". Die Variante ohne Längenmerkmale beantwortet: was schafft die reine Zeitstruktur?

**c) Für eth0 gibt es nichts Vergleichbares.** Dort ist schon die Detektion schwer, und in Config A unmöglich. Der Kontrast zwischen den Kanälen ist damit selbst ein Ergebnis.

---

## 6. Merkmalsliste v01 — bewusst klein

Je Kanal über das Fenster, alles aus `prepared/`:

**Beide Kanäle**

| Merkmal | Warum |
|---|---|
| Paketzahl, Byte-Summe | Grundvolumen |
| mittlere und maximale Paketgröße | |
| Paket- und Byterate | vergleichbar über Fensterlängen hinweg |
| IAT: Mittel, Median, Maximum, Standardabweichung | |
| Zahl der Blöcke (Lücke > 2 s) | trägt laut K41 und K47 die Information |
| mittlere Blockgröße, größte Blockgröße | in Config C trennt die Größe (K47) |
| kleinster und größter Blockabstand | in Config B trennt der Abstand (K41) |
| Abweichung vom erwarteten Takt | 31,3 s bei Client, 20,1 s bei App — das Kernmerkmal |

**Nur Zigbee**

| Merkmal | Warum |
|---|---|
| Frames je Absender `0x748c`, `0x7995`, `0x0000` | trennt Bewegung von den anderen |
| Anteil ACK, Poll, NWK | Grundrauschen gegen Nutzlast |
| **Längenhistogramm 43/45/49/52 Byte** | in der Variante *mit* Längen |
| Zahl der Frames mit Sicherheitsheader | |

**Nur eth0**

| Merkmal | Warum |
|---|---|
| Pakete je Port (443, 8444, sonstige) | 8444 nur im Betreiber-Set |
| TCP-Flags gezählt | RST-Häufigkeit ist der Fingerabdruck des Clients (K39) |
| Zahl verschiedener Gegenstellen | |
| Pakete zur dominanten Gegenstelle | in Config C liegt dort das Signal |

Rund 30 Spalten. Das reicht für den ersten Durchlauf. **Nicht** aufnehmen: alles, was über das Fenster hinausreicht — „Zeit seit dem letzten Ereignis", Position im Run, Run-Nummer. Solche Merkmale lesen den Versuchsplan statt das Ereignis.

---

## 7. Die Negativbeispiele — Auswahl gehört in Stufe C

Stufe A erzeugt **alle** Kandidaten: nicht überlappende 40-s-Fenster über die gesamte freie Zeit aus `busy_intervals.csv`. Stufe C wählt daraus aus, nach der Regel, die wir festgelegt haben:

- Zeitschnitt je Langzeitaufnahme: erste zwei Drittel Training, letztes Drittel Fehlalarmmessung, dazwischen ein Schutzabstand von einer Fensterlänge
- Deckelung je Run, damit keine Aufnahme die Klasse dominiert
- Schichtung nach Config, soweit Config C es zulässt

Jede dieser drei Zahlen steht im `manifest.json` des jeweiligen Sets, nicht im Code.

---

## 8. Reihenfolge des Bauens

1. **`build_windows.py`** — nur die Fensterliste, noch keine Merkmale. Danach prüfen: Zahl der Positivfenster je Klasse und Config gegen `events.csv`, kein Fenster außerhalb des Gültigkeitsfensters, keine Überlappung zwischen Positiv- und Negativfenstern.
2. **`build_features.py` mit fünf Merkmalen** — Paketzahl, Bytes, Rate, maximales IAT, Blockzahl. An zwei bekannten Runs von Hand nachrechnen.
3. **Restliche Merkmale ergänzen.**
4. **`make_feature_set.py` für `A-ZB`** — ein Set, ein Modell, eine Zahl.
5. **Die übrigen fünf Sets.**

Schritt 1 und 2 sind der Kern. Wenn die Fensterliste stimmt und fünf Merkmale nachrechenbar sind, ist der Rest Fleißarbeit.

---

## 9. Was ich vorher von dir wissen will

**Die Fensterlänge.** 40 s ist aus den Daten hergeleitet, aber sie ist auch eine Festlegung: sie bestimmt die Zahl der Alarme pro Tag beim IDS (2160 Fenster/Tag statt 2469 bei 35 s) und die Zahl der verfügbaren Negativbeispiele. Wenn du lieber bei den 35 s aus der bisherigen Bandbreite bleiben willst, geht das — dann wird in zwei Runs die Rückstellung der Erschütterung knapp.

Sag mir, ob 40 s in Ordnung ist, dann fange ich mit `build_windows.py` an.

---

# Nachtrag 16.09.2026 — alle Anwendungsfälle auf einmal oder erst der Angreifer?

## Die Architektur nimmt der Frage die Schärfe

**Stufe B weiß nichts von Feature-Sets.** `build_features.py` rechnet alle Spalten für beide Kanäle über jedes Fenster, unabhängig davon, wer sie später benutzt. „Für alle Anwendungsfälle bauen" kostet dort **nichts** — es ist derselbe Durchlauf.

Was du wirklich entscheidest, ist: **wie viele Sets instanziierst du in Stufe C jetzt schon.** Und da lautet die Antwort: zuerst eines, aber nicht aus dem Grund, den ich gestern genannt hätte.

Zwei Dinge müssen allerdings **von Anfang an** in Stufe A stehen, sonst baust du sie zweimal:

1. **Beide Labelräume nebeneinander** in `windows.csv`: `event_class` *und* `is_attack`.
2. **Alle Kandidaten für Negativfenster**, also auch die aus `B-LONG`. Die Auswahlregel (Zeitschnitt, Schutzabstand, Deckelung) gehört in Stufe C, nicht in Stufe A.

## Reihenfolge

| | Set | Aufwand | Warum jetzt / warum später |
|---|---|---|---|
| 1 | Stufe A + B vollständig | ~1 Tag | einmal, für alles. Nicht nach Anwendungsfall aufteilen. |
| 2 | **`A-ZB`** | ~½ Tag | Das einzige Set, das **heute vollständig auswertbar** ist: 182 Positivbeispiele über 36 Runs. Und es braucht die Negativauswahl noch gar nicht — die Klassifikation läuft nur auf Ereignisfenstern. |
| 3 | **`B-ZB`** | ~½ Tag | Gleiche Spalten, nur anderes Label und andere Zeilen. Seit der Nachrechnung mit `B-LONG` ist die **Fehlalarmseite messbar und gut**: 0,00 % auf 718 ungesehenen Fenstern (8 h) bei 3,3 % Alarmen auf ungesehenen Sensorereignissen. Das ist eine Tabelle, die du schon in die Arbeit schreiben kannst. |
| 4 | `A-ZB-strikt` | gering | fällt als Config-Filter ab |
| 5 | `A-ETH`, `A-BOTH` | gering | **erst nach den zweiten A/C-Runs.** Heute stehen sie auf 40 Ereignisfenstern, und genau dort schwanken die Ergebnisse (`A-BOTH` 0,455 gegen `A-ZB-strikt` 0,659). |
| 6 | `B-ALL` | gering | nach `B-ZB`, als Vergleich „was bringt der API-Zugang" |

## Der Grund, der die Reihenfolge wirklich bestimmt

**Aufnahmen verderben, Auswertungen nicht.** Der Aufbau ist zweimal ausgefallen. Die zweiten A/C-Runs (107 min) und die Angriffsszenarien blockieren jeweils ein ganzes Feature-Set bzw. eine ganze Forschungsfrage — Stufe C dagegen läuft in einem Nachmittag, wann immer du willst.

Konkret: **Punkte 1–3 bauen, dann aufnehmen, dann 4–6.** Nicht zwei Wochen an Stufe C feilen, während der Testaufbau steht.

## Was der 24-h-Lauf zusätzlich geändert hat

Drei Zahlen aus früheren Notizen sind überholt (Einzelheiten in Kapitel 62 der Anmerkungen):

- **Detektion ist nicht 1,000.** Die 52-Byte-Regel produziert **12 Fehlalarme pro Tag** — `0x748c` schickt alle 7201,35 s ± 0,02 s einen 52-B-Statusbericht. Regel: 0,9955, Modell: 0,9947, je 0 bzw. 2 verpasste Ereignisse. Der Takt ist so stabil, dass er sich herausrechnen lässt, aber die Einschränkung gehört benannt.
- **Das IDS-Modell kostet keine 31 Alarme am Tag.** Das war ein Artefakt von 487 Trainingsfenstern. Mit der Langzeitbaseline: 0 messbare Fehlalarme, Auflösungsgrenze 0,139 %.
- **`B-ZB` schlägt `B-ALL`.** Die eth0-Merkmale erzeugen im Einklassenmodell Fehlalarme, statt welche zu verhindern.

Und eine methodische Lehre, die in die Arbeit gehört: **eine 15-Minuten-Baseline kann keinen Prozess mit Periode über 15 Minuten sehen.** Elf solcher Baselines haben den 2-h-Takt nicht gefunden, die erste 24-h-Aufnahme sofort. Jede Aussage der Form „kommt im Normalbetrieb nie vor" ist nur so stark wie die längste Baseline — auch die 24-h-Aufnahme deckt einen 12-h-Takt nur zweimal ab.
