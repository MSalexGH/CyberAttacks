#!/usr/bin/env python3
"""Erzeugt die Laendergeometrie fuer die EU-Karte (tools/eu_karte.json).

Quelle: Natural Earth ueber das npm-Paket world-atlas (gemeinfrei).
Projektion: Lambert flaechentreu azimutal (Europa), Ausschnitt von Irland/Portugal bis Zypern/Finnland.
Aufruf: python tools/eu_karte_bauen.py [--topo pfad/zur/countries-50m.json]
"""
import argparse
import json
import math
import sys
import urllib.request
from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, box, shape
from shapely.ops import unary_union

URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-50m.json"
RAUM = Path(__file__).resolve().parent
AUSGABE = RAUM / "eu_karte.json"

EU = {
    "Austria": "AT", "Belgium": "BE", "Bulgaria": "BG", "Croatia": "HR", "Cyprus": "CY",
    "Czechia": "CZ", "Denmark": "DK", "Estonia": "EE", "Finland": "FI", "France": "FR",
    "Germany": "DE", "Greece": "GR", "Hungary": "HU", "Ireland": "IE", "Italy": "IT",
    "Latvia": "LV", "Lithuania": "LT", "Luxembourg": "LU", "Malta": "MT", "Netherlands": "NL",
    "Poland": "PL", "Portugal": "PT", "Romania": "RO", "Slovakia": "SK", "Slovenia": "SI",
    "Spain": "ES", "Sweden": "SE",
}
NAMEN = {
    "AT": ("Österreich", "Austria"), "BE": ("Belgien", "Belgium"), "BG": ("Bulgarien", "Bulgaria"),
    "HR": ("Kroatien", "Croatia"), "CY": ("Zypern", "Cyprus"), "CZ": ("Tschechien", "Czechia"),
    "DK": ("Dänemark", "Denmark"), "EE": ("Estland", "Estonia"), "FI": ("Finnland", "Finland"),
    "FR": ("Frankreich", "France"), "DE": ("Deutschland", "Germany"), "GR": ("Griechenland", "Greece"),
    "HU": ("Ungarn", "Hungary"), "IE": ("Irland", "Ireland"), "IT": ("Italien", "Italy"),
    "LV": ("Lettland", "Latvia"), "LT": ("Litauen", "Lithuania"), "LU": ("Luxemburg", "Luxembourg"),
    "MT": ("Malta", "Malta"), "NL": ("Niederlande", "Netherlands"), "PL": ("Polen", "Poland"),
    "PT": ("Portugal", "Portugal"), "RO": ("Rumänien", "Romania"), "SK": ("Slowakei", "Slovakia"),
    "SI": ("Slowenien", "Slovenia"), "ES": ("Spanien", "Spain"), "SE": ("Schweden", "Sweden"),
}
LON0, LAT0 = 10.0, 52.0
VORAUSWAHL = box(-40.0, 10.0, 90.0, 83.0)
BREITE = 1000.0
TOLERANZ = 0.55


def laden(pfad):
    if pfad:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    cache = Path.home() / "AppData" / "Local" / "Temp" / "eu_c50.json"
    if not cache.exists():
        with urllib.request.urlopen(URL, timeout=60) as r:
            cache.write_bytes(r.read())
    return json.loads(cache.read_text(encoding="utf-8"))


