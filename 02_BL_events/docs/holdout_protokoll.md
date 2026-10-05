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

`E-W-B-GEN`: kein Vorfall bekannt.

## Vorbereitung der Holdout-Auswertung (05.10.2026)

Stand vor dem Öffnen:

- Problem B ist vollständig eingefroren (`docs/problem_b_freeze.md`).
- Finale Artefakte, Manifest (SHA-256 `0773f26133af5f34fbb86bb97ce945204ffe1f37ec15af297f60f5732ba743ea`) und
  Auswertungsskript sind fertig und nur mit Entwicklungsruns getestet
  (`docs/problem_b_gen_plan.md`, Abschnitt 9).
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
Commit und Ergebnis des Reruns werden hier nachgetragen.

Für die Vorprüfung der Korrektur wurde am Holdout nur geprüft, **ob** die
Eingabedateien vorhanden sind (Run-Index-Eintrag, aufbereitete Dateien,
`labels.csv`); ihr Inhalt wurde nicht gelesen. `E-COMBI`: kein Vorfall.
