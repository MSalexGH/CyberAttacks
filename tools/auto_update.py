#!/usr/bin/env python3
"""Automatische Erfassung neuer Cyberangriffe in DACH.

Ablauf: Meldungen aus öffentlichen Feeds sammeln, Firmennamen aus den Schlagzeilen
ziehen, Quellen auflösen und im Volltext prüfen. Nur Fälle, die alle Prüfungen
bestehen, werden in dach/auto.json eingetragen. index.html wird nie verändert.

Prüfungen je Fall (alle müssen bestehen):
  1. Der Name steht in den Schlagzeilen von mindestens 3 verschiedenen Medien.
  2. Mindestens 3 Artikel (3 verschiedene Domains) sind abrufbar, nennen den Namen
     weit vorn im Text und enthalten einen Angriffsbegriff.
  3. Das Land (AT/DE/CH) ergibt sich eindeutig aus den Artikeltexten.
  4. Der Fall ist weder im Dashboard noch in auto.json schon enthalten.

Aufruf: python tools/auto_update.py [--days 5] [--max-new 4] [--dry-run]
Exit 0 = Lauf in Ordnung (auch ohne neue Fälle), Exit 2 = alle Quellen ausgefallen.
"""
import argparse
import datetime as dt
import email.utils
import html
import json
import pathlib
import re
import sys
import time
import xml.etree.ElementTree as ET
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import beleg  # noqa: E402
import kandidaten as k  # noqa: E402

ROOT = k.ROOT
AUTO = ROOT / "dach" / "auto.json"
UA = k.UA

ATTACK = re.compile(
    r"cyber-?angriff|cyber-?attacke|hacker-?angriff|hacker-?attacke|ransomware|erpressungs-?trojaner|"
    r"datenleck|datendiebstahl|datenabfluss|hackerattacke|it-?angriff",
    re.I,
)
TITLE_ATTACK = (
    r"(?:Cyber-?angriff|Cyber-?attacke|Hacker-?angriff|Hacker-?attacke|Ransomware-?Angriff|"
    r"Ransomware-?Attacke|Datenleck|Datendiebstahl|Hack)"
)
CAP = r"[A-ZÄÖÜ][A-Za-zÄÖÜäöüß0-9&.\-]*"
NAME = rf"{CAP}(?:\s+(?:[A-ZÄÖÜ0-9][A-Za-zÄÖÜäöüß0-9&.\-]*)){{0,2}}"
ART = r"(?:(?:den|die|das|der|dem|einen|eine|ein)\s+)?"
P_AUF = re.compile(rf"{TITLE_ATTACK}\s+(?:auf|bei|in|an|gegen|beim)\s+{ART}(?P<n>{NAME})")
P_VORN = re.compile(
    rf"^(?:[^:|]{{0,40}}:\s*)?(?P<n>{NAME})\s+(?:nach|durch|meldet|bestätigt|hat|wurde|wird|ist|erneut|wieder|von)\b"
)

GENERISCH = {
    "mutterkonzern", "datendiebstahl", "hackerangriff", "tochterfirma", "onlineshop",
    "unternehmen", "firma", "stadt", "gemeinde", "behörde", "schule", "kunden", "ministerium", "bank",
    "hotel", "klinik", "krankenhaus", "uni", "universität", "hochschule", "verein", "konzern", "hersteller",
    "dienstleister", "anbieter", "betreiber", "polizei", "regierung", "land", "bund", "ein", "eine", "der",
    "die", "das", "cyberangriff", "hackerangriff", "ransomware", "datenleck", "cyberattacke", "kritis",
    "deutschland", "österreich", "schweiz", "europa", "usa", "russland", "china", "ukraine", "israel",
    "australien", "frankreich", "italien", "spanien", "großbritannien", "japan", "indien", "iran",
    "nato", "eu", "un", "bsi", "fbi", "kl", "ki", "it", "us", "mehr", "weitere", "neue", "neuer",
    "wieder", "schon", "jetzt", "nach", "bei", "auf", "von", "und", "microsoft", "google", "apple", "amazon",
}

