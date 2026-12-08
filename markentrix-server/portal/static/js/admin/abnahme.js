// Go-live-Checkliste und Abnahmeprotokoll am Kunden: Checkliste aus Vorlage, abhaken, dem Kunden zur Abnahme geben, Protokoll als PDF.
import { h, api, dialog, datum, melde } from '../common.js';
import { fehler, knopf } from './kern.js';

const NAME = { entwurf: 'In Vorbereitung', zur_abnahme: 'Wartet auf den Kunden', abgenommen: 'Abgenommen', mit_maengeln: 'Mit Hinweisen zurück' };
const PILL = { entwurf: '', zur_abnahme: 'warn', abgenommen: 'ok', mit_maengeln: 'bad' };

async function editor(aid, neuLaden) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Abnahme', inhalt, true);
  const laden = async () => {
    try {
      const a = await api('/api/admin/abnahmen/' + aid), m = h('div'), frei = ['entwurf', 'mit_maengeln'].includes(a.status);
      const zeilen = a.punkte.map(p => {
        const s = h('select', { 'aria-label': p.text, disabled: !frei }, [['offen', 'offen'], ['erledigt', 'erledigt'], ['entfaellt', 'entfällt']].map(([w, t]) => h('option', { value: w, selected: p.status === w }, t)));
        const n = h('input', { value: p.notiz || '', maxlength: 300, placeholder: 'Anmerkung (optional)', 'aria-label': 'Anmerkung zu ' + p.text, disabled: !frei });
        return { p, s, n, el: h('li', {}, h('div', { class: 'pt' }, h('b', {}, p.text), n), s) };
      });
      const neuerPunkt = h('input', { maxlength: 300, placeholder: 'Eigenen Punkt hinzufügen', 'aria-label': 'Eigener Punkt' });
      const stand = () => zeilen.map(z => ({ text: z.p.text, status: z.s.value, notiz: z.n.value }));
      const speichern = async (extra) => { const punkte = stand(); if (extra) punkte.push({ text: extra, status: 'offen', notiz: '' }); await api('/api/admin/abnahmen/' + aid, { method: 'PUT', body: { punkte } }); };
      inhalt.replaceChildren(
        h('p', {}, h('span', { class: 'pill ' + PILL[a.status] }, NAME[a.status]), ' ', h('b', {}, a.titel)),
        a.maengel ? h('div', { class: 'msg ' + (a.status === 'mit_maengeln' ? 'err' : 'info') }, (a.status === 'abgenommen' ? 'Vorbehalt des Kunden: ' : 'Hinweise des Kunden: ') + a.maengel) : '',
        a.status === 'abgenommen' ? h('p', {}, 'Abgenommen am ' + datum(a.abgenommen_am) + ' von ' + a.abgenommen_von + '.') : '', m,
        h('ul', { class: 'prio' }, zeilen.map(z => z.el)),
        frei ? h('div', {}, neuerPunkt, h('p', { class: 'row' },
          knopf('Speichern', async () => { try { await speichern(neuerPunkt.value.trim()); melde(m, 'Gespeichert.', 'ok'); setTimeout(laden, 400); } catch (x) { fehler(m, x); } }, 'sec'),
          knopf('Dem Kunden zur Abnahme geben', async () => { try { await speichern(neuerPunkt.value.trim()); const r = await api('/api/admin/abnahmen/' + aid + '/zur-abnahme', { method: 'POST' }); melde(m, 'Beim Kunden eingestellt' + (r.mail ? ' und per Mail angekündigt.' : '.'), 'ok'); neuLaden(); setTimeout(laden, 600); } catch (x) { fehler(m, x); } }, 'btn'))) : '',
        a.status === 'zur_abnahme' ? h('p', {}, knopf('Zurücknehmen (wieder bearbeiten)', async () => { try { await api('/api/admin/abnahmen/' + aid + '/zuruecknehmen', { method: 'POST' }); neuLaden(); laden(); } catch (x) { fehler(m, x); } }, 'sec')) : '',
        h('p', {}, h('a', { class: 'btn sec', href: '/api/admin/abnahmen/' + aid + '/pdf', target: '_blank', rel: 'noopener' }, 'Protokoll als PDF')));
    } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
  };
  await laden(); return d;
}

export async function abnahmeKarte(kid) {
  const m = h('div'), box = h('div');
  const laden = async () => {
    const z = await api('/api/admin/kunden/' + kid + '/abnahmen');
    box.replaceChildren(z.length ? h('ul', { class: 'prio' }, z.map(a => h('li', {}, h('span', { class: 'pill ' + PILL[a.status] }, NAME[a.status]), h('div', { class: 'pt' }, h('b', {}, a.titel),
      h('span', { class: 'small muted' }, a.status === 'abgenommen' ? 'abgenommen ' + datum(a.abgenommen_am) + ' · ' + a.abgenommen_von : a.offen + ' Punkt(e) offen')), knopf('Öffnen', () => editor(a.id, laden), 'sec small')))) : h('p', { class: 'muted' }, 'Noch keine Abnahme angelegt.'));
  };
  const titel = h('input', { value: 'Website Relaunch', maxlength: 200, 'aria-label': 'Titel' }), art = h('select', { 'aria-label': 'Projektart' }, [['website', 'Website'], ['ki', 'KI-Automatisierung'], ['sonstiges', 'Sonstiges']].map(([w, t]) => h('option', { value: w }, t)));
  const anlegen = async () => { try { const r = await api('/api/admin/kunden/' + kid + '/abnahmen', { method: 'POST', body: { titel: titel.value, projektart: art.value } }); await laden(); editor(r.id, laden); } catch (x) { fehler(m, x); } };
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Go-live und Abnahme'),
    h('p', { class: 'small muted' }, 'Checkliste abarbeiten, dem Kunden zur Abnahme geben, der bestätigt im Portal. Das Protokoll ist danach unveränderlich und nennt Name und Zeitpunkt. Es entsteht nur eine Aufgabe für die Schlussrechnung, nichts wird automatisch abgerechnet.'),
    m, box, h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Titel'), titel), h('div', {}, h('label', {}, 'Projektart'), art)), h('p', {}, knopf('Neue Abnahme anlegen', anlegen, 'btn')));
}
