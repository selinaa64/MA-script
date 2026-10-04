# Problem B live auf dem Raspberry Pi: Anleitung

Stand 02.10.2026. Alles hier ist **vorbereitet und am Entwicklungsrechner
geprüft, an der Hardware noch nicht gelaufen**. Erkennung, Merkmale und
Regeln sind eingefroren (`docs/problem_b_freeze.md`); Live-Läufe ändern
daran nichts.

Geprüft ohne Hardware: Replay-Test (0 Abweichungen), Parameterdatei gegen
Pickle (0 Abweichungen), echtes tshark 4.6.6 auf drei Aufnahmen ohne
Netzwerkschlüssel (33 Entscheidungen, 0 Abweichungen), Echtzeit-Wiedergabe
eines Ausschnitts mit der Uhr des Live-Betriebs. **Nicht geprüft:** die
Kette Sniffer → FIFO → tshark auf dem Pi, die tshark- und pandas-Version des
Pi, der tatsächliche Verzug der Frames.

Fehlerklassen in allen Meldungen: **[A]** Hardware/Sniffer, **[B]**
tshark/Feldformat, **[C]** Parser, **[D]** Streaming/Puffer, **[E]**
Modell/Pipeline/Umgebung.

---

## Teil 1: Einrichtung und Smoke-Test

### 1. Verzeichnis

Der Ordner, in dem `capture_event_final.sh` liegt. Den Pfad anpassen, falls
das Repo auf dem Pi woanders liegt:

```bash
cd ~/MA-script/02_BL_events
```

### 2. Dateien holen und prüfen

```bash
git pull
```

```bash
ls -l problem_b/live_start.sh problem_b/live_pi.py problem_b/live_tracker.py problem_b/live_modell.py problem_b/regeln.py problem_b/live_gt.py problem_b/live_auswertung.py features/build_features.py features/build_windows.py NEW_analysis_captures/analyse_kern.py utils/configs.py sniffer_file/nrf802154_sniffer.py pipeline_output/problem_b/live_modell/lr_kern_abstand_parameter.json pipeline_output/problem_b/live_modell/selbsttest_erwartung.csv
```

Alle 14 Dateien müssen aufgelistet werden. Meldet `ls` eine als fehlend:
der Pull ist unvollständig (oder der Commit auf dem Entwicklungsrechner
fehlt noch).

### 3. Abhängigkeiten

Gebraucht: Python ≥ 3.9, numpy, pandas, matplotlib (wird von
`analyse_kern.py` beim Laden importiert), pyserial (Sniffer), tshark.
**Nicht** gebraucht: scikit-learn, joblib, der Zigbee-Netzwerkschlüssel, ein
Wireshark-Profil.

```bash
sudo apt update
```

```bash
sudo apt install -y python3-numpy python3-pandas python3-matplotlib python3-serial tshark
```

Fragt die Installation, ob Nicht-Superuser Pakete mitschneiden dürfen: „Ja“.
Danach einmalig:

```bash
sudo usermod -aG wireshark $USER
```

und **neu anmelden** (SSH-Sitzung beenden und neu öffnen), sonst gilt die
Gruppe nicht.

Versionen notieren (kommen auch ins Log):

```bash
python3 -c "import sys, numpy, pandas; print(sys.version.split()[0], numpy.__version__, pandas.__version__)"
```

### 4. tshark prüfen

```bash
tshark -v | head -1
```

```bash
tshark -G fields | awk -F'\t' '$1=="F"{print $3}' | grep -Fx -e frame.time_epoch -e frame.len -e wpan.frame_type -e wpan.cmd -e wpan.seq_no -e wpan.pending -e wpan.src16 -e wpan.dst16 -e zbee.sec.counter | wc -l
```

Erwartet: `9`. Weniger heißt: diese tshark-Version kennt eines der Felder
nicht → [B], Versionszeile zurückschicken.

Der Sniffer ist kein tshark-Interface; er schreibt in einen FIFO, den tshark
liest. `tshark -D` muss ihn deshalb nicht zeigen. Geprüft wird nur das
Gerät:

```bash
ls -l /dev/ttyACM0
```

### 5. Selbsttest ohne Hardware (Pflicht)

Erst die Umgebung (Python, numpy, pandas, Modell):

```bash
python3 problem_b/live_pi.py --selbsttest
```

