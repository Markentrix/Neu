import { h, api, melde, euro, datum, zeit } from './common.js';

const STATUS = { eingereicht: 'eingereicht', geprueft: 'geprüft', abgelehnt: 'abgelehnt', bezahlt: 'bezahlt' };
const PILL = { eingereicht: 'warn', geprueft: 'ok', abgelehnt: 'bad', bezahlt: 'ok' };
const feld = (label, el) => h('div', {}, h('label', {}, label), el);
const val = (el) => /** @type {HTMLInputElement} */ (el).value.trim();
const text = (m) => String(m).slice(0, 7);

/** Datei als Base64 ohne Präfix. */
const alsBase64 = (datei) => new Promise((ok, fehl) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = () => fehl(new Error('Datei nicht lesbar.')); r.readAsDataURL(datei); });

/** Formular für Steuer- und Gewerbedaten (Vertriebler selbst oder Admin für den Vertriebler). */
export function steuerFormular(s, speichern, nachher) {
  const m = h('div', { role: 'status' });
  const anschrift = h('textarea', { rows: 2, maxlength: 300 }, s.anschrift || ''), steuer = h('input', { maxlength: 40, value: s.steuer_nr || '' }), ust = h('input', { maxlength: 20, value: s.ust_id || '', placeholder: 'DE123456789' });
  const gewerbe = h('input', { type: 'checkbox', checked: !!s.gewerbe_angemeldet, style: 'width:auto' }), klein = h('input', { type: 'checkbox', checked: !!s.kleinunternehmer, style: 'width:auto' });
  return h('div', { class: 'stack' },
    feld('Anschrift (für die Rechnung)', anschrift),
    h('label', { style: 'display:flex;gap:8px;align-items:center' }, gewerbe, 'Ich habe ein Gewerbe angemeldet bzw. bin als Handelsvertreter selbständig tätig.'),
    h('label', { style: 'display:flex;gap:8px;align-items:center' }, klein, 'Ich bin Kleinunternehmer (§ 19 UStG, keine Umsatzsteuer auf der Rechnung).'),
    feld('Steuernummer', steuer), feld('USt-IdNr.', ust),
    s.steuerdaten_am ? h('p', { class: 'small muted' }, 'Zuletzt gespeichert: ' + zeit(s.steuerdaten_am)) : '', m,
    h('p', {}, h('button', { class: 'btn', type: 'button', onclick: async () => {
      try { await speichern({ anschrift: val(anschrift), gewerbe_angemeldet: gewerbe.checked, kleinunternehmer: klein.checked, steuer_nr: val(steuer) || null, ust_id: val(ust) || null }); melde(m, 'Gespeichert.', 'ok'); if (nachher) nachher(); } catch (x) { melde(m, x.message); }
    } }, 'Speichern')));
}

/** Vertriebler-Seite: Steuerdaten und Rechnungen zu den freigegebenen Abrechnungen. */
export async function rechnungenSeite() {
  const [st, d] = await Promise.all([api('/api/vertrieb/steuerdaten'), api('/api/vertrieb/rechnungen')]);
  const m = h('div', { role: 'status' });
  const monat = h('select', {}, d.monate.map(x => h('option', { value: text(x.monat) }, text(x.monat) + ' (' + euro(x.summe_cent) + ')')));
  const nummer = h('input', { maxlength: 60 }), betrag = h('input', { inputmode: 'decimal', placeholder: 'z. B. 123,45' }), datei = h('input', { type: 'file', accept: 'application/pdf' });
  const senden = async () => {
    try {
      const f = /** @type {HTMLInputElement} */ (datei).files[0];
      if (!f) throw new Error('Bitte die Rechnung als PDF auswählen.');
      const cent = Math.round(parseFloat(val(betrag).replace(/\./g, '').replace(',', '.')) * 100);
      if (!(cent >= 0)) throw new Error('Bitte den Rechnungsbetrag eintragen.');
      await api('/api/vertrieb/rechnungen', { method: 'POST', body: { monat: val(monat), nummer: val(nummer), betrag_cent: cent, datei_name: f.name, datei_b64: await alsBase64(f) } });
      location.reload();
    } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'stack' },
    h('div', { class: 'card' }, h('h2', {}, 'Meine Steuer- und Gewerbedaten'),
      h('p', { class: 'small muted' }, 'Du arbeitest selbständig. Damit deine Rechnung vollständig ist, brauchen wir Anschrift, Steuernummer oder USt-IdNr. und die Angabe, ob du Kleinunternehmer bist. Ob Umsatzsteuer anfällt, klärst du mit deinem Steuerberater.'),
      steuerFormular(st, (b) => api('/api/vertrieb/steuerdaten', { method: 'PUT', body: b }), () => setTimeout(() => location.reload(), 600))),
    h('div', { class: 'card' }, h('h2', {}, 'Rechnung zur Abrechnung einreichen'),
      h('p', { class: 'small muted' }, (d.pflicht ? 'Markentrix zahlt Provisionen erst nach einer Rechnung von dir. ' : '') + 'Wenn eine Abrechnung freigegeben ist, schreibst du dazu eine Rechnung (mit deinen Angaben von oben) und lädst sie hier als PDF hoch (höchstens 5 MB). Markentrix prüft sie und meldet sich bei Fragen.'),
      !d.steuerdaten_da ? h('p', { class: 'msg info' }, 'Bitte zuerst die Steuer- und Gewerbedaten oben speichern.') : '',
      d.monate.length ? h('div', { class: 'stack' }, feld('Abrechnungsmonat', monat), feld('Rechnungsnummer', nummer), feld('Rechnungsbetrag in Euro (wie auf der Rechnung)', betrag), feld('Rechnung als PDF', datei), m,
        h('p', {}, h('button', { class: 'btn', type: 'button', onclick: senden }, 'Rechnung einreichen'))) : h('p', { class: 'muted' }, 'Noch keine freigegebene Abrechnung. Sobald Markentrix eine freigibt, kannst du hier deine Rechnung hochladen.')),
    h('div', { class: 'card' }, h('h2', {}, 'Eingereichte Rechnungen'),
      d.rechnungen.length ? h('div', { class: 'stack' }, d.rechnungen.map(r => h('div', { class: 'row' },
        h('span', {}, text(r.monat) + ' · Nr. ' + r.nummer + ' · ' + euro(r.betrag_cent)), h('span', { class: 'pill ' + PILL[r.status] }, STATUS[r.status]),
        h('a', { href: '/api/vertrieb/rechnungen/' + r.id + '/datei', target: '_blank', rel: 'noopener' }, 'PDF'), r.grund ? h('span', { class: 'small muted' }, r.grund) : '', h('span', { class: 'small muted' }, datum(r.eingereicht_am))))) : h('p', { class: 'muted' }, 'Noch nichts eingereicht.')));
}

