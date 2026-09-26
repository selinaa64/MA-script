# Bewertungsreferenz (Stufe 2, Teil A4)

> **Stand 26.09.2026 – die Zahlen unten sind veraltet** (Stand 32 Runs, nur
> API). Seit der entschlüsselten Zigbee-Referenz hat jeder Run genau eine
> Quelle (Spalte `reference_source`):
> - `api` in 20 Runs mit Long-Poll
> - `zigbee` in 12 A/C-Ereignisruns
>
> Insgesamt 432 Zeilen; alle 222 Labels zugeordnet; 80 induzierte
> Erschütterungen, davon 28 neu aus E-W-A/C. Die Kopplung liegt bei
> 1,25–3,25 s, unverändert. Neue Prüfung W18. W4 prüft die Gleichheit statt
> fester 66. Die Abschnitte unten werden mit Punkt 5 neu geschrieben.

Erzeugt mit `prepare/build_eval_reference.py`, geprüft mit
`analysis_pipeline/prepare/helper_eval_reference.py`.
Ausgabe: `pipeline_output/prepared/ground_truth/eval_events.csv`.

> **Alle Zahlen in dieser Datei stammen aus der Ausgabe des Helpers.** Wer sie
> nachvollziehen will, führt `python analysis_pipeline/prepare/helper_eval_reference.py`
> aus; der Lauf schreibt nichts und endet mit „Alle Invarianten erfüllt".

## 1. Warum es diese dritte Datei gibt

Weder `events.csv` noch `api_events.csv` taugt allein als Referenz:

- `events.csv` kennt die Absicht, ist aber unvollständig — in den Fenster-Runs
  löst der Erschütterungssensor aus, ohne dass eine Erschütterung gelabelt
  wurde.
- `api_events.csv` ist vollständig, kennt aber die Absicht nicht.

`eval_events.csv` ist ihr Join: eine Zeile je beobachtbarer Sensormeldung, mit
beiden Ebenen als Spalten. Begründung im Einzelnen in `notes_ground_truth.md`,
K26.

**Nur Bewertungsreferenz.** Der Detektor darf keine ihrer Spalten lesen.

## 2. Umfang

234 Zeilen — je eine Sensormeldung aus `api_events.csv` (W1, W2).

| Meldungsebene | Zeilen |
|---|---:|
| contact | 68 |
| vibration | 132 |
| motion | 34 |

## 3. Episoden

Auslösung und Rückstellung des Erschütterungssensors sind zwei Zeilen
desselben Vorgangs und teilen sich eine `episode_id`; `event_role`
unterscheidet sie. Kontakt- und Bewegungsmeldungen sind je eine Episode für
sich (`single`).

| Rolle | Zeilen |
|---|---:|
| single | 102 |
| onset | 66 |
| restore | 66 |

Geprüft (W4–W8): jede Episode besteht aus genau einer Auslösung und einer
Rückstellung, die Rückstellung trägt die Klasse ihrer Auslösung, und
Auslösung und Rückstellung wechseln sich in jedem Run streng ab.

**Episodendauer** (W7): n = 66, 28,93 s bis 60,05 s, **Median 30,05 s**. Das
bestätigt den 30-Sekunden-Timer aus einer dritten Richtung; die Werte um 60 s
sind Episoden, in denen eine zweite Erschütterung den Timer neu gestartet hat.

## 4. Handlungsebene

`event_class` trägt die Klasse des Vorgangs, auf beiden Zeilen einer Episode.
Es gibt bewusst **keine** Klasse `restore` — sonst müsste man für jedes
Merkmalsfenster zurückjoinen.

| Klasse | Zeilen | davon gelabelt | Labels |
|---|---:|---:|---:|
| window_open | 34 | 34 | 34 |
| window_close | 34 | 34 | 34 |
| motion | 34 | 34 | 34 |
| shock_standalone | 40 | 20 | 20 |
| shock_from_open | 62 | 0 | 0 |
| shock_from_close | 30 | 0 | 0 |

