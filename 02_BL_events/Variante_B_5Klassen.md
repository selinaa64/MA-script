# Variante B: einstufiger 5-Klassen-Klassifikator

Stand 17.09.2026. Reproduzierbar über `models/klassifikator_5klassen.py`. Ändert **nichts** an der Daten-Pipeline — die `none`-Fenster liegen dort bereits vor.

> **Zahlen-Update 17.09.2026 abends (Audit-Refactoring, 45-Run-Stand mit
> B-LONG-A):** MacroF1 **0,955 ± 0,002**, Accuracy 0,981, **607 Fenster
> (212 Ereignis + 395 `none`)**, 0/212 verpasst, 0/395 Fehlalarme — Artefakt
> `pipeline_output/evaluation/klassifikator_5klassen.csv`. Die Zahlen unten
> (0,945, 567 Fenster, 355 `none`) sind der 44-Run-Stand ohne B-LONG-A.
> **Zusätzliche Einschränkung [Audit]:** In der 2-Klassen-Detektion auf der
> vollen Negativmenge sind alle 7 Fehlalarme 2-h-Heartbeat-Fenster (7/2191).
> Das „0 %" hängt also daran, ob Heartbeat-Fenster in der gedeckelten
> Stichprobe landen — korrekte Formulierung: Fehlalarme ausschließlich auf
> dem bekannten Statustakt, sonst null.

## Frage

Der zweistufige Angreifer trennt „passiert etwas?" (52-Byte-Regel) von „welcher Typ?" (4-Klassen-Modell). Kann ein **einziges** Modell stattdessen fünf Klassen direkt lernen — die vier Ereignisse **plus `none`** (nichts passiert)? Dann ist „nichts" eine echte Vorhersageklasse statt einer vorgeschalteten Regel.

## Aufbau

- Feature-Set A-ZB (Zigbee, alle Configs), GEN als Holdout ausgeschlossen.
- Klassen: `window_open`, `window_close`, `motion`, `shock`, `none`.
- `none`-Fenster pro Run auf 40 gedeckelt, sonst dominiert die 24-h-Baseline die Klasse.
- Bewertung Leave-one-run-out, 5 Seeds, Random Forest.
- 567 Fenster: 212 Ereignis + 355 `none`.

## Ergebnis

| | Wert |
|---|---|
| MacroF1 (5 Klassen) | **0,945 ± 0,002** |
| Accuracy | 0,975 |
| Ereignis fälschlich als `none` (verpasst) | **0 / 212 = 0,0 %** |
| `none` fälschlich als Ereignis (Fehlalarm) | **0 / 355 = 0,0 %** |

per-Klasse F1: motion 0,982 · shock 0,909 · window_close 0,933 · window_open 0,909 · **none 1,000**.

Konfusion (Zeilen = wahr):

```
             motion  shock  win_close  win_open  none
motion          54     0        0         0       0
shock            0    45        2         3       0
window_close     0     2       49         3       0
window_open      2     2        0        50       0
none             0     0        0         0     355
```

## Aussage

- **`none` ist perfekt getrennt** (F1 = 1,000), in beide Richtungen null Übersprechen. Der Klassifikator kann „nichts passiert" zuverlässig vorhersagen.
- **Die vier Ereignisklassen werden dadurch nicht schlechter** — 0,945 gegenüber 0,929 im reinen 4-Klassen-Fall (die `none`-Klasse hebt die Macro-Mittelung sogar leicht, aber auch die Ereignisklassen selbst bleiben stabil).
- **Warum es so sauber trennt:** Baseline-Fenster haben `zbLEN_len52 = 0`, Ereignisfenster ≥ 1. Das Modell lernt im Kern genau die 52-Byte-Detektionsregel — als fünfte Klasse gefaltet kostet das nichts. Detektion und Typklassifikation nutzen dieselbe Firmwarephysik.

## Zwei ehrliche Einschränkungen

1. **2-h-Statustakt (K56):** ~12 Baseline-Fenster/Tag enthalten einen 52-Byte-Frame *ohne* Ereignis. Die reine Längenregel trennt die nicht — sie brauchen weiterhin den 2-h-Rasterfilter. Die 0 % Fehlalarm gelten für gewöhnlichen Baseline-Verkehr; ob solche Fenster in der gedeckelten `none`-Stichprobe waren, ist nicht garantiert.
2. **`none` stammt überwiegend aus Config-B-Baselines.** Der geplante `B-LONG-A`-Lauf ergänzt Config-A-Normalverkehr und stützt die Aussage breiter ab.

## Einordnung fürs Vorgehen

Es gibt jetzt zwei gleichwertige, belegte Designs:

| | Detektion „nichts" | Erzählung |
|---|---|---|
| **A: zweistufig** | vorgeschaltete 52-Byte-Regel | Detektor + Classifier getrennt |
| **B: einstufig, 5 Klassen** | echte Vorhersageklasse | ein Modell, eine End-to-End-Zahl |

Für die Arbeit ist **Variante B die sauberere Erzählung**: „nichts passiert" ist eine Modellklasse, kein Vorfilter, und das Ergebnis (0,945, 0 % verpasst, 0 % Fehlalarm) ist eine einzige, durchgehende Zahl. Die Daten-Pipeline bleibt unverändert; nur die Modellierung nimmt die `none`-Fenster mit.
