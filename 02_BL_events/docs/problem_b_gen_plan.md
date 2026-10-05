# Problem B: Plan für die Holdout-Auswertung `E-W-B-GEN`

**Status: Entscheidungen E1 bis E8 am 05.10.2026 festgelegt; Umsetzung in
`problem_b/train_final_holdout.py` und `problem_b/eval_holdout.py`.**
`E-W-B-GEN` ist ungeöffnet. Für Plan und Umsetzung wurde nichts aus
`E-W-B-GEN` oder `E-COMBI` gelesen. Was über den Holdout bekannt ist, hat
die Nutzerin bestätigt (E8): ein Run, Konfiguration B, Fensterereignisse.
Diese Angabe wurde nicht verwendet, um Regeln oder Modelle anzupassen.

## 1. Grundsatz

- Problem B ist eingefroren (`docs/problem_b_freeze.md`, Teile 1 bis 5).
- Das Auswertungsskript wird **vor** dem Öffnen fertiggestellt, nur mit
  Entwicklungsruns trocken getestet, committet und markiert.
- Danach wird `E-W-B-GEN` **genau einmal** ausgewertet.
- Nach dem Öffnen gibt es kein Training, keine Merkmals-, Regel- oder
  Schwellenentscheidung mehr. Das Skript kann technisch nichts anpassen: Es
  lädt nur fertige, per Prüfsumme festgelegte Artefakte.
- Der Holdout misst die eingefrorenen Verfahren. Er wählt nichts aus.

## 2. Was ausgewertet wird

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

## 3. Entscheidungen E1 bis E8 (ENTSCHIEDEN am 05.10.2026)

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

### Varianten auf dem Holdout (aus E1 bis E3)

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

## 4. Aufbau des Skripts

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

## 5. Sicherungen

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

## 6. Trockenlauf (nur Entwicklungsruns)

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

## 7. Ablauf

1. Entscheidungen E1 bis E8 (erledigt, Abschnitt 3).
2. Finale Artefakte bauen, Manifest schreiben.
3. Skript und Invarianten schreiben; Trockenlauf.
4. Durchsicht, Commit, Markierung (Tag).
5. `--oeffnen`, einmal.
6. Eintrag in `docs/holdout_protokoll.md` (Zeit, Commit, Manifest), Bericht.

Bis Schritt 4 wird `E-W-B-GEN` nicht gelesen.

## 8. Was der Holdout nicht zeigen kann

- Er gehört (dem Namen nach) zu einer Konfiguration und einer Ereignisart.
  Über C, D, Bewegung und eigenständige Erschütterung sagt er nichts.
- A2 allein mit G2 und G3 und der Nutzen des A2-Merkmals mit App bleiben
  ungeprüft.
- Ohne Baseline im Holdout gibt es keine Fehlalarmrate je Stunde.
- Der 12-h-Leerlauf ist davon getrennt: externe Live-Validierung, keine
  Entwicklungsentscheidung.

## 9. Umsetzung (Stand 05.10.2026, Holdout ungeöffnet)

### Finale Artefakte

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

### Auswertungsskript

`problem_b/eval_holdout.py`. Es ruft keine Anpassung auf; Modelle und
Tabellen kommen aus den Dateien des Manifests. Die Zielklassen stehen
nirgends fest im Skript: der Klassensatz für `Macro-F1_observed` kommt aus
der Referenz der ausgewerteten Runs.

Abweichung vom Entwurf in Abschnitt 5: Die Markierung heißt
`HOLDOUT_TAG` = `holdout-gen-bereit` und muss auf dem aktuellen
Commit liegen. `oeffnung.json` wird geschrieben, **bevor** der Holdout
geladen wird (Status `begonnen`, danach `abgeschlossen`); bricht der Lauf
dazwischen ab, ist nur noch ein technischer Rerun möglich (E7).

### Trockenlauf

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

### Öffnen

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

### Nachtrag: erste Öffnung abgebrochen, technischer Rerun (05.10.2026)

Die erste Öffnung (18:07:28, Commit `41ddebe`) ist vor jeder Ausgabe
abgebrochen: Das Skript erwartete die Rohdaten des Runs unter
`dataset/events/`, der Holdout liegt unter `dataset/generalization/`. Der
Ordner eines Runs wird jetzt im Datensatz gefunden; vor dem Laden prüft das
Skript das Vorhandensein aller Eingabedateien. Nach E7 läuft die Auswertung
als technischer Rerun mit demselben Manifest; Einzelheiten und Befehl in
`docs/holdout_protokoll.md`.

### Nachtrag: GEN abgeschlossen (05.10.2026)

Der technische Rerun `rohdatenpfad` ist erfolgreich gelaufen (18:22:06,
Commit `eee2cdb`, dasselbe Manifest). Ergebnisse: `docs/problem_b_gen.md`;
Ablauf: `docs/holdout_protokoll.md`. Der Plan ist damit abgearbeitet; nach
dem Lauf wurde nichts an Verfahren oder Artefakten geändert.

