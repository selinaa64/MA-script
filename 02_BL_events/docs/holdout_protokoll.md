# Protokoll: Umgang mit Holdout und Stresstest

`E-W-B-GEN` (finaler Holdout) und `E-COMBI` (Stresstest) werden für keine
Analyse, keine Merkmals-, Regel- oder Modellentscheidung verwendet. Hier
steht jeder Vorfall, bei dem Inhalte dieser Aufnahmen dennoch sichtbar
wurden.

| Datum | Aufnahme | Vorfall |
|---|---|---|
| 04.10.2026 | E-COMBI | one row accidentally displayed while inspecting eval_events.csv; not used for analysis, tuning or decisions. |

Einzelheiten zum Eintrag vom 04.10.2026: Beim Nachsehen der Spalten von
`pipeline_output/prepared/ground_truth/eval_events.csv` (Vorbereitung der
Drift-Sensitivität, Frage nach der Zeitbasis der Sperrintervalle) wurde neben
der Kopfzeile die erste Datenzeile ausgegeben. Sie gehört zu E-COMBI (eine
Meldung, mit Zeitstempel, Klasse und Label). Die Zeile ging in keine Rechnung
ein; die Skripte der Drift-QC filtern auf den Entwicklungssatz. Die Datei wird
seitdem nur noch gefiltert gelesen.

`E-W-B-GEN`: kein Vorfall vor dem 04.10.2026 im ursprünglichen Protokoll vermerkt.

**Nachtrag 22.10.2026 (aus der Repo-Analyse vom 16.10., `berichte/historie/repo-analyse.md` Kurzfassung 11, und der Zigbee-Abnahme):** Drei weitere Berührungen, die hier fehlten:

| Datum | Aufnahme | Vorfall |
|---|---|---|
| 17.09.2026 | E-W-B-GEN | In der Archivpipeline (Stand `freeze-angreifer-v2`) wurde der Run als „Online“-Testfall ausgewertet (`online_E-W-B-GEN_run01.json`, nur noch im Archiv). Diese Pipeline und ihre Merkmale/Modelle wurden anschließend vollständig verworfen; keine Entscheidung der neuen Pipeline beruht darauf. |
| 29.09.2026 | E-W-B-GEN, E-COMBI | Ad-hoc-Prüfung des 8444-Verkehrs über alle Runs einschließlich GEN/COMBI (Zählung, keine Merkmals- oder Regelentscheidung). |
| bis 14.10.2026 | E-COMBI | In der Abnahme der Zigbee-Referenz gegen die API (`build_zigbee_ground_truth.ABNAHME_AUSSCHLUSS`) war E-COMBI bis zum 14.10. als Referenzrun enthalten (28 Runs, 251/254); seitdem ausgeschlossen (27 Runs, 231/234). Die Abnahme ist eine Prüfung der Referenz, keine Modellentscheidung; COMBI war am 06.10. bereits geöffnet. |

Konsequenz für die Thesis: „blieb während der gesamten Entwicklung unberücksichtigt“ ist durch „wurde für keine Merkmals-, Regel- oder Modellentscheidung verwendet; drei dokumentierte Berührungen ohne Einfluss“ zu ersetzen.

## Vorbereitung der Holdout-Auswertung (05.10.2026)

Stand vor dem Öffnen:

- Problem B ist vollständig eingefroren (`docs/problem_b_freeze.md`).
- Finale Artefakte, Manifest (SHA-256 `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea`) und
  Auswertungsskript sind fertig und nur mit Entwicklungsruns getestet
  (`problem_b_gen.md` Anhang A (ehemals `problem_b_gen_plan.md`), Abschnitt 9).
- Der Trockenlauf hat 19 Entwicklungsruns der
  Konfiguration B geladen und keine ausgeschlossene Aufnahme
  (`pipeline_output/holdout/trockenlauf/protokoll.json`).
- `E-W-B-GEN` ist **ungeöffnet**: Es gibt kein Verzeichnis
  `pipeline_output/holdout/gen/` und keine `oeffnung.json`. Kein Skript
  dieser Vorbereitung lädt den Holdout; der einzige Weg dorthin ist
  `eval_holdout.py --oeffnen`.
