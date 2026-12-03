// Steuerung der Lead-Verteilung, Sperrliste und Assistent „Lead zum Kunden machen“.
import { h, api, datum, melde, dialog } from '../common.js';
import { knopf, tabelle } from './kern.js';

/** Einstellungen für Eingänge und die Sperrliste (Kontakte, die nicht angesprochen werden dürfen). */
export async function steuerungKarte() {
  const [s, sp, ro] = await Promise.all([api('/api/admin/vertrieb/steuerung'), api('/api/admin/vertrieb/sperrliste'), api('/api/admin/vertrieb/rollen-einstellung')]);
  const m = h('div'), liste = h('div');
  const auto = h('input', { type: 'checkbox', checked: !!s.auto_zuweisung, id: 'st_auto', style: 'width:auto' });
  const preise = h('input', { type: 'checkbox', checked: !!s.preise_sichtbar, id: 'st_preise', style: 'width:auto' });
  const vang = h('input', { type: 'checkbox', checked: !!s.vertrieb_angebote, id: 'st_vang', style: 'width:auto' });
  const std = h('input', { type: 'number', min: 1, max: 168, value: s.reaktionsstunden || 24, style: 'width:90px', 'aria-label': 'Reaktionszeit in Stunden' });
  const rAuf = h('input', { type: 'checkbox', checked: !!ro.aufteilung_aktiv, id: 'ro_auf', style: 'width:auto' });
  const rAnt = h('input', { type: 'number', min: 0, max: 100, step: 1, value: ro.setter_anteil, style: 'width:90px', 'aria-label': 'Anteil des Setters in Prozent der Provision' });
  const rLei = h('input', { type: 'checkbox', checked: !!ro.leiter_aktiv, id: 'ro_lei', style: 'width:auto' });
  const rPro = h('input', { type: 'number', min: 0, max: 100, step: 0.5, value: ro.leiter_prozent, style: 'width:90px', 'aria-label': 'Leiter-Provision in Prozent' });
  const beispiel = h('span', { class: 'small muted' });
  const bsp = () => { const a = Number(rAnt.value) || 0; beispiel.textContent = 'Beispiel bei 20 % Provision: Setter ' + (20 * a / 100).toLocaleString('de-DE') + ' %, Closer ' + (20 - 20 * a / 100).toLocaleString('de-DE') + ' %.'; };
  rAnt.oninput = bsp; bsp();
  const rollenSpeichern = async () => { try { await api('/api/admin/vertrieb/rollen-einstellung', { method: 'PUT', body: { aufteilung_aktiv: rAuf.checked, setter_anteil: Number(rAnt.value), leiter_aktiv: rLei.checked, leiter_prozent: Number(rPro.value) } }); melde(m, 'Gespeichert. Gilt für die nächste Provisionsberechnung.', 'ok'); } catch (x) { melde(m, x.message); } };
  const speichern = async () => {
    try { await api('/api/admin/vertrieb/steuerung', { method: 'PUT', body: { auto_zuweisung: auto.checked, preise_sichtbar: preise.checked, vertrieb_angebote: vang.checked, reaktionsstunden: Number(std.value) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
  };
  const zeigen = (eintraege) => liste.replaceChildren(tabelle([['Seit', z => datum(z.erstellt_am)], ['Art', z => z.art || ''], ['Grund', z => (z.grund || '').replace(/_/g, ' ')], ['Eintrag', z => z.wert || '–'], ['', z => knopf('Entfernen', async () => {
    if (!window.confirm('Eintrag von der Sperrliste nehmen? Der Kontakt darf dann wieder angesprochen werden.')) return;
    try { await api('/api/admin/vertrieb/sperrliste/' + z.id, { method: 'DELETE' }); zeigen(eintraege.filter(x => x.id !== z.id)); } catch (x) { melde(m, x.message); }
  })]], eintraege, 'Die Sperrliste ist leer.'));
  zeigen(sp.eintraege || sp);
  const neu = h('form', { class: 'row', style: 'flex-wrap:wrap;gap:8px', onsubmit: async (e) => {
    e.preventDefault(); const o = Object.fromEntries(new FormData(e.target)); Object.keys(o).forEach(k => { if (!o[k]) delete o[k]; });
    try { await api('/api/admin/vertrieb/sperrliste', { method: 'POST', body: { ...o, grund: 'manuell' } }); location.reload(); } catch (x) { melde(m, x.message); }
  } }, h('input', { name: 'email', placeholder: 'E-Mail', 'aria-label': 'E-Mail' }), h('input', { name: 'telefon', placeholder: 'Telefon', 'aria-label': 'Telefon' }), h('input', { name: 'website', placeholder: 'Website', 'aria-label': 'Website' }), h('button', { class: 'btn small' }, 'Sperren'));
  return h('div', { class: 'card' }, h('h2', {}, 'Steuerung und Sperrliste'), m,
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, auto, ' Neue Anfragen automatisch auf aktive Vertriebler verteilen'),
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, preise, ' Vertriebler sehen die Paketpreise'),
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, vang, ' Vertriebler dürfen Angebote zu den Katalogpreisen selbst senden (Preisänderungen nur mit deiner Freigabe)'),
    h('div', { class: 'row' }, h('span', {}, 'Heiße Anfragen eskalieren nach'), std, h('span', {}, 'Stunden ohne Kontakt')),
    h('p', {}, h('button', { class: 'btn', onclick: speichern }, 'Speichern')),
    h('h3', {}, 'Setter, Closer und Vertriebsleiter (Provision)'),
    h('p', { class: 'small muted' }, 'Ab Werk aus. Wirkt nur auf die nächste Provisionsberechnung, nie rückwirkend. Zuerst die Vorschau prüfen.'),
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, rAuf, ' Provision zwischen Setter und Closer aufteilen, wenn ein Closer zugeteilt ist'),
    h('div', { class: 'row' }, h('span', {}, 'Setter bekommt'), rAnt, h('span', {}, '% der Provision, der Closer den Rest'), beispiel),
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, rLei, ' Vertriebsleiter bekommt einen Aufschlag auf Abschlüsse der von ihm angeworbenen Vertriebler (zahlt Markentrix, nicht der Vertriebler)'),
    h('div', { class: 'row' }, h('span', {}, 'Leiter-Provision'), rPro, h('span', {}, '% der Provisionsbasis')),
    h('p', {}, h('button', { class: 'btn', onclick: rollenSpeichern }, 'Rollen speichern')),
    h('h3', {}, 'Sperrliste'), h('p', { class: 'small muted' }, 'Wer hier steht, wird beim Import und beim Anlegen abgewiesen. Eingehende Anfragen werden trotzdem angenommen.'), neu, liste);
}

