// Anzahlungs-, Teil- und Schlussrechnung zu einem angenommenen Angebot sowie Teilzahlungen zu einer Rechnung.
import { h, api, dialog, datum } from '../common.js';
import { fehler, fmtEuro, knopf } from './kern.js';

const cent = (v) => { const n = Math.round(parseFloat(String(v).replace(/\./g, '').replace(',', '.')) * 100); return Number.isFinite(n) ? n : 0; };
const ART = { anzahlung: 'Anzahlungsrechnung', teil: 'Teilrechnung', schluss: 'Schlussrechnung' };

/** Hinweis „Teilzahlung erhalten“ über der Rechnung (leer, wenn nichts gezahlt oder alles bezahlt). */
export const teilHinweis = (b) => b.art === 'rechnung' && b.bezahlt_cent && b.status !== 'bezahlt'
  ? h('div', { class: 'msg small' }, 'Teilzahlung erhalten: ' + fmtEuro(b.bezahlt_cent) + ' von ' + fmtEuro(b.brutto_cent) + ' brutto. Noch offen: ' + fmtEuro(b.brutto_cent - b.bezahlt_cent) + '.') : '';

export const rechnungsartName = (b) => ART[b.rechnungsart] || 'Rechnung';

export async function teilrechnungDialog(bid) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Anzahlung, Teil- und Schlussrechnung', inhalt, true);
  try {
    const u = await api('/api/admin/belege/' + bid + '/abrechnung'), m = h('div');
    if (!u.angenommen) { inhalt.replaceChildren(h('p', {}, 'Das Angebot muss zuerst als „Angenommen“ eingetragen sein.')); return; }
    const art = h('select', { 'aria-label': 'Art' }, h('option', { value: 'anzahlung' }, 'Anzahlung'), h('option', { value: 'teil' }, 'Teilrechnung'));
    const proz = h('input', { inputmode: 'decimal', placeholder: 'z. B. 30', 'aria-label': 'Prozent vom Angebot' }), betrag = h('input', { inputmode: 'decimal', placeholder: 'z. B. 450,00', 'aria-label': 'Nettobetrag' });
    const text = h('input', { maxlength: 300, placeholder: 'Wofür? (optional)', 'aria-label': 'Beschreibung' });
    const los = async (body) => { try { const r = await api('/api/admin/belege/' + bid + '/teilrechnung', { method: 'POST', body }); d.zu(); setTimeout(() => { location.hash = '#beleg/' + r.id; }, 400); } catch (x) { fehler(m, x); } };
    inhalt.replaceChildren(
      h('p', { class: 'small muted' }, 'Alle Beträge netto. Es entsteht ein Entwurf, den du im Editor prüfst und selbst ausstellst. Die Schlussrechnung zieht alles Bisherige netto ab, so stimmt die Umsatzsteuer.'),
      h('p', {}, 'Angebot (einmalige Positionen): ', h('b', {}, fmtEuro(u.angebot_netto_cent)), ' · schon berechnet: ', h('b', {}, fmtEuro(u.abgerechnet_netto_cent)), ' · noch offen: ', h('b', {}, fmtEuro(u.rest_netto_cent))),
      u.rechnungen.length ? h('ul', {}, u.rechnungen.map(r => h('li', {}, r.art_name + ' ' + (r.nummer || '(Entwurf)') + ' · ' + fmtEuro(r.netto_cent) + ' netto · ' + (r.status === 'bezahlt' ? 'bezahlt' : r.status === 'entwurf' ? 'Entwurf' : 'offen')))) : h('p', { class: 'small muted' }, 'Noch keine Anzahlung oder Teilrechnung.'),
      u.schluss_vorhanden ? h('p', { class: 'msg' }, 'Die Schlussrechnung ist schon erstellt.') : h('div', {}, [
        h('h3', {}, 'Neue Anzahlung oder Teilrechnung'), h('label', {}, 'Art'), art, h('label', {}, 'Prozent vom Angebot'), proz, h('label', {}, 'oder Nettobetrag in Euro'), betrag, h('label', {}, 'Beschreibung'), text,
        h('p', {}, knopf('Entwurf anlegen', () => los({ art: art.value, prozent: proz.value ? parseFloat(proz.value.replace(',', '.')) : null, betrag_cent: betrag.value ? cent(betrag.value) : null, text: text.value }), 'btn')),
        u.rechnungen.length ? h('p', {}, knopf('Schlussrechnung als Entwurf anlegen', () => los({ art: 'schluss' }), 'sec')) : '']), m);
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}

export async function zahlungenDialog(bid) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Zahlungen zu dieser Rechnung', inhalt, true);
  const laden = async () => {
    try {
      const z = await api('/api/admin/belege/' + bid + '/zahlungen'), m = h('div');
      const betrag = h('input', { inputmode: 'decimal', value: z.offen_cent ? (z.offen_cent / 100).toFixed(2).replace('.', ',') : '', 'aria-label': 'Betrag in Euro' });
      const dat = h('input', { type: 'date', value: new Date().toISOString().slice(0, 10), 'aria-label': 'Datum' }), notiz = h('input', { maxlength: 300, placeholder: 'Notiz (optional)', 'aria-label': 'Notiz' });
      inhalt.replaceChildren(
        h('p', {}, 'Rechnung brutto ', h('b', {}, fmtEuro(z.brutto_cent)), ' · gezahlt ', h('b', {}, fmtEuro(z.bezahlt_cent)), ' · offen ', h('b', {}, fmtEuro(z.offen_cent))),
        z.zahlungen.length ? h('ul', {}, z.zahlungen.map(p => h('li', {}, datum(p.datum) + ' · ' + fmtEuro(p.betrag_cent) + (p.notiz ? ' · ' + p.notiz : '') + (p.quelle === 'kontoauszug' ? ' · Kontoauszug' : '') + ' ',
          knopf('Entfernen', async () => { if (!confirm('Diese Zahlung wieder entfernen?')) return; try { await api('/api/admin/belege/' + bid + '/zahlungen/' + p.id, { method: 'DELETE' }); laden(); } catch (x) { fehler(m, x); } }, 'bad small')))) : h('p', { class: 'small muted' }, 'Noch keine Zahlung eingetragen.'),
        z.offen_cent ? h('div', {}, [h('h3', {}, 'Zahlung eintragen'), h('label', {}, 'Betrag (Euro, brutto)'), betrag, h('label', {}, 'Datum'), dat, h('label', {}, 'Notiz'), notiz,
          h('p', {}, knopf('Eintragen', async () => { try { const r = await api('/api/admin/belege/' + bid + '/zahlungen', { method: 'POST', body: { betrag_cent: cent(betrag.value), datum: dat.value, notiz: notiz.value } }); if (r.status === 'bezahlt') { d.zu(); location.reload(); } else laden(); } catch (x) { fehler(m, x); } }, 'btn'))]) : h('p', { class: 'msg ok' }, 'Die Rechnung ist vollständig bezahlt.'), m);
    } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
  };
  await laden();
}