Dann dasselbe mit dem tshark des Pi – das ist der Test der neun Felder: die
Zeilen kommen vom installierten tshark, das drei Aufnahmen des
Entwicklungssatzes liest:

```bash
python3 problem_b/live_pi.py --selbsttest --mit-tshark
```

Erwartete Ausgabe, beide Male:

```
   E-W-B/run02: 17 Entscheidungen (erwartet 17), 0 Abweichungen
   E-S-D/run02: 10 Entscheidungen (erwartet 10), 0 Abweichungen
   E-M-B/run03: 6 Entscheidungen (erwartet 6), 0 Abweichungen
SELBSTTEST OK: ...
```

Jede andere Ausgabe: **nicht live starten**, Ausgabe zurückschicken.

- `[E] Umgebung: No module named ...` → Paket aus Schritt 3 fehlt.
- `[E] SELBSTTEST FEHLGESCHLAGEN` beim ersten Befehl → numpy/pandas des Pi
  rechnen anders; Ausweg unten („Wenn der Selbsttest scheitert“).
- `[B] ...` beim zweiten Befehl → tshark-Version oder Feldformat.

So sieht eine Zeile aus, die der Parser erwartet (zum Ansehen, ohne
Adressen):

```bash
tshark -r dataset/events/E-M-B/run03/E-M-B_run03_ZIGBEE.pcap -n -T fields -E separator=, -E quote=d -E occurrence=a -E "aggregator=|" -e frame.time_epoch -e frame.len -e wpan.frame_type -e wpan.cmd -e wpan.seq_no -e wpan.pending -e zbee.sec.counter | head -5
```

Am Entwicklungsrechner (tshark 4.6.6) z. B.
`"1787900683.609831000","49","0x0001",,"93","False","1873938"`.

### 6. bis 8. Smoke-Test (60 s)

Sniffer, FIFO, tshark und Tracker startet **ein** Befehl. Schnittstelle
`/dev/ttyACM0` und Kanal 11 wie in `capture_event_final.sh`; der
Sniffer-Aufruf ist derselbe wie dort. Währenddessen darf keine andere
Aufnahme laufen (das Gerät ist sonst belegt).

```bash
bash problem_b/live_start.sh 60 smoke
```

Während der 60 s **einmal das Fenster öffnen** (nach etwa 15 s) – dann zeigt
der Test auch einen Kandidaten und eine Entscheidung. Ohne Ereignis ist der
Test trotzdem gültig (Frames, Zähler, Verzug).

Andere Schnittstelle oder anderer Kanal, falls nötig:

```bash
NRF_EXTCAP=/dev/ttyACM1 NRF_CHANNEL=11 bash problem_b/live_start.sh 60 smoke
```

### 9. Erwartete Terminalausgabe

```
== Vorpruefung ==
   Sniffer /dev/ttyACM0, Kanal 11; TShark (Wireshark) ...
Selbsttest (ohne Hardware, Zeilen von tshark) ...
SELBSTTEST OK: ...
== Start: 60 s (0 = bis Strg+C), Logs in .../live_logs/20261002_..._smoke ==
Live-Tracker Problem B (A1)   Log: ...
Modell sha256(joblib) 71251366863a2e6e...   {...}
Uhr: Systemzeit, Reserve 2.0 s
Warte auf Frames ...
[status]   10.0 s  frames=14 parserfehler=0 kandidaten=0 (roots=0) entscheidungen=0 puffer=3 offen=0 verzug_median=0.3 s rss=95.0 MB
[kandidat]     2026-10-02T15:00:18.027 k1 root
[kandidat]     2026-10-02T15:00:20.072 k1 immediate_followup
[entscheidung] 2026-10-02T15:00:18.027 k1 modell=window_open B0=window_open B1=window_open zweiter_52=1 latenz=5.4 s
...
===== Ende: 85 Frames, 0 Parserfehler, 2 Kandidaten (1 Roots), 1 Entscheidungen =====
  kein technischer Befund
== Ende (Exit-Code Tracker: 0) ==
```

Die Zahlen sind Beispiele. Wichtig ist: `frames` wächst alle 10 s,
`parserfehler=0`, `verzug_median` deutlich unter 2 s, am Ende „kein
technischer Befund“ und Exit-Code 0. Die Entscheidung erscheint rund 5 bis 7
s nach dem Kandidaten.

### 10. Wo die Logs liegen

`live_logs/<Datum>_<Uhrzeit>_smoke/`:

| Datei | Inhalt |
|---|---|
| `zusammenfassung.json` | Zähler, Frames je Rahmenart, Verzug, Speicher, Befund mit Fehlerklasse |
| `entscheidungen.csv` | je Root-Kandidat: Zeit des Kandidaten, `knoten_im_run`, `r1_rolle`, `raw_prediction`, `B0_output`, `B1_output`, `B1_unterdrueckt`, `zweiter_52_vorhanden`, `timestamp_prediction`, `decision_latency_s`, 13 Merkmale |
| `kandidaten.csv` | jeder Kandidat mit R1-Rolle (auch `immediate_followup`) |
| `diagnose.csv` | alle 10 s: Frames, Parserfehler, Kandidaten, Puffergröße, offene Roots, Verzug, RSS, CPU |
| `parserfehler.log` | nicht lesbare Zeilen, Adressen maskiert |
| `terminal.log` | die Ausgabe des Trackers |
| `sniffer.log`, `tshark.log` | Fehlerausgaben von Sniffer und tshark |

Keine Datei enthält Adressen oder den Netzwerkschlüssel.

### 11. Was zurückschicken

Den ganzen Ordner des Laufs. Am einfachsten vom Entwicklungsrechner aus
(Benutzer, Rechnername und Pfad anpassen):

```bash
scp -r pi@raspberrypi:~/MA-script/02_BL_events/live_logs ./
```

so dass er unter `02_BL_events/live_logs/` liegt. Reicht für den Smoke-Test
auch als Text: Inhalt von `zusammenfassung.json` und `terminal.log`, bei
Fehlern zusätzlich `sniffer.log`, `tshark.log`, `parserfehler.log`.

### 12. Beenden und Aufräumen

Der Lauf endet nach der Dauer von selbst. Vorher: **einmal Strg+C** (der
Tracker schließt dann sauber ab; ein zweites Strg+C bricht sofort ab). Das
Skript beendet den Sniffer und löscht den FIFO selbst. Nur falls etwas hängen
bleibt:

```bash
pkill -f nrf802154_sniffer.py; pkill tshark; rm -f /tmp/zb_live_*.fifo
```

### 13. Schnellprüfung nach dem Lauf

```bash
cat "$(ls -d live_logs/*/ | tail -1)zusammenfassung.json"
```

| Prüfen | gut | sonst |
|---|---|---|
| `exit_code` | 0 | Befund lesen |
| `zaehler.frames` | bei 60 s typischerweise einige Dutzend bis über hundert | 0 → [A]/[B] |
| `zaehler.parserfehler` | 0 | [B]/[C], `parserfehler.log` |
| `frames_je_rahmenart` | `0x0001`, `0x0002`, `0x0003` vorhanden | nur eine Art oder `leer` → [A] Kanal / [B] Format |
| `sensorknoten_gesehen` | 1 oder 2 | 0 nach mehreren Minuten → [A]/[B] |
| `verzug_frame_bis_tracker_s.max` | unter 2 | über 2 → [D], Reserve zu klein |
| `verzug_frame_bis_tracker_s.min` | ≥ 0 | negativ → Sniffer-Zeit läuft der Systemzeit voraus, melden |
| `zaehler.frames_spaeter_als_reserve`, `ausser_folge` | 0 | [D] |
| `befund` | „kein technischer Befund“ | Fehlerklasse steht davor |

---

## Fehler eingrenzen

| Klasse | Erkennbar an | Erste Schritte |
|---|---|---|
| **[A] Hardware/Sniffer** | Vorprüfung: Gerät/pyserial fehlt; `frames=0`; `sniffer.log` mit Fehler | `ls /dev/ttyACM*`; läuft noch eine Aufnahme? Stick neu einstecken; Kanal 11? |
| **[B] tshark/Feldformat** | Vorprüfung: Feld unbekannt; `--selbsttest --mit-tshark` scheitert; `tshark.log` „Permission denied“/„dumpcap“; Abbruch „tshark-Feldformat“ | Gruppe `wireshark` + neu anmelden; `tshark -v` und `parserfehler.log` zurückschicken |
| **[C] Parser** | einzelne `parserfehler`, Rest läuft | `parserfehler.log` zurückschicken (enthält keine Adressen) |
| **[D] Streaming/Puffer** | `frames_spaeter_als_reserve` > 0, `ausser_folge` > 0, `puffer_frames` wächst dauerhaft, Latenz weit über 7 s, „Absturz … im Uhr-Faden“ | `diagnose.csv` und `zusammenfassung.json` zurückschicken |
| **[E] Modell/Pipeline/Umgebung** | `--selbsttest` scheitert oder Importfehler | Schritt 3; sonst Ausweg unten |

