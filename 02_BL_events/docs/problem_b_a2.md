# Problem B: Sicht A2 allein (G1, G2, G3 und RegelA2)

**Status: FROZEN, eingefroren am 05.10.2026.** G1, G2 und G3 sind gemeinsam
als festgelegte Vergleichsverfahren eingefroren; keines wird als Gewinner
ausgewählt. Ab jetzt werden Generatoren, Merkmale, Regeln und Schwellen nicht
mehr geändert, auch nicht aufgrund von Live-Läufen oder des Holdouts. A1, A3,
A1+A3 und A1+A2 sind eingefroren und unverändert. Alle Zahlen out of fold am
Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die Live-Läufe wurden nicht
verwendet. Generatoren, Schwellen und Merkmale waren vor der Auswertung fest
(Plan vom 05.10.2026); nichts wurde anhand der Ergebnisse angepasst.

## Hauptbefund

**Generator.** G1 hat eine hohe Abdeckung bei sehr hoher Kandidatenrate: in
„C+D combined“ 75 von 79 Zielereignissen, aber 533 Kandidaten ohne Referenz
in den Ereignisruns und rund 176 je Stunde auf den Baselines. G2 und G3 sind
deutlich selektiver (17 bzw. 35 Kandidaten ohne Referenz), verlieren aber
rund ein Viertel der Ziele (57 bzw. 58 von 79).

**Klassenstufe.** Sie ist die engere End-to-End-Grenze: Rückstellung,
induzierte Erschütterung und Erschütterung überlappen in der Signatur, und
Öffnen wird häufig als Schließen benannt.

**End-to-End.** Der beste Wert in „C+D combined“ ist G2 mit Macro-F1 0,449.
Das liegt deutlich unter A1 (LR, B1_trigger) mit 0,818 auf denselben Runs.

**G2 gegen G3.** Am vorab festgelegten Operating Point liefert G3 keinen
praktischen Vorteil gegenüber G2: 58 statt 57 erkannte Ziele, aber 35 statt
17 Kandidaten ohne Referenz in den Ereignisruns; das stärkste G3-Merkmal ist
der relative Abstand.

**A und B.** Im Entwicklungssatz wurden ereignisgekoppelte A2-Kandidaten nur
bei verbundener App (C/D) beobachtet; in A/B lag bei 0 von 118
Zielereignissen ein G1-Kandidat vor.

**Einordnung als Auswertung.** A2-only ist eine kontinuierliche
Offline-Replay-Auswertung, kein bereits vollständig live-deploybarer
Detektor (Abschnitt „Live-Kausalität“).

**Baselines.** Die Raten je Stunde in C (0,25 h), D (0,50 h) und
„C+D combined“ (0,74 h) sind explorativ und unsicher.

Skripte: `problem_b/regeln_a2.py` (Historie, G2, Merkmale von G3),
`problem_b/build_candidates_a2.py` (Blockstrom ohne Referenz),
`problem_b/eval_a2.py` (G3, RegelA2, Auswertung),
`problem_b/qc_a2_historie.py` (QC, nur lesend).
Ausgabe: `pipeline_output/problem_b/a2/`.

## 1. Zwei Stufen

| Stufe | Frage | Baustein |
|---|---|---|
| 1 Generator | Ist dieser A2-Block ereignisartig? | G1, G2, G3 |
| 2 Klasse | Welche Zielklasse hat der Kandidat? | `RegelA2` aus Problem A, je Falte gelernt |

Die beiden Stufen werden getrennt berichtet. Ein schlechter Klassen-Recall
ist kein schlechter Generator-Recall.

**Blockgrundmenge:** Blöcke auf tcp_443, keine Takt-Verbindung, nicht
angeschnitten, keine reine Wiederholung, Nutzlast > 0.

