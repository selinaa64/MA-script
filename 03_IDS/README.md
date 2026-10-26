# 03_IDS – FF2: Konsistenzprüfung A1 (Zigbee) ↔ A3 (lokaler Long-Poll)

Stand 22.10.2026, Spezifikation v1 (`docs/SPEZIFIKATION_v1.md`). Liest ausschließlich eingefrorene Ausgaben, Referenzdateien und aufbereitete Frames aus `../02_BL_events/` und schreibt nur nach `output/`. Keine Änderung an der FF1-Pipeline, keine Modelle, keine Schwellen auf Evaluationsdaten.

```bash
# aus 03_IDS/
python scripts/run_e0_ff23.py      # E0 (Normalbetrieb, 27 B/D-Runs) und die FF2.3-Zellen
python tests/test_ids.py           # 6 Tests, u. a. byteidentische Reproduktion
```

| Modul | Inhalt |
|---|---|
| `ids/konfig.py` | Pfade, eingefrorene Konstanten (Fenster, Latenz, Indikatorschwellen) mit Herkunftsangabe (E0 = Entwicklungsdaten) |
| `ids/eingaben.py` | Loader: Runs, A1-Classifier (`dedup/meldungen.csv`), A1-Oracle (`events_anker.csv`), A3-Detektor (`a3/kandidaten_roh.csv` + Nutzlasttabelle), A3-Oracle (`api_events.csv`), Client-Log (`longpoll_events*.jsonl`), Frames |
| `ids/zustand.py` | passive Beobachtungsqualität je Zeitpunkt, kausal (8444-Aufbau, Fehlerschleife, eth0-Stille, 443-Lücke, Security-Counter-Sprung) |
| `ids/entscheider.py` | kausale asymmetrische Paarung, Entscheidungszeit, IDS0 / IDS0_naiv / IDS1, E2-Entfernung |
| `ids/referenz.py` | Bewertung gegen echte Referenzen (Sensormeldung, Zustellung, Pfad laut Client-Log), Kategorien der Matrix |
| `ids/metriken.py` | Kennzahlen mit festen Nennern, disjunkte Fehlerbilanz je Sensormeldung |
| `scripts/run_e0_ff23.py` | E0 und FF2.3 (6 primäre Zellen × 3 Varianten, A3-Detektor out of fold; dazu 2 Diagnosezellen `…xdetektor_insample` mit der finalen Tabelle; Zuordnung und Leakage-Prüfung in `output/e0_a3_oof_zuordnung.csv`) |
| `scripts/make_thesis_material.py` | LaTeX-Tabellen und Abbildungen aus den CSV nach `output/thesis/` (keine Kennzahl von Hand) |
| `scripts/phase2_statusreports.py`, `phase2_a3_nutzlast.py` | explorative Analysen (Phase 2) nach `output/phase2/`; Befunde in `03_IDS/docs/DOKU_FF2.md` Abschnitt E.7 (ehemals `PHASE2_ANALYSEN.md`) |
| `ids/e7.py`, `scripts/run_e7.py` | E7 (Abonnementverfall, Bedingung `E-V-B`): Readiness-Prüfung, Auswertung über `problem_b/eval_holdout.werte_aus`, Phasen, `ref_subscription`, `nachgeliefert`, Zusatzkennzahl `enthaltung_bei_nichtzustellung`, Hypothesenabgleich (`docs/e7_hypothesen.csv`) nach `output/e7/` |
| `ids/g2.py`, `scripts/g2_abdeckung.py` | G2: Populations- und Ausschlussbilanz auf E0 (Handlungen → Meldungen → Anker → Roots → Alerts → Entscheidungen; Vierfeldertafel je Zelle mit einheitlicher Definition A3+ = tabellenbekannter Eintrag im Ankerfenster, unknown getrennt; A3 ohne A1) nach `output/g2/`, Tabellen `tab_g2_*.tex` |
| `ids/g1.py`, `scripts/g1_pfadbaseline.py` | G1: Ablationsvergleich Pfadindikatoren allein vs. A1-getriggerter Abgleich (Zustandsverlauf, Episoden mit belegter Ursache, Latenz Verfall → Fehlerschleife, Ereignisbezug je Entscheidung mit IDS0/IDS1 getrennt und Empfangsreferenz) nach `output/g1/`, `tab_g1_pfadmonitor.tex`; rechnet E7-Phasen und den ereignisbezogenen E7-Vergleich, sobald `output/e7/E-V-B/e7_phasen.csv` bzw. `e7_entscheidungen.csv` vorliegen |
| `scripts/sensitivitaet_paarungsfenster.py` | explorative Sensitivität der oberen Paarungsfenstergrenze (+0,5 … +2,0 s, Referenz +1,5 s exakt reproduziert) auf E0 bzw. `--bedingung E-V-B` nach E7; nur Modulkonstante im Skript gesetzt; Ausgaben `output/sensitivitaet_fenster/` (`DOKU_FF2.md` E.9) |
| `scripts/ff21_beobachtbarkeit.py`, `tests/test_ff21.py` | FF2.1: Beobachtbarkeitsmatrix je Störart (Belegtyp A empirisch, B ablativ, C analytisch); MAC-Sequenzlücken, Orphan-ACKs, eth0-ISB (ifdrop) nach `output/ff21/`, `tab_ff21_beobachtbarkeit.tex` (`docs/DOKU_FF2.md` E.14) |
| `scripts/pilot_e1.py`, `tests/test_pilot_e1.py` | E1-Pilot (explorativ, kein E1): Aufnahme A3-PILOT aus der ZIP, Stufe 1/2 und Zigbee-Referenz mit den Pipeline-Funktionen, A1/A3 wie E7 (Holdout-Pfad, finale Artefakte), IDS wie E0/E7, Phasen vor_stopp/stopp/nach_neustart, nach `output/pilot_e1/` (`docs/DOKU_FF2.md` E.13) |
| `ids/kennzahlen_v2.py`, `scripts/ff22_kennzahlen.py` | FF2.2: Berichtsbegriffe nach Protokoll v2 (konsistent korrekt, Fehlalarm Typ 1/2, übersehen, fehlende Korrespondenz erkannt, nicht entscheidbar nach Grund), Abdeckung, Fehlerrate (Wilson deskriptiv), Fehlalarme/h; E0 je Zelle und Variante, E7 als Ereignistabelle ohne Raten, nach `output/ff22/`, `tab_ff22_e0.tex`, `tab_ff22_e7.tex` (`docs/DOKU_FF2.md` E.12) |
| `tests/test_ff22.py` | 6 Tests: alle Zweige synthetisch gegen v1-Kategorien, Wilson, Vollständigkeit gegen `e0_zusammenfassung.csv`, E0-/E7-Befunde, Reproduzierbarkeit |
| `ids/ursachen.py`, `scripts/ff23_ursachen.py` | FF2.3: Zerlegung je Entscheidung (Referenzklasse, A1-/A3-Status gegen die zugestellte Klartextmeldung, Kettenkonsistenz, Klassenkonflikt bekannt/unknown, IDS0/IDS1, Hauptursache) für E0 (primäre OOF-Zellen + Diagnose) und E7 nach `output/ff23/`, `tab_ff23_ursachen.tex`; keine Regel, nur Zählung (`docs/DOKU_FF2.md` E.11) |
| `tests/test_ff23.py` | 7 Tests: Blockdistanz (A3-Maßstab), A3-Status synthetisch, Kette vs. A1 und Ursachenpriorität, Abgleich mit `e0_entscheidungen.csv`, E0-/E7-Befunde, Reproduzierbarkeit |
| `tests/test_sensitivitaet_fenster.py` | 4 Tests: Reproduktion +1,5 s, produktive Ausgaben per SHA unverändert, Konstante zurückgesetzt, E0-Befunde, synthetische Paarung |
| `tests/test_g1g2.py` | 7 Tests: Nenner gegen E0 (CSV und tex), Vierfelder auf E0 und synthetisch (unknown nie A3+, IDS0-Abweichung, Anker = Root), G1-Zeitanteile = `e0_indikatoren.csv`, Episodenursachen (nur Code −32001 belegt Verfall) und Phasengrenzen synthetisch, Ereignisbezug getrennt, Reproduzierbarkeit |
| `scripts/pi/` | Pi-Skripte für E7: `pi_iststand.sh` (nur lesend), `e7_start_client.sh`, `capture_e7.sh`, `e7_resubscribe.sh`, `e7_lib.sh`; `start_longpoll.sh` bleibt unverändert |
| `tests/test_e7.py` | Offline-Tests E7: Ausschluss, Phasen, Kategorien und Zusatzkennzahl, Nachlieferung, Hypothesen, Mechanik des Holdout-Pfads gegen E0 |
| `tests/test_ids.py` | Population, Paarungs-Selbsttest gegen `regeln_fusion.paare_kausal`, Nullergebnisse E0, Indikatoren, Reproduzierbarkeit |
| `docs/DOKU_FF2.md` | **Einstieg**: Motivation, Architektur, Parameter, Daten, Ergebnisse, Thesis-Material |
| `docs/` | `SPEZIFIKATION_v1.md`, `AUFNAHMEPLAN_E1_E7.md`, `FALLBEISPIELE.md`, `MASTERARBEIT_RESTPLAN.md` Abschnitt C (ehemals `THESIS_ABGLEICH_KAP45.md`) |
| `output/` | CSV + `manifest.json` (SHA-256 der Eingaben); `thesis/` Tabellen `.tex`, Abbildungen `.pdf/.png` |

