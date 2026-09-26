# Aufbereitete Paketdaten (Stufe 2, Teil B)

Erzeugt mit `prepare/build_prepared_packets.py`, geprüft mit
`analysis_pipeline/prepare/helper_prepared_packets.py`.
Ausgabe: `pipeline_output/prepared/eth/…` und `…/zigbee/…`, 64 Dateien,
dazu `pipeline_output/prepared/prepare_manifest.csv`.

> **Alle Zahlen in dieser Datei stammen aus der Ausgabe des Helpers.**
> `python analysis_pipeline/prepare/helper_prepared_packets.py` schreibt nichts und
> muss mit „Alle Invarianten erfüllt" enden.

## 1. Was hier passiert — und was nicht

Dieselben Pakete wie in Stufe 1, nur sortiert, zeitlich indiziert und auf den
auswertbaren Bereich beschnitten. **Keine Merkmalsbildung, keine inhaltliche
Filterung.** Kein Paket wird wegen seines Inhalts entfernt; Auffälligkeiten
werden markiert, nicht gelöscht.

Damit ist Teil B die Umsetzung der Konsequenzen, die seit Stufe 0 aufgelaufen
sind:

| | |
|---|---|
| **K1** | nach Zeitstempel sortieren — in fünf ETH0-Aufnahmen ist die Dateireihenfolge nicht streng monoton |
| **K2** | Zeitstempel als ganzzahlige Nanosekunden, über `Decimal` umgerechnet |
| **K12** | auf das Gültigkeitsfenster beschneiden |
| **K29** | Retransmissions markieren, nicht löschen |

## 2. Neue Spalten

An die vorhandenen angehängt, damit die Herkunft erhalten bleibt.

| Spalte | Inhalt |
|---|---|
| `epoch_ns` | Zeitstempel als ganzzahlige Nanosekunden |
| `t_rel_s` | Sekunden seit `valid_from` des Runs |
| `iat_s` | Abstand zum vorherigen Paket derselben Datei |
| `pkt_index` | Position nach der Sortierung, 0-basiert |
| `is_retransmission` | nur Zigbee: NWK-Frame-Counter schon einmal dagewesen |

`frame_number` und `frame_time_epoch` bleiben unverändert erhalten. Wer die
Reihenfolge in der Originaldatei braucht, findet sie weiterhin; `pkt_index`
gibt die Reihenfolge nach der Sortierung.

`iat_s` wird **nach** dem Sortieren und **nach** dem Beschneiden berechnet.
Damit beschreibt er die tatsächlich ausgelieferte Paketfolge, und es kann
kein negativer Wert entstehen (P5).

## 3. Umfang

| | |
|---|---:|
| Dateien | 64 |
| Pakete eingelesen | 353 154 |
| Pakete geschrieben | 352 735 |
| am Fensterrand verworfen | **419 (0,119 %)** |

Der Beschnitt trifft jeden Run in geringem Umfang; das Maximum liegt bei
**1,93 % in B-B/run04**.

Bemerkenswert dabei: der verworfene **Paketanteil** übersteigt den verworfenen
**Zeitanteil** deutlich — in B-B/run04 gehen 1,93 % der Pakete auf 0,49 % der
Zeit verloren. Der Verkehr kommt in Schüben, und am Ende dieser Aufnahme liegt
ein solcher Schub. Ein Vergleich beider Anteile taugt deshalb nicht als
Prüfgröße; P13 ist bewusst nur eine Plausibilitätsgrenze (5 % je Run) gegen
Regressionen, keine logische Invariante.

## 4. Prüfungen

**Gegen die Quellen, nicht gegen das Manifest:**

- **P2** — die eingelesene Paketzahl je Datei stimmt mit `packet_count` aus
  `capture_meta.csv` überein, also mit capinfos und nicht mit Stufe 1.
- **P6** — `epoch_ns` entspricht in **jedem** Paket exakt dem Text in
  `frame_time_epoch`, nachgerechnet über `Decimal`. Das ist die Prüfung, die
  K2 absichert.
- **P3** — geschrieben + vor Fenster + nach Fenster = eingelesen, je Datei.

**Auf den erzeugten Dateien:**

- **P4** Zeitstempel in jeder Datei aufsteigend (K1)
- **P5** kein negativer Paketabstand
- **P7** jedes Paket im Gültigkeitsfenster (K12)
- **P8** `t_rel_s` entspricht `epoch_ns` minus `valid_from`
- **P9** `pkt_index` lückenlos ab 0

## 5. Eigenschaften, die die Aufbereitung überlebt haben

Zwei Kennzahlen aus der Stufe-1-QC müssen unverändert wiederauftauchen. Sie
sind der Beleg, dass die Aufbereitung nichts verändert hat, was sie nicht
verändern sollte.

**Größte Sendepause auf eth0: 9,98 s** (P11). Das ist derselbe Wert wie in
Stufe 1 und entspricht dem 10-Sekunden-Takt des Hintergrundverkehrs. Er ist
der empfindlichste Ausfalldetektor der Pipeline (K10) — wäre beim Sortieren
oder Beschneiden etwas schiefgegangen, stünde hier ein größerer Wert.

**Retransmissions je Knoten (P12):**

| Knoten | Anzahl |
|---|---:|
| `0x0000` (Koordinator) | 46 |
| `0x748c` (Fensterkontakt) | 7 |
| `0x7995` (Bewegungsmelder) | 2 |
| **Summe** | **55** |

Exakt die Zahlen aus der Stufe-1-QC — dort über die Frame-Counter-Lücken
ermittelt, hier unabhängig davon über wiederholte Zähler beim Schreiben der
Dateien.

## 6. Konsequenzen

### K34 — Ab hier liest alles aus `prepared/`, nicht mehr aus `extracted/`

Die Stufe-1-CSVs bleiben als Zwischenstand erhalten, sind aber unsortiert und
nicht beschnitten. Jede Auswertung ab Stufe 3 liest ausschließlich
`pipeline_output/prepared/`. Wo in einer Analyse noch `extracted/` steht, ist
das ein Fehler.

### K35 — `is_retransmission` vor jeder Zählung anwenden

Retransmissions stehen weiterhin in den Dateien. Jede Zählung von Ereignissen
oder Ankern filtert `is_retransmission != True`; jede Zeitdifferenz zwischen
zwei Frames desselben Knotens ebenfalls (vgl. K24, K29). Ohne diesen Filter
hätte E-S-B/run01 zwölf statt zehn Erschütterungsereignisse.

### K36 — `t_rel_s` als Zeitachse verwenden, nicht Epoch

Für Fensterbau und Darstellung ist `t_rel_s` die praktischere Achse: sie
beginnt in jedem Run bei 0 und ist direkt mit dem Gültigkeitsfenster
verankert. Für exakte Differenzen bleibt `epoch_ns` maßgeblich, weil dort
keine Rundung stattfindet.

### Keine Konsequenz

- Es geht kein Paket unbeabsichtigt verloren; die Bilanz je Datei geht auf.
- Der Beschnitt muss nicht verkleinert werden. 0,119 % des Datensatzes liegen
  außerhalb des gemeinsamen Zeitbereichs beider Kanäle und sind dort
  strukturell nicht auswertbar.
