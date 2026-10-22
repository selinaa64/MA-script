# Problem B (Zigbee/A1): Freeze-Spezifikation B0 und B1_trigger

**Status: freigegeben am 02.10.2026.** Eingefrorene Hauptvarianten sind
**B0** und **B1_trigger**. `B1_previous_root` ist ausschließlich
Sensitivitätsanalyse und wird weder live betrieben noch als Ergebnis
gewählt. Problem A ist eingefroren (`docs/problem_a_freeze.md`) und wird
hier nicht verändert.

**Live-Läufe ändern nichts mehr.** Ab dieser Freigabe werden Live-Läufe
(Smoke-Test, Funktionstest, spätere Live-Evaluation) nicht mehr zur
Anpassung von Merkmalen, Schwellen oder Regeln verwendet. Unverändert
bleiben insbesondere: die 13 Merkmale, der Kontext −0,5 bis +4,5 s, R1, das
Zeitfenster von B1 (29,9 bis 33,6 s), die Modellparameter, der Verzicht auf
Schwellen an Modellwahrscheinlichkeiten und das Fehlen einer Regel für den
2-h-Bericht; D8 ist nicht enthalten. Korrigiert werden dürfen technische
Fehler der Umsetzung (Sniffer, tshark, Parser, Puffer, Umgebung); jede
solche Korrektur muss den Replay-Test weiterhin ohne Abweichung bestehen.

Problem B fragt: Kann ein Beobachter die Aktionen `window_open`,
`window_close`, `motion` und `shock` im **laufenden** Zigbee-Verkehr finden,
ohne bekannte Ereigniszeitpunkte? `idle` ist keine Klasse mehr, sondern das
Ausbleiben einer Meldung.

Alle Zahlen stammen aus dem Entwicklungssatz (13 Baselines, 30
Ereignisaufnahmen), out of fold mit den Falten von Problem A. `E-W-B-GEN`
und `E-COMBI` wurden nicht gelesen. Der Fensterzustand OPEN/CLOSE (D8) ist
nicht enthalten.

---

## 1. Eingefrorene Pipeline

| Stufe | Festlegung | Skript |
|---|---|---|
| Kandidat | Datenframe, 52 B, Sensorknoten → Koordinator, keine Funkwiederholung; keine Referenz, keine Filterung | `problem_b/build_candidates.py` |
| Kontext | Kandidat −0,5 s bis +4,5 s; der Kandidat ist der Fokus | `features/build_features.py` (`funkmerkmale` mit `fokus`) |
| Merkmale | die 13 Merkmale Kern + Abstand aus Problem A | ebenda |
| R1 | je Knoten im Run: ein Kandidat weniger als 4,5 s nach dem letzten Root ist `immediate_followup` und verschiebt den Root nicht; sonst Root. Nur Roots werden klassifiziert | `problem_b/regeln.py` (`R1Knoten`) |
| Modell | logistische Regression, L2, C = 1 (Hauptmodell); Random Forest sekundär; D7 Regelbaseline; alles wie in Problem A | `problem_b/classify_candidates.py` |
| **B0** | jeder Root, der nicht als `idle` vorhergesagt wird, ist eine Meldung | `problem_b/dedup_eval.py` |
| **B1_trigger** | B0 plus Rückstellungs-Zustand (unten) | `problem_b/regeln.py` (`B1Knoten`) |

R1 und B1 sehen nur `kandidat_ns`, `knoten_im_run`, die Modellvorhersage und
`zweiter_52_vorhanden`. R1 ist keine Zuordnung zu einem Elternereignis.

**B1_trigger, Zustandslogik je Knoten:**

- `shock_active` wird aktiviert bzw. erneuert nach einem Root, der als `shock`
  vorhergesagt wird, oder als `window_open` / `window_close` mit
  `zweiter_52_vorhanden = 1`. Seine Zeit ist `state_trigger_ns`.
- Ist der Zustand aktiv und liegt ein späterer Root desselben Knotens 29,9 bis
  33,6 s nach `state_trigger_ns`, wird er als Rückstellung unterdrückt; der
  Zustand wird gelöscht. Ein unterdrückter Root aktiviert nichts.
- Ein neuer aktivierender Root vor Ablauf ersetzt `state_trigger_ns`.
- Nach Ablauf des Zeitfensters verfällt der Zustand. Ein fehlender Kandidat
  unterdrückt deshalb nichts dauerhaft.

Die Grenzen 29,9 und 33,6 s stammen aus dem Entwicklungssatz und werden nicht
nachgestellt.

**Warum B1_trigger und nicht B1_previous_root.** Die Variante
`B1_previous_root` misst das Zeitfenster ab dem vorigen Root des Knotens,
gleich ob er den Zustand ausgelöst hat. Sie erfasst am Entwicklungssatz mehr
Rückstellungen (111 statt 101 von 118), weil dort ein Schließen während
laufender Erschütterung die Rückstellung verschiebt. Eingefroren ist trotzdem
B1_trigger: Ein Zustand mit Auslöser und Dauer lässt sich begründen; der Bezug
auf einen beliebigen vorangegangenen Root nicht. Die Wahl folgt nicht dem
besseren Entwicklungsergebnis. `B1_previous_root` bleibt als
Sensitivitätsanalyse.

## 2. Kandidatenstrom

- 457 Kandidaten in 43 Runs: 439 in den Ereignisaufnahmen (rund 52 je Stunde),
  18 in den Baselines (alle in den beiden Langzeitaufnahmen: der
  2-h-Bericht).
- 200 von 200 Zielereignissen haben einen Kandidaten am zugeordneten
  Referenzanker; davon 197 mit `anchor_status = ok`, 3 `zeit_unsicher`. In B
  und D liegt der Funkframe im Median 0,104 s vor der Zustellzeit der API.
- R1 markiert 118 Kandidaten als `immediate_followup`: 68 induzierte
  Erschütterungen, 49 zweite Bewegungsaustausche, 1 Rückstellung, kein
  Zielereignis. Es bleiben 339 Root-Kandidaten: 197 Ziele (Anker ok), 3 mit
  unsicherem Anker, 118 Rückstellungen, 18 2-h-Berichte, 3 ohne Referenz.

Die drei Root-Kandidaten mit unsicherem Anker gehen in keine
zusammengefasste Kennzahl ein.

## 3. Ergebnisse, logistische Regression, gepoolt

| Größe | B0 | B1_trigger | B1_previous_root |
|---|---|---|---|
| Rückstellungen unterdrückt (von 118) | 0 | 101 | 111 |
| Rückstellungs-Meldungen übrig | 118 | 17 | 7 |
| Zielereignisse fälschlich unterdrückt | 0 | 2 | 2 |
| Meldungen gesamt | 336 | 232 | 222 |
| Fehlalarme gesamt | 139 | 37 | 27 |
| davon 2-h-Bericht | 18 | 18 | 18 |
| davon ohne Referenz | 3 | 2 | 2 |
| Macro-F1 der vier Zielklassen (Ereignisebene) | 0,735 | 0,807 | 0,818 |
| Meldungen je Zielereignis (Mittel) | 1,59 | 1,07 | 1,02 |
| Zielereignisse mit zwei oder mehr Meldungen | 116 | 14 | 4 |
| Fehlalarme auf den Baselines je Stunde / je Tag (alle 13) | 0,465 / 11,2 | 0,465 / 11,2 | 0,465 / 11,2 |
| Fehlalarme je Tag, Langzeitaufnahmen | 12,0 | 12,0 | 12,0 |