| Generator | Regel | Sichten |
|---|---|---|
| G1 | `cloud_block` aus dem Kern, unverändert: Block der Grundmenge, dessen robuste Klasse nicht auf der Bezugsliste steht | A, B, C, D, pooled, C+D combined |
| G2 | Abstand zum vorigen Block derselben Verbindung / Median der letzten bis zu 5 Abstände < 0,95; mindestens 3 frühere Abstände | C, D, C+D combined |
| G3 | binäre logistische Regression (L2, C = 1, Schwelle 0,5) auf sechs relativen Merkmalen; gleiche Berechtigung wie G2 | C, D, C+D combined |

**RegelA2** (unverändert `train_eval.RegelA2`): die Klasse des
nächstliegenden Trainingswerts der Nutzlast vom Controller, gelernt aus den
Problem-A-Fenstern der Trainingsruns. Sagt sie `idle`, gibt es keinen Alert
(abstain). Selbsttest: gibt in 12 von 12 Falten die eingefrorenen
Problem-A-Vorhersagen wieder. Es gibt keine weitere Regel auf Alert-Ebene:
keine Deduplikation, keine Unterdrückung von Rückstellungen.

**Referenz (nur Bewertung, bei G3 auch Training in den Trainingsruns):**
Zigbee-Anker ±0,5 s, eins zu eins, je Generator getrennt.

### Festlegungen beim Umsetzen

Diese Punkte standen nicht wörtlich im Plan. Sie wurden vor der Auswertung
gesetzt, nicht nachgestellt und am 05.10.2026 bestätigt.

| Punkt | Umsetzung |
|---|---|
| „C+D combined“, Generator | G2 und G3: die Falten des Schemas pooled, aber nur die C- und D-Runs, für das Training von G3 und für den Test. Ein eigenes Faltenschema für C+D gibt es nicht. Der Bezug ist der der pooled-Falte |
| „C+D combined“, Klassenstufe | `RegelA2` ist die bestehende Regel der pooled-Falte aus Problem A (`a2_pooled`) und damit aus den Trainingsfenstern **aller vier Konfigurationen** (A+B+C+D) gelernt. Die beiden Stufen sind also **nicht** beide nur auf C+D trainiert |
| „sicherer Zigbee-Anker“ (G3, positiv) | jeder sichere Anker der Ankertabelle mit Funkframe: Zielereignis, induzierte Erschütterung, Rückstellung. Die Generatorfrage ist „ereignisartig?“, nicht „Primärziel?“ |
| zufällige Positive | Trainingsblöcke, die in ±0,5 s an einem Anker liegen, aber Hintergrund sind (11 von 135 in „C+D combined“), bleiben positiv. Das ist Label-Rauschen aus der vorab festgelegten ±0,5-s-Definition; es wird nicht nachträglich eins zu eins gefiltert oder umdefiniert |
| Alert-Ebene | ausschließlich `RegelA2`; keine Rückstellungs-, Follow-up- oder Deduplikationsregel. Die fehlende Trennbarkeit ist Teil des Befunds |
| negativ „> 5 s von jedem Anker“ | jeder Anker, auch die unsicheren |
| Median der Historie = 0 | Verhältnis nicht definiert (NaN), Median-Imputation je Trainingsfalte |
| Schwelle 0,5 | Kandidat bei p > 0,5 |
| Historie der fünf Größen neben dem Abstand | die letzten bis zu 5 früheren Blöcke derselben Verbindung |
| Candidate Recall | gegen Zielereignisse. Kandidaten an Rückstellungen und induzierten Erschütterungen werden getrennt gezählt und sind keine Fehlkandidaten |

## 2. QC der Historienlogik (vor G2 und G3)

`problem_b/qc_a2_historie.py`, nur lesend.

