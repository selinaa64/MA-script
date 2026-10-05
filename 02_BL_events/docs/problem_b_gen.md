# Problem B: Auswertung des unabhängigen Holdouts `E-W-B-GEN`

**Status: GEN abgeschlossen und eingefroren am 05.10.2026.** Die Auswertung
ist einmal gelaufen (technischer Rerun `rohdatenpfad`, siehe Abschnitt 1) und
wird nicht erneut gerechnet. Verfahren, Artefakte, Kennzahlen und
Entscheidungen E1 bis E8 standen vorher fest (`docs/problem_b_freeze.md`,
`docs/problem_b_gen_plan.md`). **GEN ändert keine eingefrorene Wahl**
(Abschnitt 10). `E-COMBI` ist weiterhin ungeöffnet.

Ausgabe: `pipeline_output/holdout/gen_technischer_rerun_rohdatenpfad/`.
Jede Zahl in diesem Dokument stammt aus den Tabellen dieses Verzeichnisses.

## 1. Technische Integrität des Laufs

| | |
|---|---|
| Erste Öffnung | 05.10.2026, 18:07:28, Commit `41ddebe`: begonnen, vor jeder Ausgabe abgebrochen (falscher Rohdatenpfad). `holdout/gen/oeffnung.json`, Status `begonnen`, bleibt erhalten |
| Ausgewerteter Lauf | technischer Rerun `rohdatenpfad`, 05.10.2026, 18:22:06, Commit `eee2cdb`, Status `abgeschlossen` |
| Manifest | `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea`, bei beiden Läufen dasselbe; heute erneut nachgerechnet: alle Prüfsummen der Artefakte, des Bezugs, des Live-Modells und der Regel-Module stimmen |
| Geladen | `E-W-B-GEN/run01`, sonst nichts |
| Ausgabetabellen | Prüfsummen heute identisch mit `lauf.json` (unten) |
| Harte Abbruchbedingung | Zuordnung Label → Funkframe ohne API = Ankertabelle: erfüllt (sonst hätte das Skript abgebrochen) |

Der Vorfall der ersten Öffnung und die Korrektur stehen vollständig in
`docs/holdout_protokoll.md`. Nach Sichtung von GEN wurde keine methodische
Entscheidung geändert.

Prüfsummen der Ergebnistabellen (SHA-256, unabhängig vom Zeilenende):

| Datei | SHA-256 |
|---|---|
| `a1_roots.csv` | `d987eb061a2fb2e612930ca084e363d550c0925d29d541698d008c3b8529fec1` |
| `a1a3_roots.csv` | `43a00e3694534673d8d1562392dd7bfdcbc961ddbe0f0bd98a51ee95a7a1564d` |
| `a2_kandidaten.csv` | `b8bba9bd702fc5a8f8e400e261b1e0900597e55f617e955283e627f2beb421a3` |
| `a3_kandidaten.csv` | `e3884cc3f53ef667070e8e1c4256b582fc711df72fad4956179d9e511777da86` |
| `anker.csv` | `3c951b34c859d19ba0d51679b135f4dffdee015ca18e30e2a9cc98a534b6f35c` |
| `fehlalarme.csv` | `b5a5e768c49870f02caafd3086f51c1f827edb1c09702fe5811adc47497b91df` |
| `kennzahlen.csv` | `9807497c8cb69d0a40a80914fbe6c67f7f51ab035562f07951b03117fcccf387` |
| `klassen.csv` | `b68651d104f22f07c5b56712e997f83a5127c8c0f6d1b18f3e17c2de7ab85f50` |
| `laeufe.csv` | `08eaff6fdbae1df95dbb81b51e4c0b7dd23c0d350137264e7b420e6e3e48e405` |

## 2. Datengrundlage

| | |
|---|---|
| Aufnahme | `E-W-B-GEN/run01`, Konfiguration B (lokaler Client, keine App), 1 Run, 0,3002 h |
| Zielereignisse | 10, alle mit sicherem Anker: 5 `window_open`, 5 `window_close` |
| nicht vorhanden | `motion`, `shock` als Zielereignis; keine Baseline |
| Folgemeldungen | 6 induzierte Erschütterungen, 6 Rückstellungen |
| A1-Roots | 16 (10 Ziele, 6 Rückstellungen) |
| A3-Kandidaten | 22 |

