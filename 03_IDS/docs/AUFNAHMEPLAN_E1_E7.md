# Aufnahmeplan E1 (Client-Stopp) und E7 (Abonnementverfall) – Entwurf 19.10.2026; Abschnitt 2 (E7) eingefroren und freigegeben 21.10.2026

Status (22.10.2026): **E7 Lauf 1 läuft** (Client seit 21.10. 17:53:44, Aufnahme 22.10. ≈ 17:39; Auswertung nach Checkliste 2.7). **E1 (Abschnitt 1) zurückgestellt**: die Stopp/Neustart-Phase in E7 wird mit ausgewertet, ersetzt E1 aber nicht. **Nachtrag 25.10.2026:** Die vorhandene Aufnahme `A3-PILOT run01` (22.08.2026) ist als explorativer E1-Pilot ausgewertet (`DOKU_FF2.md` E.13): H1-a bis H1-c bestätigt, H1-d nicht prüfbar; sie erfüllt die Vorgaben dieses Abschnitts nicht (Stoppdauer, Ereignisse, Haltezeiten, Prozess-Log, ein Lauf) und ersetzt E1 nicht. E1 bleibt vorgesehen, falls Zeit bleibt; neu wäre vor allem die SIGKILL-Variante und eine Wiederholung der beobachteten Sendung des Controllers in die geschlossene Verbindung. Der produktive Client `02_BL_events/start_longpoll.sh` und die FF1-Pipeline sind unverändert; die Hilfsskripte liegen unter `03_IDS/scripts/pi/`. Pi-Ist-Stand: `pi_iststand_20261021_1653.txt` (die Tabelle unten nennt noch `.md`; das Skript schreibt `.txt`).

## 0. Prüfpunkte vor jeder Aufnahme (Ist-Stand dokumentieren, nur lesend)

| Punkt | Befehl/Quelle | Ablage |
|---|---|---|
| Pi-Netzkonfiguration | `ip -4 addr`, `iptables -S`, `iptables -t nat -S`, `tc qdisc show` | `03_IDS/docs/pi_iststand_<datum>.md` |
| tshark/Sniffer | `tshark --version`, Sniffer an `/dev/ttyACM0`, Kanal 11 | ebd. |
| Controller-Firmware | aus der ersten Long-Poll-Antwort bzw. `SoftwareUpdate`-Meldung (zuletzt belegt 10.35.5876-5372 nach 26.08.) | ebd. |
| Client-Version | `start_longpoll.sh` unverändert (SHA-256), `api-version: 3.12` | ebd. |
| Zeitbasis | NTP-Status des Pi (`timedatectl`); Sniffer-Uhr setzt beim ersten Frame | ebd. (Ist-Stand 21.10.2026: `pi_iststand_20261021_1653.txt`, NTP synchron, eth0 192.168.4.1, zusätzlich `tailscale0` mit eigenen iptables-Ketten, berührt den Pfad zum Controller nicht; tshark 4.4.15 am Pi; Client-Skript identisch mit Repo) |
| Labels | Tastendruck-Protokoll wie `capture_event_final.sh` (`labels.csv`) | Run-Ordner |

Ausschlusskriterien (vorab): fehlende Zigbee-GT (Profil `zigbee_gt`) für einen Run; `anchor_status ≠ ok` bei mehr als einem Ziel; Sniffer-Lücke (Counter-Sprung) während der Stopp-/Verfallsphase; Abonnement in E7 nicht nachweislich ≥ 24 h alt; Client in E1 nicht nachweislich beendet (Prozess-Log).

## 1. E1 – Client-Stopp (`capture_pilot.sh P-CLIENT-B`, Konfiguration B)

Hypothesen (widerlegbar): H1-a `a3_pfad` wird 31–40 s nach dem letzten 8444-Aufbau `inaktiv` und beim ersten Aufbau nach Neustart wieder `aktiv`. H1-b Entscheidungen im Stopp: IDS0 Alarm; IDS1 Alarm nur innerhalb der Latenz, danach `nicht_entscheidbar` (pfad:inaktiv). H1-c Keine Enthaltung außerhalb des Stopps; keine Fehlauslösung. H1-d Signatur `kill` ≡ `term` an eth0 (FIN/RST offline klassifiziert, nicht unterstellt).

