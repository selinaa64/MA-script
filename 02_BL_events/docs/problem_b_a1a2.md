# Problem B: Fusion A1+A2

**Status: FROZEN, eingefroren am 05.10.2026 als Negativbefund.** Ab jetzt
werden Merkmal, Verfahren und Auswertung nicht mehr geändert, auch nicht
aufgrund von Live-Läufen oder des Holdouts. A1 (Teil 1 von
`problem_b_freeze.md`), A3 und A1+A3 sind eingefroren und unverändert. Alle
Zahlen out of fold am Entwicklungssatz; `E-W-B-GEN`, `E-COMBI` und die
Live-Läufe wurden nicht verwendet. Nichts wurde anhand der Ergebnisse
angepasst.

**Kernaussage.** Das vorab festgelegte Merkmal `fusion_a2_bei_fokus`
verbessert A1 mit dem primären LR-Modell in keiner Sicht. In A/B ist es
praktisch immer 0, in C/D fast immer 1, auch bei Restores. Im
Entwicklungssatz korreliert es damit stark mit dem App-/Konfigurationszustand
und liefert keine zusätzliche Ereignistrennung.

Der Negativbefund gilt nur für dieses eine Koinzidenzmerkmal an A1-Roots. Er
ist keine Aussage über A2 insgesamt. Die logistische Regression bleibt das
Hauptmodell, der Random Forest sekundär; er wird nicht nachträglich
bevorzugt.

Skript: `problem_b/fusion_a1a2.py`, Ausgabe:
`pipeline_output/problem_b/fusion_a1a2/`.

## 1. Was gerechnet wird

Ausgangspunkt ist der A1-Root. A2 erzeugt keinen eigenen Kandidaten und
keinen eigenen Alert; es liefert ein Merkmal am Root.

| Baustein | Festlegung |
|---|---|
| Kandidaten | die Roots von A1 (`kandidaten_roh.csv`, `r1_rolle == root`), unverändert |
| Merkmale | die 13 eingefrorenen A1-Merkmale (Kern + Abstand) und genau ein A2-Merkmal: `fusion_a2_bei_fokus` |
| `fusion_a2_bei_fokus` | 1, wenn ein Kandidat des Generators G1 (`cloud_block`) höchstens ±0,5 s (D6) vom Root beginnt, sonst 0 |
| A2-Kandidaten | G1 mit dem Bezug der jeweiligen Falte (`fold_bezug.py`, unverändert). G2 und G3 kommen nicht vor |
| Modelle | logistische Regression (Hauptmodell), Random Forest (sekundär), D7 = `RegelFusion` aus Problem A |
| Ausgang | die eingefrorenen Regeln B0 und B1_trigger auf der Fusionsvorhersage |
| Latenz | die von A1 (4,6 s). Das A2-Merkmal steht nach 0,5 s fest |

Der Merkmalssatz ist die im Feature-Set `fusion_a1a2_<schema>` bereits
definierte Variante `kern+abstand` (14 Spalten). Keine Merkmalssuche.

## 2. Können die Problem-A-Modelle direkt verwendet werden?

Nein, aus zwei Gründen:

1. Problem A speichert keine Modelle (`train_eval.py` passt je Falte an und
   schreibt nur Vorhersagen).
2. Die eingefrorene Problem-A-Auswertung der Fusion lief mit der Variante
   `kern` (12 A1-Merkmale + A2-Merkmal). Der hier festgelegte Satz ist
   `kern+abstand` (13 + 1).

Deshalb wird je Falte neu angepasst, mit exakt dem eingefrorenen Verfahren:
dieselben Trainingsfenster (Problem-A-Fenster der Trainingsruns aus dem Set
`fusion_a1a2_<schema>`, Merkmale aus der Matrix der Falte), Median-Imputation,
Standardisierung, LR (L2, C = 1), RF (500 Bäume, fester Seed),
klassenbalancierte Gewichte. Keine neue Modell- oder
Hyperparameterentscheidung.

Zwei Selbsttests sichern das ab (`selbsttest.csv`, Abbruch bei Abweichung):

