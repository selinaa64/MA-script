# End-to-End-Evaluation des Angreifers auf Ereignisebene

Stand 17.09.2026. Reproduzierbar über `models/e2e_angreifer_eval.py`
(`--segmentierung baseline40 | kandidaten`). Artefakte unter
`pipeline_output/evaluation/e2e_<variante>/` (`e2e_events.csv`,
`e2e_anchors.csv`, `e2e_summary.json`). IDS-Teil hier ausgeklammert.

## Warum dieses Experiment

Die fensterbasierten Metriken (A-ZB MacroF1 0,934) beantworten: *„Gegeben ein
korrekt gelegtes Fenster — welcher Ereignistyp?"* Das reale Angriffsszenario
fragt aber: *„Kann ein passiver Angreifer aus einem kontinuierlichen,
unbekannten Zigbee-Frame-Strom ohne jede Ground Truth automatisiert eine
verwertbare Ereignisliste erzeugen — mit welcher Genauigkeit und
Verzögerung?"* Genau das misst diese Evaluation, erstmals über **alle**
Event-Runs statt nur den GEN-Run.

## Methodik

- **LORO-sauber:** je Test-Run wird der Klassifikator ohne diesen Run
  trainiert (label-verankerte Fenster, kanonische A-ZB-Spalten, RF 400,
  Seed 0). GEN-Holdout überall ausgeschlossen.
- **Erkennungspfad = reiner Angreiferblick:** kontinuierliche prepared-CSV →
  Segmentierung → Heartbeat-Phasenfilter → Merkmalsfenster [Anker−5 s,
  Anker+35 s] → Vorhersage. Keine Labels, keine API-Daten, keine bekannten
  Ereigniszeitpunkte.
- **Bewertung erst nach der Emission**, greedy 1:1-Zuordnung Anker↔Ereignis
  (Kandidat, wenn Ereignis in [Anker−10 s, Anker+35 s]; die −10 s decken die
  gemessene Label-Streuung von bis zu +8,47 s „Label vor Frame" ab —
  Bewertungstoleranz, nicht Merkmalsfenster).
- **Urteile:** `match` (eigener Anker) · `verschmolzen` (in fremdem
  Ankerfenster, kein eigener Anker) · `verpasst` (in keinem Fenster) ·
  `duplikat` · `fehldetektion`.
- **Zwei Zielgrößen:** Zustandswechsel-Ebene (jedes gelabelte Ereignis) und
  Episoden-Ebene (ein Trial = eine Nutzeraktivität; Fensternutzung zählt als
  erkannt, wenn open **oder** close als Aktivität erscheint).

## Baseline: unveränderte 40-s-Segmentierung (`baseline40`)

31 Event-Runs, 8,8 h Beobachtung, 212 Ereignisse, 154 Trials.

| Metrik | Baseline 40 s |
|---|---|
| Event-Precision | 0,993 |
| Event-Recall | 0,675 |
| Event-F1 | 0,803 |
| verschmolzen / verpasst / Duplikate | 38 / 31 / 0 |
| Fehldetektionen | 1 (0,11/h) |
| Typ-Accuracy auf Matches | 0,965 (Typ-MacroF1 0,948) |
| Entscheidungsverzug (median) | 35,1 s [31,8; 43,5] |
| Episoden erkannt | 133/154 = 0,864 |
| Episoden mit korrektem Aktivitätstyp | 128/154 = 0,831 |

Je Klasse (match/verschmolzen/verpasst von n): motion 52/2/0 (54) ·
window_open 52/2/0 (54) · **window_close 10/34/10 (54)** ·
**shock 29/0/21 (50)**.

Match-Quote nach Abstand zum vorherigen Ereignis: **< 40 s → 0 %** ·
40–90 s → 26 % · **≥ 90 s → 100 %**.

**Fehleranalyse — zwei Mechanismen erklären alles:**

1. **Close-Verschmelzung:** Bei Hold < 40 s hängt der Close-52-B-Frame in der
   Anker-Kette des Open (kein eigener Anker); bei Hold = 40 s geht Close
   sogar ganz verloren — gekettet über die Rückstellung, aber außerhalb des
   +35-s-Fensters.
