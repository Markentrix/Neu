import { h, api, melde, toast, groesse } from '../common.js';
import { V, zeige } from './kern.js';

/** Dateien nacheinander einlesen: Fotos werden verkleinert (WebP), bei Videos entsteht ein Standbild. */
const WEBP = 'image/webp';
/** @param {number} b @param {number} w @param {number} hh @param {number} lang */
const skaliert = (b, w, hh, lang) => { const s = Math.min(1, lang / Math.max(w, hh)); return [Math.max(1, Math.round(w * s)), Math.max(1, Math.round(hh * s))]; };

/** @param {CanvasImageSource} quelle @param {number} w @param {number} hh @param {number} grenze @returns {Promise<Blob>} */
async function alsWebp(quelle, w, hh, grenze) {
  const c = document.createElement('canvas'); c.width = w; c.height = hh;
  const ctx = c.getContext('2d');
  if (!ctx) throw new Error('Das Bild konnte nicht verarbeitet werden.');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, w, hh);
  ctx.drawImage(quelle, 0, 0, w, hh);
  for (const q of [0.86, 0.76, 0.64, 0.5, 0.38]) {
    const blob = await new Promise((r) => c.toBlob(r, WEBP, q));
    if (blob && blob.type === WEBP && blob.size <= grenze) return blob;
  }
  throw new Error('Das Bild lässt sich nicht klein genug speichern.');
}

/** @param {File} datei @param {any} g */
async function fotoHochladen(datei, g, album) {
  const bmp = await createImageBitmap(datei, { imageOrientation: 'from-image' });
  const [w, hh] = skaliert(bmp.width, bmp.width, bmp.height, 1600);
  const [mw, mh] = skaliert(bmp.width, bmp.width, bmp.height, 480);
  const gross = await alsWebp(bmp, w, hh, g.foto);
  const mini = await alsWebp(bmp, mw, mh, 150 * 1024);
  const titel = datei.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').slice(0, 120);
  await api('/api/kunde/galerie/foto?ml=' + mini.size + '&titel=' + encodeURIComponent(titel) + '&album=' + encodeURIComponent(album), { method: 'POST', body: new Blob([gross, mini], { type: WEBP }) });
}

/** Liest Maße und Dauer und macht ein Standbild. Gelingt das nicht, kommt das Video ohne Standbild. @param {File} datei */
function videoInfo(datei) {
  return new Promise((ok) => {
    const url = URL.createObjectURL(datei);
    const v = document.createElement('video'); v.muted = true; v.preload = 'metadata'; v.playsInline = true;
    const fertig = (/** @type {any} */ x) => { URL.revokeObjectURL(url); ok(x); };
    const zeit = setTimeout(() => fertig({ w: 0, h: 0, dauer: 0, bild: null }), 8000);
    v.onerror = () => { clearTimeout(zeit); fertig({ w: 0, h: 0, dauer: 0, bild: null }); };
    v.onloadedmetadata = () => { v.currentTime = Math.min(1, (v.duration || 2) / 2); };
    v.onseeked = async () => {
      clearTimeout(zeit);
      const [bw, bh] = skaliert(v.videoWidth, v.videoWidth, v.videoHeight, 800);
      let bild = null;
      try { bild = await alsWebp(v, bw, bh, 600 * 1024); } catch (e) { /* ohne Standbild */ }
      fertig({ w: v.videoWidth, h: v.videoHeight, dauer: Math.round(v.duration || 0), bild });
    };
    v.src = url;
  });
}

/** @param {File} datei @param {any} g */
async function videoHochladen(datei, g, album) {
  if (!/^video\/(mp4|webm)$/.test(datei.type) && !/\.(mp4|webm)$/i.test(datei.name)) throw new Error('Videos bitte als MP4 oder WebM. iPhone-Videos vorher als „Kompatibel“ bzw. MP4 exportieren.');
  if (datei.size > g.video) throw new Error('Das Video ist größer als ' + groesse(g.video) + '. Bitte kürzen oder verkleinern.');
  const info = /** @type {any} */ (await videoInfo(datei));
  const titel = datei.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').slice(0, 120);
  const r = await api('/api/kunde/galerie/video?titel=' + encodeURIComponent(titel) + '&album=' + encodeURIComponent(album) + '&w=' + info.w + '&h=' + info.h + '&dauer=' + info.dauer,
    { method: 'POST', body: datei.type ? datei : new Blob([datei], { type: /webm$/i.test(datei.name) ? 'video/webm' : 'video/mp4' }) });
  if (info.bild && r && r.id) await api('/api/kunde/galerie/eintraege/' + r.id + '/vorschau', { method: 'POST', body: info.bild }).catch(() => {});
}

