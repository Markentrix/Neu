import { h, api, melde, datum, toast } from '../common.js';
import { V, zeige } from './kern.js';

const ART = { auskunft: 'Auskunft', loeschung: 'Löschung', berichtigung: 'Berichtigung', widerspruch: 'Widerspruch', einschraenkung: 'Einschränkung', uebertragung: 'Datenübertragung', sonstiges: 'Sonstiges' };
const QUELLE = { mail: 'E-Mail', brief: 'Brief', telefon: 'Telefon', formular: 'Formular', persoenlich: 'Persönlich' };
const STATUS = { neu: 'neu', in_arbeit: 'in Arbeit', erledigt: 'erledigt', abgelehnt: 'abgelehnt' };
const feld = (label, el) => h('div', {}, h('label', {}, label), el);
const val = (el) => /** @type {HTMLInputElement} */ (el).value.trim();

function herunterladen(daten, name) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(daten, null, 2)], { type: 'application/json' }));
  const a = h('a', { href: url, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Eine Anfrage: Identität bestätigen, Daten suchen, Auskunft laden, anonymisieren. */
function karte(a, heute) {
  const m = h('div', { role: 'status' }), treffer = h('div'), offen = a.status === 'neu' || a.status === 'in_arbeit';
  const mail = h('input', { type: 'email', value: a.email || '', maxlength: 200, autocomplete: 'off' }), tel = h('input', { type: 'tel', value: a.telefon || '', maxlength: 60, autocomplete: 'off' });
  const krit = () => ({ email: val(mail) || null, telefon: val(tel) || null, anfrage_id: a.id });
  const suchen = async () => {
    try {
      const r = await api('/api/kunde/betroffene/suche', { method: 'POST', body: { email: val(mail) || null, telefon: val(tel) || null } });
      const e = Object.values(r.treffer);
      treffer.replaceChildren(e.length ? h('ul', {}, e.map(x => h('li', {}, x.titel + ': ' + x.anzahl))) : h('p', { class: 'small muted' }, 'Zu dieser Adresse oder Nummer ist im Portal nichts gespeichert.'));
      melde(m, '', 'ok');
    } catch (x) { melde(m, x.message); }
  };
  const auskunft = async () => {
    try { const r = await api('/api/kunde/betroffene/auskunft', { method: 'POST', body: krit() }); herunterladen(r, 'auskunft-' + a.id.slice(0, 8) + '.json'); melde(m, 'Die Datei wurde heruntergeladen. Prüfen Sie sie, bevor Sie sie der Person schicken.', 'ok'); }
    catch (x) { melde(m, x.message); }
  };
  const loeschen = h('button', { class: 'btn danger', type: 'button', onclick: async () => {
    if (!loeschen.dataset.bereit) { loeschen.dataset.bereit = '1'; loeschen.textContent = 'Ja, jetzt unwiderruflich anonymisieren'; return; }
    try {
      const r = await api('/api/kunde/betroffene/loeschen', { method: 'POST', body: { ...krit(), bestaetigt: true } });
      const n = (o) => Object.values(o || {}).reduce((s, x) => s + x, 0);
      toast(n(r.anonymisiert) + n(r.geloescht) + ' Einträge anonymisiert oder gelöscht' + (n(r.aufbewahrt) ? '; ' + n(r.aufbewahrt) + ' Bestellung(en) bleiben wegen der Aufbewahrungsfrist (' + r.aufbewahrung_jahre + ' Jahre) erhalten' : '') + '.', 'ok');
      zeige();
    } catch (x) { loeschen.dataset.bereit = ''; loeschen.textContent = 'Anonymisieren / löschen'; melde(m, x.message); }
  } }, 'Anonymisieren / löschen');
  const setze = async (body) => { try { await api('/api/kunde/betroffene/' + a.id, { method: 'PATCH', body }); zeige(); } catch (x) { melde(m, x.message); } };
  const spaet = offen && a.frist_am < heute;
  return h('div', { class: 'card' },
    h('div', { class: 'row' }, h('h3', { style: 'margin:0' }, ART[a.art] + ': ' + a.name), h('span', { class: 'pill ' + (a.status === 'erledigt' ? 'ok' : spaet ? 'bad' : offen ? 'warn' : '') }, STATUS[a.status])),
    h('p', { class: 'small muted' }, 'Eingang ' + datum(a.eingang_am) + ' per ' + (QUELLE[a.quelle] || a.quelle) + ' · Frist ' + datum(a.frist_am) + (spaet ? ' (überschritten)' : '') + (a.erledigt_am ? ' · erledigt am ' + datum(a.erledigt_am) : '')),
    a.nachricht ? h('p', { class: 'small' }, a.nachricht) : '',
    offen ? h('div', { class: 'stack' },
      h('label', { style: 'display:flex;gap:8px;align-items:center' }, h('input', { type: 'checkbox', checked: a.identitaet_geprueft, style: 'width:auto', onchange: (e) => setze({ identitaet_geprueft: e.target.checked }) }), 'Identität der Person geprüft (z. B. Antwort von der bekannten Adresse, Rückruf). Ohne Haken gibt es keine Auskunft und keine Löschung.'),
      feld('E-Mail der Person', mail), feld('Telefon der Person', tel),
      h('div', { class: 'row' }, h('button', { class: 'btn ghost', type: 'button', onclick: suchen }, 'Was ist gespeichert?'),
        a.identitaet_geprueft ? h('button', { class: 'btn', type: 'button', onclick: auskunft }, 'Auskunft als Datei') : '', a.identitaet_geprueft ? loeschen : ''),
      treffer, m,
      h('div', { class: 'row' }, h('button', { class: 'btn ghost', type: 'button', onclick: () => setze({ status: 'erledigt' }) }, 'Als erledigt markieren'), h('button', { class: 'btn ghost', type: 'button', onclick: () => setze({ status: 'abgelehnt' }) }, 'Ablehnen (z. B. nicht berechtigt)'))) : '');
}

V.betroffene = async () => {
  const d = await api('/api/kunde/betroffene'), m = h('div', { role: 'status' });
  const art = h('select', {}, Object.entries(ART).map(([k, t]) => h('option', { value: k }, t))), quelle = h('select', {}, Object.entries(QUELLE).map(([k, t]) => h('option', { value: k }, t)));
  const name = h('input', { maxlength: 200 }), mail = h('input', { type: 'email', maxlength: 200 }), tel = h('input', { type: 'tel', maxlength: 60 }), text = h('textarea', { rows: 3, maxlength: 3000 });
  const heute = String(d.heute).slice(0, 10);
  return h('div', { class: 'stack' },
    h('div', { class: 'card' }, h('h2', {}, 'Neue Anfrage erfassen'),
      h('p', { class: 'small muted' }, 'Sie sind für die Daten Ihrer Besucher, Besteller und Terminbucher verantwortlich. Wer Auskunft, Löschung oder Berichtigung verlangt, muss innerhalb eines Monats eine Antwort bekommen. Erfassen Sie die Anfrage hier, das Portal findet die Daten. Rechnungsrelevante Bestellungen dürfen Sie nicht sofort löschen: sie bleiben bis zum Ende der Aufbewahrungsfrist erhalten (nur auf Anfrage anonymisierbar danach). Rechtliche Fragen klärt Ihr Anwalt oder Datenschutzbeauftragter.'),
      feld('Art der Anfrage', art), feld('Eingang per', quelle), feld('Name der Person', name), feld('E-Mail der Person', mail), feld('Telefon der Person', tel), feld('Was wurde geschrieben? (freiwillig)', text),
      m, h('p', {}, h('button', { class: 'btn', type: 'button', onclick: async () => {
        try { await api('/api/kunde/betroffene', { method: 'POST', body: { art: art.value, quelle: quelle.value, name: val(name), email: val(mail) || null, telefon: val(tel) || null, nachricht: val(text) || null } }); zeige(); } catch (x) { melde(m, x.message); }
      } }, 'Anfrage anlegen'))),
    d.anfragen.length ? d.anfragen.map(a => karte(a, heute)) : h('div', { class: 'card' }, h('p', { class: 'muted' }, 'Noch keine Anfragen erfasst.')));
};
