"""Final structure checks. No browser, no network, no live submissions."""
from pathlib import Path
from lxml import html, etree
from PIL import Image
from urllib.parse import urlsplit
from collections import Counter
import json,re
root=Path(__file__).resolve().parents[2]/'dist'
files=sorted(root.rglob('*.html')); sitemap=set(etree.parse(str(root/'sitemap.xml')).xpath('//*[local-name()="loc"]/text()'))
errors=[]; stats=Counter();titles={};canonicals=set()
norm=lambda s:' '.join(s.split())
for p in files:
 d=html.parse(str(p)); checks=[]
 canon=d.xpath('string(//link[@rel="canonical"]/@href)')
 title=norm(d.xpath('string(//title)'))
 robots=d.xpath('string(//meta[@name="robots"]/@content)').lower()
 desc=d.xpath('string(//meta[@name="description"]/@content)')
 main=d.xpath('//main')
 def need(ok,msg):
  if not ok:errors.append((str(p.relative_to(root)),msg))
 need(len(main)==1,'main');need(len(d.xpath('//h1'))==1,'h1')
 need(d.xpath('string(//html/@lang)').lower().startswith('de'),'lang')
 need(bool(title and desc and canon),'metadata')
 need(title not in titles,'duplicate title');titles[title]=p
 need(canon not in canonicals,'duplicate canonical');canonicals.add(canon)
 need(bool(d.xpath('//meta[@property="og:title"]')) and bool(d.xpath('//meta[@property="og:description"]')) and bool(d.xpath('//meta[@property="og:image"]')),'Open Graph')
 need((canon in sitemap)==('noindex' not in robots),'sitemap / robots mismatch')
 need(bool(d.xpath('//a[@href="/impressum"]')) and bool(d.xpath('//a[@href="/datenschutz"]')),'legal links')
 texts=norm(main[0].text_content()) if main else ''
 faq={}
 for q in d.xpath('//details[contains(concat(" ",normalize-space(@class)," ")," faq ")]'):
  name=norm(q.xpath('string(./summary)'));a=q.xpath('.//div[contains(concat(" ",normalize-space(@class)," ")," faq-body ")]')
  if a:faq[name]=norm(a[0].text_content())
 for s in d.xpath('//script[@type="application/ld+json"]'):
  data=json.loads(s.text)
  for n in data.get('@graph',[data]):
   if n.get('@type')=='FAQPage':
    stats['FAQ-Seiten']+=1
    for q in n.get('mainEntity',[]):
     stats['FAQ-Fragen']+=1
     name=q['name'];need(norm(name) in texts,'FAQ-Frage nicht sichtbar: '+name)
     if name in faq:need(norm(q['acceptedAnswer']['text'])==faq[name],'FAQ-Antwort abweichend: '+name)
 for img in d.xpath('//img[@src]'):
  u=urlsplit(img.get('src'));path=root/u.path.lstrip('/')
  if not u.scheme and not u.netloc and path.is_file() and path.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.avif'}:
   with Image.open(path) as im:w,h=im.size
   try:dw,dh=int(img.get('width')),int(img.get('height'))
   except (ValueError,TypeError):need(False,'Bildmaße fehlen '+u.path);continue
   need(abs((w/h)/(dw/dh)-1)<.035,'Bildproportion '+u.path)
 stats['HTML-Seiten']+=1
 if p.parent.name=='blog':
  need(bool(d.xpath('//aside[contains(@class,"mx-article-action")]//h2[@id="praxisaufgabe"]')),'Praxisabschnitt fehlt')
  need(bool(d.xpath('//a[@href="#praxisaufgabe"]')),'Praxisabschnitt im Inhaltsverzeichnis fehlt')
  stats['Artikel']+=1
 for detail in d.xpath('//details[contains(@class,"mx-quick-call")]'):
  need(len(detail.xpath('./summary'))==1 and len(detail.xpath('.//form[@name="rueckruf"]'))==1,'Rückruf-Details')
  stats['Optionale Rückrufstrecken']+=1
for key,v in stats.items():print(f'{key}: {v}')
print('Sitemap:',len(sitemap))
print('Fehler:',len(errors))
for e in errors:print(*e)
raise SystemExit(bool(errors))
