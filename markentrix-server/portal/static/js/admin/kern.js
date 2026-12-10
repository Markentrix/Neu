import { symbol } from '../symbole.js';
import { einfachesMenue } from '../menue.js';
import { h, leerZustand, themeKnopf, navGruppen, api, euro, melde, abmelden, rechtFuss, glocke, sucheKnopf, neuKnopf, mobilLeiste, abschnitte } from '../common.js';
export { abschnitte };
import { hilfeSuche } from '../hilfe.js';


export const NAV = [['uebersicht', 'Übersicht'], ['meintag', 'Mein Tag'], ['kalender', 'Kalender'], ['postfach', 'Nachrichten'], ['freigaben', 'Freigaben'], ['mailfreigabe', 'Mail-Freigabe'], ['aufgaben', 'Aufgaben'], ['kennzahlen', 'Kennzahlen'], ['geldimblick', 'Geld im Blick'], ['kunden', 'Kunden'], ['onboarding', 'Onboarding'], ['vertraege', 'Verträge'], ['zufriedenheit', 'Zufriedenheit'], ['sla', 'Reaktionszeiten'], ['neu', 'Neuer Kunde'], ['vertrieb', 'Vertriebler'], ['leads', 'Leads'], ['pipeline', 'Pipeline'], ['auswertung', 'Vertriebs-Auswertung'], ['websites', 'Websites & Demos'], ['belege', 'Angebote & Rechnungen'], ['preise', 'Preise & Konditionen'], ['compliance', 'Datenschutz & Qualität'], ['funnel', 'Lead-Funnel'], ['dsgvo', 'Datenschutz-Anfragen'], ['datenpannen', 'Datenpannen'], ['aufbewahrung', 'Aufbewahrung und Verfahrensdoku'], ['verzeichnis', 'Verarbeitungsverzeichnis'], ['berechtigungen', 'Wer darf was'], ['katalog', 'Pakete (Katalog)'], ['einstellungen', 'Einstellungen'], ['protokoll', 'Protokoll']];
/** Menügruppen im Admin; leere Gruppen (fehlende Rechte) verschwinden. */
/** @type {[string, string[], boolean][]} */
const NAV_GRUPPEN = [
  ['Täglich', ['uebersicht', 'meintag', 'kalender', 'postfach', 'freigaben', 'mailfreigabe', 'aufgaben'], true],
  ['Kunden', ['kunden', 'onboarding', 'vertraege', 'zufriedenheit', 'sla', 'neu', 'websites'], true],
  ['Vertrieb', ['vertrieb', 'leads', 'pipeline', 'auswertung', 'funnel'], true],
  ['Geld', ['kennzahlen', 'geldimblick', 'belege', 'preise', 'katalog'], false],
  ['Recht', ['datenschutz', 'berechtigungen'], false],
  ['System', ['protokoll', 'einstellungen'], false],
];
export let paketListe = [], ich = null;
/** Gesamtstand der Betriebs-Ampel (ok / warn / bad / unbekannt) und kurzer Text, für den Punkt neben der Glocke. */
export const systemAmpel = { gesamt: '', text: '' };
const FAV = 'mk-admin-favoriten';
const favoriten = () => { try { const l = JSON.parse(localStorage.getItem(FAV) || '[]'); return Array.isArray(l) ? l.filter(x => typeof x === 'string') : []; } catch { return []; } };
const favSetzen = (l) => { try { localStorage.setItem(FAV, JSON.stringify(l)); } catch { /* ohne Speicher gelten Favoriten nur bis zum Neuladen */ } };
const ampelText = { ok: 'Alles in Ordnung', warn: 'Hinweis im Betrieb', bad: 'Störung im Betrieb', unbekannt: 'Betriebsstand unbekannt' };
function ampelPunkt() {
  if (!systemAmpel.gesamt) return '';
  const t = systemAmpel.text || ampelText[systemAmpel.gesamt] || '';
  return h('a', { class: 'ampelpunkt ' + systemAmpel.gesamt, href: '#uebersicht', title: t, 'aria-label': 'Betriebs-Ampel: ' + t }, h('span', { 'aria-hidden': 'true' }));
}
export const zaehlerAdmin = {};

