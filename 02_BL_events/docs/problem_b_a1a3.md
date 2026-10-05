# Problem B, Fusion A1+A3: strict und fallback

**Status: FROZEN, eingefroren am 05.10.2026.** Beide Varianten, strict und
fallback, sind eingefroren; keine wird ausgewählt. Ab jetzt werden Zuordnung,
Varianten und Toleranz nicht mehr geändert, auch nicht aufgrund von
Live-Läufen oder des Holdouts. A1
(`docs/problem_b_freeze.md`) und A3 (`docs/problem_b_a3.md`) sind eingefroren
und unverändert; die Fusion liest nur ihre Ausgaben. D6 (±0,5 s), B1_trigger,
die A3-Tabelle und die A3-Follow-up-Regel sind unverändert. `E-W-B-GEN`,
`E-COMBI` und die Live-Läufe wurden nicht verwendet.

Fusion gibt es nur mit lokalem Client (Konfiguration B und D). Alle Zahlen
out of fold am Entwicklungssatz.

## 1. Festlegungen

Ausgangspunkt ist immer ein **A1-Root**. Die Fusion erzeugt keinen eigenen
Kandidaten; ein A3-Kandidat ohne A1-Root ergibt keinen Fusions-Alert.

**Zuordnung** (`problem_b/regeln_fusion.py`, `paare`): A1-Root und
A3-Kandidat gehören zusammen, wenn der A3-Block höchstens ±0,5 s (D6) vom
Root beginnt. Eins zu eins, engstes Zeitpaar zuerst, jede Seite höchstens
einmal. Keine neu optimierte Toleranz, kein neues Modell und keine neu
optimierte Schwelle.

**Zwei feste Varianten** (`ausgang`); beide werden berichtet, keine wird
ausgewählt:

| A3 am Root | strict | fallback |
|---|---|---|
| klassifizierbar (`window_open`, `window_close`, `motion`, `shock`) | A3-Klasse | A3-Klasse |
| `restore` | kein Alert | kein Alert |
| `shock`, von A3 als Follow-up erkannt | kein Alert | kein Alert |
| `unknown` | kein Alert | A1-Ausgang nach B1_trigger |
| kein A3-Kandidat | kein Alert | A1-Ausgang nach B1_trigger |

Festgelegt (bestätigt am 05.10.2026): A3 `restore` oder Follow-up ergibt in
strict UND fallback keinen Fusions-Alert. Nur „kein A3“ oder `unknown` fällt
bei fallback auf A1 nach B1_trigger zurück. Die Follow-up-Zeile betrifft im
Entwicklungssatz einen Root, und der hat einen unsicheren Anker und geht in
keine Kennzahl ein.

**Kausal gelesen, für einen späteren Live-Betrieb:** Offline ist die
Zuordnung symmetrisch um den Root. Live gilt: Ein A3-Kandidat vor oder beim
Root kann sofort genutzt werden; sonst wird höchstens bis Root + 0,5 s
gewartet; „kein A3“ steht erst danach fest.

**Kausalitäts-QC der Zuordnung** (`zuordnung_qc.csv`). Die gierige Zuordnung
kennt alle Paare eines Runs, ein Betrieb in Zeitreihenfolge nicht. Geprüft:

| Größe | B | D | B+D combined |
|---|---|---|---|
| A1-Roots | 141 | 64 | 205 |
| A3-Kandidaten in ±0,5 s von mehr als einem Root | 0 | 0 | 0 |
| Roots im Wettbewerb um denselben A3-Kandidaten | 0 | 0 | 0 |
| Roots mit mehr als einem A3-Kandidaten in ±0,5 s | 0 | 0 | 0 |
| Runs, in denen die kausale Zuordnung abweicht | 0 | 0 | 0 |

Die kausale Zuordnung (`paare_kausal`, nur für diesen Vergleich) arbeitet die
Roots in Zeitreihenfolge ab, kennt je Root nur A3-Kandidaten, die bis
Root + 0,5 s begonnen haben, und keinen späteren Root; eins zu eins. Geprüft
in zwei Formen: am Ende der Wartezeit der nächstgelegene freie Kandidat, und
sofortige Nutzung eines Kandidaten vor dem Root. Beide ergeben in jedem Run
dieselbe Zuordnung wie die gierige. Der kleinste Abstand zweier Roots ist
6,4 s, der zweier A3-Kandidaten 1,18 s; bei ±0,5 s gibt es deshalb keinen
Wettbewerb. Weicht die kausale Zuordnung je ab, bricht `fusion_a1a3.py` ab.
Die Aussage gilt für den Entwicklungssatz; bei dichterer Bedienung kann
Wettbewerb entstehen.