- `E-COMBI`: weiterhin ungeöffnet; kein neuer Vorfall.

Die Öffnung selbst wird hier mit Zeit, Commit und Manifest eingetragen.

## Öffnung von `E-W-B-GEN` am 05.10.2026: begonnen, vor jeder Ausgabe abgebrochen

| | |
|---|---|
| Zeit | 05.10.2026, 18:07:28 (`pipeline_output/holdout/gen/oeffnung.json`) |
| Commit, Markierung | `41ddebe`, `holdout-gen-bereit` |
| Manifest | `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea` |
| Status | `begonnen`; der Lauf ist abgebrochen |

**Was geschehen ist.** Die Nutzerin hat `eval_holdout.py --oeffnen`
gestartet. Das Skript hat die Öffnung vermerkt und ist danach abgebrochen.
Im Ausgabeverzeichnis liegt nur `oeffnung.json`; es wurde **keine
Ergebnistabelle geschrieben und keine Kennzahl ausgegeben**. Der Holdout ist
damit geladen, aber nicht eingesehen worden.

**Ursache (technischer Fehler der Umsetzung).** Das Skript erwartete die
Rohdaten des Runs (`labels.csv`, Long-Poll-Mitschnitt) fest unter
`dataset/events/<condition>/<run>`. Der Holdout liegt in einer eigenen Gruppe
des Datensatzes (`dataset/generalization/E-W-B-GEN/run01`). Der Trockenlauf
konnte das nicht aufdecken, weil alle Entwicklungsruns unter `events`
liegen. Die Ursache ist aus dem Code und der Angabe der Nutzerin zum
Speicherort abgeleitet; die Fehlermeldung des abgebrochenen Laufs liegt hier
nicht vor.

**Korrektur (nur Umsetzungsebene, E7).**

- `eval_holdout.py` findet den Ordner eines Runs jetzt im Datensatz
  (`dataset/<gruppe>/<condition>/<run>`), so wie die Aufbereitung
  (`prepare/build_ground_truth.py`), statt die Gruppe festzuschreiben. Das
  gilt für die Labels der Prüfung Label → Zigbee und für den
  Long-Poll-Mitschnitt, den `s_stoerintervalle()` für die Kennzeichnung der
  Fehlerschleifen liest; `s_stoerintervalle()` selbst ist unverändert.
- Neu: Vor dem Laden prüft das Skript, ob alle Eingabedateien vorhanden sind,
  und bricht sonst ab, **bevor** `oeffnung.json` geschrieben wird.
- Keine Änderung an Merkmalen, Modellen, Regeln, Schwellen oder Toleranzen.
  Kein Artefakt neu trainiert; das Manifest ist unverändert.
- Der Trockenlauf auf den Entwicklungsruns ist mit der Korrektur bytegleich
  zum Stand davor.
- `oeffnung.json` der ersten Öffnung bleibt unverändert erhalten.

**Wie es weitergeht.** Die Auswertung läuft als `technischer Rerun` mit
demselben Manifest:

```bash
python problem_b/eval_holdout.py --oeffnen --technischer-rerun rohdatenpfad
```

Ausgabe nach `pipeline_output/holdout/gen_technischer_rerun_rohdatenpfad/`.
Commit und Ergebnis des Reruns stehen im folgenden Abschnitt.

Für die Vorprüfung der Korrektur wurde am Holdout nur geprüft, **ob** die
Eingabedateien vorhanden sind (Run-Index-Eintrag, aufbereitete Dateien,
`labels.csv`); ihr Inhalt wurde nicht gelesen. `E-COMBI`: kein Vorfall.

## Abschluss: technischer Rerun `rohdatenpfad` am 05.10.2026

| | |
|---|---|
| Zeit | 05.10.2026, 18:22:06 (`pipeline_output/holdout/gen_technischer_rerun_rohdatenpfad/lauf.json`) |
| Art, Status | `technischer Rerun`, `abgeschlossen` |
| Commit | `eee2cdb3599dfab07155a8a2b9cccc8007a5dee4` |
| Manifest | `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea` – dasselbe wie bei der ersten Öffnung |
| Geladen | `E-W-B-GEN/run01` |

