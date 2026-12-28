"""Test des Website-Check-Backends (api/check.php, api/messung.php) mit echtem PHP gegen lokale Testseiten.

Startet drei lokale PHP-Server (Testseite, Attrappe der PageSpeed-API, dist mit den API-Dateien), prüft die Diagnosen und beendet nur diese
eigenen Prozesse. Braucht PHP mit curl, dom, mbstring und einen frischen Build (python3 tools/build.py). Kein Zugriff auf fremde Server.
"""
import json, os, subprocess, sys, time, glob, urllib.request, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIX = os.path.join(ROOT, 'tools', 'tests', 'fixtures')
P_SITE, P_PSI, P_API = 8781, 8782, 8783
procs = []; fails = []; TMP = tempfile.mkdtemp(prefix='mx-test-')  # eigenes, isolierte Temp-Verzeichnis der API (TMPDIR)

def ok(c, m):
    print(('OK     ' if c else 'FEHLER ') + m)
    if not c: fails.append(m)

def start(args, env=None):
    e = dict(os.environ); e.update(env or {})
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=e); procs.append(p); return p

def post(path, body, port=P_API):
    req = urllib.request.Request(f'http://127.0.0.1:{port}{path}', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b'{}')

def cleanup_tmp():
    for pat in ('mx-check-*.json', 'mx-psi-*.json', 'mx-report-*.json'):
        for f in glob.glob(os.path.join(TMP, pat)):
            try: os.unlink(f)
            except OSError: pass

def run_check(path):
    cleanup_tmp()
    st, r = post('/api/check.php', {'url': f'http://127.0.0.1:{P_SITE}{path}'})
    assert st == 200 and r.get('ok'), (st, r)
    rep = json.load(open(os.path.join(TMP, f"mx-report-{r['token']}.json"), encoding='utf8'))
    items = [i for c in rep['categories'] for i in c['items']]
    return r, rep, items

def find(items, key): return [i for i in items if key in i['title']]