**A1 je Auswertung:** logistische Regression, out of fold.

| Auswertung | A1-Schema | A3 |
|---|---|---|
| B | B | B |
| D (explorativ) | D | D |
| B+D combined | pooled, nur die B- und D-Runs | B+D combined |

Bei „B+D combined“ sind die Falten von A1 (pooled) und A3 (pooled_BD)
verschieden geschnitten. Beide kennen den bewerteten Run nicht.

Skripte: `problem_b/regeln_fusion.py`, `problem_b/fusion_a1a3.py`. Ausgabe:
`pipeline_output/problem_b/fusion_a1a3/`.

## 2. Zuordnung

| A3 am Root | B | D | B+D combined |
|---|---|---|---|
| klassifizierbar | 77 | 39 | 116 |
| `restore` | 47 | 24 | 71 |
| Follow-up | 1 | 0 | 1 |
| `unknown` | 1 | 0 | 1 |
| kein A3 | 15 | 1 | 16 |

„B+D combined“, nach Referenz:

- 12 Roots ohne A3 sind die 2-h-Berichte in B-LONG.
- 2 Roots ohne A3 sind ohne Referenz (E-M-B, Knoten des Kontaktsensors).
- 2 Zielereignisse ohne A3 in ±0,5 s: der A3-Block kommt 0,98 s bzw. 1,11 s
  nach dem Anker (E-S-D/run01 Erschütterung, E-W-B/run01 Öffnen).
- 1 Zielereignis mit `unknown`: Bewegung mit Nutzlast 1818 (E-M-B/run01).
- Alle 70 Rückstellungs-Roots haben einen A3-Kandidaten `restore`.

A3-Kandidaten ohne A1-Root („B+D combined“): 79 in Baselines (alle
`unknown`), 39 induzierte Erschütterungen (deren A1-Frame ist
`immediate_followup`, kein Root), 1 Rückstellung, 6 ohne Referenz. Keiner
erzeugt einen Fusions-Alert.

## 3. Ergebnisse

A1 allein ist auf denselben Roots gerechnet, damit die Grundmenge gleich ist.
„Fehlalarme“ sind hier alle Alerts, die kein richtig gemeldetes Zielereignis
sind (eine falsche Klasse am Ziel zählt mit).

### B+D combined (117 Zielereignisse, 202 Roots, 26,0 h Baseline)

| Größe | A1, B0 | A1, B1_trigger | strict | fallback |
|---|---|---|---|---|
| Macro-F1 der vier Zielklassen | 0,727 | 0,801 | 0,987 | 0,953 |
| Alerts | 202 | 140 | 114 | 131 |
| davon richtig | 100 | 99 | 114 | 117 |
| Fehlalarme | 102 | 41 | 0 | 14 |
| – falsche Klasse am Ziel | 17 | 16 | 0 | 0 |
| – Rückstellung | 70 | 11 | 0 | 0 |
| – 2-h-Bericht | 12 | 12 | 0 | 12 |
| – ohne Referenz | 3 | 2 | 0 | 2 |
| Zielereignisse ohne Alert | 0 | 2 | 3 | 0 |
| Alerts auf Baselines je Stunde | 0,46 | 0,46 | 0 | 0,46 |
| Alerts je Zielereignis | 1,58 | 1,07 | 0,97 | 1,00 |
| Zielereignisse mit mehreren Alerts | 68 | 8 | 0 | 0 |

Recall | Precision | F1:

| Klasse | A1, B1_trigger | strict | fallback |
|---|---|---|---|
| `window_open` | 0,862 \| 0,962 \| 0,909 | 0,966 \| 1,000 \| 0,983 | 1,000 \| 1,000 \| 1,000 |
| `window_close` | 0,621 \| 0,857 \| 0,720 | 1,000 \| 1,000 \| 1,000 | 1,000 \| 1,000 \| 1,000 |
| `motion` | 1,000 \| 1,000 \| 1,000 | 0,966 \| 1,000 \| 0,983 | 1,000 \| 1,000 \| 1,000 |
| `shock` | 0,900 \| 0,422 \| 0,575 | 0,967 \| 1,000 \| 0,983 | 1,000 \| 0,682 \| 0,811 |

### B (78 Zielereignisse, 25,5 h Baseline)

