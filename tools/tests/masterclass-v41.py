"""Read-only V4.1 check of built output, with optional V4 reference directory."""
from pathlib import Path
from lxml import html, etree
import re, sys, json, collections, importlib.util
root = Path(__file__).resolve().parents[2]
dist = root/'dist'
spec = importlib.util.spec_from_file_location('mxbuild',root/'tools/build.py')
build = importlib.util.module_from_spec(spec); spec.loader.exec_module(build)
errors=[]
def need(ok,msg):
    if not ok: errors.append(msg)
def parsed(p): return html.parse(str(p))
def text(node): return ' '.join(node.text_content().split())
overview=parsed(dist/'blog.html')
links=overview.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," post-card ")]')
times={}
for card in links:
    href=card.xpath('string(.//h3/a/@href)') or card.xpath('string(.//h2/a/@href)')
    minute=next((m for node in card.xpath('.//div[contains(@class,"post-meta")]/span') if (m:=re.fullmatch(r'(\d+) Min\.',text(node)))),None)
    need(bool(href and minute),'Blogkarte ohne URL oder Lesezeit')
    if href and minute: times[href]=int(minute[1])
need(len(times)==17,f'Blogübersicht {len(times)} statt 17')
for p in sorted((root/'src/pages/blog').glob('*.html')):
    meta,body=build.parse_front_matter(p.read_text())
    out=parsed(dist/'blog'/p.name)
    m=next((m for node in out.xpath('//div[contains(@class,"post-meta")]/span') if (m:=re.fullmatch(r'(\d+) Min\. Lesezeit',text(node)))),None)
    expect=build.reading_time(body)
    need(bool(m) and int(m[1])==expect==times.get(meta['path']),f'Lesezeit {p.name}')
    need('{{reading_time}}' in body,'Manuell gepflegte Lesezeit: '+p.name)
# A deterministic independent example, exactly 201 words plus ignored metadata/sources.
need(build.reading_time('<h1>Ein Wort</h1><p class="lead">Einleitung</p><article class="prose">'+(' Wort'*198)+'<h2 id="quellen">Quellen</h2>'+(' ignoriert'*300)+'</article><p class="lead">'+(' CTA'*300)+'</p>')==2,'Wortzählung/Grenzwert')
home=parsed(dist/'index.html')
need(len(home.xpath('//h1'))==1 and 'Webdesign' in text(home.xpath('//h1')[0]) and 'Mehr Anfragen' not in text(home.xpath('//h1')[0]),'H1 und Claim getrennt')
need(bool(home.xpath('//div[contains(@class,"mx-home-actions")]/a[@href="/preise#stufen"]')),'Hero-Preislink fehlt')
need(bool(home.xpath('//div[contains(@class,"mx-home-actions")]/a[@data-open-modal]')),'Buchungs-CTA fehlt')
mittel=parsed(dist/'mittelstand.html')
need(len(mittel.xpath('//dl[contains(@class,"mx-role-list")]/div'))==3,'Rollenübersicht')
need(bool(mittel.xpath('//figure[contains(@class,"portal-shot")]/figcaption[contains(.,"fiktiven Daten")]')),'Portalhinweis')
prices=parsed(dist/'preise.html')
need(len(prices.xpath('//article[contains(concat(" ",normalize-space(@class)," ")," tier ")]/div[contains(@class,"mx-tier-head")]'))==3,'Drei Stufen')
need(all(x in text(prices.xpath('//main')[0]) for x in ('4.490 €','5.490 €','6.480 €','89 €','400 €','750 €','249 €','399 €','599 €')),'Preise')
for p in sorted((dist).rglob('*.html')):
    d=parsed(p)
    canon=d.xpath('string(//link[@rel="canonical"]/@href)')
    if not canon: continue
    for img in d.xpath('//img[contains(@src,"referenz-elbdetail-desktop-")]'):
        w,h=int(img.get('width')),int(img.get('height'))
        need(w==h*2,f'Unpassende ElbDetail-Bildmaße: {p}')
    for img in d.xpath('//img[contains(@src,"referenz-elbdetail-handy-")]'):
        w,h=int(img.get('width')),int(img.get('height'))
        need(w*520==h*360,f'Unpassende ElbDetail-Mobilmaße: {p}')
    need('{{reading_time' not in p.read_text(),f'Offener Platzhalter: {p}')
def urls(r):return set(etree.parse(str(r/'dist/sitemap.xml')).xpath('//*[local-name()="loc"]/text()'))
need(len(urls(root))==88,'Sitemap 88 URLs')
if len(sys.argv)>1:
    old=Path(sys.argv[1]).resolve()
    need(urls(root)==urls(old),'Sitemap-URL-Menge verändert')
    before=set(p.relative_to(old/'dist') for p in (old/'dist').rglob('*.html'))
    after=set(p.relative_to(dist) for p in dist.rglob('*.html'))
    need(before==after,'HTML-URL-Menge verändert')
    for rel in before&after:
        a,b=parsed(old/'dist'/rel),parsed(dist/rel)
        for xpath in ['string(//title)','string(//link[@rel="canonical"]/@href)','string(//meta[@name="robots"]/@content)']:
            need(a.xpath(xpath)==b.xpath(xpath),f'Schutzfeld geändert: {rel} {xpath}')
    for name in ('api','assets/consent.js','assets/site.js'):
        path=root/'static'/name;orig=old/'static'/name
        if path.is_dir():
            for new in path.rglob('*'):
                if new.is_file():need(new.read_bytes()==(orig/new.relative_to(path)).read_bytes(),f'Backend geändert: {new.name}')
        else:need(path.read_bytes()==orig.read_bytes(),f'Geschütztes Skript geändert: {name}')
    # Price paragraphs, all tier bodies and conditions unchanged, except the new introductory copy.
    old_price=parsed(old/'dist/preise.html')
    a=old_price.xpath('//main')[0];b=prices.xpath('//main')[0]
    for el in a.xpath('.//p[contains(concat(" ",normalize-space(@class)," ")," lead ")]')[:1]:el.drop_tree()
    for el in b.xpath('.//p[contains(concat(" ",normalize-space(@class)," ")," lead ")]')[:1]:el.drop_tree()
    need(text(a)==text(b),'Preis-/Leistungsbedingungen wurden außerhalb der Einleitung verändert')
for e in errors:print('FEHLER',e)
print('V4.1: 17 Lesezeiten, 88 Sitemap-URLs, Hero, Rollen, Referenzbilder, Preis-/API-Schutz:',len(errors),'Fehler')
raise SystemExit(bool(errors))
