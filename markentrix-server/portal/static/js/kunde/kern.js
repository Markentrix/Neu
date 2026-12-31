import { appKopf, appInhalt } from '../app-shell.js';
import { einfachesMenue } from '../menue.js';
import { symbol } from '../symbole.js';
import { seitenWechsel, h, api, datum, toast, nutzung, leerZustand, themeKnopf, dichteKnopf, gestenKnopf, spracheKnopf, navGruppen, dialog, abmelden, sparkline, rechtFuss, glocke, abschnitte } from '../common.js';
export { abschnitte };
import { hilfeSuche } from '../hilfe.js';
import { installBanner } from '../anleitung.js';

export const root = document.getElementById('app');
export let start = null;
export const setzeStart = (s) => { start = s; };
export const hat = (c) => start.module.some(m => m.code === c);

const SEITEN = [
  ['willkommen', 'So geht’s', null],
  ['heute', 'Heute', null],
  ['uebersicht', 'Mein Monat', null],
  ['status', 'Statusseite der Website', null],
  ['briefing', 'Bericht vom Team', null],
  ['nachrichten', 'Nachrichten', null],
  ['freigaben', 'Zur Prüfung', null],
  ['assistent', 'KI-Assistent', 'ki_chat'],
  ['wissen', 'Mein Wissen für den Assistenten', 'ki_chat'],
  ['anfragen', 'Anfragen', 'anfragen_termine'],
  ['termine', 'Termine', 'anfragen_termine'],
  ['kalender', 'Kalender', 'anfragen_termine'],
  ['stamm', 'Stammkunden', 'anfragen_termine'],
  ['bewertungen', 'Bewertungen', 'anfragen_termine'],
  ['kontakte', 'Kontakte', 'kontakte_angebote_vertraege'],
  ['dokumente', 'Angebote an meine Kunden', 'kontakte_angebote_vertraege'],
  ['unterlagen', 'Dateien & Unterlagen', null],
  ['auswertung', 'Zahlen & Verlauf', null],
  ['berichte', 'Monatsberichte', null],
  ['belege', 'Meine Rechnungen', null],
  ['ablage', 'Dokumente von Markentrix', null],
  ['beratung', 'Beratungsgespräch buchen', null],
  ['anrufe', 'Anrufe', null],
  ['website', 'Meine Website', 'website'],
  ['einrichten', 'Website einrichten', 'website'],
  ['mailpostfach', 'Mein E-Mail-Postfach', null],
  ['dienste', 'Formulare & Buchung', 'website'],
  ['shop', 'Online-Shop', 'shop'],
  ['galerie', 'Galerie', 'galerie'],
  ['aktuelles', 'Aktuelles', 'aktuelles'],
  ['wochenangebote', 'Wochenangebote', 'wochenangebote'],
  ['werbung', 'Werbung & Berichte', 'werbung_berichte'],
  ['automationen', 'Automatische Abläufe', 'automationen'],
  ['avv', 'Datenschutz-Vertrag', null],
  ['betroffene', 'Auskunft & Löschung (DSGVO)', null],
  ['vertraege', 'Referenzvertrag', null],
  ['team', 'Team', null],
  ['pakete', 'Pakete & Zusatzleistungen', null],
  ['hilfe', 'Hilfe', null],
  ['einstellungen', 'Einstellungen', null],
];
/** Menügruppen: Täglich und Zahlen & Berichte sind offen, selten Gebrauchtes klappt zu. */
/** @type {[string, string[], boolean][]} */
const GRUPPEN = [
  ['Start', ['heute', 'willkommen', 'uebersicht', 'briefing', 'status'], true],
  ['Anfragen & Termine', ['anfragen', 'termine', 'kalender', 'stamm', 'bewertungen', 'anrufe', 'kontakte', 'dokumente'], true],
  ['Zusammenarbeit', ['nachrichten', 'freigaben', 'unterlagen', 'berichte', 'auswertung', 'beratung', 'assistent', 'wissen'], true],
  ['Meine Website', ['website', 'einrichten', 'mailpostfach', 'dienste', 'shop', 'galerie', 'aktuelles', 'wochenangebote', 'werbung', 'automationen'], false],
  ['Rechnungen & Konto', ['belege', 'ablage', 'avv', 'betroffene', 'vertraege', 'team', 'pakete', 'hilfe', 'einstellungen'], false],
];
/** Ein Satz „Wozu ist das hier?“ unter der Kopfzeile jeder Seite. */
const HINWEISE = {
  heute: 'Hier steht, was jetzt von Ihnen gebraucht wird. Erledigen Sie die Karte oben, den Rest können Sie später ansehen.',
  uebersicht: 'Ihr Monat in Zahlen: was Markentrix für Sie erreicht hat.',
  briefing: 'Der Bericht Ihres Teams: was zuletzt passiert ist und was als Nächstes geplant ist.',
  nachrichten: 'Hier schreiben Sie direkt mit dem Markentrix-Team. Antworten kommen auch per E-Mail.',
  freigaben: 'Texte und Beiträge, die wir für Sie vorbereitet haben. Sie bestätigen sie, erst dann wird veröffentlicht.',
  anfragen: 'Alle Nachrichten und Rückrufwünsche von Kunden. Beantworten Sie sie und haken Sie sie dann ab.',
  termine: 'Gebuchte und eingetragene Termine als Liste.',
  kalender: 'Dieselben Termine im Kalender, mit Sperrzeiten und Urlaub.',
  stamm: 'Ihre Kunden, die schon öfter bei Ihnen waren.',
  bewertungen: 'Google-Bewertungen: bitte zufriedene Kunden darum und sehen Sie, was angekommen ist.',
  dokumente: 'Angebote und Verträge, die Sie an Ihre Kunden geschickt haben.',
  unterlagen: 'Dateien, die Sie und das Team hier ablegen, zum Beispiel Logos, Preislisten, Verträge.',
  auswertung: 'Zahlen und Verlauf der letzten Monate, auch zum Ausdrucken.',
  berichte: 'Monatsberichte zum Herunterladen.',
  belege: 'Rechnungen und Angebote von Markentrix an Sie.',
  ablage: 'Rechnungen, Angebote, Datenschutz-Vertrag, Monatsberichte und AGB an einem Ort. Mit Suche.',
  beratung: 'Wählen Sie eine freie Zeit für ein Gespräch mit uns. Bestätigung und Kalendereinladung kommen per E-Mail.',
  anrufe: 'Anrufe, die Ihr Telefon-Assistent angenommen hat.',
  website: 'Ihre Website und die Inhalte, die Sie selben ändern können.',
  einrichten: 'Schritt für Schritt: Anfragen-Adresse, Logo, Signatur und Testmail für Ihre Website.',
  mailpostfach: 'Von hier verschicken wir Bestätigungen und Antworten an Ihre Kundschaft, mit Ihrer eigenen E-Mail-Adresse.',
  dienste: 'Kontaktformular, Terminbuchung und Statistik auf Ihrer Website: hier stellen Sie sie ein.',
  shop: 'Bestellungen, Artikel und Einstellungen Ihres Online-Shops.',
  galerie: 'Fotos und Videos hochladen, die auf der Galerie-Seite Ihrer Website erscheinen.',
  aktuelles: 'Neuigkeiten für Ihre Website, mit Start- und Enddatum.',
  avv: 'Der Vertrag zum Datenschutz zwischen Ihnen und Markentrix. Bitte einmal prüfen und bestätigen.',
  betroffene: 'Fragt jemand, welche Daten Sie über ihn speichern, oder will er sie gelöscht haben? Hier erfassen, finden, als Datei ausgeben oder anonymisieren (Frist: ein Monat).',
  team: 'Wer in Ihrem Betrieb das Portal nutzen darf, und was jeder sehen kann.',
  pakete: 'Ihr aktuelles Paket und was Sie dazubuchen können.',
  hilfe: 'Antworten auf häufige Fragen. Finden Sie nichts, schreiben Sie uns.',
  einstellungen: 'Ihr Passwort, Benachrichtigungen und Sicherheit.',
};
export const inhaber = () => start.kunden_rolle === 'inhaber';
const BUERO = ['willkommen', 'belege', 'ablage', 'nachrichten', 'hilfe', 'einstellungen'];
const EMPFANG = ['heute', 'anfragen', 'termine', 'kalender', 'stamm', 'nachrichten', 'hilfe', 'einstellungen'];
export const sichtbar = () => SEITEN.filter(s => (!s[2] || hat(s[2])) && (!['belege', 'ablage', 'beratung', 'team', 'avv', 'einrichten', 'mailpostfach', 'dienste', 'shop', 'galerie', 'betroffene', 'vertraege', 'wissen', 'pakete'].includes(s[0]) || inhaber() || (start.kunden_rolle === 'buero' && ['belege', 'ablage'].includes(s[0]))) && (start.kunden_rolle !== 'buero' || BUERO.includes(s[0])) && (s[0] !== 'vertraege' || (start.badges && start.badges.vertraege_da > 0)) && (start.kunden_rolle !== 'empfang' || EMPFANG.includes(s[0])) && (s[0] !== 'stamm' || !start.personengebunden));