`Macro-F1_observed` ist deshalb das Mittel der F1 über **(window_open,
window_close)**. Der Klassensatz wurde aus den Labels des Holdouts bestimmt.
Der Wert ist **nicht** mit dem Macro-F1 über vier Klassen des
Entwicklungssatzes vergleichbar.

Fehlalarm = jeder Alert, der kein korrekt gemeldetes Zielereignis ist. Ein
`shock`-Alert an einem Fenster-Ziel ist ein Fehlalarm; er senkt den Recall
der Zielklasse, aber nicht die Precision von `window_open` oder
`window_close`. Deshalb stehen die Fehlalarme immer neben dem Macro-F1.

**Grenze der Stichprobe:** ein Run, 10 Zielereignisse, 5 je Klasse. Die
95-%-Wilson-Intervalle sind entsprechend breit und nur beschreibend; die
Aktionen stammen aus derselben Aufnahme, eine populationsstatistische
Aussage ist das nicht.

## 3. Ergebnistabelle

x/n mit 95-%-Wilson-Intervall. Candidate Recall von A1 ist in jeder Zeile
10/10 [0,72; 1,00].

| Sicht | Variante | Modell | Ausgang | Alerts | richtig | Fehlalarme | Macro-F1_observed (open, close) |
|---|---|---|---|---|---|---|---|
| A1 | primary (pooled) | **LR** | B0 | 16 | 6/10 | 10 | 0,7500 |
| A1 | primary (pooled) | **LR** | **B1_trigger** | 10 | **6/10** [0,31; 0,83] | **4** | **0,7500** |
| A1 | primary (pooled) | RF | B0 | 16 | 7/10 | 9 | 0,8195 |
| A1 | primary (pooled) | RF | B1_trigger | 11 | 7/10 [0,40; 0,89] | 4 | 0,8195 |
| A1 | primary (pooled) | D7 | B0 | 16 | 3/10 | 13 | 0,2727 |
| A1 | primary (pooled) | D7 | B1_trigger | 10 | 3/10 [0,11; 0,60] | 7 | 0,2727 |
| A1 | secondary (B) | LR | B0 | 16 | 7/10 | 9 | 0,7387 |
| A1 | secondary (B) | LR | B1_trigger | 11 | 7/10 [0,40; 0,89] | 4 | 0,8195 |
| A1 | secondary (B) | RF | B0 | 16 | 7/10 | 9 | 0,8195 |
| A1 | secondary (B) | RF | B1_trigger | 11 | 7/10 [0,40; 0,89] | 4 | 0,8195 |
| A1 | secondary (B) | D7 | B1_trigger | 10 | 3/10 | 7 | 0,2727 |
| A1+A2 | primary, secondary | LR, RF, D7 | B1_trigger | wie A1 | wie A1 | wie A1 | wie A1 |
| A3 | primary = secondary | Regel | A3 | 10 | 9/10 [0,60; 0,98] | 1 | 0,9445 |
| A1+A3 | primary | LR | strict | 9 | 9/10 [0,60; 0,98] | 0 | 0,9445 |
| A1+A3 | primary | LR | **fallback** | 10 | **10/10** [0,72; 1,00] | **0** | **1,0000** |
| A1+A3 | secondary | LR | strict | 9 | 9/10 [0,60; 0,98] | 0 | 0,9445 |
| A1+A3 | secondary | LR | fallback | 10 | 10/10 [0,72; 1,00] | 0 | 1,0000 |
| A2 | primary, secondary | G1 + RegelA2 | – | 0 | 0/10 [0,00; 0,28] | 0 | 0 |

Candidate Recall: A3 9/10 [0,60; 0,98]; A2 (G1) 0/10 [0,00; 0,28].

Je Klasse (Recall x/n [Wilson] | Precision), `klassen.csv`:

| Verfahren | window_open | window_close |
|---|---|---|
| A1 primary LR, B1_trigger | 3/5 [0,23; 0,88] \| 1,00 | 3/5 [0,23; 0,88] \| 1,00 |
| A1 primary RF, B1_trigger | 3/5 [0,23; 0,88] \| 1,00 | 4/5 [0,38; 0,96] \| 1,00 |
| A1 primary D7, B1_trigger | 3/5 [0,23; 0,88] \| 0,50 | 0/5 [0,00; 0,43] \| 0 |
| A1 secondary LR, B1_trigger | 3/5 [0,23; 0,88] \| 1,00 | 4/5 [0,38; 0,96] \| 1,00 |
| A3 | 5/5 [0,57; 1,00] \| 1,00 | 4/5 [0,38; 0,96] \| 1,00 |
| A1+A3 strict | 5/5 [0,57; 1,00] \| 1,00 | 4/5 [0,38; 0,96] \| 1,00 |
| A1+A3 fallback | 5/5 [0,57; 1,00] \| 1,00 | 5/5 [0,57; 1,00] \| 1,00 |

LR (pooled) ist das vorab festgelegte Hauptmodell. RF und die B-spezifische
Variante sind vorab festgelegte sekundäre Zeilen; sie werden berichtet und
nicht ausgewählt.

## 4. A1: die vier falsch benannten Zielereignisse

A1 primary, LR. Alle 10 Ziele sind Root-Kandidaten. Sechs werden richtig
benannt, vier als `shock`:

| t (s) | Ziel | A1 (LR, pooled) | zweiter 52-B-Frame | Lage in der Ereignisfolge |
|---|---|---|---|---|
| 59,2 | open | open | ja | induzierte Erschütterung 1,76 s danach |
| **71,5** | **close** | **shock** | **nein** | 12,3 s nach dem Öffnen, 10,6 s nach Beginn von dessen induzierter Erschütterung: **Vibrationszustand aktiv**; keine neue Erschütterungsmeldung; Rückstellung 32,4 s nach dem Schließen |
| 145,0 | open | open | ja | induzierte Erschütterung 1,71 s danach |
| 213,8 | close | close | ja | induzierte Erschütterung 2,35 s danach |
| **383,7** | **open** | **shock** | **nein** | letzte Rückstellung 137,6 s davor: **kein** Vibrationszustand; dieses Öffnen löst **keine** Erschütterungsmeldung aus |
| 421,5 | close | close | ja | induzierte Erschütterung 2,43 s danach |
| **501,1** | **open** | **shock** | **nein** | letzte Rückstellung 47,1 s davor: **kein** Vibrationszustand; dieses Öffnen löst **keine** Erschütterungsmeldung aus |
| 595,7 | close | close | ja | induzierte Erschütterung 2,46 s danach |
| 782,8 | open | open | ja | induzierte Erschütterung 1,76 s danach |
| **802,4** | **close** | **shock** | **nein** | 19,6 s nach dem Öffnen, 17,8 s nach Beginn von dessen induzierter Erschütterung: **Vibrationszustand aktiv**; Rückstellung 32,4 s nach dem Schließen |

Befund:

- **Die Trennung ist vollständig am Merkmal `zweiter_52_vorhanden`:** Alle 6
  Ziele mit zweitem 52-B-Frame werden richtig benannt, alle 4 ohne werden
  `shock`. Das ist die im Freeze dokumentierte Grenze des Merkmalsraums
  („Schließen ohne zweiten 52-B-Frame wird meist `shock`“), hier auch für
  Öffnen.
- **Zwei der vier Fälle (Schließen bei 71,5 s und 802,4 s)** liegen im
  aktiven Vibrationszustand eines kurz davor geöffneten Fensters. Das passt
  zum Befund des Live-Stresslaufs: Handlungen im aktiven Zustand haben
  keinen zweiten 52-B-Frame, und die Rückstellung verschiebt sich auf rund
  32 s nach der letzten Handlung.
- **Die beiden anderen (Öffnen bei 383,7 s und 501,1 s)** liegen **nicht**
  im Vibrationszustand. Diese Öffnungen haben schlicht keine Erschütterung
  ausgelöst (kein Eintrag in der Referenz, kein A3-Block 1060 danach). Der
  Vibrationszustand ist also nicht die einzige Ursache eines fehlenden
  zweiten Frames.
- Daraus wird keine Regel abgeleitet und nichts nachgestellt.

**B-spezifische LR (secondary)** im Vergleich:

- Sie benennt eines der vier richtig: das Schließen bei 71,5 s
  (`window_close`). Die drei anderen bleiben `shock`. Ergebnis 7/10.