| Selbsttest | Ergebnis |
|---|---|
| Dieselbe Anpassung mit der Variante `kern` gibt die eingefrorenen Problem-A-Vorhersagen (LR, RF, D7) wieder | 12 von 12 Falten |
| `fusion_a2_bei_fokus` am Root gleicht dem Wert des Problem-A-Fensters am selben Ankerframe | 424 von 424 Roots |

Getestet wird ausschließlich auf den Roots der Testruns der Falte; kein
Oracle-Fenster ist Kandidat.

## 3. Wo das A2-Merkmal gesetzt ist

Roots mit `fusion_a2_bei_fokus = 1` / alle Roots (Schema pooled, `kontext.csv`):

| Referenz | A | B | C | D |
|---|---|---|---|---|
| Ziel: Öffnen | 0/10 | 0/19 | 10/10 | 10/10 |
| Ziel: Schließen | 0/10 | 0/19 | 10/10 | 10/10 |
| Ziel: Bewegung | 0/10 | 0/20 | 7/10 | 9/9 |
| Ziel: Erschütterung | 0/10 | 0/20 | 10/10 | 9/10 |
| Rückstellung | 0/24 | 0/47 | 24/24 | 23/23 |
| 2-h-Bericht | 0/6 | 0/12 | – | – |
| ohne Referenz | – | 0/2 | – | 1/1 |

Das ist der Kern des Ergebnisses:

- Ohne verbundene App (A, B) ist das Merkmal an jedem Root 0.
- Mit App (C, D) ist es an fast jedem Root 1 – an Zielereignissen (75 von 79)
  **und an allen 47 Rückstellungen**. Die Zentrale meldet auch die
  Rückstellung in die Cloud.
- Die 2-h-Berichte liegen nur in A und B (Langzeitaufnahmen); dort ist das
  Merkmal 0 wie bei den Zielereignissen derselben Konfigurationen. In C und D
  gibt es keinen 2-h-Bericht im Entwicklungssatz.

Das Merkmal trennt damit an den Roots weder Ziel von Rückstellung noch Ziel
von 2-h-Bericht. In den Schemata je Konfiguration ist es praktisch konstant;
im Schema pooled zeigt es an, ob die App verbunden ist.

## 4. Kennzahlen (logistische Regression)

Macro-F1 der vier Zielklassen:

| Ausgang | A | B | C | D | pooled | C+D combined |
|---|---|---|---|---|---|---|
| A1, B0 | 0,665 | 0,714 | 0,769 | 0,752 | 0,735 | 0,740 |
| Fusion, B0 | 0,665 | 0,711 | 0,769 | 0,743 | 0,724 | 0,740 |
| A1, B1_trigger | 0,728 | 0,790 | 0,859 | 0,815 | 0,807 | 0,818 |
| Fusion, B1_trigger | 0,728 | 0,790 | 0,859 | 0,815 | 0,794 | 0,818 |

„C+D combined“ ist das Schema pooled, ausgewertet nur auf den Roots der C-
und D-Runs (kein eigenes Training). C und D haben nur 0,25 h bzw. 0,5 h
Baseline und keinen 2-h-Bericht.

Nach B1_trigger im Einzelnen:

| Größe | B: A1 | B: Fusion | D: A1 | D: Fusion | pooled: A1 | pooled: Fusion |
|---|---|---|---|---|---|---|
| Zielereignisse | 78 | 78 | 39 | 39 | 197 | 197 |
| Alerts | 98 | 98 | 42 | 42 | 232 | 234 |
| davon richtig | 67 | 67 | 32 | 32 | 168 | 166 |
| Fehlalarme | 31 | 31 | 10 | 10 | 64 | 68 |
| – falsche Klasse am Ziel | 10 | 10 | 6 | 6 | 27 | 29 |
| – Rückstellung | 7 | 7 | 4 | 4 | 17 | 19 |
| – 2-h-Bericht | 12 | 12 | 0 | 0 | 18 | 18 |
| – ohne Referenz | 2 | 2 | 0 | 0 | 2 | 2 |
| Ziele ohne Alert | 1 | 1 | 1 | 1 | 2 | 2 |
| Alerts auf Baselines je h | 0,47 | 0,47 | 0 | 0 | 0,46 | 0,46 |
| Alerts je Zielereignis | 1,06 | 1,06 | 1,08 | 1,08 | 1,07 | 1,08 |
| Ziele mit mehreren Alerts | 5 | 5 | 3 | 3 | 14 | 16 |

