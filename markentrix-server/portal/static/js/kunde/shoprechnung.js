import { h, api, melde, toast } from '../common.js';

const feld = (label, el, tipp) => h('div', {}, h('label', {}, label), el, tipp ? h('div', { class: 'small muted' }, tipp) : '');
const haken = (an, text) => { const c = h('input', { type: 'checkbox', checked: !!an, style: 'width:auto' }); return { c, el: h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-weight:400' }, c, text) }; };

/** Knöpfe „Rechnung erstellen“, „Rechnung (PDF)“ und „Rechnung senden“ an einer Shop-Bestellung (nur wenn Rechnungen eingeschaltet sind).
 * @param {any} b @param {HTMLElement} box @param {boolean} aktiv @param {() => void} neu */
export function rechnungKnoepfe(b, box, aktiv, neu) {
  if (aktiv && b.status === 'storniert' && b.rechnung_nummer) {
    const orig = h('a', { class: 'btn sec', href: '/api/kunde/shop/bestellungen/' + b.id + '/rechnung.pdf', target: '_blank', rel: 'noopener' }, 'Rechnung ' + b.rechnung_nummer + ' (PDF)');
    if (b.storno_nummer) return [orig, h('a', { class: 'btn sec', href: '/api/kunde/shop/bestellungen/' + b.id + '/stornobeleg.pdf', target: '_blank', rel: 'noopener' }, 'Stornobeleg ' + b.storno_nummer + ' (PDF)')];
    return [orig, h('button', { class: 'btn sec', onclick: async (e) => { e.target.disabled = true;
      try { const r = await api('/api/kunde/shop/bestellungen/' + b.id + '/stornobeleg', { method: 'POST' }); toast('Stornobeleg ' + r.nummer + ' erstellt.', 'ok'); neu(); } catch (x) { melde(box, x.message); } e.target.disabled = false; } }, 'Stornobeleg erstellen')];
  }
  if (!aktiv || b.status === 'storniert') return [];
  if (!b.rechnung_nummer) {
    return [h('button', { class: 'btn sec', onclick: async (e) => { e.target.disabled = true;
      try { const r = await api('/api/kunde/shop/bestellungen/' + b.id + '/rechnung', { method: 'POST' }); toast('Rechnung ' + r.nummer + ' erstellt.', 'ok'); neu(); } catch (x) { melde(box, x.message); e.target.disabled = false; } } }, 'Rechnung erstellen')];
  }
  return [h('a', { class: 'btn sec', href: '/api/kunde/shop/bestellungen/' + b.id + '/rechnung.pdf', target: '_blank', rel: 'noopener' }, 'Rechnung ' + b.rechnung_nummer + ' (PDF)' + (b.rechnung_altbestand ? ' – Altbestand, Stand nicht nachweisbar' : '')),
    h('button', { class: 'btn sec', onclick: async (e) => { if (!confirm('Rechnung ' + b.rechnung_nummer + ' an ' + b.email + ' senden?')) return; e.target.disabled = true;
      try { await api('/api/kunde/shop/bestellungen/' + b.id + '/rechnung-senden', { method: 'POST' }); melde(box, 'Rechnung wurde gesendet.', 'ok'); } catch (x) { melde(box, x.message); } e.target.disabled = false; } }, 'Rechnung senden')];
}

/** Karte „Rechnungen“: Angaben des Betriebs, standardmäßig aus. @param {any} r @param {() => void} neu */
export function rechnungKarte(r, neu) {
  const m = h('div');
  const an = haken(r.re_aktiv, 'Rechnungen einschalten (dann erscheint bei jeder Bestellung „Rechnung erstellen“)');
  const praef = h('input', { value: r.re_praefix, maxlength: 6, style: 'width:90px' });
  const stnr = h('input', { value: r.re_steuernr, maxlength: 40 }), ust = h('input', { value: r.re_ustid, maxlength: 20, placeholder: 'DE…' });
  const klein = haken(r.re_kleinunternehmer, 'Kleinunternehmer nach § 19 UStG (keine Umsatzsteuer auf der Rechnung)');
  const satz = h('select', {}, [19, 7, 0].map((s) => h('option', { value: String(s), selected: s === r.re_mwst }, s + ' %')));
  const ziel = h('input', { type: 'number', min: '0', max: '90', value: String(r.re_zahlungsziel_tage) });
  const bank = h('textarea', { rows: 2, maxlength: 300, placeholder: 'z. B. IBAN, BIC, Bank' }, r.re_bank);
  const fuss = h('textarea', { rows: 2, maxlength: 400, placeholder: 'z. B. Geschäftsführung, Registergericht, Hinweise' }, r.re_fusszeile);
  const speichern = async () => {
    try {
      await api('/api/kunde/shop/rechnung-einstellungen', { method: 'PUT', body: { re_aktiv: an.c.checked, re_praefix: (praef.value || 'RE').toUpperCase(), re_steuernr: stnr.value, re_ustid: ust.value,
        re_kleinunternehmer: klein.c.checked, re_mwst: Number(satz.value), re_zahlungsziel_tage: Number(ziel.value) || 0, re_bank: bank.value, re_fusszeile: fuss.value } });
      toast('Gespeichert.', 'ok'); neu();
    } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Rechnungen'),
    h('p', { class: 'small muted' }, 'Sie erstellen die Rechnung selbst und schicken sie Ihrer Kundschaft aus dem Portal. Ohne Haken bleibt es bei der Quittung. Die Nummern laufen je Jahr fortlaufend (z. B. RE-2026-0001) und werden nur einmal vergeben.'),
    an.el, h('div', { class: 'form2' }, feld('Rechnungsnummer beginnt mit', praef), feld('Steuernummer', stnr, 'Steuernummer oder USt-IdNr. ist Pflicht.'), feld('USt-IdNr.', ust), feld('Steuersatz', satz, 'Nur wenn Sie kein Kleinunternehmer sind. Preise im Shop sind Endpreise, die Steuer wird herausgerechnet.'),
      feld('Zahlungsziel (Tage)', ziel, '0 = sofort fällig')), klein.el, feld('Zahlungsverbindung (optional)', bank), feld('Fußzeile (optional)', fuss),
    h('p', { class: 'msg info' }, 'Ihre Angaben werden nicht von uns geprüft. Ob Steuersatz, Pflichtangaben und Aufbewahrung für Ihren Betrieb stimmen, klären Sie bitte mit Ihrer Steuerberatung.'), m,
    h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichern }, 'Speichern')));
}

