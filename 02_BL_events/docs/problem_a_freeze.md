# Problem A: Freeze-Spezifikation

**Status: Entwurf vom 02.10.2026, wartet auf Freigabe.** Erst nach der Freigabe
beginnt Problem B (kontinuierlicher Zigbee-Kandidatengenerator).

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

## 4. Ausgewählte A1-Variante: Kern + Abstand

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

- Der 2-h-Bericht wird nie als `idle` erkannt (0 von 18; 17-mal als `shock`).
  Auf A1 ist er von einer eigenständigen Erschütterung nicht zu
  unterscheiden; das trennt nur der Long-Poll-Seitenkanal (A3).
- Ein Schließen ohne eigene Erschütterung wird meist als `shock` erkannt
  (16 von 48 Schließ-Fenstern).
- A, C und D sind explorativ: je Klasse ein Trainingsrun mit fünf Fenstern.

## 6. Robustheit (`models/robustheit.py`)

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

| Datei (unter `pipeline_output/`) | md5 |
|---|---|
| `features/_windows/windows.csv` | 938a7788c300981ac2019810feeb52b2 |
| `features/_roh/merkmale_roh.csv` | 4366ab1034a39c381e2998749e418fdd |
| `features/_roh/merkmale_spalten.csv` | 2f8adf0874d5009e0c94d2d393cbc9e1 |
| `features/_folds/folds.csv` | 5ee439c4f82581c6fa4f597ac59c4f4b |
| `features/_folds/gewichte.csv` | 9d026f1f023c4970667b92d4a9df46bb |
| `analysis_new/baseline/baseline_bezug.json` | f77a96bb198e5adbe080ed80b425a183 |
| `evaluation/problem_a/ablation_kern+abstand/vorhersagen.csv` | d0ae7fefb853174a5e1ba7ecdc3ed237 |

Skripte: `features/build_windows.py`, `features/build_features.py`,
`features/make_feature_set.py`, `models/build_folds.py`,
`models/fold_bezug.py`, `models/train_eval.py`, `models/robustheit.py`.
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

## 9. Offen bis zur Freigabe

- Bestätigung, dass „logistische Regression, Kern + Abstand“ die
  A1-Konfiguration für Problem B ist.
- Ob der Random Forest in Problem B als zweites Verfahren mitläuft.
- Ob die Sets A2 und A1+A2 in Problem A so stehen bleiben (ohne Ablation,
  Hauptlauf mit dem Kern).
