#!/usr/bin/env python3
"""Test: Website-Check-Berichtsanfrage -> Lead im Portal-CRM (static/api/anfrage.php + mx-portal.php).

Startet lokal den PHP-Entwicklungsserver mit anfrage.php und ein Test-Portal, das die öffentliche
Lead-Schnittstelle des echten Portals nachstellt (POST /api/public/funnel/<Kennung>). Mails werden abgefangen.
Es wird NICHTS an das echte Portal oder an echte Postfächer gesendet.

Aufruf (im Repo-Hauptordner):  python3 tools/portal_lead_test.py
"""
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='mx-portal-test-')
LOG = os.path.join(TMP, 'anfragen.log')
MAIL = os.path.join(TMP, 'mail.txt')
PORTAL_PORT, PHP_PORT = 18899, 18898

received = []          # (slug, body) am Test-Portal
funnels = {'website-check', 'google-ads'}  # Kampagnen, die im Test-Portal "existieren"


class Portal(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0)); raw = self.rfile.read(n) or b'{}'
        if self.headers.get('X-MK') != '1':  # wie das echte Portal: ohne diesen Kopf 403
            self.send_response(403); self.send_header('Content-Type', 'application/json'); self.end_headers()
            self.wfile.write('{"detail":"Ungültige Anfrage."}'.encode()); return
        body = json.loads(raw)
        slug = self.path.rsplit('/', 1)[-1]
        if not self.path.startswith('/api/public/funnel/') or slug not in funnels:
            self.send_response(404); self.send_header('Content-Type', 'application/json'); self.end_headers()
            self.wfile.write(b'{"detail":"Diese Seite gibt es nicht."}'); return
        received.append((slug, body))
        if not body.get('email'):
            self.send_response(422); self.send_header('Content-Type', 'application/json'); self.end_headers()
            self.wfile.write(json.dumps({'detail': 'E-Mail fehlt'}).encode()); return
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers()
        self.wfile.write(b'{"ok":true,"termin":false}')


def post(payload, ip):
    req = urllib.request.Request(f'http://127.0.0.1:{PHP_PORT}/api/anfrage.php', data=json.dumps(payload).encode(),
                                 headers={'Content-Type': 'application/json', 'X-Forwarded-For': ip})
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()


def last_log():
    lines = [l for l in open(LOG, encoding='utf-8').read().splitlines() if l.strip()] if os.path.exists(LOG) else []
    return json.loads(lines[-1]) if lines else {}