| Frage | Befund |
|---|---|
| Was ist „dieselbe Verbindung“? | `tcp_stream` der Aufnahme (tshark), je Run. Im Strom steht nur eine laufende Nummer je Run, keine Adresse und kein Port |
| Wird die Historie bei einem Neustart zurückgesetzt? | Ja, konstruktiv: Die Historie ist nach Verbindung gruppiert, eine neue Verbindung beginnt leer. In den C- und D-Runs des Entwicklungssatzes beginnt aber **keine** Verbindung der Grundmenge innerhalb eines Runs (0 von 44); der Fall ist dort nicht belegt, nur durch Test abgesichert |
| SYN mitten in einer Verbindung? | 20 Blöcke (nur A, B), alle reine Wiederholungen und damit nicht in der Grundmenge |
| Blöcke nach FIN/RST in derselben Verbindung? | 1 (B-LONG, Abschlussmeldung), keiner in C, D |
| Lange Abstände in C, D | keine. Baselines: größter Abstand 20,35 s bei Median 20,14 s. Ereignisruns: größter 22,11 s |
| Verschieben lange Abstände den Median? | In den C- und D-Baselines weicht der Historienmedian in 0 von 375 berechtigten Blöcken um mehr als 5 % vom Median der Verbindung ab (Bereich 0,997 bis 1,004) |

Was der QC zusätzlich zeigt:

- In C und D besteht die Grundmenge je Run aus zwei Verbindungen mit Takt:
  der App-Verbindung (Abfrage alle rund 20,14 s) und einer Verbindung mit
  Lebenszeichen alle 10,00 s (Klasse `35|31`), dazu einzelne Blöcke. Die
  Lebenszeichen stehen auf der Bezugsliste und sind keine G1-Kandidaten,
  gehören aber zur Grundmenge von G2 und G3.
- Die ersten vier Blöcke jeder Verbindung sind nicht berechtigt. Bei 20 s
  Takt sind das rund 80 s am Anfang jedes Runs.
- Die Blockpause auf tcp_443 ist in den Bezügen `A_f1` und `pooled_f1`
  1,000 s, in allen anderen 1,778 s. Die Blöcke der ersten Falte von
  „C+D combined“ sind deshalb etwas anders geschnitten als in C und D. Das
  stammt aus den eingefrorenen Bezügen und wurde nicht geändert.
- Die Takt-Verbindungen erkennt der Kern am häufigsten DNS-Namen der ganzen
  Aufnahme (siehe „Live-Kausalität“).

Kein methodischer Fehler der Historie gefunden; G2 und G3 wurden wie geplant
umgesetzt.

### Live-Kausalität

- **Die Historie von G2 und G3 ist kausal:** Sie nutzt nur frühere Blöcke
  derselben Verbindung (durch Invariante geprüft).
- **Die vorgelagerte Kennzeichnung `takt_verbindung` ist es nicht streng:**
  Der bestehende Kern bestimmt die Takt-Verbindungen über den häufigsten
  DNS-Namen der **gesamten** Aufnahme. Welcher Name das ist, steht erst nach
  der Aufnahme fest. Die Grundmenge (und damit G1, G2, G3) hängt davon ab.
- Ein Block steht erst fest, wenn die Blockpause verstrichen ist; die
  Nutzlast für `RegelA2` liegt erst dann vor.
- A2-only ist deshalb eine **kontinuierliche Offline-Replay-Auswertung**:
  Der Verkehr wird in zeitlicher Folge ohne Referenz bewertet, aber auf einer
  abgeschlossenen Aufnahme. Ein vollständig live-deploybarer Detektor ist es
  damit noch nicht. An der Technik wurde nichts geändert.

## 3. Generatoren

Testruns: C 6 Ereignisruns und 1 Baseline (0,25 h); D 6 und 2 (0,50 h);
C+D combined 12 und 3 (0,74 h); pooled 30 und 13 (38,72 h).

### Candidate Recall