**Erschütterung ist damit eine Klasse mit 66 Episoden statt 20**, und es steht
je Zeile, welche gewollt waren.

### Wie die Herkunft bestimmt wird

Eine Erschütterung heißt `shock_from_open` bzw. `shock_from_close`, wenn ihr
innerhalb von `COUPLING_WINDOW_S = 5,0 s` eine Kontaktmeldung vorausgeht — die
Klasse folgt dem Zustand dieser Kontaktmeldung, nicht dem Zeitabstand. Ohne
vorangehende Kontaktmeldung heißt sie `shock_standalone`.

Gemessene Abstände (W13): n = 46, **1,25 s bis 3,25 s**. Die übrigen 20
Erschütterungen stehen in Runs, die überhaupt keine Kontaktmeldung enthalten.
Zwischen 3,25 s und „gar kein Kontakt im ganzen Run" liegt keine einzige
Beobachtung — die Schwelle steht in einer sehr breiten Lücke.

### Warum dieser Zuschnitt belastbar ist

Die Herkunft wird rein aus dem Zeitabstand bestimmt, ohne die Labels
anzusehen. Trotzdem trifft sie die Labelaufteilung exakt, in beide Richtungen:

- W10 — alle 20 eigenständigen Erschütterungen sind gelabelt
- W11 — keine der 46 fensterinduzierten ist gelabelt
- W12 — 20 gegen 20 `shock`-Labels

66 unabhängige Entscheidungen ohne einen Abweicher. Zusätzlich rechnet W9 die
Herkunft mit einer zweiten, andersherum gebauten Implementierung nach
(rückwärts suchend statt vorwärts mitschreibend) und vergleicht Zeile für
Zeile.

## 5. Bezug zum Funkkanal

Abgleich der Ereignisframes des Knotens `0x748c` (52 B, NWK-gesichert) mit den
200 Kontakt- und Erschütterungsmeldungen. Retransmissions tragen denselben
NWK-Frame-Counter und werden nur einmal gezählt.

| Run | Frames | eindeutig | Meldungen | Befund |
|---|---:|---:|---:|---|
| E-COMBI/run01 | 16 | 16 | 16 | 1:1 |
| E-M-B/run03 | 1 | 1 | 0 | 1 Frame ohne Meldung |
| E-M-B/run04 | 1 | 1 | 0 | 1 Frame ohne Meldung |
| E-S-B/run01 | 12 | 10 | 10 | 2 Retransmissions |
| E-S-B/run02, E-S-D/run01, E-S-D/run02 | 10 | 10 | 10 | 1:1 |
| E-W-B/run01 | 22 | 22 | 22 | 1:1 |
| E-W-B/run02 | 27 | 26 | 26 | 1 Retransmission |
| E-W-B/run03 | 24 | 24 | 24 | 1:1 |
| **E-W-B/run04** | 23 | 23 | **24** | 1 Meldung ohne Frame, Lücke 47298→47300 |
| **E-W-D/run01** | 23 | 23 | **24** | 1 Meldung ohne Frame, Lücke 46621→46623 |
| E-W-D/run02 | 25 | 24 | 24 | 1 Retransmission |

### 5.1 Zwei Ereignisse ohne Funkbeleg

**2 von 200.** In beiden Fällen belegt eine Lücke im NWK-Frame-Counter, dass
der Frame nicht aufgezeichnet wurde (W16) — es ist also kein Zuordnungsfehler,
sondern ein echter Aufnahmeverlust.

Für diese beiden Ereignisse existiert auf dem Funkkanal keine Evidenz. Sie
als Fehltreffer zu zählen würde einen zigbee-basierten Detektor schlechter
darstellen, als er ist; sie stillschweigend wegzulassen, besser. Sie gehören
markiert und abstinent behandelt.

