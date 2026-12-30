"""Ende-zu-Ende-Test der ganzen Seite mit echtem PHP, ohne Attrappen im Browser (ergänzt tools/browser_tests/*, die das Backend nachstellen).

Startet nur lokale Prozesse: PHP-Server für dist/ (mit Fehlerprotokoll: jede PHP-Warnung ist ein Fehler), eine Testseite für den Website-Check,
einen Mailserver (nimmt die Mails entgegen, nichts verlässt den Rechner), einen Portal-Ersatz und einen Google-Bewertungen-Ersatz.
Danach läuft tools/browser_tests/ende-zu-ende.mjs, und hier werden die angekommenen Mails, das Protokoll, Wochenbericht und Aufräumen geprüft.
Aufruf: python3 tools/build.py && PW_DIR=/opt/node-tools python3 tools/tests/ende-zu-ende.py
"""
import json, os, subprocess, sys, time, socket, socketserver, threading, tempfile, email, http.server, glob, urllib.request, re
from email import policy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIX = os.path.join(ROOT, 'tools', 'tests', 'fixtures')
P_SITE, P_WEB, P_SMTP, P_PORTAL, P_GOOGLE = 8791, 8792, 8793, 8794, 8795
TMP = tempfile.mkdtemp(prefix='mx-e2e-'); LOG = os.path.join(TMP, 'anfragen.log'); PHPERR = os.path.join(TMP, 'php-fehler.log')
procs = []; fails = []; mails = []; portal = []

def ok(c, m):
    print(('OK     ' if c else 'FEHLER ') + m)
    if not c: fails.append(m)

# ── Mailserver (AUTH LOGIN, ohne TLS) ────────────────────────────────────────────────────────────────────────────
class Smtp(socketserver.StreamRequestHandler):
    def handle(self):
        w = lambda s: self.wfile.write((s + '\r\n').encode()); w('220 test')
        rcpt = None; sender = None
        while True:
            l = self.rfile.readline()
            if not l: return
            c = l.decode(errors='replace').strip(); u = c.upper()
            if u.startswith('EHLO'): w('250-test'); w('250 AUTH LOGIN')
            elif u == 'AUTH LOGIN': w('334 VXNlcm5hbWU6'); self.rfile.readline(); w('334 UGFzc3dvcmQ6'); self.rfile.readline(); w('235 ok')
            elif u.startswith('MAIL FROM'): sender = c[10:]; w('250 ok')
            elif u.startswith('RCPT TO'): rcpt = c[8:].strip('<>'); w('250 ok')
            elif u == 'DATA':
                w('354 go'); data = b''
                while True:
                    ln = self.rfile.readline()
                    if ln in (b'.\r\n', b''): break
                    data += ln[1:] if ln.startswith(b'..') else ln
                mails.append({'to': rcpt, 'from': sender, 'msg': email.message_from_bytes(data, policy=policy.default)}); w('250 ok')
            elif u == 'QUIT': w('221 bye'); return
            else: w('250 ok')
class Srv(socketserver.ThreadingMixIn, socketserver.TCPServer): allow_reuse_address = True; daemon_threads = True

class Portal(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0); portal.append({'path': self.path, 'mk': self.headers.get('X-MK'), 'body': json.loads(self.rfile.read(n) or b'{}')})
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(b'{"ok":true}')
class Google(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        body = json.dumps({'rating': 4.9, 'userRatingCount': 12, 'googleMapsUri': 'https://www.google.com/maps/place/test', 'reviews': [
            {'rating': 5, 'text': {'text': 'Sehr gute Zusammenarbeit.'}, 'authorAttribution': {'displayName': 'Testperson'}, 'relativePublishTimeDescription': 'vor einem Monat', 'publishTime': '2026-11-01T10:00:00Z'}]}).encode()
        self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)

def serve(cls_srv, port):
    s = cls_srv; threading.Thread(target=s.serve_forever, daemon=True).start(); return s

def mail_text(m):
    b = m['msg'].get_body(preferencelist=('plain',)); return (b.get_content() if b else '') + ' ' + str(m['msg']['Subject'] or '')
def mail_html(m):
    b = m['msg'].get_body(preferencelist=('html',)); return b.get_content() if b else ''
def subjects(): return [str(m['msg']['Subject']) for m in mails]

