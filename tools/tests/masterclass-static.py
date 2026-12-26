"""Zusätzliche Prüfung des von tools/build.py erzeugten dist (lxml erforderlich)."""
from pathlib import Path
from lxml import html
import json
from urllib.parse import urlsplit, unquote
root = Path(__file__).resolve().parents[2] / 'dist'
errors = []
files = sorted(root.rglob('*.html'))
for p in files:
    d = html.parse(str(p))
    ids = d.xpath('//*[@id]/@id')
    if len(set(ids)) != len(ids): errors.append((p,'duplicate id'))
    for el in d.xpath('//label[@for]'):
        if el.get('for') not in ids: errors.append((p,'label target',el.get('for')))
    for el in d.xpath('//img[not(@alt)]'): errors.append((p,'missing alt',el.get('src')))
    for el in d.xpath('//script[@type="application/ld+json"]'):
        try: json.loads(el.text or '')
        except ValueError as e: errors.append((p,'JSON-LD',str(e)))
    urls=d.xpath('//img/@src | //script/@src | //link[@rel="stylesheet"]/@href | //link[@rel="preload"]/@href | //video/@poster | //source/@src')
    for s in d.xpath('//*[@srcset]/@srcset'):
        urls.extend(part.strip().split()[0] for part in s.split(',') if part.strip())
    for u in urls:
        v=urlsplit(u)
        if v.scheme or v.netloc or not v.path: continue
        target=root / unquote(v.path[1:]) if v.path.startswith('/') else p.parent / unquote(v.path)
        if not target.is_file(): errors.append((p,'missing asset',u))
assert len(files)>0
for err in errors: print(*err)
print(f'{len(files)} HTML-Dateien: {len(errors)} Fehler bei Assets, Labels, IDs, Alt-Attributen und JSON-LD')
raise SystemExit(bool(errors))
