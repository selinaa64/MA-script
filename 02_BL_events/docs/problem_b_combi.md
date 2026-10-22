# Problem B: Stresstest `E-COMBI`

**Status: COMBI abgeschlossen und eingefroren am 06.10.2026.** Der Stresstest
ist einmal gelaufen und wird nicht erneut gerechnet. Verfahren, Artefakte,
Kennzahlen und Zusatzanalysen standen vorher fest
(`problem_b_combi.md` Anhang A (ehemals `problem_b_combi_plan.md`), C1 bis C7). **COMBI ändert keine
eingefrorene Wahl** (Abschnitt 9). Development, GEN und COMBI werden nicht zu
einer gemeinsamen Kennzahl vermischt.

Ausgabe: `pipeline_output/holdout/combi/`. Jede Zahl in diesem Dokument
stammt aus den Tabellen dieses Verzeichnisses.

## 1. Technische Integrität des Laufs

| | |
|---|---|
| Lauf | erste Öffnung, 06.10.2026, 09:45:19, Commit `f0f7bee`, Markierung `problem-b-combi-bereit`, Status `abgeschlossen` |
| Basis-Manifest | `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea` (die Artefakte von GEN, unverändert) |
| Code | `eval_combi.py` `ccedaf58fa83a5f8…`, `eval_holdout.py` `ea859be3615e3d23…`, dieselben Prüfsummen wie beim Trockenlauf |
| Geladen | `E-COMBI/run01`, Konfiguration B, Sicht A3 vorhanden; sonst nichts |
| Harte Prüfungen | genau `run01` im Run-Index, Eingabedateien und Long-Poll-Mitschnitt vorhanden, Verkehr auf tcp_8444: bestanden (sonst Abbruch) |
| Ausgabetabellen | Prüfsummen am 06.10.2026 identisch mit `oeffnung.json` |

Prüfsummen der 17 Ergebnistabellen (SHA-256, unabhängig vom Zeilenende):

| Datei | SHA-256 |
|---|---|
| `a1_roots.csv` | `356980ddca684d67dfecc67c882090446a969d8b1d450cd5c5e9560d14dafc9b` |
| `a1a3_roots.csv` | `edec0d90fc71ad2c4892b2294c24c7cc511cc00248f8ec9cbddbe29dcb5831ca` |
| `a2_kandidaten.csv` | `b8bba9bd702fc5a8f8e400e261b1e0900597e55f617e955283e627f2beb421a3` |
| `a3_kandidaten.csv` | `4f478a60d4bb7ae9c1ef82ceeefb120ad13be8bc6cf95baf0296e79919799d32` |
| `anker.csv` | `1bd516949fffe03d995608e1c7da2838bb505e581c5cde31f6cc722de2ca8fc5` |
| `fehlalarme.csv` | `977666ed2d7634ea6fc455b510b821713815e0323e12eaaa6422797c5ac3b9ff` |
| `kennzahlen.csv` | `63c81e36f58b37b96355d66cec994388585b2076d9e7bf481b8820208f09e68c` |
| `klassen.csv` | `0c7407efc827f30762869620b7d9fe6069ce297879b2e1f823492f4ca9626a0f` |
| `laeufe.csv` | `fccf63046614a85e994391b5b30512b05ad7169ea277c76eb204d39a640d6fdd` |
| `ziel_ausgaenge.csv` | `411ed3aa1540538f15e2a71ac29ca4c8c62eb45e39f2b44b6493a2022452c86e` |
| `ziele.csv` | `6294f620a76209e0b680b7ef5d43be37e9db737be23a24e0f0862998257d824b` |
| `zusatz_a3_folge.csv` | `80cd797602cd33c7dcc8b42aa46aedd5434feead8e5cb10948ba8b700f391e37` |
| `zusatz_abstand.csv` | `67ddb2261d59e093132da829b525ea0dd479d04f0158a9a9d869b66d774d8d59` |
| `zusatz_b1.csv` | `235ec04a1dbc20873b0c89429bab83120b95ed2415c6e43f422a82bb9aac4ede` |
| `zusatz_fusion_zuordnung.csv` | `bcb411041bb15c5e44cab2a4583c7fe1bee7b672392eaf6291ce21142e9c5fea` |
| `zusatz_r1.csv` | `447b20fcc2f64158a216a2bab06a76b1eb6b1c685af06db1a1c7bdb4fd87aef5` |
| `zusatz_vibration.csv` | `544a0a904232ffa8b8db179f2b7126551f1d9caac4809a2de96d3ffb8ffcfb43` |