Das Macro-F1 ist das Mittel der F1 der vier Ereignisklassen; Fehlalarme
senken darin die Precision. Es ist kein Fünf-Klassen-Maß.

Recall | Precision | F1 je Klasse:

| Klasse | B0 | B1_trigger | B1_previous_root |
|---|---|---|---|
| window_open | 0,90 \| 0,92 \| 0,91 | 0,90 \| 0,96 \| 0,93 | 0,90 \| 0,96 \| 0,93 |
| window_close | 0,61 \| 0,71 \| 0,66 | 0,61 \| 0,83 \| 0,71 | 0,61 \| 0,83 \| 0,71 |
| motion | 1,00 \| 1,00 \| 1,00 | 1,00 \| 1,00 \| 1,00 | 1,00 \| 1,00 \| 1,00 |
| shock | 0,92 \| 0,23 \| 0,37 | 0,90 \| 0,45 \| 0,60 | 0,90 \| 0,49 \| 0,64 |

Andere Modelle (Macro-F1 B0 / B1_trigger): Random Forest 0,694 / 0,760; D7
0,537 / 0,610.

Je Konfiguration, logistische Regression (Macro-F1 / Fehlalarme):

| Schema | B0 | B1_trigger |
|---|---|---|
| A | 0,665 / 30 | 0,728 / 11 |
| B | 0,714 / 61 | 0,790 / 21 |
| C | 0,769 / 24 | 0,859 / 1 |
| D | 0,752 / 24 | 0,815 / 4 |
| pooled | 0,735 / 139 | 0,807 / 37 |

## 4. Bekannte Grenzen (dokumentiert, nicht nachoptimiert)

- **2-h-Bericht:** Alle 18 werden in jeder Variante als Ereignis gemeldet
  (meist `shock`). B1 ändert daran nichts; es gibt keine Regel dafür. Das
  sind rund 12 Fehlalarme je Tag.
- **Schließen:** Recall 0,61. Ein Schließen ohne zweiten 52-B-Frame wird meist
  als `shock` gemeldet (Grenze des Merkmalsraums, siehe Problem A).
- **Fälschlich unterdrückte Zielereignisse von B1_trigger (LR, gepoolt):**
  - E-W-B/run02 bei 190,9 s: ein Schließen, 29,97 s nach einem Öffnen mit
    induzierter Erschütterung. Der zeitliche Abstand fällt zufällig ins
    Fenster der Rückstellung.
  - E-S-D/run02 bei 110,0 s: ein `shock`, 32,85 s nach einer Rückstellung, die
    selbst als `shock` gemeldet wurde und den Zustand ausgelöst hat. Folge
    einer früheren Fehlklassifikation (der `shock` davor wurde als Schließen
    vorhergesagt und hat den Zustand nicht aktiviert).
  - Beim Random Forest zusätzlich E-S-D/run01 bei 235,2 s (gleiches Muster).
- **Rückstellungen, die B1_trigger nicht erfasst (17):** vor allem solche nach
  einem Schließen während laufender Erschütterung; sie liegen mehr als 33,6 s
  nach dem auslösenden Root.
- **Dichte der Ereignisse:** Die Fehlalarme aus Rückstellungen hängen an der
  Ereignisdichte des Versuchs; als Rate je Stunde sind nur die Baselines
  belastbar.
- A, C und D sind explorativ (je Klasse zwei Runs).

## 5. Live-Tracker (vorbereitet; Nachtrag 22.10.2026: drei Live-Läufe am 02./04.10.2026 durchgeführt, siehe `problem_b_live_beobachtungen.md`; Nachspielbarkeit belegt, keine Evaluation)

| Teil | Datei |
|---|---|
| Finales Modell (alle Entwicklungsruns, LR, 13 Merkmale) | `problem_b/train_final.py` → `pipeline_output/problem_b/live_modell/lr_kern_abstand.joblib`, `manifest.json` |
| Dasselbe Modell als Parameterdatei, lesbar ohne scikit-learn | `problem_b/live_modell.py` → `live_modell/lr_kern_abstand_parameter.json` |
| Streaming-Kern (Frame für Frame) | `problem_b/live_tracker.py` |
| Replay-Test gegen die Offline-Pipeline | `problem_b/replay_test.py` → `pipeline_output/problem_b/live/replay_vergleich.json`, `live_modell/selbsttest_erwartung.csv` |
| Anbindung an tshark, Diagnose, Selbsttest | `problem_b/live_pi.py` |
| Start auf dem Raspberry Pi (Sniffer → FIFO → tshark → Tracker) | `problem_b/live_start.sh` |
| Protokoll und Abgleich für den manuellen Funktionstest | `problem_b/live_gt.py`, `problem_b/live_auswertung.py` |
| Schritt-für-Schritt-Anleitung | `docs/problem_b_live_pi_anleitung.md` |

Der Replay-Test ist die Voraussetzung für einen Live-Lauf: 43 Runs, 120 025
Frames, 457 Kandidaten, 339 Root-Kandidaten; Kandidaten, R1-Rollen, die 13
Merkmale, Vorhersagen, B0-Meldungen und B1_trigger-Unterdrückungen sind
identisch mit der Offline-Pipeline (0 Abweichungen).

**Modell auf dem Pi.** Das joblib-Artefakt lässt sich nur mit der
scikit-learn-Version der Entwicklung sicher laden. Auf dem Pi läuft deshalb
die Parameterdatei: dieselben Zahlen (Median, Mittel, Streuung,
Koeffizienten, Achsenabschnitt), Vorhersage mit numpy. Geprüft: 0
Abweichungen gegen das Pickle auf allen 28 158 Trainingsfenstern und auf
allen 339 Root-Kandidaten des Replays.

**Selbsttest.** `live_pi.py --selbsttest` rechnet auf dem Zielrechner drei
Entwicklungsruns (33 Entscheidungen) nach und vergleicht sie mit der
Erwartung aus dem Replay-Test; mit `--mit-tshark` kommen die Zeilen vom dort
installierten tshark. Erst wenn beides ohne Abweichung läuft, ist ein
Live-Lauf zulässig.

**Technische Parameter der Anbindung** (keine Methode): Die Uhr des
Live-Betriebs läuft 2,0 s nach (`TRANSPORT_RESERVE_S`), damit eine
Entscheidung nicht fällt, bevor die Frames ihres Kontexts den Tracker
erreicht haben. Der Wert ist eine Annahme; der Verzug wird in jedem Lauf
gemessen, und Frames, die später kommen, werden gezählt. Die Reserve
verlängert bei Funkstille die Wartezeit auf die Entscheidung (höchstens
4,6 s + 2,0 s + Takt), Kontext und Merkmale bleiben gleich.

