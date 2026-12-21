#!/usr/bin/env python3
"""Erzeugt dach/data.json (Gesamtstand für die App) aus dach/index.html und dach/auto.json.

Die manuell geprüften Fälle werden aus den Karten des Dashboards gelesen, die automatisch
erfassten aus auto.json. Aufruf: python tools/export_data.py [--check]
Mit --check wird nichts geschrieben, sondern geprüft, ob data.json aktuell ist (Exit 1 sonst).
"""
import argparse
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "dach" / "index.html"
AUTO = ROOT / "dach" / "auto.json"
OUT = ROOT / "dach" / "data.json"


def text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def geprueft(page):
    faelle = []
    for m in re.finditer(r'<article class="case[^"]*" id="c(\d+)"([^>]*)>(.*?)</article>', page, re.S):
        fid, attrs, body = m.group(1), m.group(2), m.group(3)
        a = dict(re.findall(r'data-([a-z]+)="([^"]*)"', attrs))
        h3 = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.S)
        meta = re.search(r'<div class="meta">(.*?)</div>', body, re.S)
        p = re.search(r"<p[^>]*>(.*?)</p>", body, re.S)
        tags = [text(t) for t in re.findall(r'<span class="tg[^"]*"[^>]*>(.*?)</span>', body, re.S)]
        quellen = re.findall(r'<li><a href="(https?://[^"]+)"', body)
        faelle.append({
            "id": int(fid),
            "name": text(h3.group(1)) if h3 else "",
            "land": a.get("land", ""),
            "status": a.get("st", ""),
            "datum": a.get("datum", ""),
            "meta": text(meta.group(1)) if meta else "",
            "text": text(p.group(1)) if p else "",
            "ki": a.get("ki") == "1",
            "dienstleister": a.get("lk") == "1",
            "marken": tags,
            "quellen": quellen,
        })
    return faelle


def bauen():
    page = INDEX.read_text(encoding="utf-8")
    stand = re.search(r"STAND:\s*([^<]+)", page)
    auto = {"faelle": [], "stand": None}
    if AUTO.exists():
        auto = json.loads(AUTO.read_text(encoding="utf-8"))
    return {
        "version": 1,
        "quelle": "https://msalexgh.github.io/CyberAttacks/dach/",
        "geprueftStand": stand.group(1).strip() if stand else "",
        "autoStand": auto.get("stand"),
        "geprueft": geprueft(page),
        "automatisch": auto["faelle"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    data = bauen()
    neu = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        alt = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if alt != neu:
            print("dach/data.json ist nicht aktuell", file=sys.stderr)
            return 1
        print("dach/data.json aktuell")
        return 0
    OUT.write_text(neu, encoding="utf-8")
    print(f"data.json: {len(data['geprueft'])} geprüft, {len(data['automatisch'])} automatisch")
    return 0


if __name__ == "__main__":
    sys.exit(main())