- **Warum B1_trigger hier die Precision gegenüber B0 ändert:** Mit B0 werden
  alle 6 Rückstellungen gemeldet, zwei davon (176,7 s und 454,0 s) als
  `window_close`. Das sind 6 `window_close`-Alerts bei 4 richtigen
  (Precision 0,667, Macro-F1_observed 0,7387). B1_trigger unterdrückt diese
  beiden; es bleiben 4 `window_close`-Alerts, alle richtig (Precision 1,0,
  Macro-F1_observed 0,8195).
- **Welche Rückstellung bleibt als Fehlalarm:** die bei 104,0 s (`shock`).
  Der Zustand wurde vom Öffnen bei 59,2 s ausgelöst. Das Schließen bei
  71,5 s wird hier richtig als `window_close` ohne zweiten Frame benannt und
  erneuert den Zustand deshalb nicht. Die Rückstellung kommt 44,8 s nach dem
  Auslöser und liegt außerhalb des Fensters von 29,9 bis 33,6 s. Mit der
  pooled-LR heißt dasselbe Schließen `shock`, erneuert den Zustand, und die
  Rückstellung (32,4 s danach) wird unterdrückt. Das ist die im Freeze
  genannte Grenze „Rückstellung nach einem Schließen während laufender
  Erschütterung“. Dasselbe gilt für den Random Forest (primary).

**D7:** benennt die 3 Öffnungen mit zweitem Frame richtig, die 3 Schließen
mit zweitem Frame als `window_open` und alle 4 ohne zweiten Frame als
`shock` (3/10).

## 5. B1_trigger

| Verfahren | B0: Alerts / richtig / Fehlalarme | B1_trigger: Alerts / richtig / Fehlalarme | Rückstellungen unterdrückt | Ziele unterdrückt |
|---|---|---|---|---|
| A1 primary LR | 16 / 6 / 10 | 10 / 6 / 4 | 6 von 6 | 0 |
| A1 primary RF | 16 / 7 / 9 | 11 / 7 / 4 | 5 von 6 | 0 |
| A1 primary D7 | 16 / 3 / 13 | 10 / 3 / 7 | 6 von 6 | 0 |
| A1 secondary LR | 16 / 7 / 9 | 11 / 7 / 4 | 5 von 6 | 0 |
| A1 secondary RF | 16 / 7 / 9 | 11 / 7 / 4 | 5 von 6 | 0 |

B1_trigger unterdrückt die Alerts an Rückstellungen deutlich und verliert in
diesem Run kein richtig gemeldetes Ziel. Die verbleibenden Fehlalarme nach
B1_trigger sind falsche Klassen an Zielen (4 bzw. 3) und in drei Zeilen die
eine Rückstellung bei 104,0 s. Keine neue Deduplikationsregel.

## 6. A1+A2 und A2 allein

- `fusion_a2_bei_fokus` ist an allen 16 Roots 0. Es gibt im ganzen Run
  keinen G1-Kandidaten (`a2_kandidaten.csv` ist leer).
- **A1+A2** liefert nach B1_trigger in allen sechs Zeilen dieselben Zahlen
  wie A1. Über alle 96 Vorhersagen (2 Varianten × 3 Modelle × 16 Roots)
  unterscheidet sich eine: Der Random Forest secondary benennt die
  Rückstellung bei 454,0 s `window_close` statt `shock`; B1_trigger
  unterdrückt sie in beiden Fällen. Nur in der Zeile RF secondary B0 ändert
  sich dadurch der Macro-F1_observed (0,8195 → 0,7750).
- **A2 allein:** G1 Candidate Recall 0/10, 0 Alerts.
- GEN bestätigt damit für Konfiguration B den Befund des
  Entwicklungssatzes: Ereignisgekoppelte A2-Kandidaten des Generators G1
  wurden in B nicht beobachtet. Das ist eine Aussage über diese
  Operationalisierung und diesen B-Holdout, keine über A2 allgemein. G2 und
  G3 wurden nicht gerechnet (nur für C und D definiert).

## 7. A3

primary und secondary sind auf GEN identisch (dieselben Meldungsarten an
allen 22 Kandidaten).

