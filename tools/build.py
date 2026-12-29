#!/usr/bin/env python3
"""Markentrix · statischer Build.

    python3 tools/build.py          # baut dist/
    python3 tools/build.py --check  # baut und prüft interne Links/Anker

Quellen:
  src/layout.html        gemeinsames Gerüst (Header, Footer, Modal)
  src/pages/**/*.html    eine Datei je Seite: Front-Matter (--- … ---) + Inhalt von <main>
  src/partials/*.html    wiederverwendbare Bausteine, im Inhalt per {{> name}} einbinden
  static/                wird 1:1 nach dist/ kopiert (assets, fonts, img, robots.txt, _headers …)

Front-Matter-Schlüssel: title, description, path (URL-Pfad, z. B. /preise), robots,
og_type, body_class, design (Gestaltungsgruppe für assets/mx-premium.css, sonst automatisch aus dem Pfad, siehe design_for), lastmod (YYYY-MM-DD), sitemap (true/false), ld (JSON-LD-Block),
layout (lp = schlankes Layout ohne Menü für Anzeigen-Seiten), head_extra (zusätzliche Head-Zeilen), footer_cta (false blendet den Kontaktblock vor der Fußzeile aus; er entfällt ohnehin, wenn die Seite mit dem Abschlussband id="cta-title" endet).
"""
import json, os, re, shutil, sys, time, html, datetime, math
from html.parser import HTMLParser
try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, STATIC, DIST = (os.path.join(ROOT, p) for p in ('src', 'static', 'dist'))
SITE = 'https://markentrix.de'
BUILD = time.strftime('%Y%m%d%H%M')

def today_berlin():
    """Heutiges Datum in Berlin (für befristete Angebote). Zum Testen mit MX_TODAY=JJJJ-MM-TT überschreibbar."""
    forced = os.environ.get('MX_TODAY')
    if forced:
        return datetime.date.fromisoformat(forced)
    return datetime.datetime.now(ZoneInfo('Europe/Berlin') if ZoneInfo else None).date()

DEAL_RE = re.compile(r'<(a|section)\b[^>]*\bdata-deal-until="(\d{4}-\d{2}-\d{2})"[^>]*>.*?</\1>\s*', re.S)

CARD_RE = re.compile(r'<a class="((?:card card--hover[^"]*|post-card))"([^>]*?)\bhref="([^"]+)"([^>]*)>(.*?)</a>', re.S)

EYEBROW_RE = re.compile(r'<span class="eyebrow">[^<]*</span>\s*(?=<h[12]\b)')
def strip_eyebrows(s):
    """Kleine Großbuchstaben-Zeilen direkt über einer H1/H2 entfallen (Umsetzungsvorgabe 30.11.2026: die Überschrift trägt allein)."""
    return EYEBROW_RE.sub('', s)

def card_links(s):
    """Karten, die als ganzer Block ein Link sind, bekommen den Link nur auf der Überschrift (kurzer, aussagekräftiger Linktext).
    Die ganze Karte bleibt klickbar (Überlagerung per CSS .card-link::after). Betrifft alle Karten mit genau einer H3."""
    def conv(m):
        cls, before, href, after, inner = m.groups()
        rest = before + after
        heading = r'<h([23])([^>]*)>(.*?)</h\1>'
        if len(re.findall(heading, inner, flags=re.S)) != 1 or '<a ' in inner: return m.group(0)
        # Attributes referring to the link stay on the actual link. Layout and filter attributes stay on the wrapper.
        link_pattern = r'\s+(?:target|rel|aria-label|title)="[^"]*"'
        link_attrs = ''.join(re.findall(link_pattern, rest))
        div_attrs = re.sub(link_pattern, '', rest)
        # Don't change cards with JS-specific link actions without a dedicated test.
        if re.search(r'data-(?:open-modal|stufe|aktion|bedarf|branche)', rest): return m.group(0)
        inner = re.sub(heading, lambda h: f'<h{h.group(1)}{h.group(2)}><a class="card-link" href="{href}"{link_attrs}>{h.group(3)}</a></h{h.group(1)}>', inner, count=1, flags=re.S)
        return f'<div class="{cls}"{div_attrs}>{inner}</div>'
    return CARD_RE.sub(conv, s)