## 2. Datengrundlage

| | |
|---|---|
| Aufnahme | `E-COMBI/run01`, Konfiguration B (App geschlossen, lokaler Client aktiv), ein Run, 0,3652 h, keine Baseline |
| Ablauf | 4 Trials, je OPEN → MOTION → CLOSE in dichter Folge; die Bewegung liegt 2,0 bis 10,0 s um das Öffnen, das Schließen folgt 12,6 bis 16,1 s auf das Öffnen |
| Zielereignisse | 12 mit Funkframe: 4 `window_open`, 4 `window_close`, 4 `motion`. Eine Bewegung (601,8 s) ist `zeit_unsicher` → **11 sichere Ziele** (4 / 4 / 3) |
| nicht vorhanden | eigenständige Erschütterung als Ziel |
| Folgemeldungen | 4 induzierte Erschütterungen (je nach dem Öffnen), 4 Rückstellungen |
| A1-Roots | 16 (12 Ziele einschließlich des unsicheren, 4 Rückstellungen); A3-Kandidaten 20 |

`Macro-F1_observed` ist das Mittel der F1 über **(window_open, window_close,
motion)**, bestimmt aus den Labels. Es ist nicht mit dem Macro-F1 über vier
Klassen des Entwicklungssatzes und nicht mit dem Wert von GEN (zwei Klassen)
vergleichbar. Fehlalarm = jeder Alert, der kein korrekt gemeldetes
Zielereignis ist. Ohne Baseline gibt es keine Fehlalarmrate je Stunde.

**Grenze der Stichprobe:** ein Run, 4 Trials, 11 Ziele, 3 bis 4 je Klasse.
Die 95-%-Wilson-Intervalle sind breit und nur beschreibend.

## 3. Ergebnistabelle

x/n mit 95-%-Wilson-Intervall. Candidate Recall von A1 und A3 ist 11/11
[0,74; 1,00]; alle Ziele sind Roots (`zusatz_r1.csv`: kein
`immediate_followup`).

| Sicht | Variante | Modell | Ausgang | Alerts | richtig | Fehlalarme | Macro-F1_observed (open, close, motion) |
|---|---|---|---|---|---|---|---|
| A1 | primary und secondary | LR, RF, D7 | B0 | 15 | 7/11 [0,35; 0,85] | 8 | 0,6667 |
| A1 | primary und secondary | LR, RF, D7 | **B1_trigger** | 11 | **7/11** [0,35; 0,85] | **4** | **0,6667** |
| A1+A2 | primary und secondary | LR, RF, D7 | B0, B1_trigger | wie A1 | wie A1 | wie A1 | 0,6667 |
| A3 | primary = secondary | Regel | A3 | 11 | 11/11 [0,74; 1,00] | 0 | 1,0000 |
| A1+A3 | primary = secondary | LR | strict | 11 | 11/11 [0,74; 1,00] | 0 | 1,0000 |
| A1+A3 | primary = secondary | LR | fallback | 11 | 11/11 [0,74; 1,00] | 0 | 1,0000 |
| A2 | primary und secondary | G1 + RegelA2 | – | 0 | 0/11 [0,00; 0,26] | 0 | 0 |

Alle zwölf A1-Zeilen haben dieselben Zahlen: An den 11 Zielen entscheiden
LR, RF und D7 der pooled- wie der B-Variante identisch. Je Klasse:

