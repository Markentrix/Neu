import { abnahmeKarte } from './abnahme.js';
import { h, leerZustand, api, melde, dialog, rueckgaengig, toast } from '../common.js';
import { V, hat, inhaber } from './kern.js';

/** Telefonnummer für wa.me: nur Ziffern, deutsche Nummern mit 0 am Anfang bekommen 49. */
export function whatsappNummer(nr) {
  const roh = String(nr || '').trim(); let z = roh.replace(/[^\d]/g, '');
  if (roh.startsWith('+')) return z;
  if (z.startsWith('00')) return z.slice(2);
  if (z.startsWith('0')) return '49' + z.slice(1);
  return z;
}
export const telLink = (nr) => 'tel:' + String(nr || '').replace(/[^+\d]/g, '');

const KANAL_NAME = { mail: 'dem Mailprogramm', whatsapp: 'WhatsApp', sms: 'SMS', telefon: 'dem Telefon' };

/** Rückfrage nach dem Öffnen einer externen App: Das Öffnen allein ist kein Nachweis. Erst die bewusste Bestätigung zählt. */
export function kontaktRueckfrage(jaText, nachher, neinText = 'Noch nicht') {
  const box = h('div', { class: 'msg info', role: 'status', hidden: true, 'data-kontakt-rueckfrage': '1' });
  const zeige = (kanal) => {
    const ja = h('button', { class: 'btn small', type: 'button', onclick: () => { ja.disabled = true; nachher(kanal); } }, jaText);
    box.replaceChildren(h('p', {}, 'Kontakt über ' + (KANAL_NAME[kanal] || 'Ihr Programm') + ' gestartet. Das Portal weiß nicht, ob Sie wirklich abgeschickt haben.'),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px' }, ja, h('button', { class: 'btn sec small', type: 'button', onclick: () => { box.hidden = true; box.replaceChildren(); } }, neinText)));
    box.hidden = false;
  };
  return { box, zeige };
}

/** Öffnet einen Entwurf im eigenen Mail-/SMS-/WhatsApp-Programm. Das Portal versendet nichts.
 *  `nachher(kanal)` läuft erst, wenn der Nutzer anschließend ausdrücklich bestätigt, dass er abgeschickt hat. */
export function kanalKnoepfe(kontakt, betreff, text, nachher, jaText = 'Ja, abgeschickt') {
  const mail = String(kontakt || '').includes('@');
  const t = () => text.value;
  const r = kontaktRueckfrage(jaText, nachher);
  const knopf = (beschriftung, href, kanal, art = 'btn') => h('a', { class: art, href: '#', onclick: (e) => { e.preventDefault(); const url = href(); window.open(url, '_blank', 'noopener'); r.zeige(kanal); } }, beschriftung);
  if (mail) return [knopf('✉ Im Mailprogramm öffnen', () => 'mailto:' + encodeURIComponent(String(kontakt).trim()) + '?subject=' + encodeURIComponent(betreff) + '&body=' + encodeURIComponent(t()), 'mail'), r.box];
  return [knopf('WhatsApp öffnen', () => 'https://wa.me/' + whatsappNummer(kontakt) + '?text=' + encodeURIComponent(t()), 'whatsapp'),
    knopf('SMS öffnen', () => 'sms:' + String(kontakt).replace(/[^+\d]/g, '') + '?body=' + encodeURIComponent(t()), 'sms', 'btn sec'), r.box];
}

/** Dialog „Antworten“: Vorlage wählen, Text anpassen, im eigenen Programm absenden. */
export async function antwortDialog(aid, danach) {
  let d;
  try { d = await api('/api/kunde/anfragen/' + aid + '/entwuerfe'); } catch (x) { toast(x.message); return; }
  const rueck = h('button', { class: 'btn sec small', type: 'button', hidden: true }, '↩ Rückgängig');
  const a = d.anfrage, m = h('div'), text = h('textarea', { rows: 7, maxlength: 1500, 'aria-label': 'Antworttext' });
  text.value = d.vorlagen[0].text;
  const waehler = h('select', { 'aria-label': 'Vorlage', onchange: () => { text.value = d.vorlagen.find(v => v.code === waehler.value).text; } }, d.vorlagen.map(v => h('option', { value: v.code }, v.name + (v.eigene ? ' (eigene)' : ''))));
  const markieren = async (kanal) => { try { await api('/api/kunde/anfragen/' + aid + '/beantwortet', { method: 'POST', body: { kanal } }); dlg.zu(); if (danach) danach(); } catch (x) { melde(m, x.message); } };
  const anruf = kontaktRueckfrage('Ja, Rückruf erledigt', markieren);
  const dlg = dialog('Antworten: ' + (a.name || 'Anfrage'), h('div', {},
    h('p', { class: 'small muted' }, '„' + (a.nachricht || '') + '“'),
    h('p', { class: 'small' }, 'Kontakt: ', h('b', {}, a.kontakt || 'keine Angabe')),
    h('label', {}, 'Vorlage'), waehler, h('label', {}, 'Text (können Sie anpassen)'), text,
    h('p', {}, h('button', { class: 'btn sec small', type: 'button', onclick: async (e) => {
      const b = /** @type {HTMLButtonElement} */ (e.target); b.disabled = true; b.textContent = 'Der Vorschlag wird geschrieben …';
      try { const r = await api('/api/kunde/anfragen/' + aid + '/ki-vorschlag', { method: 'POST' }); text.value = r.text; melde(m, 'Das ist ein Entwurf der KI. Bitte lesen und anpassen, bevor Sie ihn abschicken.', 'info'); } catch (x) { melde(m, x.message); }
      b.disabled = false; b.textContent = '✨ Antwort vorschlagen lassen'; } }, '✨ Antwort vorschlagen lassen')),
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;margin-bottom:6px', role: 'group', 'aria-label': 'Text umschreiben lassen' }, [['kuerzer', 'Kürzer'], ['freundlicher', 'Freundlicher'], ['foermlicher', 'Förmlicher'], ['rueckfrage', 'Mit Rückfrage statt Zusage']].map(([code, name]) =>
      h('button', { class: 'btn sec small', type: 'button', onclick: async (e) => {
        const b = /** @type {HTMLButtonElement} */ (e.target); if (!text.value.trim()) { melde(m, 'Bitte zuerst einen Text wählen oder vorschlagen lassen.', 'info'); return; }
        const davor = text.value; b.disabled = true;
        try { const r = await api('/api/kunde/anfragen/' + aid + '/ki-vorschlag', { method: 'POST', body: { anweisung: code, text: text.value } }); text.value = r.text; rueck.hidden = false; rueck.onclick = () => { text.value = davor; rueck.hidden = true; }; melde(m, 'Das ist ein Entwurf der KI. Bitte lesen und anpassen, bevor Sie ihn abschicken.', 'info'); } catch (x) { melde(m, x.message); }
        b.disabled = false; } }, name)), rueck), m,
    h('p', { class: 'small muted' }, 'Das Portal verschickt nichts. Die Schaltflächen öffnen Ihr eigenes Mail-, WhatsApp- oder SMS-Programm mit dem Text. Die Anfrage gilt erst als beantwortet, wenn Sie danach bestätigen, dass Sie abgeschickt haben.'),
    h('div', { class: 'heuteknoepfe' },
      a.kontakt ? kanalKnoepfe(a.kontakt, 'Ihre Anfrage', text, markieren, 'Ja, Antwort gesendet') : '',
      a.kontakt && !String(a.kontakt).includes('@') ? h('a', { class: 'btn sec', href: telLink(a.kontakt), onclick: () => { anruf.zeige('telefon'); } }, '📞 Anrufen') : '',
      anruf.box,
      h('button', { class: 'btn sec', onclick: async () => { try { await navigator.clipboard.writeText(text.value); melde(m, 'Text kopiert.', 'ok'); } catch { text.select(); } } }, 'Text kopieren'),
      h('button', { class: 'btn sec', onclick: () => markieren('sonst') }, 'Habe auf anderem Weg geantwortet'))), true);
}