**Kanalspezifisch:** die API-Meldung existiert, die Zentrale hat sie also an
den Client geschickt. Auf eth0 sind diese beiden Ereignisse normal auswertbar.

### 5.2 Zwei Frames ohne Meldung

In E-M-B/run03 und run04 steht je ein Ereignisframe des Fensterknotens, zu dem
die Zentrale nichts gemeldet hat. Das ist der Spiegelfall: ein Detektor auf
dem Funkkanal findet dort einen Anker, dem in der Referenz nichts entspricht —
also ein scheinbarer Fehlalarm, der keiner ist. Ursache noch offen.

### 5.3 Verzögerung Funkframe → Long-Poll-Zustellung

Nur über die Runs mit lückenloser 1:1-Zuordnung: n = 152, **−0,019 s bis
1,314 s, Median 0,110 s**.

Die leicht negativen Werte bedeuten nicht, dass die Meldung vor dem Funkframe
ankam, sondern zeigen einen Uhrenversatz von rund 20 ms zwischen dem
Zigbee-Sniffer und dem Long-Poll-Client. Relevant, sobald ein API-Zeitstempel
als Anker für ein Zigbee-Fenster dient.

### 5.4 Der Bewegungsmelder sendet zwei Frames je Meldung

**67 Frames zu 34 Meldungen = 1,97 je Meldung** (W17). Der Abstand der beiden
Frames ist n = 33, **3,774 s bis 3,887 s, Median 3,825 s** — eine Spanne von
113 ms, also festes Sensorverhalten und kein Zufall.

Der fehlende Frame liegt in E-M-B/run01 (9 statt 10, Lücke 102660→102662).
Dieses Ereignis bleibt trotzdem auswertbar, weil sein zweiter Frame vorhanden
ist.

## 6. Konsequenzen

### K27 — Auf dem Funkkanal ist Bewegung 1:2, nicht 1:1

Auf Labelebene entspricht einer Bewegung genau eine API-Meldung. Auf
Frameebene sind es **zwei** Frames im Abstand von rund 3,8 s. Ein Detektor,
der Anker im Zigbee-Kanal zählt, findet in jedem E-M-Run zehn statt fünf. Ohne
diese Kenntnis werden fünf davon als Fehlalarme gezählt.

Umsetzung: Frames desselben Knotens im Abstand unter 5 s zu einem Anker
zusammenfassen, bevor gegen die Referenz verglichen wird. Die Zahl der
zusammengefassten Paare gehört in die QC.

### K28 — Ereignisse ohne Funkbeleg abstinent behandeln

Die beiden Ereignisse in E-W-B/run04 und E-W-D/run01 werden bei jeder
Auswertung, die den Funkkanal nutzt, als nicht bewertbar markiert statt als
Fehltreffer gezählt. Auf eth0 bleiben sie auswertbar. Die Markierung kommt in
Schritt 3 als Spalte `zigbee_frame_missing` in `eval_events.csv`.

### K29 — Retransmissions vor jeder Zählung entfernen

Vier Runs enthalten Retransmissions (E-S-B/run01 zwei, E-W-B/run02,
E-W-D/run02 je eine). Sie tragen denselben NWK-Frame-Counter wie das Original.
Ohne Entfernung erscheinen sie als zusätzliche Ereignisse — bei E-S-B/run01
wären das 12 statt 10. Jede Zählung und jeder Zeitabstand arbeitet auf den
Erstsendungen.

### K30 — Frames ohne Meldung sind noch nicht erklärt

Die zwei Frames in E-M-B/run03 und run04 haben keine API-Entsprechung. Solange
die Ursache offen ist, dürfen sie bei einer Auswertung auf dem Funkkanal nicht
stillschweigend als Fehlalarm gezählt werden.

### Keine Konsequenz

- Kein Run muss verworfen oder wiederholt werden.
- `labels.csv`, `events.csv` und `api_events.csv` bleiben unverändert. Die
  beiden Quellen bleiben unabhängig und können sich weiter gegenseitig prüfen.