| Klasse | A1 (jede Variante, jedes Modell, B0 und B1_trigger) | A3, A1+A3 strict, A1+A3 fallback |
|---|---|---|
| window_open | 4/4 [0,51; 1,00] \| Precision 1,0 \| F1 1,0 | 4/4 [0,51; 1,00] \| 1,0 \| 1,0 |
| window_close | 0/4 [0,00; 0,49] \| 0 \| F1 0 | 4/4 [0,51; 1,00] \| 1,0 \| 1,0 |
| motion | 3/3 [0,44; 1,00] \| 1,0 \| 1,0 | 3/3 [0,44; 1,00] \| 1,0 \| 1,0 |

Macro-F1_observed von A1 = (1 + 0 + 1) / 3 = 0,6667.

## 4. A1: alle vier Schließen werden `shock`

Aus `a1_roots.csv` und `ziele.csv`:

| Ziel | zweiter 52-B-Frame | Vorhersage (6 Modellzeilen) |
|---|---|---|
| 4 × open | ja | `window_open` |
| 3 × motion (und die unsichere) | ja | `motion` |
| 4 × close | **nein** | **`shock`** |

Die vier Schließen einzeln:

| CLOSE bei | nach dem Öffnen desselben Fensters | nach Beginn der induzierten Erschütterung | Vibration aktiv | Abstand zur vorigen Zielhandlung (gleich welcher Sensor) | Rückstellung danach |
|---|---|---|---|---|---|
| 66,3 s | 15,8 s | 13,7 s | ja | 13,8 s (Bewegung) | +32,7 s |
| 366,0 s | 12,6 s | 10,6 s | ja | 12,6 s (Öffnen) | +32,4 s |
| 608,0 s | 16,1 s | 14,3 s | ja | 6,2 s (unsichere Bewegung) | +32,2 s |
| 854,1 s | 12,9 s | 11,2 s | ja | 12,9 s (Öffnen) | +32,3 s |

Gemeinsames Muster: Jedes Schließen liegt im aktiven Vibrationszustand, den
das Öffnen desselben Fensters 10,6 bis 14,3 s zuvor ausgelöst hat, hat
keinen zweiten 52-B-Frame und verschiebt die Rückstellung auf rund 32 s nach
sich. Zusatzanalyse 2 (`zusatz_vibration.csv`, A1 primary LR, B1_trigger):
im aktiven Zustand 0/4 richtig, außerhalb 7/7. Zusatzanalyse 1
(`zusatz_abstand.csv`): in der Gruppe 4,5 bis 34 s 1/5 richtig (das Öffnen
bei 841,2 s, 8,0 s nach einer Bewegung), in den übrigen Gruppen 6/6. Das
ist dasselbe Muster wie im Live-Stresslauf (12/12 Handlungen im aktiven
Zustand als `shock`) und bei zwei der vier A1-Fehler in GEN.

Deutung (gekennzeichnet): Ohne den zweiten 52-B-Frame ist ein Schließen im
Zigbee-Verkehr nicht von einer Erschütterung zu unterscheiden; drei
verschiedene Verfahren, darunter die Regelbaseline D7, die nur die 52- und
51-B-Zähler sieht, entscheiden deshalb gleich. Die vollständige
Merkmalssignatur der vier Roots steht nicht in den Ausgaben (exportiert ist
nur `zweiter_52_vorhanden`); sie wird nicht nachgerechnet. Aus dem Muster
wird keine Regel abgeleitet.

Unterschiede zwischen den Modellen gibt es nur an Rückstellungen, nicht an
Zielen: Primary-RF benennt die Rückstellung bei 398,4 s `window_close`,
Secondary-LR die bei 398,4 und 886,4 s (`fehlalarme.csv`). Das ändert weder
die Fehlalarmzahl noch F1(close), weil ohne richtigen Treffer Precision und
Recall 0 bleiben.

## 5. B1_trigger