CMP_RE = re.compile(r'(<table class="cmp(?: [^"]*)?"[^>]*>)(.*?)(</table>)', re.S)

def cmp_labels(s):
    """Vergleichstabellen (class="cmp") bekommen an jeder Zelle die Spaltenüberschrift als data-label.
    Am Handy zeigt das CSS die Zeilen als gestapelte Karten (Spaltenname über dem Wert) statt als seitlich scrollende Tabelle."""
    def tag(x): return re.sub(r'<[^>]+>', '', x).replace('&amp;', '&').strip()
    def conv(m):
        head, inner, tail = m.groups()
        if 'cmp--einzeln' in head: return m.group(0)
        th = re.search(r'<thead>.*?</thead>', inner, re.S)
        if not th: return m.group(0)
        labels = [tag(x) for x in re.findall(r'<th\b[^>]*>(.*?)</th>', th.group(0), re.S)]
        def row(r):
            col = [0]
            def cell(c):
                attrs = c.group(2); text = c.group(3)
                span = re.search(r'colspan="(\d+)"', attrs); n = int(span.group(1)) if span else 1
                i = col[0]; col[0] += n
                if c.group(1) == 'th' or n != 1 or i >= len(labels) or not labels[i]: return c.group(0)
                lab = labels[i].replace('"', '&quot;')
                return f'<td data-label="{lab}" data-col="{i}"{attrs}>{text}</td>'
            return re.sub(r'<(td|th)\b([^>]*)>(.*?)</\1>', cell, r.group(0), flags=re.S)
        body = re.sub(r'<tr\b.*?</tr>', row, inner[th.end():], flags=re.S)
        return head + inner[:th.end()] + body + tail
    return CMP_RE.sub(conv, s)

def expire_deals(s):
    """Befristete Angebote (data-deal-until, gültig bis einschließlich dieses Tages) werden nach Fristende schon beim Bauen entfernt,
    nicht nur im Browser per Skript. Das Skript im Browser bleibt als zweite Sicherung für Seiten, die zwischen zwei Builds ablaufen."""
    today = today_berlin()
    return DEAL_RE.sub(lambda m: '' if datetime.date.fromisoformat(m.group(2)) < today else m.group(0), s)

LOGO = ('<svg viewBox="0 0 48 48" fill="none" aria-hidden="true"><defs><linearGradient id="mxg{n}" x1="9" y1="40" x2="39" y2="9" gradientUnits="userSpaceOnUse">'
        '<stop stop-color="#28C7F7"/><stop offset="1" stop-color="#8B5CF6"/></linearGradient></defs>'
        '<path d="M11 38V13.5L23.5 26.5L31 18.5" stroke="url(#mxg{n})" stroke-width="5.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M31 38V18.5" stroke="url(#mxg{n})" stroke-width="5.6" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M31 18.5L37 12.5M37 12.5L30.5 12.5M37 12.5L37 19" stroke="url(#mxg{n})" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>')

FM_RE = re.compile(r'^---\s*\n(.*?)\n---\s*\n', re.S)


def parse_front_matter(text):
    m = FM_RE.match(text)
    if not m:
        raise SystemExit('Front-Matter fehlt')
    meta, body = {}, text[m.end():]
    key, buf = None, []
    for line in m.group(1).split('\n'):
        if key and (line.startswith('  ') or line.strip() == '' and buf):
            buf.append(line[2:] if line.startswith('  ') else '')
            continue
        if key:
            meta[key] = '\n'.join(buf).strip() if buf else meta[key]
        key, buf = None, []
        if ':' in line:
            k, v = line.split(':', 1)
            key, v = k.strip(), v.strip()
            if v == '|':
                buf = []
                meta[key] = ''
            else:
                meta[key] = v
                key = None
    if key:
        meta[key] = '\n'.join(buf).strip()
    return meta, body


