# CyberAttacks

Lagebilder und Dashboards zu Cyber-Angriffen.

## Vorschau

![Vorschau: Lageüberblick und Übersichtsposter](docs/vorschau.png)

Bildschirmfotos der Seiten am PC.

## Inhalt

**Eine Seite:** https://msalexgh.github.io/CyberAttacks/ – oben im Menü zwischen **DACH** und **Europa** umschalten, ohne Seitenwechsel.

| Ansicht | Inhalt |
|---|---|
| DACH | 77 geprüfte Fälle, Karte, Länderwertung, Zeitleiste, Filter, Detailansicht, CSV-Export, Grafik-Download (DE/EN, Hell/Dunkel, Zoom) |
| Europa (EU-27) | Europakarte, Fälle außerhalb von Deutschland und Österreich, Zeitleiste, Filter nach Status, Land, Zeitraum und Art, Detailansicht, CSV-Export, Länderwertung |

Direktlinks: `…/?v=eu` öffnet die Europa-Ansicht. Die früheren Adressen `…/dach/` und `…/eu/` leiten weiter (installierte App, geteilte Links).

Grafiken (PNG/PDF/HTML) liegen unter `dach/poster/`:
- `dach-dezember-2026-uebersicht-16x9` – Übersicht im 16:9-Format
- `dach-dezember-2026-detail-querformat` – Detailansicht im Querformat
- `dach-dezember-2026-hochformat-a4` – Übersicht im Hochformat (A4)

Die Grafiken lassen sich auch direkt im Dashboard über die Schaltfläche „Grafik“ laden.

Stand der DACH-Auswertung: 28.12.2026 (Update: 14 neue Fälle; Zeitraum 1.–27.12.2026). Alle Angaben stützen sich auf öffentliche, je Fall verlinkte Quellen.

## Bedienung des Dashboards

- **Firmenname anklicken** öffnet die Detailansicht (Status, Beschreibung, alle Quellen, ähnliche Fälle filtern, Link kopieren, auf der Karte zeigen). Mit den Pfeiltasten oder „Zurück/Weiter“ blättert man durch die gefilterten Fälle, `Esc` schließt.
- **Direktlinks:** `…/#c50` öffnet Fall 50. Die Filteransicht steckt in der Adresse (`?l=AT&s=conf&q=wien`), „Ansicht teilen“ kopiert sie.
- **Klick auf Gruppen- oder Dienstleister-Marke** filtert auf alle Fälle dazu, **Klick auf eine Länderzeile** in der Länderwertung auf dieses Land.
- **Kompakt**, **Quellen aufklappen**, **CSV exportieren** (nur die gefilterten Fälle, Excel-tauglich).
- **NEU:** Fälle, die seit dem letzten Besuch hinzugekommen sind, sind markiert und mit „Nur neu“ filterbar (wird nur im Browser gespeichert).
- `/` springt in die Suche.
- **Monat** (Archiv) und **Branche** lassen sich in der Filterleiste wählen; die Monatsliste wächst mit neuen Fällen.
- Die Sortierung **„Name A–Z“** ordnet nach Namen.

## Automatische Aktualisierung (mehrmals täglich)

Eine GitHub Action (`.github/workflows/auto-update.yml`) ist viermal täglich geplant (01:23, 07:23, 13:23, 19:23 UTC; GitHub startet geplante Läufe oft um Stunden verspätet; manuell auch über *Actions → Auto-Update → Run workflow*). Die Seite zeigt unter dem Stand, wann die Automatik zuletzt erfolgreich geprüft hat. Sie sammelt Schlagzeilen der letzten 5 Tage aus öffentlichen Feeds (Google News und Bing News für AT/DE/CH, heise security), prüft sie automatisch und veröffentlicht bestandene Fälle direkt.

Ein Fall wird nur übernommen, wenn alle Prüfungen bestehen (`tools/auto_update.py`):

1. Der Firmenname steht in den Schlagzeilen von mindestens 3 verschiedenen Medien.
2. Mindestens 3 Artikel von 3 verschiedenen Domains sind abrufbar, nennen den Namen weit vorn im Text und enthalten einen Angriffsbegriff.
3. Das Land (AT/DE/CH) ergibt sich eindeutig aus den Artikeltexten; das Ausland überwiegt in der Umgebung des Namens nicht.
4. Der Fall steht weder im Dashboard noch bereits in `dach/auto.json`.

Danach läuft die Prüfschranke `tools/check.py` (Datenformat, Quellen, Dubletten, Unversehrtheit von `index.html`). Schlägt sie fehl, wird nichts veröffentlicht und der Lauf meldet einen Fehler.

### Bestätigung, Beleg und Hinweis

- Ein automatischer Fall gilt als **„Bestätigt laut Quelle“**, wenn Artikel von mindestens zwei Domains beim Namen des Betroffenen eine Bestätigung oder Mitteilung nennen (`tools/beleg.py`). Das ist eine automatische Texterkennung, keine redaktionelle Prüfung. Sonst steht er als „Unbestätigt“ in der Liste und wird bis zu 30 Tage lang erneut geprüft.
- Jeder automatische Fall zeigt einen Link auf seine Quelle (bei bestätigten Fällen: den Beleg).
- Die Seite weist oben auf neu bestätigte Fälle hin, mit Quellen-Link, bis man **„Ausblenden“** wählt. Der Stand wird nur im Browser gemerkt; beim ersten Besuch erscheinen die Fälle der letzten 3 Tage.

- **Ergebnis:** `dach/auto.json` (automatisch erfasst) und `dach/data.json` (Gesamtstand für die App). Die automatischen Fälle stehen in der Fall-Liste im Abschnitt **„Automatisch erfasst“** mit eigenem Status, sind durchsuch- und filterbar und klar als nicht redaktionell geprüft gekennzeichnet. Sie zählen nicht in Kennzahlen, Karte und Länderwertung.
- **Manuell geprüfte Fälle** (Quellen im Volltext) und Poster ändern sich nur nach Prüfung und Freigabe; wird ein automatischer Fall dort aufgenommen, entfällt er aus `auto.json`. Einträge bleiben für das Monatsarchiv rund zwei Jahre erhalten.
- Skripte (nur Python-Standardbibliothek): `python tools/auto_update.py --dry-run`, `python tools/export_data.py`, `python tools/check.py`; `tools/kandidaten.py` bleibt als reine Schlagzeilenliste.

## App-Modus

Die Seite kennt `?app=1&theme=dark|light&lang=de|en`: Kopfleiste ausgeblendet, Hell/Dunkel und Sprache werden von außen gesetzt (Android-App). Der Umschalter DACH/Europa erscheint dann unter der Überschrift.

## Europa-Ansicht

- `eu/data.json` enthält die Fälle außerhalb von Deutschland und Österreich (EU-27). Deutschland und Österreich liest die Seite aus `dach/data.json`, die Schweiz ist nicht EU und fehlt dort.
- `python tools/eu_seite_bauen.py` setzt die Ansicht aus `tools/eu_vorlage.html`, `tools/eu_karte.json` und `eu/data.json` in `index.html` ein (nach Änderungen an Daten oder Vorlage ausführen). Die Kartengeometrie (Natural Earth) erzeugt `python tools/eu_karte_bauen.py` (braucht `shapely`).
- Die Fälle in `eu/data.json` sind aus öffentlichen Quellen recherchiert. Zusätzlich erfasst `tools/eu_auto_update.py` im Lauf der Automatik neue Meldungen nach `eu/auto.json` (mindestens drei Domains nennen denselben Namen, eindeutiger EU-Staat); die Seite führt sie in der Liste mit dem Status „Automatisch geprüft“.