Ablauf je Lauf (15 min, Bediener am Fenster, Zeitlinie durch das Skript):
1. Vorlauf 60 s (nichts tun).
2. Phase 1 Referenz: Öffnen, Haltezeit ≥ 60 s (kein Vibrationszustand), Schließen; Pause 90 s.
3. Phase 2 Stopp: SIGTERM (Lauf 1, 2) bzw. SIGKILL (Lauf 3); Zeitlinie `client_stop_requested/completed`.
4. Phase 3 im Stopp: nach 15 s Öffnen (innerhalb der 40-s-Indikatorlatenz), nach weiteren 60 s Schließen (außerhalb der Latenz), nach weiteren 60 s eigenständige Erschütterung; Stoppdauer insgesamt ≈ 5 min.
5. Phase 4 Neustart: `start_longpoll.sh` neu (neues Abonnement); Zeitlinie `client_restart_requested/ready`; 60 s warten.
6. Phase 5 Wiederherstellung: Öffnen, Haltezeit ≥ 60 s, Schließen.
7. Nachlauf 60 s.

Referenzen: Zeitlinie (Stopp/Neustart), Client-Log (letzter Zyklus vor Stopp, erster danach), Zigbee-GT, Labels. Erwartete Entscheidungen im Stopp: 3 Alerts (+ ggf. Erschütterungs-Follow-ups); je Lauf 7–9 Entscheidungen, davon 3–4 im Stopp. Mindestens 2 Läufe, 3 empfohlen (SIGKILL-Variante); Begründung: ein Lauf kann durch Ausschlusskriterien entfallen.

Auswertung: `scripts/run_e1.py` (nach Freigabe anzulegen): wie E0, zusätzlich Phasenzuordnung über die Zeitlinie, Indikatorlatenz = Zeit vom letzten Aufbau bis `a3_pfad = inaktiv` und vom ersten Aufbau bis `aktiv`.

## 2. E7 – Abonnementverfall (Konfiguration B): eingefrorenes Protokoll (21.10.2026)

**Status.** Freigegeben am 21.10.2026 (Arbeitspaket 1–3); Skripte und Hypothesen sind vor der ersten Aufnahme eingefroren. Start nur nach bestandenem Readiness-Check (`python scripts/run_e7.py --nur-pruefen` auf einem Trockenlauf, Abschnitt 2.6) und ausdrücklicher Freigabe. Zwei Läufe an zwei Tagen (Bedingung `E-V-B`, run01, run02).

**Charakter.** Kontrollierte **Bestätigungstests**, keine voraussetzungsfreie unabhängige Validierung: Die Hypothesen beruhen auf Entwicklungsdaten (E0, Nutzlasttabelle, Indikatorschwellen) und auf B-LONG (Verfall nach 23,99 h, Fehlerschleife 1,33 s, Fehlerantwort −32001). Offen und nur hier prüfbar ist H7-b: ob Sensormeldungen im Verfall den Client tatsächlich nicht erreichen und ob sie nach der Erneuerung nachgeliefert werden. Keine Schwelle, kein Fenster und keine Regel wird nach den E7-Ergebnissen angepasst (Spezifikation v1; Konstanten im `manifest.json` der Auswertung).

**Grundlage.** Herstellerdokumentation (Bosch Smart Home Local API, Best Practice, GitHub `BoschSmartHome/bosch-shc-api-docs/best_practice`): „every subscription has a maximum age of 24 hours and an inactivity timeout of 5 minutes“; „A long-poll request will fail after the corresponding subscription ID has expired“; „Re-subscribing and then using the new subscription ID solves this.“ Eigener Befund B-LONG: erste Fehlerantwort `-32001 No subscription with id` 23,99 h nach dem ersten Zyklus; 2 939 Fehlerantworten im 1,33-s-Takt bis zum Ende des Logs (62 min); der Client beendete sich dabei nicht (JSON-Fehlerantworten lösen `set -e` nicht aus; nur Transportfehler von curl tun das).