**Wenn der Selbsttest scheitert** (alte numpy/pandas aus apt): eine eigene
Umgebung mit neueren Paketen, die Systempakete bleiben sichtbar:

```bash
python3 -m venv --system-site-packages ~/venv_live
```

```bash
~/venv_live/bin/pip install --upgrade numpy pandas
```

```bash
~/venv_live/bin/python problem_b/live_pi.py --selbsttest
```

Läuft der Selbsttest damit, den Live-Lauf so starten:

```bash
PYTHON=~/venv_live/bin/python bash problem_b/live_start.sh 60 smoke
```

Eine Abweichung im Selbsttest wird nie durch Anpassen der Erwartung
„behoben“.

---

## Teil 2: Kleiner manueller Funktionstest

Zweck: zeigen, dass die Kette bei echten Handlungen Entscheidungen liefert.
**Keine Evaluation** – wenige Handlungen, Zeiten von Hand. Aus dem Ergebnis
folgt keine Änderung an Merkmalen, Regeln oder Modell.

Erst nach bestandenem Smoke-Test.

**Umfang (Standardfolge, rund 22 min):** 3 × Öffnen, 3 × Schließen, 3 ×
einzelne Erschütterung bei geschlossenem Fenster, 2 × Bewegung.

**Mindestabstände** (wie bei den Aufnahmen): Fenster 90 s; Erschütterung 90
s (die Rückstellung kommt 30 s später und soll vorbei sein); Bewegung 220 s
davor ohne Bewegung im Sichtfeld (der Melder sperrt rund 180 s). Das Skript
hält die Abstände selbst ein. Während der Fenster- und
Erschütterungshandlungen den Bewegungsmelder so behandeln wie bei den
Ereignisaufnahmen (nicht in sein Sichtfeld treten); eine ungeplante Bewegung
ist kein Fehler, sie erscheint im Abgleich unter „ohne Handlung“.

**Ausgangszustand:** Fenster geschlossen, 3 min keine Bewegung vor dem
Melder.

Terminal 1 – Live-Lauf, 25 min:

```bash
cd ~/MA-script/02_BL_events
```

```bash
bash problem_b/live_start.sh 1500 funktion
```

Warten, bis `Warte auf Frames ...` und die erste `[status]`-Zeile erscheinen.

Terminal 2 (zweite SSH-Sitzung) – Protokoll der Handlungen:

```bash
cd ~/MA-script/02_BL_events
```

```bash
python3 problem_b/live_gt.py
```

Das Skript zählt herunter und sagt jede Handlung mit `>>> JETZT` an; genau
dann ausführen. Es schreibt die Systemzeit der Ansage nach
`live_logs/<Lauf>/gt_protokoll.csv`:

```
nr,aktion,epoch_ns,zeit_lokal
1,window_open,1790924753453472800,2026-10-02T15:10:00.123
```

Aktionen: `window_open`, `window_close`, `shock`, `motion`. Eine andere
Folge: `python3 problem_b/live_gt.py --folge o,c,s,m`. Ohne Plan, Zeit per
Enter-Taste: `python3 problem_b/live_gt.py --manuell`.

Nach „Fertig.“ läuft Terminal 1 bis zum Ende der 25 min weiter (oder einmal
Strg+C).

Abgleich danach:

```bash
python3 problem_b/live_auswertung.py
```

Ausgabe je Handlung: was das Modell gesagt hat, was B0 und B1_trigger
gemeldet haben, Versatz und Latenz; darunter die Entscheidungen ohne
Handlung. Geschrieben wird `abgleich.csv`.

**Was zu erwarten ist** (aus dem Entwicklungssatz, kein Soll für den Test):

- Öffnen und Bewegung werden meist richtig gemeldet; Schließen wird öfter
  als `shock` gemeldet (Recall 0,61).
- Rund 30 s nach jeder Erschütterung – auch nach einem Öffnen/Schließen mit
  induzierter Erschütterung – kommt die Rückstellung als weiterer
  Kandidat: B0 meldet sie (meist als `shock`), B1_trigger unterdrückt sie
  in der Regel. Sie steht unter „ohne Handlung“.
