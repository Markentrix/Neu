import { h, api, bestaetige, csvLaden, datum, dialog, euro, melde } from '../common.js';
import { lastschriftKarte } from './einstellungen.js';
import { neukundenAngebot } from './leadangebot.js';
import { terminFelder } from './terminfelder.js';
import { angebotSeitenKarte, positionsZusatz } from './angebotseiten.js';
import { angebotsAuswertungKarte } from './angebotsplus.js';
import { rechnungenJahrKarte } from './rechnungsjahr.js';
import { ausgabenKarte } from './ausgaben.js';
import { ustvaKarte } from './ustva.js';
import { rentabilitaetKarte } from './zeit.js';
import { angebotsstartDialog } from './angebotsstart.js';
import { rechnungsartName, teilHinweis, teilrechnungDialog, zahlungenDialog } from './teilrechnung.js';
import { V, auswahl, fehler, filterKarte, fmtEuro, knopf, kopf, sicher, tabelle } from './kern.js';

// ---------------------------------------------------------------- Angebote und Rechnungen
export const BELEG_ST = { entwurf: '', gestellt: 'warn', versendet: 'warn', angenommen: 'ok', abgelehnt: 'bad', bezahlt: 'ok', storniert: 'bad' };
export const belegPill = (z) => {
  const gesehen = z.angesehen_am && ['gestellt', 'versendet'].includes(z.status) && !z.ueberfaellig;
  const wann = gesehen ? new Date(z.angesehen_am).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
  return h('span', { class: 'pill ' + (z.ueberfaellig ? 'bad' : gesehen ? 'ok' : BELEG_ST[z.status] || ''), title: gesehen ? 'Vom Empfänger geöffnet am ' + new Date(z.angesehen_am).toLocaleString('de-DE') : '' }, z.ueberfaellig ? 'überfällig' : gesehen ? 'geöffnet ' + wann : z.status);
};
export const belegArt = (z) => z.storno_von ? 'Storno' : z.art === 'rechnung' ? 'Rechnung' : 'Angebot';
export const eurIn = (v) => { const n = Math.round(parseFloat(String(v).replace(/\./g, '').replace(',', '.')) * 100); return Number.isFinite(n) ? n : 0; };
export const eurOut = (c) => (c / 100).toFixed(2).replace('.', ',');

/**
 * Zahlungserinnerungen und Mahnungen: zeigt zu jeder überfälligen Rechnung die nächste Stufe mit fertigem Mailtext.
 * Nichts wird automatisch verschickt: Du prüfst und bearbeitest den Text, dann sendest du die Ausgewählten.
 * @param {string[]} [nurIds] nur diese Rechnungen anzeigen
 * @param {string} [fokus] diese Rechnung vormarkieren und nach oben stellen
 */
export async function erinnerungsDialog(nurIds, fokus) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Zahlungserinnerungen prüfen', inhalt, true);
  try {
    let liste = await api('/api/admin/mahnvorschlaege');
    if (nurIds && nurIds.length) liste = liste.filter(z => nurIds.includes(z.id));
    if (fokus) liste.sort((a, b) => Number(b.id === fokus) - Number(a.id === fokus));
    const m = h('div'), zeilen = [];
    const senden = async () => {
      const eintraege = zeilen.filter(z => z.cb.checked).map(z => ({ id: z.v.id, stufe: z.v.stufe, text: z.text.value }));
      if (!eintraege.length) { melde(m, 'Bitte mindestens eine Rechnung auswählen.'); return; }
      if (!(await bestaetige(eintraege.length + ' Mail(s) mit PDF-Anhang jetzt an die Kunden senden?'))) return;
      try {
        const r = await api('/api/admin/mahnungen/senden', { method: 'POST', body: { eintraege } });
        const fehlerListe = r.ergebnis.filter(x => !x.gesendet);
        m.replaceChildren(h('div', { class: 'msg ' + (fehlerListe.length ? 'err' : 'ok') }, r.gesendet + ' von ' + eintraege.length + ' verschickt.' + (fehlerListe.length ? ' Nicht verschickt: ' + fehlerListe.map(x => (liste.find(v => v.id === x.id) || {}).nummer + ' (' + x.grund + ')').join('; ') : '')));
        if (r.gesendet) setTimeout(() => { d.zu(); if (location.hash.startsWith('#belege') || location.hash.startsWith('#uebersicht') || location.hash === '#meintag') location.reload(); }, 1600);
      } catch (x) { fehler(m, x); }
    };
    inhalt.replaceChildren(
      h('p', { class: 'small muted' }, 'Es wird nichts automatisch verschickt. Prüfe die Texte, ändere sie bei Bedarf und sende dann die ausgewählten Mails. Die PDF der jeweiligen Stufe hängt automatisch an.'),
      ...(liste.length ? liste.map(v => {
        const text = h('textarea', { rows: 9, 'aria-label': 'Mailtext ' + v.nummer, hidden: true }, v.text || '');
        const cb = h('input', { type: 'checkbox', style: 'width:auto', checked: v.moeglich && !v.warnung && (!fokus || v.id === fokus), disabled: !v.moeglich, 'aria-label': 'Rechnung ' + v.nummer + ' auswählen' });
        zeilen.push({ v, cb, text });
        return h('div', { class: 'mahnzeile' + (v.moeglich ? '' : ' aus') },
          h('div', { class: 'kopfz' }, cb, h('div', { class: 'grow' }, h('b', {}, v.firma), ' ', h('span', { class: 'small muted' }, v.nummer + ' · ' + euro(v.brutto_cent) + ' · seit ' + v.tage + ' Tagen überfällig')),
            v.stufe ? h('span', { class: 'pill warn' }, v.titel) : h('span', { class: 'pill bad' }, 'nicht möglich'),
            v.moeglich ? knopf('Text ansehen / ändern', () => { text.hidden = !text.hidden; }, 'sec') : ''),
          v.warnung ? h('div', { class: 'small', style: 'color:var(--warnfg);margin-top:4px' }, '⚠ ' + v.warnung) : '', !v.moeglich ? h('div', { class: 'small muted', style: 'margin-top:4px' }, v.grund) : '',
          v.moeglich ? h('div', { class: 'small muted', style: 'margin-top:4px' }, 'An: ' + v.email + ' · Betreff: ' + v.betreff) : '', text);
      }) : [h('p', { class: 'muted' }, 'Keine überfälligen Rechnungen. Alles bezahlt oder noch nicht fällig. ✅')]),
      m, liste.length ? h('p', {}, knopf('Ausgewählte senden', senden, 'btn')) : '');
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}