**Einordnung (verbindlich).** Eine erwartbare Nichtzustellung bei abgelaufener Subscription ist ein **legitimer, dokumentierter Mechanismus** des Herstellers. Sie ist **kein nachgewiesener Angriff** und **kein unerwarteter Controllerfehler**. Das IDS sieht nur „Metadatennachweis fehlt“; erst die Referenz (Client-Log, Zigbee-GT, Labels) macht daraus „Meldung nicht empfangen bei verfallener Subscription“.

### 2.1 Hypothesen (vor der Aufnahme eingefroren; maschinenlesbar in `docs/e7_hypothesen.csv`, SHA-256 `84b874113ed759220de0bd81c046f1aef42b91edea88daa8e81ab3d216eb86b6`, wird in jedes E7-Manifest geschrieben)

| Experimentphase | erwartete passive Beobachtung (IDS-Eingabe) | erwartete IDS0-Entscheidung | erwartete IDS1-Entscheidung | erforderlicher unabhängiger Referenzbeleg | möglicher Widerlegungsbefund |
|---|---|---|---|---|---|
| **gültige Subscription** (Capture-Start bis erste Fehlerantwort) | A1-Alert; tabellenbekannter 8444-Block im Fenster [−0,5; +1,5] s; `a3_pfad = aktiv` | `konsistent` (Bewertung `richtig`); IDS0_naiv ebenso | `konsistent` | Klartext-Zustellung im Client-Log ≤ +1,5 s; keine Fehlerantwort; Funkframe (Zigbee-GT) und Label | `alarm` trotz Zustellung (Zuordnungs-/Nutzlastfehler wie 1785 B) oder ausbleibende Zustellung bei gültiger Subscription (unerwarteter Befund, zu dokumentieren) |
| **abgelaufene Subscription, Client läuft** (erste Fehlerantwort bis Stopp) | A1-Alert; nur 1630-B-Fehlerantwortblöcke im 1,33-s-Takt (tabellenfremd); `a3_pfad = fehlerschleife` | `alarm` (Bewertung `begruendet`); IDS0_naiv `konsistent` (= `uebersehen`, weil jeder Block zählt) | `nicht_entscheidbar` (Grund `pfad:fehlerschleife`; Bewertung `enthaltung_korrekt`; zählt in `enthaltung_bei_nichtzustellung`) | Client-Log: Fehlerantwort −32001 bei jedem Zyklus, **keine** Klartext-Zustellung der Meldung (`ref_zustellung = nein`), `ref_pfad = unzuverlaessig`; Funkframe und Label vorhanden; Prozesslog ohne `CLIENT_EXIT` | **H7-b widerlegt:** Zustellung trotz Fehlerantworten → IDS0 `unbegruendet_zustellung_vorhanden`, IDS1 `enthaltung_unbegruendet`. Oder: Fehlerschleife nicht erkannt (Takt > 1,5 s, < 4 Aufbauten/10 s) → IDS1 `alarm`. Beides ist ein Ergebnis für FF2.2 |
| **gestoppter Client** (Stopp bis Neustart, nur ≈ 10 s während der Erneuerung; keine Sensorereignisse geplant) | kein 8444-Verkehr | `alarm` (`alarm_bei_nicht_verfuegbarem_pfad`) | bis 40 s nach dem letzten SYN noch `alarm`, danach `nicht_entscheidbar` (`pfad:inaktiv`) | Zeitlinie `client_stop_completed`/`client_restart_ready`; Client-Log ohne Zyklus in den 40 s vor `t_dec` | Zustellung sichtbar (Client lief doch). **Diese Phase ersetzt keinen vollständigen E1-Versuch** (dort: 5 min Stopp mit drei Sensorereignissen) |
| **erneuerte Subscription** (Neustart bis Capture-Ende) | A1-Alert; tabellenbekannter Block; `a3_pfad = aktiv` nach dem ersten SYN | `konsistent` (`richtig`) | `konsistent` (das 10-s-Fehlerschleifenfenster darf nicht in die erneuerte Phase reichen) | Klartext-Zustellung im erneuerten Client-Log; keine Fehlerantwort; zweite Subscription ID im Prozesslog | `alarm` (Zustellung fehlt auch nach Erneuerung) oder IDS1 `nicht_entscheidbar` (Fehlerschleifenfenster) |
| **Nachlieferung** (Meldungen des Verfalls nach der Erneuerung) | – | – | – | Klartext-Zustellung derselben Meldungsart nach `client_restart_ready` (≤ 120 s) **ohne** eigenen Funkframe; getrennt als `nachgeliefert`, nie als Zustellung des Ereignisses | H7-d widerlegt: Nachlieferung vorhanden (dann ist „nicht zugestellt“ als „verzögert bis zur Erneuerung“ zu berichten) |