Ergebnisse E0 (Entwicklungskennzahlen, 31,06 h Exposition, 25,98 h Baseline; A3 out of fold, 25.10.2026): Oracle×Oracle 117/117 konsistent, 0 Alarme; Classifier(LR)×Detektor 143 Entscheidungen, IDS0 16 Alarme (14 A1-Fehlalarme durch Statusreports ohne Zustandswechsel, 2 Zustellblöcke mit Nutzlast außerhalb der Tabelle der Testfalte, 1785 und 1818 B), IDS0_naiv 14, IDS1 15 + 1 unbegründete Enthaltung (`funk:luecke` am 1818-B-Root); IDS0 = IDS1 in 800 von 804 Entscheidungen; 2 A1-Fehlen, 16 Klassenverwechslungen in der disjunkten Fehlerbilanz (97/16/2/2); Indikatoren: `inaktiv`/Stille nur in der Startphase vor dem ersten Paket; Fehlerschleife in B-LONG erkannt (Verfall, 89,9 s) und einmal falsch ausgelöst (E-W-B run01, SYN-Burst koinzident mit Zustellungen, 3,1 s); an allen 143 Entscheidungen `aktiv` (`a1_funk`-Lücke an 6); 11 Counter-Sprünge passiv erkannt (= GT-Lücken). Berichtsbegriffe nach Protokoll v2: `docs/DOKU_FF2.md` E.10–E.14.