class ReadingText(HTMLParser):
    """Artikeltext ohne Navigation, Metadaten, Quellenliste oder Seiten-CTA.

    Überschrift, Einleitung, Artikel, Praxisabschnitt und FAQ zählen. Die
    geschätzte Lesedauer verwendet einheitlich 200 Wörter pro Minute
    (aufgerundet). Kein externes Paket und keine Nutzermessung erforderlich.
    """
    VOID = frozenset('area base br col embed hr img input link meta param source track wbr use'.split())

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.text = [], []
        self.sources = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id') == 'quellen':
            self.sources = True
        if tag not in self.VOID:
            self.stack.append((tag, attrs.get('class', '').split()))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.sources or not data.strip() or any(tag in ('script', 'style', 'svg', 'nav') or
                'post-meta' in classes for tag, classes in self.stack):
            return
        if any(tag == 'h1' or (tag == 'p' and 'lead' in classes) or
                (tag == 'article' and 'prose' in classes and not self.sources)
                for tag, classes in self.stack):
            self.text.append(data)


def reading_time(body):
    parser = ReadingText()
    parser.feed(body)
    words = len(re.findall(r"\b[\w]+(?:[-’'][\w]+)*\b", ' '.join(parser.text)))
    if not words:
        raise ValueError('Kein lesbarer Artikeltext')
    return max(1, math.ceil(words / 200))


def blog_reading_times(parsed):
    """Eine Quelle für Artikel und Blog-Übersicht, vor dem Rendern."""
    minutes = {meta['path']: reading_time(body) for meta, body, _ in parsed
               if meta['path'].startswith('/blog/')}
    result = []
    for meta, body, rel in parsed:
        path = meta['path']
        if path in minutes:
            body = body.replace('{{reading_time}}', str(minutes[path]))
        elif path == '/blog':
            body = re.sub(r'\{\{reading_time:(/blog/[a-z0-9-]+)\}\}',
                          lambda m: str(minutes[m.group(1)]), body)
        result.append((meta, body, rel))
    return result


def load_partials():
    parts = {}
    pdir = os.path.join(SRC, 'partials')
    if os.path.isdir(pdir):
        for f in os.listdir(pdir):
            if f.endswith('.html'):
                parts[f[:-5]] = open(os.path.join(pdir, f), encoding='utf-8').read().strip()
    return parts


def og_image_path(path):
    """Vorschaubild je Seite: static/img/og/<name>.png (erzeugt von tools/og.mjs), sonst das allgemeine Bild."""
    name = 'home' if path == '/' else path.strip('/').replace('/', '-')
    if os.path.isfile(os.path.join(STATIC, 'img', 'og', name + '.png')):
        return f'/img/og/{name}.png'
    return '/og-image.png'


FOOTER_CTA = '''    <div class="footer-cta">
      <span class="eyebrow">Nächster Schritt</span>
      <p class="footer-cta-title">Lassen Sie uns über Ihre Website sprechen.</p>
      <div class="footer-cta-links"><a href="tel:+4917620370429">0176&nbsp;20370429</a><a href="mailto:info@markentrix.de">info@markentrix.de</a></div>
      <p class="small muted">Mo–Do 09:00–17:00 Uhr, Fr 09:00–15:00 Uhr · Rückmeldung werktags innerhalb von 24 Stunden</p>
    </div>
'''



def seitenuebersicht(pages):
    """Alle indexierbaren Seiten nach Gruppen: HTML-Seitenübersicht für Besucher und als interne Verlinkung."""
    items = []
    for meta, rel in pages:
        if meta.get('sitemap', 'true').lower() == 'false' or 'noindex' in meta.get('robots', ''):
            continue
        pth = meta.get('path', '/')
        name = re.sub(r'\s*\|\s*Markentrix(?: Blog)?\s*$', '', meta['title'])
        items.append((pth, name))
    items.sort()
    def grp(pth):
        if pth.startswith('/blog/'): return 'Blog'
        if pth.startswith('/leistungen/'): return 'Leistungen'
        if pth in ('/impressum', '/datenschutz', '/agb'): return 'Rechtliches'
        if pth.startswith('/website-') and pth not in ('/website-check', '/website-checkliste'): return 'Branchen'
        if pth == '/branchen': return 'Branchen'
        if pth.startswith('/ki-marketing-') or pth in ('/seo-celle', '/seo-braunschweig'): return 'Regionen'
        if pth in ('/website-check', '/website-checkliste', '/seo-checkliste', '/roi-rechner'): return 'Werkzeuge und Checklisten'
        return 'Unternehmen'
    order = ['Unternehmen', 'Leistungen', 'Branchen', 'Regionen', 'Werkzeuge und Checklisten', 'Blog', 'Rechtliches']
    groups = {g: [] for g in order}
    for pth, name in items:
        groups[grp(pth)].append((pth, name))
    out = []
    for g in order:
        lis = []
        for pth, name in groups[g]:
            deep = g == 'Leistungen' and pth.count('/') >= 3
            lis.append(f'<li{" class=\"sub\"" if deep else ""}><a href="{pth}">{html.escape(name)}</a></li>')
        out.append(f'<section aria-labelledby="so-{g[:3].lower()}"><h2 id="so-{g[:3].lower()}">{g}</h2><ul class="sitemap-list">{"".join(lis)}</ul></section>')
    return '\n'.join(out)