Weitere vorab festgelegte Erwartungen: H7-a Verfall 24 h ± 5 min nach `Subscription ID` (Prozesslog; Abweichung `h7a_abweichung_s` in `e7_phasen.csv`); Indikatorlatenz Verfall → `fehlerschleife` ≤ 10 s (vier Aufbauten im 1,33-s-Takt); Neustart → `aktiv` ≤ 1 s nach dem ersten SYN (`e7_indikator_latenz.csv`).

### 2.2 Zusatzkennzahl K-1 (freigegeben 21.10.2026, `ids/e7.py`)

`enthaltung_bei_nichtzustellung` je Zelle, Phase und Variante. **Nenner:** Entscheidungen mit `ref_sensormeldung = ja` und `ref_zustellung = nein` (bestätigte Nichtzustellung einer Zielmeldung mit A1-Alert). **Zähler:** Ausgang `nicht_entscheidbar` (Enthaltung); daneben `alarm_bei_nichtzustellung` und `konsistent_bei_nichtzustellung` (Übersehen) mit demselben Nenner; zusätzlich `nichtzustellung_ohne_alert` (Zielmeldungen ohne Zustellung außerhalb der Entscheidungsmenge). Die v1-Kategorie `enthaltung_korrekt` bleibt unverändert; die Kennzahl macht ihre Kosten sichtbar.

### 2.3 Getrennte Aussagen je Entscheidung (Readiness-Punkt 5)

`a3_meldungsart`/Ausgang = Metadatennachweis vorhanden oder nicht; `ref_zustellung` = Klartext-Empfang (api_events); `log_verlaesslich` = das Client-Log hätte einen Empfang aufzeichnen können (Zyklus in den 60 s nach dem Ereignis, kein Parse-Fehler, nach einem `CLIENT_EXIT` folgt noch ein Zyklus); `nichtzustellung_bestaetigt` = kein Empfang **und** Log verlässlich (nur das zählt im K-1-Nenner); `ref_subscription` = Zustellungserwartung (`ja` in gültig/erneuert, `nein_verfallen`, `nein_client_gestoppt`, `unbekannt` bei unbestätigter Erneuerung); `ref_subscription_beleg` = ob die Phase am Ereignis selbst belegt ist (gültig: fehlerfreier Zyklus ≤ 40 s davor und root < Subscribe + 24 h; verfallen: Fehlerantwort ≤ 40 s davor; erneuert: fehlerfreier Zyklus des erneuerten Clients davor); `phasenrand` = Ereignis näher als 60 s an einer Phasengrenze, im Hypothesenabgleich getrennt; `befund` = Kombination als Text, z. B. `nur_unbekannter_block|nicht_empfangen|subscription_verfallen`. Die Phase `erneuert` existiert nur mit Subscription ID im erneuerten Prozessprotokoll; ein nicht bestätigter Stopp (`client_stop_failed`) beendet die Phase `verfallen` nicht. `potenziell_nachgeliefert` = Klartext-Empfang derselben Meldungsart nach der bestätigten Erneuerung ohne eigenen Funkframe; die Ereignisidentität ist aus dem Klartext nicht beweisbar, daher nur „potenziell“. Die Referenz der Sensormeldungen kommt für `E-V-B` aus dem entschlüsselten Zigbee-Verkehr (`prepare/build_eval_reference.ZIGBEE_REFERENZ`), damit Meldungen im Verfall in der Referenzpopulation bleiben.