def bogen_dekodieren(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    alle = []
    for bogen in topo["arcs"]:
        x = y = 0
        pkte = []
        for dx, dy in bogen:
            x += dx
            y += dy
            pkte.append((x * sx + tx, y * sy + ty))
        alle.append(pkte)
    return alle


def ring(topo_bogen, indizes):
    pkte = []
    for i in indizes:
        teil = topo_bogen[i] if i >= 0 else topo_bogen[~i][::-1]
        pkte.extend(teil if not pkte else teil[1:])
    return pkte


def geometrie(g, bogen):
    if g["type"] == "Polygon":
        polys = [g["arcs"]]
    elif g["type"] == "MultiPolygon":
        polys = g["arcs"]
    else:
        return None
    out = []
    for p in polys:
        ringe = [ring(bogen, r) for r in p]
        if len(ringe[0]) < 4:
            continue
        pg = Polygon(ringe[0], [r for r in ringe[1:] if len(r) >= 4])
        if not pg.is_valid:
            pg = pg.buffer(0)
        out.append(pg)
    return unary_union(out) if out else None


def laea(lon, lat):
    l = math.radians(lon - LON0)
    f = math.radians(lat)
    f0 = math.radians(LAT0)
    k = math.sqrt(2 / (1 + math.sin(f0) * math.sin(f) + math.cos(f0) * math.cos(f) * math.cos(l)))
    return k * math.cos(f) * math.sin(l), k * (math.cos(f0) * math.sin(f) - math.sin(f0) * math.cos(f) * math.cos(l))


def teile(geo):
    if geo.is_empty:
        return []
    if isinstance(geo, Polygon):
        return [geo]
    if isinstance(geo, MultiPolygon):
        return list(geo.geoms)
    return [g for g in getattr(geo, "geoms", []) if isinstance(g, Polygon)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topo")
    a = ap.parse_args()
    topo = laden(a.topo)
    bogen = bogen_dekodieren(topo)
    laender = {}
    for g in topo["objects"]["countries"]["geometries"]:
        name = g["properties"]["name"]
        geo = geometrie(g, bogen)
        if geo is None:
            continue
        geo = geo.intersection(VORAUSWAHL)
        geo = unary_union([p for p in teile(geo) if p.bounds[1] < 72.0] or [Polygon()])
        if geo.is_empty:
            continue
        key = "Cyprus" if name == "N. Cyprus" else name
        laender[key] = unary_union([laender[key], geo]) if key in laender else geo

    proj = {}
    for name, geo in laender.items():
        out = []
        for p in teile(geo):
            ext = [laea(x, y) for x, y in p.exterior.coords]
            ints = [[laea(x, y) for x, y in r.coords] for r in p.interiors]
            out.append(Polygon(ext, ints))
        proj[name] = unary_union(out)

    rand = [laea(-10.8, 52.0), laea(-10.0, 38.0), laea(34.9, 35.0), laea(32.0, 62.0), laea(31.7, 70.0),
            laea(20.0, 70.3), laea(25.0, 33.2), laea(14.0, 33.2), laea(36.6, 36.0)]
    rect = box(min(p[0] for p in rand) - 0.01, min(p[1] for p in rand) - 0.01,
               max(p[0] for p in rand) + 0.01, max(p[1] for p in rand) + 0.01)
    proj = {n: g.intersection(rect) for n, g in proj.items()}
    proj = {n: g for n, g in proj.items() if not g.is_empty}

    xs, ys = [], []
    for geo in proj.values():
        x0, y0, x1, y1 = geo.bounds
        xs += [x0, x1]
        ys += [y0, y1]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    s = BREITE / (maxx - minx)
    hoehe = (maxy - miny) * s

    def pt(p):
        return round((p[0] - minx) * s, 1), round((maxy - p[1]) * s, 1)

    def pfad(geo, mini=3):
        teilstuecke = []
        for p in teile((geo.simplify(TOLERANZ / s if mini > 1 else TOLERANZ / s / 6, preserve_topology=True))):
            if p.area * s * s < mini:
                continue
            for r in [p.exterior] + list(p.interiors):
                c = [pt(q) for q in r.coords][:-1]
                if len(c) < 3:
                    continue
                teilstuecke.append("M" + "L".join(f"{x:g} {y:g}" for x, y in c) + "Z")
        return "".join(teilstuecke)

    liste = []
    for name, geo in sorted(proj.items()):
        iso = EU.get(name)
        d = pfad(geo, 0.2 if iso else 3)
        if not d:
            continue
        gross = max(teile(geo), key=lambda p: p.area)
        rp = gross.representative_point()
        lx, ly = pt((rp.x, rp.y))
        eintrag = {"n": name, "d": d, "lx": lx, "ly": ly}
        if iso:
            eintrag.update({"c": iso, "de": NAMEN[iso][0], "en": NAMEN[iso][1]})
        liste.append(eintrag)

    fehlt = sorted(set(EU) - {e["n"] for e in liste})
    if fehlt:
        print("FEHLT:", fehlt, file=sys.stderr)
        sys.exit(1)

    AUSGABE.write_text(json.dumps({
        "w": round(BREITE, 1), "h": round(hoehe, 1),
        "proj": {"lat0": LAT0, "lon0": LON0, "s": s, "ox": -minx * s, "oy": maxy * s},
        "laender": liste,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("OK", len(liste), "Laender,", round(AUSGABE.stat().st_size / 1024), "KB, Hoehe", round(hoehe))


if __name__ == "__main__":
    main()
