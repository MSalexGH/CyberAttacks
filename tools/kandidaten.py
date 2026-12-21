#!/usr/bin/env python3
"""Sammelt Kandidaten für neue Cyberangriffe in DACH aus öffentlichen Feeds.

Schreibt nur einen Markdown-Bericht; das Dashboard wird nicht verändert.
Aufruf: python tools/kandidaten.py [--days 8] [--out kandidaten.md]
Exit 0 = Bericht geschrieben (Datei leer, wenn keine Treffer), Exit 2 = alle Quellen ausgefallen.
"""
import argparse
import datetime as dt
import email.utils
import html
import pathlib
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
DASHBOARD = ROOT / "dach" / "index.html"
UA = {"User-Agent": "Mozilla/5.0 (compatible; CyberAttacksDACH-Kandidaten/1.0)"}

QUERIES = ["Cyberangriff", "Hackerangriff", "Ransomware", "Datenleck", "Datendiebstahl", "Cyberattacke"]
REGIONS = {"AT": ("AT", "AT:de"), "DE": ("DE", "DE:de"), "CH": ("CH", "CH:de")}
FEEDS = [("heise security", "https://www.heise.de/security/feed.xml", None)]
KEYWORDS = re.compile(
    r"cyber|hacker|ransomware|erpress|datenleck|datendiebstahl|datenabfluss|"
    r"datenpanne|phishing|ddos|schadsoftware|trojaner|sicherheitsvorfall|it-angriff|lösegeld",
    re.I,
)


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse(xml_bytes, source, land):
    out = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        try:
            when = email.utils.parsedate_to_datetime(pub) if pub else None
        except (TypeError, ValueError):
            when = None
        pub_src = it.find("source")
        origin = pub_src.text.strip() if pub_src is not None and pub_src.text else source
        if title and link:
            out.append({"title": title, "link": link, "when": when, "origin": origin, "land": land})
    return out


def norm(title):
    t = re.sub(r"\s+[-–|]\s+[^-–|]+$", "", title.lower())
    return re.sub(r"[^a-z0-9äöüß]+", " ", t).strip()


STOP = {"nach", "bei", "und", "der", "die", "das", "von", "mit", "für", "auf", "ein", "eine", "wegen", "wieder", "jetzt", "kurz", "vor"}


def tokens(title):
    return {w for w in norm(title).split() if len(w) > 3 and w not in STOP}


def cluster(cands):
    groups = []
    for c in cands:
        tk = tokens(c["title"])
        for g in groups:
            inter = len(tk & g["tk"])
            if tk and g["tk"] and inter / min(len(tk), len(g["tk"])) >= 0.5 and inter >= 2:
                g["origins"].add(c["origin"])
                g["tk"] |= tk
                break
        else:
            groups.append({"item": c, "tk": tk, "origins": {c["origin"]}})
    return groups


def known_links():
    if not DASHBOARD.exists():
        return set()
    text = DASHBOARD.read_text(encoding="utf-8")
    return {u.rstrip("/") for u in re.findall(r'href="(https?://[^"]+)"', text)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=8)
    ap.add_argument("--out", default="kandidaten.md")
    ap.add_argument("--max", type=int, default=40)
    args = ap.parse_args()

    utc = dt.timezone.utc
    since = dt.datetime.now(utc) - dt.timedelta(days=args.days)
    jobs = list(FEEDS)
    for land, (gl, ceid) in REGIONS.items():
        for q in QUERIES:
            url = (
                "https://news.google.com/rss/search?q="
                + urllib.parse.quote(f"{q} when:{args.days}d")
                + f"&hl=de&gl={gl}&ceid={ceid}"
            )
            jobs.append((f"Google News {land} · {q}", url, land))

    items, ok, failed = [], 0, []
    for name, url, land in jobs:
        try:
            items += parse(fetch(url), name, land)
            ok += 1
        except Exception as exc:  # Quelle fällt aus: weiter mit den übrigen
            failed.append(f"{name}: {type(exc).__name__}")

    if ok == 0:
        print("Alle Quellen ausgefallen:", *failed, sep="\n  ", file=sys.stderr)
        return 2

    known = known_links()
    seen, cands = set(), []
    for it in sorted(items, key=lambda i: i["when"] or dt.datetime.min.replace(tzinfo=utc), reverse=True):
        if it["when"] and it["when"] < since:
            continue
        if not KEYWORDS.search(it["title"]):
            continue
        if it["link"].rstrip("/") in known:
            continue
        key = norm(it["title"])
        if not key or key in seen:
            continue
        seen.add(key)
        cands.append(it)

    path = pathlib.Path(args.out)
    if not cands:
        path.write_text("", encoding="utf-8")
        print(f"Keine Kandidaten ({ok}/{len(jobs)} Quellen erreichbar).")
        return 0

    groups = cluster(cands)
    groups.sort(key=lambda g: (-len(g["origins"]), -(g["item"]["when"] or dt.datetime.min.replace(tzinfo=utc)).timestamp()))
    top = groups[: args.max]
    today = dt.date.today()
    lines = [
        f"Automatischer Abgleich vom {today.strftime('%d.%m.%Y')} · Fenster: letzte {args.days} Tage · "
        f"{len(cands)} Schlagzeilen, gruppiert zu {len(groups)} Themen · {ok}/{len(jobs)} Quellen erreichbar.",
        "",
        "Die Liste ist **ungeprüft**: Schlagzeilen, keine bestätigten Fälle; auch Nicht-DACH-Meldungen sind möglich. "
        "Übernahme ins Dashboard nur nach Quellenprüfung im Volltext und mit Freigabe. Dashboard und Stand sind unverändert.",
        "",
        "Sortiert nach Zahl der berichtenden Medien.",
        "",
        "| Datum | Medien | Schlagzeile | Erste Quelle |",
        "|---|---|---|---|",
    ]
    for g in top:
        c = g["item"]
        d = c["when"].strftime("%d.%m.") if c["when"] else "?"
        t = c["title"].replace("|", "\\|")
        lines.append(f"| {d} | {len(g['origins'])} | [{t}]({c['link']}) | {c['origin'].replace('|', '/')} |")
    if len(groups) > len(top):
        lines += ["", f"… {len(groups) - len(top)} weitere Themen nicht aufgeführt (`--max` erhöhen)."]
    if failed:
        lines += ["", f"**Hinweis:** {len(failed)} Quelle(n) nicht erreichbar: " + "; ".join(failed)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(top)} von {len(groups)} Themen geschrieben ({ok}/{len(jobs)} Quellen).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
