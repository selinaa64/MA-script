# Clock-Drift zwischen Zigbee-Sniffer und Systemzeit: QC und Sensitivität

**Status: Entwurf vom 04.10.2026, wartet auf Freigabe.** Reine Messung und
Sensitivitätsprüfung. Kein Zeitstempel wurde korrigiert, D6 (±0,5 s) ist
unverändert, Problem A und Problem B sind unverändert eingefroren.
`E-W-B-GEN` und `E-COMBI` wurden nicht verwendet (siehe
`docs/holdout_protokoll.md`).

## 1. Befund

Die Zeitstempel der Zigbee-Aufnahme laufen der Systemzeit des Raspberry Pi
linear voraus, um rund **−165 ppm** (`offset = Referenzzeit(Pi/eth0) −
Zigbee-Zeit`; negativ = Zigbee voraus). Ursache: der Sniffer
(`sniffer_file/nrf802154_sniffer.py`, `correct_time`) übernimmt die Systemzeit
nur beim ersten Frame und zählt danach mit dem Timer des nRF-Sticks. eth0,
API, Labels und das Live-Protokoll lesen die Systemzeit bei jedem Paket neu.
Welche der beiden Uhren richtig geht, ist nicht bestimmt; gemessen ist die
Differenz.

| Dauer | Versatz bei −165 ppm |
|---|---|
| 15 min | −0,15 s |
| 1 h | −0,59 s |
| 6 h | −3,57 s |
| 12 h | −7,13 s |
| 24 h | −14,26 s |

## 2. Messung (`NEW_analysis_captures/analyse_clock_drift.py`)

Hauptschätzer Theil-Sen mit 95-%-Intervall nach Sen; gewöhnliche Regression
nur zum Vergleich; Ausreißer markiert, nie entfernt. Belastbar ist ein Fit
mit mindestens 5 Punkten, mindestens 50 % der Run-Dauer oder 300 s Spanne,
Rest-MAD ≤ 5 ms und Intervall ≤ 30 ppm (bei 5 Punkten konservativ, nicht
gelockert).

| Gruppe | Runs | Drift |
|---|---|---|
| belastbar, Referenz 8444-Paket (B, D) | 10 | Median −163,8 ppm (−172,6 bis −155,8) |
| belastbar, Referenz 443-Block (C) | 3 | Median −169,3 ppm (−179,5 bis −163,0) |
| Live-Lauf 02.10.2026 | 1 | −161,6 ppm, Rest-MAD 0,7 ms |
| alle belastbaren | 14 | **Median −165,1 ppm** (−179,5 bis −155,8) |
| Fit vorhanden, nicht belastbar | 11 | Punktwerte −156 bis −182 ppm, außer E-M-C |
| ohne gemeinsame Referenz | 19 | 6 A-Ereignisruns, 13 Baselines |

8444-Paket, 443-Block und API sind keine unabhängigen Uhren: alle lesen die
Systemzeit des Pi und beziehen sich auf denselben Zigbee-Anker. Dass ihre
Steigungen in den sechs D-Runs auf höchstens 4 ppm übereinstimmen, zeigt die
Robustheit der Schätzung gegenüber der gewählten Signatur. Über das
Aufnahmedatum (16.08. bis 02.10.2026) ist kein Trend zu sehen.

`fit_offset_start_s` und `fit_offset_ende_s` enthalten den konstanten
Reaktions- bzw. Zustellversatz und sind nicht der Uhrenversatz; maßgeblich
ist die Steigung.

**Langzeit-Baselines: nicht per Fit bestimmbar.** Es gibt keine gemeinsamen
Vergleichspunkte. Aus dem Aufnahmeende (rohe Aufnahme) folgt nur eine
Schranke: B-LONG mindestens −147 ppm (hart), höchstens −237 ppm (Annahme zur
letzten Frame-Lücke); B-LONG-A −38 bis −267 ppm. Beides ist mit −165 ppm
vereinbar, bestätigt es aber nicht.

## 3. Sensitivität der Cross-Layer-Aussagen

