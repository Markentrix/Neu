import { api, melde, h, el } from './common.js';
const token = new URLSearchParams(location.search).get('t') || '';
const inhalt = el('inhalt'), titel = el('titel'), basis = '/api/signatur/' + encodeURIComponent(token);

/** Zeichenfläche für die Unterschrift (Maus, Finger, Stift). Liefert PNG als data-URL oder null, wenn nichts gezeichnet wurde. */
function zeichenflaeche() {
  const c = h('canvas', { width: 600, height: 200, style: 'width:100%;max-width:600px;height:auto;aspect-ratio:3/1;border:1px dashed var(--line, #999);border-radius:8px;touch-action:none;background:#fff', role: 'img', 'aria-label': 'Fläche für Ihre handschriftliche Unterschrift (freiwillig)' });
  const g = c.getContext('2d'); g.lineWidth = 3; g.lineCap = 'round'; g.strokeStyle = '#0b1b3a';
  let malt = false, benutzt = false;
  const pos = (e) => { const r = c.getBoundingClientRect(); return [(e.clientX - r.left) * c.width / r.width, (e.clientY - r.top) * c.height / r.height]; };
  c.addEventListener('pointerdown', (e) => { malt = true; c.setPointerCapture(e.pointerId); const [x, y] = pos(e); g.beginPath(); g.moveTo(x, y); e.preventDefault(); });
  c.addEventListener('pointermove', (e) => { if (!malt) return; const [x, y] = pos(e); g.lineTo(x, y); g.stroke(); benutzt = true; e.preventDefault(); });
  const ende = () => { malt = false; };
  c.addEventListener('pointerup', ende); c.addEventListener('pointercancel', ende);
  return { c, daten: () => benutzt ? c.toDataURL('image/png') : null, leeren: () => { g.clearRect(0, 0, c.width, c.height); benutzt = false; } };
}

function unterschrift(d) {
  const meld = h('div', { 'aria-live': 'polite' });
  const code = h('input', { inputmode: 'numeric', pattern: '[0-9]{6}', maxlength: 6, autocomplete: 'one-time-code', 'aria-label': 'Einmalcode aus der E-Mail', placeholder: '6-stelliger Code', style: 'max-width:200px' });
  const name = h('input', { autocomplete: 'name', maxlength: 200, 'aria-label': 'Vor- und Nachname', placeholder: 'Vor- und Nachname', value: d.name || '' });
  const ort = h('input', { autocomplete: 'address-level2', maxlength: 100, 'aria-label': 'Ort', placeholder: 'Ort' });
  const hak = h('input', { type: 'checkbox', id: 'sigok', style: 'width:auto' });
  const zf = zeichenflaeche();
  const codeKnopf = h('button', { class: 'btn sec', type: 'button', onclick: async () => {
    codeKnopf.disabled = true;
    try { const r = await api(basis + '/code', { method: 'POST', body: {} }); melde(meld, 'Wir haben einen Code an ' + r.email + ' geschickt. Er gilt 10 Minuten.', 'ok'); } catch (x) { melde(meld, x.message); }
    codeKnopf.disabled = false;
  } }, 'Einmalcode per E-Mail anfordern');
  const senden = h('button', { class: 'btn', type: 'button', onclick: async () => {
    if (!/^\d{6}$/.test(code.value.trim())) return melde(meld, 'Bitte geben Sie den 6-stelligen Code aus der E-Mail ein. Falls noch keiner da ist: oben „Einmalcode anfordern“.');
    if (name.value.trim().length < 3) return melde(meld, 'Bitte geben Sie Ihren Vor- und Nachnamen ein.');
    if (ort.value.trim().length < 2) return melde(meld, 'Bitte geben Sie den Ort ein.');
    if (!hak.checked) return melde(meld, 'Bitte bestätigen Sie, dass Sie den Vertrag gelesen haben.');
    senden.disabled = true;
    try {
      await api(basis + '/unterschreiben', { method: 'POST', body: { code: code.value.trim(), name: name.value, ort: ort.value, akzeptiert: hak.checked, bild: zf.daten() } });
      titel.textContent = 'Vielen Dank'; inhalt.replaceChildren(h('div', { class: 'msg ok', role: 'status' }, 'Ihre Unterschrift ist gespeichert. ' + (d.gegenzeichnung ? 'Sobald wir gegengezeichnet haben, schicken wir Ihnen das fertige PDF per E-Mail.' : 'Das fertige PDF mit Signaturprotokoll haben wir Ihnen per E-Mail geschickt.')));
    } catch (x) { melde(meld, x.message); senden.disabled = false; }
  } }, 'Verbindlich unterschreiben');
  return h('div', {},
    h('p', { class: 'small' }, 'Bitte lesen Sie zuerst den Vertrag. Zum Unterschreiben bestätigen wir Ihre E-Mail-Adresse mit einem Einmalcode.'),
    h('p', {}, h('a', { class: 'btn sec', href: basis + '/dokument.pdf', target: '_blank', rel: 'noopener' }, 'Vertrag als PDF ansehen')),
    h('p', { class: 'small muted' }, 'Prüfsumme des Dokuments (SHA-256): ' + d.pruefsumme),
    h('h2', {}, '1. Code anfordern'), codeKnopf, h('div', { style: 'margin-top:8px' }, h('label', { class: 'small', for: 'sigcode' }, 'Code aus der E-Mail'), code),
    h('h2', {}, '2. Unterschreiben'), h('div', { style: 'display:grid;gap:8px' }, name, ort),
    h('p', { class: 'small' }, 'Handschriftliche Unterschrift (freiwillig, zusätzlich zu Ihrem getippten Namen):'), zf.c,
    h('p', {}, h('button', { class: 'btn sec small', type: 'button', onclick: zf.leeren }, 'Fläche leeren')),
    h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin-top:10px', for: 'sigok' }, hak, h('span', {}, 'Ich habe den Vertrag gelesen und unterschreibe ihn mit einer einfachen elektronischen Signatur. Der Zeitpunkt, meine gekürzte IP-Adresse und mein Gerät werden im Signaturprotokoll festgehalten.')),
    h('p', {}, senden), meld);
}

async function laden() {
  try {
    const d = await api(basis);
    titel.textContent = d.titel;
    if (d.status === 'geoeffnet' || d.status === 'gesendet') inhalt.replaceChildren(unterschrift(d));
    else inhalt.replaceChildren(h('div', { class: 'msg ok' }, d.status === 'abgeschlossen' ? 'Dieser Vertrag ist unterschrieben und abgeschlossen.' : 'Ihre Unterschrift liegt uns vor. Wir melden uns, sobald alles abgeschlossen ist.'), h('p', {}, h('a', { class: 'btn sec', href: basis + '/dokument.pdf', target: '_blank', rel: 'noopener' }, 'Vertrag ansehen')));
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err', role: 'alert' }, x.message)); }
}
laden();
