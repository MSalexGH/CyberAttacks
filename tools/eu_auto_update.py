#!/usr/bin/env python3
"""Erfasst neue Vorfälle in EU-Staaten (ohne DE/AT, die laufen über die DACH-Seite) in eu/auto.json.

Übernommen wird nur, was mindestens drei verschiedene Domains mit demselben Namen und einem
Angriffsbegriff belegen und was sich eindeutig einem EU-Staat zuordnen lässt.
Aufruf: python tools/eu_auto_update.py [--days 5] [--dry-run] [--report eu-report.md]
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import time
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import auto_update as au  # noqa: E402
import beleg  # noqa: E402
import kandidaten as k  # noqa: E402

ROOT = k.ROOT
DATEN = ROOT / "eu" / "data.json"
AUTO = ROOT / "eu" / "auto.json"

# ISO-Code: Ländername, Eigenschaftswort, Städte
LAENDER = {
    "BE": "Belgium Belgian Brussels Antwerp Ghent",
    "BG": "Bulgaria Bulgarian Sofia Plovdiv",
    "HR": "Croatia Croatian Zagreb",
    "CY": "Cyprus Cypriot Nicosia",
    "CZ": "Czechia Czech Prague Brno",
    "DK": "Denmark Danish Copenhagen Aarhus",
    "EE": "Estonia Estonian Tallinn",
    "FI": "Finland Finnish Helsinki",
    "FR": "France French Paris Lyon Marseille Toulouse",
    "GR": "Greece Greek Athens Thessaloniki",
    "HU": "Hungary Hungarian Budapest",
    "IE": "Ireland Irish Dublin",
    "IT": "Italy Italian Rome Milan Turin",
    "LV": "Latvia Latvian Riga",
    "LT": "Lithuania Lithuanian Vilnius",
    "LU": "Luxembourg Luxembourgish",
    "MT": "Malta Maltese Valletta",
    "NL": "Netherlands Dutch Amsterdam Rotterdam Hague",
    "PL": "Poland Polish Warsaw Krakow",
    "PT": "Portugal Portuguese Lisbon Porto",
    "RO": "Romania Romanian Bucharest",
    "SK": "Slovakia Slovak Bratislava",
    "SI": "Slovenia Slovenian Ljubljana",
    "ES": "Spain Spanish Madrid Barcelona",
    "SE": "Sweden Swedish Stockholm Gothenburg",
}
FREMD = (
    "US U.S. USA American Britain British UK London China Chinese Russia Russian Ukraine Ukrainian India Indian "
    "Japan Japanese Australia Australian Canada Canadian Israel Iran Korea Korean Switzerland Swiss Norway Norwegian "
    "Germany German Austria Austrian Turkey Brazil Mexico"
).split()
FEEDS = [
    ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
    ("The Record", "https://therecord.media/feed"),
]

ANGRIFF = re.compile(r"cyber[- ]?attack|cyber[- ]?incident|data[- ]breach|data[- ]leak|ransomware|hack(?:ed|ers|ing)?\b", re.I)
WORT = r"[A-ZÀ-Ž][A-Za-zÀ-ž0-9&.\-]*"
NAME = rf"{WORT}(?:\s+(?:(?:of|de|del|di|la|le)\s+)?{WORT}){{0,3}}"
MUSTER = [
    re.compile(rf"(?i:cyber[- ]?attack|ransomware attack|data breach|data leak|hack)\s+(?i:on|at|of|against|hits)\s+(?:the\s+)?(?P<n>{NAME})"),
    re.compile(rf"(?P<n>{NAME})\s+(?i:confirms?|discloses?|reports?|suffers?|says|warns|notifies|investigates?|hit by|hit with)\b"),
    re.compile(rf"(?P<n>{NAME})(?:'s|’s)?\s+(?i:data breach|data leak|cyber[- ]?attack|ransomware attack|hack)\b"),
]
ALLGEMEIN = set(
    "a an the new major massive hackers hacker cyberattack cyber data breach ransomware attack government ministry "
    "police company firm university hospital bank retailer telecom airline agency authority city council school "
    "officials state national european eu europe russian chinese iranian north korean french spanish dutch polish "
    "belgian italian swedish danish finnish irish greek czech romanian hungarian portuguese lithuanian latvian "
    "estonian slovak slovenian croatian bulgarian maltese cypriot luxembourg after over how why what this that more "
    "report reports update breaking exclusive service services system systems customers users tax health energy "
    "water post railway airport public digital online security it group giant largest top big on in at of and for "
    "with from by as is its their his her millions thousands personal hacktivists attackers criminals sensitive "
    "stolen exposed leaked january february march april may june july august september october november december "
    "monday tuesday wednesday thursday friday saturday sunday ai malware phishing botnet crypto dark web cloud "
    "software app apps mobile christmas holiday easter summer winter global world international libya libyan "
    "egypt morocco africa asia america arab gulf qatar saudi iraq syria pakistan bangladesh vietnam thailand "
    "indonesia malaysia philippines singapore taiwan nigeria kenya argentina chile colombia peru serbia albania "
    "moldova belarus iceland researchers researcher experts expert analysts victims gang group groups court "
    "prosecutors minister president parliament students patients clients members staff companies firms "
    "suspected interior foreign finance justice education defence defense alleged confirmed leaked second third "
    "local regional central federal supermarket chain platform website anonymous russia-linked".split()
) | {w.lower() for v in LAENDER.values() for w in v.split()} | {w.lower() for w in FREMD}


def wort(w):
    return re.compile(r"(?<![A-Za-z])" + re.escape(w) + r"(?![A-Za-z])")


LAND_RE = {land: [wort(w) for w in v.split()] for land, v in LAENDER.items()}
FREMD_RE = [wort(w) for w in FREMD]


def name_aus_titel(titel):
    if not ANGRIFF.search(titel):
        return None
    for m in (p.search(titel) for p in MUSTER):
        if not m:
            continue
        teile = m.group("n").strip(" .-").split()
        while teile and teile[0].lower().rstrip("'s’") in ALLGEMEIN:
            teile.pop(0)
        while teile and teile[-1].lower() in ALLGEMEIN:
            teile.pop()
        name = re.sub(r"(?:'s|’s)$", "", " ".join(teile))
        if len(name) >= 4 and name_plausibel(name):
            return name
    return None


def name_plausibel(name):
    teile = [t.lower() for t in name.split()]
    if not teile or all(t in ALLGEMEIN for t in teile):
        return False
    # Verben aus Überschriften ("Bank of Cyprus Restores ...") gehören zu keinem Namen
    if {"restores", "restored", "resumes", "recovers"} & set(teile):
        return False
    return not any(re.search(r"^(?:ai|a\.i\.)(?:-|$)|-(?:[a-z]+ed|driven|based|style|like|made)$", t) for t in teile)


def namensmuster(name):
    return re.compile(r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])", re.I)


def land_aus_texten(texte, name):
    nrx = namensmuster(name)
    punkte = {land: 0 for land in LAENDER}
    artikel = {land: 0 for land in LAENDER}
    fremd = 0
    for t in texte:
        fenster = " ".join(t[max(0, m.start() - 300): m.end() + 300] for m in list(nrx.finditer(t))[:10])
        for land, regs in LAND_RE.items():
            n = sum(min(len(rx.findall(fenster)), 4) for rx in regs)
            punkte[land] += n
            artikel[land] += 1 if n else 0
        fremd += sum(min(len(rx.findall(fenster)), 4) for rx in FREMD_RE) / 2
    rang = sorted(punkte.items(), key=lambda kv: -kv[1])
    (l1, s1), (_, s2) = rang[0], rang[1]
    if s1 < 4 or s1 < 2 * s2 or s1 <= fremd or artikel[l1] < 2:
        return None
    return l1


def art_aus_texten(texte):
    t = " ".join(texte).lower()
    if "ransomware" in t:
        return "Ransomware"
    if re.search(r"data[- ]breach|data[- ]leak|stolen data", t):
        return "Datenleck"
    if "ddos" in t:
        return "DDoS"
    return "Sonstiges"


def sammle(days):
    jobs = [(n, u, "feed") for n, u in FEEDS]
    for v in LAENDER.values():
        land = v.split()[0]
        for q in (f"{land} cyberattack", f"{land} data breach"):
            url = ("https://www.bing.com/news/search?q=" + urllib.parse.quote(q)
                   + "&format=rss&mkt=en-GB&qft=sortbydate%3d%221%22")
            jobs.append((f"Bing {q}", url, "bing"))
    items, ok = [], 0
    for name, url, art in jobs:
        try:
            raw = k.fetch(url)
            items += au.parse_bing(raw, "") if art == "bing" else k.parse(raw, name, "")
            ok += 1
        except Exception as exc:  # einzelne Quelle fällt aus
            print(f"Quelle ausgefallen: {name}: {type(exc).__name__}", file=sys.stderr)
    grenze = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    eindeutig = {i["link"]: i for i in items if not i["when"] or i["when"] >= grenze}
    return list(eindeutig.values()), ok, len(jobs)


def lade(pfad):
    try:
        d = json.loads(pfad.read_text(encoding="utf-8"))
        if isinstance(d.get("faelle"), list):
            return d
    except (OSError, ValueError):
        pass
    return {"version": 1, "faelle": []}


def schon_bekannt(name, bekannte):
    nrx = namensmuster(name)
    return any(nrx.search(b) or namensmuster(b.split(" (")[0]).search(name) for b in bekannte)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--max-new", type=int, default=6)
    ap.add_argument("--max-groups", type=int, default=25)
    ap.add_argument("--budget", type=int, default=10, help="Zeitbudget in Minuten")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", default="eu-report.md")
    args = ap.parse_args()

    items, ok, total = sammle(args.days)
    if ok == 0:
        print("Alle Quellen ausgefallen", file=sys.stderr)
        return 2

    gruppen = {}
    for it in items:
        n = name_aus_titel(it["title"])
        if n:
            gruppen.setdefault(au.schluessel(n), {"name": n, "items": []})["items"].append(it)
    for g in gruppen.values():
        nrx = namensmuster(g["name"])
        g["items"] += [i for i in items if i not in g["items"] and ANGRIFF.search(i["title"]) and nrx.search(i["title"])]

    geprueft = lade(DATEN)["faelle"]
    auto = lade(AUTO)
    bekannte = [f["name"] for f in geprueft] + [f["name"] for f in auto["faelle"]]
    links = {u.rstrip("/") for f in geprueft + auto["faelle"] for u in f.get("quellen", [])}

    kandidaten = sorted(
        (g for g in gruppen.values() if len({au.domain(i["link"]) for i in g["items"]}) >= 3),
        key=lambda g: -len({au.domain(i["link"]) for i in g["items"]}),
    )
    neu, protokoll = [], []
    ende = time.time() + args.budget * 60
    for g in kandidaten[: args.max_groups]:
        name = g["name"]
        if len(neu) >= args.max_new or time.time() > ende:
            break
        if schon_bekannt(name, bekannte):
            protokoll.append(f"- {name}: schon erfasst")
            continue
        nrx = namensmuster(name)
        domains, texte, quellen = set(), [], []
        for it in g["items"]:
            if len(domains) >= 5:
                break
            url = it["link"]
            d = au.domain(url)
            if d in domains:
                continue
            try:
                titel, text = au.artikel_text(url)
            except Exception:
                continue
            if not text or not nrx.search((titel or "") + " " + text[:2500]) or not ANGRIFF.search(text[:6000]):
                continue
            domains.add(d)
            texte.append(text[:20000])
            quellen.append(url)
        if len(domains) < 3:
            protokoll.append(f"- {name}: nur {len(domains)} prüfbare Quelle(n)")
            continue
        # Ein einzelnes Wort, das in den Artikeln auch klein geschrieben vorkommt, ist kein Eigenname
        if len(name.split()) == 1:
            klein = re.compile(r"(?<![A-Za-z])" + re.escape(name.lower()) + r"(?![A-Za-z])")
            if sum(len(klein.findall(t)) for t in texte) >= 3 and name != name.lower():
                protokoll.append(f"- {name}: gewöhnliches Wort, kein Name")
                continue
        if any(q.rstrip("/") in links for q in quellen):
            protokoll.append(f"- {name}: Quelle gehört zu einem erfassten Fall")
            continue
        land = land_aus_texten(texte, name)
        if not land:
            protokoll.append(f"- {name}: kein eindeutiger EU-Staat")
            continue
        wann = min((i["when"] for i in g["items"] if i["when"]), default=dt.datetime.now(dt.timezone.utc))
        link = beleg.waehle(name, list(zip(quellen, texte)))
        neu.append({
            "id": "a" + wann.strftime("%Y%m%d") + "-" + re.sub(r"[^a-z0-9]+", "-", au.schluessel(name))[:24].strip("-"),
            "name": name,
            "land": land,
            "datum": wann.date().isoformat(),
            "art": art_aus_texten(texte),
            "medien": len({au.domain(i["link"]) for i in g["items"]}),
            "schlagzeile": g["items"][0]["title"][:160],
            "quellen": list(dict.fromkeys(([link] if link else []) + quellen))[:5],
            "bestaetigt": bool(link),
            **({"beleg": link} if link else {}),
        })
        bekannte.append(name)
        protokoll.append(f"- {name}: [NEU] ({land}, {len(domains)} Quellen, {'bestätigt' if link else 'unbestätigt'})")

    # Unbestätigte Fälle der letzten 30 Tage erneut prüfen, auch mit neuen Artikeln
    aktualisiert = []
    for f in auto["faelle"]:
        if f.get("bestaetigt") or f["datum"] < (dt.date.today() - dt.timedelta(days=30)).isoformat() or time.time() > ende + 120:
            continue
        nrx = namensmuster(f["name"])
        neue_urls = [i["link"] for i in items if nrx.search(i["title"])][:4]
        if beleg.nachpruefen(f, neue_urls, au.artikel_text):
            aktualisiert.append(f["name"])
            protokoll.append(f"- {f['name']}: [BESTÄTIGT] {f['beleg']}")
        else:
            f.setdefault("bestaetigt", False)

    grenze = (dt.date.today() - dt.timedelta(days=800)).isoformat()
    behalten = [f for f in auto["faelle"]
                if f["datum"] >= grenze and not schon_bekannt(f["name"], [g["name"] for g in geprueft])]
    geaendert = bool(neu or aktualisiert) or len(behalten) != len(auto["faelle"]) or not AUTO.exists()
    auto["faelle"] = sorted(behalten + neu, key=lambda f: f["datum"], reverse=True)

    kopf = (f"EU-Lauf {dt.date.today():%d.%m.%Y}: {ok}/{total} Quellen erreichbar, {len(items)} Schlagzeilen, "
            f"{len(kandidaten)} Themen mit mindestens 3 Domains, {len(neu)} neu übernommen.")
    bericht = "\n".join([kopf, ""] + protokoll) + "\n"
    pathlib.Path(args.report).write_text(bericht, encoding="utf-8")
    print(bericht)
    if geaendert and not args.dry_run:
        auto["stand"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        AUTO.write_text(json.dumps(auto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