export const NAV_RECHT = { kalender: 'leads', postfach: 'nachrichten', freigaben: 'kunden', mailfreigabe: 'kunden', kennzahlen: 'finanzen', sla: 'nachrichten', geldimblick: 'finanzen', kunden: 'kunden', onboarding: 'kunden', vertraege: 'kunden', zufriedenheit: 'kunden', pipeline: 'leads', neu: 'kunden', vertrieb: 'leads', leads: 'leads', auswertung: 'leads', websites: 'kunden', belege: 'finanzen', preise: 'finanzen', compliance: 'einstellungen', datenschutz: 'einstellungen', datenpannen: 'einstellungen', aufbewahrung: 'finanzen', berechtigungen: 'einstellungen', verzeichnis: 'einstellungen', funnel: 'leads', dsgvo: 'einstellungen', katalog: 'finanzen', einstellungen: 'einstellungen', protokoll: 'einstellungen' };
export const erlaubt = (seite) => !ich || !ich.admin_rechte || !NAV_RECHT[seite] || ich.admin_rechte.includes(NAV_RECHT[seite]);

/** Aktionen für die Befehlspalette, nur für Bereiche, für die das Konto Rechte hat. */
function befehle() {
  const ziele = [['Neuer Kunde', 'neu', true], ['Neue Rechnung oder neues Angebot', 'belege', true], ['Lead anlegen oder importieren', 'leads', true], ['Aufgabe anlegen', 'aufgaben', true], ['Vertriebler einladen', 'vertrieb', true],
    ['Zur Übersicht', 'uebersicht', false], ['Mein Tag', 'meintag', false], ['Zahlungserinnerungen prüfen', 'belege?erinnerung=1', false], ['Provisionen: Monatsabschluss', 'monatsabschluss', false], ['Vertriebsteam: Wer braucht Hilfe?', 'vertrieb', false], ['Nachrichten', 'postfach', false], ['Kennzahlen', 'kennzahlen', false], ['Einstellungen', 'einstellungen', false], ['Protokoll', 'protokoll', false]];
  return [...ziele.filter(([, s]) => erlaubt(String(s).split('?')[0])).map(([titel, s, neu]) => ({ titel: String(titel), text: neu ? 'Anlegen' : 'Öffnen', link: '#' + s, neu: !!neu })), { titel: 'Abmelden', text: 'Sitzung beenden', aktion: () => abmelden() }];
}

/** Feste Kopfzeile am Handy: Zurück-Pfeil (außer auf den vier Hauptseiten) und Name des Bereichs. */
function appleiste(aktiv) {
  const hauptseiten = ['meintag', 'postfach', 'kunden', 'leads', 'uebersicht'], n = NAV.find(x => x[0] === aktiv);
  return h('div', { class: 'appleiste' }, hauptseiten.includes(aktiv) && !location.hash.includes('/') ? '' : h('button', { type: 'button', class: 'zurueck', 'aria-label': 'Zurück', onclick: () => { if (history.length > 1) history.back(); else location.hash = '#meintag'; } }, '‹'), h('b', {}, n ? n[1] : 'Admin'));
}