Primary LR: B0 15 Alerts, 7 richtig, 8 Fehlalarme (4 Rückstellungen als
`shock`, 4 Schließen als `shock`); B1_trigger 11 Alerts, 7 richtig, 4
Fehlalarme (nur die vier Schließen). Die vier Schließen heißen `shock`,
erneuern den Zustand, und die Rückstellungen 32,2 bis 32,7 s später liegen im
Fenster 29,9 bis 33,6 s: 4/4 unterdrückt, kein Ziel unterdrückt
(`zusatz_b1.csv` ist leer). Dasselbe in allen zwölf A1-Zeilen. An den F1 der
beobachteten Klassen ändert B1 nichts, weil es nur Alerts entfernt, die
keiner Zielklasse zugerechnet werden.

## 6. A1+A2 und A2 allein

`a2_kandidaten.csv` ist leer: kein G1-Kandidat im ganzen Run,
`fusion_a2_bei_fokus` an allen 16 Roots 0. A1+A2 ist je Root identisch mit
A1 (alle 96 Vorhersagen, B0 und B1_trigger). A2 allein: Candidate Recall
0/11, 0 Alerts. Das bestätigt für Konfiguration B den Befund aus
Entwicklungssatz und GEN; es ist eine Aussage über diese Operationalisierung
(G1) in B, nicht über A2 allgemein. G2 und G3 wurden nicht gerechnet.

## 7. A3 und A1+A3

A3: 20 Kandidaten, 11 Alerts, 11/11 richtig (open 4/4, close 4/4, motion
3/3), 0 Fehlalarme. Rollen: 11 Alert, 4 Follow-up, 4 Rückstellung, 1
Kandidat ohne Referenz. Nutzlasten 1004 (4), 1006 (4), 1037 (3), 1060 (3),
1835 (4), 1818 (1), 1841 (1). Der Kandidat ohne Referenz (53,7 s, Nutzlast
1841 = 1060 + 781) ist die induzierte Erschütterung des ersten Trials: Der
Block kommt 1,14 s nach dem Funkframe, außerhalb von D6, und wird von der
Follow-up-Regel trotzdem richtig als Follow-up geführt (Öffnen 3,2 s davor).
Alle 4 induzierten Erschütterungen sind Follow-up, alle 4 Rückstellungen
`restore` (`zusatz_a3_folge.csv`). Dasselbe Ergebnis für primary (Tabelle
B+D) und secondary (Tabelle B).

A1+A3: Jeder der 16 Roots hat einen zugeordneten A3-Kandidaten (`a3_fall`
nie „kein A3“); A3 korrigiert alle vier Schließen. strict und fallback:
11/11, 0 Fehlalarme, in beiden Varianten; fallback musste nie auf A1
zurückfallen. `zusatz_fusion_zuordnung.csv`: 16 Roots, 20 Kandidaten, 16
zugeordnet, kein Wettbewerb, kausale Zuordnung identisch mit der gierigen.

Latenz richtiger Alerts (unkorrigiert über Sniffer- und Systemzeit, keine
Driftkorrektur): A1 und A1+A2 4,600 s (fest); A3, strict und fallback
Median 0,238 s, Maximum 0,377 s. Der Versatz der A3-Kandidaten zum Anker
wandert über den Run von +0,009 s auf −0,129 s, wie die bekannte Drift.

## 8. Zusatzanalysen (Übersicht)

| Analyse | Befund |
|---|---|
| 1 Abstand zur vorigen Zielhandlung | A1: 4,5 bis 34 s 1/5, sonst 6/6; A3 und A1+A3 überall vollständig |
| 2 Vibrationszustand | A1: aktiv 0/4, außerhalb 7/7; A3 und A1+A3 4/4 und 7/7 |
| 3 R1 | 12/12 Ziele sind Roots; kein `immediate_followup`, keiner ohne Kandidat |
| 4 B1_trigger | 0 unterdrückte Ziele, 0 nicht unterdrückte Rückstellungen (alle Zeilen) |
| 5 A1+A3 | kein Wettbewerb; kausale = gierige Zuordnung |
| 6 A3-Follow-up | 4/4 induzierte Erschütterungen Follow-up, 4/4 Rückstellungen `restore`, 11/11 Ziele Alert |