# Orte je Land; gewichtet wird im Text, die Mehrheit entscheidet.
LAND_WOERTER = {
    "AT": [
        "Österreich", "österreichisch", "Wien", "Graz", "Linz", "Salzburg", "Innsbruck", "Klagenfurt", "Bregenz",
        "Vorarlberg", "Tirol", "Kärnten", "Steiermark", "Burgenland", "Niederösterreich", "Oberösterreich",
        "St. Pölten", "Eisenstadt", "Villach", "Wels", "Dornbirn", "Wiener Neustadt", "Krems", "Leoben",
    ],
    "DE": [
        "Deutschland", "Bundesland", "Berlin", "Hamburg", "München", "Köln", "Frankfurt", "Stuttgart", "Düsseldorf",
        "Dortmund", "Leipzig", "Bremen", "Dresden", "Hannover", "Nürnberg", "Bayern", "Baden-Württemberg",
        "Nordrhein-Westfalen", "NRW", "Niedersachsen", "Hessen", "Sachsen", "Thüringen", "Brandenburg",
        "Mecklenburg-Vorpommern", "Schleswig-Holstein", "Rheinland-Pfalz", "Saarland", "Bonn", "Duisburg",
        "Bochum", "Münster", "Karlsruhe", "Mannheim", "Augsburg", "Wiesbaden", "Magdeburg", "Erfurt",
        "Rostock", "Potsdam", "Freiburg", "Heidelberg", "Bielefeld", "Kassel", "Mainz", "Bundesamt für Sicherheit",
    ],
    "CH": [
        "Schweiz", "schweizerisch", "Zürich", "Genf", "Basel", "Lausanne", "Luzern", "St. Gallen", "Winterthur",
        "Lugano", "Aargau", "Thurgau", "Graubünden", "Wallis", "Tessin", "Solothurn", "Schaffhausen", "Kanton",
        "Eidgenoss", "BACS", "Bellinzona", "Chur", "Biel", "Thun", "Bern",
    ],
}
ORTE = {
    "AT": ["Wien", "Graz", "Linz", "Salzburg", "Innsbruck", "Klagenfurt", "Bregenz", "St. Pölten", "Eisenstadt", "Villach", "Wels", "Dornbirn", "Wiener Neustadt", "Krems", "Leoben"],
    "DE": ["Berlin", "Hamburg", "München", "Köln", "Frankfurt", "Stuttgart", "Düsseldorf", "Dortmund", "Leipzig", "Bremen", "Dresden", "Hannover", "Nürnberg", "Bonn", "Duisburg", "Bochum", "Münster", "Karlsruhe", "Mannheim", "Augsburg", "Wiesbaden", "Magdeburg", "Erfurt", "Rostock", "Potsdam", "Freiburg", "Heidelberg", "Bielefeld", "Kassel", "Mainz"],
    "CH": ["Zürich", "Genf", "Basel", "Bern", "Lausanne", "Luzern", "St. Gallen", "Winterthur", "Lugano", "Bellinzona", "Chur", "Biel", "Thun", "Solothurn", "Schaffhausen"],
}


def wort_re(w):
    return re.compile(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(w) + r"(?![A-Za-zÄÖÜäöüß])")


LAND_RE = {land: [wort_re(w) for w in ws] for land, ws in LAND_WOERTER.items()}
ORT_RE = {land: [(w, wort_re(w)) for w in ws] for land, ws in ORTE.items()}


def bereinige_google(title):
    return re.sub(r"\s+[-–|]\s+[^-–|]+$", "", title).strip()


def titel_ohne_medium(title):
    return title.strip()


GENERISCH_ENDUNG = re.compile(
    r"(daten|partner|ministerium|restaurants?|behörde|amt|schulen?|anbieter|dienst(?:e|leister)?|systeme?|"
    r"server|konten|konto|zugänge|kliniken|kommunen|gemeinden|unternehmen|firmen|banken|händler|betreiber|"
    r"hersteller|plattform|netz(?:werk)?e?)$",
    re.I,
)
AUSLAND = [
    "Australien", "USA", "Vereinigte Staaten", "Großbritannien", "Frankreich", "Italien", "Spanien", "Niederlande",
    "Belgien", "Polen", "Japan", "China", "Indien", "Russland", "Ukraine", "Israel", "Kanada", "Brasilien",
    "Südkorea", "Schweden", "Dänemark", "Norwegen", "Finnland", "Türkei", "Iran", "Irland", "Tschechien",
    "Ungarn", "Portugal", "Griechenland", "Singapur", "Mexiko", "Argentinien", "Südafrika", "Neuseeland",
]
AUSLAND_RE = [wort_re(w) for w in AUSLAND]


