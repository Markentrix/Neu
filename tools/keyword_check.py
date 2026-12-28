#!/usr/bin/env python3
"""Prüft für jeden Ziel-Suchbegriff, ob die Zielseite ihn in Title, H1 und erstem Absatz trägt (Wortbestandteile, Groß/Klein egal).
Aufruf nach dem Bauen: python3 tools/keyword_check.py. Die Zuordnung steht unten und in docs/KEYWORDS.md. Exit-Code 1 bei Lücken."""
import re, os, sys, html
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
# Begriff -> (Seite, Wortbestandteile, die in Title UND H1 vorkommen müssen, Bestandteile für den ersten Absatz)
MAP = [
  ('webdesign celle', '/', ['webdesign', 'celle'], ['celle']),
  ('webdesign inhabergeführte unternehmen celle', '/', ['webdesign', 'celle'], ['inhabergeführt'], ['inhabergeführt']),
  ('leistungsumfang', '/leistungsumfang', ['leistungsumfang'], ['alle', 'festlegungen']),
  ('webdesign mittelstand', '/mittelstand', ['mittelstand'], ['mittelstand']),
  ('website erstellen lassen celle', '/leistungen/webdesign/website-erstellen-lassen', ['website erstellen lassen', 'celle'], ['website', 'celle']),
  ('landingpage erstellen lassen', '/leistungen/landingpage/landingpage-erstellen-lassen', ['landingpage erstellen lassen'], ['landingpage']),
  ('seo agentur celle', '/seo-celle', ['seo', 'celle'], ['seo', 'celle']),
  ('webagentur celle', '/leistungen/webdesign/webdesign-celle', ['webagentur', 'celle'], ['webdesign', 'celle']),
  ('ki agentur celle', '/leistungen/ki-automatisierung/ki-agentur-celle', ['ki', 'celle'], ['ki', 'celle']),
  ('ki telefonassistent celle', '/leistungen/ki-automatisierung/ki-telefonassistent-celle', ['telefonassistent', 'celle'], ['telefon', 'celle']),
  ('whatsapp assistent celle', '/leistungen/ki-automatisierung/whatsapp-assistent-celle', ['whatsapp', 'celle'], ['whatsapp', 'celle']),
  ('ki telefonassistent', '/leistungen/ki-automatisierung/ki-telefonassistent', ['telefonassistent'], ['telefon']),
  ('google ads celle', '/leistungen/marketing/google-ads-lokal', ['google ads', 'celle'], ['google ads', 'celle']),
  ('google unternehmensprofil optimieren', '/leistungen/google-unternehmensprofil', ['unternehmensprofil'], ['google', 'profil']),
  ('relaunch rankings erhalten', '/leistungen/website-relaunch/relaunch-ohne-rankingverlust', ['relaunch', 'rankings'], ['relaunch']),
  ('website für handwerker celle', '/website-handwerker', ['handwerk'], ['handwerk']),
  ('website autowerkstatt', '/website-autowerkstatt', ['werkstatt'], ['werkstatt']),
  ('preise website agent', '/preise', ['preise'], ['festpreis', 'preis']),
  ('webdesigner celle', '/ueber-uns', ['webdesigner', 'celle'], ['webdesigner', 'celle'], ['christian wien']),
  ('website check', '/website-check', ['website-check'], ['website'], ['website-check']),
  ('website referenzen celle', '/referenzen', ['referenzen', 'celle'], ['betrieb'], ['referenzen']),
  ('responsive website erstellen lassen', '/leistungen/webdesign', ['responsive'], ['responsive', 'website erstellen lassen'], ['webdesign']),
]
def page(path):
    f = os.path.join(DIST, (path.strip('/') or 'index') + '.html')
    return open(f, encoding='utf-8').read() if os.path.exists(f) else None
def txt(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip().lower()
bad = 0
for entry in MAP:
    term, path, tk, pk = entry[:4]
    hk = entry[4] if len(entry) > 4 else tk
    t = page(path)
    if t is None: print('FEHLT   ', term, path); bad += 1; continue
    title = txt(re.search(r'<title>(.*?)</title>', t, re.S).group(1))
    h1 = txt(re.search(r'<h1[^>]*>(.*?)</h1>', t, re.S).group(1))
    m = re.search(r'<main.*?</main>', t, re.S); main = m.group(0) if m else t
    ps = re.findall(r'<p[^>]*>(.*?)</p>', main, re.S)[:2]
    lead = re.search(r'<p[^>]*class="lead"[^>]*>(.*?)</p>', main, re.S)
    p1 = txt(' '.join(ps + ([lead.group(1)] if lead else [])))
    miss = [f'Title:{w}' for w in tk if w not in title] + [f'H1:{w}' for w in hk if w not in h1] + [f'Absatz:{w}' for w in pk if w not in p1]
    print(('OK      ' if not miss else 'LÜCKE   ') + f'{term:40} {path}' + ('' if not miss else '  → ' + ', '.join(miss)))
    bad += bool(miss)
sys.exit(1 if bad else 0)