## 9. Keine nachträgliche Auswahl

COMBI ändert keine eingefrorene Wahl: Hauptmodell von A1 bleibt die
pooled-LR; strict und fallback bleiben beide; A2, A3-Tabelle, D6 (±0,5 s),
R1, B1_trigger und die Follow-up-Regel bleiben unverändert. Aus den vier
Schließen wird keine Regel abgeleitet.

## 10. Fazit des Stresstests (mit Grenzen)

Im Stresstest hängt das Ergebnis von A1 nicht von der Modellwahl ab: Alle
Verfahren erreichen identisch 0,6667, weil die vier Schließen im aktiven
Vibrationszustand ohne zweiten 52-B-Frame als `shock` benannt werden. Der
Fehler liegt in der Metadatensignatur des Funkverkehrs, nicht im
Klassifikator. B1_trigger entfernt die Rückstellungs-Alerts, ändert an den
Zielen nichts. A2 liefert in B keinen Kandidaten. Der Long-Poll-Seitenkanal
benennt alle 11 Ziele richtig, und die vorab festgelegte Fusion A1+A3
erreicht in strict und fallback 11/11 ohne Fehlalarm. Das gilt für einen Run
mit vier Trials, nur Konfiguration B, ohne eigenständige Erschütterung und
ohne Baseline.

---

# Anhang A: Vorab-Plan des Stresstests (ehemals `problem_b_combi_plan.md`, 05.10.2026, unverändert übernommen)

## Problem B: Plan für den Stresstest `E-COMBI`

**Status: Entscheidungen C1 bis C7 am 05.10.2026 festgelegt; Umsetzung in
`problem_b/eval_combi.py`, Trockenlauf bestanden. `E-COMBI` ist
ungeöffnet.** Für Plan, Code und Trockenlauf wurde nichts aus `E-COMBI`
gelesen. Was über die Aufnahme feststeht (C1), stammt aus der
Versuchsplanung und Aufnahmedokumentation, nicht aus einer Einsicht in die
Daten. Der bekannte Vorfall vom 04.10.2026 (eine Zeile versehentlich
angezeigt) steht unverändert in `docs/holdout_protokoll.md`.

### 1. Zweck und Grenze

- `E-COMBI` ist ein **separater Stresstest**: Wie verhalten sich die
  eingefrorenen Verfahren, wenn Ereignisse verschiedener Sensoren dicht und
  kombiniert auftreten?
- Er ist **keine weitere Modellwahl**. Nach der Einsicht wird nichts
  geändert an: Merkmalen, Modellen, Trainingsdaten, Modellwahl, Regeln, D6
  (±0,5 s), R1, B1_trigger, A3-Follow-up, strict/fallback, A2-Generatoren.
- Das Ergebnis wird als Stresstest berichtet, getrennt von Entwicklungssatz
  und Holdout. Development, GEN und COMBI werden nicht zu einer gemeinsamen
  Kennzahl vermischt. Keine Rangfolge der Verfahren, keine nachträgliche
  Auswahl.

### 2. Entscheidungen C1 bis C7 (ENTSCHIEDEN am 05.10.2026)