| Größe | A1, B0 | A1, B1_trigger | strict | fallback |
|---|---|---|---|---|
| Macro-F1 | 0,714 | 0,790 | 0,987 | 0,932 |
| Alerts, davon richtig | 139, 67 | 98, 67 | 76, 76 | 92, 78 |
| Fehlalarme | 72 | 31 | 0 | 14 |
| Zielereignisse ohne Alert | 0 | 1 | 2 | 0 |
| Alerts auf Baselines je Stunde | 0,47 | 0,47 | 0 | 0,47 |

### D (explorativ: 39 Zielereignisse, 0,5 h Baseline)

| Größe | A1, B0 | A1, B1_trigger | strict | fallback |
|---|---|---|---|---|
| Macro-F1 | 0,752 | 0,815 | 0,987 | 1,000 |
| Alerts, davon richtig | 63, 33 | 42, 32 | 38, 38 | 39, 39 |
| Fehlalarme | 30 | 10 | 0 | 0 |
| Zielereignisse ohne Alert | 0 | 1 | 1 | 0 |

D enthält keine Langzeit-Baseline und damit keinen 2-h-Bericht. Dass
fallback dort ohne Fehlalarm bleibt, sagt deshalb nichts über den 2-h-Bericht.

## 4. Wo die Fusion hilft und wo sie schadet („B+D combined“)

Zielereignisse, A1 nach B1_trigger gegen die Fusion:

| A1 nach B1_trigger | strict | fallback |
|---|---|---|
| richtig (99) | 96 richtig, 3 ohne Alert | 99 richtig |
| falsche Klasse (16) | 16 richtig | 16 richtig |
| kein Alert, fälschlich unterdrückt (2) | 2 richtig | 2 richtig |

**Von A3 korrigierte A1-Fehler** (beide Varianten):

- 10 Schließen, die A1 als `shock` meldet, und 1 Schließen, das A1 als
  `window_open` vorhersagt und B1_trigger unterdrückt.
- 3 Öffnen als `shock`, 1 Öffnen als `window_close`.
- 2 Erschütterungen als `window_close`, 1 von B1_trigger fälschlich
  unterdrückte Erschütterung.
- 11 Rückstellungen, die B1_trigger nicht unterdrückt (10 als `shock`, 1 als
  `window_open`): A3 erkennt sie als `restore`.

**Nur strict korrigiert zusätzlich:** die 12 2-h-Berichte und die 2 Roots
ohne Referenz (kein A3 am Root, also kein Alert).

**Durch strict verlorene richtige A1-Entscheidungen (3):**

| Run | Ziel | A3 am Root |
|---|---|---|
| E-M-B/run01 | Bewegung | `unknown` (Nutzlast 1818 in dieser Falte nicht in der Tabelle) |
| E-S-D/run01 | Erschütterung | kein A3 in ±0,5 s (Block 0,98 s nach dem Anker) |
| E-W-B/run01 | Öffnen | kein A3 in ±0,5 s (Block 1,11 s nach dem Anker, Nutzlast 1785) |

Fallback behält alle drei, weil A1 dort richtig liegt.

**Was fallback nicht löst:** die 12 2-h-Berichte (0,46 Alerts je Stunde auf
den Baselines, wie A1 allein) und die 2 Roots ohne Referenz. Dort gibt es
kein A3, und der A1-Ausgang bleibt `shock`.

### Falltabelle („B+D combined“)

| A1-Klasse | B1_trigger | A3 | strict | fallback | Referenz | Roots |
|---|---|---|---|---|---|---|
| shock | shock | kein A3 | – | shock | 2-h-Bericht | 12 |
| shock | – | restore | – | – | Rückstellung | 53 |
| shock | shock | restore | – | – | Rückstellung | 10 |
| window_close | – | restore | – | – | Rückstellung | 5 |
| window_open | – | restore | – | – | Rückstellung | 1 |
| window_open | window_open | restore | – | – | Rückstellung | 1 |
| shock | shock | kein A3 | – | shock | ohne Referenz | 2 |
| shock | – | restore | – | – | ohne Referenz | 1 |
| motion | motion | motion | motion | motion | Ziel motion | 28 |
| motion | motion | unknown | – | motion | Ziel motion | 1 |
| shock | shock | shock | shock | shock | Ziel shock | 26 |
| window_close | window_close | shock | shock | shock | Ziel shock | 2 |
| shock | – | shock | shock | shock | Ziel shock | 1 |
| shock | shock | kein A3 | – | shock | Ziel shock | 1 |
| window_close | window_close | window_close | window_close | window_close | Ziel window_close | 18 |
| shock | shock | window_close | window_close | window_close | Ziel window_close | 10 |
| window_open | – | window_close | window_close | window_close | Ziel window_close | 1 |
| window_open | window_open | window_open | window_open | window_open | Ziel window_open | 24 |
| shock | shock | window_open | window_open | window_open | Ziel window_open | 3 |
| window_close | window_close | window_open | window_open | window_open | Ziel window_open | 1 |
| window_open | window_open | kein A3 | – | window_open | Ziel window_open | 1 |
| motion | motion | motion | motion | motion | Ziel motion, Anker unsicher | 1 |
| window_close | window_close | Follow-up | – | – | Ziel window_close, Anker unsicher | 1 |
| window_open | window_open | window_open | window_open | window_open | Ziel window_open, Anker unsicher | 1 |

