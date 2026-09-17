# Zwei Validierungsexperimente für den Angreifer-Klassifikator

Stand 16.09.2026. Beide belegen mit **vorhandenen Daten**, was vorher Annahmen waren. Reproduzierbar über `models/invarianz_experiment.py` und `models/anker_validierung.py`.

> **Zahlen-Update 17.09.2026 (Audit-Refactoring):** Beide Skripte rechnen jetzt
> mit der kanonischen Merkmalsimplementierung (`features/zigbee_merkmale.py`)
> und schreiben Artefakte nach `pipeline_output/evaluation/`. Aktuelle Werte:
> Invarianz Klassifikation **0,937** (statt 0,942), Detektion **0,995 ± 0,002**;
> Anker Label **0,934** vs. Frame **0,926**, Δ **0,009** (statt 0,929/0,923).
> Die Abweichungen entstanden durch die frühere eigenständige Skriptkopie
> (andere Spaltenreihenfolge bei gleichem Seed); qualitativ ändert sich nichts.
> **Für die Thesis gelten die Artefakt-Werte.** Die Zahlen im Text unten sind
> der alte Stand.

## 1. Invarianzexperiment — Übertragbarkeit über Konfigurationen

**Frage:** Hängt das Zigbee-Modell von der Konfiguration ab (App offen/zu, Client an/aus)? Wenn nicht, ist ein auf einem Setup trainiertes Modell auf einem anderen anwendbar — der beste verfügbare Beleg für Übertragbarkeit, solange nur ein Testbed vorliegt.

**Vorgehen:** hart getrennt statt Leave-one-run-out. Training **nur** auf Config B + D (132 Ereignisfenster), Test **nur** auf Config A + C (80 Ereignisfenster). Kein einziges A/C-Fenster im Training.

**Ergebnis:**

| | MacroF1 |
|---|---|
| Klassifikation (train B/D → test A/C) | **0,942 ± 0,006** |
| Detektion (train B/D → test A/C) | **0,993** |
| Vergleich: Leave-one-run-out über alle Configs | 0,934 |

Konfusion (Zeilen = wahr):

```
               motion  shock  window_close  window_open
motion            20      0        0             0
shock              0     18        1             1
window_close       0      3       17             0
window_open        0      0        0            20
```

**Aussage:** Das ist ein **strengerer** Test als Leave-one-run-out — Training und Test sind vollständig disjunkte Konfigurationen —, und die Leistung fällt nicht ab (0,942 gegen 0,934). Damit ist die Config-Invarianz belegt, auf der `A-ZB` steht: das Modell nutzt Merkmale, die vom App-/Client-Zustand unabhängig sind. Für die Arbeit ist das der Beleg, dass die 182→212 Trainingsbeispiele aus allen Configs legitim sind und dass ein Angreifermodell nicht auf den Zustand des Opfers angewiesen ist.

## 2. Anker-Validierung — funktioniert der Angriff ohne Label?

**Frage:** Im Training werden die Fenster am manuellen Label verankert. Der reale Angreifer hat kein Label — er kann sich nur am beobachtbaren 52-Byte-Ereignisframe orientieren. Ändert das die Leistung?

**Vorgehen:** dieselben 212 Ereignisse, Fenster einmal am Label `[Label−5 s, Label+35 s]`, einmal am ersten 52-Byte-Frame in der Nähe `[Frame−5 s, Frame+35 s]`. Gleiche Merkmale, gleiche Leave-one-run-out-Bewertung.

**Ergebnis:**

| Anker | MacroF1 |
|---|---|
| manuelles Label (Training) | 0,929 ± 0,004 |
| 52-Byte-Ereignisframe (realer Angriff) | **0,923 ± 0,002** |
| Differenz | **0,006** — im Rauschen |

- **Für alle 212 Ereignisse wurde ein 52-Byte-Frame als Anker gefunden — null Fallback.** Der Angreifer kann sich also immer verankern.
- Versatz Label → Frame: Median +0,07 s, Spanne [−1,79, +8,47] s.

**Aussage:** Der Klassifikator braucht das Label nicht. Am einzigen Signal, das der passive Angreifer tatsächlich sieht — der Rahmenlänge —, erreicht er praktisch dieselbe Genauigkeit. Damit ist die Lücke zwischen dem gelabelten Trainingsaufbau und dem realen, label-losen Angriff geschlossen.

## Was das für die Bewertung der Arbeit bedeutet

Diese beiden Experimente adressieren die zwei Haupteinwände, die ein Prüfer gegen den Angreiferteil vorbringen würde:

1. „Ihr trainiert und testet unter denselben Bedingungen." → Nein: train B/D, test A/C, kein Leistungsabfall.
2. „Euer Angreifer nutzt das Label, das er in echt nicht hat." → Nein: am 52-Byte-Frame verankert, gleiche Zahl.

Beide sind mit vorhandenen Daten gemessen, kein zusätzlicher Aufnahmeaufwand. Die verbleibende, ehrlich zu benennende Grenze bleibt die **Gerät-zu-Gerät-Übertragung** (nur ein physisches Testbed) — die ist mit diesen Daten nicht beweisbar, nur durch die Invarianz und die testbedunabhängige Merkmalswahl gestützt.