V.galerie = async () => {
  const d = await api('/api/kunde/galerie');
  const neu = () => zeige();
  const e = d.einstellungen;
  const frei = Math.max(0, d.speicher.max - d.speicher.belegt);

  const titel = h('input', { value: e.titel, maxlength: 80 });
  const intro = h('textarea', { rows: 2, maxlength: 500, placeholder: 'Kurzer Text über der Galerie (optional)' }, e.intro);
  const an = h('input', { type: 'checkbox', checked: !!e.aktiv, style: 'width:auto' });
  const einstMeldung = h('div', {});
  const kopf = h('div', { class: 'card' },
    h('h2', {}, 'Galerie'),
    h('p', {}, 'Laden Sie hier Fotos und Videos hoch. Sie erscheinen automatisch auf der Galerie-Seite Ihrer Website.'),
    d.domains.length ? h('p', { class: 'small' }, 'Aktiv für: ', d.domains.join(', ')) : h('p', { class: 'msg info' }, 'Für Sie ist noch keine Website-Adresse hinterlegt. Wir tragen sie ein, sobald Ihre Website online ist.'),
    h('p', { class: 'small' }, h('span', { class: 'pill ' + (e.aktiv ? 'ok' : 'warn') }, e.aktiv ? 'Galerie ist eingeschaltet' : 'Galerie ist ausgeschaltet'), ' ',
      e.aktiv ? '' : 'Erst nach dem Einschalten sehen Besucher die Inhalte.'),
    h('p', { class: 'small muted' }, 'Speicher: ' + groesse(d.speicher.belegt) + ' von ' + Math.round(d.speicher.max / 1048576) + ' MB belegt.'),
    h('details', {}, h('summary', {}, 'Einstellungen'),
      h('div', { class: 'stack', style: 'margin-top:8px' },
        h('label', { style: 'display:flex;gap:8px;align-items:center' }, an, 'Galerie auf der Website anzeigen'),
        h('div', {}, h('label', {}, 'Überschrift'), titel), h('div', {}, h('label', {}, 'Einleitung'), intro), einstMeldung,
        h('button', { class: 'btn', onclick: async () => {
          try { await api('/api/kunde/galerie/einstellungen', { method: 'PUT', body: { aktiv: an.checked, titel: titel.value, intro: intro.value } }); toast('Gespeichert.'); neu(); } catch (x) { melde(einstMeldung, x.message); }
        } }, 'Speichern'))));

  // ------------------------------------------------------------ Hochladen
  const albumWahl = (aktuell) => h('select', {}, h('option', { value: '' }, 'Kein Album'), d.alben.map((a) => h('option', { value: a.name, selected: a.name === aktuell }, a.name)));
  const album = albumWahl('');
  const status = h('div', { class: 'small', 'aria-live': 'polite' });
  const meld = h('div', {});
  const datei = h('input', { type: 'file', multiple: true, accept: 'image/*,video/mp4,video/webm', 'aria-label': 'Fotos und Videos auswählen' });
  const knopf = h('button', { class: 'btn' }, 'Hochladen');
  knopf.onclick = async () => {
    const dateien = [...(datei.files || [])];
    if (!dateien.length) { melde(meld, 'Bitte zuerst Fotos oder Videos auswählen.'); return; }
    if (d.eintraege.length + dateien.length > d.grenzen.eintraege) { melde(meld, 'Es passen höchstens ' + d.grenzen.eintraege + ' Einträge in die Galerie.'); return; }
    knopf.disabled = true; melde(meld, '');
    const fehler = []; let ok = 0;
    for (let i = 0; i < dateien.length; i++) {
      const f = dateien[i];
      status.textContent = 'Lade hoch (' + (i + 1) + ' von ' + dateien.length + '): ' + f.name;
      try {
        if (f.type.startsWith('video/') || /\.(mp4|webm|mov)$/i.test(f.name)) await videoHochladen(f, d.grenzen, album.value); else await fotoHochladen(f, d.grenzen, album.value);
        ok++;
      } catch (x) { fehler.push(f.name + ': ' + (x && x.message ? x.message : x)); }
    }
    status.textContent = '';
    if (fehler.length) melde(meld, ok + ' hochgeladen, ' + fehler.length + ' nicht: ' + fehler.join(' | '));
    else toast(ok + (ok === 1 ? ' Datei hochgeladen.' : ' Dateien hochgeladen.'));
    knopf.disabled = false; if (ok) neu();
  };
  const hoch = h('div', { class: 'card' }, h('h3', {}, 'Neue Fotos und Videos'),
    h('div', { class: 'stack' }, h('div', {}, h('label', {}, 'Dateien'), datei,
      h('div', { class: 'small muted' }, 'Fotos: JPG, PNG oder WebP, werden automatisch verkleinert. Videos: MP4 oder WebM bis ' + groesse(d.grenzen.video) + ' je Datei. Noch frei: ' + groesse(frei) + '.')),
    h('div', {}, h('label', {}, 'Album'), album, d.alben.length ? '' : h('div', { class: 'small muted' }, 'Tipp: Legen Sie unten zuerst Alben an, z. B. mit einer Vorlage für Ihre Branche.')),
      h('p', { class: 'small muted' }, 'Fotos von Kundinnen und Kunden oder anderen Personen bitte nur mit deren Einwilligung hochladen.'), knopf, status, meld));


  // ------------------------------------------------------------ Alben
  const albMeld = h('div', {});
  const aktion = async (fn) => { try { await fn(); neu(); } catch (x) { melde(albMeld, x.message); } };
  const neuerName = h('input', { maxlength: 60, placeholder: 'Neues Album, z. B. Turniere', 'aria-label': 'Name des neuen Albums' });
  const vorlage = h('select', { 'aria-label': 'Vorlage wählen' }, h('option', { value: '' }, 'Vorlage nach Branche …'), d.vorlagen.map((v) => h('option', { value: v.schluessel }, v.name + ': ' + v.alben.join(', '))));
  const aids = d.alben.map((a) => a.id);
  const albumZeile = (a, i) => {
    const n = h('input', { value: a.name, maxlength: 60, 'aria-label': 'Name des Albums' });
    const tausch = (j) => { const k = aids.slice(); [k[i], k[j]] = [k[j], k[i]]; aktion(() => api('/api/kunde/galerie/alben-reihenfolge', { method: 'POST', body: { ids: k } })); };
    return h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;align-items:center' }, n, h('span', { class: 'small muted' }, a.anzahl + (a.anzahl === 1 ? ' Eintrag' : ' Einträge')),
      h('button', { class: 'btn sec small', 'aria-label': 'Album nach oben', disabled: i === 0, onclick: () => tausch(i - 1) }, '↑'),
      h('button', { class: 'btn sec small', 'aria-label': 'Album nach unten', disabled: i === aids.length - 1, onclick: () => tausch(i + 1) }, '↓'),
      h('button', { class: 'btn small', onclick: () => aktion(() => api('/api/kunde/galerie/alben/' + a.id, { method: 'PUT', body: { name: n.value } })) }, 'Umbenennen'),
      h('button', { class: 'btn sec small', onclick: () => { if (confirm('Album „' + a.name + '“ löschen? Die Fotos und Videos bleiben erhalten, stehen danach aber ohne Album da.')) aktion(() => api('/api/kunde/galerie/alben/' + a.id, { method: 'DELETE' })); } }, 'Löschen'));
  };
  const albenKarte = h('div', { class: 'card' }, h('h3', {}, 'Alben'),
    h('p', { class: 'small muted' }, 'Mit Alben sortieren Sie Ihre Galerie. Besucher Ihrer Website können dann nach Album filtern (ab zwei Alben). Die Reihenfolge hier gilt auch auf der Website.'),
    h('div', { class: 'stack' }, d.alben.length ? d.alben.map(albumZeile) : h('p', { class: 'muted' }, 'Noch keine Alben.'),
      h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' }, neuerName, h('button', { class: 'btn small', onclick: () => aktion(() => api('/api/kunde/galerie/alben', { method: 'POST', body: { name: neuerName.value } })) }, 'Album anlegen')),
      h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' }, vorlage, h('button', { class: 'btn sec small', onclick: () => { if (!vorlage.value) { melde(albMeld, 'Bitte zuerst eine Vorlage wählen.'); return; } aktion(() => api('/api/kunde/galerie/alben-vorlage', { method: 'POST', body: { schluessel: vorlage.value } })); } }, 'Vorlage übernehmen')),
      albMeld));

  // ------------------------------------------------------------ Liste
  const reihenfolge = async (ids) => { try { await api('/api/kunde/galerie/reihenfolge', { method: 'POST', body: { ids } }); neu(); } catch (x) { toast(x.message); } };
  const ids = d.eintraege.map((x) => x.id);
  const karte = (x, i) => {
    const t = h('input', { value: x.titel, maxlength: 120, placeholder: 'Titel (optional)' });
    const b = h('input', { value: x.beschreibung, maxlength: 300, placeholder: 'Beschreibung (optional)' });
    const al = albumWahl(x.album);
    const ak = h('input', { type: 'checkbox', checked: x.aktiv, style: 'width:auto' });
    const m = h('div', {});
    const vorschau = x.vorschau ? h('img', { src: '/api/kunde/galerie/eintraege/' + x.id + '/vorschau', alt: x.titel || 'Vorschau', loading: 'lazy', style: 'width:100%;aspect-ratio:4/3;object-fit:cover;border-radius:8px;background:#eee' })
      : h('div', { style: 'width:100%;aspect-ratio:4/3;border-radius:8px;background:#eee;display:flex;align-items:center;justify-content:center;font-size:32px' }, '🎬');
    const tausch = (j) => { const n = ids.slice(); [n[i], n[j]] = [n[j], n[i]]; reihenfolge(n); };
    return h('div', { class: 'card', style: 'width:240px' }, vorschau,
      h('div', { class: 'small muted' }, (x.art === 'video' ? 'Video' + (x.dauer ? ', ' + Math.floor(x.dauer / 60) + ':' + String(x.dauer % 60).padStart(2, '0') : '') : 'Foto') + ' · ' + groesse(x.groesse)),
      t, b, al,
      h('label', { style: 'display:flex;gap:8px;align-items:center' }, ak, 'Auf der Website zeigen'), m,
      h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
        h('button', { class: 'btn sec small', 'aria-label': 'Nach vorn', disabled: i === 0, onclick: () => tausch(i - 1) }, '←'),
        h('button', { class: 'btn sec small', 'aria-label': 'Nach hinten', disabled: i === ids.length - 1, onclick: () => tausch(i + 1) }, '→'),
        h('button', { class: 'btn small', onclick: async () => {
          try { await api('/api/kunde/galerie/eintraege/' + x.id, { method: 'PUT', body: { titel: t.value, beschreibung: b.value, album: al.value, aktiv: ak.checked } }); toast('Gespeichert.'); neu(); } catch (z) { melde(m, z.message); }
        } }, 'Speichern'),
        h('button', { class: 'btn sec small', onclick: async () => {
          if (!confirm('Diesen Eintrag löschen?')) return;
          try { await api('/api/kunde/galerie/eintraege/' + x.id, { method: 'DELETE' }); neu(); } catch (z) { melde(m, z.message); }
        } }, 'Löschen')));
  };
  const raster = d.eintraege.length
    ? h('div', { class: 'row', style: 'gap:12px;flex-wrap:wrap;align-items:flex-start' }, d.eintraege.map(karte))
    : h('p', { class: 'muted' }, 'Noch nichts hochgeladen.');
  return h('div', { class: 'stack' }, kopf, albenKarte, hoch, h('div', { class: 'card' }, h('h3', {}, 'Ihre Galerie (' + d.eintraege.length + ')'), raster));
};