| Sicht | Ziele | G1 | G2 | G3 | Block in ±0,5 s | davon berechtigt |
|---|---|---|---|---|---|---|
| A | 40 | 0 | – | – | – | – |
| B | 78 | 0 | – | – | – | – |
| C | 40 | 35 | 29 | 28 | 36 | 30 |
| D | 39 | 38 | 27 | 29 | 38 | 31 |
| C+D combined | 79 | 75 (0,949) | 57 (0,722) | 58 (0,734) | 76 | 63 |
| pooled | 197 | 75 (0,381) | – | – | – | – |

Ohne verbundene App (A, B) gibt es an keinem Zielereignis einen
A2-Kandidaten. pooled ist deshalb durch die Konfiguration begrenzt, nicht
durch den Generator.

Je Klasse, „C+D combined“ (Kandidat / Ziele):

| Klasse | G1 | G2 | G3 |
|---|---|---|---|
| window_open | 20/20 | 14/20 | 15/20 |
| window_close | 20/20 | 17/20 | 17/20 |
| motion | 16/19 | 11/19 | 11/19 |
| shock | 19/20 | 15/20 | 15/20 |

### Kandidaten und Fehlkandidaten

| Sicht | Generator | Kandidaten in Ereignisruns | je Zielereignis | davon ohne Referenz | ohne Referenz je h | Kandidaten auf Baselines | je h |
|---|---|---|---|---|---|---|---|
| A | G1 | 1 | 0,03 | 1 | 0,6 | 15 | 1,20 (0,88 ohne Sonderintervalle) |
| B | G1 | 0 | 0 | 0 | 0 | 60 | 2,35 (0,99) |
| C | G1 | 337 | 8,4 | 274 | 157,9 | 45 | 181,7 |
| C | G2 | 61 | 1,5 | 6 | 3,5 | 2 | 8,1 |
| C | G3 | 61 | 1,5 | 7 | 4,0 | 1 | 4,0 |
| D | G1 | 335 | 8,4 | 267 | 158,3 | 86 | 173,2 |
| D | G2 | 65 | 1,6 | 11 | 6,5 | 0 | 0 |
| D | G3 | 71 | 1,8 | 16 | 9,5 | 6 | 12,1 |
| C+D combined | G1 | 675 | 8,4 | 533 | 155,8 | 131 | 176,0 |
| C+D combined | G2 | 133 | 1,7 | 17 | 5,0 | 2 | 2,7 |
| C+D combined | G3 | 154 | 1,9 | 35 | 10,2 | 4 | 5,4 |
| pooled | G1 | 676 | 3,4 | 534 | 62,8 | 207 | 5,35 (4,38) |

In C und D liegen keine Sonderintervalle; die Raten mit und ohne sind dort
gleich. **Die Baseline-Raten je Stunde in C (0,25 h), D (0,50 h) und
„C+D combined“ (0,74 h) sind explorativ und unsicher**; das gilt ebenso für
die Alerts je Stunde in Abschnitt 5.

Kandidaten der Ereignisruns nach Referenz, „C+D combined“:

| Referenz | G1 | G2 | G3 |
|---|---|---|---|
| Zielereignis | 75 | 57 | 58 |
| Ziel mit unsicherem Anker | 1 | 1 | 1 |
| Rückstellung | 47 | 40 | 42 |
| induzierte Erschütterung | 19 | 18 | 18 |
| ohne Referenz | 533 | 17 | 35 |

G1 schlägt bei jeder App-Abfrage an (rund 176 je Stunde). G2 und G3 senken
die Kandidaten ohne Referenz um den Faktor 15 bis 30 und verlieren dafür rund
ein Viertel der Zielereignisse (Abschnitt 6).

### G3: Training und PR-AUC

| Sicht | Falte | Training positiv / negativ | davon positiv ohne G1 | PR-AUC (Test) | Anteil positiv |
|---|---|---|---|---|---|
| C | 1 | 30 / 402 | 1 | 0,892 | 0,054 |
| C | 2 | 31 / 506 | 3 | 0,796 | 0,064 |
| C | alle | | | 0,841 | 0,059 |
| D | 1 | 36 / 530 | 5 | 0,765 | 0,057 |
| D | 2 | 31 / 485 | 2 | 0,736 | 0,060 |
| D | alle | | | 0,725 | 0,059 |
| C+D combined | 1 | 73 / 933 | 6 | 0,829 | 0,064 |
| C+D combined | 2 | 62 / 991 | 5 | 0,782 | 0,062 |
| C+D combined | alle | | | 0,798 | 0,063 |

