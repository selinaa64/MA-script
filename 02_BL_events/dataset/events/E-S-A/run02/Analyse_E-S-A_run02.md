# Analyse E-S-A run02

Erschütterungslauf, Config A (App zu, kein API-Client), zweiter Ablationsrun. Aufnahme 16.09.2026, 09:06–09:16 UTC.

## Ergebnis

Sauberer, vollständiger Lauf. Alle fünf Erschütterungsereignisse mit korrekter Rückstellung erfasst, Zigbee einwandfrei. **Wichtig im Kontext:** Dieser Run läuft ohne den Abbruch, den E-M-C run02 um 08:19 hatte — der SHC hat sich nach dem dortigen Ausfall wieder normalisiert und pollt/meldet wie gewohnt. Eine kleine, bekannte Auffälligkeit bleibt auf eth0 (erhöhte Cloud-Retransmissions), die die Erkennung nicht berührt.

## Aufnahme

| | Zigbee | eth0 |
|---|---|---|
| Frames/Pakete | 602 | 448 |
| erstes Paket | 09:06:40 | 09:06:35 |
| letztes Paket | 09:16:43 | 09:16:40 |
| Dauer | 603,4 s | 605,3 s |
| `capture_end`-Label | 09:16:49 | |

Letztes Paket nur ~6 s vor dem `capture_end`-Label — **normaler Nachlauf, kein vorzeitiges Ende** (anders als bei E-M-C run02). Der Aufbau lief über die volle Dauer sauber durch.

## Zigbee

- **Pollrate `0x748c` Basis = 7,5 s.** Der ausgewiesene Median (0,51 s) ist durch die Fast-Poll-Bursts während der Erschütterungen verzerrt, kein Auffälligkeit — der Basistakt und die längste Stille bestätigen es.
- **Längste Funkstille 7,75 s** — im Normalband (7,49–7,77 s).
- **Fünf Erschütterungsereignisse**, alle von `0x748c` (Kontakt-/Erschütterungsknoten), jeweils als Paar **Auslösung + Rückstellung**.
- **10 Ereignisframes mit lückenlos monotonem Sicherheitszähler** (49950 → 49959), keine Retransmission, kein Zusatzframe.

### Rückstellung: exakt die 30-s-Haltezeit

Die Abstände Auslösung → Rückstellung je Trial:

| Trial | Rückstellungsabstand |
|---|---|
| 1 | 30,007 s |
| 2 | 30,001 s |
| 3 | 30,014 s |
| 4 | 30,010 s |
| 5 | 30,014 s |

Alle fünf exakt auf der bekannten Haltezeit von 30,0 s — diesmal ohne die Ausreißer (32–33 s), die frühere E-S-Runs vereinzelt hatten. Sehr saubere Rückstellung.

### Induzierte Erschütterung nach Label

Label → erstes Ereignisframe: +3,63 / +2,44 / +2,63 / +2,36 / +2,26 s. Trial 1 liegt mit 3,6 s knapp über dem bekannten Band (1,25–3,25 s), die übrigen vier innerhalb. Das ist die manuelle Auslöseverzögerung, unkritisch.

## Ethernet

- **Port 8444: 0 Pakete** — korrekt, kein API-Client.
- **RST: 0** — passt zu Config A.
- **Längste Stille 9,98 s** — im bekannten eth0-Band.

### Bekannte Auffälligkeit: 18 TCP-Retransmissions (4,0 %)

Wie schon bei E-M-A run02 (2,8 %) liegt die Retransmission-Rate deutlich über den August-Config-A-Runs (0–0,2 %). Beide September-Runs zeigen das, also ist es kein Einzelfall, sondern die aktuell etwas instabilere Cloud-/WAN-Anbindung des Controllers. Das betrifft ausschließlich die Controller-Cloud-Strecke, nicht den Sensorverkehr:

- Zigbee ist völlig sauber (kein Frameverlust, alle Ereignisse da).
- In Config A trägt eth0 ohnehin kein Ereignissignal.

Kein Grund zur Wiederholung, aber der Vermerk bleibt: eth0-Volumen-/IAT-Merkmale schwanken in den September-Runs stärker durch WAN-Rauschen. Für den eth0-Angreifer in Config A ist das ohnehin ohne Belang, für den Betreiber ein Hinweis, dass eine eth0-Anomalie auch von der Internetleitung kommen kann.

## Hold- und Gap-Zeiten

Geplant `60 · 80 · 70 · 100` (= E-S-B run02). Gemessen (Label zu Label): `62,8 · 82,9 · 72,9 · 102,4 s`. Abweichungen 2–3 s durch manuelle Auslösung. Kein Nachbarereignis fällt in ein 40-s-Fenster.

## Capture-QC

```
E-S-A,2,448,602,10,0,NA,NA,OK
```

Fünf Ereignisse × 2 Frames = 10, exakt. Status OK, stimmig.

## Schlussfolgerung

Voll verwendbar und einer der saubersten E-S-Runs bisher — fünf Erschütterungspaare in Config A, Rückstellung präzise auf 30,0 s, Zähler lückenlos, kein Abbruch. Ideal für `A-ZB-strikt`, `A-ETH` und `A-BOTH`.

Zwei Kontextpunkte, beide unkritisch: die erhöhten eth0-Retransmissions (WAN, kein Sensorbezug) und die Bestätigung, dass der SHC nach dem 08:19-Ausfall wieder stabil läuft. Bei gleichbleibender Pollrate (7,5 s über alle Runs, auch über die Firmware-Grenze 10.35 hinweg) gibt es keinen Hinweis, dass sich am Systemverhalten etwas geändert hat.
