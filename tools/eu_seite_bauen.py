#!/usr/bin/env python3
"""Setzt die Europa-Ansicht (tools/eu_vorlage.html, tools/eu_karte.json, eu/data.json) in index.html ein.

Ersetzt nur die Bereiche zwischen den Markierungen /*EU-CSS*/ und <!--EU-ANSICHT-->.
Aufruf: python tools/eu_seite_bauen.py
"""
import json
import re
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
SEITE = WURZEL / "index.html"
DACH_DATEN = WURZEL / "dach" / "data.json"
VORLAGE = WURZEL / "tools" / "eu_vorlage.html"
KARTE = WURZEL / "tools" / "eu_karte.json"
EU_DATEN = WURZEL / "eu" / "data.json"


def sicher(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def einsetzen(seite, anfang, ende, inhalt):
    muster = re.escape(anfang) + r".*?" + re.escape(ende)
    neu, n = re.subn(muster, lambda _: anfang + "\n" + inhalt + ende, seite, flags=re.S)
    if n != 1:
        sys.exit(f"index.html: Markierung {anfang} nicht genau einmal vorhanden.")
    return neu


def main():
    seite = SEITE.read_text(encoding="utf-8")
    css, koerper = VORLAGE.read_text(encoding="utf-8").split("<!--KOERPER-->\n", 1)

    eu = json.loads(EU_DATEN.read_text(encoding="utf-8"))
    dach = json.loads(DACH_DATEN.read_text(encoding="utf-8"))
    kurz = [{"id": f["id"], "land": f["land"], "status": f["status"], "datum": f["datum"]}
            for f in dach.get("geprueft", [])]
    karte = json.loads(KARTE.read_text(encoding="utf-8"))
    koerper = (koerper.replace("@@KARTE@@", sicher(karte))
               .replace("@@EU@@", sicher(eu))
               .replace("@@DACH@@", sicher(kurz)))

    seite = einsetzen(seite, "/*EU-CSS*/", "/*/EU-CSS*/", css)
    seite = einsetzen(seite, "<!--EU-ANSICHT-->", "<!--/EU-ANSICHT-->", koerper)
    SEITE.write_text(seite, encoding="utf-8", newline="\n")
    print("OK index.html", round(SEITE.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