Das finale Modell kennt alle Entwicklungsruns. Seine Anwendung auf diese Runs
ist keine Evaluation; die Güte steht in Abschnitt 3 (out of fold).

## 6. Nicht enthalten

D8 (Fensterzustand OPEN/CLOSE), eine Regel für den 2-h-Bericht, A2, A3,
Fusion, Schwellen auf Modellwahrscheinlichkeiten, der Holdout `E-W-B-GEN`,
der Stresstest `E-COMBI`.

---

# Teil 2: Sicht A3 (Long-Poll, tcp_8444)

**Status: freigegeben und eingefroren am 05.10.2026.** Der Teil oben (A1) ist
unverändert. Vollständige Beschreibung, Zahlen und Fehlerfälle:
`docs/problem_b_a3.md`.

A3 gibt es nur mit lokalem Client (Konfiguration B und D). Alle Zahlen out
of fold am Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die Live-Läufe wurden
nicht verwendet.

## A3.1 Eingefrorene Festlegungen

| Stufe | Festlegung | Skript |
|---|---|---|
| Kandidat | `lp_zyklus` unverändert (Kern, `kr_kandidatenrate`): vollständige 8444-Verbindung, deren Blockfolge vom Leerlaufzyklus abweicht, verankert am ersten abweichenden Block. Unbekannte Nutzlasten bleiben Kandidaten; nichts wird herausgefiltert, auch nicht die Fehlerschleife in B-LONG | `problem_b/build_candidates_a3.py` |
| Bezug | vorhandene Bezüge je Falte (`fold_bezug.py`), nur angewandt | ebenda |
| Tabelle | Nutzlast → Meldungsart mit `RegelA3` aus Problem A, je Falte aus den Trainingsruns. Nur beobachtete Nutzlasten; keine abgeleitete oder ergänzte Signatur (kein 1785, kein 1787). Nicht in der Tabelle = `unknown`: Kandidat ja, Alert nein | `problem_b/regeln_a3.py` (`A3Tabelle`) |
| Follow-up | `restore` nie Alert. `shock` ist Follow-up, wenn höchstens 4,5 s davor ein `window_open` oder `window_close` lag, nicht notwendig der unmittelbar vorige Kandidat. Sonst wird nichts allein wegen zeitlicher Nähe unterdrückt | `problem_b/regeln_a3.py` (`A3Folge`) |
| Zuordnung zur Referenz | gelabelte Zielhandlung → Zigbee-Anker → Kandidat in ±0,5 s (D6); die API ist keine Referenz | `problem_b/eval_a3.py` |
| Auswertung | B, D, „B+D combined“; `pooled` bleibt für A+B+C+D reserviert | ebenda |

Kein ML-Modell und keine neu optimierte Schwelle: ±0,5 s ist D6, 4,5 s die
Kontextlänge von R1. Tabelle für den Einsatz nach dem Freeze (aus allen
Entwicklungsruns, `pipeline_output/problem_b/a3/tabelle_alle_entwicklungsruns.csv`):
1004 `window_open`, 1006 `window_close`, 1037 und 1818 `motion`, 1060 und
1841 `shock`, 1054 und 1835 `restore`.

## A3.2 Ergebnisse (out of fold)

| Größe | B | D (explorativ) | B+D combined |
|---|---|---|---|
| Zielereignisse (Anker ok) | 78 | 39 | 117 |
| Candidate Recall | 77 von 78 | 38 von 39 | 115 von 117 |
| Kandidaten je Zielereignis | 1,95 | 1,98 | 1,96 |
| Fehlkandidaten je Stunde, Baselines, mit / ohne Sonderintervalle | 3,10 / 0,04 | 0 / 0 | 3,04 / 0,04 |
| Macro-F1 der vier Zielklassen | 0,974 | 0,987 | 0,975 |
| Alerts, davon richtig | 78, 76 | 38, 38 | 117, 114 |
| Fehlalarme | 2 | 0 | 3 |
| Alerts auf Baselines | 0 | 0 | 0 |
| Alerts je Zielereignis | 0,99 | 0,97 | 0,98 |
| Latenz Median (robuster Bereich über die Driftvarianten) | 0,24–0,31 s | 0,25–0,31 s | 0,25–0,31 s |

Kandidaten- und Alert-Qualität sind getrennt: Die 79 Baseline-Kandidaten (73
aus der Fehlerschleife des Clients in B-LONG) lösen keinen Alert aus, bleiben
aber Fehlkandidaten des Generators.

Follow-up: 38 von 39 induzierten Erschütterungen erkannt, 71 von 71
Rückstellungen ohne Alert, 29 von 29 eigenständigen Erschütterungen als
Alert.

## A3.3 Bekannte Grenzen (dokumentiert, nicht nachoptimiert)

- **Absolute Nutzlastsignaturen sind systemspezifisch** (vermutlich
  Gerätenamen, Firmware, API-Version).
- **Nutzlasten mit +781 B** (28 von 235 Kandidaten) sind selten und kommen
  später. 1785 und 1787 stehen nicht in der Tabelle: ein Öffnen oder
  Schließen in dieser Form wird nicht gemeldet, und seine induzierte
  Erschütterung erscheint als `shock`.
- **Alle drei verfehlten Ziele und alle drei Fehlalarme** hängen an diesen
  Nutzlasten, an der Toleranz ±0,5 s (zwei Blöcke 0,98 und 1,11 s nach dem
  Anker) oder an einem Anker mit unsicherem Zeitpunkt. Zwei der drei
  Fehlalarme sind echte Zielereignisse.
- **D ist explorativ** (0,5 h Baseline, zwei Runs je Klasse).
- **Latenz** ist über zwei Uhren gemessen; unkorrigiert 0,25 s im Median,
  mit Driftvarianten bis 0,31 s.
- **Referenz:** Zielereignisse und Folgemeldungen sind allein aus Labels und
  entschlüsseltem Zigbee bestimmbar (120 von 120, 41 von 41, 71 von 71).
  Zwei API-Meldungen ohne Zigbee-Frame (E-W-D/run01) haben keine Referenz.

## A3.4 Nicht enthalten

A1+A3, A1+A2, A2, eine Live-Anbindung von A3, der Holdout `E-W-B-GEN`, der
Stresstest `E-COMBI`.

---

# Teil 3: Fusion A1+A3 (strict und fallback)

**Status: freigegeben und eingefroren am 05.10.2026.** Teil 1 (A1) und Teil 2
(A3) sind unverändert; die Fusion liest nur ihre Ausgaben. Vollständige
Beschreibung, Falltabelle und Zahlen für B und D: `docs/problem_b_a1a3.md`.

Fusion gibt es nur mit lokalem Client (Konfiguration B und D). Alle Zahlen
out of fold am Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die Live-Läufe
wurden nicht verwendet.

## F.1 Eingefrorene Festlegungen

