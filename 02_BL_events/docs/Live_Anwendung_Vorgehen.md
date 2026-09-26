# Vom trainierten Modell zur Live-Anwendung

Stand 17.09.2026. Wie aus dem ausgewerteten Event-Classifier ein Werkzeug wird, das der passive Angreifer im laufenden Verkehr anwendet — demonstriert am GEN-Holdout.

## Rahmen (wichtig für die Arbeit)

„Anwendung auf ein Opfer" heißt hier **Demonstration am eigenen Testbed bzw. an einer zurückgehaltenen eigenen Aufnahme** — nicht der Einsatz gegen ein fremdes, nicht einwilligendes System (illegal). Der GEN-Run ist der ideale Stellvertreter: das Modell hat ihn nie gesehen, und er wird verarbeitet, als käme er live herein.

## Die zwei fehlenden Schritte

`train_eval.py` macht nur Kreuzvalidierung und wirft das Modell weg. Für die Anwendung braucht es:

1. **`models/train_final_model.py`** — trainiert den Classifier (Feature-Set A-ZB) auf allen Ereignisfenstern außer GEN und speichert Modell + Merkmalsliste + Klassen als `pipeline_output/models/event_classifier_A-ZB.joblib`.

2. **`models/online_klassifikator.py`** — lädt das Modell, liest Zigbee-Frames in Zeitreihenfolge, erkennt Ereignisse an der 52-Byte-Länge (kein Label, keine Entschlüsselung), verankert das Fenster am Frame, rechnet dieselben Merkmale, klassifiziert. Eingabe ist eine prepared-CSV (Reproduktion) oder — für den echten Live-Betrieb — derselbe Frame-Strom direkt aus dem nRF-Sniffer; nur `frames_lesen()` muss dafür getauscht werden.

Aufruf:

```
python models/train_final_model.py
python models/online_klassifikator.py \
    pipeline_output/prepared/zigbee/E-W-B-GEN/run01/E-W-B-GEN_run01_ZIGBEE.csv
```

## Ergebnis am GEN-Holdout

**Label-verankert** (ein Fenster je bekanntem Ereignis, so wie in der Auswertung): **8 von 10** Ereignissen korrekt (Stand 17.09., kanonisches Merkmalsmodul; Artefakt `evaluation/online_E-W-B-GEN_run01.json`). Ein `window_open` und ein `window_close` wurden als `shock` gelesen — beide bei kurzer Haltezeit, wo die induzierte Erschütterung das Fenster dominiert. (Der frühere Wert 9/10 stammte aus einem älteren Modellstand.)

**Voll online, selbst-segmentiert** (der Angreifer weiß nicht, wo die Ereignisse liegen): der Detektor findet die Ereignis-Episoden über die 52-Byte-Frames und klassifiziert jede. Hier zeigt sich die eine echte Live-Grenze — siehe unten.

## Der Befund, den erst der Live-Lauf sichtbar macht

Drei getrennte Teilprobleme, die die label-verankerte Auswertung in einem versteckt:

| Teilproblem | Status |
|---|---|
| **Detektion** — passiert überhaupt etwas? | robust: 52-Byte-Regel, keine Fehl-Detektion außer dem bekannten 2-h-Statustakt |
| **Klassifikation** — welcher Ereignistyp? | funktioniert bei korrektem Fenster: 0,80 am GEN label-verankert (8/10, kleines n!) bzw. 0,926 MacroF1 frame-verankert über alle 212 Ereignisse (Anker-Experiment) |
| **Segmentierung** — wie viele Ereignisse, wo genau? | die Live-Grenze: dichte Zustandswechsel verschmelzen |

Konkret: Im GEN-Lauf fand der einfache Segmentierer (neuer Anker bei >40 s Abstand) nur 6 statt 10 Anker, weil `window_open` und `window_close` bei kurzer Haltezeit (5–15 s) näher als 40 s beieinanderliegen und zu einer Episode verschmelzen. Zwischen den Trials (60–290 s Abstand) trennt er sauber.

**Das ist ein Ergebnis, kein Fehler**, und gehört so in die Arbeit: Ein passiver Angreifer erkennt zuverlässig, *dass* und *ungefähr wann* Sensoraktivität stattfindet, und klassifiziert den Typ mit hoher Genauigkeit — aber die exakte Zählung sehr dicht aufeinanderfolgender Zustandswechsel ist eine prinzipielle Grenze der reinen Metadatensicht. Für das Bedrohungsmodell (Aktivitäts-/Anwesenheitsprofil eines Hauses) ist das unerheblich; für eine exakte Ereignisbuchführung wäre es eine Einschränkung.

## Wenn du die Segmentierung verfeinern willst (optional)

Eine schärfere Regel wäre denkbar — z. B. jeden 52-Byte-Frame des Kontaktknotens als eigenen Zustandswechsel behandeln und Bewegungspaare (zwei Frames ~3,8 s) als eines zusammenfassen. Das würde die Zählung in dichten Sequenzen verbessern, ist aber ein eigenes kleines Teilprojekt. Für den PoC und die Kernaussage der Arbeit ist die jetzige Fassung ausreichend; die Grenze ehrlich zu benennen ist stärker als sie wegzukonstruieren.

## Für den echten Live-Betrieb am Sniffer

Nur `frames_lesen()` austauschen: statt der prepared-CSV den laufenden nRF-Sniffer-Strom lesen. Jedes Frame braucht nur `frame_time_epoch`, `frame_len`, `wpan_src16`, `wpan_frame_type`, `zbee_sec_counter` — alles Metadaten, kein Schlüssel. Das Fenster wird erst 35 s nach dem Anker vollständig; die Klassifikation eines Ereignisses liegt also systembedingt ~35 s hinter dem Ereignis.

**2-h-Statustakt (korrigiert 17.09., Audit P0-1):** Die ursprüngliche Filterung nahm die Taktphase relativ zum Aufnahmebeginn an und erkannte dadurch in echten Langzeitströmen **0 von 18** Heartbeats — im Dauerbetrieb wären das ~12 Fehldetektionen/Tag gewesen. Neu implementiert: die Phase wird **aus dem Strom selbst gelernt** (ein 52-B-Anker gilt als Statustakt, wenn ein früherer Anker ≈ n·7201,35 s zurückliegt). Validiert an den Langzeit-Baselines **[gemessen]**: B-LONG 11/12 gefiltert, B-LONG-A 5/6 — nur das jeweils *erste* Vorkommen ist prinzipiell nicht erkennbar. Ehrliche Formulierung für die Arbeit: der Angreifer braucht bis zu ~2 h Beobachtung, bevor der Statustakt gefiltert ist; danach eine statt zwölf Fehldetektionen.
