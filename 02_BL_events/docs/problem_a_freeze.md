# Problem A: Freeze-Spezifikation

**Status: freigegeben (02.10.2026).** A1-Entscheidung, Robustheitsprüfung und
A2-Bereinigung sind freigegeben; Problem A ist mit diesem Stand eingefroren.
Danach beginnt Problem B (kontinuierlicher Zigbee-Kandidatengenerator).

**Alle Ergebnisse in diesem Dokument beruhen auf Oracle-Segmentierung** (die
Lage der Fenster stammt aus der Referenz) und einer bewusst sauberen
Negativklasse. Es sind Aussagen zur Separierbarkeit, **keine Erkennungs- oder
Fehlalarmraten für den Live-Betrieb**.

Freigegebene Entscheidungen:

- **A1-Hauptmodell:** Sicht A1, Merkmale Kern + Abstand, multinomiale
  logistische Regression, L2, **C = 1**. C wird nicht nachträglich aufgrund
  der Sensitivitätsanalyse geändert.
- **Random Forest:** sekundäres Vergleichsmodell mit den festgelegten
  Parametern, auch später in Problem B.
- **D7:** Regelbaseline.
- **History:** nicht übernommen.
- **A2-Haupt-ML:** nur `a2_n_kandidaten` und `a2_kandidat_in_toleranz`.
- **`a2_nutzlast_vom` / `a2_nutzlast_zum`:** nicht ML-fähig; nur Signatur
  und QC.
- **D7 der Sicht A2:** eine separate Signaturbaseline auf der absoluten
  Nutzlast (1-NN auf `a2_nutzlast_vom`), getrennt vom ML-Merkmalsraum.
- **A1+A2:** der Hauptlauf mit dem Kern bleibt, keine zusätzliche Ablation.
  Das Set besteht aus dem A1-Kern und `fusion_a2_bei_fokus`; die absolute
  Nutzlast auf A2 benutzt es nicht.

Dieses Dokument hält fest, was für Problem A gilt und ab der Freigabe nicht
mehr geändert wird. Herleitung und alle Zahlen:
`docs/feature_sets_event_classifier_ids_aktualisiert_v3.md` (Phasen 3 bis 5),
`docs/ereignis_analyse_uebersicht.md`, `docs/baseline_analyse_uebersicht.md`.

---

## 1. Was Problem A beantwortet

„Sind die Aktionen anhand dieser Metadaten separierbar?“ – auf Fenstern, deren
Lage aus der Referenz stammt (Oracle-Segmentierung), mit einer bewusst
sauberen Negativklasse (clean idle).

Nicht beantwortet wird, ob ein Angreifer die Ereignisse im laufenden Verkehr
findet. Aus Problem A folgen **keine** Erkennungs- oder Fehlalarmraten für den
Live-Betrieb; das ist Problem B.

Die Kreuzvalidierung ist eine Cross-Run-Evaluation innerhalb des
Entwicklungssatzes. Merkmalsliste, Fokus-Regel und Blattstruktur der
Regelbaseline wurden am ganzen Entwicklungssatz entworfen und dann
eingefroren; sie ist keine vollständig unabhängige Evaluation dieses Designs.

## 2. Daten

- **Entwicklungssatz:** 13 Baselines und 30 Ereignisaufnahmen
  (E-W/M/S-A bis -D).
- **Nicht angefasst:** `E-W-B-GEN` (Holdout, genau einmal am Ende) und
  `E-COMBI` (Stresstest). Beide haben in keiner Datei dieser Stufe ein
  Fenster.

## 3. Eingefrorene Festlegungen

