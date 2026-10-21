# Aufnahmeplan E1 (Client-Stopp) und E7 (Abonnementverfall) – Entwurf zur Freigabe (19.10.2026)

Status: **nicht freigegeben, nichts gestartet.** Kein 24-h-Vorlauf, kein Eingriff am Raspberry Pi. Der produktive Client `02_BL_events/start_longpoll.sh` und die FF1-Pipeline werden nicht verändert; Hilfsskripte entstehen erst nach Freigabe als Kopien unter `03_IDS/scripts/pi/`.

## 0. Prüfpunkte vor jeder Aufnahme (Ist-Stand dokumentieren, nur lesend)

| Punkt | Befehl/Quelle | Ablage |
|---|---|---|
| Pi-Netzkonfiguration | `ip -4 addr`, `iptables -S`, `iptables -t nat -S`, `tc qdisc show` | `03_IDS/docs/pi_iststand_<datum>.md` |
| tshark/Sniffer | `tshark --version`, Sniffer an `/dev/ttyACM0`, Kanal 11 | ebd. |
| Controller-Firmware | aus der ersten Long-Poll-Antwort bzw. `SoftwareUpdate`-Meldung (zuletzt belegt 10.35.5876-5372 nach 26.08.) | ebd. |
| Client-Version | `start_longpoll.sh` unverändert (SHA-256), `api-version: 3.12` | ebd. |
| Zeitbasis | NTP-Status des Pi (`timedatectl`); Sniffer-Uhr setzt beim ersten Frame | ebd. |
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

## 2. E7 – Abonnementverfall (Konfiguration B)

Grundlage: Herstellerdokumentation (Bosch Smart Home Local API, Best Practice, GitHub `BoschSmartHome/bosch-shc-api-docs/best_practice`): „every subscription has a maximum age of 24 hours and an inactivity timeout of 5 minutes“; „A long-poll request will fail after the corresponding subscription ID has expired“; „Re-subscribing and then using the new subscription ID solves this.“ Eigener Befund: B-LONG, erste Fehlerantwort `-32001 No subscription with id` 23,99 h nach dem ersten Zyklus; 2 939 Fehlerantworten im 1,33-s-Takt bis zum Ende (25,0 h). Nicht belegt: ob Sensormeldungen während des Verfalls dem Client fehlen (keine Ereignisse in B-LONG in dieser Phase). Die Dokumentation sagt nur, dass Anfragen scheitern; „der Controller hält Informationen für den Client bis zur nächsten Long-Poll-Anfrage“ gilt für gültige Abonnements.

Hypothesen: H7-a Fehlerschleife beginnt 24,0 h ± 5 min nach dem Subscribe (Prozess-Log „Subscription ID“). H7-b Während des Verfalls keine Zustellung von Sensormeldungen (Client-Log ohne `result`), bei vorhandenem 8444-Verkehr (1,33-s-Takt). H7-c IDS0 (tabellenbekannt): Alarm, begründet (Zustellung fehlt, Pfad unzuverlässig); IDS0_naiv: `konsistent` (jeder Block zählt) = übersehen; IDS1: `nicht_entscheidbar` (fehlerschleife) = übersehen durch Enthaltung. H7-d Nach Re-Subscribe werden die verpassten Meldungen **nicht** nachgeliefert (Client-Log). H7-e Vor dem Verfall und nach Erneuerung: alle Zustellungen vorhanden.

Ablauf:
1. T0: Client mit **altem Skript** starten (neue Subscription); Prozess-Log mit Zeitstempel sichern; kein Capture nötig. 24 h warten (unbeaufsichtigt).
2. T0 + 23 h 45 min: Capture starten (`capture_event_final.sh`-Logik, eth0 + Zigbee), Vorlauf.
3. T0 + 23 h 50 min (gültig): Öffnen, ≥ 60 s, Schließen; Pause bis Verfall.
4. Verfall abwarten (Client-Log zeigt Fehlerantworten; passiv 1,33-s-Takt); dann im Verfall: Öffnen, ≥ 60 s, Schließen, nach 90 s eigenständige Erschütterung, nach 90 s Bewegung (optional); Verfallsphase ≥ 5 min.
5. Re-Subscribe: Client stoppen und neu starten (Zeitlinie); 60 s warten.
6. Erneuert: Öffnen, ≥ 60 s, Schließen.
7. Nachlauf 60 s; Capture beenden.
Zwei Läufe (zwei Tage). Die Kontrollbedingungen gültig/verfallen/erneuert liegen im selben Lauf (interne Validität: gleiche Hardware, Firmware, Uhren, Bediener); die Erneuerung prüft Reversibilität und Nachlieferung (H7-d). Haltezeiten ≥ 60 s vermeiden den Vibrationszustand (FF1-Befund) und Poll-Überlappungen; Abstand zwischen Ereignissen ≥ 90 s.

Referenzen: Prozess-Log (Subscribe-Zeiten, Subscription-IDs), Client-Log (Fehlerantworten, Ergebnisse), Zigbee-GT (Profil mit Schlüssel), Labels, eth0-Frames.

Zulässige Schlussfolgerungen: bei H7-b bestätigt: „Eine Sensormeldung erreichte den lokalen Client nicht, obwohl Funkmeldung und 8444-Verkehr vorlagen; Ursache: Verfall des Abonnements (legitimer Mechanismus).“ Nicht zulässig: „Angriff“, „Controller hat die Meldung unterdrückt“. Bei H7-b widerlegt (Zustellung trotz Fehlerantworten): „Verkehr mit Fehlerantworten ist kein Zustellausfall; IDS1-Enthaltung ist dort unbegründet“ – ebenfalls ein Ergebnis für FF2.2.

Umgang mit verspäteten Meldungen: Zustellung in (+1,5; +60] s wird als `verspaetet` ausgewiesen und zählt für die Bewertung als Zustellung; Nachlieferung nach Re-Subscribe wird über den Dienst/Zustand und die Zeit getrennt gezählt (`nachgeliefert`), nicht als Zustellung des Ereignisses im Fenster.

## 3. Risiken und offene Entscheidungen

- Pi-/Controller-Zustand seit September unbekannt; Firmware-Update könnte Verfallszeit oder Fehlercode ändern (dann H7-a widerlegt, trotzdem auswertbar).
- E7 mit altem Client ohne Retry: Transportfehler (nicht JSON-Fehler) beenden das Skript (`set -e`); dann liegt ein Client-Stopp statt Verfall vor → Ausschluss des Laufs, Wiederholung.
- Abhängigkeit der Ereignisse innerhalb eines Laufs; n = 2 Läufe; Fallstudie.
- Drift: Läufe ≤ 25 min, kein Langzeit-Capture nötig (Vorlauf ohne Capture).
- Entscheidung Selina: Freigabe des Ablaufs, Zahl der Läufe (E1: 2 oder 3; E7: 2), E4 ja/nein, Datum.