**Ablauf, vollständig.**

1. 18:07:28, Commit `41ddebe`: erste Öffnung begonnen. Der Lauf brach ab,
   nachdem der Holdout geladen und die Entscheidungen gerechnet waren, beim
   Anhängen der Referenz. `oeffnung.json` trägt den Status `begonnen`. Es
   wurde keine Ergebnistabelle geschrieben und keine Kennzahl ausgegeben.
2. Ursache, genau: `eval_holdout.py` las die Labels für die Prüfung
   Label → Zigbee aus `dataset/events/<condition>/<run>/labels.csv`. Diesen
   Ordner gibt es für den Holdout nicht; er liegt unter
   `dataset/generalization/E-W-B-GEN/run01/`. Dieselbe feste Annahme stand
   in dem Pfad, unter dem `s_stoerintervalle()` den Long-Poll-Mitschnitt für
   die Kennzeichnung von Fehlerschleifen sucht (dort ohne Abbruch: es wurde
   schlicht nichts gefunden). Die Fehlermeldung des abgebrochenen Laufs lag
   bei der Korrektur nicht vor; dass der Lauf mit genau dieser Korrektur und
   ohne jede andere Änderung durchlief, bestätigt die Ursache.
3. 18:13, Commit `eee2cdb`: Korrektur nur auf Umsetzungsebene (Ordner des
   Runs im Datensatz finden; Vorprüfung der Eingabedateien vor dem
   Schreiben von `oeffnung.json`). Manifest und alle eingefrorenen Artefakte
   unverändert; Trockenlauf auf den Entwicklungsruns bytegleich.
4. 18:19: Der Arbeitsstand wurde auf die Markierung `holdout-gen-bereit`
   (`41ddebe`) zurückgesetzt. Dadurch fehlten die Korrektur und die
   `oeffnung.json`. Ein Aufruf des technischen Reruns in diesem Zustand
   wurde vom Skript abgewiesen („Ein technischer Rerun setzt eine Oeffnung
   voraus“), bevor etwas geladen wurde. Danach wurde der Stand `eee2cdb`
   wiederhergestellt; `oeffnung.json` der ersten Öffnung liegt unverändert
   vor (Zeit 18:07:28, Status `begonnen`). Weitere Aufrufe sind in den
   Dateien nicht belegt.
5. 18:22:06, Commit `eee2cdb`: technischer Rerun `rohdatenpfad`, erfolgreich
   abgeschlossen. Erst mit diesem Lauf wurden Ergebnisse von GEN sichtbar.

**Feststellungen.**

- Aus dem abgebrochenen ersten Lauf gibt es keine Ergebnisse; es wurde
  nichts davon für eine Entwicklungsentscheidung verwendet.
- Der technische Rerun folgte E7: Korrektur nur der Umsetzung, neuer
  Commit, eigener Ausgabeordner, ursprüngliche `oeffnung.json` erhalten.
- Manifest und eingefrorene Artefakte blieben unverändert; am 05.10.2026
  nach dem Lauf nachgerechnet: alle Prüfsummen stimmen.
- Die Prüfsummen der neun Ergebnistabellen stimmen mit `lauf.json` überein;
  sie stehen in `docs/problem_b_gen.md`, Abschnitt 1.
- **Nach Sichtung von GEN wurde keine methodische Entscheidung geändert:**
  keine Merkmale, Modelle, Regeln, Schwellen, Toleranzen, Artefakte, keine
  Auswahl eines Verfahrens (`docs/problem_b_gen.md`, Abschnitt 10).
- Der Lauf wird nicht erneut gerechnet. Stand eingefroren mit der Markierung
  `problem-b-gen-ausgewertet`.

`E-COMBI`: weiterhin ungeöffnet; kein neuer Vorfall. Plan für die spätere
Auswertung: `problem_b_combi.md` Anhang A (ehemals `problem_b_combi_plan.md`).