| Punkt | Festlegung |
|---|---|
| Zielklassen | `window_open`, `window_close`, `motion`, `shock` (nur eigenständig), `idle` |
| Folgemeldungen | induzierte Erschütterung, Rückstellung, zweiter Bewegungsaustausch: kein eigenes Fenster, keine Klasse, nie `idle` |
| Fenster (D1) | Zigbee-Anker −0,5 s bis +4,5 s |
| Negative (D4) | außerhalb von 60 s vor bis 150 s nach jeder bekannten Meldung; Herkünfte `hn_bericht_52b`, `hn_austausch`, `idle_raster`; vollständiger Pool, kein Sampling |
| Fokus-Knoten | Sender des ersten nicht wiederholten Sensor-Datenframes im Fenster, sonst des ersten Data Requests, sonst kein Fokus; für alle Fenster gleich, ohne Label |
| Undefinierte Werte | NaN in der Matrix; Imputation mit dem Median der Trainingsfalte |
| Kopplung (D6) | ±0,5 s symmetrisch |
| Falten | A, C, D je 2; B 4; pooled 2; jeder Run genau einmal im Test, kein Run in Training und Test |
| Gewichte | klassenbalanciert, `1 / (5 · Trainingsfenster der Klasse)` |
| Bezug für A2/Fusion | je Falte nur aus Baselines außerhalb des Tests |
| Modelle | Regelbaseline D7; logistische Regression (multinomial, L2, C = 1); Random Forest (500 Bäume, `min_samples_leaf` = 2, `max_features` = sqrt, Seed 20261002) |
| Hyperparameter | fest; keine Wahl anhand der äußeren Testfalten |
| Auswertung | Macro-F1 über fünf Klassen; idle getrennt nach `hn_bericht_52b`, `hn_austausch`, `idle_raster`, `sonderverkehr` |

## 4. Ausgewählte A1-Variante: Kern + Abstand [freigegeben]

13 Merkmale, alle `offline_and_live`, alle innerhalb des Fensters:

`n_k2c_52`, `n_k2c_51`, `n_k2c_43`, `n_k2c_sonst`, `n_c2k_43`, `n_c2k_48`,
`n_c2k_sonst`, `zweiter_52_vorhanden`, `n_polls`, `erster_poll_s`,
`poll_abstand_median_s`, `n_ack_pending`, `zweiter_52_abstand_s`.

Nicht übernommen:

- **History** (`dt_voriger_52_s`, `voriger_52_im_rueckblick`): hebt das
  Schließen stark, kodiert aber das Versuchsraster (dem Schließen geht im
  Versuch fast immer wenige Sekunden vorher ein 52-B-Frame voraus). Der Inhalt
  gehört als expliziter Zustand in Problem B (D8), nicht als Fenstermerkmal.
- **Nachlauf** (`nachlauf_ende_s`, `nachlauf_zensiert`): im Fenster praktisch
  konstant.

Einschränkung zu `zweiter_52_abstand_s`: vollständig beobachtbar, aber der
Unterschied Öffnen/Schließen (1,72 gegen 2,35 s) kann von Montage, Bedienung
und Testaufbau abhängen.

## 5. Ergebnis der eingefrorenen Konfiguration

Logistische Regression, Kern + Abstand, out of fold:

| Set | Macro-F1 | Öffnen | Schließen | Bewegung | shock | idle |
|---|---|---|---|---|---|---|
| a1_A | 0,80 | 0,90 | 0,70 | 0,80 | 0,70 | 0,999 |
| a1_B | 0,84 | 0,89 | 0,58 | 1,00 | 0,95 | 0,999 |
| a1_C | 0,87 | 1,00 | 0,50 | 1,00 | 1,00 | 0,991 |
| a1_D | 0,90 | 0,80 | 0,78 | 1,00 | 0,90 | 1,000 |
| a1_pooled | 0,87 | 0,90 | 0,63 | 1,00 | 0,92 | 0,999 |

Die Spalten nach Macro-F1 sind Recall je Klasse. Im gepoolten Set: Schließen
F1 0,71 (Precision 0,83), `shock` F1 0,69 (Precision 0,55).

Zum Vergleich im gepoolten Set: Regelbaseline 0,69; logistische Regression
nur mit dem Kern 0,77; Random Forest mit Kern + Abstand 0,83.

**Bekannte Grenzen dieser Konfiguration:**

- Mit dem ausgewählten A1-Merkmalsraum und den untersuchten Modellen wird der
  2-h-Bericht nicht zuverlässig von Ereignissen getrennt: 0 von 18 werden als
  `idle` erkannt, 17 als `shock`. Im Long-Poll-Seitenkanal (A3) werden alle 12
  dort vorhandenen Berichte richtig als `idle` erkannt.
