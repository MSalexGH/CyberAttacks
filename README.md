# CyberAttacks

Lagebilder und Dashboards zu Cyber-Angriffen.

## Inhalt

| Projekt | Live | Beschreibung |
|---|---|---|
| DACH · Dezember 2026 | https://msalexgh.github.io/CyberAttacks/dach/ | Interaktives Dashboard (DE/EN, Hell/Dunkel, Zoom, Filter, Detailansicht, Direktlinks, CSV-Export, Grafik-Download), 62 Fälle, Länderwertung |
| EU · Dezember 2026 | https://msalexgh.github.io/CyberAttacks/eu/ | Europakarte mit belegten Vorfällen in der EU, Umschalter DACH/EU in der oberen Leiste, Filter nach Status, Land und Zeitraum, Länderwertung |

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

## Automatische Aktualisierung (alle 3 Tage)

Eine GitHub Action (`.github/workflows/auto-update.yml`) läuft alle 3 Tage um 05:00 UTC (manuell auch über *Actions → Auto-Update → Run workflow*). Sie sammelt Schlagzeilen der letzten 5 Tage aus öffentlichen Feeds (Google News und Bing News für AT/DE/CH, heise security), prüft sie automatisch und veröffentlicht bestandene Fälle direkt.

Ein Fall wird nur übernommen, wenn alle Prüfungen bestehen (`tools/auto_update.py`):

1. Der Firmenname steht in den Schlagzeilen von mindestens 3 verschiedenen Medien.
2. Mindestens 3 Artikel von 3 verschiedenen Domains sind abrufbar, nennen den Namen weit vorn im Text und enthalten einen Angriffsbegriff.
3. Das Land (AT/DE/CH) ergibt sich eindeutig aus den Artikeltexten; das Ausland überwiegt in der Umgebung des Namens nicht.
4. Der Fall steht weder im Dashboard noch bereits in `dach/auto.json`.

Danach läuft die Prüfschranke `tools/check.py` (Datenformat, Quellen, Dubletten, Unversehrtheit von `dach/index.html`). Schlägt sie fehl, wird nichts veröffentlicht und der Lauf meldet einen Fehler.

- **Ergebnis:** `dach/auto.json` (automatisch erfasst) und `dach/data.json` (Gesamtstand für die App). Das Dashboard zeigt die automatischen Fälle im eigenen Abschnitt **„Automatisch erfasst“**, klar als nicht manuell geprüft gekennzeichnet. Sie zählen nicht in Kennzahlen, Karte und Länderwertung.
- **Manuell geprüfte Fälle** (Quellen im Volltext) und Poster ändern sich nur nach Prüfung und Freigabe; wird ein automatischer Fall dort aufgenommen, entfällt er aus `auto.json`. Einträge älter als 120 Tage werden entfernt.
- Skripte (nur Python-Standardbibliothek): `python tools/auto_update.py --dry-run`, `python tools/export_data.py`, `python tools/check.py`; `tools/kandidaten.py` bleibt als reine Schlagzeilenliste.

## App-Modus

Die Seite kennt `?app=1&theme=dark|light&lang=de|en`: Kopfleiste ausgeblendet, Hell/Dunkel und Sprache werden von außen gesetzt (Android-App). Das gilt auch für `eu/`; der Umschalter DACH/EU erscheint dann unter der Überschrift.

## EU-Karte

- `eu/data.json` enthält die Fälle außerhalb von Deutschland und Österreich (EU-27); `eu/index.html` ist daraus erzeugt. Deutschland und Österreich liest die Seite zur Laufzeit aus `dach/data.json`, die Schweiz ist nicht EU und fehlt.
- Neu bauen nach Änderungen an Daten oder Vorlage: `python tools/eu_seite_bauen.py` (benötigt `tools/eu_karte.json`, Kartengeometrie aus Natural Earth, erzeugt mit `python tools/eu_karte_bauen.py`, braucht `shapely`).
- Die EU-Fälle in `eu/data.json` sind aus öffentlichen Quellen recherchiert. Zusätzlich erfasst `tools/eu_auto_update.py` im 3-Tage-Lauf neue Meldungen nach `eu/auto.json` (mindestens drei Domains nennen denselben Namen, eindeutiger EU-Staat); die Seite zeigt sie getrennt als „Automatisch erfasst“.
- Die Seite bietet Detailansicht (Direktlink `#e45`), Zeitleiste, Filter nach Status, Land, Zeitraum und Art, CSV-Export und Teilen der Ansicht.
