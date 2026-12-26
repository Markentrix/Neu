// Isolierter Regressionstest: keine echte Anfrage, keine externe Verbindung und kein Server.
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
import assert from 'node:assert/strict';
const require=createRequire((process.env.PW_DIR || '/opt/node-tools')+'/');
const {chromium}=require('playwright');
const root=path.resolve('dist'), origin='http://mx-local.test';
const browser=await chromium.launch({executablePath:process.env.CHROMIUM || undefined, args:['--no-sandbox']});
const mime={'.html':'text/html; charset=utf-8','.css':'text/css','.js':'application/javascript','.json':'application/json','.webp':'image/webp','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2','.jpg':'image/jpeg','.ico':'image/x-icon'};
let failures=[], rows=[], posts=[], response={status:200,body:{ok:true}}, booking='blocked';
async function context(width,height,analytics=false){
  const c=await browser.newContext({viewport:{width,height},reducedMotion:'reduce'});
  await c.addInitScript(({analytics})=>localStorage.setItem('mx-consent',JSON.stringify({v:2,analytics,ts:Date.now()})),{analytics});
  await c.route('**/*',async r=>{
    const u=new URL(r.request().url());
    if(u.hostname==='portal.markentrix.de' && u.pathname.includes('erstgespraech.js') && booking==='delayed'){
      await r.fulfill({contentType:'application/javascript',body:"setTimeout(()=>{document.querySelectorAll('[data-mk-erstgespraech]').forEach(x=>{x.attachShadow({mode:'open'}).innerHTML='<button type=button>Testtermin</button>'})},4000)"});return;
    }
    if(u.origin!==origin){await r.abort();return;}
    if(u.pathname==='/api/anfrage.php'){posts.push(JSON.parse(r.request().postData()||'{}'));await r.fulfill({status:response.status,contentType:'application/json',body:JSON.stringify(response.body)});return;}
    if(u.pathname.startsWith('/api/')){await r.fulfill({status:404,contentType:'application/json',body:'{}'});return;}
    let rel=decodeURIComponent(u.pathname).replace(/^\/+/,''), file=path.resolve(root,rel || 'index.html');
    if(!file.startsWith(root+path.sep)){await r.abort();return;}
    if(fs.existsSync(file)&&fs.statSync(file).isDirectory())file=path.join(file,'index.html');
    if(!fs.existsSync(file)&&fs.existsSync(file+'.html'))file+='.html';
    if(!fs.existsSync(file)){await r.fulfill({status:404,body:'Not found'});return;}
    await r.fulfill({path:file,contentType:mime[path.extname(file)]||'application/octet-stream'});
  });
  return c;
}
function collect(dir){return fs.readdirSync(dir,{withFileTypes:true}).flatMap(x=>x.isDirectory()?collect(path.join(dir,x.name)):[path.join(dir,x.name)]);}
const pages=collect(root).filter(x=>x.endsWith('.html')).map(x=>'/'+path.relative(root,x).replace(/\\/g,'/'));
const important=['/index.html','/kontakt.html','/preise.html','/mittelstand.html','/referenzen.html','/portal.html','/leistungen/webdesign.html','/leistungen/marketing.html','/leistungen/seo-geo.html','/leistungen/ki-automatisierung.html','/leistungen/corporate-identity.html'];
const out=process.env.MX_SCREENSHOTS;
if(out)fs.mkdirSync(out,{recursive:true});
for(const [w,h] of (process.env.MX_QUICK==='1'?[[390,844],[1440,900]]:[[360,800],[390,844],[768,1024],[1024,768],[1366,768],[1440,900],[1920,1080]])){
  const c=await context(w,h);
  const chunks=Array.from({length:5},(_,i)=>pages.filter((_,j)=>j%5===i));
  await Promise.all(chunks.map(async list=>{const p=await c.newPage();let errors=[];p.on('pageerror',e=>errors.push(String(e)));
    for(const url of list){errors=[];try{
      await p.goto(origin+url,{waitUntil:'domcontentloaded',timeout:12000});
      await p.locator('main').first().waitFor({state:'attached',timeout:2000});
      await p.evaluate(()=>document.fonts.ready);
      const res=await p.evaluate(()=>({h1:document.querySelectorAll('main h1').length,scroll:document.documentElement.scrollWidth,width:innerWidth,broken:[...document.images].filter(x=>x.complete&&x.naturalWidth===0&&x.getAttribute('src')&&!x.closest('[hidden]')).map(x=>x.getAttribute('src'))}));
      rows.push({url,w,...res});
      if(res.h1!==1)failures.push({url,w,mainH1:res.h1});
      if(res.scroll>res.width+2)failures.push({url,w,overflow:res.scroll-res.width});
      if(errors.length)failures.push({url,w,errors});
      if(res.broken.length)failures.push({url,w,broken:res.broken});
      if(out && important.includes(url))await p.screenshot({path:path.join(out,url.slice(1).replaceAll('/','-').replace('.html','')+'-'+w+'.png'),fullPage:false,animations:'disabled'});
    }catch(e){failures.push({url,w,error:String(e)})}}
    await p.close();
  }));
  await c.close();
}
console.log('Seiten-/Viewport-Kombinationen:',rows.length,'Probleme:',JSON.stringify(failures));
let c=await context(390,844,false),p=await c.newPage();
await p.goto(origin+'/seo-braunschweig.html');
const opt=p.locator('.mx-quick-call');assert.equal(await opt.getAttribute('open'),null);
await opt.locator('summary').click();assert.equal(await opt.locator('form[name=rueckruf]').isVisible(),true);
await opt.locator('summary').click();assert.equal(await opt.locator('form[name=rueckruf]').isVisible(),false);
await p.goto(origin+'/karte/index.html');
await p.locator('#map-directory summary').click();await p.locator('#map-directory-list li').first().waitFor();