const wartet = (hh) => hh === null || hh === undefined ? '' : (hh < 1 ? 'gerade eben' : hh < 24 ? 'seit ' + Math.floor(hh) + ' Std.' : 'seit ' + Math.floor(hh / 24) + ' Tg.');

/** Kundenstimme: Wer 9 oder 10 Punkte gegeben und kommentiert hat, kann den Kommentar zur Veröffentlichung freigeben; Widerruf jederzeit. Nur Inhaber, nur wenn eingeschaltet. */
async function stimmeKarte() {
  let d; try { d = await api('/api/kunde/kundenstimmen', { leise: true }); } catch { return ''; }
  if (!d.aktiv && !d.stimmen.length) return '';
  const karte = h('div', { class: 'card' }, h('h2', {}, 'Ihre Kundenstimme')), m = h('div', { 'aria-live': 'polite' });
  const neu = () => { location.hash = '#heute?' + Date.now(); };
  d.stimmen.filter(s => s.status !== 'widerrufen').forEach(s => karte.append(h('p', { class: 'small' }, '„' + s.text + '“ ', h('span', { class: 'muted' }, ({ zugestimmt: '(wird von uns geprüft)', veroeffentlicht: '(veröffentlicht)', abgelehnt: '(wird nicht gezeigt)' }[s.status] || '') + ' '),
    h('button', { class: 'btn sec small', type: 'button', onclick: async (e) => { if (!confirm('Freigabe widerrufen? Der Text wird sofort gelöscht.')) return; e.target.disabled = true; try { await api('/api/kunde/kundenstimmen/' + s.id, { method: 'DELETE' }); toast('Widerrufen. Der Text ist gelöscht.', 'ok'); neu(); } catch (x) { melde(m, x.message); e.target.disabled = false; } } }, 'Widerrufen'))));
  if (d.angebot) {
    const text = h('textarea', { rows: 3, maxlength: 600, 'aria-label': 'Ihr Text', value: d.angebot.kommentar }), haken = h('input', { type: 'checkbox', style: 'width:auto' });
    const anzeige = h('select', { 'aria-label': 'Angabe zu Ihrer Person' }, h('option', { value: 'firma' }, 'Nur Firma'), h('option', { value: 'name_firma' }, 'Name und Firma'), h('option', { value: 'anonym' }, 'Anonym'));
    karte.append(h('p', {}, 'Danke für Ihre gute Bewertung! Dürfen wir Ihren Kommentar als Kundenstimme zeigen? Sie können ihn vorher ändern.'), text, h('label', { class: 'small' }, 'Angabe zu Ihrer Person', anzeige),
      h('label', { class: 'row small', style: 'align-items:flex-start' }, haken, d.einwilligung_text), m,
      h('p', {}, h('button', { class: 'btn', type: 'button', onclick: async (e) => { e.target.disabled = true; try { await api('/api/kunde/umfrage/' + d.angebot.id + '/kundenstimme', { method: 'POST', body: { text: text.value, anzeige: anzeige.value, einwilligung: haken.checked } }); toast('Danke! Wir prüfen und melden uns nicht weiter bei Ihnen.', 'ok'); neu(); } catch (x) { melde(m, x.message); e.target.disabled = false; } } }, 'Freigeben')));
  }
  return karte.children.length > 1 ? karte : '';
}