| Stufe | Festlegung | Skript |
|---|---|---|
| Ausgangspunkt | der A1-Root (Teil 1). Die Fusion erzeugt keinen eigenen Kandidaten; ein A3-Kandidat ohne Root ergibt keinen Alert | `problem_b/fusion_a1a3.py` |
| Zuordnung | A3-Block beginnt höchstens ±0,5 s (D6) vom Root; eins zu eins, engstes Zeitpaar zuerst | `problem_b/regeln_fusion.py` (`paare`) |
| **strict** | klassifizierbares A3 → A3-Klasse; A3 `restore` oder Follow-up → kein Alert; A3 `unknown` → kein Alert; kein A3 → kein Alert | `regeln_fusion.py` (`ausgang`) |
| **fallback** | klassifizierbares A3 → A3-Klasse; A3 `restore` oder Follow-up → kein Alert; A3 `unknown` → A1-Ausgang nach B1_trigger; kein A3 → A1-Ausgang nach B1_trigger | ebenda |
| A1 je Auswertung | logistische Regression; B → Schema B, D → Schema D, „B+D combined“ → Schema pooled, nur B- und D-Runs | `fusion_a1a3.py` |

Beide Varianten sind eingefroren und werden berichtet; **keine wird
ausgewählt**. Keine neu optimierte Toleranz, kein neues Modell und keine neu
optimierte Schwelle.

Kausal gelesen: Ein A3-Kandidat vor oder beim Root kann sofort genutzt
werden; sonst wird höchstens bis Root + 0,5 s gewartet; „kein A3“ steht erst
danach fest. Im Entwicklungssatz gibt es keinen Wettbewerb um Kandidaten (0
A3-Kandidaten bei mehreren Roots, 0 Roots mit mehreren A3-Kandidaten); die
Zuordnung in Zeitreihenfolge ist mit der gierigen identisch (0 abweichende
Runs).

## F.2 Ergebnisse (out of fold, „B+D combined“: 117 Zielereignisse, 26,0 h Baseline)

| Größe | A1, B1_trigger | strict | fallback |
|---|---|---|---|
| Macro-F1 der vier Zielklassen | 0,801 | 0,987 | 0,953 |
| Alerts, davon richtig | 140, 99 | 114, 114 | 131, 117 |
| Fehlalarme (Alerts, die kein richtig gemeldetes Ziel sind) | 41 | 0 | 14 |
| Zielereignisse ohne Alert | 2 | 3 | 0 |
| Alerts auf Baselines je Stunde | 0,46 | 0 | 0,46 |
| Alerts je Zielereignis | 1,07 | 0,97 | 1,00 |
| Latenz, Median (robuster Bereich über die Driftvarianten) | 4,6 s | 0,25–0,31 s | 0,25–0,31 s |
| Latenz, Maximum | 4,6 s (Replay bis 5,1 s) | 0,80–0,85 s | 4,6 s |

B: strict 0,987, fallback 0,932. D (explorativ, ohne 2-h-Bericht): strict
0,987, fallback 1,000.

A3 korrigiert 16 falsche Klassen von A1 (darunter 10 Schließen als `shock`),
2 von B1_trigger fälschlich unterdrückte Ziele und 11 Rückstellungen, die
B1_trigger nicht unterdrückt.

## F.3 Bekannte Grenzen (dokumentiert, nicht nachoptimiert)

- **strict verliert 3 richtige A1-Entscheidungen:** eine Bewegung (A3-Nutzlast
  1818 `unknown`) und zwei Ereignisse, deren A3-Block 0,98 bzw. 1,11 s nach
  dem Anker kommt.
- **fallback behält 14 Fehlalarme:** die 12 2-h-Berichte in B-LONG und 2
  Roots ohne Referenz. Dort gibt es kein A3.
- **Nur B und D; D ist explorativ.**
- **Dichte Bedienung** kommt im Entwicklungssatz nicht vor. Der
  Live-Stresslauf ist keine Entwicklungsdatenquelle und nicht eingeflossen.
- Zuordnung und Latenz mischen zwei Uhren (unkorrigiert, D6 unverändert).
- Die Grenzen von A3 (systemspezifische Nutzlastsignaturen, +781-B-Varianten)
  gelten weiter.

## F.4 Nicht enthalten

A1+A2, A2, eine Live-Anbindung der Fusion, der Holdout `E-W-B-GEN`, der
Stresstest `E-COMBI`.

---

# Teil 4: Fusion A1+A2 (Negativbefund)

**Status: freigegeben und eingefroren am 05.10.2026.** Teile 1 bis 3 sind
unverändert. Vollständige Beschreibung, Falltabelle und alle Zahlen:
`docs/problem_b_a1a2.md`.

Alle Zahlen out of fold am Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die
Live-Läufe wurden nicht verwendet. Nichts wurde anhand der Ergebnisse
angepasst.

## G.1 Kernaussage

Das vorab festgelegte Merkmal `fusion_a2_bei_fokus` verbessert A1 mit dem
primären LR-Modell in keiner Sicht. In A/B ist es praktisch immer 0, in C/D
fast immer 1, auch bei Restores. Im Entwicklungssatz korreliert es damit
stark mit dem App-/Konfigurationszustand und liefert keine zusätzliche
Ereignistrennung.

Der Negativbefund gilt nur für dieses eine Koinzidenzmerkmal an A1-Roots. Er
ist keine Aussage über A2 insgesamt.

## G.2 Eingefrorene Festlegungen

| Stufe | Festlegung | Skript |
|---|---|---|
| Ausgangspunkt | der A1-Root (Teil 1). A2 erzeugt keinen eigenen Kandidaten und keinen eigenen Alert | `problem_b/fusion_a1a2.py` |
| Merkmale | die 13 A1-Merkmale (Kern + Abstand) und genau ein A2-Merkmal, `fusion_a2_bei_fokus`: ein Kandidat des Generators G1 (`cloud_block`, Bezug der Falte) beginnt höchstens ±0,5 s (D6) vom Root | ebenda |
| Modelle | logistische Regression (Hauptmodell), Random Forest (sekundär), D7 = `RegelFusion` aus Problem A; je Falte neu angepasst mit dem eingefrorenen Verfahren von Problem A | ebenda |
| Ausgang | B0 und B1_trigger (Teil 1) auf der Fusionsvorhersage | ebenda |
| Sichten | A, B, C, D, pooled (A+B+C+D); „C+D combined“ = Schema pooled, nur Roots der C- und D-Runs | ebenda |

G2 und G3 kommen in dieser Fusion nicht vor und ändern sie nicht. Die
Problem-A-Modelle sind nicht gespeichert, und die eingefrorene
Problem-A-Auswertung der Fusion lief mit der Variante `kern`; deshalb die
Neuanpassung. Selbsttests: Dieselbe Anpassung mit der Variante `kern` gibt
die eingefrorenen Problem-A-Vorhersagen in 12 von 12 Falten wieder; das
A2-Merkmal am Root gleicht in 424 von 424 Fällen dem Wert des
Problem-A-Fensters am selben Ankerframe.

## G.3 Ergebnisse (out of fold)

Roots mit `fusion_a2_bei_fokus = 1` / alle Roots (Schema pooled):