export function gerüst(aktiv, inhalt) {
  const gruppen0 = NAV_GRUPPEN.map(([titel, ids, offen]) => [titel, NAV.filter(n => ids.includes(n[0]) && erlaubt(n[0])).map(n => [n[0], n[1], zaehlerAdmin[n[0]] || 0]), offen]);
  const fav = favoriten().filter(id => NAV.some(n => n[0] === id) && erlaubt(id));
  const gruppen = fav.length ? [['Favoriten', fav.map(id => [id, NAV.find(n => n[0] === id)[1], zaehlerAdmin[id] || 0]), true], ...gruppen0] : gruppen0;
  const stern = { ist: (id) => favoriten().includes(id), umschalten: (id) => { const l = favoriten(); favSetzen(l.includes(id) ? l.filter(x => x !== id) : [...l, id]); zeige(); } };
  const menue = einfachesMenue(gruppen, aktiv, 'admin', ['uebersicht', 'meintag', 'postfach', 'freigaben', 'kunden', 'leads', 'belege', 'einstellungen']);
  return h('div', { class: 'shell mobilleiste kompakt kundeapp adminapp' },
    h('aside', { class: 'side' },
      h('div', { class: 'brand' }, h('div', { class: 'logo' }, h('img', { class: 'markelogo', src: '/static/brand/markentrix-logo-farbe-dunkel.svg', alt: 'Markentrix', width: 160, height: 26 })), 'Admin'),
      h('div', { class: 'brandzeile' }, sucheKnopf(befehle()), glocke(), ampelPunkt(), themeKnopf()),
      h('div', { class: 'neuzeile' }, neuKnopf()),
      navGruppen(menue.gruppen, aktiv, 'admin', stern), menue.umschalter,
      h('a', { class: 'nav', href: location.origin.replace('//portal.', '//panel.'), target: '_blank', rel: 'noopener' }, 'Server-Dashboard ↗'),
      h('div', { class: 'grow' }),
      h('a', { class: 'nav', href: '#', onclick: (e) => { e.preventDefault(); abmelden(); } }, 'Abmelden')),
    h('main', { class: 'main' }, appleiste(aktiv), hilfeSuche('admin'), ich && !ich.zwei_faktor && !zweiFaktorWeg() ? h('div', { class: 'msg info row small zfhinweis' + (aktiv === 'meintag' ? ' heute' : ''), style: 'align-items:center;gap:8px;padding:6px 10px' }, h('span', { class: 'grow' }, 'Noch keine Zwei-Faktor-Anmeldung. ', h('a', { href: '#einstellungen' }, 'Jetzt einrichten')), h('button', { class: 'btn sec small', 'aria-label': 'Hinweis ausblenden', onclick: (e) => { try { sessionStorage.setItem('mk-2fa-weg', '1'); } catch { /* egal */ } e.target.closest('.msg').remove(); } }, '×')) : '', inhalt, rechtFuss()),
    mobilLeiste({ aktiv, gruppen: gruppen0, feste: ['meintag', 'postfach', 'kunden', 'leads'], kachel: true, icons: { meintag: symbol('heute'), postfach: symbol('nachrichten'), kunden: symbol('kunden'), leads: symbol('anrufe'), freigaben: symbol('freigaben'), aufgaben: symbol('aufgaben') }, kurz: { meintag: 'Heute', postfach: 'Nachrichten' }, schluessel: 'admin' }));
}
/** @param {any} [aktion] Knopf oder Link für den leeren Zustand („Ersten Eintrag anlegen“) */
export function tabelle(spalten, zeilen, leer = 'Nichts vorhanden.', aktion) {
  if (!zeilen.length) return leerZustand(leer, aktion);
  return h('div', { class: 'tablewrap' }, h('table', {},
    h('thead', {}, h('tr', {}, spalten.map(s => h('th', {}, s[0])))),
    h('tbody', {}, zeilen.map(z => h('tr', {}, spalten.map(s => h('td', {}, s[1](z))))))));
}
export const pill = (s) => h('span', { class: 'pill ' + (['aktiv', 'live', 'veroeffentlicht'].includes(s) ? 'ok' : ['pausiert', 'onboarding', 'beauftragt', 'in_einrichtung', 'demo'].includes(s) ? 'warn' : ['gekuendigt', 'beendet', 'fehler'].includes(s) ? 'bad' : '') }, String(s).replace('_', ' '));
/** Macht aus den Karten einer Seite einklappbare Abschnitte (Überschrift + Status). `status`: Titel → [in Ordnung?, Text]. Abschnitte, die noch etwas brauchen, sind offen. */
export function einklappen(wurzel, status = {}) {
  [...wurzel.children].forEach((karte) => {
    const ueb = karte.classList && karte.classList.contains('card') ? karte.querySelector(':scope > h2') : null;
    if (!ueb) return;
    const titel = ueb.textContent || '', st = status[titel];
    const d = h('details', { class: 'card einkl', open: !!st && !st[0] }, h('summary', {}, h('h2', {}, titel), st ? h('span', { class: 'pill ' + (st[0] ? 'ok' : 'warn') }, st[1]) : ''));
    ueb.remove(); d.append(...karte.childNodes); karte.replaceWith(d);
  });
  return wurzel;
}
const zweiFaktorWeg = () => { try { return !!sessionStorage.getItem('mk-2fa-weg'); } catch { return false; } };
export const kopf = (t, ...r) => h('div', { class: 'top' }, h('h1', {}, t), r);
export const feld = (label, name, wert = '', extra = {}) => h('div', {}, h('label', {}, label), h('input', { name, value: wert || '', ...extra }));
export const leerzu = (o) => { Object.keys(o).forEach(k => { if (o[k] === '') delete o[k]; }); return o; };

export const V = {};

export const fehler = (m, x) => melde(m, x.message);
export const fmtEuro = (c) => euro(c);
export const zahlenfeld = (name, label, wert) => feld(label, name, wert === null || wert === undefined ? '' : (wert / 100).toFixed(2), { type: 'number', step: '0.01', min: '0' });
export const cent = (v) => v === undefined || v === '' ? null : Math.round(Number(v) * 100);
export const knopf = (text, fn, art = 'sec') => h('button', { class: 'btn small ' + art, onclick: fn }, text);
export const bestaetigt = async (m, fn, ok = 'Gespeichert.') => { try { await fn(); melde(m, ok, 'ok'); setTimeout(() => location.reload(), 700); } catch (x) { fehler(m, x); } };
export const bestaetigtOhneReload = async (m, fn) => { try { await fn(); } catch (x) { fehler(m, x); } };
export const select = (name, optionen, wert, extra = {}) => h('select', { name, ...extra }, optionen.map(o => { const [v, l] = Array.isArray(o) ? o : [o, o]; return h('option', { value: v, selected: v === wert }, String(l).replace(/_/g, ' ')); }));

