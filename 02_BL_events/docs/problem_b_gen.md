# Problem B: Auswertung des unabhängigen Holdouts `E-W-B-GEN`

**Status: GEN abgeschlossen und eingefroren am 05.10.2026.** Die Auswertung
ist einmal gelaufen (technischer Rerun `rohdatenpfad`, siehe Abschnitt 1) und
wird nicht erneut gerechnet. Verfahren, Artefakte, Kennzahlen und
Entscheidungen E1 bis E8 standen vorher fest (`docs/problem_b_freeze.md`,
`problem_b_gen.md` Anhang A (ehemals `problem_b_gen_plan.md`). **GEN ändert keine eingefrorene Wahl**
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

---

# Anhang A: Vorab-Plan der Holdout-Auswertung (ehemals `problem_b_gen_plan.md`, 05.10.2026, unverändert übernommen)

## Problem B: Plan für die Holdout-Auswertung `E-W-B-GEN`

**Status: Entscheidungen E1 bis E8 am 05.10.2026 festgelegt; Umsetzung in
`problem_b/train_final_holdout.py` und `problem_b/eval_holdout.py`.**
`E-W-B-GEN` ist ungeöffnet. Für Plan und Umsetzung wurde nichts aus
`E-W-B-GEN` oder `E-COMBI` gelesen. Was über den Holdout bekannt ist, hat
die Nutzerin bestätigt (E8): ein Run, Konfiguration B, Fensterereignisse.
Diese Angabe wurde nicht verwendet, um Regeln oder Modelle anzupassen.

### 1. Grundsatz

- Problem B ist eingefroren (`docs/problem_b_freeze.md`, Teile 1 bis 5).
- Das Auswertungsskript wird **vor** dem Öffnen fertiggestellt, nur mit
  Entwicklungsruns trocken getestet, committet und markiert.
- Danach wird `E-W-B-GEN` **genau einmal** ausgewertet.
- Nach dem Öffnen gibt es kein Training, keine Merkmals-, Regel- oder
  Schwellenentscheidung mehr. Das Skript kann technisch nichts anpassen: Es
  lädt nur fertige, per Prüfsumme festgelegte Artefakte.
- Der Holdout misst die eingefrorenen Verfahren. Er wählt nichts aus.

### 2. Was ausgewertet wird

Für den Holdout gibt es keine Falten. Jede Variante braucht genau **ein
finales Artefakt aus allen Entwicklungsruns**, angepasst mit dem
eingefrorenen Verfahren, ohne Suche.

| Variante | finales Artefakt | Stand |
|---|---|---|
| Bezug (Blockpause, robuste Klassen, Bezugsliste, Leerlaufzyklus) | `features/_folds/bezug/alle_baselines.json` | vorhanden |
| A1: Kandidaten, R1, 13 Merkmale | Code, eingefroren | vorhanden |
| A1: LR, pooled | `problem_b/live_modell/lr_kern_abstand.joblib` (Prüfsumme im Manifest) | vorhanden |
| A1: B0, B1_trigger | `problem_b/regeln.py` | vorhanden |
| A3: Generator `lp_zyklus`, Follow-up-Regel | Code, eingefroren | vorhanden |
| A3: Nutzlasttabelle | `problem_b/a3/tabelle_alle_entwicklungsruns.csv` | vorhanden |
| A1+A3: strict, fallback | `problem_b/regeln_fusion.py` | vorhanden |
| A1+A2: LR mit 13 + 1 Merkmalen, pooled | noch zu bauen (alle Fenster des Sets `fusion_a1a2_pooled`, Matrix mit dem Bezug aller Baselines) | **fehlt** |
| A2 allein: G1 | Code + Bezug | vorhanden |
| A2 allein: `RegelA2`, pooled | noch zu bauen (alle Fenster des Sets `a2_pooled`) | **fehlt** |
| A2 allein: G2, G3 | nur für C und D definiert | entfällt für Konfiguration B (Entscheidung E3) |

Stand nach E1 und E2: Gebaut werden für A1, A1+A2 und RegelA2 je eine
pooled- und eine B-Variante (bei A1 und A1+A2 jeweils LR, RF und D7), für A3
je eine Tabelle. Die vollständige Liste mit Prüfsummen steht im Manifest
`pipeline_output/holdout/manifest.json`.

Die Artefakte entstehen in einem eigenen Schritt vor dem Öffnen
(`problem_b/train_final_holdout.py`), mit demselben Verfahren wie in den
Falten (wie `train_final.py` für A1), und werden mit Prüfsumme in das
Manifest geschrieben. Sie haben alle
Entwicklungsruns gesehen; auf Entwicklungsruns angewandt sind sie keine
Evaluation.

### 3. Entscheidungen E1 bis E8 (ENTSCHIEDEN am 05.10.2026)

| Nr. | Frage | Entscheidung |
|---|---|---|
| E1 | Trainingsgrundlage der finalen Artefakte | **ENTSCHIEDEN: zwei Varianten, beide berichtet, keine wird nach GEN ausgewählt.** PRIMARY = pooled bzw. allgemeine Variante. SECONDARY = die zur Holdout-Konfiguration B passende konfigurationsspezifische Variante. Konfigurationsspezifisch gegen pooled ist Teil des eingefrorenen Versuchsdesigns, keine neue Variante |
| E2 | Sekundärmodelle | **ENTSCHIEDEN: ja, wo im Freeze vorhanden.** LR = Hauptergebnis, RF = sekundäre Vergleichszeile, D7 = Regelbaseline; betrifft A1 und A1+A2. A3 bleibt regelbasiert, nichts wird ergänzt |
| E3 | A2 allein auf GEN | **ENTSCHIEDEN: G1 + RegelA2.** G2 und G3 werden NICHT ausgewertet; sie bleiben nach dem Freeze ausschließlich C/D und werden nicht auf B übertragen |
| E4 | Macro-F1 | **ENTSCHIEDEN.** Immer: Anzahl Ziele je vorhandener Klasse, Recall, Precision, F1. Zusätzlich `Macro-F1_observed` = Mittel der F1 nur über Zielklassen, die laut Holdout-Labels mindestens ein Zielereignis besitzen; der Klassensatz steht immer dabei, z. B. `Macro-F1_observed (window_open, window_close)`. Der Wert darf nicht direkt numerisch mit dem Development-Macro-F1 über vier Klassen verglichen werden. Alerts einer im Holdout nicht vorkommenden Klasse bleiben Fehlalarme und werden getrennt gezählt |
| E5 | Unsicherheit | **ENTSCHIEDEN: 95-%-Wilson-Intervalle** für Candidate Recall, Recall je vorhandener Zielklasse und Gesamt-Recall, immer mit Rohzählung x/n. Nur deskriptiv; keine Signifikanztests, keine Aussage „signifikant besser/schlechter“. Die Aktionen stammen aus derselben Aufnahme; die Intervalle sind daher keine starke populationsstatistische Inferenz |
| E6 | Trockenlauf | **ENTSCHIEDEN: kein Pseudo-Holdout.** Nur der mechanische Trockenlauf aus Abschnitt 6. Die bestehenden Out-of-fold-Auswertungen sind bereits die Prüfung auf ungesehenen Runs |
| E7 | Technischer Fehler nach dem Öffnen | **ENTSCHIEDEN.** Nach dem Öffnen: keine Änderung an Merkmalen, keine Modell- oder Regelauswahl, keine Schwellen- oder Toleranzänderung, kein Artefakt wird neu trainiert. Nur echte technische Implementierungsfehler dürfen korrigiert werden: (1) ursprüngliche GEN-Ausgaben und `oeffnung.json` bleiben erhalten, (2) Vorfall in `docs/holdout_protokoll.md`, (3) Korrektur nur auf Umsetzungsebene, (4) neuer Commit, (5) der korrigierte Lauf heißt `technischer Rerun`. „Genau einmal öffnen“ bedeutet: Die erstmalige Einsicht in GEN geschieht genau einmal; deterministische Reproduktionen mit demselben Manifest sind danach zulässig |
| E8 | Inhalt von GEN | **BESTÄTIGT:** `E-W-B-GEN/run01`, Konfiguration B, Fensterereignisse (OPEN/CLOSE). Diese Angabe wird nicht zur Anpassung verwendet. Das Skript schreibt die vorhandenen Klassen nicht fest; die Menge der Zielklassen wird erst beim echten Holdout aus dessen Labels bestimmt |

**Einheitliche Fehlalarm-Definition im Holdout (festgelegt):** Fehlalarm =
jeder Alert, der kein korrekt gemeldetes Zielereignis ist. Also: falsche
Klasse an einem Ziel, Alert an einer Rückstellung, Alert ohne Referenz und
jeder sonstige Hintergrundalert. Das weicht von Teil 1 Abschnitt 3 des
Freeze ab (dort zählen falsche Klassen am Ziel nicht als Fehlalarm; 37 statt
64 bei A1, LR, B1_trigger, pooled) und stimmt mit den Teilen 2 bis 5 überein.
Die alten Development-Ausgaben werden nicht verändert.

#### Varianten auf dem Holdout (aus E1 bis E3)

| Sicht | PRIMARY | SECONDARY | Modelle / Ausgänge |
|---|---|---|---|
| A1 | pooled (Set `a1_pooled`) | B (Set `a1_B`) | LR (Haupt), RF, D7; je B0 und B1_trigger |
| A3 | alle Entwicklungsruns mit A3 (B und D) | nur B | Nutzlasttabelle + Follow-up-Regel |
| A1+A3 | A1 pooled LR + A3 primary | A1 B LR + A3 B | strict und fallback, beide berichtet |
| A1+A2 | pooled (Set `fusion_a1a2_pooled`) | B (Set `fusion_a1a2_B`) | LR (Haupt), RF, D7; je B0 und B1_trigger |
| A2 allein | G1 + RegelA2 pooled (Set `a2_pooled`) | G1 + RegelA2 B (Set `a2_B`) | – |

Alle finalen Artefakte werden mit allen zulässigen Entwicklungsruns der
jeweiligen eingefrorenen Sicht gelernt, mit dem Bezug aller Baselines. Keine
Suche, keine neuen Hyperparameter. Die Kombinationen bei A1+A3 sind die des
Freeze (B: A1-Schema B; „B+D combined“: A1-Schema pooled).

### 4. Aufbau des Skripts

Ein Skript, vorgeschlagen `problem_b/eval_holdout.py`, mit zwei Betriebsarten:

- `--trockenlauf` (Standard): eine Liste von Entwicklungsruns.
- `--oeffnen`: `E-W-B-GEN`. Nur diese Betriebsart lädt den Holdout.

Ablauf je Run, in beiden Betriebsarten derselbe Code:

1. **Laden** mit dem Lader des Kerns. Der Holdout ist dort ausgeschlossen;
   den Schalter dafür gibt es nur in diesem Skript.
2. **Bezug anwenden** (`fold_bezug.wende_an` mit `alle_baselines.json`).
   Nichts wird gelernt.
3. **Ströme ohne Referenz:** A1-Kandidaten mit R1 und Merkmalen,
   A3-Kandidaten, A2-Blöcke mit G1 – mit den Funktionen der eingefrorenen
   Skripte, nicht nachgebaut.
4. **Entscheiden:** finale Modelle und Regeln anwenden; A1 (B0, B1_trigger),
   A3, A1+A3 (strict, fallback), A1+A2, A2 allein (G1 + RegelA2).
5. **Zielereignisreferenz erst nach den Entscheidungen:** Die Ground Truth
   (Labels, Ankertabelle mit dem Code der Ereignisanalyse, Zuordnung
   Kandidat → Anker ±0,5 s) wird erst angehängt, wenn alle Entscheidungen
   feststehen, und geht in keine Entscheidung ein. Die Zuordnung Label →
   Funkframe ohne API ist harte Abbruchbedingung (wie in `eval_a3.py`).
   Nicht dasselbe ist `s_stoerintervalle()` beim Laden: Es läuft unverändert,
   liest Counter-Lücken, nicht-sensorische Systemmeldungen der API und
   Fehlerschleifen des Clients und bildet daraus Sonderintervalle. Diese
   beeinflussen die Kandidatenauswahl nicht; sie sind nur Kennzeichnung und
   QC.
6. **Kennzahlen** mit den Funktionen der eingefrorenen Auswertungen.

Vorab festgelegte Kennzahlen je Variante: Candidate Recall; Recall,
Precision, F1 je Zielklasse; Macro-F1 (E4); Alerts, richtige Alerts,
Fehlalarme nach Herkunft; Alerts je Zielereignis; Ziele mit mehreren
Alerts; Rückstellungen unterdrückt bzw. gemeldet; Latenz (unkorrigiert).
Dazu die Falltabellen der Fusionen. Fehlalarme je Stunde auf Baselines gibt
es nur, wenn der Holdout eine Baseline enthält.

**Latenz** (eingefrorene Entscheidungszeiten, keine neue Definition; für
richtig gemeldete Zielereignisse; unkorrigiert, keine Driftkorrektur):

| Sicht | Entscheidungszeit |
|---|---|
| A1, A1+A2 | Root + `ENTSCHEIDUNG_NACH_NS` des Live-Trackers (4,5 s Kontext + ACK-Frist = 4,6 s). Der Root eines richtig gemeldeten Zielereignisses ist sein Zigbee-Anker |
| A3, A2 | Blockende plus Blockpause (`entscheidbar_ns`); Latenz über zwei Uhren |
| A1+A3 | die kausale Logik aus `fusion_a1a3.py`: A3 klassifizierbar, restore oder Follow-up → max(A3-Entscheidungszeit, Root); strict ohne A3 → Root + D6 (0,5 s); fallback ohne A3 oder mit A3 `unknown` → A1-Entscheidungszeit; strict mit A3 `unknown` → A3-Entscheidungszeit |

Die Entscheidungszeiten von strict und fallback stehen je Root in
`a1a3_roots.csv`.

**Leere Ströme:** Enthält der Holdout keinen A3- oder keinen G1-Kandidaten,
steht die Sicht trotzdem für primary und secondary in `kennzahlen.csv`:
Candidate Recall 0, keine Alerts, Recall 0 für die vorhandenen Zielklassen.
A1+A3 rechnet dann jeden Root als „kein A3“.

### 5. Sicherungen

| Sicherung | Umsetzung |
|---|---|
| Kein Training | Das Skript ruft keine Anpassung auf. Invariante: im Modul und in dem, was es aus den Trainingsskripten importiert, läuft kein `fit` und kein `lerne`; die Modelle kommen aus Dateien |
| Feste Artefakte | Manifest `holdout/manifest.json`: Prüfsumme jedes Modells, jeder Tabelle und des Bezugs; Merkmalslisten; alle Konstanten (D6, R1, B1-Fenster, Follow-up, Blockpause). Das Skript bricht ab, wenn eine Prüfsumme abweicht |
| Fester Code | `--oeffnen` verlangt einen sauberen Arbeitsstand auf dem markierten Commit; der Commit steht im Ergebnis |
| Trockenlauf zuerst | `--oeffnen` verlangt das Protokoll eines bestandenen Trockenlaufs mit derselben Manifest-Prüfsumme |
| Einmaligkeit | `--oeffnen` schreibt `holdout/gen/oeffnung.json` (Zeit, Commit, Manifest). Existiert die Datei, läuft das Skript nur noch als Wiederholung mit identischem Manifest und prüft, dass die Ausgaben bytegleich sind |
| Getrennte Ausgabe | Trockenlauf nach `pipeline_output/holdout/trockenlauf/`, Holdout nach `pipeline_output/holdout/gen/`. Nichts wird nach `problem_b/`, `features/`, `evaluation/` geschrieben; die Schritte des Kerns schreiben in einen Arbeitsordner darunter |
| Entwicklungssatz unberührt | nach beiden Betriebsarten: Problem A 123 Dateien bytegleich, `git status` für `pipeline_output/problem_b/` leer |
| `E-COMBI` | bleibt ausgeschlossen; das Skript kennt nur den einen Schalter für `E-W-B-GEN` |

### 6. Trockenlauf (nur Entwicklungsruns)

Der Trockenlauf prüft die Mechanik, nicht die Güte. Die finalen Modelle
haben die Entwicklungsruns gesehen.

Pflichtprüfungen:

1. **Ströme identisch:** Für Runs, deren eingefrorener Strom mit dem Bezug
   aller Baselines gerechnet wurde, liefert der Holdout-Pfad dieselben
   A1-Kandidaten, A3-Kandidaten und G1-Kandidaten wie die eingefrorenen
   Tabellen.
2. **Referenz identisch:** dieselben Anker und dieselbe Zuordnung wie in den
   eingefrorenen Auswertungen dieser Runs.
3. **Regeln identisch:** Gibt man dem Pfad statt der finalen Modelle die
   eingefrorenen Out-of-fold-Vorhersagen derselben Roots, ergeben B0,
   B1_trigger, strict und fallback exakt die eingefrorenen Ausgänge.
4. **A1 final = Live-Modell:** dieselben Vorhersagen wie `replay_test.py`.
5. **Wiederholbar:** zweiter Lauf bytegleich.
6. **Sperren greifen:** `--oeffnen` ohne Trockenlauf-Protokoll, mit
   geänderter Prüfsumme oder mit unsauberem Arbeitsstand bricht ab – getestet
   mit einem Entwicklungsrun als Stellvertreter, nicht mit dem Holdout.

Ein Pseudo-Holdout wird nicht gerechnet (E6).

Der Trockenlauf läuft über alle Entwicklungsruns der Konfiguration B (die
Konfiguration des Holdouts), damit PRIMARY und SECONDARY beide definiert
sind.

### 7. Ablauf

1. Entscheidungen E1 bis E8 (erledigt, Abschnitt 3).
2. Finale Artefakte bauen, Manifest schreiben.
3. Skript und Invarianten schreiben; Trockenlauf.
4. Durchsicht, Commit, Markierung (Tag).
5. `--oeffnen`, einmal.
6. Eintrag in `docs/holdout_protokoll.md` (Zeit, Commit, Manifest), Bericht.

Bis Schritt 4 wird `E-W-B-GEN` nicht gelesen.

### 8. Was der Holdout nicht zeigen kann

- Er gehört (dem Namen nach) zu einer Konfiguration und einer Ereignisart.
  Über C, D, Bewegung und eigenständige Erschütterung sagt er nichts.
- A2 allein mit G2 und G3 und der Nutzen des A2-Merkmals mit App bleiben
  ungeprüft.
- Ohne Baseline im Holdout gibt es keine Fehlalarmrate je Stunde.
- Der 12-h-Leerlauf ist davon getrennt: externe Live-Validierung, keine
  Entwicklungsentscheidung.

### 9. Umsetzung (Stand 05.10.2026, Holdout ungeöffnet)

#### Finale Artefakte

`problem_b/train_final_holdout.py` → `pipeline_output/holdout/artefakte/`.
Alle aus Entwicklungsruns, mit dem Bezug aller Baselines
(Kennung `e64ce7e43a`).

| Datei | Sicht | Variante | gelernt aus | Umfang | Runs | SHA-256 |
|---|---|---|---|---|---|---|
| `a1_pooled.joblib` | A1 | primary | `a1_pooled` | 28158 Fenster | 43 | `0f0b65534ef50aec…` |
| `a1a2_pooled.joblib` | A1+A2 | primary | `fusion_a1a2_pooled` | 28158 Fenster | 43 | `7080ff525dde5f6a…` |
| `regel_a2_pooled.joblib` | A2 | primary | `a2_pooled` | 28158 Fenster | 43 | `801462d05903605e…` |
| `a1_B.joblib` | A1 | secondary | `a1_B` | 18081 Fenster | 19 | `0d01cf1102804390…` |
| `a1a2_B.joblib` | A1+A2 | secondary | `fusion_a1a2_B` | 18081 Fenster | 19 | `47b0b39641662504…` |
| `regel_a2_B.joblib` | A2 | secondary | `a2_B` | 18081 Fenster | 19 | `208b8dcb1157eff3…` |
| `a3_tabelle_primary.csv` | A3 | primary | `A3-Kandidaten, Konfiguration B+D` | 225 Kandidaten | 18 | `095aa5e426a4f208…` |
| `a3_tabelle_secondary.csv` | A3 | secondary | `A3-Kandidaten, Konfiguration B` | 151 Kandidaten | 12 | `245e89f92e7a32e9…` |

Die `.joblib`-Dateien für A1 und A1+A2 enthalten je LR, RF und D7. Nicht neu
erzeugt, aber im Manifest festgehalten: der Bezug
(`alle_baselines.json`, `660de1ca9a341c05…`), das
Live-Modell von A1 (`71251366863a2e6e…`) und die
vier Regel-Module (`regeln.py`, `regeln_a2.py`, `regeln_a3.py`,
`regeln_fusion.py`).

Prüfungen beim Bauen (alle bestanden): keine ausgeschlossene Aufnahme in
einer Eingabe; A1 pooled LR sagt auf allen 28 158 Trainingsfenstern dasselbe
vorher wie das Live-Modell; die A3-Tabelle primary ist identisch mit der
eingefrorenen `a3/tabelle_alle_entwicklungsruns.csv`; jedes Artefakt sagt
nach dem Laden dasselbe vorher.

**Manifest:** `pipeline_output/holdout/manifest.json`, SHA-256
`0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea`. Es enthält die Prüfsummen, die Merkmalslisten, die
Trainingsruns und die Konstanten (D6, Kontext, R1, B1-Fenster,
A3-Follow-up, Blockpausen, Modellparameter, Versionen).

Die Prüfsummen von Textdateien (`.py`, `.json`, `.csv`) werden unabhängig
vom Zeilenende gerechnet, weil git sie beim Auschecken zwischen LF und CRLF
umschreiben kann. Ein zweiter Bau der Artefakte hat alle acht Prüfsummen
reproduziert.

#### Auswertungsskript

`problem_b/eval_holdout.py`. Es ruft keine Anpassung auf; Modelle und
Tabellen kommen aus den Dateien des Manifests. Die Zielklassen stehen
nirgends fest im Skript: der Klassensatz für `Macro-F1_observed` kommt aus
der Referenz der ausgewerteten Runs.

Abweichung vom Entwurf in Abschnitt 5: Die Markierung heißt
`HOLDOUT_TAG` = `holdout-gen-bereit` und muss auf dem aktuellen
Commit liegen. `oeffnung.json` wird geschrieben, **bevor** der Holdout
geladen wird (Status `begonnen`, danach `abgeschlossen`); bricht der Lauf
dazwischen ab, ist nur noch ein technischer Rerun möglich (E7).

#### Trockenlauf

19 Entwicklungsruns der Konfiguration B (12
Ereignisruns, 7 Baselines). Alle Pflichtprüfungen bestanden
(`pipeline_output/holdout/trockenlauf/pruefungen.csv`):

| Nr. | Prüfung | Ergebnis |
|---|---|---|
| 1a | A1-Strom = `kandidaten_roh.csv` | 188 Kandidaten, 18 Spalten identisch |
| 1b | A3-Strom = `a3/kandidaten_roh.csv` (Schema B, Falte 4 = Bezug aller Baselines) | 235 Kandidaten identisch |
| 1c | G1-Kandidaten = `a2/bloecke_roh.csv` | 46 Kandidaten identisch |
| 1d | `fusion_a2_bei_fokus` am Root = `fusion_a1a2/roots.csv` | 33 Roots identisch |
| 2a | Ankertabelle = `events_anker.csv` | 156 Meldungen identisch |
| 2b | A1-Referenz = `kandidaten_gt.csv` | 188 identisch |
| 2c | A3-Referenz = `a3/kandidaten_gt.csv` | 235 identisch |
| 2d | A2-Referenz = `a2/kandidaten_gt.csv` | 46 gemeinsame Kandidaten identisch (eingefroren 60 unter den Bezügen der Falten, hier 46 unter dem Bezug aller Baselines) |
| 2e | Label → Zigbee ohne API | 12 Runs identisch |
| 3a | B0 und B1_trigger mit den eingefrorenen Out-of-fold-Vorhersagen = `dedup/meldungen.csv` | je 846 Zeilen identisch |
| 3b | A3-Follow-up-Regel mit den eingefrorenen Meldungsarten = `a3/alerts.csv` | 235 identisch |
| 3c | strict und fallback mit den eingefrorenen Eingaben = `fusion_a1a3/roots.csv` | 141 Roots identisch |
| 3d | Entscheidungszeiten von strict und fallback = `fusion_a1a3/roots.csv` | 141 Roots identisch |
| 4 | A1 final (pooled, LR) = Live-Modell | 141 von 141 Roots |
| 5 | zweiter Lauf bytegleich | ja (alle 10 Tabellen) |
| 6 | Sperren greifen | sechs Fälle gesperrt, erfüllter Fall frei, verändertes Artefakt erkannt |

Zusätzlich läuft der Zweig `--oeffnen` in einer Invariante mit `E-W-B` als
Stellvertreter in einem temporären Verzeichnis: Sperre vor dem Laden, erste
Öffnung, bytegleiche Reproduktion, technischer Rerun, und ein Lauf mit
leerem A3- und leerem A2-Strom (beide Sichten bleiben in den Kennzahlen,
A1+A3 rechnet „kein A3“, A1 unverändert). Dieser Test hat einen Abbruch bei
völlig leerem Strom aufgedeckt, der behoben ist.

Nachtrag vom 05.10.2026 (nach dem ersten Tag, vor dem Öffnen): Latenz für
A1, A1+A2 und A1+A3 ergänzt und leere Ströme abgesichert. Gegenüber dem
vorigen Stand sind alle Vorhersagen und alle bisherigen Spalten der
Trockenlauf-Tabellen identisch; neu sind nur die Spalten der
Entscheidungszeiten und die Latenz in `kennzahlen.csv`. Die Artefakte und
das Manifest sind unverändert.

Die Kennzahlen des Trockenlaufs (`trockenlauf/kennzahlen.csv`) sind **keine
Evaluation**: Die finalen Artefakte haben diese Runs gesehen.

#### Öffnen

Voraussetzungen, die das Skript selbst prüft: Prüfsummen des Manifests,
bestandener und bytegleich wiederholter Trockenlauf zum selben Manifest,
sauberer Arbeitsstand, Markierung `holdout-gen-bereit` auf dem aktuellen
Commit.

```bash
python problem_b/eval_holdout.py --oeffnen
```

Ausgabe nach `pipeline_output/holdout/gen/`. Danach: Eintrag in
`docs/holdout_protokoll.md`. Ein zweiter Aufruf mit demselben Manifest ist
eine Reproduktion (`holdout/gen_reproduktion/`, Vergleich der Prüfsummen).
Sie verlangt dasselbe Manifest und einen sauberen Arbeitsstand; die
Markierung muss dann nicht mehr auf dem aktuellen Commit liegen, weil die
Ergebnisse inzwischen committet sind.

#### Nachtrag: erste Öffnung abgebrochen, technischer Rerun (05.10.2026)

Die erste Öffnung (18:07:28, Commit `41ddebe`) ist vor jeder Ausgabe
abgebrochen: Das Skript erwartete die Rohdaten des Runs unter
`dataset/events/`, der Holdout liegt unter `dataset/generalization/`. Der
Ordner eines Runs wird jetzt im Datensatz gefunden; vor dem Laden prüft das
Skript das Vorhandensein aller Eingabedateien. Nach E7 läuft die Auswertung
als technischer Rerun mit demselben Manifest; Einzelheiten und Befehl in
`docs/holdout_protokoll.md`.

#### Nachtrag: GEN abgeschlossen (05.10.2026)

Der technische Rerun `rohdatenpfad` ist erfolgreich gelaufen (18:22:06,
Commit `eee2cdb`, dasselbe Manifest). Ergebnisse: `docs/problem_b_gen.md`;
Ablauf: `docs/holdout_protokoll.md`. Der Plan ist damit abgearbeitet; nach
dem Lauf wurde nichts an Verfahren oder Artefakten geändert.