| Referenz | A | B | C | D |
|---|---|---|---|---|
| Zielereignisse | 0/40 | 0/78 | 37/40 | 38/39 |
| Rückstellung | 0/24 | 0/47 | 24/24 | 23/23 |
| 2-h-Bericht | 0/6 | 0/12 | – | – |

Logistische Regression nach B1_trigger:

| Sicht | Macro-F1 A1 | Macro-F1 Fusion | richtig A1 → Fusion | Fehlalarme A1 → Fusion |
|---|---|---|---|---|
| A | 0,728 | 0,728 | 31 → 31 | 20 → 20 |
| B | 0,790 | 0,790 | 67 → 67 | 31 → 31 |
| C | 0,859 | 0,859 | 35 → 35 | 6 → 6 |
| D | 0,815 | 0,815 | 32 → 32 | 10 → 10 |
| C+D combined | 0,818 | 0,818 | 66 → 66 | 19 → 19 |
| pooled | 0,807 | 0,794 | 168 → 166 | 64 → 68 |

A2 korrigiert keinen A1-Fehler. Im Schema pooled werden zwei richtig
gemeldete Erschütterungen in B zu `window_close`, und zwei Rückstellungen
werden danach von B1_trigger nicht mehr unterdrückt. Alle 7 geänderten Roots
im Schema pooled haben A2-Kontext 0 (A und B); an den 124 Roots mit Kontext 1
ändert sich nichts.

D7: keine Vorhersage ändert sich. Random Forest (sekundär): D 0,679 → 0,741,
pooled 0,760 → 0,782, B 0,769 → 0,763; er bleibt in jeder Sicht unter der
logistischen Regression von A1 allein und wird nicht nachträglich bevorzugt.

## G.4 Bekannte Grenzen (dokumentiert, nicht nachoptimiert)

- **2-h-Berichte mit aktiver App sind nicht prüfbar.** In C und D gibt es im
  Entwicklungssatz keinen 2-h-Bericht und zusammen nur 0,74 h Baseline. Ob
  das Merkmal dort einen Bericht ohne Cloud-Block von einem Ereignis mit
  Cloud-Block trennen würde, bleibt offen.
- **Nur dieses eine Merkmal.** Andere A2-Merkmale oder Generatoren an den
  A1-Roots wurden nicht untersucht.
- C und D: je 2 Falten, je rund 40 Zielereignisse; D explorativ.
- Merkmal und Root mischen zwei Uhren (unkorrigiert, D6 unverändert).

## G.5 Nicht enthalten

A2 als eigenständige Sicht, eine Live-Anbindung der Fusion, der Holdout
`E-W-B-GEN`, der Stresstest `E-COMBI`.

---

# Teil 5: Sicht A2 allein (G1, G2, G3 und RegelA2)

**Status: freigegeben und eingefroren am 05.10.2026.** Teile 1 bis 4 sind
unverändert. G1, G2 und G3 sind gemeinsam als festgelegte
Vergleichsverfahren eingefroren; **keines wird ausgewählt**. Vollständige
Beschreibung, QC, Fehlfälle und alle Zahlen: `docs/problem_b_a2.md`.

Alle Zahlen out of fold am Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die
Live-Läufe wurden nicht verwendet. Generatoren, Merkmale und Schwellen waren
vor der Auswertung fest; nichts wurde anhand der Ergebnisse angepasst.

A2-only ist eine kontinuierliche Offline-Replay-Auswertung, kein bereits
vollständig live-deploybarer Detektor (H.4).

## H.1 Eingefrorene Festlegungen

| Stufe | Festlegung | Skript |
|---|---|---|
| Blockgrundmenge | Blöcke auf tcp_443: keine Takt-Verbindung, nicht angeschnitten, keine reine Wiederholung, Nutzlast > 0 | `problem_b/build_candidates_a2.py` |
| G1 | `cloud_block` aus dem Kern, unverändert: Block der Grundmenge, dessen robuste Klasse nicht auf der Bezugsliste der Falte steht. Sichten A, B, C, D, pooled, „C+D combined“ | ebenda |
| Historie | Verbindung = `tcp_stream` des Runs; nur frühere Blöcke derselben Verbindung; höchstens die letzten 5 gültigen Werte; berechtigt ab 3 früheren Abständen | `problem_b/regeln_a2.py` |
| G2 | Kandidat, wenn Abstand / Median der letzten bis zu 5 Abstände < 0,95. Nur C, D, „C+D combined“ | ebenda |
| G3 | binäre logistische Regression (L2, C = 1, Median-Imputation, Standardisierung, klassenbalancierte Gewichte), Kandidat bei p > 0,5. Sechs Merkmale relativ zum Median der Historie: Abstand, Nutzlast vom und zum Controller, Paketzahl, Blockdauer, TLS-Datenbytes. Nur C, D, „C+D combined“ | `regeln_a2.py`, `problem_b/eval_a2.py` |
| G3, Training | positiv: Blockbeginn ±0,5 s (D6) an einem sicheren Zigbee-Anker mit Funkframe (Zielereignis, induzierte Erschütterung, Rückstellung); negativ: Baseline-Blöcke und Ereignisrun-Blöcke mehr als 5 s von jedem Anker; 0,5 bis 5 s nicht im Training, im Test normal vorhanden | `eval_a2.py` |
| Klassenstufe | ausschließlich `RegelA2` aus Problem A, je Falte gelernt; `idle` = kein Alert. Keine Rückstellungs-, Follow-up- oder Deduplikationsregel | ebenda |
| „C+D combined“ | Generator: die Falten des Schemas pooled, nur C- und D-Runs (Training von G3 und Test). Klassenstufe: die `RegelA2` der pooled-Falte, gelernt aus den Trainingsfenstern aller vier Konfigurationen | ebenda |
| Referenz | Zigbee-Anker ±0,5 s, eins zu eins, je Generator; nur zur Bewertung und zum Training von G3 in den Trainingsruns | ebenda |

Zufällige Positive (Hintergrundblöcke, die in ±0,5 s an einem Anker liegen;
11 von 135 in „C+D combined“) bleiben als Label-Rauschen der festgelegten
Definition bestehen.

## H.2 Ergebnisse (out of fold, „C+D combined“: 79 Zielereignisse, 0,74 h Baseline)

| Größe | G1 | G2 | G3 |
|---|---|---|---|
| Candidate Recall | 75 (0,949) | 57 (0,722) | 58 (0,734) |
| Kandidaten ohne Referenz in den Ereignisruns | 533 | 17 | 35 |
| Kandidaten auf Baselines je Stunde (explorativ) | 176 | 2,7 | 5,4 |
| Kandidaten je Zielereignis | 8,4 | 1,7 | 1,9 |
| Macro-F1 der vier Zielklassen nach RegelA2 | 0,329 | 0,449 | 0,410 |
| Alerts, davon richtig | 341, 52 | 113, 40 | 125, 39 |
| Fehlalarme | 289 | 73 | 86 |