### 2.4 Ablauf und Befehle (Pi; Skripte unter `03_IDS/scripts/pi/`, `start_longpoll.sh` bleibt unverändert)

| Schritt | Zeitpunkt | Befehl / Handlung | Protokoll |
|---|---|---|---|
| 0 | vor T0 | `bash 03_IDS/scripts/pi/pi_iststand.sh` (nur lesend: Netz, iptables, tc, tshark, NTP, Client-Skript-Hash, :8444) → Datei nach `03_IDS/docs/pi_iststand_<datum>.txt` kopieren | Ist-Stand |
| 1 | T0 | `bash 03_IDS/scripts/pi/e7_start_client.sh 1` → legt `dataset/events/E-V-B/run01/` an, startet den unveränderten Client, protokolliert `Subscription ID` mit Zeitstempel | `e7_timeline.csv` (`client_start_*`), `longpoll_prozess.log`, `longpoll_events.jsonl`, `client.pid` |
| 2 | T0 bis T0 + 23 h 45 min | nichts tun; Pi nicht neu starten; Sensoren nicht bedienen; keine App | – |
| 3 | T0 + 23 h 45 min | `bash 03_IDS/scripts/pi/capture_e7.sh 1`: prüft Client (lebt, keine `CLIENT_EXIT`, Subscription ≥ 23 h 30 min), startet eth0 + Zigbee, Vorlauf 60 s | `capture_start` in `labels.csv` und Zeitlinie |
| 4 | gültig | auf Aufforderung: Fenster öffnen, 60 s, schließen | Labels, Zeitlinie |
| 5 | warten | das Skript erkennt die erste Fehlerantwort −32001 im Client-Log und schreibt `verfall_beobachtet` (Epoche der Antwort); Sicherheitsgrenze: erwarteter Verfall + 15 min, dann Rückfrage | Zeitlinie |
| 6 | verfallen | nach 30 s (run02: 60 s): öffnen, 60 s, schließen; 90 s; Erschütterung (klopfen); 90 s; Bewegung (optional, `n` überspringt); bis zur Erneuerung 30 s (run02: 70 s) | Labels, Zeitlinie |
| 7 | Erneuerung | automatisch `e7_resubscribe.sh`: SIGTERM an den Client (`client_stop_requested/completed`), neuer Client mit `longpoll_events_erneuert.jsonl` (`client_restart_requested/ready`), 60 s warten | Zeitlinie, `longpoll_prozess_erneuert.log` |
| 8 | erneuert | öffnen, 60 s, schließen; Nachlauf 60 s; Captures enden (`capture_end`) | Labels, Zeitlinie |
| 9 | danach | erneuerten Client beenden (Hinweis am Skriptende); Run-Ordner unverändert auf den Entwicklungsrechner nach `02_BL_events/dataset/events/E-V-B/run01/` kopieren | – |
| 10 | Entwicklungsrechner | aus `02_BL_events/`: `python run_pipeline.py --ab 0` (Stufen 0–3 für den neuen Run; Zigbee-Referenz mit Profil `zigbee_gt`); dann aus `03_IDS/`: `python scripts/run_e7.py --nur-pruefen`, bei bestandener Readiness `python scripts/run_e7.py`; danach einmal `python scripts/run_e0_ff23.py` (nur die Eingabehashes von `api_events.csv`/`run_index.csv` im E0-Manifest ändern sich, alle E0-CSV bleiben byteidentisch), dann `python tests/test_e7.py`, `python tests/test_ids.py`, aus `02_BL_events/` `python run_pipeline.py --nur-pruefen` | `03_IDS/output/e7/` |

