// Fehlermelder: „Problem melden“ im Hilfe-Fenster. Merkt sich die letzten Browser-Fehler und schickt sie auf Wunsch mit (keine Eingaben, keine Passwörter).
import { h, dialog, api } from './common.js';

const letzte = [];
let laeuft = false;
const merke = (t) => { letzte.push(new Date().toLocaleTimeString('de-DE') + ' ' + String(t).slice(0, 300)); if (letzte.length > 5) letzte.shift(); };
if (typeof window !== 'undefined' && !laeuft) {
  laeuft = true;
  window.addEventListener('error', (e) => merke((e.message || 'Fehler') + (e.filename ? ' (' + e.filename.split('/').pop() + ':' + e.lineno + ')' : '')));
  window.addEventListener('unhandledrejection', (e) => merke('Promise: ' + ((e.reason && e.reason.message) || e.reason)));
}

/** Öffnet das Meldefenster. sie: true = Sie-Anrede (Kundenportal), sonst du. */
export function problemMelden(sie = false) {
  const text = h('textarea', { rows: 4, style: 'width:100%', maxlength: 1500, 'aria-label': 'Was ist passiert?', placeholder: sie ? 'Was wollten Sie tun, und was ist passiert?' : 'Was wolltest du tun, und was ist passiert?' });
  const mit = h('input', { type: 'checkbox', checked: true, id: 'fm-technik' });
  const m = h('div');
  let foto = null;
  const datei = h('input', { type: 'file', accept: 'image/*', 'aria-label': 'Foto oder Screenshot anhängen', onchange: async () => { foto = null; const f = datei.files && datei.files[0]; if (!f) return; try { foto = await verkleinern(f); m.replaceChildren(h('div', { class: 'msg ok' }, 'Foto wird mitgeschickt.')); } catch { m.replaceChildren(h('div', { class: 'msg err' }, 'Das Bild konnte nicht gelesen werden.')); } } });
  const d = dialog('Problem melden', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, sie ? 'Das Markentrix-Team bekommt Ihre Meldung sofort. Seite und Gerät schicken wir automatisch mit.' : 'Das Team bekommt deine Meldung sofort. Seite und Gerät schicken wir automatisch mit.'), text,
    h('div', {}, h('label', { class: 'small' }, 'Foto oder Screenshot (freiwillig)'), datei, h('p', { class: 'small muted' }, 'Bitte nur, wenn keine fremden Personendaten sichtbar sind. Das Foto sieht nur das Markentrix-Team und wird nach der Bearbeitung gelöscht.')),
    h('label', { class: 'small', for: 'fm-technik' }, mit, ' Technische Fehlerangaben mitsenden (' + letzte.length + ' aufgezeichnet)'), m,
    h('p', {}, h('button', { type: 'button', class: 'btn', onclick: async () => {
      if (!text.value.trim()) { m.replaceChildren(h('div', { class: 'msg err' }, 'Bitte kurz beschreiben, was passiert ist.')); return; }
      try {
        const r = await api('/api/hilfe/rueckmeldung', { method: 'POST', body: { frage: 'Fehlermeldung: ' + text.value.trim().slice(0, 80), artikel: null, geloest: false, text: text.value.trim(), art: 'fehler', fehler: mit.checked ? letzte.join('\n') : null, foto,
          seite: (location.hash || location.pathname).slice(0, 200), geraet: innerWidth < 700 ? 'Handy' : innerWidth < 1100 ? 'Tablet' : 'Computer' } });
        m.replaceChildren(h('div', { class: 'msg ok' }, (sie ? 'Danke, das Team wurde informiert.' : 'Danke, das Team wurde informiert.') + (r.erreichbar ? ' Erreichbar: ' + r.erreichbar : '')));
        text.disabled = true; setTimeout(() => d.zu(), 2600);
      } catch (x) { m.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
    } }, 'Meldung senden'))));
  text.focus();
}

/** Verkleinert ein Bild auf höchstens 1200 Pixel und gibt JPEG als Base64 zurück (unter 600 KB). */
async function verkleinern(datei) {
  const bmp = await createImageBitmap(datei);
  let f = Math.min(1, 1200 / Math.max(bmp.width, bmp.height)), q = 0.8;
  for (let i = 0; i < 4; i++) {
    const c = document.createElement('canvas'); c.width = Math.round(bmp.width * f); c.height = Math.round(bmp.height * f);
    const x = c.getContext('2d'); if (!x) throw new Error('canvas'); x.drawImage(bmp, 0, 0, c.width, c.height);
    const url = c.toDataURL('image/jpeg', q), b64 = url.slice(url.indexOf(',') + 1);
    if (b64.length * 0.75 < 600000) return b64;
    f *= 0.7; q = 0.65;
  }
  throw new Error('zu gross');
}
