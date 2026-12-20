/* Markentrix-Baustein „Galerie“ für statische Kunden-Websites (ohne Abhängigkeiten).
   Einbau auf galerie.html:  <div id="galerie" data-mk-galerie></div>  <script src="galerie.js" defer></script>
   Holt GET /api/galerie (Portal, Modul „galerie“) und zeigt Fotos und Videos als Raster mit Album-Filter und Großansicht.
   Alle Inhalte werden als Text eingesetzt (kein innerHTML). Farben und Rundungen kommen aus den CSS-Variablen der Seite
   (--mk-akzent, --mk-radius). Fällt die Schnittstelle aus oder ist sie aus, bleibt der Hinweistext im Container stehen. */
(function () {
  'use strict';
  var box = document.querySelector('[data-mk-galerie]');
  if (!box) return;
  function el(tag, a) {
    var e = document.createElement(tag), i;
    Object.keys(a || {}).forEach(function (k) { if (k === 'text') e.textContent = a[k]; else if (a[k] !== null && a[k] !== undefined && a[k] !== false) e.setAttribute(k, a[k]); });
    for (i = 2; i < arguments.length; i++) if (arguments[i]) e.appendChild(arguments[i]);
    return e;
  }
  var css = '.mkg-filter{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 16px}.mkg-filter button{font:inherit;cursor:pointer;padding:8px 14px;border-radius:999px;border:1px solid rgba(128,128,128,.5);background:transparent;color:inherit}' +
    '.mkg-filter button[aria-pressed=true]{background:var(--mk-akzent,#1f6feb);border-color:transparent;color:#fff}' +
    '.mkg-raster{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin:0;padding:0;list-style:none}' +
    '.mkg-kachel{position:relative;display:block;width:100%;padding:0;border:0;cursor:pointer;background:#ddd;border-radius:var(--mk-radius,10px);overflow:hidden;aspect-ratio:4/3}' +
    '.mkg-kachel img{width:100%;height:100%;object-fit:cover;display:block}.mkg-kachel:focus-visible{outline:3px solid var(--mk-akzent,#1f6feb);outline-offset:2px}' +
    '.mkg-play{position:absolute;inset:auto 10px 10px auto;background:rgba(0,0,0,.7);color:#fff;border-radius:999px;padding:6px 12px;font-size:.85em}' +
    '.mkg-titel{display:block;font-size:.9em;margin-top:6px}' +
    '.mkg-dlg{border:0;padding:0;background:transparent;max-width:100vw;max-height:100vh;width:100%;height:100%}.mkg-dlg::backdrop{background:rgba(0,0,0,.88)}' +
    '.mkg-gross{position:fixed;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:16px;gap:10px;color:#fff}' +
    '.mkg-gross img,.mkg-gross video{max-width:100%;max-height:78vh;border-radius:8px;background:#000}.mkg-text{max-width:70ch;text-align:center}' +
    '.mkg-knoepfe{display:flex;gap:10px}.mkg-knoepfe button{font:inherit;cursor:pointer;padding:10px 16px;border-radius:8px;border:1px solid #fff;background:#111;color:#fff}' +
    '.mkg-knoepfe button:focus-visible{outline:3px solid #fff;outline-offset:2px}';
  document.head.appendChild(el('style', { text: css }));

  fetch('/api/galerie', { credentials: 'omit' }).then(function (r) { if (!r.ok) throw new Error('aus'); return r.json(); }).then(function (d) {
    if (!d.eintraege || !d.eintraege.length) return;
    var liste = d.eintraege, aktuell = liste, offen = -1, album = '';
    box.textContent = '';
    if (d.titel) box.appendChild(el('h2', { text: d.titel }));
    if (d.intro) box.appendChild(el('p', { text: d.intro }));
    var filter = el('div', { class: 'mkg-filter', role: 'group', 'aria-label': 'Album wählen' });
    var raster = el('ul', { class: 'mkg-raster' });
    var dlg = el('dialog', { class: 'mkg-dlg', 'aria-label': 'Großansicht' });
    var gross = el('div', { class: 'mkg-gross' }), medium = el('div'), text = el('div', { class: 'mkg-text' });
    var zu = el('button', { type: 'button', text: 'Schließen' }), zurueck = el('button', { type: 'button', text: '‹ Zurück' }), weiter = el('button', { type: 'button', text: 'Weiter ›' });
    gross.appendChild(medium); gross.appendChild(text); gross.appendChild(el('div', { class: 'mkg-knoepfe' }, zurueck, weiter, zu)); dlg.appendChild(gross);
    function zeigen(i) {
      if (!aktuell.length) return;
      offen = (i + aktuell.length) % aktuell.length;
      var x = aktuell[offen]; medium.textContent = ''; text.textContent = '';
      if (x.art === 'video') { var v = el('video', { controls: 'controls', playsinline: 'playsinline', preload: 'metadata', poster: x.vorschau || null, 'aria-label': x.titel || 'Video' }); v.appendChild(el('source', { src: x.url, type: x.typ })); medium.appendChild(v); }
      else medium.appendChild(el('img', { src: x.url, alt: x.titel || x.beschreibung || 'Foto', width: x.w || null, height: x.h || null }));
      if (x.titel) text.appendChild(el('strong', { text: x.titel }));
      if (x.beschreibung) text.appendChild(el('div', { text: x.beschreibung }));
    }
    function stopp() { var v = medium.querySelector('video'); if (v) v.pause(); }
    zu.onclick = function () { stopp(); dlg.close(); };
    zurueck.onclick = function () { stopp(); zeigen(offen - 1); };
    weiter.onclick = function () { stopp(); zeigen(offen + 1); };
    dlg.addEventListener('close', function () { medium.textContent = ''; });
    dlg.addEventListener('keydown', function (e) { if (e.key === 'ArrowLeft') zurueck.onclick(); if (e.key === 'ArrowRight') weiter.onclick(); });
    dlg.addEventListener('click', function (e) { if (e.target === dlg) zu.onclick(); });
    function bauen() {
      aktuell = album ? liste.filter(function (x) { return x.album === album; }) : liste;
      raster.textContent = '';
      aktuell.forEach(function (x, i) {
        var b = el('button', { type: 'button', class: 'mkg-kachel', 'aria-label': (x.art === 'video' ? 'Video abspielen: ' : 'Foto vergrößern: ') + (x.titel || 'ohne Titel') });
        if (x.vorschau || x.art === 'foto') b.appendChild(el('img', { src: x.vorschau || x.url, alt: '', loading: 'lazy', decoding: 'async', width: 4, height: 3 }));
        if (x.art === 'video') b.appendChild(el('span', { class: 'mkg-play', text: '▶ Video' + (x.dauer ? ' ' + Math.floor(x.dauer / 60) + ':' + ('0' + (x.dauer % 60)).slice(-2) : '') }));
        b.onclick = function () { zeigen(i); if (dlg.showModal) dlg.showModal(); else dlg.setAttribute('open', ''); };
        raster.appendChild(el('li', {}, b, x.titel ? el('span', { class: 'mkg-titel', text: x.titel }) : null));
      });
    }
    if (d.alben && d.alben.length > 1) {
      [''].concat(d.alben).forEach(function (a) {
        var b = el('button', { type: 'button', 'aria-pressed': a === album ? 'true' : 'false', text: a || 'Alle' });
        b.onclick = function () { album = a; Array.prototype.forEach.call(filter.children, function (c) { c.setAttribute('aria-pressed', c === b ? 'true' : 'false'); }); bauen(); };
        filter.appendChild(b);
      });
      box.appendChild(filter);
    }
    box.appendChild(raster); box.appendChild(dlg); bauen();
  }).catch(function () { /* Hinweistext im Container bleibt stehen */ });
})();