Candidate Recall je Konfiguration: G1 C 35/40, D 38/39; G2 29/40, 27/39;
G3 28/40, 29/39. PR-AUC von G3: C 0,841, D 0,725, „C+D combined“ 0,798 bei
rund 6 % positiven Blöcken.

Im Entwicklungssatz wurden ereignisgekoppelte A2-Kandidaten nur bei
verbundener App (C/D) beobachtet; in A/B lag bei 0 von 118 Zielereignissen
ein G1-Kandidat vor.

**Generator:** G1 hat hohe Abdeckung bei sehr hoher Kandidatenrate. G2 und
G3 sind deutlich selektiver, verlieren aber rund ein Viertel der Ziele. Am
vorab festgelegten Operating Point liefert G3 keinen praktischen Vorteil
gegenüber G2: 58 statt 57 erkannte Ziele, aber 35 statt 17 Kandidaten ohne
Referenz in den Ereignisruns; das stärkste G3-Merkmal ist der relative
Abstand.

**Klassenstufe:** die engere End-to-End-Grenze. Rückstellungen (45 von 47)
und induzierte Erschütterungen (18 von 19) werden wie Erschütterungen als
`shock` gemeldet; Öffnen wird in 9 von 20 Fällen als Schließen benannt
(G1-Kandidaten).

**End-to-End:** bester Wert G2 mit Macro-F1 0,449, deutlich unter A1 (LR,
B1_trigger) mit 0,818 auf denselben Runs.

## H.3 Bekannte Grenzen (dokumentiert, nicht nachoptimiert)

- **Berechtigung:** 13 der 22 von G2 verfehlten Ziele liegen in den ersten
  vier Blöcken ihrer Verbindung (erstes Ereignis 40 bis 55 s nach
  Aufnahmebeginn).
- **Verschobener Median:** Nach dichten Ereignisblöcken liegt der
  Historienmedian an 119 von 644 berechtigten Blöcken der Ereignisruns unter
  19 s; 2 Ziele gehen dadurch verloren.
- **Verschmelzen:** 3 bis 4 Ereignisblöcke beginnen 0,65 bis 1,6 s vor dem
  Funkframe und liegen außerhalb der Toleranz.
- **Baselines in C und D:** 0,25 h, 0,50 h, zusammen 0,74 h. Alle Raten je
  Stunde dort sind explorativ und unsicher. Kein 2-h-Bericht, keine
  Langzeitaufnahme mit App.
- C und D: je 2 Falten, je rund 40 Zielereignisse.
- Absolute Nutzlasten sind system- und konfigurationsspezifisch.
- Verbindungsneustart und lange Lücken kommen in den C- und D-Runs nicht vor.
- Die Blockpause auf tcp_443 ist in den Bezügen `A_f1` und `pooled_f1`
  1,000 s statt 1,778 s (eingefrorene Bezüge, nicht geändert).
- Referenz und Blockzeit liegen auf zwei Uhren (unkorrigiert, D6 unverändert).

## H.4 Live-Kausalität

Die Historie von G2 und G3 ist kausal (nur Vergangenheit derselben
Verbindung). Die vorgelagerte Kennzeichnung `takt_verbindung` des Kerns
nutzt den häufigsten DNS-Namen der gesamten Aufnahme und ist damit nicht
streng live-kausal. Daran wurde nichts geändert.

## H.5 Nicht enthalten

Eine Folgeregel auf Alert-Ebene, eine weitere Generatorfamilie, eine neue
Vierklassen-Variante, eine Live-Anbindung, der Holdout `E-W-B-GEN`, der
Stresstest `E-COMBI`.

---

# Gesamtübersicht Problem B

**Gesamtfreeze am 05.10.2026.** Dieses Dokument enthält damit alle fünf
eingefrorenen Blöcke von Problem B:

| Teil | Block | eingefroren am | Einzeldokument |
|---|---|---|---|
| 1 (Abschnitte 1 bis 6 oben) | A1: Zigbee, B0 und B1_trigger | 02.10.2026 | dieses Dokument |
| 2 | A3: Long-Poll | 05.10.2026 | `docs/problem_b_a3.md` |
| 3 | A1+A3: strict und fallback | 05.10.2026 | `docs/problem_b_a1a3.md` |
| 4 | A1+A2: Negativbefund | 05.10.2026 | `docs/problem_b_a1a2.md` |
| 5 | A2 allein: G1, G2, G3, RegelA2 | 05.10.2026 | `docs/problem_b_a2.md` |

Die Übersicht fasst nur zusammen. **Sie trifft keine Auswahl und keine
Tuningentscheidung**; maßgeblich sind die Teile 1 bis 5.

## Ü.1 Fragestellung und eingefrorene Verfahren je Sicht

| Sicht | Fragestellung | Kandidaten | Regeln und Modelle | Konfigurationen |
|---|---|---|---|---|
| A1 | Lassen sich die vier Zielaktionen im laufenden Zigbee-Verkehr finden, ohne bekannte Zeitpunkte? | 52-B-Datenframe Sensor → Koordinator; R1 (Root oder `immediate_followup`) | 13 Merkmale; logistische Regression (Hauptmodell), Random Forest, D7; B0 und B1_trigger | A, B, C, D, pooled |
| A3 | Was leistet der Long-Poll-Seitenkanal allein? | `lp_zyklus` | Nutzlasttabelle (`RegelA3`) je Falte; Follow-up-Regel 4,5 s; unbekannte Nutzlast = kein Alert | B, D, „B+D combined“ |
| A1+A3 | Was ändert A3 an den A1-Roots? | A1-Root; A3-Kandidat in ±0,5 s, eins zu eins | strict und fallback, beide berichtet | B, D, „B+D combined“ |
| A1+A2 | Verbessert ein A2-Koinzidenzmerkmal die A1-Roots? | A1-Root | 13 Merkmale + `fusion_a2_bei_fokus`; LR, RF, D7; B0 und B1_trigger | A, B, C, D, pooled, „C+D combined“ |
| A2 allein | Was leistet der Cloud-Verkehr allein? | G1 `cloud_block`, G2 Taktabweichung, G3 binäre LR | `RegelA2`, keine Folgeregel | G1: alle; G2, G3: C, D, „C+D combined“ |

Für alle Sichten gleich: Kopplungstoleranz D6 = ±0,5 s; Falten strikt nach
Run; Bezug je Falte aus `fold_bezug.py`; Referenz nur nachträglich zur
Bewertung (und zum Lernen innerhalb der Trainingsfalten); keine
Driftkorrektur der Zeitstempel; kein Fensterzustand (D8).

## Ü.2 Wichtigste Entwicklungsergebnisse (out of fold)

Die Zeilen stehen auf verschiedenen Runs und sind nur innerhalb einer
Zeilengruppe vergleichbar. Fehlalarm = Alert, der kein richtig gemeldetes
Ziel ist (in Teil 1 Abschnitt 3 zählen falsche Klassen am Ziel nicht dazu;
daher dort 37 statt 64).

**Alle Konfigurationen (pooled, 197 Zielereignisse, 38,7 h Baseline)**

