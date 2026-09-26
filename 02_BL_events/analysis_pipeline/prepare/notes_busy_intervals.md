# Sperrintervalle für die Nullverteilung (Stufe 2, Teil A5)

> **Stand 26.09.2026 – die Zahlen unten sind veraltet.** Seit der
> entschlüsselten Zigbee-Referenz (`notes_zigbee_ground_truth.md`) gilt:
> - Ganze Runs werden nur noch ohne **jede** Referenz gesperrt
>   (`no_reference`, früher `no_api_reference`). Das betrifft derzeit keinen
>   Run mehr; die A/C-Ereignisruns sind nicht mehr vollständig gesperrt.
> - Neuer Grund `sniffer_loss`: die volle Spanne jeder Counter-Lücke plus
>   −60/+150 s, in allen Runs.
>
> Aktueller Stand: 432 `sensor_report` und 12 `sniffer_loss`. Die Freifläche
> stammt zu 95,7 % aus ereignisfreien Runs. Neue Prüfung B9, B7 jetzt gegen
> beide Quellen. Die Abschnitte unten werden mit Punkt 5 neu geschrieben.

Erzeugt mit `prepare/build_busy_intervals.py`, geprüft mit
`analysis_pipeline/prepare/helper_busy_intervals.py`.
Ausgabe: `pipeline_output/prepared/ground_truth/busy_intervals.csv`.

> **Alle Zahlen in dieser Datei stammen aus der Ausgabe des Helpers.**
> `python analysis_pipeline/prepare/helper_busy_intervals.py` schreibt nichts und muss
> mit „Alle Invarianten erfüllt" enden.

## 1. Wozu

Negativbeispiele werden als zufällige Zeitfenster aus den Aufnahmen gezogen.
Fällt ein solches Fenster auf ein echtes Ereignis, lernt das Modell
Ereignisverkehr als Normalzustand — und die berichtete Fehlalarmrate ist
falsch, weil ein korrekt erkanntes Ereignis als Fehlalarm zählt.

`busy_intervals.csv` sagt, wo **nicht** gezogen werden darf. Wer alle Zeilen
als gesperrt behandelt, ist auf der sicheren Seite; die Spalte `reason`
erlaubt eine weniger konservative Auswahl.

**Nur für die Zusammenstellung der Datensätze.** Der Detektor darf die Datei
nicht lesen.

## 2. Aufbau

237 Sperrintervalle, eine Zeile je Intervall. Jede Zeile nennt in
`source_event_id`, welches Ereignis sie verursacht hat — die Sperrung ist
damit bis zur einzelnen Meldung rückverfolgbar.

| `reason` | Anzahl | Bedeutung |
|---|---:|---|
| `sensor_report` | 234 | Rand um eine Meldung aus `eval_events.csv` |
| `no_api_reference` | 3 | der **ganze** Run, siehe Abschnitt 4 |

Rand je Meldung: **−60 s bis +150 s**, beschnitten auf das Gültigkeitsfenster
des Runs.

`PRE_ROLL_S = 60` entspricht der Fensterbreite: ein Merkmalsfenster, das 60 s
vor seinem Anker beginnt, darf nicht in ein Ereignis hineinreichen.

`POST_ROLL_S = 150` ist bewusst großzügiger. Es deckt die Fensterbreite ab und
zusätzlich Verkehr, der nach einer Meldung nachläuft, ohne eine eigene Meldung
zu erzeugen — etwa die Ereignisframes ohne API-Entsprechung aus K30. Die
Rückstellung des Erschütterungssensors muss es **nicht** abdecken, denn sie
ist eine eigene Meldung mit eigenem Sperrintervall.

Geprüft (B1–B4): jedes Intervall hat positive Dauer, liegt im
Gültigkeitsfenster seines Runs, ist genau 210 s lang oder am Fensterrand
beschnitten (206 voll, 28 beschnitten), und es gibt genau ein Intervall je
Meldung (234 gegen 234).

## 3. Verbleibende Nullfläche

| | Sekunden | Stunden | Anteil |
|---|---:|---:|---:|
| Gesamtdauer aller 32 Runs | 116 889 | 32,5 | |
| davon frei | 99 864 | 27,7 | **85 %** |
| davon aus ereignisfreien Runs | 96 204 | 26,7 | **96 % der freien Zeit** |

Je Run:

| Run | Dauer | Meldungen | frei |
|---|---:|---:|---:|
| B-LONG/run01 | 86 398 s | 0 | 100 % |
| übrige Baselines (11 Runs) | ~890 s | 0 | 100 % |
| E-M-B/run02–04, E-M-D/run02 | ~1 500 s | 5 | 31 % |
| E-COMBI/run01 | 1 315 s | 20 | 24 % |
| E-W-B, E-W-D | 903–1 087 s | 22–26 | 9–16 % |
| E-S-B/run01, E-S-D/run01 | ~480 s | 10 | **0 %** |
| E-M-A, E-S-A, E-S-C | 475–1 316 s | 0 | **0 %** |

**Der großzügige Rand kostet praktisch nichts.** 96 % der Nullfläche kommt aus
Runs, in denen ohnehin kein Ereignis stattfand — allein B-LONG steuert 24
Stunden bei. Die Event-Runs steuern zusammen unter einer Stunde bei; sie aus
der Nullverteilung ganz herauszuhalten wäre vertretbar, ist aber nicht nötig.

Die kurzen Erschütterungs-Runs sind mit 10 Meldungen auf 480 s vollständig
gesperrt. Das ist kein Defekt, sondern eine Eigenschaft dieser Aufnahmen.

## 4. Die drei ganz gesperrten Runs

**E-M-A/run01, E-S-A/run01, E-S-C/run01** werden über die volle Länge
gesperrt (B5). Sie haben gelabelte Ereignisse, aber keine Long-Poll-Referenz,
weil dort kein lokaler API-Client lief.

Der Grund ist nicht, dass die Ereigniszeitpunkte unbekannt wären — die stehen
in `labels.csv`. Unbekannt ist, ob der Sensor dort **zusätzlich ungelabelt**
ausgelöst hat. Genau das passiert in den Fenster-Runs 46-mal (K26), und ohne
Long-Poll ist es nicht feststellbar.

> **„Keine Ereignisse bekannt" ist nicht dasselbe wie „keine Ereignisse
> vorhanden."**

Würde man nur `eval_events.csv` als Grundlage nehmen, erschienen diese drei
Runs als vollständig frei — obwohl dort 15 gelabelte Ereignisse liegen.

## 5. Die eigentliche Sicherheitsprüfung

**B6 — kein gelabeltes Ereignis liegt in freier Zeit.** Geprüft gegen **alle
137** Sensorereignisse aus `events.csv`, nicht nur gegen die 122, die in
`eval_events.csv` vertreten sind. Damit erfasst die Prüfung genau die 15
Ereignisse, die der Grund für die Sperrart `no_api_reference` sind.

**B7 — keine API-Meldung liegt in freier Zeit.** Alle 234 geprüft.

**B8 — die Nullfläche stammt zu 96,3 % aus ereignisfreien Runs.**

B6 ist die Prüfung, die den Fehler aus K26 endgültig unmöglich macht: sie
schlägt an, sobald ein Ereignis irgendeiner Quelle in ziehbarer Zeit liegt.

## 6. Konsequenzen

### K31 — Negativfenster nur aus freier Zeit ziehen

Jede Ziehung eines Nullfensters prüft gegen `busy_intervals.csv`. Das Fenster
muss **vollständig** außerhalb aller Sperrintervalle des Runs liegen, nicht
nur sein Ankerzeitpunkt — dieselbe Regel wie K13 für das Gültigkeitsfenster.

### K32 — Die Nullverteilung ist stark von B-LONG geprägt

24 der 27,7 freien Stunden stammen aus einem einzigen Run. Werden Nullfenster
gleichverteilt über die freie Zeit gezogen, kommen rund 87 % aus B-LONG und
damit aus einem einzigen Tag mit einem einzigen Verkehrsprofil. Für die
Bewertung ist die Zahl der Fenster je Run mit auszuweisen; eine nach Runs
geschichtete Ziehung ist die Alternative.

### K33 — Bei neuen Aufnahmen erneut prüfen

Die Sperrung eines ganzen Runs greift automatisch, sobald ein Run gelabelte
Ereignisse ohne Long-Poll-Referenz hat. Für künftige Aufnahmen gilt deshalb:
den lokalen API-Client mitlaufen lassen, sonst ist der Run für die
Nullverteilung verloren.

### Keine Konsequenz

- Kein Run muss verworfen oder wiederholt werden.
- Der großzügige Rand muss nicht verkleinert werden; er kostet unter 4 % der
  Nullfläche. `PRE_ROLL_S` und `POST_ROLL_S` stehen als Konstanten oben in
  `build_busy_intervals.py`, falls sich das ändert.
