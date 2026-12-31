const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'../..');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
function stripped(s){return s.replace(/^import .*?;\s*$/gm,'').replace(/^export \* from .*?;\s*$/gm,'').replace(/\bexport (?=(?:async )?(?:function|const|let|class))/g,'');}
const symbols=stripped(read('portal/static/js/symbole.js'));
const common=stripped(read('portal/static/js/common.js'));
const shell=stripped(read('portal/static/js/app-shell.js'));
let fixture=stripped(read('tests/frontend/app-preview.js'));
const logo='data:image/svg+xml;base64,'+Buffer.from(read('portal/static/brand/markentrix-logo-farbe-dunkel.svg')).toString('base64');
fixture=fixture.replaceAll("'/static/brand/markentrix-logo-farbe-dunkel.svg'",JSON.stringify(logo));
let css=read('portal/static/css/portal.css')+'\n'+read('portal/static/css/app.css');
css=css.replace(/url\(\/static\/fonts\/([^\)]+)\)/g,(_,name)=>'url(data:font/woff2;base64,'+fs.readFileSync(path.join(root,'portal/static/fonts',name)).toString('base64')+')');
let html=read('tests/frontend/app-preview.html').replace('<link rel="stylesheet" href="/static/css/portal.css"><link rel="stylesheet" href="/static/css/app.css">','<style>'+css+'</style>');
const code=`const symbols=(()=>{${symbols};return {symbol,MENUE_SYMBOL};})();\nconst shared=(()=>{const {symbol,MENUE_SYMBOL}=symbols;${common};return {h,navGruppen,mobilLeiste,themeKnopf,glocke,dialog};})();\nconst app=(()=>{const {h,dialog}=shared;const {symbol,MENUE_SYMBOL}=symbols;${shell};return {appKopf,appInhalt};})();\n(()=>{const {h,navGruppen,mobilLeiste,themeKnopf,glocke}=shared;const {symbol}=symbols;const {appKopf,appInhalt}=app;${fixture}})();`;
html=html.replace('<script type="module" src="./app-preview.js"></script>','<script type="module">'+code.replace(/<\/script/gi,'<\\/script')+'</script>');
fs.mkdirSync(path.join(root,'docs/preview'),{recursive:true});
const output=path.join(root,'docs/preview/Markentrix-App-Vorschau.html');fs.writeFileSync(output,html,'utf8');
console.log(output,fs.statSync(output).size);
