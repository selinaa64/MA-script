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
- Finale Artefakte, Manifest (SHA-256 `d8502c966fe121a44dc5950cc4f8e9c35dc0e0309f84139d8f2b2966ff850548`) und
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