/** Karte „Artikel aus Liste anlegen“. @param {() => void} neu */
export function importKarte(neu) {
  const m = h('div');
  const text = h('textarea', { rows: 6, placeholder: 'Name;Preis;Kategorie;Kurztext;Bestand;Lieferzeit\nTasse mit Namen;14,90;;Mit Wunschname;20;2 bis 3 Werktage' });
  const senden = async (pruefen) => {
    try {
      const r = await api('/api/kunde/shop/produkte-import' + (pruefen ? '?pruefen=true' : ''), { method: 'POST', body: { text: text.value } });
      if (r.fehler && r.fehler.length) { melde(m, r.fehler.slice(0, 8).join(' ') + (r.fehler.length > 8 ? ' …' : '')); return; }
      if (pruefen) { melde(m, r.gelesen + ' Artikel gelesen, alles in Ordnung.', 'ok'); return; }
      toast(r.angelegt + ' Artikel als Entwurf angelegt.', 'ok'); neu();
    } catch (x) { melde(m, x.message); }
  };
  return h('details', { class: 'hilfe' }, h('summary', {}, 'Mehrere Artikel aus einer Liste anlegen'),
    h('div', { style: 'margin-top:8px' },
      h('p', { class: 'small muted' }, 'Aus Excel oder einer Tabelle einfügen: eine Zeile je Artikel, Spalten durch Semikolon oder Tabulator: Name, Preis, Kategorie (Name einer vorhandenen Kategorie, sonst leer), Kurztext, Bestand (leer = unbegrenzt), Lieferzeit. Die Artikel entstehen als Entwurf, Bilder und Farben ergänzen Sie danach je Artikel. Höchstens 200 Zeilen.'),
      text, m, h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn sec', onclick: () => senden(true) }, 'Prüfen'), h('button', { class: 'btn', onclick: () => senden(false) }, 'Anlegen'))));
}