/** Kurze Zufriedenheitsumfrage (0 bis 10) direkt im Portal, ohne Mail. Erscheint, wenn eine Umfrage bereitliegt. */
async function umfrageKarte() {
  const o = await api('/api/kunde/umfrage').catch(() => ({ offen: null }));
  if (!o.offen) return '';
  const karte = h('div', { class: 'card' }), m = h('div'), kommentar = h('textarea', { rows: 2, maxlength: 1500, placeholder: 'Was läuft gut, was sollten wir besser machen? (freiwillig)', 'aria-label': 'Kommentar' });
  const senden = async (p) => { try { const r = await api('/api/kunde/umfrage/' + o.offen.id, { method: 'POST', body: { punkte: p, kommentar: kommentar.value } });
    karte.replaceChildren(h('h2', {}, 'Danke für Ihre Rückmeldung!'), r.bewertungslink ? h('p', {}, 'Das freut uns sehr. Wenn Sie mögen, hilft uns eine kurze öffentliche Bewertung: ', h('a', { href: r.bewertungslink, target: '_blank', rel: 'noopener' }, 'Bewertung schreiben')) : h('p', { class: 'muted' }, p <= 6 ? 'Wir melden uns persönlich bei Ihnen, um es besser zu machen.' : 'Wir arbeiten weiter daran, noch besser zu werden.')); } catch (x) { melde(m, x.message); } };
  karte.append(h('h2', {}, o.offen.art === 'projekt' ? 'Wie zufrieden sind Sie mit Ihrem Projekt?' : 'Wie zufrieden sind Sie mit Markentrix?'), h('p', { class: 'small muted' }, 'Ein Klick genügt: 0 = gar nicht, 10 = sehr. Das dauert zehn Sekunden.'), m,
    h('div', { style: 'display:flex;flex-wrap:wrap;gap:6px;margin:8px 0' }, Array.from({ length: 11 }, (_, i) => h('button', { class: 'btn sec small', style: 'min-width:40px', 'aria-label': i + ' von 10', onclick: () => senden(i) }, String(i)))), kommentar);
  return karte;
}