def start_php(env_extra):
    fake = os.path.join(TMP, 'fake-sendmail.sh')  # mail() hängt -f… an; ein kleines Skript fängt die Mail ab
    with open(fake, 'w') as f: f.write(f'#!/bin/sh\ncat >> "{MAIL}"\n')
    os.chmod(fake, 0o755)
    env = dict(os.environ, TMPDIR=TMP, MX_LOG_FILE=LOG, MX_CONFIRM='0', MX_PORTAL_URL=f'http://127.0.0.1:{PORTAL_PORT}')
    env.update(env_extra)
    return subprocess.Popen(['php', '-d', f'sendmail_path={fake}', '-S', f'127.0.0.1:{PHP_PORT}', '-t', os.path.join(ROOT, 'static')],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def base(**kw):
    p = {'quelle': 'Website-Check', 'name': 'TEST Ads-Messung 05.12. (bitte ignorieren)', 'email': 'test@example.org', 'tel': '',
         'einwilligung': 'ja', 'unternehmer': 'ja', 'kontakt_gewuenscht': 'ja', 'website_check': 'www.markentrix.de (73 von 100)',
         'seite': '/website-check', 'zeit': '2026-12-05T16:50:00Z'}
    p.update(kw); return p


fails = []
def check(name, cond, info=''):
    print(('OK     ' if cond else 'FEHLER ') + name + (('  [' + info + ']') if info else ''))
    if not cond: fails.append(name)


def main():
    srv = HTTPServer(('127.0.0.1', PORTAL_PORT), Portal); threading.Thread(target=srv.serve_forever, daemon=True).start()
    php = start_php({}); time.sleep(1.2)
    try:
        ads = dict(utm_source='google', utm_medium='cpc', utm_campaign='test-0512')
        # 1 Anzeigen-Besucher, Kampagne google-ads vorhanden
        s, _ = post(base(**ads), '10.0.0.1'); slug, b = received[-1]
        check('1 Anzeigen-Lead: Antwort 200 an den Besucher', s == 200)
        check('1 Kampagne google-ads (Quelle google_ads)', slug == 'google-ads', slug)
        check('1 utm_source/medium/campaign im Lead', b['utm'] == {'utm_source': 'google', 'utm_medium': 'cpc', 'utm_campaign': 'test-0512'}, str(b['utm']))
        check('1 Name, E-Mail, Website, Einwilligung', b['name'].startswith('TEST Ads-Messung') and b['email'] == 'test@example.org' and b['website'] == 'www.markentrix.de' and b['einwilligung'] is True, f"{b['name']} | {b['email']} | {b['website']} | {b['einwilligung']}")
        check('1 Protokoll: portal=ok google_ads', last_log().get('portal', '').startswith('ok google_ads google-ads 200'), last_log().get('portal', ''))
        mail = open(MAIL, encoding='utf-8', errors='ignore').read() if os.path.exists(MAIL) else ''
        check('1 Mail an das Postfach ging weiterhin raus', 'info@markentrix.de' in mail and 'To:' in mail or 'Subject' in mail, f'{len(mail)} Zeichen')
        # 2 ohne utm
        s, _ = post(base(), '10.0.0.2'); slug, b = received[-1]
        check('2 ohne utm: Kampagne website-check (Quelle website_check)', s == 200 and slug == 'website-check' and b['utm'] == {}, f'{slug} {b["utm"]}')
        # 3 andere utm (kein google/cpc)
        s, _ = post(base(utm_source='newsletter', utm_medium='mail', utm_campaign='x'), '10.0.0.3'); slug, b = received[-1]
        check('3 newsletter/mail: Kampagne website-check, utm bleiben erhalten', slug == 'website-check' and b['utm'].get('utm_source') == 'newsletter', slug)
        # 4 nur Telefon (ohne E-Mail): Portal verlangt E-Mail -> Fehler wird protokolliert, Besucher bekommt trotzdem 200
        s, _ = post(base(email='', tel='0176 20370429', name=''), '10.0.0.4')
        check('4 nur Telefon: Besucher bekommt 200', s == 200)
        check('4 nur Telefon: Portal lehnt ab (422), steht im Protokoll', last_log().get('portal', '').startswith('fehler website_check website-check 422'), last_log().get('portal', ''))
        # 5 Einwilligung fehlt -> Anfrage wird schon vorher abgelehnt, nichts im Portal
        n = len(received); s, _ = post(base(einwilligung=''), '10.0.0.5')
        check('5 ohne Einwilligung: 422, nichts an das Portal', s == 422 and len(received) == n)
        # 6 anderes Formular: keine Übergabe
        n = len(received); s, _ = post({'quelle': 'Kontaktformular', 'name': 'Test', 'email': 'k@example.org', 'nachricht': 'Hallo', 'einwilligung': 'ja', 'unternehmer': 'ja'}, '10.0.0.6')
        check('6 Kontaktformular: keine Übergabe an das Portal', s == 200 and len(received) == n and 'portal' not in last_log())
        # 7 Anzeigen-Kampagne im Portal nicht angelegt -> Ersatz website-check
        funnels.discard('google-ads'); s, _ = post(base(**ads), '10.0.0.7'); slug, b = received[-1]
        check('7 google-ads fehlt im Portal: Lead landet in website-check, utm erhalten', s == 200 and slug == 'website-check' and b['utm'].get('utm_source') == 'google', slug)
        check('7 Protokoll nennt den Ersatz', 'Ersatz für google-ads' in last_log().get('portal', ''), last_log().get('portal', ''))
        funnels.add('google-ads')
        # 8 Portal nicht erreichbar
        php.terminate(); php.wait(); php = start_php({'MX_PORTAL_URL': 'http://127.0.0.1:1'}); time.sleep(1.2)
        s, _ = post(base(**ads), '10.0.0.8')
        check('8 Portal nicht erreichbar: Besucher bekommt trotzdem 200', s == 200)
        check('8 Protokoll: fehler …', last_log().get('portal', '').startswith('fehler'), last_log().get('portal', ''))
        # 9 Übergabe abgeschaltet (MX_PORTAL_URL leer)
        php.terminate(); php.wait(); php = start_php({'MX_PORTAL_URL': ''}); time.sleep(1.2)
        n = len(received); s, _ = post(base(**ads), '10.0.0.9')
        check('9 MX_PORTAL_URL leer: keine Übergabe', s == 200 and len(received) == n and last_log().get('portal') == 'aus', last_log().get('portal', ''))
    finally:
        php.terminate(); srv.shutdown(); shutil.rmtree(TMP, ignore_errors=True)
    print('\nalle bestanden' if not fails else f'\n{len(fails)} FEHLER: ' + '; '.join(fails)); return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