try:
    smtp = serve(Srv(('127.0.0.1', P_SMTP), Smtp), P_SMTP)
    serve(http.server.ThreadingHTTPServer(('127.0.0.1', P_PORTAL), Portal), P_PORTAL)
    serve(http.server.ThreadingHTTPServer(('127.0.0.1', P_GOOGLE), Google), P_GOOGLE)
    env = dict(os.environ, TMPDIR=TMP, MX_TEST_DIST=os.path.join(ROOT, 'dist'), PHP_CLI_SERVER_WORKERS='4', MX_CHECK_ALLOW_PRIVATE='1', MX_CHECK_NOTIFY='1',
               MX_SMTP_HOST='127.0.0.1', MX_SMTP_PORT=str(P_SMTP), MX_SMTP_SECURITY='none', MX_SMTP_USER='u', MX_SMTP_PASS='p', MX_MAIL_TO='info@test.invalid', MX_MAIL_FROM='website@test.invalid',
               MX_LOG_FILE=LOG, MX_PORTAL_URL=f'http://127.0.0.1:{P_PORTAL}', MX_GOOGLE_API_KEY='testkey1234567', MX_GOOGLE_PLACE_ID='TestPlace12345', MX_GOOGLE_BASE=f'http://127.0.0.1:{P_GOOGLE}')
    php_flags = ['-d', 'display_errors=0', '-d', 'log_errors=1', '-d', f'error_log={PHPERR}', '-d', 'error_reporting=-1']
    procs.append(subprocess.Popen(['php', '-S', f'127.0.0.1:{P_SITE}', os.path.join(FIX, 'check-testsite.php')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    procs.append(subprocess.Popen(['php', *php_flags, '-S', f'127.0.0.1:{P_WEB}', '-t', os.path.join(ROOT, 'dist'), os.path.join(FIX, 'dist-router.php')], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    time.sleep(2)

    # Antwort-Köpfe und Erreichbarkeit
    base = f'http://127.0.0.1:{P_WEB}'
    for u, code in (('/', 200), ('/kontakt', 200), ('/preise', 200), ('/website-check', 200), ('/api/anfrage.php', 405), ('/api/check.php', 405), ('/api/mx-mail.php', 404), ('/gibt-es-nicht', 404)):
        try: st = urllib.request.urlopen(base + u, timeout=20).status
        except urllib.error.HTTPError as e: st = e.code
        ok(st == code, f'GET {u} -> {st} (erwartet {code})')
    j = json.load(urllib.request.urlopen(base + '/api/bewertungen.php', timeout=20))
    ok(j.get('ok') is True and j['gesamt'] == 4.9 and j['anzahl'] == 12 and len(j['bewertungen']) == 1 and j['bewertungen'][0]['sterne'] == 5, 'bewertungen.php liefert Gesamtwert, Anzahl und Bewertung aus dem Google-Ersatz')

    # Browser
    out = os.path.join(TMP, 'browser.json')
    env_b = dict(os.environ, BASE=base, CHECK_URL=f'http://127.0.0.1:{P_SITE}/sub/index.html', OUT=out, PW_DIR=os.environ.get('PW_DIR', '/opt/node-tools'))
    r = subprocess.run(['node', os.path.join(ROOT, 'tools', 'browser_tests', 'ende-zu-ende.mjs')], env=env_b, timeout=400)
    time.sleep(2)  # Mails, die nach der Antwort verschickt werden (Benachrichtigung des Checks)
    ok(r.returncode == 0, 'Browser-Durchlauf: alle Schritte bestanden')

    # Mails prüfen
    S = subjects()
    print('        angekommene Mails:', len(mails)); [print('          -', s[:100]) for s in S]
    def has(to, frag): return any(m['to'] == to and frag in (mail_text(m)) for m in mails)
    ok(has('info@test.invalid', 'Erika E2E') and has('info@test.invalid', 'Testnachricht aus dem Ende-zu-Ende-Test'), 'Kontaktformular: interne Mail an Markentrix mit Name und Nachricht')
    ok(has('erika.e2e@example.org', 'Anfrage'), 'Kontaktformular: Bestätigung an den Absender')
    ok(has('info@test.invalid', 'Rudi Rückruf') and has('info@test.invalid', '0511 123456'), 'Rückruf: interne Mail mit Name und Telefonnummer')
    ok(has('info@test.invalid', 'Bea Bewerbung') and has('bea.e2e@example.org', 'Bewerbung'), 'Bewerbung: interne Mail und Bestätigung')
    ok(has('carla.e2e@example.org', 'Checkliste'), 'Checkliste: PDF-Link per Mail an den Absender')
    ok(any('Website-Check' in s and 'Kurzfassung' in s for s in S) and any(m['to'] == 'check.e2e@example.org' for m in mails), 'Website-Check: Kurzfassung per Mail an die angegebene Adresse')
    ok(any(m['to'] == 'info@test.invalid' and 'check.e2e@example.org' in mail_text(m) + str(m['msg']['Reply-To']) for m in mails), 'Website-Check: interne Mail zur Berichtsanfrage')
    ok(any(m['to'] == 'info@test.invalid' and 'Website-Check' in mail_text(m) and 'e2e' not in mail_text(m).lower().split('website-check')[0] for m in mails if 'Kurzfassung' not in str(m['msg']['Subject'])), 'Website-Check: interne Benachrichtigung zur Prüfung kommt an')
    for m in mails:  # jede Mail: Kopfzeilen vollständig, HTML-Teil vorhanden, kein unaufgelöster Platzhalter
        t = mail_text(m) + mail_html(m)
        if not (m['msg']['Subject'] and m['msg']['From'] and not re.search(r'\{\{|\}\}|Undefined|Warning:|Notice:|Array\b', t)):
            ok(False, f'Mail an {m["to"]}: Kopfzeilen oder Inhalt fehlerhaft ({str(m["msg"]["Subject"])[:60]})')
    ok(all(mail_html(m) for m in mails), 'Mails: jede Mail hat einen HTML-Teil')
    ok(len(portal) == 1 and portal[0]['mk'] == '1' and portal[0]['body'].get('email') == 'check.e2e@example.org' and portal[0]['body'].get('einwilligung') is True, f'Portal: genau ein Lead aus der Berichtsanfrage mit Kopf X-MK und Einwilligung ({len(portal)})')
    ok(not any(p['body'].get('email') in ('erika.e2e@example.org', 'bea.e2e@example.org', 'carla.e2e@example.org') for p in portal), 'Portal: Kontakt-, Bewerbungs- und Checklistenformular gehen nicht ins Portal')
    lines = [json.loads(l) for l in open(LOG, encoding='utf-8')] if os.path.exists(LOG) else []
    ok(len(lines) == 5 and all(l.get('sent') for l in lines), f'Protokoll: {len(lines)} Zeilen, alle als versendet vermerkt')

    # Wochenbericht (Kommandozeile)
    w = subprocess.run(['php', *php_flags, os.path.join(ROOT, 'dist', 'api', 'wochenbericht.php'), '--dry'], env=env, capture_output=True, text=True, timeout=30)
    ok(w.returncode == 0 and 'Anfragen' in w.stdout and not re.search(r'Warning|Fatal|Notice', w.stdout + w.stderr), 'Wochenbericht: Trockenlauf liefert Text ohne Fehler')
    n = len(mails); w = subprocess.run(['php', *php_flags, os.path.join(ROOT, 'dist', 'api', 'wochenbericht.php')], env=env, capture_output=True, text=True, timeout=30); time.sleep(0.5)
    ok(w.returncode == 0 and len(mails) == n + 1 and 'Wochenbericht' in str(mails[-1]['msg']['Subject']), 'Wochenbericht: wird per Mail versendet')

    # Fehlerfälle von anfrage.php direkt
    def post(path, body, hdr=None):
        rq = urllib.request.Request(base + path, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', **(hdr or {})})
        try:
            with urllib.request.urlopen(rq, timeout=30) as rr: return rr.status, json.loads(rr.read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')
    n = len(mails)
    ok(post('/api/anfrage.php', {'quelle': 'Kontaktformular', 'name': 'X', 'email': 'kaputt', 'einwilligung': 'ja', 'unternehmer': 'ja'})[0] == 422, 'anfrage.php: ungültige E-Mail wird abgelehnt (422)')
    ok(post('/api/anfrage.php', {'quelle': 'Kontaktformular', 'name': 'X', 'email': 'a@example.org', 'unternehmer': 'ja'})[1].get('error') == 'consent', 'anfrage.php: ohne Einwilligung abgelehnt')
    ok(post('/api/anfrage.php', {'quelle': 'Kontaktformular', 'name': 'X', 'email': 'a@example.org', 'einwilligung': 'ja'})[1].get('error') == 'business', 'anfrage.php: ohne Unternehmer-Bestätigung abgelehnt')
    ok(post('/api/anfrage.php', {'quelle': 'Kontaktformular', 'name': 'Bot', 'email': 'a@example.org', 'website': 'spam.example', 'einwilligung': 'ja', 'unternehmer': 'ja'})[0] == 200 and len(mails) == n, 'anfrage.php: Honeypot wird still angenommen, es geht keine Mail raus')
    ok(post('/api/check.php', {'url': ''})[0] == 422 and post('/api/check.php', {'url': 'http://127.0.0.1:1/'})[1].get('ok') is False, 'check.php: leere und unerreichbare Adresse werden sauber gemeldet')

    # Aufräumen darf nach der Prüfung keine Datei der laufenden Prüfungen löschen und nichts übrig lassen, was Personendaten enthält
    ok(not glob.glob(os.path.join(TMP, 'mx-*.json.tmp')), 'keine halbfertigen Zwischendateien im temporären Ordner')

    # PHP-Fehlerprotokoll: jede Warnung, jeder Hinweis, jeder Fehler ist ein Befund
    err = open(PHPERR, encoding='utf-8').read().strip() if os.path.exists(PHPERR) else ''
    ok(err == '', 'PHP-Fehlerprotokoll leer (keine Warnungen, Hinweise, Fehler)' + ('' if not err else ':\n' + '\n'.join(err.splitlines()[:12])))
finally:
    for p in procs: p.terminate()
    for p in procs:
        try: p.wait(timeout=5)
        except Exception: p.kill()

print('alle bestanden' if not fails else f'{len(fails)} Fehler'); sys.exit(1 if fails else 0)