Lauf 2 (run02) an einem anderen Tag: `e7_start_client.sh 2`, `capture_e7.sh 2`, identisch bis auf eine **Protokollabweichung, festgelegt am 26.10.2026 vor der Aufnahme von run02** (nur Wartezeiten in `capture_e7.sh`, Phase verfallen; keine Regel, kein Fenster, keine Hypothese, keine Kennzahl geändert):

- Stabilisierung nach dem erkannten Verfall: 30 s → **60 s** (`e7_countdown ... "Verfallsphase stabilisieren"`).
- Wartezeit nach der letzten Handlung (Bewegung) bis zur Erneuerung: 30 s → **70 s** (`e7_countdown ... "Erneuerung in"`).

Begründung aus run01 (`DOKU_FF2.md` E.8): Die Bewegung k00015 lag 31 s vor dem Client-Stopp; `log_verlaesslich` verlangt einen Client-Zyklus bis 60 s nach dem Root, deshalb blieb die Nichtzustellung `unbelegt` (K-1-Nenner 3 statt 4). Das Öffnen k00007 lag 34,7 s nach dem Verfall (Belegstufe „Rand“). Mit 60 s bzw. 70 s liegt jede Handlung der Verfallsphase mindestens 60 s von beiden Phasengrenzen entfernt. run01 bleibt unverändert gültig.

Probelauf am Pi (Pflicht vor Lauf 1) im ausgeschlossenen Probeordner: `bash 03_IDS/scripts/pi/e7_start_client.sh 1 E-V-B-PROBE`, dann `E7_FORCE=1 bash 03_IDS/scripts/pi/capture_e7.sh 1 E-V-B-PROBE` (Warten mit `s` überspringen); der Ordner `dataset/events/E-V-B-PROBE/` wird nie als E7 ausgewertet und danach gelöscht. Die Auswertung schreibt je Bedingung nach `output/e7/<Bedingung>/`.

**Befunde des Probelaufs am Pi (21.10.2026, `E-V-B-PROBE/run01`, 5,5 min, ohne Verfall):** Client-Start mit Subscription in 1,2 s; 31,3-s-Takt; Stopp in 50 ms bestätigt; neue Subscription 1,3 s nach Neustart; Capture, Labels und Zeitlinie vollständig; Stufen 0–3 mit Zigbee-Referenz (12 Meldungen), alle Helper und Tests grün; Readiness 12/13 (nur „4“ fehlt wegen übersprungenem Verfall); Hypothesen 36/36 außerhalb des Phasenrands. Drei dabei behobene Punkte: `labels.csv` enthält nur noch Sensoraktionen und `capture_start/end` (die Client-Marken stehen allein in der Zeitlinie, sonst bricht `build_ground_truth.py` ab); `api_run_gt.csv` fasst mehrere Client-Logs eines Runs zu einer Zeile zusammen (`build_api_ground_truth.py`, für Runs mit einer Datei unverändert); der Wrapper schreibt auch beim geplanten SIGTERM `CLIENT_EXIT code=143 signal=TERM`. Die Indikatorlatenz wird nur innerhalb der jeweiligen Phase gesucht (ein 7-s-Stopp kann die 40-s-Regel nicht auslösen; das steht als `erreicht = False` mit `phase_dauer_s`). `run_e7.py --probelauf` (nur `*-PROBE`) wertet trotz unvollständiger Readiness aus, nur zur Mechanikprüfung.

### 2.5 Ausschlusskriterien (vorab)

Lauf nicht als Verfall auswertbar, wenn: `CLIENT_EXIT` vor dem geplanten Stopp (Transportfehler; dann Client-Stopp statt Verfall → Wiederholung); keine Fehlerantwort bis erwarteter Verfall + 15 min (H7-a widerlegt; Lauf wird als Beobachtung dokumentiert, nicht als E7); fehlende Zigbee-GT (Profil); mehr als ein Ziel mit `anchor_status ≠ ok`; Counter-Sprung des Kontaktsensors während der Verfallsphase; Subscription beim Capture-Start jünger als 23 h 30 min (Skript bricht ab).

