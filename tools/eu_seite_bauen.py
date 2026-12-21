#!/usr/bin/env python3
"""Baut eu/index.html aus der DACH-Seite (Kopf, Schriften, Formate), tools/eu_vorlage.html,
tools/eu_karte.json und eu/data.json.

Aufruf: python tools/eu_seite_bauen.py
"""
import json
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
DACH = WURZEL / "dach" / "index.html"
DACH_DATEN = WURZEL / "dach" / "data.json"
VORLAGE = WURZEL / "tools" / "eu_vorlage.html"
KARTE = WURZEL / "tools" / "eu_karte.json"
EU_DATEN = WURZEL / "eu" / "data.json"
AUSGABE = WURZEL / "eu" / "index.html"

ENDE_KOPF = "\n</style>\n</head>\n<body>\n"
TITEL_ALT = "<title>Cyber-Angriffe in DACH · Dezember 2026 · Lageüberblick</title>"
TITEL_NEU = "<title>Cyber-Angriffe in der EU · Dezember 2026 · Lageüberblick</title>"


def sicher(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def main():
    dach = DACH.read_text(encoding="utf-8")
    if ENDE_KOPF not in dach or TITEL_ALT not in dach:
        sys.exit("DACH-Seite hat nicht die erwartete Struktur (Kopf/Titel).")
    kopf = dach.split(ENDE_KOPF, 1)[0].replace(TITEL_ALT, TITEL_NEU)
    css, koerper = VORLAGE.read_text(encoding="utf-8").split("<!--KOERPER-->\n", 1)

    eu = json.loads(EU_DATEN.read_text(encoding="utf-8"))
    dach_daten = json.loads(DACH_DATEN.read_text(encoding="utf-8"))
    kurz = [{"id": f["id"], "land": f["land"], "status": f["status"], "datum": f["datum"]}
            for f in dach_daten.get("geprueft", [])]
    karte = json.loads(KARTE.read_text(encoding="utf-8"))

    koerper = (koerper.replace("@@KARTE@@", sicher(karte))
               .replace("@@EU@@", sicher(eu))
               .replace("@@DACH@@", sicher(kurz)))
    AUSGABE.write_text(kopf + "\n" + css + ENDE_KOPF + koerper, encoding="utf-8", newline="\n")
    print("OK", AUSGABE.relative_to(WURZEL), round(AUSGABE.stat().st_size / 1024), "KB")


if __name__ == "__main__":
    main()