export const mailHinweis = (mail) => !mail ? '' : h('div', { class: 'msg ' + (mail.gesendet ? 'ok' : 'info') }, mail.gesendet ? 'Die Einladung wurde per E-Mail verschickt.' : 'Nicht per E-Mail verschickt: ' + mail.grund);

export async function sicherApi(u) { try { return await api(u, { leise: true }); } catch (e) { return null; } }
export async function sicher(f) { try { return await f(); } catch (e) { return ''; } }

export let zeige = () => {};
export const setzeZeige = (f) => { zeige = f; };
export const setzeIch = (m) => { ich = m; };
export const setzePakete = (p) => { paketListe = p; };


/** Auswahl-Haken für Tabellen: haken(id) pro Zeile, alle für die Kopfzeile, gewaehlt = Set der IDs. */
export function auswahl(beiAenderung) {
  const gewaehlt = new Set(), boxen = [];
  const haken = (id) => { const c = h('input', { type: 'checkbox', style: 'width:auto', 'aria-label': 'Zeile auswählen', onchange: (e) => { if (e.target.checked) gewaehlt.add(id); else gewaehlt.delete(id); beiAenderung(gewaehlt); } }); boxen.push(c); return c; };
  const alle = h('input', { type: 'checkbox', style: 'width:auto', 'aria-label': 'Alle auswählen', onchange: (e) => { boxen.forEach((/** @type {any} */ c) => { if (c.checked !== e.target.checked) c.click(); }); } });
  const leeren = () => { gewaehlt.clear(); boxen.forEach((/** @type {any} */ c) => { c.checked = false; }); /** @type {any} */ (alle).checked = false; beiAenderung(gewaehlt); };
  return { gewaehlt, haken, alle, leeren };
}

/** Abfrage-Teil der aktuellen Adresse ohne Blätter- und Dialog-Angaben (das, was ein gespeicherter Filter enthält). */
export function aktuelleAbfrage() {
  const p = new URLSearchParams(location.hash.split('?')[1] || '');
  ['seite', 'erinnerung'].forEach(x => p.delete(x));
  return p.toString();
}

/** Gespeicherte Filter für eine Liste: auswählen, aktuelle Auswahl speichern, Link kopieren, löschen. */
export async function filterKarte(bereich) {
  const liste = await api('/api/admin/meine-filter?bereich=' + bereich, { leise: true }).catch(() => []);
  const treffer = liste.find(f => f.abfrage === aktuelleAbfrage());
  const sel = h('select', { 'aria-label': 'Gespeicherte Filter', onchange: (e) => { const f = liste.find(x => x.id === e.target.value); if (f) location.hash = '#' + bereich + (f.abfrage ? '?' + f.abfrage : ''); } },
    h('option', { value: '' }, liste.length ? 'Gespeicherte Filter …' : 'Noch keine gespeicherten Filter'), liste.map(f => h('option', { value: f.id, selected: treffer && treffer.id === f.id }, f.name)));
  const speichern = async () => {
    const jetzt = aktuelleAbfrage();
    if (!jetzt) { alert('Es ist noch kein Filter gesetzt. Wähle zuerst Suche, Status oder Ähnliches aus.'); return; }
    const name = prompt('Name für diesen Filter:', treffer ? treffer.name : '');
    if (!name || !name.trim()) return;
    try { await api('/api/admin/meine-filter', { method: 'POST', body: { bereich, name: name.trim(), abfrage: jetzt } }); zeige(); } catch (x) { alert(x.message); }
  };
  const kopieren = async (e) => { try { await navigator.clipboard.writeText(location.href); e.target.textContent = 'Link kopiert ✓'; } catch (x) { prompt('Link zum Kopieren:', location.href); } };
  const loeschen = async () => { if (!treffer || !confirm('Filter „' + treffer.name + '“ löschen?')) return; try { await api('/api/admin/meine-filter/' + treffer.id, { method: 'DELETE' }); zeige(); } catch (x) { alert(x.message); } };
  return h('div', { class: 'filterzeile' }, sel, knopf('Aktuelle Auswahl speichern', speichern, 'sec'), knopf('Link kopieren', kopieren, 'sec'), treffer ? knopf('Filter löschen', loeschen, 'sec') : '');
}