`NEW_analysis_captures/analyse_drift_sensitivitaet.py` und
`models/drift_sensitivitaet_stufe2.py`. Die Zeitachsen werden nur im Speicher
aufeinander umgerechnet; aufgerufen werden die Originalfunktionen. V0 (keine
Umrechnung) gibt jeden Ist-Zustand zahlengleich wieder.

Varianten: V1 = belastbarer Ereignisrun mit eigenem Wert (13 Runs), nicht
belastbarer Ereignisrun mit dem Median (17, `median_imputed`), Baseline mit
dem Median als **Annahme** (13, `assumed_global`); V2 = −155,8 ppm, V3 =
−179,5 ppm überall.

| Prüfpunkt | Ist-Zustand | V1 bis V3 | Urteil |
|---|---|---|---|
| S1 D6, A1↔A3: 8444-Block des Ankers in ±0,5 s | 225 von 228 | 225 von 228 | unverändert |
| S2 A1↔A2 (C, D): eigener 443-Block in ±0,5 s | 130 von 153 | 130 von 153 | unverändert |
| S3 Vergleichszeilen Ereignis/Baseline bei ±0,5 s | – | gleich | unverändert |
| S4 K1: A3-Kandidat nach Funkframe | 0 | 0 | unverändert |
| S4 K1: „irgendein Block“ in den Langzeit-Baselines | – | Einzelzahlen schwanken auf Zufallsniveau | Urteil „keine Kopplung“ bleibt |
| S5 2-h-Bericht mit A3- bzw. A2-Kandidat | 0 von 12, 0 von 18 | 0 von 12, 0 von 18 | unverändert |
| S6 Fenster mit geändertem eth0-Merkmal | 0 | 74 bis 77 von 28 158, kein Ereignisfenster | siehe Stufe 2 |
| S7 Negativfenster entfällt / kommt dazu | 0 | 0 / 0 / 1 | praktisch unverändert |

Ergänzungen:

- S1: Der Versatz des 8444-Blocks rückt von Median −0,033 s (77 % negativ)
  auf +0,016 s (3 % negativ). Dass der Folgeverkehr „scheinbar vor dem
  Funkframe“ lag, war die Drift.
- S5, Drift-Scan (Diagnose, kein Wert daraus gewählt): Über −237 bis −147 ppm
  bleibt es bei 0 Kandidaten. Die Spitze „irgendein 443-Block“ bei rund −110
  ppm (15 von 18) ist Aliasing mit dem Cloud-Lebenszeichen (Periode 10,0008
  s; 720 Perioden = Berichtsabstand); in B-LONG-A steht die Phase dort bei
  +2,07 s. Ebenso liegen die Berichte in Rohzeit phasenfest zum
  Long-Poll-Zyklus (230 × 31,3103 s). Periodische Anker gegen periodischen
  Hintergrund sind mit „Anker gegen Zufall“ nur eingeschränkt beurteilbar.
- S7: 25 bis 31 Rasterfenster der Langzeit-Baselines wechseln das
  Sonderverkehr-Kennzeichen (nur Auswertungsgruppe). In kein Negativfenster
  fällt eine bekannte Meldung. Umgerechnet wurden nur Intervalle auf
  Systemzeit (234 Sperrintervalle, alle Sonderverkehr-Intervalle), nicht die
  167 Zigbee-eigenen.

### Stufe 2: Neubewertung der Cross-Layer-Sichten von Problem A

Gleiche Runs, Falten, Sets, Modelle, Hyperparameter, Imputation, Regeln und
Kennzahlen; `train_eval.main()` unverändert, nur mit umgerechneten
eth0-Spalten je Falten-Bezug. V0 gibt die eth0-Spalten aller 12 Matrizen und
alle 487 272 eingefrorenen Vorhersagen wieder. Je Matrix ändern sich 74 bis
105 Fenster, darunter kein Ereignisfenster und kein 2-h-Bericht.

