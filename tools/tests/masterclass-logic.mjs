import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
const src = fs.readFileSync(new URL('../../static/assets/site.js', import.meta.url), 'utf8');
const code = src.replace(/  if \(d\.readyState === 'loading'\)[^\n]+\n\}\)\(\);\s*$/, '  globalThis.test = {track,postLead,bookingStatus,bookingReady,loadBooking,ctaKind};\n})();');
assert.notEqual(code, src);
const events = [], requests = [], scripts = [];
let consent = false, response, host;
function element() {
  return { childNodes: [], hidden:false, attributes:{}, listeners:{}, setAttribute(k,v){this.attributes[k]=v}, getAttribute(k){return this.attributes[k]}, appendChild(x){this.childNodes.push(x);return x}, addEventListener(k,v){this.listeners[k]=v}, remove(){this.removed=true}, set textContent(v){this.childNodes=[];this.text=v}, get textContent(){return this.text||''}, closest(){return null}, after(x){this.sibling=x} };
}
host=element();
const document={documentElement:{classList:{remove(){},add(){}}},addEventListener(){},referrer:'',createElement:element,createTextNode:t=>({textContent:t}),querySelectorAll:s=>s==='[data-mk-erstgespraech]'?[host]:[],head:{appendChild:s=>scripts.push(s)}};
const window={mxConsent:{analytics:()=>consent},gtag:(...x)=>events.push(x),AbortController};
const ctx={document,window,AbortController,location:{pathname:'/kontakt',search:'?utm_source=test',hostname:'markentrix.de'},sessionStorage:{getItem(){return null},setItem(){}},fetch:(u,o)=>{requests.push([u,o]);return response()},URL,Date,setTimeout,clearTimeout,setInterval:()=>1,clearInterval(){}};
vm.createContext(ctx);vm.runInContext(code,ctx);
const t=ctx.test;
t.track('generate_lead');assert.equal(events.length,0);
consent=true;t.track('generate_lead');assert.equal(events.length,1);
for (const [status,body,expected] of [[200,{ok:true},true],[200,{ok:false},false],[500,{ok:true},false],[204,null,false],[200,{},false]]) {
 response=async()=>({ok:status<300,status,json:async()=>body??Promise.reject(new Error('json'))});
 assert.equal((await t.postLead({quelle:'Kontakt'})).ok,expected);
}
assert.equal(JSON.parse(requests.at(-1)[1].body).utm_source,'test');
consent=false;response=async()=>({ok:true,status:200,json:async()=>({ok:true})});await t.postLead({quelle:'Kontakt'});
assert.equal(JSON.parse(requests.at(-1)[1].body).utm_source,undefined);
response=async()=>{throw Object.assign(new Error('Timeout'),{name:'AbortError'})};
assert.equal((await t.postLead({})).timeout,true);
assert.equal(t.bookingReady(host),false);
t.loadBooking();assert.equal(scripts.length,1);assert.equal(host.childNodes.length,0);assert.equal(host.sibling.hidden,false);
scripts[0].listeners.error();assert.equal(scripts[0].removed,true);assert.equal(host.sibling.childNodes.at(-1).textContent,'Kalender erneut laden');
host.sibling.childNodes.at(-1).listeners.click();assert.equal(scripts.length,2);
host.shadowRoot={childNodes:[{}]};scripts[1].listeners.load();assert.equal(t.bookingReady(host),true);assert.equal(host.sibling.hidden,true);
console.log('PASS: consent, campaign attribution, five HTTP/JSON outcomes, timeout, booking retry, late widget readiness; real site.js via VM');

for (const [url, modal, kind] of [
  ['/kontakt',true,'termin_modal'], ['/kontakt?stufe=2',false,'kontakt'],
  ['/kontakt?anliegen=website-check#anfrage',false,'kontakt'], ['#termin',false,'termin_seite'],
  ['/website-check',false,'website_check'], ['/preise#stufen',false,'preise'], ['/referenzen/elbdetail',false,'referenzen'],
  ['https://example.test/website-check',false,''], ['/kontakt-pii',false,'']
]) assert.equal(t.ctaKind(url,modal),kind);
const consentSrc=fs.readFileSync(new URL('../../static/assets/consent.js',import.meta.url),'utf8');
const consentPrefix=consentSrc.split('  /* Gültige Einwilligung:')[0]+'})();';
for (const [raw,expected,clean] of [
  ['https://markentrix.de/website-check#url=www.example.org%2Fa%3Ftest%3D1','www.example.org/a?test=1','/website-check'],
  ['https://markentrix.de/website-check?utm_source=google&url=example.org','example.org','/website-check?utm_source=google'],
  ['https://markentrix.de/lp/website-check/?url=example.org','example.org','/lp/website-check/'],
  ['https://markentrix.de/kontakt?url=example.org',undefined,undefined]
]) {
  const u=new URL(raw), win={};let replaced;
  vm.runInNewContext(consentPrefix,{URL,URLSearchParams,window:win,location:u,history:{state:null,replaceState(_s,_t,v){replaced=v}}});
  assert.equal(win.__mxCheckPrefill,expected); assert.equal(replaced,clean);
}
console.log('PASS: CTA-Typen, URL-Redaktion vor Einwilligungs-/Statistikinitialisierung, Altlinks und UTM-Erhalt');