| Nr. | Frage | Entscheidung |
|---|---|---|
| C1 | Aufnahme | **ENTSCHIEDEN.** Konfiguration B (App geschlossen, lokaler API-/Long-Poll-Client aktiv); genau ein tatsächlicher Run, `run01`; 4 Trials mit kombinierten Fenster-/Bewegungsabläufen, je Trial OPEN, MOTION, CLOSE; Rohdaten unter `dataset/events/E-COMBI/run01/`. Der frühere Plan mit zwei Runs ist nicht maßgeblich. Beim Öffnen wird hart geprüft: genau `E-COMBI/run01`, Konfiguration B; bei Abweichung Abbruch, keine Anpassung |
| C2 | Varianten | **ENTSCHIEDEN.** A1 und A1+A2: primary = pooled, secondary = B-spezifisch; LR Hauptmodell, RF sekundär, D7 Regelbaseline; B0 und B1_trigger. A2: RegelA2 pooled primary, B-spezifisch secondary. Keine Variante wird aufgrund von COMBI ausgewählt |
| C3 | A3 und A1+A3 | **ENTSCHIEDEN: auswerten.** A3 primary = Tabelle B+D, secondary = Tabelle B. A1+A3 primary = A1 pooled LR + A3 primary, secondary = A1 B LR + A3 secondary; strict **und** fallback berichten, keine Auswahl |
| C4 | A2 allein | **ENTSCHIEDEN: nur G1 + RegelA2** (primary, secondary). Kein G2, kein G3; sie bleiben auf C/D beschränkt, nichts wird nachträglich für B gebaut |
| C5 | Trockenlauf | **ENTSCHIEDEN.** Eigener mechanischer Trockenlauf auf den Entwicklungsruns der Konfiguration B (Abschnitt 5). `E-W-B-GEN` wird nicht erneut ausgewertet; unter dem eingefrorenen GEN-Ergebnis entsteht keine Datei neu |
| C6 | Skript | **ENTSCHIEDEN: eigenes Skript `problem_b/eval_combi.py`.** `eval_holdout.py` bleibt unverändert; seine Funktionen werden importiert. Eigene Befehlszeile, eigener Trockenlauf, eigener Öffnungsmarker, eigene Ausgabe `pipeline_output/holdout/combi/`, eigene Zusatzanalysen. Das Manifest der Artefakte (SHA-256 `0773f261…`) wird unverändert verwendet; nichts wird trainiert |
| C7 | Dokumentation | **ENTSCHIEDEN.** Nach dem Öffnen: `docs/problem_b_combi.md` und ein eigener Abschnitt „Stresstest E-COMBI“ in `docs/problem_b_freeze.md` |

Weitere Festlegungen:

- `Macro-F1_observed` wie bei GEN nur über die tatsächlich vorhandenen
  Zielklassen; der Klassensatz kommt aus den Labels und steht nicht im Code.
- Enthält COMBI wie geplant keine Baseline, wird keine Fehlalarmrate je
  Stunde berichtet, nur absolute Fehlalarme mit Herkunft.
- Fehlalarm = jeder Alert, der kein korrekt gemeldetes Zielereignis ist.
- Wilson-Intervalle nur beschreibend.

### 3. Sichten und Varianten auf COMBI

| Sicht | primary | secondary | Modelle / Ausgänge |
|---|---|---|---|
| A1 | pooled | B | LR (Haupt), RF, D7; je B0 und B1_trigger |
| A1+A2 | pooled | B | LR, RF, D7; je B0 und B1_trigger |
| A3 | Tabelle B+D | Tabelle B | Nutzlasttabelle + Follow-up-Regel |
| A1+A3 | A1 pooled LR + A3 primary | A1 B LR + A3 secondary | strict und fallback |
| A2 | G1 + RegelA2 pooled | G1 + RegelA2 B | – |

Das sind 32 Ergebniszeilen, dieselben wie bei GEN. Nicht gerechnet: G2, G3.

### 4. Zusatzanalysen (vorab festgelegt, nur beschreibend)

Sie ändern keine Entscheidung und leiten keine Schwelle ab; sie zeigen, wo
die bekannten Grenzen greifen.

1. **Abstand zur unmittelbar vorigen Zielhandlung im Run, unabhängig vom
   Sensor:** unter 4,5 s | 4,5 bis 34 s | über 34 s | erste Handlung des
   Runs. COMBI prüft gerade dichte Folgen verschiedener Sensoren (Fenster
   und Bewegung); eine Definition je Sensor würde OPEN → MOTION nicht als
   dichte Folge erfassen. Die Grenzen sind fest: 4,5 s ist die Kontextlänge
   von R1, 34 s liegt knapp über dem Ende des Rückstellungsfensters von
   B1_trigger (33,6 s). R1 selbst bleibt je Knoten und unverändert.
