#!/usr/bin/env python3
"""Prüfschranke vor jeder automatischen Veröffentlichung.

Prüft dach/auto.json und dach/data.json. Exit 0 = alles in Ordnung, Exit 1 = nicht veröffentlichen.
Aufruf: python tools/check.py
"""
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import auto_update as au  # noqa: E402
import eu_auto_update as eu  # noqa: E402
import export_data as ex  # noqa: E402

ROOT = ex.ROOT
fehler = []


def fail(msg):
    fehler.append(msg)


def main():
    page = ex.INDEX.read_text(encoding="utf-8")
    n_artikel = len(re.findall(r'<article class="case', page))
    if n_artikel < 62:
        fail(f"index.html enthält nur {n_artikel} Fälle (erwartet mindestens 62)")

    try:
        diff = subprocess.run(
            ["git", "-C", str(ROOT), "diff", "--quiet", "--", "index.html", "dach/poster", "eu/data.json"],
            capture_output=True,
        )
        if diff.returncode not in (0, 1):
            pass
        elif diff.returncode == 1 and "--erlaube-index" not in sys.argv:
            fail("Geprüfte Dateien (index.html, dach/poster, eu/data.json) wurden im Lauf verändert")
    except FileNotFoundError:
        pass

    try:
        auto = json.loads(ex.AUTO.read_text(encoding="utf-8")) if ex.AUTO.exists() else {"faelle": []}
    except ValueError as exc:
        fail(f"auto.json ist kein gültiges JSON: {exc}")
        auto = {"faelle": []}

    qs = " ".join(re.findall(r'data-q="([^"]*)"', page)).lower()
    ids, keys = set(), set()
    faelle = auto.get("faelle", [])
    if len(faelle) > 3000:
        fail("auto.json enthält mehr als 3000 Fälle")
    for f in faelle:
        n = f.get("name", "")
        pre = f"{n or '?'}: "
        if not isinstance(n, str) or not (3 <= len(n) <= 60):
            fail(pre + "Name fehlt oder hat unplausible Länge")
            continue
        if n.lower() in au.GENERISCH or (len(n.split()) == 1 and au.GENERISCH_ENDUNG.search(n)):
            fail(pre + "Name ist ein Sammelbegriff")
        if f.get("land") not in ("AT", "DE", "CH"):
            fail(pre + "Land ungültig")
        if au.im_ausland(n):
            fail(pre + "Firma mit Sitz außerhalb von DACH")
        if au.ohne_beiwort(n.split()) != n.split():
            fail(pre + "Name beginnt mit einer Berufsbezeichnung")
        if f.get("bestaetigt") and f.get("beleg") not in f.get("quellen", []):
            fail(pre + "bestätigt ohne Beleg-Link in den Quellen")
        try:
            d = dt.date.fromisoformat(f.get("datum", ""))
            if d > dt.date.today() + dt.timedelta(days=1) or d < dt.date.today() - dt.timedelta(days=810):
                fail(pre + "Datum unplausibel")
        except ValueError:
            fail(pre + "Datum ungültig")
        q = f.get("quellen", [])
        doms = {au.domain(u) for u in q if isinstance(u, str) and u.startswith("https://")}
        if len(doms) < 3:
            fail(pre + "weniger als 3 https-Quellen verschiedener Domains")
        if f.get("id") in ids:
            fail(pre + "doppelte ID")
        ids.add(f.get("id"))
        k = au.schluessel(n)
        if any(au.gleicher_name(n, x) for x in keys):
            fail(pre + "doppelter Name")
        keys.add(k)
        if re.search(r"(?<![a-z0-9äöüß])" + re.escape(k) + r"(?![a-z0-9äöüß])", qs):
            fail(pre + "steht schon im geprüften Dashboard")
        if not isinstance(f.get("medien"), int) or f["medien"] < 3:
            fail(pre + "weniger als 3 Medien")
        if not f.get("art"):
            fail(pre + "Art fehlt")

    ex_eu = ROOT / "eu" / "auto.json"
    try:
        eu_auto = json.loads(ex_eu.read_text(encoding="utf-8")) if ex_eu.exists() else {"faelle": []}
    except ValueError as exc:
        fail(f"eu/auto.json ist kein gültiges JSON: {exc}")
        eu_auto = {"faelle": []}
    eu_namen = set()
    for f in eu_auto.get("faelle", []):
        n = f.get("name", "")
        pre = f"EU {n or '?'}: "
        if not isinstance(n, str) or not (4 <= len(n) <= 60) or not eu.name_plausibel(n):
            fail(pre + "Name unplausibel")
            continue
        if f.get("land") not in eu.LAENDER:
            fail(pre + "Land ungültig")
        try:
            d = dt.date.fromisoformat(f.get("datum", ""))
            if d > dt.date.today() + dt.timedelta(days=1) or d < dt.date.today() - dt.timedelta(days=810):
                fail(pre + "Datum unplausibel")
        except ValueError:
            fail(pre + "Datum ungültig")
        doms = {au.domain(u) for u in f.get("quellen", []) if isinstance(u, str) and u.startswith("http")}
        if len(doms) < 3:
            fail(pre + "weniger als 3 Quellen verschiedener Domains")
        if au.schluessel(n) in eu_namen:
            fail(pre + "doppelter Name")
        if f.get("bestaetigt") and f.get("beleg") not in f.get("quellen", []):
            fail(pre + "bestätigt ohne Beleg-Link in den Quellen")
        eu_namen.add(au.schluessel(n))

    data = ex.bauen()
    if len(data["geprueft"]) != n_artikel:
        fail("data.json: Zahl der geprüften Fälle passt nicht zu index.html")
    for g in data["geprueft"]:
        if g["status"] not in ("conf", "part", "claim") or not g["quellen"] or g["land"] not in ("AT", "DE", "CH"):
            fail(f"geprüfter Fall {g['id']} unvollständig")

    if fehler:
        print("PRÜFUNG NICHT BESTANDEN:")
        for m in fehler:
            print(" -", m)
        return 1
    print(f"Prüfung bestanden: {n_artikel} geprüfte Fälle, {len(faelle)} automatisch erfasste Fälle.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
