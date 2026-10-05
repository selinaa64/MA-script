# Problem B: Plan für den Stresstest `E-COMBI`

**Status: Plan vom 05.10.2026, wartet auf Entscheidung. Kein Code, nichts
ausgewertet.** `E-COMBI` ist ungeöffnet. Für diesen Plan wurde nichts aus
`E-COMBI` gelesen; was hier über die Aufnahme steht, folgt allein aus ihrem
Namen und ist entsprechend unsicher (bekannter Vorfall vom 04.10.2026:
`docs/holdout_protokoll.md`).

## 1. Zweck und Grenze

- `E-COMBI` ist ein **separater Stresstest**: Wie verhalten sich die
  eingefrorenen Verfahren, wenn Ereignisse dichter oder kombiniert
  auftreten?
- Er ist **keine weitere Modellwahl**. Keine Entscheidung über Merkmale,
  Modelle, Regeln, Schwellen, Toleranzen oder Varianten wird aufgrund von
  COMBI geändert. Problem B und GEN bleiben, wie sie eingefroren sind.
- Das Ergebnis wird als Stresstest berichtet, getrennt von
  Entwicklungssatz und Holdout, und nicht mit ihnen zu einer Zahl
  zusammengefasst.

## 2. Was unverändert übernommen wird

| | |
|---|---|
| Artefakte | die acht finalen Artefakte und das Manifest von GEN (SHA-256 `0773f261…`), nichts neu gelernt |
| Pfad | derselbe Ablauf wie in `eval_holdout.py`: Laden → Bezug aller Baselines → Ströme ohne Referenz → Entscheidungen → Zielereignisreferenz → Kennzahlen |
| Kennzahlen | wie bei GEN: Candidate Recall, Recall/Precision/F1 je Klasse mit 95-%-Wilson-Intervall, `Macro-F1_observed` mit ausgeschriebenem Klassensatz aus den Labels, Fehlalarme nach Herkunft (einheitliche Definition), Alerts je Ziel, Rückstellungen, Latenz |
| Sicherungen | Prüfsummen des Manifests, Trockenlauf vorab, sauberer Arbeitsstand, eigene Markierung, `oeffnung.json` vor dem Laden, technischer Rerun nach E7, Ausgabe in ein eigenes Verzeichnis `pipeline_output/holdout/combi/` |
| Vorprüfung | Vorhandensein aller Eingabedateien vor dem Öffnen (seit dem Vorfall bei GEN im Skript) |

## 3. Zusätzlich für den Stresstest (vorab festgelegt, nur beschreibend)

Diese Aufschlüsselungen ändern keine Entscheidung; sie zeigen, **wo** die
bekannten Grenzen greifen.

1. **Nach Abstand zur vorigen Handlung:** die Kennzahlen getrennt für
   Zielereignisse mit weniger als 4,5 s, 4,5 bis 34 s und mehr als 34 s seit
   der vorigen Zielhandlung desselben Sensors. Die Grenzen sind die
   eingefrorenen Konstanten (Kontext von R1; Ende des
   Rückstellungsfensters von B1_trigger), keine neuen Schwellen.
2. **Nach Vibrationszustand:** Zielereignisse im aktiven Vibrationszustand
   (zwischen einer Erschütterungsmeldung und ihrer Rückstellung laut
   Referenz) gegen die übrigen.
3. **R1:** Zielereignisse, die R1 als `immediate_followup` führt und die
   deshalb nie klassifiziert werden (im Entwicklungssatz: keines).
4. **B1_trigger:** fälschlich unterdrückte Zielereignisse und nicht
   unterdrückte Rückstellungen, einzeln aufgelistet.
5. **Fusion A1+A3:** Wettbewerb um A3-Kandidaten (mehrere Roots in ±0,5 s
   eines Kandidaten, mehrere Kandidaten an einem Root) und ob die kausale
   Zuordnung von der gierigen abweicht – dieselbe QC wie im Freeze, dort
   jeweils 0.
6. **A3-Follow-up-Regel:** Erschütterungen, die die Regel als Follow-up
   führt, obwohl die Referenz sie als eigenständig ausweist, und umgekehrt.

## 4. Offene Entscheidungen (vor dem Öffnen festzulegen)

| Nr. | Frage | Mein Vorschlag |
|---|---|---|
| C1 | In welcher Konfiguration und mit wie vielen Runs wurde `E-COMBI` aufgenommen, und wo liegen die Rohdaten? | Bitte angeben. Ich sehe nicht nach |
| C2 | Welche Varianten gelten? | primary (pooled) immer. secondary nur, wenn COMBI in Konfiguration B liegt; für A, C oder D gibt es kein konfigurationsspezifisches finales Artefakt, und es wird keines nachträglich gebaut |
| C3 | A3 und A1+A3 | nur, wenn COMBI einen lokalen Client hat (B oder D); sonst entfallen sie und stehen als „nicht definiert“ im Bericht |
| C4 | A2 allein | G1 + RegelA2 immer. G2 nur in C oder D (feste Regel, kein Training). G3 nicht: Es gibt kein finales G3-Artefakt, und nach GEN wird keines mehr gelernt |
| C5 | Trockenlauf | derselbe mechanische Trockenlauf wie bei GEN auf den Entwicklungsruns der Konfiguration von COMBI, bytegleich wiederholt; dazu ein Lauf des Öffnungszweigs mit einem Stellvertreter |
| C6 | Umsetzung | `eval_holdout.py` um genau einen zweiten Schalter für `E-COMBI` und um die sechs Aufschlüsselungen aus Abschnitt 3 erweitern; die Aufschlüsselungen laufen im Trockenlauf mit und werden dort an den Entwicklungsruns geprüft. GEN wird dabei nicht erneut gerechnet |
| C7 | Darstellung | COMBI in einem eigenen Dokument und einem eigenen Abschnitt im Freeze-Dokument, klar als Stresstest; keine Rangfolge der Verfahren |

## 5. Erwartungen (vor dem Öffnen notiert, damit sie nicht nachträglich entstehen)

Aus dem Entwicklungssatz, dem Live-Stresslauf und GEN:

- A1 benennt Fensterhandlungen ohne zweiten 52-B-Frame als `shock`; im
  aktiven Vibrationszustand fehlt dieser Frame. Bei dichter Folge ist mit
  mehr solchen Fällen zu rechnen.
- B1_trigger verfehlt Rückstellungen, wenn eine richtig benannte Handlung
  den Zustand nicht erneuert, und kann ein Ziel unterdrücken, das zufällig
  ins Rückstellungsfenster fällt.
- A3-Blöcke können verschmelzen oder später als 0,5 s kommen; Nutzlasten mit
  +781 B sind `unknown`.
- Die Zuordnung der Fusion kann bei dichter Folge erstmals Wettbewerb
  zeigen.

Treffen diese Erwartungen ein, ist das ein Befund des Stresstests und kein
Anlass für eine Änderung.

## 6. Ablauf

1. Entscheidungen C1 bis C7.
2. Skript erweitern, Invarianten ergänzen, Trockenlauf zweimal.
3. Commit und Markierung.
4. `E-COMBI` einmal öffnen; Eintrag in `docs/holdout_protokoll.md`.
5. Dokumentieren und einfrieren.

Bis Schritt 3 wird `E-COMBI` nicht gelesen.