| Verfahren | Macro-F1 | richtig | Fehlalarme | Alerts auf Baselines je h |
|---|---|---|---|---|
| A1, LR, B0 | 0,735 | 169 | 167 | 0,465 |
| A1, LR, B1_trigger | 0,807 | 168 | 64 | 0,465 |
| A1+A2, LR, B1_trigger | 0,794 | 166 | 68 | 0,465 |
| A2 allein, G1 + RegelA2 | 0,210 | 52 | 338 | 2,25 |

**Mit lokalem Client („B+D combined“, 117 Zielereignisse, 26,0 h Baseline)**

| Verfahren | Macro-F1 | richtig | Fehlalarme | Alerts auf Baselines je h |
|---|---|---|---|---|
| A1, LR, B1_trigger | 0,801 | 99 | 41 | 0,46 |
| A3 | 0,975 | 114 | 3 | 0 |
| A1+A3 strict | 0,987 | 114 | 0 | 0 |
| A1+A3 fallback | 0,953 | 117 | 14 | 0,46 |

**Mit verbundener App („C+D combined“, 79 Zielereignisse, 0,74 h Baseline;
Raten je Stunde explorativ)**

| Verfahren | Macro-F1 | richtig | Fehlalarme | Candidate Recall |
|---|---|---|---|---|
| A1, LR, B1_trigger | 0,818 | 66 | 19 | (jeder Root ist Kandidat) |
| A1+A2, LR, B1_trigger | 0,818 | 66 | 19 | (wie A1) |
| A2 allein, G1 + RegelA2 | 0,329 | 52 | 289 | 75 von 79 |
| A2 allein, G2 + RegelA2 | 0,449 | 40 | 73 | 57 von 79 |
| A2 allein, G3 + RegelA2 | 0,410 | 39 | 86 | 58 von 79 |

In einem Satz je Sicht:

- **A1** findet alle Zielereignisse als Kandidaten und benennt 168 von 197
  richtig; die Fehlalarme kommen von Rückstellungen, 2-h-Berichten und der
  Verwechslung Schließen/Erschütterung.
- **A3** trennt die Meldungsarten über die Nutzlast fast vollständig, gibt es
  aber nur mit lokalem Client.
- **A1+A3** korrigiert A1 dort, wo ein A3-Kandidat vorliegt; strict und
  fallback unterscheiden sich darin, was ohne A3 geschieht.
- **A1+A2** verbessert A1 mit dem festgelegten Merkmal in keiner Sicht.
- **A2 allein** findet mit G1 fast jedes Ziel bei sehr vielen Kandidaten; G2
  und G3 sind selektiver und verlieren rund ein Viertel; die Klassenstufe
  begrenzt das Ergebnis.

## Ü.3 Bekannte Grenzen (übergreifend)

- **Datenbasis:** 13 Baselines und 30 Ereignisruns. A, C und D sind
  explorativ (je Klasse zwei Runs). Baselines mit App: zusammen 0,74 h, kein
  2-h-Bericht.
- **A1:** 2-h-Berichte werden gemeldet (rund 12 je Tag); Schließen ohne
  zweiten 52-B-Frame wird meist `shock`; 17 Rückstellungen bleiben nach
  B1_trigger.
- **A3 und A2:** absolute Nutzlasten sind system- und
  konfigurationsspezifisch. A3 gibt es nur mit lokalem Client. Im
  Entwicklungssatz wurden ereignisgekoppelte A2-Kandidaten nur bei
  verbundener App (C/D) beobachtet; A2-Verkehr selbst existiert auch in A/B.
- **A2 allein:** Offline-Replay-Auswertung (die Erkennung der
  Takt-Verbindungen nutzt die ganze Aufnahme); Rückstellung und induzierte
  Erschütterung sind von der Erschütterung nicht zu trennen.
- **Zeit:** Zigbee- und eth0-Zeit laufen rund 165 ppm auseinander
  (`docs/clock_drift_qc.md`); unkorrigiert, D6 unverändert. Keine
  Schlussfolgerung der Drift-Sensitivität kippt.
- **Dichte Bedienung** kommt im Entwicklungssatz kaum vor. Der
  Live-Stresslauf zeigt dafür eine Schwäche von A1
  (`docs/problem_b_live_beobachtungen.md`); er ist keine Entwicklungsdatenquelle
  und hat nichts verändert.

## Ü.4 Was nach dem Gesamtfreeze gilt

- Keine Änderung an Kandidaten, Merkmalen, Regeln, Modellen, Schwellen oder
  Toleranzen von Problem B, auch nicht aufgrund späterer Ergebnisse.
- **Live-Läufe** (Funktionstest, Smoke-Test, Stresslauf, der offene normale
  CLOSE-Test und der 12-h-Leerlauf) sind externe Live-Validierung und
  verändern keine Entwicklungsentscheidung.