2. **Shock-Ketten:** Die 30-s-Rückstellung verlängert die Kette; Folge-Shocks
   mit Gap ≤ ~70 s bekommen nie einen eigenen Anker.

**Positivbefund:** Die einzige Fehldetektion in 8,8 h ist ein realer,
einzelner 52-B-Frame von `0x748c` (E-M-B/run03) ohne API-Entsprechung —
ein spontaner Statusbericht außerhalb des 2-h-Rasters, kein Pipelinefehler.
Precision 0,993 bei 0,11 Fehldetektionen/h; die Schwäche der Baseline liegt
ausschließlich im Recall dichter Ereignisfolgen.

## Verbesserte Segmentierung: kandidatenbasiert (`kandidaten`)

Entwurf ausschließlich aus den Entwicklungs-Runs (GEN unbenutzt); alle
Konstanten sind gemessene Firmware-Eigenschaften:

- **Jeder 52-B-Frame ist zunächst Ereigniskandidat.** Je Quellknoten wird er
  nur dann einem laufenden Kandidaten zugeschlagen, wenn:
  - **Begleitframe:** Δ ≤ 4,5 s zum Kandidatenstart — deckt induzierten
    Shock (1,25–3,25 s nach Kontaktwechsel) und Motion-Paar (3,78–3,89 s)
    ab; die Schwelle liegt in der Lücke zwischen 3,89 s (Paar-Maximum) und
    5 s (kleinster Hold der Entwicklungs-Runs).
  - **Rückstellung:** der Frame fällt in ein offenes Rückstellband
    [Onset+28 s, Onset+38,5 s]. Onset-Kandidaten sind Begleitframes
    (induzierter Shock) bzw. der Kandidatenstart, solange kein Begleitframe
    kam (alleinstehender Shock). Jedes Band wird **höchstens einmal**
    konsumiert — ein weiterer Frame im Band ist ein neuer Kandidat (rettet
    Close bei Hold 40, ohne echte Folge-Shocks zu verschlucken).
- Heartbeat-Phasenfilter und Klassifikationsfenster [−5 s, +35 s] unverändert;
  Segmentierung und Merkmalsfenster sind entkoppelt.

**Dokumentierte Restrisiken der Regel** (ohne Entschlüsselung prinzipiell):
ein echtes Ereignis desselben Knotens exakt 28–38,5 s nach einem
Shock-Onset kann als Rückstellung verschluckt werden; in den
Entwicklungs-Runs kommt dieser Fall nicht vor (Gaps ≥ 60 s bzw. Holds
{5,15,28,40,120}).

## Vergleich Baseline ↔ Kandidaten-Segmentierung

Identische Evaluation (gleiche Runs, gleiche LORO-Modelle, gleiche
Zuordnungsregeln); Quellen: `e2e_baseline40/e2e_summary.json` und
`e2e_kandidaten/e2e_summary.json`, beide 17.09.2026.

| Metrik | 40-s-Segmentierung | Kandidaten-Segmentierung |
|---|---|---|
| Event-Precision | 0,993 | 0,986 |
| Event-Recall | 0,675 | **0,995** |
| Event-F1 | 0,803 | **0,991** |
| verschmolzen / verpasst | 38 / 31 | **1 / 0** |
| Duplikate / Fehldetektionen | 0 / 1 (0,11/h) | 0 / 3 (0,34/h) |
| Typ-Accuracy auf Matches | 0,965 (141 Matches) | 0,929 (211 Matches) |
| Typ-MacroF1 | 0,948 | 0,928 |
| Entscheidungsverzug (median) | 35,1 s | 35,1 s |
| Match-Quote bei Abstand < 40 s | 0,00 | **0,97–1,00** |
| Episoden erkannt | 0,864 | **1,000** (154/154) |
| Episoden-Typ korrekt | 0,831 | **0,955** |

**Einordnung der Restfehler (alle einzeln geprüft):**