- Schließen (gepooltes Set, an den einzelnen Vorhersagen nachgezählt):

  | Schließ-Fenster | Anzahl | als Schließen | als `shock` | als Öffnen |
  |---|---|---|---|---|
  | ohne zweiten 52-B-Frame im Primärfenster | 26 | 9 | 16 | 1 |
  | mit zweitem 52-B-Frame (induzierte Erschütterung) | 22 | 21 | 0 | 1 |
  | gesamt | 48 | 30 | 16 | 2 |

  Die 16 als `shock` klassifizierten CLOSE-Fenster gehören zu den Fällen ohne
  beobachtbaren zweiten 52-B-Frame im Primärfenster. Daraus folgt keine
  allgemeine Ununterscheidbarkeit von Schließen und `shock`: mit zweitem
  52-B-Frame werden 21 von 22 Schließungen richtig erkannt, und auch ohne ihn
  9 von 26. Es ist eine Grenze dieses Merkmalsraums bei Schließungen ohne
  induzierte Erschütterung.
- A, C und D sind explorativ: je Klasse ein Trainingsrun mit fünf Fenstern.

## 5a. A2 nach der Bereinigung (02.10.2026)

**Anlass.** D5 hält fest, dass absolute Bytes und Recordgrößen auf A2 stark von
der Konfiguration abhängen und kein robustes Hauptmerkmal sind. Die
Kandidatennutzlast `a2_nutzlast_vom` / `a2_nutzlast_zum` stand trotzdem in der
modellierbaren Gruppe `a2`. Das ist bereinigt.

| Gruppe | Spalten | LR/RF | je Falte zu bilden | Verfügbarkeit |
|---|---|---|---|---|
| `a2` (ML-Hauptset) | `a2_n_kandidaten`, `a2_kandidat_in_toleranz` | ja | ja | `offline_oracle_only` |
| `a2_signatur` | `a2_nutzlast_vom`, `a2_nutzlast_zum` | **nein** | ja | `offline_oracle_only` |

Die Spalten von `a2_signatur` bleiben in der Roh-Matrix: für die QC und für
die Regelbaseline D7 der Sicht A2. Diese ist eine **eindimensionale
Signaturbaseline (1-NN auf `a2_nutzlast_vom`)** und steht getrennt vom
ML-Merkmalsraum. Ihr Ergebnis belegt nicht, dass die absolute Nutzlast ein
robustes A2-Merkmal wäre; sie zeigt nur, was diese eine Größe innerhalb
derselben Konfiguration und desselben Aufnahmezeitraums hergibt.

Macro-F1 der Sicht A2, vorher (mit Nutzlast als Merkmal) → nachher:

| Set | D7 (Signaturbaseline) | LR | RF |
|---|---|---|---|
| a2_A | 0,20 → 0,20 | 0,20 → 0,20 | 0,01 → 0,01 |
| a2_B | 0,20 → 0,20 | 0,01 → 0,02 | 0,01 → 0,01 |
| a2_C | 0,74 → 0,74 | 0,49 → 0,35 | 0,47 → 0,38 |
| a2_D | 0,81 → 0,81 | 0,47 → 0,41 | 0,68 → 0,41 |
| a2_pooled | 0,49 → 0,49 | 0,35 → 0,30 | 0,41 → 0,34 |

- In C und D bleibt von der bisherigen ML-Leistung wenig: Macro-F1 0,35 bis
  0,41. Mit zwei Merkmalen („Kandidat vorhanden“, „Zahl der Kandidaten“)
  trennen die Modelle im Wesentlichen Ereignis gegen Ruhe, nicht die Klassen
  untereinander. Der Anteil richtig erkannter Ereignisfenster fällt in D beim
  Random Forest von 0,73 auf 0,32.
- In A und B gibt es ohne verbundene App keinen Folgeverkehr; die Modelle sind
  dort entartet (vorher wie nachher).
