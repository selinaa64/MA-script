# Analyse E-W-A run02

Fensterlauf, Config A (App zu, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 12:30–12:48 UTC.

## Ergebnis

Sauberer, vollständiger Lauf. Alle fünf Fensterzyklen (öffnen + schließen) vollständig erfasst, Zigbee ohne Frameverlust, kein Abbruch. Nichts Unerwartetes. **Mit diesem Run sind alle sechs zweiten A/C-Runs abgeschlossen.**

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 1169 | 816 |
| erstes Paket | 12:30:41 | 12:30:46 |
| letztes Paket | 12:48:49 | 12:48:46 |
| Dauer | ~1087 s | ~1080 s |
| `capture_end`-Label | 12:48:52 | |

Letztes Paket ~3 s vor `capture_end` — normaler Nachlauf, kein vorzeitiges Ende. Beide Kanäle laufen bündig durch.

## Zigbee

- **Längste Funkstille 7,74 s** — im Normalband (7,49–7,77 s).
- **Fünf Fensterzyklen**, je öffnen + schließen, alle von `0x748c` (auf diesem Knoten sitzen ShutterContact **und** VibrationSensor).
- **24 Ereignisframes (52 B).** Mehr als bei Erschütterung/Bewegung (je 10), weil jede Fensterbewegung zusätzlich den Erschütterungssensor auf demselben Knoten anstößt — sichtbar an den wiederkehrenden **+30,0-s-Abständen** in der Framestruktur (die 30-s-Haltezeit der Erschütterung). Das ist das bekannte, dokumentierte Verhalten des Doppelknotens, kein Fehler.

### Kein Frameverlust — trotz scheinbarer Lücke

Im reinen 52-Byte-Teil springt der Sicherheitszähler einmal um 3 (50005 → 50008). Das ist **keine** Lücke: der Zähler zählt **alle** gesicherten Frames von `0x748c`, und dazwischen lagen zwei Nicht-52-Byte-Frames. Über die vollen 26 gesicherten Frames geprüft:

- Zähler 49987 → 50012, **streng monoton**
- **keine Lücke**, **kein Rückwärtssprung**

Also sauber. (Der Loss-Check ist bei Fensterläufen wichtiger als bei Erschütterung, weil hier mehr Frames interleaven.)

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **RST: 0** — passt zu Config A.
- **Retransmissions: 6 (0,7 %)** — niedrig, deutlich unter E-M-A/E-S-A run02 (2,8–4,0 %). Die WAN-Anbindung war mittags ruhiger.
- **Längste Stille 9,98 s** — im bekannten eth0-Band.

## Hold- und Gap-Zeiten

Holds gemessen: `29,0 · 41,5 · 121,9 · 6,5 · 16,6 s` — passt zum Plan `28 · 40 · 120 · 5 · 15` (= E-W-B run03). Gaps geplant `140 · 95 · 150 · 115`, gemessen `142,0 · 96,7 · 152,1 · 116,8 s`. Anchor-Deltas aller Trials unter 0,3 s (sehr präzise Labels). Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

```
E-W-A,2,816,1169,24,0,OK,NA,OK
```

Alle fünf `window_trial_qc` auf OK, `coverage_status` OK. Stimmig.

## Schlussfolgerung

Voll verwendbar — fünf saubere Fensterzyklen in Config A, kein Frameverlust, kein Abbruch, präzise Labels. Für `A-ZB-strikt`, `A-ETH` und `A-BOTH` einsetzbar.

**Damit ist die A/C-Serie komplett:** E-W-A 2, E-W-C 2, E-M-A 2, E-M-C 2, E-S-A 2, E-S-C 2 — für alle drei Ereignistypen je ein zweiter A- und C-Run. Die Datenbasis der Angreifer-Sets `A-ETH` und `A-BOTH` ist damit von 40 auf 80 Ereignisfenster verdoppelt.

Zwei Runs der Serie hatten Randnotizen: E-M-C run02 endete mit dem SHC-Ausfall um 08:19 (Ereignisse aber vollständig), und die drei Config-A-Vormittagsruns zeigten erhöhte eth0-Retransmissions. Dieser letzte Run ist in beiden Punkten unauffällig — SHC stabil, WAN ruhig. Pollrate weiter 7,5 s.

**Nächster Schritt:** Pipeline über die sechs neuen Runs nachziehen (`capture_meta.csv` löschen, die Extraktions- und prepared-Skripte, dann `build_windows` → `build_features` → `make_feature_set` → `train_eval`), um zu sehen, wie stark die verdoppelte A/C-Basis `A-ETH` und `A-BOTH` hebt.
