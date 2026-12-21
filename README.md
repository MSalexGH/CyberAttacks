# CyberAttacks

Lagebilder und Dashboards zu Cyber-Angriffen.

## Inhalt

| Projekt | Live | Beschreibung |
|---|---|---|
| DACH · Dezember 2026 | https://msalexgh.github.io/CyberAttacks/dach/ | Interaktives Dashboard (DE/EN, Hell/Dunkel, Zoom, Filter, Detailansicht, Direktlinks, CSV-Export, Grafik-Download), 62 Fälle, Länderwertung |

Grafiken (PNG/PDF/HTML) liegen unter `dach/poster/`:
- `dach-dezember-2026-uebersicht-16x9` – Übersicht im 16:9-Format
- `dach-dezember-2026-detail-querformat` – Detailansicht im Querformat
- `dach-dezember-2026-hochformat-a4` – Übersicht im Hochformat (A4)

Die Grafiken lassen sich auch direkt im Dashboard über die Schaltfläche „Grafik“ laden.

Stand der DACH-Auswertung: 21.12.2026 (5. Prüfrunde). Alle Angaben stützen sich auf öffentliche, je Fall verlinkte Quellen.

## Bedienung des Dashboards

- **Firmenname anklicken** öffnet die Detailansicht (Status, Beschreibung, alle Quellen, ähnliche Fälle filtern, Link kopieren, auf der Karte zeigen). Mit den Pfeiltasten oder „Zurück/Weiter“ blättert man durch die gefilterten Fälle, `Esc` schließt.
- **Direktlinks:** `…/dach/#c50` öffnet Fall 50. Die Filteransicht steckt in der Adresse (`?l=AT&s=conf&q=wien`), „Ansicht teilen“ kopiert sie.
- **Klick auf Gruppen- oder Dienstleister-Marke** filtert auf alle Fälle dazu, **Klick auf eine Länderzeile** in der Länderwertung auf dieses Land.
- **Kompakt**, **Quellen aufklappen**, **CSV exportieren** (nur die gefilterten Fälle, Excel-tauglich).
- **NEU:** Fälle, die seit dem letzten Besuch hinzugekommen sind, sind markiert und mit „Nur neu“ filterbar (wird nur im Browser gespeichert).
- `/` springt in die Suche.

## Kandidaten-Abgleich (Montag und Donnerstag)

Die Fälle im Dashboard sind manuell geprüft (Quellen im Volltext) und werden **nicht** automatisch veröffentlicht. Eine GitHub Action (`.github/workflows/wochen-kandidaten.yml`) sammelt jeden Montag und Donnerstag um 06:00 UTC (manuell auch über *Actions → Wochen-Kandidaten → Run workflow*) Schlagzeilen der letzten 5 Tage aus öffentlichen Feeds (Google-News-RSS für AT/DE/CH, heise security) und legt daraus ein Issue **„Kandidaten TT.MM.JJJJ (KW nn)“** an (Label `kandidaten`). Keine Treffer: kein Issue. Fallen alle Quellen aus, schlägt der Lauf fehl und GitHub meldet es; bei Teilausfall steht ein Hinweis im Issue.

- Skript: `tools/kandidaten.py` (nur Python-Standardbibliothek), lokal: `python tools/kandidaten.py --days 5 --out kandidaten.md`
- Die Liste ist ungeprüft, nach Zahl der berichtenden Medien sortiert und kann Nicht-DACH-Meldungen enthalten. Links führen über Google News zur Originalquelle.
- Dashboard, Fallzahlen und „Stand“ ändern sich erst nach Prüfung und Freigabe.