„alle“ fasst die Wahrscheinlichkeiten beider Falten zusammen; sie stammen aus
zwei Modellen. „Positiv ohne G1“ sind Trainingsblöcke, die zufällig in
±0,5 s an einem Anker liegen, aber Hintergrund sind (meist das
10-s-Lebenszeichen): 11 von 135 in „C+D combined“. Das ist Rauschen in der
Zielgröße, das aus der festgelegten Definition folgt. Schema C, Falte 1 hat
keine Baseline im Training.

Das stärkste Merkmal ist in jeder Falte der relative Abstand (negativer
Koeffizient), also dieselbe Größe wie in G2. Koeffizienten: `g3_training.csv`.

## 4. Klassenstufe: RegelA2

Referenz gegen Ausgang der Regel für die G1-Kandidaten an Zielereignissen:

| Sicht | Referenz | window_open | window_close | motion | shock | abstain |
|---|---|---|---|---|---|---|
| C | window_open | **6** | 0 | 3 | 0 | 0 |
| C | window_close | 0 | **6** | 0 | 2 | 2 |
| C | motion | 1 | 0 | **3** | 1 | 1 |
| C | shock | 0 | 0 | 0 | **10** | 0 |
| D | window_open | **7** | 2 | 0 | 1 | 0 |
| D | window_close | 0 | **9** | 0 | 0 | 1 |
| D | motion | 1 | 1 | **6** | 0 | 1 |
| D | shock | 1 | 1 | 0 | **7** | 0 |
| C+D combined | window_open | **8** | 9 | 2 | 0 | 1 |
| C+D combined | window_close | 2 | **15** | 0 | 0 | 3 |
| C+D combined | motion | 0 | 0 | **11** | 1 | 4 |
| C+D combined | shock | 0 | 0 | 0 | **18** | 1 |

Richtige Klasse am Ziel, G1: C 25 von 35, D 29 von 38, C+D combined 52 von 75.

Kandidaten, die keine Zielereignisse sind (G1, „C+D combined“):

| Referenz | abstain | Alert | davon als |
|---|---|---|---|
| Rückstellung | 2 | 45 | 45 shock |
| induzierte Erschütterung | 1 | 18 | 18 shock |
| ohne Referenz (Ereignisruns) | 360 | 173 | 112 window_close, 55 window_open, 4 shock, 2 motion |
| Baseline | 92 | 39 | 30 window_close, 8 window_open, 1 shock |

Was die Signatur trägt und was nicht:

- **Erschütterung** wird fast immer erkannt (18 von 19), **aber
  Rückstellung und induzierte Erschütterung sehen genauso aus**: 45 von 47
  bzw. 18 von 19 werden `shock`. Die Nutzlast trennt diese drei nicht.
- **Öffnen** ist nur erkennbar, wenn die induzierte Erschütterung im selben
  Block liegt (dann rund doppelte Nutzlast). Sonst sieht es aus wie
  Schließen: in „C+D combined“ 9 von 20 als `window_close`.
- Die Nutzlasten hängen von der Konfiguration ab (Mediane der
  Trainingswerte in D z. B. Bewegung 1333, Schließen 1319, Erschütterung
  1359; in C 1581 bis 1736), und innerhalb einer Klasse streuen sie um
  mehrere hundert Byte (z. B. Bewegung in C 1331 bis 1706). In D allein
  liegen die Klassen wenige Byte auseinander; über C und D gemischt
  überlappen sie.
  Trainingswerte je Klasse: `regel_a2_werte.csv`.