/** Erinnerung an ein Angebot ohne Antwort: zeigt den Mailtext zum Prüfen und Ändern, verschickt erst nach Klick. */
export async function angebotErinnerungDialog(bid, nachher) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Angebot: Erinnerung senden', inhalt, true);
  try {
    const v = await api('/api/admin/angebote-erinnerung/' + bid), m = h('div');
    if (!v.moeglich) { inhalt.replaceChildren(h('div', { class: 'msg info' }, v.grund), h('p', { class: 'small muted' }, v.erinnerungen ? v.erinnerungen + ' Erinnerung(en) wurden bereits gesendet.' : '')); return; }
    const betreff = h('input', { value: v.betreff, maxlength: 200, 'aria-label': 'Betreff' }), text = h('textarea', { rows: 14, maxlength: 6000, 'aria-label': 'Mailtext' }, v.text);
    inhalt.replaceChildren(
      h('p', { class: 'small muted' }, 'Es wird nichts automatisch verschickt. Prüfe den Text, ändere ihn bei Bedarf und sende dann. Das Angebot hängt als PDF an. Das ist Erinnerung ' + v.stufe + ' von 3.' + (v.hinweis ? ' ' + v.hinweis : '')),
      h('p', { class: 'small' }, h('b', {}, 'An: '), v.an), h('label', {}, 'Betreff'), betreff, h('label', {}, 'Text'), text, m,
      h('p', {}, knopf('Erinnerung jetzt senden', async () => {
        if (!(await bestaetige('Erinnerung mit PDF jetzt an ' + v.an + ' senden?'))) return;
        try {
          const r = await api('/api/admin/angebote-erinnerung/' + bid, { method: 'POST', body: { text: text.value, betreff: betreff.value } });
          melde(m, r.gesendet ? 'Erinnerung gesendet.' : 'Nicht gesendet: ' + r.grund, r.gesendet ? 'ok' : 'err');
          if (r.gesendet) setTimeout(() => { d.zu(); if (nachher) nachher(); else location.reload(); }, 1200);
        } catch (x) { fehler(m, x); }
      }, 'btn')));
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}

/** Gültigkeit eines Angebots verlängern (auch abgelaufen). Der Online-Link bleibt gleich, danach ist wieder eine Erinnerung möglich. */
export function angebotVerlaengernDialog(bid, nachher) {
  const m = h('div'), tage = h('select', { 'aria-label': 'Verlängern um' }, [7, 14, 30, 60].map(t => h('option', { value: t, selected: t === 14 }, t + ' Tage ab heute')));
  const d = dialog('Angebot: Gültigkeit verlängern', h('div', {}, h('p', { class: 'small muted' }, 'Das Angebot gilt danach wieder bis zum gewählten Tag. Der Link und das PDF bleiben gleich, die Erinnerungen fangen von vorn an. Es wird nichts verschickt; danach kannst du „Erinnerung senden“ nutzen.'),
    h('label', {}, 'Gültig noch'), tage, m, h('p', {}, knopf('Verlängern', async () => {
      try { const r = await api('/api/admin/angebote-erinnerung/' + bid + '/verlaengern', { method: 'POST', body: { tage: Number(tage.value) } }); melde(m, 'Gültig bis ' + datum(r.faellig_am) + '.', 'ok'); setTimeout(() => { d.zu(); if (nachher) nachher(); else location.reload(); }, 900); }
      catch (x) { fehler(m, x); }
    }, 'btn'))), true);
}

/** Hinweis „Mail nicht zugestellt“ (leer, wenn alles gut war). */
export const mailFehlerHinweis = (z) => z.mail_fehler ? h('div', { class: 'msg err small' }, 'Mail nicht zugestellt (' + datum(z.mail_fehler_am) + '): ' + z.mail_fehler + ' Bitte E-Mail-Adresse prüfen und erneut senden.') : '';

/** Grund festhalten, warum ein Angebot noch nicht angenommen wurde (Auswahl und kurzer Text). Fließt in die Auswertung ein. */
export async function angebotGrundDialog(bid, aktuell, nachher) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Angebot: Grund festhalten', inhalt, true);
  try {
    const { gruende } = await api('/api/admin/angebote-grund'), m = h('div');
    const wahl = h('select', { 'aria-label': 'Grund' }, h('option', { value: '' }, '– kein Grund –'), gruende.map(g => h('option', { value: g.code, selected: g.code === (aktuell || {}).code }, g.name)));
    const text = h('input', { maxlength: 500, placeholder: 'Kurz in eigenen Worten (optional)', 'aria-label': 'Anmerkung', value: (aktuell || {}).text || '' });
    inhalt.replaceChildren(h('p', { class: 'small muted' }, 'Woran liegt es, dass das Angebot noch nicht angenommen wurde? Das hilft dir zu sehen, ob Preis, Umfang oder Zeitpunkt der häufigste Grund ist.'),
      h('label', {}, 'Grund'), wahl, h('label', {}, 'Anmerkung'), text, m,
      h('p', {}, knopf('Speichern', async () => {
        try { await api('/api/admin/angebote-grund/' + bid, { method: 'POST', body: { code: wahl.value, text: text.value } }); melde(m, 'Gespeichert.', 'ok'); setTimeout(() => { d.zu(); if (nachher) nachher(); else location.reload(); }, 700); }
        catch (x) { fehler(m, x); }
      }, 'btn')));
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}