# Gestaltungsgruppe je Seite (steuert die Schicht assets/mx-premium.css über body[data-mx-design]).
# Reihenfolge: Front-Matter-Feld "design", dann Einzelseiten, dann Pfadregeln.
DESIGN_SEITEN = {
    '/': 'home', '/kontakt': 'contact',
    '/agb': 'legal', '/datenschutz': 'legal', '/impressum': 'legal',
    '/preise': 'pricing', '/leistungsumfang': 'pricing',
    '/referenzen': 'portfolio', '/ueber-uns': 'people', '/partner-werden': 'people',
    '/branchen': 'industry', '/website-autowerkstatt': 'industry', '/website-b2b-dienstleister': 'industry', '/website-handwerker': 'industry',
    '/ki-checkliste': 'tool', '/roi-rechner': 'tool', '/seo-checkliste': 'tool', '/website-check': 'tool', '/website-checkliste': 'tool',
    '/mittelstand': 'hub', '/portal': 'hub', '/prozess': 'hub',
    '/sicherheit': 'detail', '/seo-celle': 'detail', '/seo-braunschweig': 'detail',
    '/blog': 'resource', '/faq': 'resource', '/danke': 'resource', '/seitenuebersicht': 'resource', '/404': 'resource',
}
DESIGN_GRUPPEN = {'home', 'contact', 'legal', 'pricing', 'portfolio', 'people', 'industry', 'tool', 'hub', 'detail', 'resource', 'article', 'landing'}

def design_for(path):
    path = '/' + path.strip('/') if path.strip('/') else '/'
    if path in DESIGN_SEITEN: return DESIGN_SEITEN[path]
    if path.startswith('/blog/'): return 'article'
    if path.startswith('/lp/'): return 'landing'
    if path.startswith('/referenzen/'): return 'portfolio'
    if path.startswith('/ki-marketing-'): return 'detail'
    if path.startswith('/leistungen/'):
        return 'hub' if path.count('/') == 2 else 'detail'
    return 'resource'

def design_attr(meta):
    d = meta.get('design') or design_for(meta.get('path', '/'))
    if d not in DESIGN_GRUPPEN: raise SystemExit(f"Unbekannte Gestaltungsgruppe '{d}' in {meta.get('path')}")
    return f' data-mx-design="{d}"'

