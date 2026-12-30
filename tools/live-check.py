#!/usr/bin/env python3
"""Lesender Rauchtest der veröffentlichten Seite (nur GET, es wird nichts abgeschickt, keine Mail ausgelöst).

Aufruf nach jedem Hochladen:  python3 tools/live-check.py [https://markentrix.de]
Prüft: alle Adressen der Sitemap (Status, canonical, genau ein H1, Titel), eingebundene Skripte, Stile, Bilder und Schriften (Status),
interne Links, die Endpunkte unter /api/ (müssen auf GET sauber antworten, nicht abstürzen), Sicherheitsköpfe, robots.txt, llms.txt, 404-Seite,
und ob der veröffentlichte Stand dem gebauten Stand in dist/ entspricht (Dateivergleich per Hash, Hinweis statt Fehler).
Nicht prüfbar von außen: Formularversand, Website-Check, Mailversand (dafür tools/tests/ende-zu-ende.py lokal und danach ein Probelauf von Hand).
"""
import sys, re, hashlib, os, urllib.request, urllib.error, urllib.parse, xml.etree.ElementTree as ET, concurrent.futures as cf, html.parser

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://markentrix.de').rstrip('/')
DIST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dist')
fehler, hinweise = [], []

def get(url, method='GET'):
    rq = urllib.request.Request(url, method=method, headers={'User-Agent': 'markentrix-live-check/1.0'})
    try:
        with urllib.request.urlopen(rq, timeout=30) as r: return r.status, dict((k.lower(), v) for k, v in r.getheaders()), r.read()
    except urllib.error.HTTPError as e: return e.code, dict((k.lower(), v) for k, v in e.headers.items()), e.read()
    except Exception as e: return 0, {}, str(e).encode()

class P(html.parser.HTMLParser):
    def __init__(s): super().__init__(); s.h1 = 0; s.title = ''; s.canon = ''; s.res = set(); s.links = set(); s._t = False; s.robots = ''
    def handle_starttag(s, t, a):
        a = dict(a)
        if t == 'h1': s.h1 += 1
        if t == 'title': s._t = True
        if t == 'link' and a.get('rel') == 'canonical': s.canon = a.get('href', '')
        if t == 'meta' and a.get('name') == 'robots': s.robots = a.get('content', '')
        if t == 'script' and a.get('src'): s.res.add(a['src'])
        if t == 'link' and a.get('href') and a.get('rel') in ('stylesheet', 'preload', 'icon', 'manifest'): s.res.add(a['href'])
        if t in ('img', 'source') and a.get('src'): s.res.add(a['src'])
        if t == 'a' and a.get('href'): s.links.add(a['href'])
    def handle_endtag(s, t):
        if t == 'title': s._t = False
    def handle_data(s, d):
        if s._t: s.title += d

st, _, sm = get(BASE + '/sitemap.xml')
if st != 200: print(f'FEHLER sitemap.xml nicht erreichbar ({st})'); sys.exit(1)
urls = [e.text for e in ET.fromstring(sm).iter() if e.tag.endswith('loc')]
print(f'{len(urls)} Adressen in der Sitemap')

def seite(u):
    u2 = BASE + urllib.parse.urlparse(u).path
    st, h, b = get(u2); p = P(); 
    try: p.feed(b.decode('utf-8', 'replace'))
    except Exception: pass
    return u2, st, h, p
resources, links = {}, set()
with cf.ThreadPoolExecutor(8) as ex:
    for u2, st, h, p in ex.map(seite, urls):
        if st != 200: fehler.append(f'{u2}: Status {st}'); continue
        if 'noindex' in p.robots: fehler.append(f'{u2}: noindex, steht aber in der Sitemap')
        if p.h1 != 1: fehler.append(f'{u2}: {p.h1} H1 statt 1')
        if not p.title.strip(): fehler.append(f'{u2}: Titel fehlt')
        if not p.canon: fehler.append(f'{u2}: canonical fehlt')
        for r in p.res:
            if r.startswith(('http://', 'https://')) and not r.startswith(BASE): continue
            if r.startswith(('data:', '#', 'mailto:', 'tel:')): continue
            resources.setdefault(urllib.parse.urljoin(u2, r).split('#')[0], u2)
        for l in p.links:
            if l.startswith(('mailto:', 'tel:', 'javascript:', '#', 'whatsapp:', 'sms:')): continue
            a = urllib.parse.urljoin(u2, l).split('#')[0]
            if a.startswith(BASE): links.add((a, u2))
