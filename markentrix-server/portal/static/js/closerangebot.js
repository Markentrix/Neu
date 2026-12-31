// Closer: Angebot aus dem freigegebenen Katalog selbst erstellen und senden. Preise kommen nur vom Server, nichts wird frei eingetippt.
// Erscheint nur, wenn der Admin die Funktion eingeschaltet hat und du Closer dieses Leads bist.
import { h, api, melde, bestaetige } from './common.js';

const euro = (c) => (c / 100).toLocaleString('de-DE', { style: 'currency', currency: 'EUR' });
const preisText = (p) => [p.einrichtung_cent ? euro(p.einrichtung_cent) + ' einmalig' : '', p.projekt_cent ? euro(p.projekt_cent) + ' Projekt' : '', p.monatlich_cent ? euro(p.monatlich_cent) + ' / Monat' : ''].filter(Boolean).join(' · ');

export function angebotKatalogKarte(lid) {
  const box = h('div');
  const basis = '/api/vertrieb/leads/' + lid;
  const laden = async () => {
    let d;
    try { d = await api(basis + '/angebot-katalog', { leise: true }); } catch { box.replaceChildren(); return; }
    if (!d.aktiv) { box.replaceChildren(); return; }
    const m = h('div'), gewaehlt = new Set();
    const entwurf = (d.angebote || []).find(a => a.status === 'entwurf');
    const liste = d.pakete.length ? d.pakete.map(p => h('label', { style: 'display:flex;gap:8px;align-items:flex-start;padding:6px 0' },
      h('input', { type: 'checkbox', 'data-paket': p.code, onchange: (e) => { e.target.checked ? gewaehlt.add(p.code) : gewaehlt.delete(p.code); } }),
      h('span', {}, h('b', {}, p.name), h('br'), h('span', { class: 'small muted' }, preisText(p))))) : [h('p', { class: 'muted' }, 'Im Katalog gibt es aktuell keine Pakete mit festem Preis. Stell eine Angebotsanfrage.')];
    const senden = async (beleg) => {
      const an = d.lead.email;
      if (!an) { melde(m, 'Für diesen Lead fehlt die E-Mail-Adresse. Trag sie im Lead ein.'); return; }
      if (!await bestaetige(`Angebot an ${an} senden? Der Empfänger bekommt ein PDF und einen Link zum Annehmen.`, 'Ja, senden', 'Angebot senden')) return;
      try { const r = await api(basis + '/angebot-senden', { method: 'POST', body: { beleg_id: beleg } }); melde(m, r.gesendet ? `Angebot ${r.nummer} gesendet.` : 'Angebot erstellt, aber die Mail ging nicht raus: ' + (r.grund || 'unbekannt'), r.gesendet ? 'ok' : undefined); setTimeout(laden, 800); } catch (x) { melde(m, x.message); }
    };
    box.replaceChildren(h('div', { class: 'card stack', 'data-angebot-katalog': '1' }, h('h2', {}, 'Angebot aus dem Katalog'),
      h('p', { class: 'small muted', style: 'margin:0' }, 'Wähle Pakete mit festem Preis. Preise und Leistungen kommen aus dem freigegebenen Katalog und lassen sich hier nicht ändern. Alles andere läuft weiter über die Angebotsanfrage.'),
      liste, m,
      h('button', { class: 'btn', 'data-angebot-erstellen': '1', onclick: async (e) => {
        if (!gewaehlt.size) { melde(m, 'Wähle mindestens ein Paket.'); return; }
        e.target.disabled = true;
        try { const r = await api(basis + '/angebot-erstellen', { method: 'POST', body: { paket_codes: [...gewaehlt] } }); melde(m, `Entwurf erstellt: ${euro(r.netto_cent)} netto, ${euro(r.brutto_cent)} brutto.`, 'ok'); await laden(); } catch (x) { melde(m, x.message); e.target.disabled = false; }
      } }, 'Entwurf erstellen'),
      entwurf ? h('div', { class: 'card stack', 'data-angebot-entwurf': entwurf.id }, h('b', {}, 'Offener Entwurf: ' + (entwurf.betreff || '')),
        h('ul', { style: 'margin:0;padding-left:18px' }, (entwurf.positionen || []).map(p => h('li', {}, p.text + ' · ' + euro(p.preis_cent)))),
        h('p', { class: 'small', style: 'margin:0' }, 'Netto ' + euro(entwurf.netto_cent) + ', brutto ' + euro(entwurf.brutto_cent)),
        h('button', { class: 'btn', 'data-angebot-senden': '1', onclick: () => senden(entwurf.id) }, 'Angebot senden')) : '',
      (d.angebote || []).filter(a => a.status !== 'entwurf').length ? h('p', { class: 'small muted', style: 'margin:0' }, 'Schon gesendet: ' + d.angebote.filter(a => a.status !== 'entwurf').map(a => a.nummer + ' (' + a.status + ')').join(', ')) : ''));
  };
  laden();
  return box;
}
