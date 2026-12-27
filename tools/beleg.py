"""Erkennt, ob Quellen die Bestätigung eines Vorfalls nennen, und wählt den Beleg-Link.

"Bestätigt" heißt: Artikel von mindestens zwei Domains nennen beim Namen des Betroffenen eine
Bestätigung oder Mitteilung. Das ist eine automatische Texterkennung, keine redaktionelle Prüfung.
"""
import re
import urllib.parse

ZUSAGE = re.compile(
    r"(?<![a-zäöü])bestätigt(?:e|en)?(?![a-zäöü])"
    r"|teilte[^.!?]{0,90}\bmit\b|\bmitteilte\b|\bteilt[^.!?]{0,60}\bmit\b"
    r"|in einer (?:mitteilung|aussendung|erklärung|stellungnahme)"
    r"|(?:unternehmen|konzern|sprecher(?:in)?)[^.!?]{0,60}(?:erklärte|sagte|informiert)"
    r"|laut (?:dem )?(?:unternehmen|konzern|eigenen angaben)|nach eigenen angaben"
    r"|(?<![a-zäöü])meldet(?:e)?\s+(?:einen\s+)?(?:cyber|hacker|datenleck|datendiebstahl)"
    r"|\bconfirm(?:ed|s)\b|in a statement|spokes(?:person|man|woman) (?:said|told)"
    r"|(?:company|authority|ministry|university|bank|operator) (?:has )?(?:said|announced|disclosed|stated)",
    re.I,
)
VERNEINT = re.compile(
    r"(?:nicht|noch nicht|nie|keine[sr]?)\s+(?:offiziell\s+)?bestätig|bestätig\w*[^.!?]{0,30}\bnicht\b|unbestätigt"
    r"|not (?:yet )?(?:been )?confirm|unconfirmed|(?:could|did|has) not confirm|declined to confirm",
    re.I,
)
AMTLICH = (".gv.at", ".admin.ch", "bund.de", "polizei", "police", ".gov", "europa.eu")


def host(url):
    return urllib.parse.urlparse(url).netloc.lower().split(":")[0]


def stamm(url):
    teile = host(url).split(".")
    return ".".join(teile[-2:])


def nennt_zusage(name, text):
    """Steht in der Nähe einer Namensnennung eine nicht verneinte Bestätigung?"""
    nrx = re.compile(r"(?<![A-Za-zÄÖÜäöüß])" + re.escape(name) + r"(?![A-Za-zÄÖÜäöüß])", re.I)
    # Der Betroffene äußert sich selbst: "Sklavenitis said ...", nicht aber "Nexi denied ..."
    selbst = re.compile(
        nrx.pattern + r"\s+(?:has |have )?(?:said|says|announced|disclosed|stated|informed|notified|described)\b"
        r"(?![^.!?]{0,80}\b(?:not (?:been )?(?:hacked|breached|attacked)|no (?:attack|breach|hack))\b)", re.I)
    if selbst.search(text):
        return True
    for m in list(nrx.finditer(text))[:15]:
        fenster = text[max(0, m.start() - 300): m.end() + 300]
        for z in ZUSAGE.finditer(fenster):
            if not VERNEINT.search(fenster[max(0, z.start() - 40): z.end() + 30]):
                return True
    return False


def waehle(name, paare):
    """paare = [(url, text)]. Gibt den Beleg-Link zurück oder None, wenn nicht bestätigt."""
    treffer = [u for u, t in paare if u.startswith("https://") and nennt_zusage(name, t)]
    if len({stamm(u) for u in treffer}) < 2:
        return None
    wort = re.sub(r"[^a-z0-9]", "", name.lower().split()[0])
    for u in treffer:
        h = host(u)
        if any(a in h for a in AMTLICH) or (len(wort) >= 4 and wort in stamm(u).replace("-", "")):
            return u
    return treffer[0]


def nachpruefen(fall, neue_urls, lade_text):
    """Prüft einen noch unbestätigten Fall mit seinen und neuen Artikeln. True, wenn er jetzt bestätigt ist."""
    urls = list(dict.fromkeys(list(fall.get("quellen", [])) + list(neue_urls)))
    paare = []
    for u in urls[:9]:
        try:
            _, text = lade_text(u)
        except Exception:
            continue
        if text:
            paare.append((u, text[:20000]))
    beleg = waehle(fall["name"], paare)
    if not beleg:
        return False
    fall["bestaetigt"], fall["beleg"] = True, beleg
    fall["quellen"] = list(dict.fromkeys([beleg] + list(fall.get("quellen", []))))[:6]
    return True