try:
    if subprocess.run(['php', '-v'], capture_output=True).returncode != 0: raise SystemExit('PHP fehlt')
    start(['php', '-S', f'127.0.0.1:{P_SITE}', os.path.join(FIX, 'check-testsite.php')])
    start(['php', '-S', f'127.0.0.1:{P_PSI}', os.path.join(FIX, 'psi-mock.php')])
    start(['php', '-S', f'127.0.0.1:{P_API}', '-t', os.path.join(ROOT, 'dist')],
          {'TMPDIR': TMP, 'MX_CHECK_ALLOW_PRIVATE': '1', 'MX_CHECK_NOTIFY': '0', 'MX_PSI_KEY': 'testkey', 'MX_PSI_ENDPOINT': f'http://127.0.0.1:{P_PSI}/psi'})
    time.sleep(1.5)

    # Unterseite mit relativen Links, mehreren Formularen, komprimiertem CSS mit mittlerer Cache-Dauer
    r, rep, it = run_check('/sub/index.html')
    ok(r.get('messung') is True, 'Messung: freigeschaltet, wenn MX_PSI_KEY gesetzt ist')
    links = [i for i in it if 'intern' in i['title'].lower() and 'links' in i['title'].lower()]
    ok(links and links[0]['status'] == 'ok', 'Relative Links einer Unterseite werden gegen die Dokument-Adresse aufgelöst (kein falscher Befund „tote Links“): ' + (links[0]['title'] if links else 'fehlt'))
    forms = find(it, 'Längstes Formular')
    ok(forms and 'Längstes Formular: 3 Felder' in forms[0]['title'] and '2 Formulare' in forms[0]['title'], 'Formulare einzeln gewertet, Dialog-Formular ignoriert: ' + (forms[0]['title'] if forms else 'fehlt'))
    ok(forms and 'Pflichtfelder' in forms[0]['title'], 'Pflichtfelder werden getrennt ausgewiesen')
    comp = find(it, 'komprimiert')
    ok(comp and comp[0]['status'] == 'ok' and 'Content-Encoding' in comp[0]['detail'], 'Komprimierung nur mit Content-Encoding-Beleg als „in Ordnung“ gewertet')
    ca = find(it, 'zwischengespeichert')
    ok(ca and ca[0]['status'] == 'ok' and 'mittlere Dauer' in ca[0]['title'], 'Cache: eine Stunde Speicherzeit gilt als vorhanden, nicht als „bei jedem Besuch neu geladen“')
    ok(not find(it, 'bei jedem Besuch'), 'Cache: keine absolute Falschaussage')

    # <base href>, fehlende Komprimierung, Cache-Prüfung bei jedem Aufruf, echter toter Link
    r, rep, it = run_check('/p2.html')
    links = [i for i in it if 'intern' in i['title'].lower() and 'links' in i['title'].lower()]
    ok(links and links[0]['status'] == 'bad' and '1 von 3' in links[0]['title'] and '/sub/nix.html' in links[0]['detail'], '<base href> wird beachtet; nur der wirklich tote Link wird gemeldet: ' + (links[0]['title'] if links else 'fehlt'))
    comp = find(it, 'unkomprimiert')
    ok(comp and comp[0]['status'] == 'warn', 'Unkomprimierte Datei ab 3 KB wird beanstandet')
    ca = find(it, 'Browser-Speicherzeit')
    ok(ca and 'no-cache' in ca[0]['detail'] and 'ETag' in ca[0]['detail'], 'Cache: „no-cache“ mit ETag wird als Prüfung bei jedem Aufruf beschrieben, nicht als fehlender Cache')

    # Messung: Fehlerursachen, Zwischenspeicherung, Ablauf
    for q, expect in (('quota', 'provider'), ('target', 'target'), ('runtime', 'target')):
        cleanup_tmp(); st, r = post('/api/check.php', {'url': f'http://127.0.0.1:{P_SITE}/sub/index.html?{q}'})
        st, m = post('/api/messung.php', {'token': r['token']})
        ok(m.get('ok') is False and m.get('error') == expect, f'Messung: Anbieterfehler „{q}“ wird als „{expect}“ gemeldet, ohne Schlüssel oder Rohtext: {m}')
    cleanup_tmp(); st, r = post('/api/check.php', {'url': f'http://127.0.0.1:{P_SITE}/sub/index.html?ok'})
    f = os.path.join(TMP, f"mx-report-{r['token']}.json")
    created = int(time.time()) - 3000; rep = json.load(open(f, encoding='utf8')); rep['created'] = created; json.dump(rep, open(f, 'w', encoding='utf8')); os.utime(f, (created, created))
    st, m = post('/api/messung.php', {'token': r['token']})
    ok(m.get('ok') is True and m.get('cats'), 'Messung: Ergebnis mit Werten')
    ok(abs(os.path.getmtime(f) - created) < 5, 'Speicherdauer: die Messung verlängert die Ablaufzeit des Ergebnisses nicht')
    rep = json.load(open(f, encoding='utf8')); rep['created'] = int(time.time()) - 7300; json.dump(rep, open(f, 'w', encoding='utf8'))
    st, m = post('/api/messung.php', {'token': r['token']})
    ok(st == 410 and m.get('error') == 'expired' and not os.path.exists(f), 'Speicherdauer: nach zwei Stunden nicht mehr abrufbar und gelöscht')
    st, m = post('/api/messung.php', {'token': 'zz'})
    ok(st == 422, 'Messung: ungültiger Token wird abgelehnt')

    # V5: widersprüchliche Cache-Direktiven (no-store/no-cache/0 Sekunden mit langer max-age) dürfen nicht als Speicherzeit zählen
    r, rep, it = run_check('/p3.html')
    ca = find(it, 'Browser-Speicherzeit')
    ok(ca and ca[0]['status'] == 'warn' and '„no-store“' in ca[0]['detail'] and 'Prüfung bei jedem Aufruf' in ca[0]['detail'] and not find(it, 'zwischengespeichert'),
       'Cache: no-store/no-cache/max-age=0/immutable+no-cache mit langer max-age zählen nicht als Speicherzeit: ' + (ca[0]['detail'][:120] if ca else 'fehlt'))
    ok(ca and '1 mit Prüfung bei jedem Aufruf' in ca[0]['detail'] and '1 mit „no-store“' in ca[0]['detail'], 'Cache: no-store und no-cache mit max-age werden einzeln gezählt')
    r, rep, it = run_check('/p5.html')
    ca = find(it, 'Browser-Speicherzeit')
    ok(ca and ca[0]['status'] == 'warn' and '2 mit Prüfung bei jedem Aufruf' in ca[0]['detail'] and not find(it, 'zwischengespeichert'), 'Cache: max-age=0 mit ETag und immutable zusammen mit no-cache zählen als Prüfung bei jedem Aufruf, nicht als lange Speicherzeit')
    r, rep, it = run_check('/p4.html')
    ca = find(it, 'zwischengespeichert')
    ok(ca and ca[0]['status'] == 'ok' and 'lange' in ca[0]['title'], 'Cache: eindeutig lange Speicherzeit (immutable, 30 Tage) wird positiv bewertet')

    # V5: Aufräumen darf die globale Stundendatei der Messung nicht nach dem kurzen IP-Fenster löschen
    cleanup_tmp()
    old = time.time() - 20 * 60
    keep = os.path.join(TMP, 'mx-psi-global.json'); gone = [os.path.join(TMP, n) for n in ('mx-psi-' + 'a' * 64 + '.json', 'mx-check-' + 'b' * 64 + '.json')]
    for f in [keep] + gone:
        json.dump([int(old)], open(f, 'w')); os.utime(f, (old, old))
    st, r = post('/api/check.php', {'url': f'http://127.0.0.1:{P_SITE}/sub/index.html'})
    ok(os.path.exists(keep), 'Aufräumen: 20 Minuten alte globale Stundendatei der Messung bleibt erhalten')
    ok(not any(os.path.exists(f) for f in gone), 'Aufräumen: abgelaufene IP-Zähler (älter als zehn Minuten) werden entfernt')
    old2 = time.time() - 3700; os.utime(keep, (old2, old2))
    post('/api/messung.php', {'token': 'a' * 32})  # gültiges Format, unbekannt: Aufräumen läuft vor der 410-Antwort
    ok(not os.path.exists(keep), 'Aufräumen: globale Stundendatei wird nach über einer Stunde entfernt')
finally:
    for p in procs: p.terminate()
    for p in procs:
        try: p.wait(timeout=5)
        except Exception: p.kill()
    cleanup_tmp()
    try: os.rmdir(TMP)
    except OSError: pass

print('alle bestanden' if not fails else f'{len(fails)} Fehler'); sys.exit(1 if fails else 0)