Recall | Precision | F1 je Klasse, Schema pooled, nach B1_trigger:

| Klasse | A1 | Fusion |
|---|---|---|
| window_open | 0,898 \| 0,957 \| 0,926 | 0,898 \| 0,957 \| 0,926 |
| window_close | 0,612 \| 0,833 \| 0,706 | 0,612 \| 0,750 \| 0,674 |
| motion | 1,000 \| 1,000 \| 1,000 | 1,000 \| 1,000 \| 1,000 |
| shock | 0,900 \| 0,446 \| 0,596 | 0,860 \| 0,434 \| 0,577 |

Alle Klassenwerte je Schema, Modell und Ausgang: `klassen.csv`.

## 5. Was A2 an den A1-Entscheidungen ändert

Roots, an denen die Fusion (LR) eine andere Klasse oder einen anderen
Ausgang hat als A1:

| Schema | Run | Konf. | A2-Kontext | A1 → Fusion (Klasse) | nach B1_trigger | Referenz |
|---|---|---|---|---|---|---|
| B | E-S-B run03 | B | 0 | shock → window_close | beide unterdrückt | Rückstellung |
| D | E-S-D run01 | D | 1 | shock → window_open | beide unterdrückt | Rückstellung |
| pooled | B-LONG run01 | B | 0 | shock → window_close | Alert bleibt, andere Klasse | 2-h-Bericht |
| pooled | B-LONG-A run01 | A | 0 | shock → window_close | Alert bleibt, andere Klasse | 2-h-Bericht |
| pooled | E-S-B run02 | B | 0 | shock → window_close | **richtig → falsch** | Ziel: Erschütterung |
| pooled | E-S-B run02 | B | 0 | shock (gleich) | **unterdrückt → Alert** | Rückstellung |
| pooled | E-S-B run03 | B | 0 | shock → window_close | **richtig → falsch** | Ziel: Erschütterung |
| pooled | E-S-B run03 | B | 0 | shock (gleich) | **unterdrückt → Alert** | Rückstellung |
| pooled | E-W-A run01 | A | 0 | shock → window_close | beide unterdrückt | Rückstellung |

- **Von A2 korrigierte A1-Fehler: 0** (in jedem Schema).
- **Von A2 verschlechterte richtige A1-Entscheidungen: 2 Zielereignisse** im
  Schema pooled (zwei Erschütterungen in B werden `window_close`), dazu 2
  Rückstellungen, die B1_trigger danach nicht mehr unterdrückt: Die
  Erschütterung davor heißt jetzt `window_close`, und damit beginnt kein
  Rückstellungs-Zustand.
- Alle Änderungen im Schema pooled liegen an Roots **ohne** A2-Kontext (A, B).
  An den 127 Roots der C- und D-Runs ändert die Fusion im Schema pooled
  keine einzige Entscheidung („C+D combined“ identisch).
- In den Schemata B und D wechselt je eine Rückstellung die Klasse; B1_trigger
  unterdrückt sie in beiden Fällen, die Kennzahlen nach B1_trigger sind
  identisch.

Deutung (gekennzeichnet): Im Schema pooled wirkt das Merkmal als Anzeige der
Konfiguration, nicht des Ereignisses. Das Modell verschiebt damit Grenzen
für Roots in A und B; für C und D bleibt alles gleich. Die einzelne Änderung
im Schema B (Merkmal im Test überall 0) ist ein Nebeneffekt der anderen
Anpassung, kein Beitrag von A2.

Fälle mit und ohne A2-Kontext (Schema pooled, LR, nach B1_trigger;
`falltabelle.csv`):

| A2-Kontext | Roots | Fusion = A1 | Fusion ≠ A1 |
|---|---|---|---|
| 1 (nur C, D) | 124 | 124 | 0 |
| 0 (211 Roots in A, B; 4 Zielereignisse in C, D) | 215 | 208 | 7 |