def pruef(item):
    u, von = item; st, h, _ = get(u); return u, von, st
alle = {u: von for u, von in resources.items()}
for a, von in links: alle.setdefault(a, von)
print(f'{len(resources)} eingebundene Dateien und {len(links)} interne Links werden geprüft')
with cf.ThreadPoolExecutor(8) as ex:
    for u, von, st in ex.map(pruef, alle.items()):
        if st not in (200, 301, 302, 308) : fehler.append(f'{u}: Status {st} (verlinkt von {von})')

# Endpunkte: nur GET, erwartete Antworten
for path, erwartet in (('/api/anfrage.php', (405,)), ('/api/check.php', (405,)), ('/api/bewertungen.php', (200,)), ('/api/messung.php', (404, 405, 200)), ('/api/mx-mail.php', (404,)), ('/api/wochenbericht.php', (404,)), ('/anfragen.log', (404,)), ('/.env', (404,)), ('/.git/config', (404,))):
    st, h, b = get(BASE + path)
    if st not in erwartet: fehler.append(f'{path}: Status {st}, erwartet {erwartet}')
    if path.startswith('/api/') and st == 500: fehler.append(f'{path}: Serverfehler 500')
st, h, b = get(BASE + '/api/messung.php')
if st == 404: hinweise.append('/api/messung.php: 404 (Caddy leitet die Datei nicht an PHP weiter). Solange MX_PSI_KEY nicht gesetzt ist, ist das gewollt; vor dem Einschalten der Ladezeit-Messung muss die Datei in der Caddy-Freigabe stehen.')
st, h, b = get(BASE + '/api/bewertungen.php')
if st == 200 and b'"ok":true' not in b.replace(b' ', b''): hinweise.append('/api/bewertungen.php: ok=false (Schlüssel oder Place-ID nicht gesetzt, die Seite nutzt dann die von Hand gepflegten Bewertungen)')

# Köpfe der Startseite
st, h, b = get(BASE + '/')
for k in ('strict-transport-security', 'content-security-policy', 'x-content-type-options', 'referrer-policy'):
    if k not in h: fehler.append(f'Startseite: Kopf {k} fehlt')
if 'unsafe-eval' in h.get('content-security-policy', ''): fehler.append('CSP enthält unsafe-eval')
st, h, b = get(BASE + '/gibt-es-garantiert-nicht-xyz'); 
if st != 404: fehler.append(f'404-Seite: Status {st}')
if st == 404 and b'<h1' not in b: fehler.append('404-Seite ohne Überschrift')
for path in ('/robots.txt', '/llms.txt', '/sitemap.xml', '/feed.xml', '/assets/mx.css', '/assets/site.js'):
    st, h, b = get(BASE + path)
    if st != 200: fehler.append(f'{path}: Status {st}')
st, h, b = get(BASE + '/robots.txt')
if b'Sitemap:' not in b: fehler.append('robots.txt ohne Sitemap-Zeile')

# Stand: entspricht die veröffentlichte Datei dem Bau in dist/?
abw = []
for rel in ('assets/mx.css', 'assets/mx-premium.css', 'assets/site.js', 'index.html', 'website-check.html', 'preise.html', 'kontakt.html'):
    f = os.path.join(DIST, rel)
    if not os.path.exists(f): continue
    st, h, b = get(BASE + '/' + (rel if rel != 'index.html' else ''))
    lokal = open(f, 'rb').read()
    if hashlib.sha256(b).hexdigest() != hashlib.sha256(lokal).hexdigest(): abw.append(rel)
if abw: hinweise.append('Veröffentlichter Stand weicht vom lokalen Bau in dist/ ab bei: ' + ', '.join(abw) + ' (noch nicht hochgeladen oder Server verändert Dateien, z. B. Komprimierung)')
else: print('Veröffentlichter Stand = lokaler Bau (geprüfte Stichprobe)')
for x in hinweise: print('HINWEIS', x)
for x in fehler: print('FEHLER ', x)
print(f'{len(urls)} Seiten: {len(fehler)} Fehler, {len(hinweise)} Hinweise'); sys.exit(1 if fehler else 0)