await p.goto(origin+'/index.html');await p.locator('.burger').click();assert.equal(await p.locator('.burger').getAttribute('aria-expanded'),'true');await p.keyboard.press('Escape');assert.equal(await p.locator('.burger').getAttribute('aria-expanded'),'false');
await p.locator('.mx-home-actions [data-open-modal]').click();await p.locator('#mx-modal').waitFor({state:'visible'});await p.locator('#mx-modal .mx-book-status').waitFor({state:'visible'});await p.getByText('Kalender erneut laden',{exact:true}).waitFor();await p.keyboard.press('Escape');assert.equal(await p.locator('#mx-modal').isVisible(),false);
await p.goto(origin+'/kontakt.html?stufe=2');assert.equal(await p.locator('#k-thema').inputValue(),'Stufe Anfragen-System');assert.equal(await p.locator('.mx-contact-extra').getAttribute('open'),null);
const f=p.locator('form[name=kontakt]');await f.locator('[name=name]').fill('Test Kunde');await f.locator('[name=email]').fill('test@example.org');await f.locator('[name=einwilligung]').check();await f.locator('[type=submit]').click();assert.equal(posts.length,0);await f.locator('[name=unternehmer]').check();
response={status:200,body:{ok:false}};await f.locator('[type=submit]').click();await f.locator('.is-error').waitFor();assert.equal(await p.locator('#kontakt-danke').isVisible(),false);assert.equal((await p.evaluate(()=>window.dataLayer.filter(x=>x[0]==='event').length)),0);await c.close();
c=await context(1440,900,true);p=await c.newPage();await p.goto(origin+'/kontakt.html?stufe=3');const f2=p.locator('form[name=kontakt]');await f2.locator('[name=name]').fill('Test Kunde');await f2.locator('[name=email]').fill('test@example.org');await f2.locator('[name=einwilligung]').check();await f2.locator('[name=unternehmer]').check();
response={status:500,body:{ok:false}};await f2.locator('[type=submit]').click();await f2.locator('.is-error').waitFor();let ev=await p.evaluate(()=>window.dataLayer.filter(x=>x[0]==='event').map(x=>x[1]));assert(ev.includes('mx_form_error'));assert(!ev.includes('generate_lead'));
response={status:200,body:{ok:true}};await f2.locator('[type=submit]').click();await p.locator('#kontakt-danke').waitFor({state:'visible'});ev=await p.evaluate(()=>window.dataLayer.filter(x=>x[0]==='event').map(x=>x[1]));assert(ev.includes('mx_form_accepted'));assert.equal(ev.filter(x=>x==='generate_lead').length,1);assert.equal(posts.at(-1).stufe,'3');await c.close();
booking='delayed';c=await context(1440,900);p=await c.newPage();await p.goto(origin+'/index.html');await p.locator('.mx-home-actions [data-open-modal]').click();await p.getByText('Testtermin',{exact:true}).first().waitFor({timeout:10000});await p.locator('#mx-modal .mx-book-status').waitFor({state:'hidden',timeout:10000});await c.close();
console.log('PASS: Navigation, Escape, Buchungs-Fallback, verzögertes Widget, Stufenübernahme, Formularvalidierung, HTTP-Fehler, JSON-Fehler, tatsächliche Annahme, Consent und Lead-Ereignis.');
await browser.close();
if(failures.length)process.exitCode=1;