/** Admin: Steuerdaten und Rechnungen eines Vertrieblers prüfen. */
export async function rechnungenAdminKarte(pid, knopf) {
  const d = await api('/api/admin/vertrieb/partner/' + pid + '/steuer-rechnungen'), m = h('div', { role: 'status' });
  const fehltMonate = d.monate.filter(x => !d.rechnungen.some(r => text(r.monat) === text(x.monat) && r.status !== 'abgelehnt'));
  const aktion = (r, status, nachfrage) => knopf(nachfrage, async () => {
    let grund = null;
    if (status === 'abgelehnt') { grund = prompt('Was muss der Vertriebler ändern?'); if (!grund) return; }
    try { await api('/api/admin/vertrieb/partner-rechnungen/' + r.id, { method: 'PATCH', body: { status, grund } }); location.reload(); } catch (x) { melde(m, x.message); }
  }, 'sec');
  return h('div', { class: 'card' }, h('h2', {}, 'Steuerdaten und Rechnungen'),
    h('p', { class: 'small muted' }, 'Selbständiger Handelsvertreter: Angaben für die Rechnung und die hochgeladenen Rechnungen zu den freigegebenen Abrechnungen. Das Portal zahlt nichts aus.'),
    h('div', { class: 'row' }, h('label', { style: 'display:flex;gap:8px;align-items:center' }, h('input', { type: 'checkbox', checked: d.pflicht, style: 'width:auto', id: 'pr_pflicht', onchange: async (e) => { try { await api('/api/admin/vertrieb/rechnung-einstellung', { method: 'PUT', body: { pflicht: e.target.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }),
      'Rechnung vor Auszahlung verlangen (Hinweis für Vertriebler und Warnung hier, ab Werk aus; gilt für alle Vertriebler)')),
    d.steuer.steuerdaten_am ? h('p', { class: 'small' }, [d.steuer.anschrift, d.steuer.kleinunternehmer ? 'Kleinunternehmer' : 'umsatzsteuerpflichtig', d.steuer.steuer_nr && 'St.-Nr. ' + d.steuer.steuer_nr, d.steuer.ust_id && 'USt-IdNr. ' + d.steuer.ust_id, d.steuer.gewerbe_angemeldet ? 'Gewerbe angemeldet' : 'Gewerbe nicht bestätigt'].filter(Boolean).join(' · '))
      : h('p', { class: 'msg warn' }, 'Der Vertriebler hat seine Steuer- und Gewerbedaten noch nicht eingetragen.'),
    d.pflicht && fehltMonate.length ? h('p', { class: 'msg warn' }, 'Rechnung fehlt für: ' + fehltMonate.map(x => text(x.monat)).join(', ')) : '',
    d.rechnungen.length ? h('div', { class: 'stack' }, d.rechnungen.map(r => {
      const frei = d.monate.find(x => text(x.monat) === text(r.monat));
      return h('div', { class: 'row' }, h('span', {}, text(r.monat) + ' · Nr. ' + r.nummer + ' · ' + euro(r.betrag_cent) + (frei && frei.summe_cent !== r.betrag_cent ? ' (Abrechnung: ' + euro(frei.summe_cent) + ', bitte prüfen: Umsatzsteuer oder Abweichung)' : '')),
        h('span', { class: 'pill ' + PILL[r.status] }, STATUS[r.status]), h('a', { href: '/api/admin/vertrieb/partner-rechnungen/' + r.id + '/datei', target: '_blank', rel: 'noopener' }, 'PDF'),
        aktion(r, 'geprueft', 'Geprüft'), aktion(r, 'abgelehnt', 'Ablehnen'), aktion(r, 'bezahlt', 'Als bezahlt markieren'), r.grund ? h('span', { class: 'small muted' }, r.grund) : '');
    })) : h('p', { class: 'muted' }, 'Noch keine Rechnung eingereicht.'), m);
}