- Die App-Abfrage hat fast dieselbe Nutzlast wie die Ereignisblöcke. Die
  Regel enthält sich bei 360 von 533 Kandidaten ohne Referenz, bei 173 nicht.

## 5. Alerts (Generator + RegelA2)

Macro-F1 der vier Zielklassen und Alerts:

| Sicht | Generator | Macro-F1 | Alerts | richtig | Fehlalarme | Alerts auf Baselines je h | Alerts je Ziel | Ziele mit mehreren Alerts |
|---|---|---|---|---|---|---|---|---|
| A | G1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | G1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| C | G1 | 0,427 | 81 | 25 | 56 | 4,0 | 1,50 | 23 |
| C | G2 | 0,473 | 58 | 21 | 37 | 4,0 | 1,33 | 19 |
| C | G3 | 0,465 | 57 | 21 | 36 | 0 | 1,30 | 18 |
| D | G1 | 0,372 | 205 | 29 | 176 | 38,3 | 1,64 | 22 |
| D | G2 | 0,469 | 54 | 20 | 34 | 0 | 1,28 | 15 |
| D | G3 | 0,483 | 62 | 22 | 40 | 8,1 | 1,31 | 16 |
| C+D combined | G1 | 0,329 | 341 | 52 | 289 | 52,4 | 1,63 | 44 |
| C+D combined | G2 | 0,449 | 113 | 40 | 73 | 0 | 1,33 | 34 |
| C+D combined | G3 | 0,410 | 125 | 39 | 86 | 1,3 | 1,35 | 35 |
| pooled | G1 | 0,210 | 390 | 52 | 338 | 2,25 | 0,66 | 44 |

Recall | Precision | F1 je Klasse, „C+D combined“:

| Klasse | G1 | G2 | G3 |
|---|---|---|---|
| window_open | 0,400 \| 0,110 \| 0,172 | 0,250 \| 0,625 \| 0,357 | 0,250 \| 0,278 \| 0,263 |
| window_close | 0,750 \| 0,090 \| 0,161 | 0,650 \| 0,520 \| 0,578 | 0,600 \| 0,522 \| 0,558 |
| motion | 0,579 \| 0,733 \| 0,647 | 0,421 \| 0,800 \| 0,552 | 0,421 \| 0,667 \| 0,516 |
| shock | 0,900 \| 0,207 \| 0,336 | 0,700 \| 0,200 \| 0,311 | 0,700 \| 0,194 \| 0,304 |

Fehlalarme nach Herkunft, „C+D combined“:

| Herkunft | G1 | G2 | G3 |
|---|---|---|---|
| Rückstellung | 45 | 38 | 40 |
| induzierte Erschütterung | 18 | 17 | 17 |
| falsche Klasse am Ziel | 14 | 10 | 11 |
| ohne Referenz (Ereignisruns) | 173 | 8 | 17 |
| Baseline | 39 | 0 | 1 |

Mit G2 und G3 kommen rund drei Viertel der Fehlalarme von Rückstellungen und
induzierten Erschütterungen: echte Sensormeldungen, die der Generator zu
Recht findet und die die Klassenstufe als `shock` meldet. Die niedrige
Precision von `shock` (0,20) ist deshalb ein Befund der Klassenstufe, nicht
des Generators. Die „Ziele mit mehreren Alerts“ sind dieselben Fälle.

Latenz (richtige Alerts, unkorrigiert über zwei Uhren): Median 1,95 bis
2,03 s, Maximum 3,6 bis 4,1 s. Sie besteht im Wesentlichen aus der
Blockpause: Der Block steht erst fest, wenn 1,78 s nichts mehr kommt.

## 6. C, D und „C+D combined“

- **Generatoren:** In C und D ähnlich. G1 findet 35/40 und 38/39, G2 29/40
  und 27/39, G3 28/40 und 29/39. Die Fehlkandidaten von G1 liegen in beiden
  bei rund 158 je Stunde in Ereignisruns.