const zaehler = (id) => (start.badges && (id === 'nachrichten' ? start.badges.nachrichten : id === 'freigaben' ? start.badges.freigaben : id === 'briefing' ? start.badges.briefing : id === 'avv' ? start.badges.avv : id === 'vertraege' ? start.badges.vertraege : 0)) || 0;

/** Feste Leiste unten am Handy: Heute, Anfragen, Termine, Nachrichten und „Mehr“ mit dem ganzen Menü (Freigaben stehen dort mit Zähler). */
function tabbar(aktiv) {
  const ids = sichtbar().map(x => x[0]);
  const vorschlag = start.kunden_rolle === 'buero' ? ['belege', 'ablage', 'nachrichten', 'hilfe'] : ['heute', ids.includes('anfragen') ? 'anfragen' : 'nachrichten', ids.includes('termine') ? 'termine' : 'uebersicht', 'nachrichten'];
  const feste = [...new Set(vorschlag)].filter(i => ids.includes(i)).slice(0, 4);
  const ICON = { heute: symbol('heute'), anfragen: symbol('anfragen'), termine: symbol('termine'), nachrichten: symbol('nachrichten'), uebersicht: symbol('zahlen'), belege: symbol('euro'), ablage: symbol('archiv'), hilfe: symbol('hilfe') };
  const rest = ids.filter(i => !feste.includes(i)), mehrZahl = rest.reduce((n, i) => n + zaehler(i), 0);
  const mehr = () => dialog('Menü', h('div', { class: 'mehrblatt kachel' }, navGruppen(GRUPPEN.map(([titel, g]) => [titel, sichtbar().filter(x => g.includes(x[0])).map(x => [x[0], x[1], zaehler(x[0])]), true]), aktiv, 'kunde-mehr'),
    h('div', { class: 'brandzeile', style: 'margin-top:10px;flex-wrap:wrap;gap:8px' }, themeKnopf(), dichteKnopf(), gestenKnopf(), spracheKnopf()), h('button', { class: 'btn sec', style: 'width:100%;margin-top:10px', onclick: () => abmelden() }, 'Abmelden')));
  return h('nav', { class: 'tabbar', 'aria-label': 'Schnellzugriff' },
    feste.map(id => h('a', { href: '#' + id, class: id === aktiv ? 'on' : '', 'aria-current': id === aktiv ? 'page' : null }, h('span', { class: 'ic', 'aria-hidden': 'true' }, ICON[id] || symbol('mehr'), zaehler(id) ? h('span', { class: 'badge' }, zaehler(id)) : ''), h('span', {}, (SEITEN.find(x => x[0] === id) || [id, id])[1].replace('Angebote & Rechnungen', 'Rechnungen')))),
    h('button', { type: 'button', class: !feste.includes(aktiv) ? 'on' : '', onclick: mehr }, h('span', { class: 'ic', 'aria-hidden': 'true' }, symbol('menue'), mehrZahl ? h('span', { class: 'badge' }, mehrZahl) : ''), h('span', {}, 'Mehr')));
}