### 2.6 Readiness-Prüfung (Arbeitspaket 1, `run_e7.py --nur-pruefen` und `tests/test_e7.py`)

| Nr | Punkt | Umsetzung | Prüfung |
|---|---|---|---|
| 1 | Sensormeldungen im Verfall bleiben in der Referenzpopulation | Referenzquelle `zigbee` für `E-V-B` (`build_eval_reference.ZIGBEE_REFERENZ`), Abnahme gegen API ausgesetzt (`ABNAHME_AUSSCHLUSS`) | Readiness 1a/1b; Label→Zigbee-Abgleich in `werte_aus` (Abbruch bei Abweichung) |
| 2 | keine Vermischung | `E-V-B` in allen Ausschlusslisten (`utils.configs.E7_BEDINGUNGEN`: analyze_events, build_windows, helper_clock_drift, make_thesis_numbers, ff1_gemeinsam, 03_IDS konfig); Ausgabe nur `03_IDS/output/e7/` | `test_invarianten.test_e7_bedingungen_ausgeschlossen`, `test_e7.test_e7_bedingung_ausgeschlossen`, Readiness 2 |
| 3 | Regeln und Artefakte unverändert | derselbe Code wie E0; Artefakte per SHA-256 gegen das Holdout-Manifest | Readiness 3a/3b; Manifest `konstanten_ns` = E0 |
| 4 | Zeitstempel | Prozesslog mit Epoche je Zeile (Subscription ID, CLIENT_EXIT), Zeitlinie, Client-Log, Labels; Verfall aus dem Client-Log | Readiness 4; `e7_phasen.csv` |
| 5 | Unterscheidung Metadatennachweis / Empfang / Erwartung | `befund`, `ref_subscription`, `ref_zustellung` | `test_e7.test_kategorien_und_zusatzkennzahl_verfall` |
| 6 | Client beendet sich nicht unbeabsichtigt | Wrapper protokolliert `CLIENT_EXIT`; `client_exit_unbeabsichtigt` in der Readiness; Capture-Skript überwacht den Prozess | Readiness 6; B-LONG-Beleg (62 min Fehlerschleife ohne Exit) |
| 7 | Nachlieferung und erneute Subscription getrennt | `nachgeliefert` (nach `client_restart_ready`, ohne eigenen Funkframe); Phase `erneuert` separat | `test_e7.test_nachlieferung_synthetisch` |
| 8 | Tests an bestehenden Daten und Randfällen | Holdout-Pfad auf E-W-B = E0 (Oracle×Detektor identisch), synthetische Verfall-/Stopp-/Widerlegungsfälle, Simulationsrun (Kopie eines Entwicklungsruns als `E-V-B/run01`, danach entfernt) | `tests/test_e7.py`, `tests/test_invarianten.py` |

### 2.7 Checkliste nach der Aufnahme (Lauf 1, E-V-B/run01)

**A. Dateien im Run-Ordner prüfen (vor dem Kopieren, am Pi `ls -la`):** `E-V-B_run01_ETH0.pcap` (erwartet einige hundert kB), `E-V-B_run01_ZIGBEE.pcap` (einige 10 kB), `labels.csv` (nur `capture_start`, `window_open`, `window_close`, `shock`, optional `motion`, `capture_end`), `e7_timeline.csv` mit den Marken `client_start_requested/ready`, `capture_start`, `phase_start` (gueltig), `window_*`, `verfall_beobachtet`, `phase_start` (verfallen), `shock`, `client_stop_requested/completed`, `client_restart_requested/ready`, `phase_start` (erneuert), `capture_end`; `longpoll_events.jsonl` (≈ 2 800 Zeilen für 24 h, am Ende Fehlerantworten im 1,33-s-Takt), `longpoll_events_erneuert.jsonl`, `longpoll_prozess.log` (eine Zeile `Subscription ID:`, am Ende `CLIENT_EXIT code=143 signal=TERM`), `longpoll_prozess_erneuert.log` (zweite `Subscription ID:`), `client.pid`. Fehlt `verfall_beobachtet` oder steht `client_exit_unbeabsichtigt`, `client_stop_failed` oder `client_restart_failed` in der Zeitlinie: Lauf nach Abschnitt 2.5 bewerten, nicht als Verfall auswerten.