- **Klassenstufe:** Je Konfiguration besser als gemischt. Öffnen wird in C
  in 6 von 9 und in D in 7 von 10 Fällen richtig benannt, in „C+D combined“
  in 8 von 20. Grund sind die konfigurationsabhängigen Nutzlasten; die Regel
  der pooled-Falte sieht beide gemischt.
- **Alerts von G1:** D 205 Alerts gegen 81 in C. In D enthält sich die Regel
  bei den App-Abfragen seltener (Baseline: 38 Alerts je Stunde gegen 4 in C).
- Jede Zahl für C und D steht auf 2 Falten und rund 40 Zielereignissen.

## 7. Fehlfälle

Verfehlte Zielereignisse nach Grund (`verfehlt.csv`):

| Sicht | Generator | kein Block in ±0,5 s | Block nicht berechtigt | Block da, kein Kandidat |
|---|---|---|---|---|
| C | G1 | 4 | – | 1 |
| C | G2 | 4 | 6 | 1 |
| C | G3 | 4 | 6 | 2 |
| D | G1 | 1 | – | 0 |
| D | G2 | 1 | 7 | 4 |
| D | G3 | 1 | 7 | 2 |
| C+D combined | G1 | 3 | – | 1 |
| C+D combined | G2 | 3 | 13 | 6 |
| C+D combined | G3 | 3 | 13 | 5 |

- **Kein Block in ±0,5 s (3 bis 4):** Der nächste Block beginnt 0,65 bis
  1,6 s **vor** dem Funkframe und hat die doppelte bis dreifache Nutzlast.
  Deutung (gekennzeichnet): Die Meldung folgt so dicht auf eine App-Abfrage,
  dass beide in der Blockpause zu einem Block verschmelzen; dessen Beginn ist
  der der Abfrage. Betroffen sind in C drei Bewegungen und ein Öffnen, in D
  eine Erschütterung.
- **Nicht berechtigt (13):** Das erste Ereignis jedes Runs liegt 40 bis 55 s
  nach Aufnahmebeginn, beim dritten oder vierten Block der Verbindung. Das
  ist die Folge von „mindestens 3 frühere Abstände“ und der Anlage der Runs,
  kein Fehler der Regel. Es ist der größte Einzelposten: ohne ihn läge G2
  bei 57 von 63 berechtigten Zielen.
- **Block da, kein Kandidat, G2 (6 in „C+D combined“):**
  - 2 Fälle, verschobener Median (E-W-C run01, E-W-D run02, je ein
    Schließen): Nach mehreren Ereignisblöcken in kurzer Folge liegt der
    Median der letzten fünf Abstände bei 9,8 s statt 20,1 s. Das Ereignis
    kommt 9,6 s nach dem vorigen Block, der Quotient ist 0,97 bzw. 0,98.
  - 2 Fälle, kurz vor der fälligen Abfrage (E-W-D run01, zweimal Öffnen):
    Abstand 19,1 und 19,4 s bei Median 20,1 s, Quotient 0,952 und 0,965.
    Ein Ereignis im letzten Zwanzigstel des Takts ist für diese Regel nicht
    sichtbar.
  - 1 Fall, verschmolzen (E-M-D run01): Der Block hat die doppelte Nutzlast
    und den normalen Abstand der Abfrage (Quotient 0,995).
  - 1 Fall (E-M-C run01): Der nächste Block ist ein Lebenszeichen; der Block
    davor beginnt 1,1 s vor dem Funkframe.
- **Fehlkandidaten von G2 (17 in Ereignisruns, 2 auf Baselines):** 12 der 17
  liegen mehr als 10 s von jedem Anker. Knapp die Hälfte sind kleine Blöcke
  der Klassen um `313|186` außerhalb des Takts. Nach einem solchen Block
  läuft die Abfrage im alten Takt weiter, sodass auch die nächste Abfrage
  einen kurzen Abstand hat und Kandidat wird (so die beiden Kandidaten in
  B-C run01).
