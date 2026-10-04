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