def render(layout, meta, body, partials, overview=''):
    def sub_partials(s):
        # bis zu drei Ebenen: ein Baustein darf andere Bausteine einbinden (z. B. Illustration im Vorher-nachher-Regler)
        for _ in range(3):
            n = re.sub(r'\{\{>\s*([\w-]+)\s*\}\}', lambda m: partials.get(m.group(1), f'<!-- partial {m.group(1)} fehlt -->'), s)
            if n == s:
                break
            s = n
        return s
    body = cmp_labels(card_links(strip_eyebrows(expire_deals(sub_partials(body)))))
    path = meta.get('path', '/')
    canonical = SITE + path
    ld = meta.get('ld', '').strip()
    if ld:
        json.loads(ld)  # validieren
        ld = '<script type="application/ld+json">' + ld + '</script>'
    vals = {
        'title': html.escape(meta['title'], quote=True),
        'description': html.escape(meta['description'], quote=True),
        'canonical': canonical,
        'robots': meta.get('robots', 'index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1'),
        'og_type': meta.get('og_type', 'website'),
        'og_image': SITE + og_image_path(path),
        'body_class': meta.get('body_class', ''),
        'design_attr': design_attr(meta),
        'head_extra': meta.get('head_extra', ''),
        'ld_json': ld,
        'content': body,
        'footer_cta': '' if (meta.get('footer_cta', '').lower() == 'false' or 'id="cta-title"' in body) else FOOTER_CTA,
        'build': BUILD,
        'seitenuebersicht': overview,
    }
    out = layout
    n = [0]
    def logo(_):
        n[0] += 1
        return LOGO.format(n=n[0])
    out = re.sub(r'\{\{logo\}\}', logo, out)
    out = sub_partials(out)
    for k, v in vals.items():
        out = out.replace('{{' + k + '}}', v)
    left = re.findall(r'\{\{[^}]+\}\}', out)
    if left:
        raise SystemExit(f'Unaufgelöste Platzhalter in {path}: {left[:5]}')
    return out


def version_beispiele():
    """Beispielseiten: demo.css und demo.js erhalten eine Inhalts-Version in der Adresse, damit Browser nach Änderungen nie alte Dateien zu neuem HTML laden."""
    import hashlib
    base = os.path.join(DIST, 'beispiel')
    if not os.path.isdir(base):
        return
    for d in sorted(os.listdir(base)):
        page = os.path.join(base, d, 'index.html')
        if not os.path.isfile(page):
            continue
        t = open(page, encoding='utf-8').read()
        for name in ('demo.css', 'demo.js'):
            p = os.path.join(base, d, name)
            if os.path.isfile(p):
                v = hashlib.sha1(open(p, 'rb').read()).hexdigest()[:8]
                t = t.replace(f'/beispiel/{d}/{name}"', f'/beispiel/{d}/{name}?v={v}"')
        open(page, 'w', encoding='utf-8').write(t)


def minify_assets():
    """Stylesheet und Skripte der Website im Ausgabeordner verkleinern (Quellen unter static/ bleiben lesbar).
    Benötigt `pip install rcssmin rjsmin`; ohne diese Pakete bleiben die Dateien unverändert."""
    try:
        import rcssmin, rjsmin
    except ImportError:
        print('Hinweis: rcssmin/rjsmin nicht installiert, Dateien werden nicht verkleinert.')
        return
    adir = os.path.join(DIST, 'assets')
    for name in sorted(os.listdir(adir)):
        path = os.path.join(adir, name)
        if name.endswith('.css'): fn = rcssmin.cssmin
        elif name.endswith('.js'): fn = rjsmin.jsmin
        else: continue
        src = open(path, encoding='utf-8').read()
        open(path, 'w', encoding='utf-8').write(fn(src))