- Der zweite Austausch einer Bewegung (rund 3,8 s später) ist
  `immediate_followup` und erzeugt keine eigene Entscheidung.
- Fällt ein 2-h-Bericht in den Test, wird er als Ereignis gemeldet
  (bekannte Grenze).

**Auszuwerten / zurückschicken:** der ganze Ordner
`live_logs/<Datum>_<Uhrzeit>_funktion/` – vor allem `entscheidungen.csv`,
`kandidaten.csv`, `gt_protokoll.csv`, `abgleich.csv`,
`zusammenfassung.json`, `diagnose.csv`.

---

## Teil 3: Vollständiger Mitschnitt, Smoke-Test und CLOSE-Tests (Stand 04.10.2026)

Seit dem 04.10.2026 speichert `live_start.sh` jeden Lauf so, dass er sich
nachspielen lässt. An der Erkennung (Kandidat, R1, Merkmale, Modell, B0,
B1_trigger) hat sich nichts geändert; `live_tracker.py` und `regeln.py` sind
unverändert, der Replay-Test ist weiterhin identisch.

**Lokal geprüft, auf dem Pi noch nicht:** die Kette pcap-Strom → `tee` →
`tshark -i -` → Tracker (148 Frames in Echtzeit, Aufnahme und Live-Lauf
gleich), Ankunftszeit, Protokoll, Nachprüfung. Nicht prüfbar ohne Pi: FIFO
und Sniffer, eth0-Mitschnitt, Long-Poll-Client. Dafür ist der Smoke-Test da.

### Was ein Lauf jetzt zusätzlich schreibt

| Datei | Inhalt |
|---|---|
| `zigbee.pcap` | rohe Zigbee-Aufnahme (derselbe Bytestrom, den tshark liest; über `tee`) |
| `eth0.pcapng` | eth0-Mitschnitt, wie in den Aufnahmeskripten |
| `longpoll_events.jsonl`, `longpoll_process.log` | Long-Poll-Client als reine Referenz (nie Eingang des Trackers) |
| `frames_ankunft.csv` | je Frame: Zeitstempel des Sniffers und Ankunftszeit auf der Systemuhr des Pi |
| `kandidaten.csv`, `entscheidungen.csv` | zusätzliche Spalte `ankunft_systemzeit_ns` |
| `nachpruefung.json` | Ergebnis von `live_nachpruefung.py` |
| `gt_protokoll.csv` | Versuchsprotokoll mit `block`, `warte_davor_s`, `sanft`, `shock_lock_planned` |

`zigbee.pcap` und `eth0.pcapng` sind Rohdaten und enthalten Adressen wie die
Aufnahmen unter `dataset/`. Alle anderen Dateien enthalten keine.

Die Ankunftszeit wird nur geloggt. A1 rechnet vollständig auf der Zeit des
Sniffers. Sie ist für einen späteren Abgleich mit eth0 oder der API gedacht,
die auf der Systemuhr liegen (Drift der Sniffer-Zeit rund −165 ppm).

Abschalten, falls nötig: `MITSCHNITT=0` (kein pcap, kein eth0), `LONGPOLL=0`
(kein Long-Poll-Client), `OHNE_NACHPRUEFUNG=1`.

Vor dem Start darf kein anderer Long-Poll-Client laufen und keine andere
Aufnahme den Sniffer benutzen.

### Smoke-Test (5 min)

Terminal 1:

```bash
cd ~/scripts/MA-script/02_BL_events
```

```bash
git pull
```

```bash
bash problem_b/live_start.sh 300 smoke
```

Terminal 2, sobald in Terminal 1 `Warte auf Frames ...` steht (ein Öffnen,
ein Schließen, rund 4 min):

```bash
cd ~/scripts/MA-script/02_BL_events
```

```bash
python3 problem_b/live_gt.py --folge o,c
```

Am Ende druckt Terminal 1 die Nachprüfung. Erwartet:

```
Nachpruefung <Datum>_<Zeit>_smoke
   zigbee.pcap: N Frames, live N Zeilen -> gleich
   Nachspielen: Kandidaten k (live k) -> gleich; Entscheidungen e (live e), abweichend 0, ...
   Ankunftszeit: N von N Frames, Zeitstempel wie in der Aufnahme: True, Verzug {...}
   eth0.pcapng: ... Pakete
   Long-Poll: ... Antworten, 0 Fehlerzeilen
   gt_protokoll.csv: 2 Handlungen
```