export function gerüst(aktiv, inhalt) {
  const k = start.kunde;
  const bereiche = GRUPPEN.map(([titel, ids, offen]) => [titel, sichtbar().filter(s => ids.includes(s[0])).map(s => [s[0], s[1], zaehler(s[0])]), offen]);
  const menue = einfachesMenue(bereiche, aktiv, 'kunde', ['heute', 'anfragen', 'termine', 'nachrichten', 'freigaben', 'uebersicht', 'hilfe']);
  return h('div', { class: 'shell mobilleiste kundeapp app-shell' },
    h('aside', { class: 'side' },
      h('div', { class: 'brand' }, k.logo_vorhanden ? h('img', { class: 'kundenlogo', src: '/api/kunde/logo', alt: '' }) : h('div', { class: 'logo' }, h('img', { class: 'markelogo', src: '/static/brand/markentrix-logo-farbe-dunkel.svg', alt: 'Markentrix', width: 160, height: 26 })), k.logo_vorhanden ? k.firma : ''),
      navGruppen(menue.gruppen, aktiv, 'kunde'), menue.umschalter,
      h('div', { class: 'grow' }),
      h('a', { class: 'nav', href: '#', onclick: (e) => { e.preventDefault(); abmelden(); } }, 'Abmelden')),
    h('main', { class: 'main' },
      appKopf({ rolle: 'Kundenportal', konto: k.firma, titel: (SEITEN.find(s => s[0] === aktiv) || ['', 'Start'])[1], aktiv, gruppen: bereiche, aktionen: [glocke(), themeKnopf()], start: sichtbar().some(s => s[0] === 'heute') ? 'heute' : 'belege' }),
      hilfeSuche('kunde'), installBanner(), HINWEISE[aktiv] ? h('p', { class: 'seitenhinweis small muted' }, HINWEISE[aktiv]) : '', appInhalt(inhalt, aktiv), rechtFuss()),
    tabbar(aktiv));
}