- D7 ist unverändert, weil die Regel die Nutzlast weiter aus der Matrix liest.
- Die Sichten A1, A1+A2 und A1+A3 sind unverändert: ihre Vorhersagen und alle
  Kennzahlen sind identisch zum Stand vor der Bereinigung, ebenso die
  Ablationen und die Robustheitsergebnisse (Vergleich der Vorhersagen und der
  Prüfsummen).

## 6. Robustheit (`models/robustheit.py`) [freigegeben]

**Random Forest über die Seeds 1 bis 5** (out of fold; Mittel und Spanne):

| Set | RF Macro-F1 | RF CLOSE-Recall | LR Macro-F1 | LR CLOSE-Recall |
|---|---|---|---|---|
| a1_A | 0,742 (0,722–0,757) | 0,68 (0,60–0,70) | 0,804 | 0,70 |
| a1_B | 0,830 (0,819–0,838) | 0,67 (0,63–0,68) | 0,841 | 0,58 |
| a1_C | 0,772 (0,765–0,798) | 0,32 (0,30–0,40) | 0,870 | 0,50 |
| a1_D | 0,794 (0,762–0,817) | 0,47 (0,33–0,56) | 0,899 | 0,78 |
| a1_pooled | 0,838 (0,838–0,842) | 0,65 (0,65–0,67) | 0,866 | 0,63 |

Die Seed-Spanne beschreibt den Zufall des Verfahrens, nicht die Unsicherheit
der Generalisierung. Je Falte schwankt der Random Forest in den kleinen Sets
deutlich (D, Falte 2: 0,74 bis 0,85), im gepoolten Set kaum.

**Empfindlichkeit gegenüber den Hyperparametern** (äußeres Ergebnis je
Rasterwert, nur beschreibend):

| Set | LR C = 0,1 / 1 / 10 | RF `min_samples_leaf` = 1 / 2 / 5 |
|---|---|---|
| a1_B, Macro-F1 | 0,844 / 0,841 / 0,830 | 0,821 / 0,826 / 0,811 |
| a1_B, CLOSE-Recall | 0,53 / 0,58 / 0,58 | 0,63 / 0,68 / 0,58 |
| a1_pooled, Macro-F1 | 0,880 / 0,866 / 0,844 | 0,827 / 0,834 / 0,852 |
| a1_pooled, CLOSE-Recall | 0,65 / 0,63 / 0,60 | 0,67 / 0,63 / 0,63 |

**Verschachtelte Wahl** (innen Leave-one-run-out in der äußeren
Trainingsfalte; die äußere Testfalte beeinflusst nichts):

| Set | Modell | verschachtelt | fester Wert |
|---|---|---|---|
| a1_B | LR | 0,839 | 0,841 |
| a1_B | RF | 0,826 | 0,826 |
| a1_pooled | LR | 0,872 | 0,866 |
| a1_pooled | RF | 0,852 | 0,834 |

Gewählt wurde für die logistische Regression in vier von sechs äußeren Falten
C = 0,1, einmal 1 und einmal 10; für den Random Forest in B meist 2, im
gepoolten Set 5. Die Unterschiede zum festen Wert liegen bei höchstens 0,02
Macro-F1. Die Werte des Hauptlaufs werden deshalb **nicht** nachträglich
geändert.

**Schluss:** Die Aussage „logistische Regression mit Kern + Abstand“ hält. Sie
liegt in jedem Set über dem Random Forest (über alle fünf Seeds), ist
gegenüber C wenig empfindlich, und die verschachtelte Wahl bringt keinen
belastbaren Gewinn. Nicht robust ist der CLOSE-Recall in den kleinen Sets: er
hängt dort an einzelnen Fenstern (5 bis 10 je Falte).

## 7. Dateien dieses Stands

Prüfsummen des eingefrorenen Stands (md5 der Dateien im Arbeitsverzeichnis,
02.10.2026, nach dem vollständigen Neulauf von `fold_bezug.py` und des
Hauptlaufs):

