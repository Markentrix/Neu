import { h, api, zeit, euro } from '../common.js';

/** Suchzeile für die Übersicht: Kunden, Leads, Belege, Aufgaben, Mails, Notizen und Kontakte auf einmal. */
export function sucheKarte(eingang) {
  const erg = h('div', { 'aria-live': 'polite' }), eingabe = h('input', { type: 'search', 'aria-label': 'Suche', placeholder: 'Suchen: Firma, Kundennummer, Rechnungsnummer, Telefon, Mail, Notiz …', style: 'width:100%' });
  let timer;
  const zeile = (titel, text, href) => h('li', { style: 'padding:4px 0' }, h('a', { href }, titel), text ? h('span', { class: 'small muted' }, ' · ' + text) : '');
  const gruppe = (name, liste, bau) => liste.length ? h('div', {}, h('h3', { style: 'margin:10px 0 2px' }, name + ' (' + liste.length + ')'), h('ul', { style: 'list-style:none;padding:0;margin:0' }, liste.map(bau))) : '';
  const suchen = async () => {
    const q = eingabe.value.trim();
    if (q.length < 2) return erg.replaceChildren();
    try {
      const d = await api('/api/admin/suche/alles?q=' + encodeURIComponent(q));
      erg.replaceChildren(d.treffer ? h('div', {},
        gruppe('Kunden', d.kunden, k => zeile((k.kundennummer || '') + ' ' + k.firma, k.ansprechpartner || k.email || '', '#kunde/' + k.id)),
        gruppe('Leads', d.leads, l => zeile(l.firma, [l.ort, l.telefon].filter(Boolean).join(', '), '#lead/' + l.id)),
        gruppe('Belege', d.belege, b => zeile((b.art === 'rechnung' ? 'Rechnung ' : 'Angebot ') + (b.nummer || '(Entwurf)'), (b.firma || '') + ' · ' + euro(b.brutto_cent) + ' · ' + b.status, b.kunden_id ? '#kunde/' + b.kunden_id : '#belege')),
        gruppe('Aufgaben', d.aufgaben, a => zeile(a.titel, a.status, a.kunden_id ? '#kunde/' + a.kunden_id : '#aufgaben')),
        gruppe('Eingegangene Mails', d.mails, x => zeile(x.betreff || '(ohne Betreff)', x.absender + ' · ' + zeit(x.zeit), x.kunden_id ? '#kunde/' + x.kunden_id : x.lead_id ? '#lead/' + x.lead_id : '#einstellungen')),
        gruppe('Notizen', d.notizen, n => zeile(n.firma, n.inhalt, '#lead/' + n.lead_id)),
        gruppe('Gespräche außerhalb des Portals', d.kontakte, c => zeile(c.firma, c.notiz, '#kunde/' + c.kunden_id))) : h('p', { class: 'small muted' }, 'Keine Treffer für „' + q + '“.'));
    } catch (x) { erg.replaceChildren(h('p', { class: 'small', role: 'alert' }, x.message)); }
  };
  eingabe.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(suchen, 300); });
  const hinweis = eingang && (eingang.neu || eingang.offen || eingang.rueckblaeufer) ? h('p', { class: 'small' }, '📬 Postfach: ',
    eingang.neu ? eingang.neu + ' neue Mail' + (eingang.neu === 1 ? '' : 's') + ' (3 Tage)' : '', eingang.offen ? ' · ' + eingang.offen + ' ohne Zuordnung (Einstellungen → Postfach)' : '', eingang.rueckblaeufer ? ' · ' + eingang.rueckblaeufer + ' Rückläufer (7 Tage)' : '') : '';
  return h('div', { class: 'card' }, eingabe, hinweis, erg);
}