2. **Vibrationszustand:** Zielereignisse zwischen dem Beginn einer
   Erschütterungsmeldung und ihrer Rückstellung (laut Referenz) gegen die
   übrigen.
3. **R1:** Zielereignisse, deren A1-Kandidat `immediate_followup` ist oder
   fehlt.
4. **B1_trigger:** unterdrückte Zielereignisse und nicht unterdrückte
   Rückstellungen, einzeln aufgelistet.
5. **A1+A3:** Wettbewerb um A3-Kandidaten und kausale gegen gierige
   Zuordnung. Nur Bericht; die Auswertung nutzt die eingefrorene gierige
   Zuordnung.
6. **A3-Follow-up-Regel gegen die Referenz.**

Je Gruppe von 1 und 2 und je Ergebniszeile: Zielereignisse, mit Kandidat,
richtig (mit Wilson-Intervall), Alert mit falscher Klasse, kein Alert.

### 5. Umsetzung und Trockenlauf (Stand 05.10.2026)

`problem_b/eval_combi.py` ruft `eval_holdout.werte_aus` unverändert auf und
rechnet danach die Zusatzanalysen aus dessen Tabellen. `eval_holdout.py`
ist seit dem GEN-Lauf nicht verändert.

**Protokollmanifest** `pipeline_output/holdout/combi_manifest.json` (vom
Trockenlauf geschrieben, ohne Zeit): Prüfsumme des Basis-Manifests,
Prüfsummen von `eval_combi.py` und `eval_holdout.py`, Bedingung, erwarteter
Run, Konfiguration, Analysegrenzen 4,5 s und 34 s, Sichten und Varianten.
Geöffnet wird nur mit genau dem Code, der den Trockenlauf bestanden hat.

**Trockenlauf** auf den 19 Entwicklungsruns der Konfiguration B
(`pipeline_output/holdout/combi_trockenlauf/pruefungen.csv`), alle bestanden:

| Nr. | Prüfung | Ergebnis |
|---|---|---|
| K1 | die neun Basistabellen bytegleich mit dem eingefrorenen Trockenlauf des Holdout-Pfads (Ströme, Regeln, Artefakte, Vorhersagen, Kennzahlen) | 9 von 9 |
| K2 | die Gleichheitsprüfungen des Holdout-Pfads gegen die eingefrorenen Entwicklungstabellen | 16 von 16 |
| K3a, K3b | Zusatz 1 und 2 zerlegen die Kennzahlen jeder Ergebniszeile vollständig | je 32 von 32 |
| K3c | je Run genau eine erste Handlung; Gruppen nach den festen Grenzen | 80 Zielereignisse |
| K4 | R1: Ziele als `immediate_followup` wie in `kandidaten_gt.csv`; jedes Ziel hat einen A1-Kandidaten am Anker | 0 (eingefroren 0); 0 von 80 ohne Kandidat |
| K5 | einzeln gelistete nicht unterdrückte Rückstellungen = Kennzahlen | 12 von 12 Zeilen |
| K6 | Wettbewerb und kausale Zuordnung = `fusion_a1a3/zuordnung_qc.csv` | identisch (141 Roots, 234 Kandidaten, 126 zugeordnet, kein Wettbewerb) |
| K7 | A3-Follow-up gegen Referenz: jeder Kandidat genau einmal | 466 |
| K8 | Sperren greifen | acht Fälle gesperrt, erfüllter Fall frei |
| K9 | zweiter Lauf bytegleich | ja (alle 18 Tabellen) |

Der Zweig `--oeffnen` läuft in einer Invariante mit `E-W-B` als
Stellvertreter in einem temporären Verzeichnis: Abbruch bei unsauberem
Arbeitsstand und bei anderen Runs als erwartet (jeweils bevor etwas geladen
oder geschrieben wird), erste Öffnung mit allen 17 Tabellen, bytegleiche
Reproduktion, technischer Rerun.

Die Kennzahlen des Trockenlaufs sind keine Evaluation.

### 6. Sicherungen beim Öffnen