| Sicht | geänderte Vorhersagen (V1) | Macro-F1 gepoolt, V0 → V1 / V2 / V3 | Urteil |
|---|---|---|---|
| A3-Regel (`d7_a3`) | 0 | 0,986 → 0,986 | identisch |
| A1+A3, D7 | 0 | 0,686 → 0,686 | identisch |
| A1+A3, LR | 17 von 37 344 | 0,740 → 0,762 / 0,750 / 0,749 | numerisch leicht verändert, Schlussfolgerung unverändert |
| A1+A3, RF | 1 | 0,772 → 0,773 / 0,772 / 0,773 | numerisch leicht verändert, Schlussfolgerung unverändert |
| A1+A2, D7 und LR | 0 | 0,690 und 0,773, unverändert | identisch |
| A1+A2, RF | 4 von 56 316 | 0,757 → 0,757 (B +0,009, C −0,016) | numerisch leicht verändert, Schlussfolgerung unverändert |
| A2, D7 | 7 | 0,493 → 0,497 | numerisch leicht verändert, Schlussfolgerung unverändert |
| A2, RF | 94 | 0,339 → 0,336 | numerisch leicht verändert, Schlussfolgerung unverändert |
| A2, LR | 1330 | 0,300 → 0,300 / 0,299 / 0,300 | numerisch verändert, Schlussfolgerung unverändert |

Größte Änderung eines Macro-F1: 0,022 (A1+A3, LR, gepoolt B/D). 13 von 42
Set-Modell-Paaren ändern den Macro-F1.

Zu A2, LR: 1267 der 1330 geänderten Vorhersagen liegen im Set `a2_B`. Dieses
Modell meldet fast jedes Negativfenster als Ereignis (17 950 von rund 18 000,
Macro-F1 0,015); welche Ereignisklasse es nennt, kippt bei kleinsten
Änderungen im Training (z. B. 479-mal `motion` → `window_close`). Die
Recall-Werte je Klasse der A2-LR in einzelnen Konfigurationen sind deshalb
nicht belastbar und ändern sich stark (z. B. `a2_D`: `shock` 0,40 → 0,
`window_open` 0 → 0,40). Die Aussage „A2 trägt in A und B nichts und ist in C
und D schwach“ bleibt.

Zu A1+A3, LR: Die Änderung stammt aus Leerlauf-Fenstern mit Sonderverkehr in
B-LONG (7 Fehlalarme weniger, 1 mehr). Dort ist die Drift Annahme, kein
Messwert.

## 4. Schlussfolgerung

Es besteht eine systematische, lineare Drift von rund −165 ppm zwischen
Zigbee-Sniffer-Zeit und Systemzeit. Die Sensitivitätsanalyse zeigt, dass sie
die Cross-Layer-Aussagen bei der verwendeten Kopplungstoleranz von ±0,5 s
nicht verändert. Einzelne Hintergrund- und Negativfenster ändern ihre
Cross-Layer-Merkmalswerte; die Bewertung der Cross-Layer-Sichten ändert sich
dadurch um höchstens 0,022 im Macro-F1, die A3-Regel und die Sicht A1+A2 mit
LR und D7 gar nicht, und keine Schlussfolgerung kippt.

Die Pipeline bekommt keine nachträgliche Driftkorrektur. Problem B/A1 ist
nicht betroffen (nur Zigbee-Zeit).

**Für künftige Aufnahmen:** Bei längeren Live- oder Cross-Layer-Aufnahmen
(A2, A3, Fusion in Problem B; Vergleiche gegen API, eth0 oder ein Protokoll
auf Systemzeit) muss die Drift berücksichtigt werden: nach 1 h rund 0,6 s,
nach 24 h rund 14 s.

## 5. Dateien

| Inhalt | Ort |
|---|---|
| Messung | `NEW_analysis_captures/analyse_clock_drift.py` → `pipeline_output/qc/clock_drift/` |
| Sensitivität S1 bis S7 | `NEW_analysis_captures/analyse_drift_sensitivitaet.py` → `pipeline_output/qc/clock_drift/sensitivitaet/` |
| Stufe 2 | `models/drift_sensitivitaet_stufe2.py` → `pipeline_output/qc/clock_drift/sensitivitaet/stufe2/` |