export async function abgleichKarte() {
  const m = h('div'), erg = h('div'); let csvText = '';
  const datei = h('input', { type: 'file', accept: '.csv,.txt,text/csv', onchange: (e) => { const f = e.target.files[0]; if (!f) return; const r = new FileReader(); r.onload = () => { csvText = String(r.result); }; r.readAsText(f, 'utf-8'); } });
  const zeige = (j, gebucht) => {
    erg.replaceChildren(
      h('p', {}, j.zeilen + ' Zeilen gelesen. ', gebucht ? h('b', {}, j.gebucht + ' Rechnung(en) als bezahlt gebucht.') : 'Das ist erst eine Vorschau, es wurde noch nichts gebucht.'),
      h('h3', {}, 'Passt genau (' + j.sicher.length + ')'), tabelle([['Rechnung', z => z.nummer], ['Kunde', z => z.firma], ['Betrag', z => fmtEuro(z.eingang_cent)], ['Datum', z => z.datum ? datum(z.datum) : '']], j.sicher, 'Keine eindeutigen Treffer.'),
      h('h3', {}, 'Bitte prüfen: Betrag weicht ab (' + j.abweichend.length + ')'), tabelle([['Rechnung', z => z.nummer], ['Kunde', z => z.firma], ['Rechnung', z => z.rechnung_cent == null ? '–' : fmtEuro(z.rechnung_cent)], ['Eingang', z => fmtEuro(z.eingang_cent)]], j.abweichend, 'Keine.'),
      h('p', { class: 'small muted' }, 'Abweichende Beträge werden nur gebucht, wenn der Haken „Teilbeträge“ gesetzt ist und der Betrag unter dem offenen Betrag liegt. Alles andere bitte in der Rechnung unter „Zahlungen“ eintragen.'),
      (j.zu_klaeren || []).length ? h('div', { class: 'msg warn' }, h('b', {}, 'Bitte klären (' + j.zu_klaeren.length + '): gleiche Zeile schon aus einer anderen Datei gebucht'),
        h('p', { class: 'small' }, 'Ohne Transaktions-ID der Bank ist nicht erkennbar, ob es dieselbe oder eine zweite echte Zahlung ist. Diese Zeilen werden nicht automatisch gebucht.'),
        tabelle([['Datum', z => z.datum ? datum(z.datum) : ''], ['Betrag', z => fmtEuro(z.eingang_cent)], ['Verwendungszweck', z => z.text], ['Früher gebucht für', z => z.frueher_rechnung || '–']], j.zu_klaeren, '')) : '',
      h('h3', {}, 'Nicht zugeordnet (' + j.unbekannt.length + ')'), tabelle([['Datum', z => z.datum ? datum(z.datum) : ''], ['Betrag', z => fmtEuro(z.eingang_cent)], ['Verwendungszweck', z => z.text]], j.unbekannt, 'Keine.'));
    if (!gebucht && j.sicher.length) erg.append(h('p', {}, knopf(j.sicher.length + ' Treffer als bezahlt buchen', () => los(true), 'btn')));
  };
  const teil = h('input', { type: 'checkbox', style: 'width:auto' });
  const los = async (anwenden) => { if (!csvText) { fehler(m, new Error('Bitte zuerst die CSV-Datei auswählen.')); return; }
    try { const j = await api('/api/admin/belege/zahlungsabgleich', { method: 'POST', body: { csv: csvText, anwenden, teilzahlungen: teil.checked } }); m.replaceChildren(); zeige(j, anwenden); } catch (x) { fehler(m, x); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Zahlungseingänge abgleichen'),
    h('p', { class: 'small muted' }, 'Kontoauszug als CSV-Datei aus dem Online-Banking exportieren und hier auswählen. Gebucht wird nur, wenn Rechnungsnummer im Verwendungszweck steht und der Betrag genau stimmt. Zuerst siehst du eine Vorschau.'),
    m, h('div', { class: 'row' }, datei, knopf('Vorschau', () => los(false))), h('label', { class: 'row small' }, teil, ' Eindeutige Teilbeträge als Teilzahlung buchen (die Rechnung bleibt offen, bis alles da ist)'), erg);
}

V.belege = async () => {
  const q = new URLSearchParams(location.hash.split('?')[1] || '');
  const art = q.get('art') || '', status = q.get('status') || '';
  const d = await api('/api/admin/belege?art=' + art + '&status=' + status), s = d.summen;
  const f = (a, st, l) => h('button', { class: (art === a && status === st) ? 'on' : '', onclick: () => { location.hash = '#belege?art=' + a + '&status=' + st; } }, l);
  const leiste = h('div', { class: 'sammelleiste', hidden: true });
  const sel = auswahl((g) => {
    leiste.hidden = !g.size;
    const ausgewaehlt = d.belege.filter(z => g.has(z.id));
    leiste.replaceChildren(h('b', {}, g.size + ' ausgewählt'),
      knopf('Erinnerungen dazu prüfen', () => erinnerungsDialog([...g]), 'sec'),
      knopf('Auswahl als CSV', () => csvLaden('belege-auswahl.csv', ['Nummer', 'Art', 'Kunde', 'Betreff', 'Datum', 'Fällig', 'Brutto (EUR)', 'Status'], ausgewaehlt.map(z => [z.nummer || 'Entwurf', belegArt(z), z.kundennummer + ' ' + z.firma, z.betreff, z.datum, z.faellig_am, (z.brutto_cent / 100).toFixed(2).replace('.', ','), z.status])), 'sec'),
      knopf('Auswahl aufheben', () => sel.leeren(), 'sec'));
  });
  if (q.get('erinnerung')) setTimeout(() => erinnerungsDialog(), 200);
  return h('div', { class: 'stack' }, kopf('Angebote & Rechnungen', knopf('+ Rechnung schreiben', () => neueRechnung(), 'btn'), knopf('+ Angebot an Neukunden', () => neukundenAngebot(), 'sec'), s.ueberfaellig_n ? knopf('Zahlungserinnerungen prüfen (' + s.ueberfaellig_n + ')', () => erinnerungsDialog(), 'btn') : ''),
    h('p', { class: 'small' }, h('a', { href: '/api/admin/belege-export.csv', target: '_blank', rel: 'noopener' }, 'Rechnungen als CSV exportieren (Buchhaltung/sevDesk)')),
    await sicher(rechnungenJahrKarte),
    await sicher(ausgabenKarte),
    ustvaKarte(),
    await sicher(rentabilitaetKarte),
    await sicher(angebotsAuswertungKarte),
    await abgleichKarte(),
    await sicher(lastschriftKarte),
    h('div', { class: 'grid3' },
      h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Offen'), h('b', {}, euro(s.offen))),
      h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Überfällig (' + s.ueberfaellig_n + ')'), h('b', {}, euro(s.ueberfaellig))),
      h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Bezahlt diesen Monat'), h('b', {}, euro(s.bezahlt_monat)))),
    h('div', { class: 'card' }, await filterKarte('belege'), h('div', { class: 'tabs' }, f('', '', 'Alle'), f('rechnung', '', 'Rechnungen'), f('angebot', '', 'Angebote'), f('rechnung', 'gestellt', 'Offen'), f('rechnung', 'bezahlt', 'Bezahlt'), f('', 'entwurf', 'Entwürfe')),
      leiste, tabelle([[sel.alle, z => sel.haken(z.id)], ['Nr.', z => h('a', { href: z.kunden_id ? '#beleg/' + z.id : '#lead/' + z.lead_id }, z.nummer || 'Entwurf')], ['Art', belegArt], ['Kunde', z => z.kundennummer + ' ' + z.firma], ['Betreff', z => z.betreff], ['Datum', z => datum(z.datum)], ['Fällig/gültig bis', z => datum(z.faellig_am)], ['Betrag', z => fmtEuro(z.brutto_cent)], ['Status', belegPill]], d.belege, 'Noch keine Belege. Anlegen im jeweiligen Kunden.', h('a', { class: 'btn', href: '#kunden' }, 'Zu den Kunden'))),
    h('p', { class: 'small muted' }, 'Hinweis: Ausgestellte Rechnungen sind E-Rechnungen im Format ZUGFeRD (PDF mit eingebetteten Rechnungsdaten, Profil EN 16931). Ab 2027/2028 gelten für Rechnungen zwischen Unternehmen schrittweise Pflichten zur E-Rechnung; bitte mit der Steuerberatung abstimmen.'));
};

/** Rechnung aus der Übersicht schreiben: vorhandenen Kunden wählen oder neuen Kunden anlegen, dann öffnet sich der Entwurf. */
async function neueRechnung() {
  const kunden = await api('/api/admin/kunden').catch(() => []);
  const m = h('p', { class: 'small', role: 'status' });
  const suche = h('input', { type: 'search', placeholder: 'Kunde suchen (Name oder Nummer)', 'aria-label': 'Kunde suchen', autocomplete: 'off' });
  const wahl = h('select', { 'aria-label': 'Kunde für die Rechnung', size: 9, style: 'width:100%' });
  const fuell = () => {
    const q = suche.value.trim().toLowerCase();
    wahl.replaceChildren(...kunden.filter(z => !q || (z.firma + ' ' + (z.kundennummer || '')).toLowerCase().includes(q)).slice(0, 300)
      .map(z => h('option', { value: z.id }, (z.kundennummer ? z.kundennummer + ' · ' : '') + z.firma + (z.referenzkunde ? ' (Referenzkunde)' : ''))));
    const frei = [...wahl.options].find(o => !o.disabled); if (frei) frei.selected = true;
  };
  suche.oninput = fuell; fuell();
  const feld = (label, name, extra = {}) => h('div', {}, h('label', {}, label), h('input', { name, autocomplete: 'off', ...extra }));
  const neuForm = h('form', { class: 'stack', hidden: true, onsubmit: (e) => e.preventDefault() },
    h('div', { class: 'form2' }, feld('Firma / Name *', 'firma'), feld('Ansprechpartner', 'ansprechpartner')),
    feld('Straße und Hausnummer', 'strasse'), h('div', { class: 'form2' }, feld('PLZ', 'plz', { maxlength: 10 }), feld('Ort', 'ort')), feld('E-Mail (für den Rechnungsversand)', 'email', { type: 'email' }));
  const liste = h('div', { class: 'stack' }, h('p', { class: 'small muted' }, kunden.length + ' Kunden. Bei Referenzkunden (kostenlose Website gegen Nennung) trägst du nur Zusatzleistungen ein.'), suche, wahl);
  const umschalter = h('button', { class: 'btn sec', type: 'button' }, '+ Neuen Kunden anlegen');
  let neu = false;
  umschalter.onclick = () => { neu = !neu; neuForm.hidden = !neu; liste.hidden = neu; umschalter.textContent = neu ? '← Zurück zur Kundenliste' : '+ Neuen Kunden anlegen'; weiter.textContent = neu ? 'Kunde anlegen und weiter zur Rechnung' : 'Weiter zum Entwurf'; m.textContent = ''; };
  const weiter = h('button', { class: 'btn', onclick: async (e) => {
    if (!neu) { if (!wahl.value) { melde(m, 'Bitte einen Kunden wählen.'); return; } location.hash = '#neubeleg/' + wahl.value + '/rechnung'; return; }
    const d = Object.fromEntries(new FormData(neuForm)); if (!String(d.firma).trim()) { melde(m, 'Bitte Firma oder Name eintragen.'); return; }
    e.target.disabled = true;
    try {
      const r = await api('/api/admin/kunden', { method: 'POST', body: { firma: String(d.firma).trim(), ansprechpartner: d.ansprechpartner || null, strasse: d.strasse || null, plz: d.plz || null, ort: d.ort || null, email: d.email || null } });
      location.hash = '#neubeleg/' + r.id + '/rechnung';
    } catch (x) { e.target.disabled = false; melde(m, x.message); }
  } }, 'Weiter zum Entwurf');
  dialog('Rechnung schreiben', h('div', { class: 'stack' },
    h('p', { class: 'small muted' }, 'Wähle einen Kunden oder lege einen neuen an. Danach siehst du den Entwurf: Positionen eintragen, prüfen und ausstellen. Erst beim Ausstellen bekommt die Rechnung ihre Nummer.'),
    liste, neuForm, m, umschalter, weiter));
}

export async function belegEditor(id, kid, art) {
  let b, k, vorschlag = [], gebuchtTermin = null, eInfo = null;
  if (id) { const r = await api('/api/admin/belege/' + id); b = r.beleg; k = r.kunde; gebuchtTermin = r.termin_gebucht; eInfo = r.e_rechnung; if (!k && b.lead_id) { location.hash = '#lead/' + b.lead_id; return h('div'); } }
  else {
    const r = await api('/api/admin/kunden/' + kid), v = await api('/api/admin/kunden/' + kid + '/belege-vorlage');
    k = { kundennummer: r.kunde.kundennummer, firma: r.kunde.firma, email: r.kunde.email, referenzkunde: r.kunde.referenzkunde };
    vorschlag = v.positionen;
    const firma = v.firma || r.kunde.firma, re = art === 'rechnung';
    b = { art, status: 'entwurf', betreff: '', leistungszeitraum: '', positionen: vorschlag, kunden_id: kid,
      einleitung: (v.gruss || 'Guten Tag,') + '\n\n' + (re ? 'vielen Dank für die gute Zusammenarbeit mit ' + firma + '. Für unsere Leistungen stellen wir Ihnen Folgendes in Rechnung.' : 'vielen Dank für Ihr Interesse. Hier ist unser Angebot für ' + firma + '.'),
      schluss: re ? 'Bitte überweisen Sie den Betrag innerhalb der angegebenen Frist unter Angabe der Rechnungsnummer. Bei Fragen melden Sie sich gern. Vielen Dank für Ihr Vertrauen.' : 'Bei Fragen melden Sie sich gern. Wir freuen uns auf die Zusammenarbeit mit ' + firma + '.' };
  }
  const frei = b.status === 'entwurf', m = h('div');
  const zeilen = [...b.positionen];
  const box = h('div'), sum = h('div', { class: 'small muted', style: 'text-align:right' });
  const feldB = (name, wert, extra = {}) => h('input', { name, value: wert ?? '', disabled: !frei, ...extra });
  const betreff = feldB('betreff', b.betreff, { placeholder: 'z. B. Website-Paket' }), zeitraum = feldB('leistungszeitraum', b.leistungszeitraum, { placeholder: 'z. B. November 2026' }), frist = h('select', { name: 'zahlungsziel_tage', disabled: !frei, 'aria-label': 'Zahlungsfrist' }, [['', 'Standard aus den Einstellungen'], ['0', 'Sofort fällig'], ['7', '7 Tage'], ['14', '14 Tage'], ['21', '21 Tage'], ['30', '30 Tage'], ['60', '60 Tage']].map(([v, t]) => h('option', { value: v, selected: String(b.zahlungsziel_tage ?? '') === v }, t))),
    referenz = feldB('kaeufer_referenz', b.kaeufer_referenz, { placeholder: 'nur bei Behörden: Leitweg-ID', maxlength: 100 });
  const istAngebot = (b.art || art) === 'angebot';
  const leist = h('textarea', { rows: 5, disabled: !frei, 'aria-label': 'Das bekommt der Kunde', placeholder: 'Eine Zeile pro Punkt. „## “ davor = Zwischenüberschrift.' }); leist.value = (b.leistungen || []).join('\n');
  const pakete = istAngebot && frei ? await api('/api/admin/katalog/leistungstexte').catch(() => []) : [];
  const katalog = frei ? ((await api('/api/admin/preise').catch(() => ({ aktuell: [] }))).aktuell || []).filter(p => !p.nur_auf_anfrage && (p.einrichtung_cent || p.monatlich_cent || p.projekt_cent)) : [];
  const preisWahl = h('select', { 'aria-label': 'Paket mit Preis als Position einfügen', style: 'margin:6px 0', onchange: () => {
    const p = katalog.find(x => x.code === preisWahl.value); preisWahl.value = ''; if (!p) return;
    while (zeilen.length && !zeilen[zeilen.length - 1].text.trim() && !Number(zeilen[zeilen.length - 1].preis_cent)) zeilen.pop();   // leere letzte Zeile ersetzen
    const neu = (text, preis_cent, einheit = '') => zeilen.push({ text, menge: 1, einheit, preis_cent });
    if (p.einrichtung_cent) neu('Einrichtung ' + p.name, p.einrichtung_cent);
    if (p.staffel && p.staffel.length > 1) p.staffel.forEach((st, i, l) => { const bis = i + 1 < l.length ? (l[i + 1].ab_monat - 1 === st.ab_monat ? 'Monat ' + st.ab_monat : 'Monat ' + st.ab_monat + '–' + (l[i + 1].ab_monat - 1)) : 'ab Monat ' + st.ab_monat; neu(p.name + ' – monatlich, ' + bis, st.cent, 'Monat'); });
    else if (p.monatlich_cent) neu(p.name + ' – monatlich', p.monatlich_cent, 'Monat');
    if (p.projekt_cent) neu(p.name + ' – Projektpreis', p.projekt_cent);
    zeichne();
  } }, h('option', { value: '' }, '+ Paket aus der Preisliste als Position einfügen …'), katalog.map(p => h('option', { value: p.code }, p.name + ' (' + [p.einrichtung_cent && 'Einr. ' + euro(p.einrichtung_cent), p.monatlich_cent && euro(p.monatlich_cent) + '/Monat', p.projekt_cent && euro(p.projekt_cent)].filter(Boolean).join(', ') + ')')));
  const paketWahl = h('select', { 'aria-label': 'Leistungen eines Pakets einfügen', style: 'margin-bottom:8px', onchange: () => { const p = pakete.find(x => x.code === paketWahl.value); paketWahl.value = ''; if (p && (p.leistungen || []).length) leist.value = (leist.value.trim() ? leist.value.trim() + '\n' : '') + (leist.value.trim() ? '## ' + p.name + '\n' : '') + p.leistungen.join('\n'); } }, h('option', { value: '' }, '+ Leistungen eines Pakets einfügen …'), pakete.map(p => h('option', { value: p.code }, p.name)));
  const einl = h('textarea', { rows: 3, disabled: !frei }, b.einleitung || ''), schluss = h('textarea', { rows: 3, disabled: !frei }, b.schluss || '');
  const seitenKarte = istAngebot ? angebotSeitenKarte({ seiten: b.angebot_inhalt, frei, ansprechpartner: (b.empfaenger && b.empfaenger.ansprechpartner) || '', positionen: () => zeilen, betreff: () => betreff.value, extraTexte: () => [betreff.value, einl.value, schluss.value, ...zeilen.map(z => z.text + ' ' + (z.beschreibung || ''))], onVorlage: (v) => {
    zeilen.splice(0, zeilen.length, ...v.positionen); betreff.value = v.betreff || ''; einl.value = v.einleitung || ''; schluss.value = v.schluss || ''; zeichne(); } }) : null;
  const termine = istAngebot ? terminFelder({ vorhanden: b.terminvorschlaege || [], gebucht: gebuchtTermin, belegId: id, eigenerKnopf: !frei }) : null;
  const rechne = () => { const n = zeilen.reduce((a, z) => a + Math.round(Number(z.menge || 0) * (z.preis_cent || 0)), 0); sum.textContent = 'Zwischensumme netto: ' + euro(n) + (frei ? ' (Umsatzsteuer wird beim Ausstellen nach den Firmendaten berechnet)' : ''); };
  const zeichne = () => {
    box.replaceChildren(...zeilen.map((z, i) => h('div', {}, h('div', { class: 'row', style: 'margin-bottom:6px;align-items:center' },
      h('div', { class: 'grow' }, h('input', { value: z.text, placeholder: 'Beschreibung', disabled: !frei, oninput: (e) => { z.text = e.target.value; } })),
      h('div', { style: 'width:80px' }, h('input', { value: String(z.menge).replace('.', ','), disabled: !frei, oninput: (e) => { z.menge = parseFloat(e.target.value.replace(',', '.')) || 0; rechne(); } })),
      h('div', { style: 'width:80px' }, h('input', { value: z.einheit || '', placeholder: 'Einheit', disabled: !frei, oninput: (e) => { z.einheit = e.target.value; } })),
      h('div', { style: 'width:130px' }, h('select', { 'aria-label': 'Geldart', disabled: !frei, onchange: (e) => { if (e.target.value) z.geldart = e.target.value; else delete z.geldart; } },
        [['', 'Geldart offen'], ['honorar', 'Honorar'], ['werbebudget', 'Werbebudget'], ['fremdkosten', 'Fremdkosten']].map(([w, t]) => h('option', { value: w, selected: (z.geldart || '') === w }, t)))),
      h('div', { style: 'width:110px' }, h('input', { value: eurOut(z.preis_cent), disabled: !frei, oninput: (e) => { z.preis_cent = eurIn(e.target.value); rechne(); } })),
      frei ? knopf('✕', () => { zeilen.splice(i, 1); zeichne(); }, 'sec') : ''), istAngebot ? positionsZusatz(z, frei) : ''))); rechne();
  };
  zeichne();
  const daten = () => ({ seiten: seitenKarte ? seitenKarte.werte() : undefined, betreff: betreff.value, einleitung: einl.value, schluss: schluss.value, leistungszeitraum: zeitraum.value, kaeufer_referenz: referenz.value, zahlungsziel_tage: frist.value === '' ? null : Number(frist.value), leistungen: istAngebot ? leist.value.split('\n').map(x => x.trim()).filter(Boolean) : [], positionen: zeilen.map(z => ({ text: z.text, menge: z.menge, einheit: z.einheit || '', preis_cent: z.preis_cent, beschreibung: z.beschreibung || '', monatlich: !!z.monatlich })) });
  const aktion = (text, pfad, body, ok, art = 'sec', bestaetigen) => knopf(text, async () => {
    if (bestaetigen && !(await bestaetige(bestaetigen))) return;
    try { const r = await api(pfad, { method: 'POST', body }); if (ok) ok(r); } catch (x) { fehler(m, x); } }, art);
  const speichern = knopf('Entwurf speichern', async () => { try {
    if (id) { await api('/api/admin/belege/' + id, { method: 'PUT', body: daten() }); if (termine && !termine.gebucht) await termine.speichern(id); melde(m, 'Gespeichert.', 'ok'); }
    else { const r = await api('/api/admin/kunden/' + kid + '/belege', { method: 'POST', body: { art, ...daten() } }); if (termine) await termine.speichern(r.id); location.hash = '#beleg/' + r.id; }
  } catch (x) { fehler(m, x); } }, 'btn');
  const neu = () => location.reload();
  const knoepfe = [];
  if (id) {
    const pdfUrl = '/api/admin/belege/' + id + '/pdf';
    // Beim Entwurf zuerst speichern, damit die Vorschau die aktuellen Eingaben (z. B. Zahlungsfrist) zeigt
    knoepfe.push(b.status === 'entwurf'
      ? h('button', { type: 'button', class: 'btn sec small', onclick: async () => {
        const w = window.open('', '_blank');
        try { await api('/api/admin/belege/' + id, { method: 'PUT', body: daten() }); if (termine && !termine.gebucht) await termine.speichern(id); if (w) w.location.href = pdfUrl; else location.href = pdfUrl; }
        catch (x) { if (w) w.close(); fehler(m, x); }
      } }, 'PDF ansehen')
      : h('a', { class: 'btn sec small', href: pdfUrl, target: '_blank', rel: 'noopener' }, 'PDF ansehen'));
    if (b.art === 'angebot') knoepfe.push(aktion('Angebot kopieren', '/api/admin/belege/' + id + '/kopie', {}, (r) => { location.hash = '#beleg/' + r.id; }, 'sec', 'Neuen Entwurf mit denselben Positionen und Texten anlegen?'));
    const ausstellen = knopf('Ausstellen', async () => {
      if (!(await bestaetige('Beleg jetzt ausstellen? Danach bekommt er eine feste Nummer und kann nicht mehr geändert werden.'))) return;
      const fertig = (r) => { melde(m, 'Ausgestellt als ' + r.nummer + '.' + (r.hinweis ? ' Achtung: ' + r.hinweis : ''), r.hinweis ? 'warn' : 'ok'); setTimeout(neu, r.hinweis ? 6000 : 700); };
      const pfad = '/api/admin/belege/' + id + '/ausstellen';
      try { fertig(await api(pfad, { method: 'POST', body: {} })); } catch (x) {
        // Gründer ohne Steuernummer: nur dieser eine Mangel, und nur nach ausdrücklicher Bestätigung
        if (/Steuernummer oder USt-IdNr/.test(x.message || '') && !/Firmenname|Name des Kunden|Anschrift|Umsatzsteuersatz|Bezeichnung|Menge/.test((x.message || '').replace(/Steuernummer oder USt-IdNr\. \(Einstellungen → Firmendaten\)/, ''))) {
          if (!(await bestaetige('Es ist noch keine Steuernummer oder USt-IdNr. hinterlegt.\n\nEine Rechnung ohne diese Angabe ist nach § 14 UStG formal unvollständig. Sie kann ausgestellt werden, muss aber nach Erhalt der Steuernummer berichtigt werden (neue Rechnung mit Hinweis auf die ursprüngliche). Mit dem Steuerberater abstimmen.\n\nTrotzdem ausstellen?'))) return;
          try { fertig(await api(pfad, { method: 'POST', body: { ohne_steuernummer: true } })); } catch (y) { fehler(m, y); }
        } else fehler(m, x);
      } }, 'btn');
    if (b.status === 'entwurf') knoepfe.push(speichern, ausstellen,
      knopf('Entwurf löschen', async () => { if ((await bestaetige('Entwurf löschen?'))) { try { await api('/api/admin/belege/' + id, { method: 'DELETE' }); location.hash = '#belege'; } catch (x) { fehler(m, x); } } }, 'bad'));
    if (['gestellt', 'versendet'].includes(b.status)) knoepfe.push(aktion(b.versendet_am ? 'Erneut per Mail senden' : 'Per Mail an Kunden senden', '/api/admin/belege/' + id + '/senden', {}, (r) => { melde(m, r.gesendet ? 'Per E-Mail gesendet.' : 'Nicht gesendet: ' + r.grund, r.gesendet ? 'ok' : 'err'); if (r.gesendet) setTimeout(neu, 800); }, 'btn'));
    if (b.art === 'rechnung' && ['gestellt', 'versendet'].includes(b.status)) {
      knoepfe.push(aktion('Als bezahlt markieren', '/api/admin/belege/' + id + '/bezahlt', {}, neu, 'sec', 'Zahlungseingang in voller Höhe bestätigen?'));
      if (new Date(b.faellig_am) < new Date()) for (const st of [1, 2, 3]) if (st > b.mahnstufe) knoepfe.push(aktion({ 1: 'Zahlungserinnerung senden', 2: '1. Mahnung senden', 3: '2. Mahnung senden' }[st], '/api/admin/belege/' + id + '/mahnung', { stufe: st, senden: true }, (r) => { melde(m, r.gesendet ? 'Gesendet.' : 'Nicht gesendet: ' + r.grund, r.gesendet ? 'ok' : 'err'); if (r.gesendet) setTimeout(neu, 800); }, 'sec', 'Schreiben jetzt per E-Mail an den Kunden senden?'));
    }
    if (b.art === 'rechnung' && !b.storno_von && ['gestellt', 'versendet', 'bezahlt'].includes(b.status)) knoepfe.push(aktion('Stornieren', '/api/admin/belege/' + id + '/stornieren', {}, (r) => { location.hash = '#beleg/' + r.id; }, 'bad', 'Rechnung stornieren? Es wird eine Stornorechnung mit eigener Nummer erzeugt.'));
    if (b.art === 'angebot' && ['gestellt', 'versendet', 'abgelehnt'].includes(b.status)) knoepfe.push(knopf(b.grund_code ? 'Grund ändern' : 'Grund festhalten', () => angebotGrundDialog(id, { code: b.grund_code, text: b.grund_text }), 'sec'));
    if (b.art === 'angebot' && ['gestellt', 'versendet'].includes(b.status)) knoepfe.push(knopf('Gültigkeit verlängern', () => angebotVerlaengernDialog(id), 'sec'));
    if (b.art === 'angebot' && b.status === 'versendet') knoepfe.push(knopf('Erinnerung senden' + (b.erinnerungen ? ' (' + b.erinnerungen + '× erinnert)' : ''), () => angebotErinnerungDialog(id), 'sec'));
    if (b.art === 'angebot' && ['gestellt', 'versendet'].includes(b.status)) knoepfe.push(aktion('Angenommen', '/api/admin/belege/' + id + '/angebot-status', { status: 'angenommen' }, neu), aktion('Abgelehnt', '/api/admin/belege/' + id + '/angebot-status', { status: 'abgelehnt' }, neu, 'sec'));
    if (b.art === 'angebot' && b.status === 'angenommen' && b.kunden_id) knoepfe.push(knopf('Start aus dem Angebot', () => angebotsstartDialog(id), 'sec'), knopf('Anzahlung / Teilrechnung', () => teilrechnungDialog(id), 'sec'));
    if (b.art === 'rechnung' && !b.storno_von && ['gestellt', 'versendet', 'bezahlt'].includes(b.status)) knoepfe.push(knopf('Zahlungen' + (b.bezahlt_cent && b.status !== 'bezahlt' ? ' (Teilzahlung)' : ''), () => zahlungenDialog(id), 'sec'));
    if (b.art === 'angebot' && ['gestellt', 'versendet', 'angenommen'].includes(b.status)) knoepfe.push(aktion('Rechnung daraus erstellen', '/api/admin/belege/' + id + '/rechnung', {}, (r) => { location.hash = '#beleg/' + r.id; }, 'sec'));
  } else knoepfe.push(speichern);
  const titel = (b.storno_von ? 'Stornorechnung' : art === 'rechnung' || b.art === 'rechnung' ? rechnungsartName(b) : 'Angebot') + (b.nummer ? ' ' + b.nummer : ' (Entwurf)');
  return h('div', { class: 'stack' }, kopf(titel, belegPill(b), h('a', { class: 'btn sec small', href: '#kunde/' + (b.kunden_id || kid) }, '← ' + k.firma)),
    k.referenzkunde && (b.art || art) === 'rechnung' ? h('div', { class: 'msg' }, 'Referenzkunde: die Website ist kostenlos, bitte nur Zusatzleistungen berechnen.') : '', mailFehlerHinweis(b), teilHinweis(b), m,
    h('div', { class: 'card' }, h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Betreff'), betreff), h('div', {}, h('label', {}, 'Leistungszeitraum'), zeitraum)),
      (b.art || art) === 'rechnung' ? h('div', { class: 'form2', style: 'margin-top:8px' }, h('div', {}, h('label', {}, 'Zahlungsfrist'), frist), h('div', {}, h('label', {}, 'Käuferreferenz / Leitweg-ID (für die E-Rechnung)'), referenz)) : '',
      h('label', {}, 'Einleitung (optional)'), einl, h('h3', { style: 'margin-top:16px' }, 'Positionen'), h('div', { class: 'small muted' }, 'Beschreibung · Menge · Einheit · Einzelpreis netto in €'), box,
      frei ? knopf('+ Position', () => { zeilen.push({ text: '', menge: 1, einheit: '', preis_cent: 0 }); zeichne(); }) : '', frei && katalog.length ? [' ', preisWahl] : '', sum,
      !frei ? h('div', { style: 'text-align:right;margin-top:8px' }, h('div', {}, 'Netto ' + fmtEuro(b.netto_cent)), b.kleinunternehmer ? h('div', { class: 'small muted' }, 'Kleinunternehmer – keine Umsatzsteuer') : h('div', {}, 'USt ' + Number(b.ust_satz) + ' % ' + fmtEuro(b.ust_cent)), h('div', {}, h('b', {}, 'Gesamt ' + fmtEuro(b.brutto_cent)))) : '',
      istAngebot ? [h('label', {}, 'Das bekommt der Kunde (steht im Angebot, nur beim einfachen Angebot)'), frei ? paketWahl : '', leist] : '',
      eInfo ? h('p', { class: 'small ' + (eInfo.fehlt.length ? 'muted' : ''), style: 'margin-top:10px' }, eInfo.fehlt.length ? 'Keine E-Rechnung (ZUGFeRD) im PDF, es fehlt: ' + eInfo.fehlt.join('; ') + '.' : ['E-Rechnung (ZUGFeRD) ist im PDF enthalten. ', h('a', { href: '/api/admin/belege/' + id + '/xml' }, 'Rechnungsdaten als XML herunterladen')]) : '',
      h('label', {}, 'Schlusstext (optional)'), schluss,
      termine ? termine.el : '',
      !frei ? h('p', { class: 'small muted', style: 'margin-top:10px' }, 'Datum ' + datum(b.datum) + ' · ' + (b.art === 'rechnung' ? 'zahlbar bis ' : 'gültig bis ') + datum(b.faellig_am) + (b.versendet_am ? ' · gesendet am ' + datum(b.versendet_am) : '') + (b.bezahlt_am ? ' · bezahlt am ' + datum(b.bezahlt_am) : '') + (b.mahnstufe ? ' · Mahnstufe ' + b.mahnstufe : '')) : ''),
    seitenKarte ? seitenKarte.el : '', h('div', { class: 'row' }, knoepfe));
}

export async function belegeKarte(kid, referenz) {
  const liste = await api('/api/admin/kunden/' + kid + '/belege');
  return h('div', { class: 'card' }, h('div', { class: 'row' }, h('h2', { class: 'grow', style: 'margin:0' }, 'Angebote & Rechnungen'),
    h('a', { class: 'btn sec small', href: '#neubeleg/' + kid + '/angebot' }, '+ Angebot'), referenz ? '' : h('a', { class: 'btn small', href: '#neubeleg/' + kid + '/rechnung' }, '+ Rechnung')),
    tabelle([['Nr.', z => h('a', { href: '#beleg/' + z.id }, z.nummer || 'Entwurf')], ['Art', belegArt], ['Betreff', z => z.betreff], ['Datum', z => datum(z.datum)], ['Betrag', z => fmtEuro(z.brutto_cent)], ['Status', belegPill]], liste, referenz ? 'Referenzkunde: keine Rechnungen, Angebote sind möglich.' : 'Noch keine Belege.'));
}