**B. Übertragen:** gesamten Ordner unverändert nach `02_BL_events/dataset/events/E-V-B/run01/` (bei ruhendem OneDrive-Sync).

**C. Auswertung (Entwicklungsrechner):**
1. aus `02_BL_events/`: `python run_pipeline.py --ab 0` (Stufen 0–4a; erwartet 46 Runs, Zigbee-Referenz mit Profil `zigbee_gt`, Quelle `zigbee` für E-V-B).
2. `python run_pipeline.py --nur-pruefen` (alle Helper und 59 Invariantentests müssen bestehen).
3. aus `03_IDS/`: `python scripts/run_e7.py --nur-pruefen` → 13/13 bestanden (Punkt 4 verlangt `verfall_beobachtet` aus dem Client-Log, Punkt 7b die zweite Subscription ID).
4. `python scripts/run_e7.py` → `output/e7/E-V-B/` (Entscheidungen, Zusammenfassung je Phase, Enthaltungsbilanz, Referenzbilanz, Phasen, Indikatorlatenz, Hypothesenprüfung, Nachlieferung, Manifest).
5. `python scripts/run_e0_ff23.py` (nur Eingabehashes im E0-Manifest), `python tests/test_e7.py`, `python tests/test_ids.py`, `python tests/test_g1g2.py`.
6. `python scripts/g1_pfadbaseline.py` → zusätzlich `output/g1/g1_e7_phasen.csv`, `g1_e7_episoden.csv` (Pfadindikatoren je E7-Phase) und `g1_e7_ereignisbezug.csv` / `_zusammenfassung.csv` (je Entscheidung und Phase: Pfadzustand, A1-Meldung, A3-Signatur, IDS0, IDS1, Empfangsreferenz getrennt; keine Accuracy).

**D. Lesen:** `e7_phasen.csv` (h7a_abweichung_s, erneuerung_bestaetigt, stop_fehlgeschlagen, client_exit_unbeabsichtigt), `e7_hypothesen_pruefung.csv` (Treffer je Phase außerhalb des Phasenrands), `e7_enthaltung.csv` (Phase verfallen: `nichtzustellung_mit_alert`, `enthaltung_bei_nichtzustellung`, `nichtzustellung_mit_alert_unbelegt`), `e7_referenzbilanz.csv` (Labels → Anker → Alerts → Entscheidungen je Phase), `e7_nachlieferung.csv`, `e7_indikator_latenz.csv`. Abweichungen von den Hypothesen werden berichtet, keine Schwelle wird angepasst.

**E. Dokumentieren:** Ergebnisse in `DOKU_FF2.md` Abschnitt E (neuer Unterabschnitt E7) und `MASTERARBEIT_FF_NACHWEISE.md` (Status U für FF2.1/FF2.2); `MA_STATUS.md`.

## 3. Risiken und offene Entscheidungen

- Pi-/Controller-Zustand seit September unbekannt; Firmware-Update könnte Verfallszeit oder Fehlercode ändern (dann H7-a widerlegt, trotzdem auswertbar).
- E7 mit altem Client ohne Retry: Transportfehler (nicht JSON-Fehler) beenden das Skript (`set -e`); dann liegt ein Client-Stopp statt Verfall vor → Ausschluss des Laufs, Wiederholung.
- Abhängigkeit der Ereignisse innerhalb eines Laufs; n = 2 Läufe; Fallstudie.
- Drift: Läufe ≤ 25 min, kein Langzeit-Capture nötig (Vorlauf ohne Capture).
- Entscheidung Selina: Freigabe des Ablaufs, Zahl der Läufe (E1: 2 oder 3; E7: 2), E4 ja/nein, Datum.