Danach die Gegenüberstellung:

```bash
python3 problem_b/live_auswertung.py
```

| Prüfen | gut | sonst |
|---|---|---|
| `zigbee.pcap`: Frames gleich live | „gleich“ | Frames gingen zwischen `tee` und Tracker verloren → [D] |
| Nachspielen | Kandidaten gleich, 0 abweichende Entscheidungen | [D]/[E], Ordner zurückschicken |
| Verzug (Ankunft minus Zeitstempel) | wenige Millisekunden bis Zehntelsekunden, nie rückläufig | Sekunden → `tee`/tshark stauen → [D] |
| `eth0.pcapng` | vorhanden, Pakete > 0 | `eth0_capture.log` → [A] |
| Long-Poll | Antworten > 0 (alle rund 30 s eine), 0 Fehlerzeilen | `longpoll_process.log` → [E] |
| Terminal: `[status]`-Zeilen | `frames` wächst, `parserfehler=0` | wie in Teil 1 |
| Entscheidungen | wie im Funktionstest vom 02.10. | — |

Die Aufnahme lässt sich auch von Hand ansehen:

```bash
tshark -r "$(ls -d live_logs/*/ | tail -1)zigbee.pcap" | head
```

Zurückschicken: den ganzen Ordner des Laufs.

### Normaler CLOSE-Test (rund 37 min)

12 Öffnen/Schließen-Paare mit 90 s Abstand; jedes zweite Schließen bewusst
sanft (der Plan sagt es an). Robustheitsbeobachtung, keine Evaluation; danach
wird nichts an Modell oder Regeln geändert. Nicht erzwingen, dass der zweite
52-B-Frame ausbleibt.

Ausgangszustand: Fenster geschlossen, 3 min Ruhe.

Terminal 1:

```bash
bash problem_b/live_start.sh 2400 close_normal
```

Terminal 2:

```bash
python3 problem_b/live_gt.py --plan close_normal
```

Danach:

```bash
python3 problem_b/live_auswertung.py
```

### Schneller Stress-/Cooldown-Lauf (rund 9 min, eigener Lauf)

Eigener Log-Ordner, wird nicht mit dem Normaltest vermischt. Ziel: Öffnen und
Schließen, während die rund 30 s lange Sperre der Erschütterungsmeldung noch
aktiv sein kann - ausgelöst durch die induzierte Erschütterung des
**vorherigen** Öffnens oder Schließens. Es gibt keine gezielte Erschütterung.

Vier kurze Segmente, je Segment:

```text
OPEN
10 s
CLOSE
10 s
OPEN
10 s
CLOSE
```

Zwischen den Segmenten 90 s Pause, damit die Sperre abgelaufen ist; jedes
Segment beginnt und endet mit geschlossenem Fenster. Das erste Öffnen eines
Segments liegt außerhalb jeder Sperre, die drei folgenden Handlungen liegen
höchstens 30 s nach dem ersten Öffnen und je 10 s nach der vorigen Handlung.

Ausgewertet wird je Segment als Folge: Handlungen gegen Kandidaten, ohne
Zuordnung je Handlung.

Ausgangszustand: Fenster geschlossen, 3 min Ruhe. Vorher den Plan ansehen:

```bash
python3 problem_b/live_gt.py --plan close_stress --zeige
```

Terminal 1:

```bash
bash problem_b/live_start.sh 900 close_stress
```

Terminal 2:

```bash
python3 problem_b/live_gt.py --plan close_stress
```

Danach:

```bash
python3 problem_b/live_auswertung.py
```

`shock_lock_planned` steht im Protokoll und stammt nur aus dem Plan: weniger
als 30 s davor wurde ein Öffnen, ein Schließen oder eine Erschütterung
angesagt. Das heißt nur, dass die Sperre aktiv sein **kann** - Öffnen und
Schließen induzieren nicht immer eine Erschütterung. `shock_lock_observed`
wird von keinem dieser Skripte erzeugt; es wird später aus den beobachteten
Frames abgeleitet, nicht aus der Modellvorhersage.

### 12-h-Leerlauf-Lauf

Noch nicht starten, solange der Smoke-Test nicht sauber ist. Rolle:
**Live-Validierungsaufnahme, keine Entwicklungsdaten.**