# Berufsbezeichnungen vor dem eigentlichen Namen ("Finanzdienstleister Paycenter")
BEIWORT = re.compile(r"(dienstleister|versorger|versicherer|discounter|konzern|hersteller|anbieter|betreiber|händler|riese)$", re.I)


def ohne_beiwort(words):
    while len(words) > 1 and BEIWORT.search(words[0]):
        words = words[1:]
    return words


def namen_aus_titel(title):
    t = titel_ohne_medium(title)
    if not ATTACK.search(t) and not re.search(TITLE_ATTACK, t, re.I):
        return None
    for p in (P_AUF, P_VORN):
        m = p.search(t)
        if m:
            n = m.group("n").strip(" .-–")
            words = n.split()
            while words and words[-1].lower() in GENERISCH:
                words.pop()
            words = ohne_beiwort(words)
            if not words:
                continue
            n = " ".join(words)
            if len(n) < 3 or n.lower() in GENERISCH or words[0].lower() in GENERISCH:
                continue
            if len(words) == 1 and GENERISCH_ENDUNG.search(n):
                continue
            return n
    return None


def schluessel(name):
    return re.sub(r"[^a-z0-9äöüß]+", " ", name.lower()).strip()


def gleicher_name(a, b):
    """Gleicher Fall, wenn ein Name als ganze Wortfolge im anderen steckt (Vaudoise / Vaudoise Versicherungen)."""
    ka, kb = f" {schluessel(a)} ", f" {schluessel(b)} "
    return ka in kb or kb in ka


# Firmen mit Sitz außerhalb von DE/AT/CH, über die deutschsprachige Medien breit berichten
AUSLANDSFIRMEN = ["Eurostar", "Booking.com", "Yotpo", "Yodeck"]


def im_ausland(name):
    """Auslandsfirma laut Liste oder bereits in der Europa-Ansicht geführt (dort nur Staaten ohne DE/AT)."""
    namen = list(AUSLANDSFIRMEN)
    try:
        eu = json.loads((ROOT / "eu" / "data.json").read_text(encoding="utf-8"))
        namen += [f["name"].split(" (")[0] for f in eu.get("faelle", []) if f.get("land") not in ("DE", "AT")]
    except (OSError, ValueError, KeyError):
        pass
    voll = f" {schluessel(name)} "
    return any(f" {schluessel(x)} " in voll for x in namen)


def domain(url):
    host = urllib.parse.urlparse(url).netloc.lower().split(":")[0]
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in {"co", "com", "org", "gv", "ac", "or"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def ist_google(url):
    return urllib.parse.urlparse(url).netloc.endswith("news.google.com")


class Gedrosselt(Exception):
    """Google News drosselt dauerhaft: Lauf geordnet beenden statt weiter zu warten."""


def mit_retry(fn, versuche=3):
    for i in range(versuche):
        try:
            return fn()
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503):
                raise
            if i == versuche - 1:
                raise Gedrosselt()
            time.sleep(5 * (i + 1))