| Datei (unter `pipeline_output/`) | md5 |
|---|---|
| `features/_windows/windows.csv` | 938a7788c300981ac2019810feeb52b2 |
| `features/_roh/merkmale_roh.csv` | 4366ab1034a39c381e2998749e418fdd |
| `features/_roh/merkmale_spalten.csv` | 15f77adda59edd8d6fc9c8428a8c56df |
| `features/_folds/folds.csv` | 5ee439c4f82581c6fa4f597ac59c4f4b |
| `features/_folds/gewichte.csv` | 9d026f1f023c4970667b92d4a9df46bb |
| `features/_folds/bezug_zuordnung.csv` | bc45a8a0d951caf00a53033f838c425f |
| `features/_folds/matrix/*.csv` (12 Dateien, in Namensreihenfolge aneinandergehängt) | e90fc605a67976bd399732adf3627ae4 |
| `analysis_new/baseline/baseline_bezug.json` | f77a96bb198e5adbe080ed80b425a183 |
| `evaluation/problem_a/vorhersagen.csv` (Hauptlauf, Kern) | 5d0db633498af1f53cf48ea3abf4e316 |
| `evaluation/problem_a/metriken_set.csv` | 002181536ba080bbb3375bca49b43764 |
| `evaluation/problem_a/ablation_kern+abstand/vorhersagen.csv` | d0ae7fefb853174a5e1ba7ecdc3ed237 |
| `evaluation/problem_a/ablation_kern+abstand/metriken_set.csv` | ccef6866e2dc75eb9e71a5d7c97a5b1e |
| `evaluation/problem_a/robustheit/seeds_oof.csv` | 8ebce98aaf8f395c127c5a7ca1cdf324 |
| `evaluation/problem_a/robustheit/nested_aussen.csv` | 95049cd134971683fd5262494fc60bb1 |
| `evaluation/problem_a/robustheit/sensitivitaet.csv` | cadcac09403556232cead158e2ef2fc5 |

**Reproduzierbarkeit (geprüft am 02.10.2026).** `fold_bezug.py` wurde mit dem
bereinigten Code vollständig neu gerechnet: alle 12 Falten-Matrizen und alle
15 Bezugsdateien sind bytegleich zum vorigen Lauf, kein Testrun steht in
einem Fit. Der anschließende Hauptlauf ergibt bytegleiche Vorhersagen und
Kennzahlen. Einzige abweichende Datei ist `qc/folds/folds_bezug.csv`, weil
sie die Laufzeit je Falte enthält.

Skripte: `features/build_windows.py`, `features/build_features.py`,
`features/make_feature_set.py`, `models/build_folds.py`,
`models/fold_bezug.py`, `models/train_eval.py`, `models/robustheit.py`, in
der Fassung des Commits, der dieses Dokument enthält.
Versionen: Python 3.12.9, scikit-learn 1.9.0, numpy 2.4.0, pandas 3.0.2.

## 8. Was in Problem B übergeht

- die 13 Merkmale aus Abschnitt 4 mit ihren Definitionen in
  `build_features.py`,
- die Fokus-Knoten-Regel (in Problem B liefert der Kandidat den Fokus),
- die Fensterlage −0,5 bis +4,5 s um den Kandidaten,
- die Kopplungstoleranz ±0,5 s.

Neu in Problem B und hier bewusst **nicht** festgelegt: der
Kandidatengenerator im kontinuierlichen Verkehr, ereignisnahes idle, die
Verknüpfungsregel für Folgemeldungen (D2), der Live-Zustand OPEN/CLOSE (D8),
ein eigener Kandidatengenerator für A2 und die Verankerung von A3 allein am
8444-Kandidaten.

## 9. Stand der Entscheidungen

Nichts mehr offen. Entschieden und freigegeben: A1-Hauptmodell (logistische
Regression, Kern + Abstand, L2, C = 1), Random Forest als sekundäres
Vergleichsmodell auch in Problem B, D7 als Regelbaseline, History nicht
übernommen, A2-Bereinigung (Abschnitt 5a), A1+A2 ohne weitere Ablation.

`E-W-B-GEN` und `E-COMBI` sind in keiner Datei dieses Stands enthalten.