Die vollständige Tabelle für B und D steht in `falltabelle.csv`.

## 5. Latenz

Kausal je Root bestimmt, nicht von A1 oder A3 übernommen:

| A3 am Root | strict | fallback |
|---|---|---|
| klassifizierbar, `restore`, Follow-up | sobald der A3-Block abgeschlossen ist, frühestens beim Root | ebenso |
| `unknown` | ebenso | A1 muss entscheiden: Root + 4,6 s |
| kein A3 | „kein A3“ steht bei Root + 0,5 s fest | A1 muss entscheiden: Root + 4,6 s |

4,6 s ist die Wartezeit des eingefrorenen Trackers (Kontext 4,5 s plus
ACK-Frist). Im Replay lag A1 bei 4,6 bis 5,1 s.

Richtig gemeldete Zielereignisse, „B+D combined“ (Median / 90 % / Maximum):

| Drift | strict (114 über A3) | fallback (114 über A3, 3 über A1) |
|---|---|---|
| V0, unkorrigiert | 0,248 / 0,294 / 0,799 s | 0,249 / 0,298 / 4,600 s |
| V1 | 0,301 / 0,315 / 0,847 s | 0,302 / 0,316 / 4,600 s |
| V2 | 0,299 / 0,311 / 0,844 s | 0,299 / 0,313 / 4,600 s |
| V3 | 0,306 / 0,324 / 0,851 s | 0,307 / 0,326 / 4,600 s |

Wo ein A3-Block eingeht, ist das eine **unkorrigierte Cross-Clock-Latenz**
(Root auf der Zeit des Sniffers, Block auf der Systemzeit des Pi); die
Zeilen V1 bis V3 sind reine Sensitivität mit den Varianten der Drift-QC.
Robuster Bereich für den Median: 0,25 bis 0,31 s. Im fallback bestimmen die
drei Alerts über A1 das Maximum.

Die Zuordnung selbst ist mit ±0,5 s auf den unkorrigierten Zeiten gerechnet,
wie in D6 festgelegt. Der Versatz der zugeordneten A3-Blöcke zum Root liegt
zwischen −0,33 und +0,44 s (Median −0,03 s).

## 6. Grenzen

- **Nur B und D.** Ohne lokalen Client gibt es kein A3 und keine Fusion.
- **D ist explorativ** (0,5 h Baseline, kein 2-h-Bericht, zwei Runs je
  Klasse).
- **strict hängt an A3:** jede Lücke von A3 (seltene Nutzlast mit +781 B,
  Block später als 0,5 s) wird zu einem verfehlten Ereignis.
- **fallback erbt A1, wo A3 fehlt:** der 2-h-Bericht bleibt ein Fehlalarm.
- **Absolute A3-Nutzlastsignaturen** sind systemspezifisch (siehe
  `docs/problem_b_a3.md`).
- **Dichte Bedienung ist nicht im Entwicklungssatz.** Der Live-Stresslauf
  (`docs/problem_b_live_beobachtungen.md`) ist keine Entwicklungsdatenquelle
  und hier nicht eingeflossen.
- **Uhren:** Zuordnung und Latenz mischen zwei Uhren; in den kurzen Runs
  bleibt die Drift unter 0,2 s.

## 7. Tests

Drei Invarianten in `tests/test_invarianten.py`: die kausale Zuordnung
(identisch mit der gierigen, kein Wettbewerb), die Regeln (Zuordnung,
strict, fallback) und die Roots (jeder Root einmal, jeder A3-Kandidat
höchstens einem Root, Versatz in ±0,5 s, Ausgänge folgen den Regeln, die
Zuordnung ist die gierige).