| Wann | Prüfung | Bei Abweichung |
|---|---|---|
| vor allem anderen | Prüfsummen des Basis-Manifests; Protokollmanifest = aktueller Code und aktuelle Festlegungen; Trockenlauf bestanden und bytegleich wiederholt; sauberer Arbeitsstand; Markierung `problem-b-combi-bereit` auf dem aktuellen Commit | Abbruch, nichts geschrieben |
| vor dem Laden | im Run-Index genau `E-COMBI/run01`; alle Eingabedateien vorhanden; Long-Poll-Mitschnitt im Ordner des Runs (lokaler Client) | Abbruch, nichts geschrieben |
| dann | `combi/oeffnung.json` mit Status `begonnen` | |
| vor jeder Entscheidung | Verkehr auf tcp_8444 im Mitschnitt (lokaler Client) | Abbruch, Status vermerkt, nichts ausgewertet |
| nach dem Lauf | geladen genau `E-COMBI/run01`, Konfiguration B, Sicht A3 vorhanden | Abbruch |

**Grenze der Konfigurationsprüfung:** Am Verkehr hart prüfbar ist der lokale
Client. Ob die App geschlossen war, lässt sich nicht ohne eine neue Schwelle
prüfen; dass COMBI Konfiguration B ist, stammt aus der
Aufnahmedokumentation (C1). Die Zahl der G1-Kandidaten steht im Ergebnis
(in B bisher praktisch 0, mit App rund 158 je Stunde) und macht eine
Abweichung sichtbar.

Technische Fehler nach dem Öffnen werden wie bei GEN behandelt (E7):
Korrektur nur der Umsetzung, neuer Commit, `--technischer-rerun NAME`,
ursprüngliche `oeffnung.json` bleibt, Eintrag im Protokoll.

### 7. Erwartungen (vor dem Öffnen notiert)

Aus dem Entwicklungssatz, dem Live-Stresslauf und GEN:

- A1 benennt Fensterhandlungen ohne zweiten 52-B-Frame als `shock`; im
  aktiven Vibrationszustand fehlt dieser Frame. Bei OPEN → MOTION → CLOSE
  in dichter Folge liegt das Schließen voraussichtlich im aktiven Zustand.
- B1_trigger verfehlt Rückstellungen, wenn eine richtig benannte Handlung
  den Zustand nicht erneuert, und kann ein Ziel unterdrücken, das zufällig
  ins Rückstellungsfenster fällt.
- A3-Blöcke können verschmelzen oder später als 0,5 s kommen; Nutzlasten mit
  +781 B sind `unknown`.
- Die Zuordnung der Fusion kann bei dichter Folge erstmals Wettbewerb
  zeigen.
- A2 (G1) liefert in Konfiguration B voraussichtlich keinen Kandidaten.

Treffen diese Erwartungen ein, ist das ein Befund des Stresstests und kein
Anlass für eine Änderung.

### 8. Öffnen

In `02_BL_events`, auf dem markierten Commit mit sauberem Arbeitsstand:

```bash
python problem_b/eval_combi.py --oeffnen
```

Ausgabe nach `pipeline_output/holdout/combi/`. Danach: Eintrag in
`docs/holdout_protokoll.md`, `docs/problem_b_combi.md`, Abschnitt
„Stresstest E-COMBI“ in `docs/problem_b_freeze.md`. Bis dahin den
Trockenlauf nicht erneut starten (er schreibt sein Protokoll neu, der
Arbeitsstand wäre nicht mehr sauber).

#### Nachtrag: COMBI abgeschlossen (06.10.2026)

`E-COMBI` wurde am 06.10.2026 um 09:45:19 auf Commit `f0f7bee` einmal
geöffnet; alle Sperren und Vorprüfungen waren erfüllt, der Lauf ist
abgeschlossen. Ergebnisse: `docs/problem_b_combi.md`; Ablauf:
`docs/holdout_protokoll.md`. Der Plan ist abgearbeitet; nach dem Lauf wurde
nichts an Verfahren oder Artefakten geändert.