- **Mein Hinweis vom Plan (Median kippt bei dichten Ereignissen):**
  eingetreten, mit begrenzter Wirkung. In den Ereignis-Testruns von
  „C+D combined“ liegt der Historienmedian an 119 von 644 berechtigten
  Blöcken (ohne die Lebenszeichen `35|31`) unter 19 s (in den Baselines an 0 von 121),
  vor allem in den Fenster-Runs (80). Von den 57 Zielen, die G2 findet,
  haben 2 einen solchen Median; 2 Ziele gehen dadurch verloren (oben). Die
  Regel wurde nicht geändert. Bei dichterer Bedienung als im
  Entwicklungssatz ist mit mehr solchen Fällen zu rechnen.

## 8. Einordnung

- Im Entwicklungssatz wurden ereignisgekoppelte A2-Kandidaten nur bei
  verbundener App (C/D) beobachtet; in A/B lag bei 0 von 118 Zielereignissen
  ein G1-Kandidat vor.
- **Generator:** G1 findet in C und D fast jedes Ziel (75 von 79), erzeugt
  aber rund 176 Kandidaten je Stunde ohne Ereignis (explorativ, 0,74 h). G2
  und G3 sind deutlich selektiver und verlieren rund ein Viertel der Ziele.
- **G2 gegen G3:** Am vorab festgelegten Operating Point liefert G3 keinen
  praktischen Vorteil gegenüber G2: 58 statt 57 erkannte Ziele, aber 35
  statt 17 Kandidaten ohne Referenz in den Ereignisruns; das stärkste
  G3-Merkmal ist der relative Abstand.
- **Klassenstufe:** die engere End-to-End-Grenze. Rückstellung, induzierte
  Erschütterung und Erschütterung überlappen; Öffnen wird häufig als
  Schließen benannt.
- **End-to-End:** bester Wert in „C+D combined“ ist G2 mit Macro-F1 0,449,
  deutlich unter A1 (LR, B1_trigger) mit 0,818 auf denselben Runs.
- Diese Zahlen beschreiben `RegelA2` ohne jede Folgeregel; so ist es
  festgelegt. Ob eine Rückstellungs-Regel die Alerts verbessern würde, ist
  nicht untersucht und nicht Teil dieses Blocks.
- Keine der drei Varianten wird ausgewählt.

## 9. Grenzen

- C und D: je 2 Falten, je rund 40 Zielereignisse, 0,25 und 0,50 h Baseline;
  kein 2-h-Bericht, keine Langzeitaufnahme mit App.
- Absolute Nutzlasten sind system- und konfigurationsspezifisch.
- Verbindungsneustart, lange Lücken und dichte Bedienung kommen in den C-
  und D-Runs nicht vor.
- Referenz und Blockzeit liegen auf zwei Uhren (unkorrigiert, D6
  unverändert).
- Die Erkennung der Takt-Verbindungen im Kern nutzt die ganze Aufnahme;
  A2-only ist eine Offline-Replay-Auswertung (Abschnitt 2).

## 10. Reproduzierbarkeit

```bash
python problem_b/build_candidates_a2.py
```

```bash
python problem_b/eval_a2.py
```

```bash
python problem_b/qc_a2_historie.py
```

Vier Invarianten in `tests/test_invarianten.py`: die Historie sieht nur
frühere Blöcke (`test_a2_historie_regeln`); der Strom ist ohne Referenz und
die Historie je Verbindung aus dem Strom nachrechenbar
(`test_a2_strom_ohne_referenz_und_historie_je_verbindung`); G1 ist der
Generator des Kerns (`test_a2_g1_ist_der_generator_des_kerns`); G3 und
RegelA2 lernen ohne Testruns, RegelA2 gibt Problem A wieder
(`test_a2_training_ohne_testruns`).