const eur = (x) => Number(x).toLocaleString('de-DE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 });
/** „Das hat Markentrix dir gebracht“: nachvollziehbare Monatszahlen, nur was es wirklich gab. */
async function wertKarte() {
  let w; try { w = await api('/api/kunde/wertbilanz', { leise: true }); } catch { return ''; }
  const a = w.dieser, v = w.letzter;
  const kacheln = [
    [a.anfragen, 'Anfragen eingegangen', v.anfragen],
    [a.automatisch_beantwortet, 'Antworten automatisch verschickt', v.automatisch_beantwortet],
    [a.termine_gebucht, 'Termine gebucht', v.termine_gebucht],
    [a.erschienen, 'Kunden sind erschienen', v.erschienen],
    [a.erinnerungen, 'Terminerinnerungen verschickt', v.erinnerungen],
    [a.warteliste_benachrichtigt, 'Wartende über freie Termine informiert', v.warteliste_benachrichtigt],
    [a.spam_abgefangen, 'Spam-Anfragen abgefangen', v.spam_abgefangen],
    [a.bewertungsanfragen, 'Bewertungsanfragen verschickt', v.bewertungsanfragen],
  ].filter(k => k[0] > 0);
  const geld = [a.umsatz_erschienen > 0 ? [eur(a.umsatz_erschienen), 'Umsatz aus Terminen, die stattfanden'] : null, a.anzahlungen_summe > 0 ? [eur(a.anzahlungen_summe), 'Anzahlungen erhalten (' + a.anzahlungen_anzahl + ')'] : null].filter(Boolean);
  if (!kacheln.length && !geld.length) return '';
  const kachel = ([zahl, text, vor = 0]) => h('div', { class: 'kachel', style: 'min-width:140px;flex:1' }, h('div', { style: 'font-size:26px;font-weight:700' }, String(zahl)), h('div', { class: 'small' }, text), vor ? h('div', { class: 'small muted' }, 'Vormonat: ' + vor) : '');
  return h('div', { class: 'card' }, h('h2', {}, 'Das hat Markentrix im ' + w.monat_name + ' für Sie getan'),
    h('div', { style: 'display:flex;flex-wrap:wrap;gap:12px' }, geld.map(g => kachel([g[0], g[1]])), kacheln.map(kachel)),
    a.stunden_gespart >= 0.5 ? h('p', { class: 'small muted', style: 'margin-top:10px' }, 'Grobe Schätzung: etwa ' + String(a.stunden_gespart).replace('.', ',') + ' Stunden Arbeit abgenommen (' + w.minuten_je_vorgang + ' Minuten je Vorgang, ' + a.vorgaenge + ' Vorgänge). Mehr dazu unter ', h('a', { href: '#auswertung' }, 'Auswertung'), '.') : '');
}

/** „Deine erste Woche“: Fortschrittsbalken mit den ersten Schritten. Verschwindet, wenn alles erledigt ist oder wenn man sie ausblendet. */
async function ersteWocheKarte() {
  let e; try { e = await api('/api/kunde/erste-woche', { leise: true }); } catch { return ''; }
  if (!e.aktiv) return '';
  const app = typeof matchMedia !== 'undefined' && (matchMedia('(display-mode: standalone)').matches || /** @type {any} */ (navigator).standalone === true);
  const st = e.schritte.map(s => s.code === 'app' ? { ...s, fertig: app } : s);
  const fertig = st.filter(s => s.fertig).length, pct = Math.round(100 * fertig / st.length);
  if (fertig === st.length) return '';
  const zeile = (s) => h('li', {}, h('span', { class: 'punkt ' + (s.fertig ? 'ok' : ''), 'aria-hidden': 'true' }),
    h('div', { class: 'pt' }, h('b', {}, (s.fertig ? '✓ ' : '') + s.titel)), s.fertig ? h('span', { class: 'pill ok' }, 'erledigt') : h('a', { class: 'btn sec small', href: s.link }, s.knopf));
  const geordnet = [...st.filter(x => !x.fertig), ...st.filter(x => x.fertig)], liste = h('ul', { class: 'prio' }, geordnet.slice(0, 3).map(zeile));
  const mehr = geordnet.length > 3 ? h('p', { class: 'small' }, h('a', { href: '#', onclick: (ev) => { ev.preventDefault(); liste.replaceChildren(...geordnet.map(zeile)); ev.target.remove(); } }, 'Alle ' + geordnet.length + ' Schritte zeigen')) : '';
  const karte = h('div', { class: 'card' }, h('h2', {}, 'Ihre erste Woche'),
    h('p', { class: 'small muted' }, fertig + ' von ' + st.length + ' Schritten erledigt. Jeder dauert nur ein bis zwei Minuten.'),
    h('div', { class: 'fortschritt', role: 'progressbar', 'aria-valuenow': String(pct), 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-label': 'Fortschritt in der ersten Woche' }, h('div', { style: 'width:' + pct + '%' })),
    liste,
    mehr,
    h('p', { class: 'small' }, h('a', { href: '#', onclick: async (ev) => { ev.preventDefault(); try { await api('/api/me/ansicht', { method: 'PUT', body: { erste_woche_zu: true } }); karte.remove(); } catch { /* bleibt sichtbar */ } } }, 'Nicht mehr anzeigen')));
  const n = geordnet[0];
  /** @type {any} */ (karte).offen = { titel: n.titel, knopf: n.knopf, link: n.link };
  return karte;
}

V.heute = async () => {
  const d = await api('/api/kunde/heute');
  const meld = h('div'), karteAnfragen = h('div', { class: 'card' }), karteTermine = h('div', { class: 'card' });
  const erledigt = (zeile, text, zurueck) => { zeile.remove(); melde(meld, text, 'ok'); setTimeout(() => meld.replaceChildren(), 3000); if (zurueck) rueckgaengig(text, async () => { await zurueck(); location.reload(); }); };
  const anfrageZeile = (a) => {
    const z = h('div', { class: 'heutezeile' });
    z.append(h('div', { class: 'heutekopf' }, h('div', { class: 'grow' }, h('b', {}, a.name || 'Unbekannt'), a.quelle === 'telefon' ? h('span', { class: 'pill warn', style: 'margin-left:6px' }, 'Rückruf') : '', h('div', { class: 'small muted' }, (a.kontakt || '') + ' · ' + wartet(a.wartet_h))),
      a.kontakt && !String(a.kontakt).includes('@') ? h('a', { class: 'btn small', href: telLink(a.kontakt) }, '📞 Anrufen') : ''),
      a.nachricht ? h('p', { class: 'small' }, a.nachricht) : '',
      h('div', { class: 'heuteknoepfe' },
        h('button', { class: 'btn small', 'data-wisch': 'links', 'data-wisch-text': '↩ Antworten', onclick: () => antwortDialog(a.id, () => erledigt(z, 'Als beantwortet markiert.')) }, 'Antworten'),
        h('button', { class: 'btn sec small', 'data-wisch': 'rechts', 'data-sofort': '1', 'data-wisch-text': '✓ Erledigt', onclick: async () => { try { await api('/api/kunde/anfragen/' + a.id, { method: 'PATCH', body: { status: 'erledigt' } }); erledigt(z, 'Als erledigt markiert.', () => api('/api/kunde/anfragen/' + a.id, { method: 'PATCH', body: { status: a.status } })); } catch (x) { melde(meld, x.message); } } }, 'Erledigt'),
        h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('Als Spam markieren?')) return; try { await api('/api/kunde/anfragen/' + a.id, { method: 'PATCH', body: { status: 'spam' } }); erledigt(z, 'Als Spam markiert.', () => api('/api/kunde/anfragen/' + a.id, { method: 'PATCH', body: { status: a.status } })); } catch (x) { melde(meld, x.message); } } }, 'Spam')));
    return z;
  };
  const terminZeile = (t, heute) => {
    const z = h('div', { class: 'heutezeile' }), setze = async (status, text) => { try { const vorher = t.status; await api('/api/kunde/termine/' + t.id, { method: 'PATCH', body: { status } }); erledigt(z, text, () => api('/api/kunde/termine/' + t.id, { method: 'PATCH', body: { status: vorher } })); } catch (x) { melde(meld, x.message); } };
    z.append(h('div', { class: 'heutekopf' }, h('div', { class: 'grow' }, h('b', {}, new Date(t.beginn).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr · ' + t.titel), h('div', { class: 'small muted' }, (t.kontakt_name || '') + (t.status === 'bestaetigt' ? ' · bestätigt' : ''))),
      t.kontakt_info && !String(t.kontakt_info).includes('@') ? h('a', { class: 'btn small', href: telLink(t.kontakt_info) }, '📞 Anrufen') : ''),
      h('div', { class: 'heuteknoepfe' },
        t.status !== 'bestaetigt' ? h('button', { class: 'btn small', 'data-wisch': 'rechts', 'data-wisch-text': '✓ Bestätigen', onclick: () => setze('bestaetigt', 'Termin bestätigt.') }, 'Bestätigen') : '',
        heute ? h('button', { class: 'btn sec small', ...(t.status === 'bestaetigt' ? { 'data-wisch': 'rechts', 'data-wisch-text': '✓ Erledigt' } : {}), onclick: () => setze('erledigt', 'Termin erledigt.') }, 'Erledigt') : '',
        heute ? h('button', { class: 'btn sec small', onclick: () => setze('nicht_erschienen', 'Als nicht erschienen markiert.') }, 'Nicht erschienen') : '',
        h('button', { class: 'btn sec small', onclick: () => { if (confirm('Termin absagen?')) setze('abgesagt', 'Termin abgesagt.'); } }, 'Absagen')));
    return z;
  };
  const offenA = d.anfragen.length;
  karteAnfragen.append(h('h2', {}, 'Anfragen und Rückrufe', offenA ? h('span', { class: 'badge', style: 'margin-left:8px' }, offenA) : ''),
    ...(d.modul ? (offenA ? d.anfragen.map(anfrageZeile) : [leerZustand('Alles beantwortet. Neue Anfragen erscheinen hier.')]) : [h('p', { class: 'muted' }, 'Das Modul „Anfragen & Termine“ ist für Ihr Konto nicht freigeschaltet.')]));
  karteTermine.append(h('h2', {}, 'Termine heute'), ...(d.termine_heute.length ? d.termine_heute.map(t => terminZeile(t, true)) : [h('p', { class: 'muted' }, 'Heute stehen keine Termine an.')]),
    ...(d.termine_morgen.length ? [h('h3', {}, 'Morgen'), ...d.termine_morgen.map(t => terminZeile(t, false))] : []));
  const entscheidungen = d.freigaben || d.nachrichten ? h('div', { class: 'card' }, h('h2', {}, 'Wartet auf Sie'),
    d.freigaben ? h('p', {}, h('a', { class: 'btn', href: '#freigaben' }, d.freigaben + (d.freigaben === 1 ? ' Freigabe' : ' Freigaben') + ' prüfen')) : '',
    d.nachrichten ? h('p', {}, h('a', { class: 'btn sec', href: '#nachrichten' }, d.nachrichten + (d.nachrichten === 1 ? ' Nachricht' : ' Nachrichten') + ' vom Team lesen')) : '') : '';
  const bew = d.bewertung_vorschlaege ? h('div', { class: 'card' }, h('h2', {}, 'Bewertungen'), h('p', {}, d.bewertung_vorschlaege + (d.bewertung_vorschlaege === 1 ? ' Kunde war' : ' Kunden waren') + ' kürzlich bei Ihnen. Sie können höflich um eine Bewertung bitten.'), h('a', { class: 'btn sec', href: '#bewertungen' }, 'Bitten vorbereiten')) : '';
  const kopf = h('div', { class: 'card' }, h('h2', {}, 'Heute'), h('p', {}, offenA ? h('span', {}, h('b', {}, offenA), (offenA === 1 ? ' Anfrage wartet' : ' Anfragen warten') + ' auf eine Antwort. ') : 'Keine offenen Anfragen. ',
    d.termine_heute.length ? h('span', {}, h('b', {}, d.termine_heute.length), d.termine_heute.length === 1 ? ' Termin heute.' : ' Termine heute.') : 'Heute keine Termine.'),
    d.rueckrufe.length ? h('p', { class: 'small' }, '📞 ' + d.rueckrufe.length + (d.rueckrufe.length === 1 ? ' Rückruf' : ' Rückrufe') + ' vom Telefon-Assistenten warten auf Sie.') : '');
  // Ein einziger nächster Schritt: das Wichtigste zuerst, alles andere steht darunter.
  const aeltesteRueck = d.rueckrufe[0], aeltesteAnfrage = d.anfragen[0];
  const offenTermin = d.termine_heute.find(t => t.status !== 'bestaetigt');
  const schritt = d.modul && (aeltesteRueck || aeltesteAnfrage) ? { titel: aeltesteRueck ? 'Rufen Sie ' + (aeltesteRueck.name || 'den Kunden') + ' zurück' : 'Beantworten Sie die Anfrage von ' + (aeltesteAnfrage.name || 'einem Interessenten'),
      text: (aeltesteRueck || aeltesteAnfrage).kontakt ? 'Kontakt: ' + (aeltesteRueck || aeltesteAnfrage).kontakt + ' · wartet ' + wartet((aeltesteRueck || aeltesteAnfrage).wartet_h).replace('seit ', '') : 'Die Anfrage wartet auf eine Antwort.', knopf: 'Jetzt antworten', tun: () => antwortDialog((aeltesteRueck || aeltesteAnfrage).id, () => location.reload()) }
    : offenTermin ? { titel: 'Bestätigen Sie den Termin um ' + new Date(offenTermin.beginn).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr', text: offenTermin.titel, knopf: 'Zu den Terminen', link: '#termine' }
    : d.freigaben ? { titel: d.freigaben === 1 ? 'Eine Freigabe wartet auf Sie' : d.freigaben + ' Freigaben warten auf Sie', text: 'Schauen Sie kurz drüber, dann geht es für Sie weiter.', knopf: 'Freigaben prüfen', link: '#freigaben' }
    : d.nachrichten ? { titel: 'Das Markentrix-Team hat Ihnen geschrieben', text: d.nachrichten + (d.nachrichten === 1 ? ' Nachricht wartet.' : ' Nachrichten warten.'), knopf: 'Nachrichten lesen', link: '#nachrichten' }
    : d.bewertung_vorschlaege ? { titel: 'Bitte um eine Bewertung', text: d.bewertung_vorschlaege + ' Kunden waren kürzlich bei Ihnen. Eine freundliche Bitte bringt oft eine Bewertung.', knopf: 'Bitten vorbereiten', link: '#bewertungen' } : null;
  const einrichten = await einrichtenKarte(), ersteWoche = await ersteWocheKarte(), abnahme = await abnahmeKarte();
  const abnahmeOffen = abnahme && abnahme.querySelector && abnahme.querySelector('h2') && /Bitte Abnahme bestätigen/.test(abnahme.textContent || '');
  // Pflicht vor Empfehlung: erst die Tagesaufgaben, dann offene Freigabe/Abnahme-Hindernisse, dann die Einrichtung. „Alles erledigt“ nur, wenn wirklich nichts mehr offen ist.
  const offen = schritt ? null : abnahmeOffen ? { titel: 'Eine Abnahme wartet auf Ihre Bestätigung', text: 'Bitte prüfen Sie das Ergebnis und bestätigen Sie es, oder melden Sie, was noch nicht passt.', knopf: 'Zur Abnahme', tun: () => abnahme.scrollIntoView({ behavior: 'smooth', block: 'start' }) }
    : einrichten && einrichten.offen ? einrichten.offen : null;
  const keinTag = !schritt && !offen;
  const hero = h('div', { class: 'card hero' }, h('span', { class: 'pill' }, 'Ihr nächster Schritt'),
    schritt || offen ? [h('h2', {}, (schritt || offen).titel), h('p', { class: 'muted' }, (schritt || offen).text), (schritt || offen).link ? h('a', { class: 'btn', href: (schritt || offen).link }, (schritt || offen).knopf) : h('button', { class: 'btn', onclick: (schritt || offen).tun }, (schritt || offen).knopf)]
      : keinTag ? [h('h2', {}, ersteWoche && ersteWoche.offen ? 'Heute nichts zu tun' : 'Alles erledigt'),
        h('p', { class: 'muted' }, ersteWoche && ersteWoche.offen ? 'Die Einrichtung ist noch nicht ganz abgeschlossen: ' + ersteWoche.offen.titel + '. Neue Anfragen und Termine erscheinen hier, sobald etwas passiert.' : 'Die Einrichtung ist abgeschlossen, und es wartet nichts auf Sie. Neue Anfragen und Termine erscheinen hier, sobald etwas passiert.'),
        ersteWoche && ersteWoche.offen ? h('a', { class: 'btn sec', href: ersteWoche.offen.link }, ersteWoche.offen.knopf) : h('a', { class: 'btn sec', href: '#auswertung' }, 'Meinen Verlauf ansehen')] : '');
  const weitere = [await umfrageKarte(), await stimmeKarte(), bew, await wertKarte()].filter(Boolean);
  const mehr = weitere.length ? h('details', { class: 'heutemehr' }, h('summary', {}, 'Weitere Infos und Rückmeldung'), h('div', { class: 'stack' }, weitere)) : '';
  return h('div', { class: 'stack' }, hero, einrichten, ersteWoche, meld, abnahme, entscheidungen, karteAnfragen, karteTermine, kopf, mehr);
};

/** Hinweis auf den Einrichtungs-Assistenten, solange die Website noch nicht startklar ist. */
async function einrichtenKarte() {
  if (!inhaber() || !hat('website')) return '';
  let s; try { s = (await api('/api/kunde/website-dienste')).start; } catch { return ''; }
  if (!s || s.fertig) return '';
  const karte = h('div', { class: 'card' }, h('h2', {}, 'Ihre Website einrichten (' + s.erledigt + ' von ' + s.gesamt + ')'),
    h('p', { class: 'small muted' }, 'Wir führen Sie Schritt für Schritt durch: Anfragen-Adresse, Logo, Signatur und Testmail. Das dauert wenige Minuten.'),
    h('a', { class: 'btn', href: '#einrichten' }, s.erledigt ? 'Weiter einrichten' : 'Jetzt einrichten'));
  /** @type {any} */ (karte).offen = { titel: s.erledigt ? 'Richten Sie Ihre Website zu Ende ein' : 'Richten Sie Ihre Website ein', text: s.erledigt + ' von ' + s.gesamt + ' Schritten sind erledigt. Jeder weitere dauert nur wenige Minuten.', knopf: s.erledigt ? 'Weiter einrichten' : 'Jetzt einrichten', link: '#einrichten' };
  return karte;
}