/** Assistent: Kunde, Paket, Buchung und Einladung aus dem Lead in einem Schritt. */
export async function zuKundeDialog(lid, danach) {
  const v = await api('/api/admin/leads/' + lid + '/zu-kunde-vorschlag'), m = h('p', { role: 'status' });
  const paket = h('select', { 'aria-label': 'Paket' }, h('option', { value: '' }, 'ohne Paket'), (v.pakete || []).map(p => h('option', { value: p.code, selected: p.code === v.vorschlag }, p.name)));
  const beginn = h('input', { type: 'date', value: new Date().toISOString().slice(0, 10), 'aria-label': 'Beginn' });
  const einl = h('input', { type: 'checkbox', checked: !!v.lead.email, style: 'width:auto' });
  const d = dialog('Zum Kunden machen', h('div', { class: 'stack' },
    (v.angebot ? h('p', { class: 'small' }, 'Angenommenes Angebot ' + v.angebot.nummer + ' (' + (v.angebot.brutto_cent / 100).toFixed(2).replace('.', ',') + ' € brutto).') : ''),
    h('label', {}, 'Paket'), paket, h('label', {}, 'Beginn der Buchung'), beginn,
    h('label', { style: 'display:flex;align-items:center;gap:8px' }, einl, ' Einladung zum Kundenportal gleich verschicken' + (v.lead.email ? '' : ' (keine E-Mail hinterlegt)')), m,
    h('button', { class: 'btn', onclick: async (e) => {
      e.target.disabled = true;
      try { const k = await api('/api/admin/leads/' + lid + '/zu-kunde', { method: 'POST', body: { paket_code: paket.value || null, beginn: paket.value ? beginn.value : null, einladen: einl.checked && !!v.lead.email } }); d.zu(); if (danach) danach(k); } catch (x) { e.target.disabled = false; melde(m, x.message); }
    } }, 'Kunde anlegen')));
}