def google_aufloesen(link):
    m = re.search(r"/articles/([^?/]+)", link)
    if not m:
        return None
    gid = m.group(1)
    page = k.fetch(f"https://news.google.com/articles/{gid}").decode("utf-8", "ignore")
    sg = re.search(r'data-n-a-sg="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    if not sg or not ts:
        return None
    inner = json.dumps([
        "garturlreq",
        [["X", "X", ["X", "X"], None, None, 1, 1, "DE:de", None, 1, None, None, None, None, None, 0, 1],
         "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0],
        gid, int(ts.group(1)), sg.group(1),
    ])
    body = "f.req=" + urllib.parse.quote(json.dumps([[["Fbv4je", inner]]]))
    req = urllib.request.Request(
        "https://news.google.com/_/DotsSplashUi/data/batchexecute",
        data=body.encode(),
        headers={**UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
    )
    out = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    m2 = re.search(r'garturlres\\",\\"(https?:[^"\\]+)', out)
    return m2.group(1) if m2 else None


def artikel_text(url):
    req = urllib.request.Request(url, headers={**UA, "Accept-Language": "de"})
    with urllib.request.urlopen(req, timeout=25) as r:
        ctype = r.headers.get("Content-Type", "")
        if "html" not in ctype and "xml" not in ctype:
            return None, None
        raw = r.read(700_000)
        charset = r.headers.get_content_charset() or "utf-8"
    page = raw.decode(charset, "ignore")
    tm = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    titel = html.unescape(re.sub(r"\s+", " ", tm.group(1))).strip() if tm else ""
    page = re.sub(r"<(script|style|noscript|svg|nav|footer|header)[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = re.sub(r"\s+", " ", text).strip()
    return titel, text


def land_und_ort(texte, name):
    score = {"AT": 0, "DE": 0, "CH": 0}
    for t in texte:
        for land, regs in LAND_RE.items():
            for rx in regs:
                score[land] += min(len(rx.findall(t)), 3)
    ranking = sorted(score.items(), key=lambda kv: -kv[1])
    (l1, s1), (_, s2) = ranking[0], ranking[1]
    if s1 < 3 or s1 < 2 * max(s2, 1):
        return None, None, score
    # In der Umgebung der Namensnennungen muss das Land belegt sein und das Ausland darf nicht überwiegen
    nrx = re.compile(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(name) + r"(?![A-Za-zÄÖÜäöüß])", re.I)
    nah_land, nah_ausland, artikel_mit_land = 0, 0, 0
    zaehler = {}
    for t in texte:
        treffer = 0
        for m in list(nrx.finditer(t))[:12]:
            fenster = t[max(0, m.start() - 300): m.end() + 300]
            n_land = sum(1 for rx in LAND_RE[l1] if rx.search(fenster))
            n_aus = sum(1 for rx in AUSLAND_RE if rx.search(fenster))
            nah_land += n_land
            nah_ausland += n_aus
            treffer += n_land
            for ortname, rx in ORT_RE[l1]:
                if rx.search(fenster):
                    zaehler[ortname] = zaehler.get(ortname, 0) + 1
        if treffer:
            artikel_mit_land += 1
    if artikel_mit_land < 2 or nah_land <= nah_ausland:
        return None, None, {**score, "nah_land": nah_land, "nah_ausland": nah_ausland}
    ort = None
    if zaehler:
        o, c = max(zaehler.items(), key=lambda kv: kv[1])
        if c >= 3:
            ort = o
    return l1, ort, score


def begriff(texte):
    t = " ".join(texte).lower()
    if re.search(r"ransomware|erpressungs-?trojaner|lösegeld", t):
        return "Ransomware-Angriff"
    if re.search(r"datenleck|datendiebstahl|datenabfluss", t):
        return "Datenleck"
    return "Cyberangriff"


def bekannte_faelle():
    if not k.DASHBOARD.exists():
        return set(), set()
    text = k.DASHBOARD.read_text(encoding="utf-8")
    qs = " ".join(re.findall(r'data-q="([^"]*)"', text)).lower()
    links = {u.rstrip("/") for u in re.findall(r'href="(https?://[^"]+)"', text)}
    return qs, links


def lade_auto():
    if AUTO.exists():
        try:
            d = json.loads(AUTO.read_text(encoding="utf-8"))
            if isinstance(d.get("faelle"), list):
                return d
        except ValueError:
            pass
    return {"version": 1, "faelle": []}


BING_NS = "{https://www.bing.com/news/search}"


def parse_bing(xml_bytes, land):
    out = []
    root = ET.fromstring(xml_bytes)
    for it in root.iter("item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(link).query)
        if "url" in q:
            link = q["url"][0]
        origin = ""
        for c in it:
            if c.tag.endswith("}Source") and c.text:
                origin = c.text.strip()
        try:
            when = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        except (TypeError, ValueError):
            when = None
        if title and link.startswith("http"):
            out.append({"title": title, "link": link, "when": when, "origin": origin or domain(link), "land": land, "direkt": True})
    return out


def sammle(days):
    utc = dt.timezone.utc
    jobs = list(k.FEEDS)
    for land, (gl, ceid) in k.REGIONS.items():
        for q in k.QUERIES:
            url = (
                "https://news.google.com/rss/search?q="
                + urllib.parse.quote(f"{q} when:{days}d")
                + f"&hl=de&gl={gl}&ceid={ceid}"
            )
            jobs.append((f"Google News {land} · {q}", url, land, "google"))
            burl = (
                "https://www.bing.com/news/search?q=" + urllib.parse.quote(q)
                + f"&format=rss&mkt=de-{land}&qft=sortbydate%3d%221%22"
            )
            jobs.append((f"Bing News {land} · {q}", burl, land, "bing"))
    items, ok, failed = [], 0, []
    for name, url, land, *rest in [j if len(j) == 4 else (*j, "feed") for j in jobs]:
        kind = rest[0]
        try:
            raw = k.fetch(url)
            if kind == "bing":
                items += parse_bing(raw, land)
            else:
                got = k.parse(raw, name, land)
                if kind == "google":
                    for g in got:
                        g["title"] = bereinige_google(g["title"])
                else:
                    for g in got:
                        g["direkt"] = True
                items += got
            ok += 1
        except Exception as exc:
            failed.append(f"{name}: {type(exc).__name__}")
    since = dt.datetime.now(utc) - dt.timedelta(days=days)
    items = [i for i in items if not i["when"] or i["when"] >= since]
    return items, ok, len(jobs), failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--max-new", type=int, default=4)
    ap.add_argument("--max-groups", type=int, default=10)
    ap.add_argument("--budget", type=int, default=12, help="Zeitbudget in Minuten")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", default="auto-report.md")
    args = ap.parse_args()

    items, ok, total, failed = sammle(args.days)
    if ok == 0:
        print("Alle Quellen ausgefallen", file=sys.stderr)
        return 2

    gruppen = {}
    for it in items:
        n = namen_aus_titel(it["title"])
        if n:
            gruppen.setdefault(schluessel(n), {"name": n, "items": []})["items"].append(it)
    # Weitere Schlagzeilen, die den Namen ebenfalls nennen und einen Angriffsbegriff tragen
    for key, g in gruppen.items():
        nrx = re.compile(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(g["name"]) + r"(?![A-Za-zÄÖÜäöüß])", re.I)
        for it in items:
            if it not in g["items"] and ATTACK.search(it["title"]) and nrx.search(titel_ohne_medium(it["title"])):
                g["items"].append(it)

    qs, links = bekannte_faelle()
    auto = lade_auto()
    vorhanden = {schluessel(f["name"]) for f in auto["faelle"]}
    vorhandene_links = {u.rstrip("/") for f in auto["faelle"] for u in f.get("quellen", [])}

    kandidaten = []
    for key, g in gruppen.items():
        origins = {i["origin"] for i in g["items"]}
        if len(origins) >= 3:
            kandidaten.append((len(origins), key, g))
    kandidaten.sort(key=lambda t: -t[0])

    protokoll = []
    neu = []
    gesperrt = False
    ende = time.time() + args.budget * 60
    for n_orig, key, g in kandidaten[: args.max_groups]:
        name = g["name"]
        if time.time() > ende:
            protokoll.append(f"- {name}: Zeitbudget aufgebraucht, nicht geprüft")
            continue
        if len(neu) >= args.max_new:
            protokoll.append(f"- {name}: zurückgestellt (Höchstzahl pro Lauf erreicht)")
            continue
        if key in vorhanden:
            protokoll.append(f"- {name}: schon in auto.json")
            continue
        if im_ausland(name):
            protokoll.append(f"- {name}: Sitz außerhalb von DACH, nicht übernommen")
            continue
        if any(gleicher_name(name, f["name"]) for f in auto["faelle"] + neu):
            protokoll.append(f"- {name}: anderer Schreibweise nach schon erfasst")
            continue
        if re.search(r"(?<![a-z0-9äöüß])" + re.escape(key) + r"(?![a-z0-9äöüß])", qs):
            protokoll.append(f"- {name}: schon im Dashboard")
            continue
        seen_o, gepr, domains, texte, quellen = set(), 0, set(), [], []
        for it in sorted(g["items"], key=lambda i: (not i.get("direkt"), -(i["when"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc)).timestamp())):
            if it["origin"] in seen_o or gepr >= 6:
                continue
            if gesperrt and ist_google(it["link"]):
                continue
            seen_o.add(it["origin"])
            gepr += 1
            try:
                url = mit_retry(lambda: google_aufloesen(it["link"])) if ist_google(it["link"]) else it["link"]
                time.sleep(1.0)
                if not url:
                    continue
                titel, text = mit_retry(lambda: artikel_text(url))
                if not text:
                    continue
                nrx = re.compile(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(name) + r"(?![A-Za-zÄÖÜäöüß])", re.I)
                vorn = (titel or "") + " " + text[:2500]
                if not nrx.search(vorn) or not ATTACK.search(text[:6000]):
                    continue
                d = domain(url)
                if d in domains or url.rstrip("/") in links:
                    continue
                domains.add(d)
                texte.append(text[:20000])
                quellen.append(url)
            except Gedrosselt:
                gesperrt = True
                continue
            except Exception:
                continue
        if len(domains) < 3:
            protokoll.append(f"- {name}: nur {len(domains)} prüfbare Quelle(n) mit Namen und Angriffsbegriff, nicht übernommen" + (" (Google News drosselt)" if gesperrt else ""))
            continue
        land, ort, score = land_und_ort(texte, name)
        if not land:
            protokoll.append(f"- {name}: Land nicht eindeutig ({score}), nicht übernommen")
            continue
        if any(q.rstrip("/") in vorhandene_links for q in quellen):
            protokoll.append(f"- {name}: Quelle schon bekannt")
            continue
        fruehestes = min((i["when"] for i in g["items"] if i["when"]), default=None)
        datum = (fruehestes or dt.datetime.now(dt.timezone.utc)).date()
        schlag = next((titel_ohne_medium(i["title"]) for i in g["items"]), "")
        fall = {
            "id": "a" + datum.strftime("%Y%m%d") + "-" + re.sub(r"[^a-z0-9]+", "-", key)[:24].strip("-"),
            "name": name,
            "land": land,
            "ort": ort,
            "datum": datum.isoformat(),
            "art": begriff(texte),
            "medien": len({i["origin"] for i in g["items"]}),
            "schlagzeile": schlag[:160],
            "quellen": quellen[:5],
            "erfasst": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        }
        neu.append(fall)
        link = beleg.waehle(name, list(zip(quellen, texte)))
        fall["bestaetigt"] = bool(link)
        if link:
            fall["beleg"] = link
            fall["quellen"] = list(dict.fromkeys([link] + fall["quellen"]))[:5]
        protokoll.append(f"- {name}: [NEU] ({land}{', ' + ort if ort else ''}, {len(domains)} Quellen, {fall['medien']} Medien, "
                         f"{'bestätigt' if link else 'unbestätigt'})")

    # Unbestätigte Fälle der letzten 30 Tage erneut prüfen, auch mit neuen Artikeln
    aktualisiert = []
    for f in auto["faelle"]:
        if f.get("bestaetigt") or dt.date.fromisoformat(f["datum"]) < dt.date.today() - dt.timedelta(days=30) or time.time() > ende + 180:
            continue
        neue_urls = [i["link"] for k_, g in gruppen.items() if gleicher_name(g["name"], f["name"])
                     for i in g["items"] if i.get("direkt")][:4]
        if beleg.nachpruefen(f, neue_urls, artikel_text):
            aktualisiert.append(f["name"])
            protokoll.append(f"- {f['name']}: [BESTÄTIGT] {f['beleg']}")
        else:
            f.setdefault("bestaetigt", False)

    # Fälle, die inzwischen im Dashboard stehen, aus auto.json nehmen (manuell geprüft hat Vorrang)
    behalten = []
    entfernt = []
    grenze = dt.date.today() - dt.timedelta(days=800)
    for f in auto["faelle"]:
        kf = schluessel(f["name"])
        steht = re.search(r"(?<![a-z0-9äöüß])" + re.escape(kf) + r"(?![a-z0-9äöüß])", qs)
        alt = dt.date.fromisoformat(f["datum"]) < grenze
        if steht or alt:
            entfernt.append(f["name"])
        else:
            behalten.append(f)
    auto["faelle"] = sorted(behalten + neu, key=lambda f: f["datum"], reverse=True)
    auto["stand"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")

    kopf = (
        f"Lauf {dt.date.today():%d.%m.%Y}: {ok}/{total} Quellen erreichbar, {len(items)} Schlagzeilen, "
        f"{len(kandidaten)} Themen mit mindestens 3 Medien, {len(neu)} neu übernommen."
    )
    lines = [kopf, ""] + (protokoll or ["- keine Themen mit ausreichend Medien"])
    if entfernt:
        lines += ["", "Aus auto.json entfernt (im Dashboard oder älter als 800 Tage): " + ", ".join(entfernt)]
    if failed:
        lines += ["", f"{len(failed)} Quelle(n) nicht erreichbar."]
    pathlib.Path(args.report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    if not args.dry_run and (neu or entfernt or aktualisiert):
        AUTO.write_text(json.dumps(auto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