| | |
|---|---|
| Candidate Recall | 9/10 [0,60; 0,98] |
| Alerts | 10: 5 `window_open`, 4 `window_close`, 1 `shock` |
| richtig | 9/10; open 5/5, close 4/5 |
| Fehlalarme | 1 (induzierte Erschütterung als `shock`) |
| Macro-F1_observed (open, close) | 0,9445 |
| Kandidaten nach Rolle | 10 Alert, 5 Follow-up, 6 Rückstellung, 1 unbekannt |
| Nutzlasten | 1004 (5), 1006 (4), 1060 (6), 1054 (4), 1835 (2), 1787 (1) |

**Der verfehlte Fall, exakt:**

| Schritt | t (s) | Beobachtung |
|---|---|---|
| Schließen (Ziel `…_0016`), Funkframe = A1-Root | 595,683 | A1 (LR, pooled): `window_close`, zweiter 52-B-Frame vorhanden |
| A3-Kandidat `…_a3_0016` | 596,206 | Nutzlast **1787 B**, Blockfolge `4226\|1551 > neu 1787\|1488`; nicht in der Tabelle → `unknown`, kein Alert |
| Versatz Kandidat − Anker | | **+0,523165 s** → 0,023 s außerhalb von D6 (±0,5 s) → kein Kandidat am Ziel, Referenz „ohne Referenz“ |
| induzierte Erschütterung, A3-Kandidat `…_a3_0017` | 598,056 | Nutzlast 1060 → `shock`; 1,850 s nach dem Kandidaten davor, 2,373 s nach dem Schließen |
| Follow-up-Regel | | braucht einen Kandidaten `window_open` oder `window_close` höchstens 4,5 s davor. Der Kandidat davor ist `unknown` → **Alert `shock`** (der eine Fehlalarm) |

Zwei Dinge treffen hier zusammen, beide als Grenzen im Freeze genannt:

- **Nutzlast 1787** (= 1006 + 781) ist eine der „+781-B“-Varianten, die in
  keiner Tabelle des Entwicklungssatzes stehen. Selbst innerhalb der Toleranz
  wäre der Kandidat `unknown` geblieben.
- **Der Block kommt spät.** Die anderen Kandidaten liegen −0,114 bis
  +0,010 s am Anker; die Varianten mit +781 B liegen später (1835: +0,038
  und +0,100 s; 1787: +0,523 s). Im Entwicklungssatz gab es dasselbe Muster
  (zwei Blöcke 0,98 und 1,11 s nach dem Anker).

D6 bleibt ±0,5 s; die Tabelle wird nicht ergänzt.

Nebenbefund: Der Versatz der regulären Kandidaten wandert über den Run von
+0,010 s (bei 59 s) auf −0,114 s (bei 802 s). Das entspricht der bekannten
Drift der Sniffer-Uhr von rund −165 ppm (`docs/clock_drift_qc.md`).

## 8. A1+A3

Je Root (16 Roots; primary):

| Referenz | A1 (LR, B1_trigger) | A3 am Root | strict | fallback | Roots |
|---|---|---|---|---|---|
| open / close | richtig | dieselbe Klasse | A3-Klasse, richtig | A3-Klasse, richtig | 5 |
| open / close | **`shock`** (falsch) | richtige Klasse | **richtig** | **richtig** | 4 |
| close (595,7 s) | richtig (`window_close`) | **kein A3** in ±0,5 s | **kein Alert** | **`window_close`** über A1 | 1 |
| Rückstellung | unterdrückt | `restore` | kein Alert | kein Alert | 6 |

| | strict | fallback |
|---|---|---|
| Alerts | 9 | 10 |
| richtig | 9/10 [0,60; 0,98] | 10/10 [0,72; 1,00] |
| Fehlalarme | 0 | 0 |
| Ziele ohne Alert | 1 | 0 |
| Macro-F1_observed (open, close) | 0,9445 | 1,0000 |

secondary (A1-LR B, A3-Tabelle B) hat dasselbe Ergebnis: strict 9/10,
fallback 10/10, je 0 Fehlalarme. Dort ist ein A1-Fehler weniger zu
korrigieren (3 statt 4), und die eine von B1_trigger nicht unterdrückte
Rückstellung (104,0 s) wird durch A3 `restore` zu „kein Alert“.

Warum fallback 10/10 erreicht:

- A3 korrigiert die vier Fenster-Ziele, die A1 als `shock` benennt.
- Am einen Ziel ohne zugeordnetes A3 fällt fallback auf A1 zurück, und A1
  benennt dieses Schließen richtig (zweiter 52-B-Frame vorhanden). strict
  enthält sich dort und erreicht 9/10.
- Folgemeldungen von A3 werden keine Fusions-Alerts: Rückstellungen sind
  `restore`, und der `shock`-Alert von A3 allein (598,1 s) hat keinen
  A1-Root, weil R1 die induzierte Erschütterung als `immediate_followup`
  führt.

**Im unabhängigen GEN-Run wurden mit der vorab festgelegten
Fallback-Fusion alle 10 OPEN/CLOSE-Zielereignisse korrekt und ohne
Fehlalarm gemeldet.** Das gilt für einen Run, n = 10, nur Fensterereignisse,
nur Konfiguration B. Über Bewegung, Erschütterung und andere
Konfigurationen sagt es nichts. Dass der eine Fall ohne A3 gerade einer ist,
den A1 richtig benennt, ist in diesem Run so; der umgekehrte Fall (A3 fehlt
und A1 irrt) kam nicht vor und wäre ein Fehler von fallback gewesen.

## 9. Latenz

Für richtig gemeldete Zielereignisse, aus `kennzahlen.csv`:

| Verfahren | Median | Maximum | Bemerkung |
|---|---|---|---|
| A1, A1+A2 | 4,600 s | 4,600 s | feste Entscheidungszeit des Live-Trackers (4,5 s Kontext + ACK-Frist) |
| A3 | 0,238 s | 0,292 s | 9 Alerts |
| A1+A3 strict | 0,238 s | 0,292 s | 9 Alerts, alle über A3 |
| A1+A3 fallback | 0,254 s | 4,600 s | 9 über A3, 1 über A1 |

Bei A3 und der Fusion ist das eine **unkorrigierte Latenz über zwei Uhren**
(Anker auf der Zeit des Zigbee-Sniffers, Blockende auf der Systemzeit des
Pi). Es gibt keine nachträgliche Driftkorrektur. Die Latenz von A3 besteht
im Wesentlichen aus der Blockpause, nach der ein Block als abgeschlossen
gilt.

## 10. Keine nachträgliche Auswahl

GEN ändert keine eingefrorene Wahl:

- Das Hauptmodell von A1 bleibt die pooled-LR. Der Random Forest wird nicht
  Hauptmodell, obwohl er auf GEN ein Ziel mehr richtig benennt (7 statt 6).
- Die B-spezifische Variante wird nicht primary, obwohl sie auf GEN ein Ziel
  mehr richtig benennt.
- A1+A3 strict und fallback bleiben beide als vorab eingefrorene Varianten
  stehen; keine wird ausgewählt.
- A2 wird nicht verändert.
- D6 bleibt ±0,5 s, obwohl der eine A3-Fall 0,023 s außerhalb liegt. Die
  A3-Tabelle wird nicht um 1787 ergänzt.
- Aus der Fallanalyse wird keine Regel abgeleitet.

Die Unterschiede zwischen LR, RF und der B-Variante betragen auf GEN je ein
Zielereignis von zehn und liegen weit innerhalb der Wilson-Intervalle.

## 11. Grenzen

- Ein Run, 0,30 h, 10 Zielereignisse; breite Intervalle.
- Nur Fensterereignisse, nur Konfiguration B.
- Keine Baseline: keine Fehlalarmrate je Stunde, kein 2-h-Bericht.
- A2 mit verbundener App, G2 und G3 sind auf GEN nicht prüfbar.
- Die Ereignisfolge enthält zweimal ein Schließen kurz nach dem Öffnen; das
  ist eine Eigenschaft dieses Runs und prägt die A1-Fehler.
- Latenz von A3 und Fusion über zwei Uhren, unkorrigiert.

## 12. Reproduktion

Der Lauf wird nicht erneut gerechnet. Die Ergebnistabellen sind mit ihren
Prüfsummen (Abschnitt 1) und der Markierung `problem-b-gen-ausgewertet`
festgehalten. Das Skript ist deterministisch (im Trockenlauf und mit einem
Stellvertreter bytegleich wiederholt); eine Wiederholung auf dem Holdout
wäre nur als weiterer technischer Rerun mit demselben Manifest möglich und
ist nicht vorgesehen.