export function karten() {
  const a = h('div', { class: 'card' }, h('h3', {}, 'Anfragen'),
    h('div', { class: 'stat' }, h('b', {}, start.neue_anfragen), h('span', { class: 'muted small' }, 'neu · letzte 14 Tage')),
    sparkline(start.anfragen_14d, '#C67432'));
  const t = h('div', { class: 'card' }, h('h3', {}, 'Termine'),
    h('div', { class: 'stat' }, h('b', {}, start.kommende_termine), h('span', { class: 'muted small' }, 'kommend · nächste 14 Tage')),
    sparkline(start.termine_14d, '#045268'));
  const w = start.website;
  const web = h('div', { class: 'card' }, h('h3', {}, 'Website & Landingpages'),
    w ? h('p', {}, w.domain, ' ', h('span', { class: 'pill ' + (w.status === 'live' ? 'ok' : 'warn') }, w.status)) : h('p', { class: 'muted small' }, 'Noch keine Website verknüpft.'));
  return [hat('anfragen_termine') && a, hat('anfragen_termine') && t, hat('website') && web];
}

/** @param {any} [aktion] Knopf oder Link für den leeren Zustand („Ersten Eintrag anlegen“) */
export function tabelle(spalten, zeilen, leer = 'Noch nichts vorhanden.', aktion) {
  if (!zeilen.length) return leerZustand(leer, aktion);
  return h('div', { class: 'tablewrap' }, h('table', {},
    h('thead', {}, h('tr', {}, spalten.map(s => h('th', {}, s[0])))),
    h('tbody', {}, zeilen.map(z => h('tr', {}, spalten.map(s => h('td', {}, s[1](z))))))));
}
/** Vorschaubilder der Fotos, die Besucher zu einer Anfrage oder einem Termin hochgeladen haben. Mit Löschdatum und Knopf zum früheren Löschen. */
export function fotoReihe(fotos) {
  if (!fotos || !fotos.length) return '';
  const box = h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin:6px 0' });
  fotos.forEach(f => {
    const url = '/api/kunde/fotos/' + f.id;
    const weg = h('button', { class: 'btn small sec', type: 'button', 'aria-label': 'Foto jetzt löschen', style: 'padding:2px 8px', onclick: async () => {
      if (!confirm('Dieses Foto jetzt endgültig löschen?')) return;
      try { await api(url, { method: 'DELETE' }); k.remove(); toast('Foto gelöscht.', 'ok'); } catch (x) { toast(x.message); }
    } }, 'Löschen');
    const k = h('div', { style: 'width:110px' },
      h('a', { href: url, target: '_blank', rel: 'noopener', 'aria-label': 'Foto in voller Größe öffnen' }, h('img', { src: url, alt: 'Foto vom Besucher', loading: 'lazy', style: 'width:110px;height:110px;object-fit:cover;border-radius:8px;display:block' })),
      h('div', { class: 'small muted' }, f.loeschen_am ? 'weg am ' + datum(f.loeschen_am) : ''), weg);
    box.append(k);
  });
  return box;
}

export const statusPill = (s) => h('span', { class: 'pill ' + (['neu', 'geplant'].includes(s) ? 'warn' : ['erledigt', 'veroeffentlicht', 'bestaetigt', 'beantwortet'].includes(s) ? 'ok' : ['fehler', 'abgesagt', 'spam'].includes(s) ? 'bad' : '') }, String(s).replace('_', ' '));

// ------------------------------------------------------------- Seiten
export const V = {};
let aufruf = 0;
export async function zeige() {
  const dieser = ++aufruf;
  const [id, param] = (location.hash || '#').slice(1).split('/');
  const erlaubt = sichtbar().map(s => s[0]);
  const seite = erlaubt.includes(id) ? id : (start.kunden_rolle === 'buero' ? 'belege' : 'heute');
  nutzung(seite);
  let inhalt;
  try { inhalt = await V[seite](param); } catch (e) { inhalt = h('div', { class: 'msg err' }, e.message); }
  if (dieser !== aufruf) return;   // inzwischen wurde eine andere Seite geöffnet
  seitenWechsel(root, gerüst(seite, inhalt));
}