Gezählt sind alle 339 Roots des Schemas pooled, auch die 3 mit unsicherem
Anker, die in keine Kennzahl eingehen.

Die vollständige Falltabelle „A1-Klasse | B1_trigger | A2-Kontext |
Fusionsausgang | Referenz“ für jede Sicht steht in `falltabelle.csv`;
Wechsel der Zielereignisse zwischen richtig, falsche Klasse und kein Alert
in `wechsel.csv`.

## 6. Andere Modelle

Macro-F1 nach B1_trigger:

| Modell | Ausgang | A | B | C | D | pooled | C+D combined |
|---|---|---|---|---|---|---|---|
| D7 | A1 | 0,594 | 0,604 | 0,651 | 0,609 | 0,610 | 0,630 |
| D7 | Fusion | 0,594 | 0,604 | 0,651 | 0,609 | 0,610 | 0,630 |
| LR | A1 | 0,728 | 0,790 | 0,859 | 0,815 | 0,807 | 0,818 |
| LR | Fusion | 0,728 | 0,790 | 0,859 | 0,815 | 0,794 | 0,818 |
| RF | A1 | 0,664 | 0,769 | 0,742 | 0,679 | 0,760 | 0,765 |
| RF | Fusion | 0,664 | 0,763 | 0,742 | 0,741 | 0,782 | 0,779 |

- D7 (`RegelFusion`): keine einzige Vorhersage ändert sich.
- RF: 22 Roots wechseln im Schema pooled die Klasse, im Schema D 3 (dort
  zwei Schließen richtig statt `window_open`). Der RF bleibt in jedem Schema
  unter der LR von A1 allein. Bei 39 Zielereignissen in D entspricht der
  Unterschied zwei Ereignissen; ohne Unsicherheitsangabe ist das kein Beleg
  für einen Nutzen von A2.

## 7. Einordnung

- Die Fusion A1+A2 mit dem festgelegten Merkmal verbessert A1 in keinem
  Schema (LR). In B, C, D und „C+D combined“ sind die Kennzahlen nach
  B1_trigger identisch, im Schema pooled etwas schlechter (0,807 → 0,794).
- Die beiden großen Fehlerquellen von A1 bleiben: Rückstellungen (das Merkmal
  ist dort ebenfalls 1) und 2-h-Berichte (nur in A, B; Merkmal dort immer 0).
  Auch die Verwechslung Schließen/Erschütterung bleibt.
- Ob A2 bei 2-h-Berichten **mit** App helfen würde (Bericht ohne Cloud-Block
  gegen Ereignis mit Cloud-Block), lässt sich am Entwicklungssatz nicht
  prüfen: In C und D gibt es keinen 2-h-Bericht und zusammen nur 0,74 h
  Baseline.
- Das Ergebnis ist ein Befund über dieses eine, vorab festgelegte
  Koinzidenzmerkmal an A1-Roots, kein Urteil über A2 insgesamt.

## 8. Grenzen

- C und D: je 2 Falten, je rund 40 Zielereignisse; D explorativ.
- Merkmal und Root mischen zwei Uhren (unkorrigiert, D6 unverändert). Die
  Drift-Sensitivität (Stufe 2) hat für `fusion_a1a2` keine Änderung der
  LR-Vorhersagen gezeigt.
- Der Generator G1 erzeugt in C und D auch ohne Ereignis Kandidaten
  (Baseline-Analyse, Schritt KR: 165–182 je Stunde, App-Abfrage alle rund
  20 s). Ein Treffer in ±0,5 s kann deshalb Zufall sein; wie oft, ist hier
  nicht gemessen.

## 9. Reproduzierbarkeit

```bash
python problem_b/fusion_a1a2.py
```

```bash
python problem_b/fusion_a1a2.py --nur-auswertung
```

Zwei Invarianten in `tests/test_invarianten.py`: die beiden Selbsttests und
der Merkmalssatz (`test_fusion_a1a2_selbsttest`); die Roots, die A1-Spalten
und der Ausgang (`test_fusion_a1a2_roots`).