def build(check=False):
    layout = open(os.path.join(SRC, 'layout.html'), encoding='utf-8').read()
    layout_lp = open(os.path.join(SRC, 'layout-lp.html'), encoding='utf-8').read()  # schlankes Layout für Anzeigen-Seiten (layout: lp)
    partials = load_partials()
    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST)
    minify_assets()
    version_beispiele()
    parsed = []
    for dirpath, _, files in os.walk(os.path.join(SRC, 'pages')):
        for f in sorted(files):
            if not f.endswith('.html'):
                continue
            src = os.path.join(dirpath, f)
            meta, body = parse_front_matter(open(src, encoding='utf-8').read())
            rel = os.path.relpath(src, os.path.join(SRC, 'pages'))
            meta.setdefault('path', '/' if rel == 'index.html' else '/' + rel[:-5])
            parsed.append((meta, body, rel))
    parsed = blog_reading_times(parsed)
    overview = seitenuebersicht([(m, r) for m, _, r in parsed])
    pages = []
    for meta, body, rel in parsed:
        out_path = os.path.join(DIST, rel)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        html_out = render(layout_lp if meta.get('layout') == 'lp' else layout, meta, body, partials, overview)
        open(out_path, 'w', encoding='utf-8').write(html_out)
        pages.append((meta, rel, html_out))
    # Sitemap
    urls = []
    for meta, rel, _ in pages:
        if meta.get('sitemap', 'true').lower() == 'false' or 'noindex' in meta.get('robots', ''):
            continue
        loc = SITE + meta['path']
        urls.append(f'  <url><loc>{loc}</loc><lastmod>{meta.get("lastmod", time.strftime("%Y-%m-%d"))}</lastmod></url>')
    open(os.path.join(DIST, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + '\n'.join(urls) + '\n</urlset>\n')
    # RSS-Feed der Blogbeiträge (Veröffentlichungsdatum aus article:published_time)
    items = []
    for meta, rel, _ in pages:
        pth = meta.get('path', '')
        if not pth.startswith('/blog/'):
            continue
        m = re.search(r'article:published_time" content="(\d{4}-\d{2}-\d{2})"', meta.get('head_extra', ''))
        if not m:
            continue
        items.append((m.group(1), meta, SITE + pth))
    items.sort(key=lambda x: x[0], reverse=True)
    def rfc822(d):
        return time.strftime('%a, %d %b %Y 08:00:00 +0000', time.strptime(d, '%Y-%m-%d'))
    esc = lambda t: html.escape(t, quote=False)
    feed = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
            '<title>Markentrix Blog</title>', f'<link>{SITE}/blog</link>',
            '<description>Praxiswissen zu Website, SEO, GEO, Marke und KI-Automatisierung für lokale Unternehmen.</description>',
            '<language>de-DE</language>', f'<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/>']
    if items:
        feed.append(f'<lastBuildDate>{rfc822(items[0][0])}</lastBuildDate>')
    for d, meta, url in items:
        title = meta['title'].replace(' | Markentrix Blog', '')
        feed.append(f'<item><title>{esc(title)}</title><link>{url}</link><guid isPermaLink="true">{url}</guid><pubDate>{rfc822(d)}</pubDate><description>{esc(meta["description"])}</description></item>')
    feed.append('</channel></rss>')
    open(os.path.join(DIST, 'feed.xml'), 'w', encoding='utf-8').write('\n'.join(feed) + '\n')
    print(f'{len(pages)} Seiten gebaut, {len(urls)} in der Sitemap, {len(items)} Beiträge im Feed → dist/')
    if check:
        return check_links(pages)
    return 0


def check_links(pages):
    known = {'/': 'index.html'}
    ids = {}
    for meta, rel, out in pages:
        known[meta['path']] = rel
        ids[meta['path']] = set(re.findall(r'\sid="([^"]+)"', out))
    for dirpath, _, files in os.walk(DIST):
        for f in files:
            p = '/' + os.path.relpath(os.path.join(dirpath, f), DIST).replace(os.sep, '/')
            known[p] = f
            if f == 'index.html':
                known[p[:-len('index.html')]] = f  # Verzeichnis-Link mit Schrägstrich
                if p != '/index.html':
                    known[p[:-len('/index.html')]] = f  # Verzeichnis ohne Schrägstrich (der Server liefert sie so aus)
    errors = 0
    for meta, rel, out in pages:
        for href in re.findall(r'(?:href|src)="([^"]+)"', out):
            if href.startswith(('http', 'mailto:', 'tel:', 'data:', '//')):
                continue
            h = href.split('?')[0]
            target, _, frag = h.partition('#')
            if target == '':
                target = meta['path']
            if target not in known:
                print(f'  ✗ {meta["path"]}: Link-Ziel fehlt: {href}'); errors += 1; continue
            if frag and target in ids and frag not in ids[target] and frag not in ('main', 'cookie-einstellungen', 'potenzial-check'):
                print(f'  ✗ {meta["path"]}: Anker fehlt: {href}'); errors += 1
        h1 = re.findall(r'<h1[\s>]', out)
        if len(h1) != 1:
            print(f'  ✗ {meta["path"]}: {len(h1)} h1-Elemente'); errors += 1
        if len(meta['title']) > 65:
            print(f'  ! {meta["path"]}: Titel {len(meta["title"])} Zeichen')
        if len(meta['description']) > 160:
            print(f'  ! {meta["path"]}: Description {len(meta["description"])} Zeichen')
    print('Linkcheck: ' + ('ok' if not errors else f'{errors} Fehler'))
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(build(check='--check' in sys.argv))
