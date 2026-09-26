# Run-Index und Gültigkeitsfenster (Stufe 2, Teil A)

Erzeugt mit `prepare/build_run_index.py`, ausgewertet mit
`analysis_pipeline/prepare/helper_run_index.py`.
Grundlage: die 64 Paket-CSVs aus `pipeline_output/extracted/`.
Ergebnis: `pipeline_output/prepared/run_index.csv`, eine Zeile je Run.

> Diese Datei ist die **einzige** Stelle, an der das Gültigkeitsfenster und
> die Verlustzahlen ausführlich stehen. Die Notizen zu Stufe 1
> (`extract_metadata/`, `extract_fields/`) verweisen nur hierher.

## 1. Was das Gültigkeitsfenster ist

ETH0 und Zigbee wurden von zwei unabhängigen Prozessen mitgeschnitten und
starten bzw. enden nicht gleichzeitig. Nur der überlappende Bereich ist für
Auswertungen verwendbar:

    valid_from = max(erster ETH0-Zeitstempel, erster Zigbee-Zeitstempel)
    valid_to   = min(letzter ETH0-Zeitstempel, letzter Zigbee-Zeitstempel)

Alle Zeitwerte werden als ganzzahlige Nanosekunden geführt; die
UTC-Spalten dienen nur der Lesbarkeit.

**Versatz ist nicht Verlust.** Beide Größen werden getrennt geführt:
`start_offset_s` / `end_offset_s` sind vorzeichenbehaftet und beschreiben,
welcher Sniffer früher lief; `loss_start_s` / `loss_end_s` sind
`max(0, …)` davon und beschreiben die tatsächlich verlorene gemeinsame
Dauer. Beginnt der Zigbee-Mitschnitt früher als der ETH0-Mitschnitt, ist
der Versatz negativ, der Verlust aber null.

## 2. Ergebnis

| Größe | Wert |
|---|---|
| Runs | 32, alle auswertbar |
| Verlust an gemeinsamer Dauer | 0,00 s bis 7,51 s (Median 2,93 s) |
| größter absoluter Verlust | 7,51 s (E-M-B/run01) |
| größter relativer Verlust | 1,33 % (E-S-A/run01) |
| Runs ganz ohne Verlust | 4 (B-A/run02, B-C/run01, E-S-B/run01, E-S-D/run01) |
| Zigbee beginnt später | 21 von 32 |
| Zigbee endet früher | 20 von 32 |
| Versatz Startzeitpunkt | −5,01 s bis +5,94 s |
| Versatz Endzeitpunkt | −4,54 s bis +11,85 s |

Der relative Verlust ist bei den kurzen Runs am größten: E-S-A/run01 verliert
6,52 s von 489 s (1,33 %), während B-LONG nur 1,86 s von 86 400 s verliert
(0,002 %). Die absolute Größenordnung des Versatzes ist über alle Runs
gleich — sie hängt am Start- und Stoppverhalten der Sniffer, nicht an der
Runlänge.

## 3. Konsistenzprüfung

Es muss gelten:

    loss_start_s + loss_end_s == eth_duration_s - valid_duration_s

Erfüllt in 32 von 32 Runs (Toleranz 1e-5 wegen der auf sechs Nachkommastellen
gerundeten CSV-Spalten).

*Hinweis:* Diese Prüfung hat einen Benennungsfehler in einer früheren Fassung
des Skripts aufgedeckt. Dort war statt des Verlusts der **Betrag** des
Versatzes gespeichert — bei B-A/run01 also 2,75 s am Anfang, obwohl dort
nichts verloren geht, weil der Zigbee-Mitschnitt 2,75 s früher begann.

## 4. Konsequenzen für die weiteren Schritte

### K12 — Gültigkeitsfenster ist die Grundgesamtheit, nicht die Runlänge

Ereignisfenster und Fenster der Nullverteilung werden auf
`[valid_from_ns, valid_to_ns]` beschnitten. Ohne diese Beschneidung
entstünden Fenster ohne Zigbee-Abdeckung, in denen die zigbee-basierten
Merkmale strukturell leer sind — das Modell würde „kein Zigbee-Frame" als
Signal lernen, obwohl es ein Aufnahmeartefakt ist.

Betroffen sind 0,00–7,51 s je Run, bei B-LONG 1,86 s von 86 400 s.

### K13 — Fensterbreite gegen den Rand prüfen

Ein Merkmalsfenster reicht über den Ankerzeitpunkt hinaus (bisher bis +60 s
Post-Roll). Ein Anker kurz vor `valid_to_ns` liefert damit ein
unvollständiges Fenster. Beim Fensterbau ist zu prüfen, ob das **gesamte**
Fenster im Gültigkeitsbereich liegt, nicht nur der Anker; andernfalls wird
der Kandidat als nicht auswertbar markiert statt als Fehlklassifikation
gezählt.

Geprüft in Teil A2: der kleinste Abstand eines Ereignisses zum Fensterende
beträgt 160,8 s (siehe `notes_ground_truth.md`). Die Prüfung greift also
derzeit nicht, bleibt aber im Fensterbau.

### K14 — Relativen Verlust bei kurzen Runs im Blick behalten

Bei den kurzen S-Runs (480–608 s) liegt der Verlust bei bis zu 1,33 %. Das
ist für die aktuellen Aufnahmen unkritisch, wäre aber bei noch kürzeren
Runs relevant. Für neue Aufnahmen gilt K5: den Zigbee-Sniffer vor dem
ETH0-Sniffer starten und nach ihm beenden, damit der Funkkanal den
Netzwerkkanal vollständig überdeckt.

### Keine Konsequenz

- Es muss kein Run verworfen oder wiederholt werden.
- Alle 141 gelabelten Ereignisse liegen innerhalb des Gültigkeitsfensters
  und mehr als 15 s von jedem Rand entfernt. Die Beschneidung korrigiert
  derzeit nichts, sie belegt, dass nichts zu korrigieren ist.

## 5. Offen

Der Run-Index enthält bisher keine Ground-Truth-Angaben. In Teil A2 kommen
dazu: Zahl der gelabelten Ereignisse je Run, Vorhandensein einer
`longpoll_events*.jsonl`, und die Prüfung der Ereigniszeitpunkte gegen das
Gültigkeitsfenster — damit diese Kontrolle dauerhaft in der Pipeline steht
statt einmalig in einem Helper.