## Vorbereitung des Stresstests `E-COMBI` (05.10.2026)

Stand vor dem Öffnen:

- Entscheidungen C1 bis C7 festgelegt (`problem_b_combi.md` Anhang A (ehemals `problem_b_combi_plan.md`). Die
  Angaben zur Aufnahme (Konfiguration B, ein Run `run01`, 4 Trials mit
  OPEN, MOTION, CLOSE) stammen aus der Versuchsplanung und
  Aufnahmedokumentation, nicht aus einer Einsicht in die Daten.
- Eigenes Skript `problem_b/eval_combi.py`; `eval_holdout.py` ist seit dem
  GEN-Lauf unverändert. Artefakte und Manifest (SHA-256
  `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea`)
  unverändert; nichts trainiert.
- Der Trockenlauf hat die 19 Entwicklungsruns der Konfiguration B geladen
  und keine ausgeschlossene Aufnahme
  (`pipeline_output/holdout/combi_trockenlauf/protokoll.json`). Der
  Öffnungszweig wurde nur mit einem Entwicklungsrun als Stellvertreter in
  einem temporären Verzeichnis ausgeführt.
- `E-COMBI` ist **ungeöffnet**: Es gibt kein Verzeichnis
  `pipeline_output/holdout/combi/` und keine `oeffnung.json`. Am Stresstest
  wurde nichts gelesen, auch nicht das Vorhandensein von Dateien.
- Die eingefrorenen GEN-Dateien und ihre Prüfsummen sind unverändert; GEN
  wurde nicht erneut gerechnet.
- Der Vorfall vom 04.10.2026 (eine Zeile von `E-COMBI` versehentlich
  angezeigt) bleibt oben unverändert dokumentiert.

Die Öffnung wird hier mit Zeit, Commit und Manifest eingetragen.

## Öffnung von `E-COMBI` am 06.10.2026: abgeschlossen

| | |
|---|---|
| Zeit | 06.10.2026, 09:45:19 (`pipeline_output/holdout/combi/oeffnung.json`) |
| Art, Status | erste Öffnung, `abgeschlossen` |
| Commit, Markierung | `f0f7beeb64bd9706ad96ed6eb2aa8aeb4cfcee2a`, `problem-b-combi-bereit` |
| Basis-Manifest | `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea` |
| Code | `eval_combi.py` `ccedaf58fa83a5f818a6d25129a6aaf1823df6e8df4e8711c8d9261931dd8783`, `eval_holdout.py` `ea859be3615e3d237b05124b32908bb6819dc12ca46f53e9f4caf4d26aebcae0` |
| Geladen | `E-COMBI/run01`, Konfiguration B |

- Die Öffnung lief ohne technischen Vorfall in einem Durchgang; alle
  Sperren und Vorprüfungen (genau `run01`, Eingabedateien,
  Long-Poll-Mitschnitt, Verkehr auf tcp_8444) waren erfüllt.
- Die Prüfsummen der 17 Ergebnistabellen stimmen mit `oeffnung.json` überein
  und stehen in `docs/problem_b_combi.md`, Abschnitt 1.
- Der Stresstest wird nicht erneut gerechnet. Nach Sichtung wurde keine
  methodische Entscheidung geändert: keine Merkmale, Modelle, Regeln,
  Schwellen, Toleranzen, Artefakte, keine Auswahl eines Verfahrens
  (`docs/problem_b_combi.md`, Abschnitt 9).
- Der Vorfall vom 04.10.2026 (eine Zeile von `E-COMBI` versehentlich
  angezeigt) bleibt oben unverändert dokumentiert; er hatte keinen Einfluss
  auf Entwicklung, Holdout oder Stresstest.
- Stand eingefroren mit der Markierung `event-classifier-abgeschlossen`.

Damit sind alle zurückgehaltenen Aufnahmen genau einmal ausgewertet:
`E-W-B-GEN` (technischer Rerun `rohdatenpfad`, 05.10.2026) und `E-COMBI`
(erste Öffnung, 06.10.2026).