- **`E-W-B-GEN`** ist ungeöffnet und wird genau einmal mit dem vorab am
  Entwicklungssatz getesteten Auswertungsskript ausgewertet
  (`problem_b_gen.md` Anhang A (ehemals `problem_b_gen_plan.md`). **`E-COMBI`** bleibt ungeöffnet bis zum
  Stresstest. Vorfälle: `docs/holdout_protokoll.md`.
  *Nachtrag 05.10.2026: GEN abgeschlossen; Ergebnisse im Abschnitt
  „Unabhängiger Holdout E-W-B-GEN“ am Ende dieses Dokuments und in
  `docs/problem_b_gen.md`.*
- Nicht enthalten: der Fensterzustand (D8), das IDS.

---

# Unabhängiger Holdout E-W-B-GEN

**GEN abgeschlossen am 05.10.2026.** Dieser Abschnitt steht getrennt von den
Entwicklungsergebnissen oben; keine Zahl der Teile 1 bis 5 und der
Gesamtübersicht wurde verändert. Vollständige Auswertung, Fallanalyse,
Wilson-Intervalle und Prüfsummen: `docs/problem_b_gen.md`. Ablauf der
Öffnung einschließlich des technischen Vorfalls: `docs/holdout_protokoll.md`.

**Datengrundlage:** `E-W-B-GEN/run01`, Konfiguration B, ein Run, 0,30 h, 10
Zielereignisse mit sicherem Anker (5 `window_open`, 5 `window_close`), keine
Zielereignisse `motion` oder `shock`, keine Baseline. `Macro-F1_observed`
ist das Mittel der F1 über (window_open, window_close) und **nicht** mit dem
Macro-F1 über vier Klassen des Entwicklungssatzes vergleichbar. Fehlalarm =
jeder Alert, der kein korrekt gemeldetes Zielereignis ist.

| Verfahren (vorab eingefroren) | richtig | Fehlalarme | Macro-F1_observed (open, close) |
|---|---|---|---|
| A1, pooled LR, B0 | 6/10 | 10 | 0,7500 |
| **A1, pooled LR, B1_trigger (Hauptmodell)** | **6/10** | **4** | **0,7500** |
| A1, pooled RF, B1_trigger (sekundär) | 7/10 | 4 | 0,8195 |
| A1, pooled D7, B1_trigger (Regelbaseline) | 3/10 | 7 | 0,2727 |
| A1, B-spezifische LR, B1_trigger (secondary) | 7/10 | 4 | 0,8195 |
| A1+A2, B1_trigger | wie A1 | wie A1 | wie A1 |
| A2 allein, G1 + RegelA2 | 0/10 (kein Kandidat) | 0 | 0 |
| A3 (primary = secondary) | 9/10 | 1 | 0,9445 |
| A1+A3 strict (primary = secondary) | 9/10 | 0 | 0,9445 |
| A1+A3 fallback (primary = secondary) | 10/10 | 0 | 1,0000 |

Candidate Recall: A1 10/10, A3 9/10, A2 (G1) 0/10. Latenz richtiger Alerts:
A1 4,6 s (fest); A3 und strict Median 0,24 s, Maximum 0,29 s; fallback
Median 0,25 s, Maximum 4,6 s (unkorrigiert über zwei Uhren).

**Fazit, mit den Grenzen eines Runs und n = 10:**

- Der A1-Generator findet alle 10 Fensterziele als Root-Kandidaten.
- Die bekannte Klassifikationsschwäche von A1 bei Fensteraktionen bleibt:
  Die 4 Ziele ohne zweiten 52-B-Frame werden `shock`, die 6 mit zweitem
  Frame richtig. Zwei der vier liegen im aktiven Vibrationszustand eines
  kurz davor geöffneten Fensters, zwei sind Öffnungen ohne ausgelöste
  Erschütterung.
- B1_trigger reduziert die Alerts an Rückstellungen (pooled LR: 6 von 6
  unterdrückt, kein Ziel verloren).
- A2 liefert in Konfiguration B weiterhin keinen ereignisgekoppelten
  G1-Kandidaten; das Merkmal `fusion_a2_bei_fokus` ist an allen Roots 0.
- A3 benennt Öffnen und Schließen an 9 von 10 Zielen richtig und verfehlt
  einen Grenzfall: ein Block mit der nicht in der Tabelle stehenden
  Nutzlast 1787 B, 0,523 s nach dem Funkframe und damit knapp außerhalb der
  vorab fixierten Kopplung von ±0,5 s.
- A1+A3 zeigt den vorgesehenen komplementären Nutzen: strict priorisiert
  Spezifität (9/10, 0 Fehlalarme), fallback nutzt A1, wo A3 fehlt, und
  erreicht in diesem einzelnen Holdout-Run 10/10 bei 0 Fehlalarmen.

**Keine nachträgliche Auswahl.** GEN ändert keine eingefrorene Wahl: Das
Hauptmodell von A1 bleibt die pooled-LR (nicht RF, nicht die B-Variante,
obwohl beide auf GEN ein Ziel mehr richtig benennen); strict und fallback
bleiben beide stehen; A2 und die A3-Tabelle bleiben unverändert; D6 bleibt
±0,5 s. Die Unterschiede zwischen den A1-Varianten betragen je ein
Zielereignis von zehn.

**Nicht gezeigt:** Bewegung und Erschütterung, die Konfigurationen A, C und
D, Fehlalarmraten je Stunde, A2 mit verbundener App. `E-COMBI` ist
ungeöffnet.

---

# Stresstest E-COMBI

**COMBI abgeschlossen am 06.10.2026.** Getrennt von Entwicklungssatz und
Holdout; keine Zahl oben wurde verändert, und Development, GEN und COMBI
werden nicht zu einer gemeinsamen Kennzahl vermischt. Vollständige
Auswertung, Fallanalyse und Prüfsummen: `docs/problem_b_combi.md`; Ablauf
der Öffnung: `docs/holdout_protokoll.md`.

**Datengrundlage:** `E-COMBI/run01`, Konfiguration B, ein Run, 0,37 h, 4
Trials je OPEN → MOTION → CLOSE in dichter Folge; 11 sichere Zielereignisse
(4 `window_open`, 4 `window_close`, 3 `motion`; eine weitere Bewegung
`zeit_unsicher`), keine eigenständige Erschütterung, keine Baseline.
`Macro-F1_observed` über (open, close, motion); nicht mit dem Macro-F1 über
vier Klassen und nicht mit GEN vergleichbar.

| Verfahren (vorab eingefroren) | richtig | Fehlalarme | Macro-F1_observed |
|---|---|---|---|
| A1, alle Varianten und Modelle (pooled und B; LR, RF, D7), B0 | 7/11 | 8 | 0,6667 |
| A1, alle Varianten und Modelle, B1_trigger | 7/11 | 4 | 0,6667 |
| A1+A2 | wie A1 | wie A1 | 0,6667 |
| A2 allein, G1 + RegelA2 | 0/11 (kein Kandidat) | 0 | 0 |
| A3 (primary = secondary) | 11/11 | 0 | 1,0000 |
| A1+A3 strict und fallback (primary = secondary) | 11/11 | 0 | 1,0000 |

**Befund, mit den Grenzen eines Runs und n = 11:**

- A1: OPEN 4/4, MOTION 3/3, CLOSE 0/4; alle vier Schließen werden `shock`.
  Gemeinsames Muster: Jedes Schließen folgt 12,6 bis 16,1 s auf das Öffnen
  desselben Fensters, liegt im aktiven Vibrationszustand der dadurch
  ausgelösten Erschütterung und hat keinen zweiten 52-B-Frame. Pooled- und
  B-Variante, LR, RF und D7 entscheiden an allen 11 Zielen identisch; das
  Ergebnis hängt nicht an der Modellwahl, sondern an der Metadatensignatur
  der dichten Schließen (dasselbe Muster wie im Live-Stresslauf).
- B1_trigger unterdrückt 4/4 Rückstellungen und verliert kein Ziel; an den
  vier CLOSE-Fehlern ändert es nichts.
- A2: 0 Kandidaten in Konfiguration B.
- A3 und A1+A3 (strict und fallback): 11/11, 0 Fehlalarme; kein Wettbewerb
  in der Zuordnung, fallback musste nie auf A1 zurückfallen. Latenz von A3
  und Fusion Median 0,24 s, Maximum 0,38 s (unkorrigiert über zwei Uhren).

**Keine nachträgliche Auswahl.** COMBI ändert keine eingefrorene Wahl:
Hauptmodell pooled-LR, beide Fusionsvarianten, A2, A3-Tabelle, D6, R1,
B1_trigger und Follow-up-Regel bleiben unverändert. Aus den vier Schließen
wird keine Regel abgeleitet.

---

# Abschluss des Ereignisklassifikators

**Stand 06.10.2026, Markierung `event-classifier-abgeschlossen`.**
Problem A (eingefroren), Problem B mit den Teilen 1 bis 5, der Holdout
`E-W-B-GEN` und der Stresstest `E-COMBI` sind ausgewertet, dokumentiert und
eingefroren. Beide zurückgehaltenen Aufnahmen wurden genau einmal
ausgewertet. Es folgt keine weitere Entwicklung des Klassifikators; der
nächste Arbeitsschritt ist das IDS.