- Die 3 Fehldetektionen sind **keine Segmentierungsartefakte**: zwei sind
  reale, spontane einzelne 52-B-Frames von `0x748c` außerhalb des
  2-h-Rasters und ohne gelabeltes Ereignis (E-M-B/run03 nachweislich ohne
  API-Entsprechung; E-M-B/run04 gleiches Muster in einem Bewegungs-Run) —
  echtes Systemrauschen, das die Baseline nur deshalb nicht zeigte, weil
  ihre 40-s-Kette es in Ereignisfenstern versteckte. Die dritte
  (E-W-D/run01) ist eine nicht attributierbare Rückstellung im physisch
  ambigen Fall „Close bei Hold ≈ 29 s mit maskiertem Shock".
- Der eine verschmolzene Zustandswechsel (E-W-D/run01, Close 29,3 s nach
  Open) ist genau das dokumentierte Restrisiko des Rückstellbands — 1 von
  212 Ereignissen.
- Die Typ-Accuracy sinkt leicht (0,965 → 0,929), weil die 70 neu
  gewonnenen Matches die intrinsisch schwierigen Fälle sind (Close bei
  kurzem Hold, Folge-Shocks) — vorher wurden sie gar nicht erst gezählt.
  Netto: typkorrekt erkannte Zustandswechsel steigen von 136/212 (64 %) auf
  **196/212 (92 %)**.

**Ergebnisaussage:** Mit der kandidatenbasierten Segmentierung erzeugt der
passive Angreifer aus dem kontinuierlichen Strom ohne jede Ground Truth eine
Ereignisliste mit Event-Precision 0,986 / Recall 0,995, 100 %
Episoden-Erkennung, 0,34 Fehldetektionen pro Stunde und ~35 s
Entscheidungsverzug (fensterbedingt). Die verbleibende prinzipielle Grenze
der Metadatensicht ist auf einen einzigen, physikalisch begründbaren
Ambiguitätsfall eingegrenzt (Zustandswechsel im Rückstellband).

## Live-Befund 18.09.: Retransmission-Geist und K29-Dedup (freeze v2)

Ein erster Live-Lauf am Testbed (ohne Ground-Truth-Protokoll, zählt als
Entwicklungs-Beobachtung) fand nach zwei Minuten eine Fehlerklasse, die in
allen 45 Aufnahmen nie aufgetreten war: Eine **MAC-Retransmission der
Rückstellung** (identischer Sicherheitszähler 50303, 13 ms Abstand) traf das
bereits konsumierte Rückstellband und wurde zum Geister-Kandidaten
(fälschlich „window_open"). Per pcap-Analyse eindeutig belegt.

**Fix:** Die in der Pipeline dokumentierte K29-Regel (identischer
(Knoten, Sicherheitszähler) im ms-/Sekundenabstand = Wiederholung desselben
Frames) wird jetzt auch im Erkennungspfad angewendet — Dedup vor der
Segmentierung in `finde_anker_kandidaten` und im Live-Tracker (`RETRANS_S =
5 s`). Der Zähler steht unverschlüsselt im MAC-/Aux-Header, reine Metadaten.

**Wirkung:** Replay der Live-Session → Geist verschwunden, exakt 4 Kandidaten
für 4 reale Ereignisse. Die komplette E2E-Evaluation wurde identisch
wiederholt: **alle Kennzahlen unverändert** (P 0,986 / R 0,995 / F1 0,991,
gleiche 3 Fehldetektionen) — erwartungsgemäß, da der Fall in den Aufnahmen
nicht vorkommt. Abgesichert durch neuen Testfall (Retransmission der
Rückstellung) und den Strom↔Batch-Äquivalenztest.

Aus derselben Live-Session dokumentiert: Bei sehr dichten realen Folgen
(Fensteraktion, 34 s später Bewegung) kann die Typaussage des früheren
Ereignisses kippen, wenn die Frames des späteren in sein Fenster fallen
(Fensteraktion als „motion" gelesen) — Detektion und Zeitpunkt blieben
korrekt. Das ist die bekannte Dichte-Grenze, jetzt mit Live-Beleg.

## Holdout-Hygiene

Der GEN-Run wurde weder für die Baseline-Auswertung noch für den Entwurf der
Kandidaten-Segmentierung verwendet. Finaler End-to-End-Test nach dem
Einfrieren: eine **neue, bisher ungesehene Aufnahme**.
