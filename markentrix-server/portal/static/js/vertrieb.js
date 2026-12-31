import { appKopf, appInhalt } from './app-shell.js';
import { schrittKarte } from './leadschritt.js';
import { ablauf, schrittNachAnruf, spaeter } from './leadablauf.js';
import { rechnungenSeite } from './rechnungen.js';
import { mailKarte } from './mailverlauf.js';
import { zeitleisteKarte } from './zeitleiste.js';
import { terminvorschlagKarte } from './admin/terminvorschlag.js';
import { anrufModus } from './anrufmodus.js';
import { appGefuehl } from './appgefuehl.js';
import { nummerBereinigen, ortZurVorwahl, ausText } from './vorwahl.js';
import { bestaetigungKnopf } from './terminbestaetigung.js';
import { pipelineBoard } from './pipeline.js';
import { visitenkarteKarte, visitenkarteKnopf } from './visitenkarte.js';
import { symbol, mitSymbol } from './symbole.js';
import { seitenWechsel, appStil, anrufNachfrage, leitfadenKnopf, vibriere, toast, stapelTabellen, listenKnopf, leadReiter, leadReiterSetzen, mehrMenue, leadDatenAnsicht } from './common.js';
stapelTabellen(); appGefuehl();
appStil({ fab: (seite) => seite === 'leads' ? { text: '＋ Lead', zielText: 'Neuer Lead' } : seite === 'heute' ? { text: '＋ Lead', href: '#leads' } : null });
import { leitfadenKarte } from './leitfaeden.js';
import { rolleSeite, kurzhilfe } from './rolle.js'; import { bogenKarte, zusammenfassungKarte, uebergabeKarte, closerLesen, rueckfrageKarte } from './gespraechsbogen.js'; import { closerKarte, abwesenheitKarte } from './closerliste.js'; import { ergebnisKnoepfe, abgebenKnopf, neuTerminKnopf } from './closerergebnis.js';
import { nutzung, navGruppen, leerZustand, themeKnopf, kontaktKarte, notizWerkzeug, skriptKarte, wiedervorlageWahl, dialog, delta, h, api, datum, zeit, euro, melde, abmelden, passkeyKarte, zweiFaktorKarte, pushKarte, pushNachfrage, rechtFuss, glocke, formular, mobilLeiste, zielFuerRolle, startFehler } from './common.js';
import { anleitungSeite, erstStart, installBanner } from './anleitung.js';
import { eignungSeite, einfuehrungSeite } from './eignung.js'; import { pruefungSeite } from './pruefung.js'; import { spielregelnSeite } from './spielregeln.js'; import { verpflichtungSeite } from './verpflichtung.js';
import { hilfeSuche } from './hilfe.js'; import { naechsterSchritt, weiter } from './gefuehrt.js'; import { nachrichtKnopf } from './textbausteine.js'; import { startKarten } from './startwoche.js'; import { uebergabeKnopf } from './uebergabe.js'; import { provisionsKopf } from './provisionskopf.js';

const root = document.getElementById('app');
let start = null;
/** Solange die Startschritte offen sind, zeigt das Menü nur das Wichtigste (Heute, Leads, Pipeline, Zahlen, So geht’s); der Rest steht unter „Mehr“. */
let einsteiger = false;
const NAV = [['willkommen', 'So geht’s'], ['heute', 'Heute anrufen'], ['uebersicht', 'Meine Zahlen'], ['leads', 'Meine Leads'], ['pipeline', 'Pipeline'], ['angebote', 'Angebote'], ['leitfaden', 'Leitfaden'], ['rolle', 'Deine Rolle'], ['spielregeln', 'Spielregeln'], ['verpflichtung', 'Verschwiegenheit'], ['uebung', 'Übungsmodus'], ['vertrag', 'Mein Vertrag'], ['kunden', 'Meine Kunden'], ['provisionen', 'Provisionen'], ['rechnungen', 'Rechnungen & Steuerdaten'], ['konto', 'Konto']];

/** Menügruppen je Rolle: Setter und Closer sehen dauerhaft eine andere Reihenfolge (Setter: Anrufe und Leads zuerst, Closer: Gespräche und Angebote zuerst). */
const gruppenFuer = (rolle) => rolle === 'closer'
  ? [['Mein Tag', ['heute', 'pipeline', 'uebersicht']], ['Angebote', ['angebote']], ['Leads', ['leads']], ['Provisionen', ['provisionen', 'kunden']], ['Wissen & Konto', ['rolle', 'leitfaden', 'spielregeln', 'verpflichtung', 'uebung', 'vertrag', 'rechnungen', 'konto', 'willkommen']]]
  : [['Mein Tag', ['heute', 'pipeline', 'uebersicht']], ['Leads', ['leads']], ['Angebote', ['angebote']], ['Provisionen', ['provisionen', 'kunden']], ['Wissen & Konto', ['rolle', 'leitfaden', 'spielregeln', 'verpflichtung', 'uebung', 'vertrag', 'rechnungen', 'konto', 'willkommen']]];

function gerüst(aktiv, inhalt) {
  const gruppen = gruppenFuer(start.partner.unterrolle).map(([titel, ids]) => [titel, NAV.filter(n => ids.includes(n[0])), true]);
  const einfach = einsteiger ? [['Los geht’s', ['heute', 'leads', 'pipeline', start.partner.unterrolle === 'closer' ? 'angebote' : 'uebersicht', 'willkommen'].map(i => NAV.find(n => n[0] === i)).filter(Boolean), true], ['Mehr', NAV.filter(n => !['heute', 'leads', 'pipeline', start.partner.unterrolle === 'closer' ? 'angebote' : 'uebersicht', 'willkommen'].includes(n[0])), false]] : null;
  return h('div', { class: 'shell mobilleiste kompakt vertriebapp app-shell' },
    h('aside', { class: 'side' }, h('div', { class: 'brand' }, h('div', { class: 'logo' }, h('img', { class: 'markelogo', src: '/static/brand/markentrix-logo-farbe-dunkel.svg', alt: 'Markentrix', width: 160, height: 26 })), 'Partnerportal'),
      navGruppen(einfach || gruppen, aktiv, 'vertrieb'),
      h('div', { class: 'grow' }), h('a', { class: 'nav', href: '#', onclick: (e) => { e.preventDefault(); abmelden(); } }, 'Abmelden')),
    h('main', { class: 'main' }, appKopf({ rolle: start.partner.unterrolle === 'closer' ? 'Vertrieb · Closer' : 'Vertrieb · Setter', konto: start.partner.name, titel: aktiv === 'heute' ? 'Mein Tag' : (NAV.find(n => n[0] === aktiv) || ['', 'Mein Tag'])[1], aktiv, gruppen, aktionen: [glocke(), themeKnopf()], start: 'heute' }), hilfeSuche('vertrieb'), naechsterSchritt(), installBanner(), appInhalt(inhalt, aktiv), rechtFuss()),
    mobilLeiste({ aktiv, gruppen, feste: start.partner.unterrolle === 'closer' ? ['heute', 'angebote', 'leads', 'provisionen'] : ['heute', 'leads', 'angebote', 'provisionen'], icons: { heute: symbol('anrufe'), leads: symbol('leads'), pipeline: symbol('pipeline'), uebersicht: symbol('zahlen'), angebote: symbol('dokument'), provisionen: symbol('zahlen') }, kurz: { heute: 'Mein Tag', leads: 'Leads', angebote: 'Angebote', provisionen: 'Provision' }, schluessel: 'vertrieb' }));
}
function tabelle(spalten, zeilen, leer) {
  if (!zeilen.length) return leerZustand(leer);
  return h('div', { class: 'tablewrap' }, h('table', {}, h('thead', {}, h('tr', {}, spalten.map(s => h('th', {}, s[0])))), h('tbody', {}, zeilen.map(z => h('tr', {}, spalten.map(s => h('td', {}, s[1](z))))))));
}
const pill = (s) => h('span', { class: 'pill ' + (['aktiv', 'ausgezahlt', 'gewonnen', 'angenommen', 'angebot_raus'].includes(s) ? 'ok' : ['onboarding', 'berechnet', 'freigegeben', 'neu', 'angefragt', 'in_pruefung'].includes(s) ? 'warn' : ['verloren', 'storniert', 'gekuendigt', 'beendet', 'abgelehnt'].includes(s) ? 'bad' : '') }, String(s).replace(/_/g, ' '));
const feld = (label, name, extra = {}) => h('div', {}, h('label', {}, label), h('input', { name, ...extra }));
const V = {};

/** Tagesziel: Wochenziel auf fünf Werktage verteilt (aufgerundet). */
const tagesZiel = (wochenziel) => Math.max(1, Math.ceil((wochenziel || 0) / 5));
const fortschrittBalken = (ist, ziel, name = 'Wochenziel') => h('div', { class: 'fortschritt', role: 'progressbar', 'aria-valuenow': String(ist), 'aria-valuemax': String(ziel), 'aria-label': name }, h('div', { style: 'width:' + Math.min(100, Math.round(100 * ist / Math.max(1, ziel))) + '%' }));

/** Dialog: Ergebnis eines Gesprächs mit Notiz und Wiedervorlage festhalten, ohne die Liste zu verlassen. */
function gespraechDialog(z, optionen, vorwahl, fertig) {
  const m = h('div'), wv = wiedervorlageWahl(), notiz = h('textarea', { rows: 3, maxlength: 1500, placeholder: 'Kurze Notiz (freiwillig)', 'aria-label': 'Notiz' });
  const sel = h('select', { 'aria-label': 'Ergebnis', onchange: () => vorbelegen() }, optionen.map(o => h('option', { value: o.code, selected: o.code === vorwahl }, o.text)));
  const vorbelegen = () => { const o = optionen.find(x => x.code === sel.value); wv.tag.value = o && o.wiedervorlage_tage ? new Date(Date.now() + o.wiedervorlage_tage * 864e5).toISOString().slice(0, 10) : ''; };
  vorbelegen();
  const d = dialog(z.firma, h('div', {}, h('label', {}, 'Was ist passiert?'), sel, h('label', {}, 'Notiz'), notiz, notizWerkzeug(notiz, m), wv.el, m,
    h('p', {}, h('button', { class: 'btn', onclick: async () => {
      try { const r = await api('/api/vertrieb/leads/' + z.id + '/kontakt', { method: 'POST', body: { ergebnis: sel.value, notiz: notiz.value || null, wiedervorlage: wv.tag.value || null, wiedervorlage_zeit: wv.zeit.value || null } }); d.zu(); fertig(r); } catch (x) { melde(m, x.message); }
    } }, 'Festhalten'))));
}

V.heute = async () => {
  const [d, z] = await Promise.all([api('/api/vertrieb/heute'), api('/api/vertrieb/zahlen')]);
  const TEMP = { kalt: 'Kalt', warm: 'Warm', heiss: 'Heiß' }, opt = d.kontakt_optionen;
  let heuteAnrufe = d.anrufe_heute, woche = z.anrufe_woche, offen = d.gesamt;
  const kopfKarte = h('div', { class: 'card' }), meldung = h('div');
  const kopfNeu = () => kopfKarte.replaceChildren(
    h('p', {}, 'Heute schon ', h('b', {}, heuteAnrufe), ' Anrufe festgehalten. ', offen ? 'Noch ' + offen + ' Leads auf deiner Liste.' : 'Deine Liste ist leer, melde dich bei Markentrix für neue Leads.'),
    fortschrittBalken(heuteAnrufe, tagesZiel(z.wochenziel), 'Tagesziel'), h('p', { class: 'small muted' }, 'Heute ' + heuteAnrufe + ' von ' + tagesZiel(z.wochenziel) + ' Anrufen (Tagesziel: Wochenziel geteilt durch 5).'),
    fortschrittBalken(woche, z.wochenziel), h('p', { class: 'small muted' }, 'Diese Woche ' + woche + ' von ' + z.wochenziel + ' Anrufen (dein Wochenziel).'),
    d.termine.length ? h('p', { class: 'small' }, mitSymbol('termine', 'Gebuchte Gespräche in den nächsten 3 Tagen: ' + d.termine.map(t => t.name + ' (' + zeit(t.start) + ')').join(', '), 16)) : '');
  kopfNeu();
  const erledigt = (zeile, r, anruf) => {
    zeile.remove(); offen = Math.max(0, offen - 1); if (anruf) { heuteAnrufe++; woche++; } kopfNeu();
    meldung.replaceChildren(h('div', { class: 'msg ok' }, 'Festgehalten.' + (r && r.wiedervorlage_am ? ' Wiedervorlage am ' + datum(r.wiedervorlage_am) + '.' : '')));
    setTimeout(() => meldung.replaceChildren(), 4000);
  };
  const schnell = async (lead, code, zeile, anruf = true) => { try { erledigt(zeile, await api('/api/vertrieb/leads/' + lead.id + '/kontakt', { method: 'POST', body: { ergebnis: code } }), anruf); } catch (x) { melde(meldung, x.message); } };
  const zeile = (l, gross = false) => {
    const el = h('div', { class: 'heutezeile' });
    el.append(
      h('div', { class: 'heutekopf' }, h('div', { class: 'grow' }, h('a', { class: 'leadlink', href: '#lead/' + l.id, style: 'font-weight:600;text-decoration:none' }, l.firma), TEMP[l.temperatur] ? h('span', { class: 'badge', style: 'margin-left:8px' }, TEMP[l.temperatur]) : '',
        h('div', { class: 'small muted' }, [l.ansprechpartner, l.gruppe || l.branche, l.ort].filter(Boolean).join(' · ') + (l.wiedervorlage_am ? ' · Wiedervorlage ' + datum(l.wiedervorlage_am) + (l.rueckruf_am ? ', Rückruf ' + new Date(l.rueckruf_am).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr' : '') : '')),
        (l.gruende || []).length ? h('ul', { class: 'small', style: 'margin:4px 0 0;padding-left:18px' }, l.gruende.map(g => h('li', {}, g))) : ''),
        l.telefon ? h('a', { class: gross ? 'btn anrufgross' : 'btn small', 'data-wisch': 'links', 'data-wisch-text': 'Anrufen', href: 'tel:' + l.telefon.replace(/[^+\d]/g, ''), 'data-lead': l.id, 'data-firma': l.firma }, symbol('anrufe', 20), ' ' + l.telefon) : h('span', { class: 'small muted' }, 'keine Nummer')),
      h('div', { class: 'heuteknoepfe' },
        h('button', { class: 'btn sec small', 'data-wisch': 'rechts', 'data-sofort': '1', 'data-wisch-text': 'Nicht erreicht', onclick: () => schnell(l, 'anruf_nicht_erreicht', el) }, 'Nicht erreicht'),
        h('button', { class: 'btn sec small', onclick: () => gespraechDialog(l, opt.filter(o => o.code !== 'anruf_nicht_erreicht'), 'anruf_erreicht', (r) => erledigt(el, r, true)) }, 'Gesprochen …'),
        h('a', { class: 'btn sec small', href: '#lead/' + l.id }, 'Öffnen'),
        mehrMenue(
          h('button', { class: 'btn sec small', onclick: () => gespraechDialog(l, opt, 'termin', (r) => erledigt(el, r, false)) }, 'Termin …'),
          h('button', { class: 'btn sec small', onclick: () => { if (confirm(l.firma + ': Kein Interesse eintragen? Der Lead wird nicht mehr angerufen.')) schnell(l, 'kein_interesse', el); } }, 'Kein Interesse'),
          ['termin', 'antwort', 'angebot', 'kontaktiert'].includes(l.status) ? h('button', { class: 'btn sec small', onclick: () => angebotSchnell(l) }, 'Angebot anfragen …') : '')));
    return el;
  };
  /** Angebot direkt aus der Anrufliste anfragen: Paket wählen, Notiz, fertig. Markentrix bekommt die Anfrage. */
  const angebotSchnell = async (l) => {
    const pk = await api('/api/vertrieb/pakete'), m = h('div');
    const paket = h('select', { 'aria-label': 'Paket' }, h('option', { value: '' }, 'Noch offen, Markentrix berät'), pk.map(p => h('option', { value: p.code }, p.name)));
    const notiz = h('textarea', { rows: 3, maxlength: 1500, 'aria-label': 'Notiz für Markentrix', placeholder: 'Was hat der Kunde gesagt? Wunschtermin, Besonderheiten …' });
    dialog('Angebot anfragen: ' + l.firma, h('div', {}, h('label', {}, 'Paket'), paket, h('label', {}, 'Notiz'), notiz, m,
      h('p', {}, h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true;
        try { await api('/api/vertrieb/leads/' + l.id + '/angebotsanfrage', { method: 'POST', body: { paket_code: paket.value || null, notiz: notiz.value || null } }); melde(m, 'Anfrage ist bei Markentrix angekommen.', 'ok'); }
        catch (x) { melde(m, x.message); e.target.disabled = false; } } }, 'Anfrage senden'))));
  };
  const block = (titel, liste, leer) => h('details', { class: 'card abschnitt', open: liste.length > 0 }, h('summary', {}, h('h2', {}, titel, liste.length ? h('span', { class: 'badge', style: 'margin-left:8px' }, liste.length) : '')), liste.length ? liste.map(l => zeile(l)) : h('p', { class: 'muted' }, leer));
  // Der nächste Anruf steht ganz oben, dann die Provision, dann die Listen
  const erster = d.wiedervorlagen[0] || d.heiss[0] || d.neu[0], ohne = (liste) => liste.filter(x => !erster || x.id !== erster.id);
  const hero = erster ? h('div', { class: 'card hero' }, h('span', { class: 'pill' }, 'Dein nächster Anruf'), zeile(erster, true)) : h('div', { class: 'card hero' }, h('span', { class: 'pill' }, 'Dein nächster Anruf'), h('h2', {}, 'Die Liste ist leer'), h('p', { class: 'muted' }, 'Sobald Leads fällig sind, stehen sie hier. Neue Leads bekommst du von Markentrix.'));
  const prov = z.provision ? h('div', { class: 'card' }, h('h2', {}, 'Meine Provision'),
    h('p', {}, 'Diesen Monat berechnet: ', h('b', {}, euro(z.provision.monat_cent)), ' · noch nicht ausgezahlt: ', h('b', {}, euro(z.provision.offen_cent))),
    h('p', { class: 'small' }, h('a', { href: '#provisionen' }, 'Alle Provisionen ansehen'))) : '';
  return h('div', { class: 'stack' }, anrufModusKarte(meldung), hero, meldung, kopfKarte, prov,
    block('Wiedervorlage fällig', ohne(d.wiedervorlagen), 'Keine weiteren Wiedervorlagen für heute.'),
    block('Heiße Leads: jetzt anrufen', ohne(d.heiss), 'Keine weiteren heißen Leads offen.'),
    block('Neu zugewiesen', ohne(d.neu), 'Keine weiteren neuen Leads.'));
};

/** „Meine Woche“: Anrufe, Erreicht, Termine, Abschlüsse mit Wochenziel; dazu Quoten und Provisions-Rechenbeispiel. */
function zahlenKarte(z) {
  const kachel = (t, w, extra) => h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, t), h('b', {}, w), extra || '');
  const p = z.provision, q = (x) => x === null ? '–' : x + ' %';
  const ziel = async () => {
    const v = prompt('Wochenziel: Wie viele Anrufe pro Woche?', String(z.wochenziel)); if (v === null) return;
    const n = parseInt(v, 10); if (!Number.isFinite(n) || n < 1 || n > 500) { alert('Bitte eine Zahl zwischen 1 und 500 eingeben.'); return; }
    try { await api('/api/vertrieb/ziel', { method: 'PUT', body: { anrufe: n } }); location.reload(); } catch (x) { alert(x.message); }
  };
  return h('div', { class: 'stack' },
    h('div', { class: 'card' }, h('h2', {}, 'Meine Woche'), fortschrittBalken(z.anrufe_woche, z.wochenziel),
      h('p', { class: 'small muted' }, z.anrufe_woche + ' von ' + z.wochenziel + ' Anrufen ', h('button', { class: 'btn sec small', onclick: ziel }, 'Wochenziel ändern'))),
    h('div', { class: 'grid3' }, kachel('Anrufe diese Woche', z.anrufe_woche, delta(z.anrufe_woche, z.anrufe_vorwoche, true, undefined, 'Vorwoche')),
      kachel('Davon erreicht', z.erreicht_woche), kachel('Termine vereinbart', z.termine_woche), kachel('Neue Kunden', z.abschluesse_woche, h('span', { class: 'small muted' }, z.abschluesse_monat + ' diesen Monat'))),
    h('div', { class: 'card' }, h('h2', {}, 'Quoten diesen Monat'),
      h('p', {}, h('b', {}, q(z.quote_erreicht)), ' der Anrufe haben jemanden erreicht (' + z.erreicht_monat + ' von ' + z.anrufe_monat + '). ', h('b', {}, q(z.quote_termin)), ' der Gespräche führten zu einem Termin (' + z.termine_monat + ' von ' + z.erreicht_monat + ').'),
      h('p', { class: 'small muted' }, 'Ein Anruf zählt, sobald du ihn bei einem Lead festgehalten hast.')),
    h('div', { class: 'card' }, h('h2', {}, 'Provision im Blick'),
      h('p', {}, 'Bereits berechnet für diesen Monat: ', h('b', {}, euro(p.monat_cent)), ' · noch nicht ausgezahlt: ', h('b', {}, euro(p.offen_cent))),
      p.rechenbeispiel_cent ? h('p', { class: 'small muted' }, 'Rechenbeispiel: ' + p.offene_angebote + (p.offene_angebote === 1 ? ' Lead steht' : ' Leads stehen') + ' im Status „Angebot“. Würden alle abschließen, wären das bei durchschnittlich ' + euro(p.schnitt_je_kunde_cent) + ' je Kunde etwa ' + euro(p.rechenbeispiel_cent) + ' pro Monat zusätzlich. Das ist nur ein Rechenbeispiel, keine Zusage.')
        : h('p', { class: 'small muted' }, p.offene_angebote ? 'Sobald die erste Provision berechnet wurde, siehst du hier ein Rechenbeispiel für deine offenen Angebote.' : 'Sobald Leads im Status „Angebot“ stehen, siehst du hier ein Rechenbeispiel.')));
}

const ranglisteKarte = async () => {
  const r = await api('/api/vertrieb/rangliste').catch(() => ({ aktiv: false }));
  if (!r.aktiv) return '';
  return h('div', { class: 'card' }, h('h2', {}, 'Rangliste dieses Monats'), h('p', { class: 'small muted' }, 'Freundlicher Wettbewerb unter ' + r.teilnehmer + ' aktiven Vertrieblern. Gezählt wird ab dem 1. des Monats.'),
    h('div', { class: 'grid3' }, Object.entries(r.listen).map(([art, liste]) => h('div', {}, h('h3', {}, r.titel[art]), h('ol', { style: 'padding-left:20px;margin:0' }, liste.map(x => h('li', { value: x.rang, style: x.ich ? 'font-weight:700' : '' }, x.name + ': ' + x.wert))))))); };

V.uebersicht = async () => {
  const z = await api('/api/vertrieb/zahlen'), rang = await ranglisteKarte();
  const s = start.summen, l = start.leads;
  const offeneLeads = Object.entries(l).filter(([k]) => !['gewonnen', 'verloren', 'tot', 'gesperrt'].includes(k)).reduce((a, [, n]) => a + n, 0);
  return h('div', { class: 'stack' }, zahlenKarte(z), rang, h('div', { class: 'grid3' },
    h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Provision offen'), h('b', {}, euro(s.offen_cent))),
    h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Dieser Monat'), h('b', {}, euro(s.dieser_monat_cent))),
    h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Ausgezahlt dieses Jahr'), h('b', {}, euro(s.ausgezahlt_jahr_cent))),
    h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Meine Kunden'), h('b', {}, start.kunden.length)),
    h('div', { class: 'card stat' }, h('span', { class: 'muted small' }, 'Offene Leads'), h('b', {}, offeneLeads))),
    h('div', { class: 'card' }, h('p', { class: 'muted small' }, '„Offen" ist alles, was berechnet oder freigegeben, aber noch nicht ausgezahlt ist. Die Auszahlung erfolgt durch Markentrix.')));
};

V.pipeline = async () => {
  const lade = () => api('/api/vertrieb/pipeline');
  let board;
  board = pipelineBoard(await lade(), {
    ziele: ['neu', 'kontaktiert', 'antwort', 'termin', 'angebot', 'verloren'], link: (l) => '#lead/' + l.id,
    verschieben: (l, status) => api('/api/vertrieb/leads/' + l.id + '/status', { method: 'POST', body: { status } }),
    neuLaden: async () => { board.neuZeichnen(await lade()); },
  });
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Meine Pipeline'), h('p', { class: 'small muted' }, 'Alle deine Leads nach Stand. „Gewonnen“ setzt Markentrix, sobald der Kunde angelegt ist.')), board);
};

const checkKarte = (e, kompakt) => { const liste = h('ul', { style: 'list-style:none;padding:0;margin:0' }, e.punkte.map(x => h('li', { style: 'margin:6px 0' }, x.erledigt ? '✅ ' : '⬜ ', x.erledigt ? x.text : h('a', { href: x.link }, x.text))));
  return kompakt ? h('details', { class: 'card' }, h('summary', { style: 'cursor:pointer;font-weight:600' }, 'Dein Start: noch ' + e.punkte.filter(x => !x.erledigt).length + ' Schritte (antippen zum Anzeigen)'), liste) : h('div', { class: 'card' }, h('h2', {}, 'Deine Startcheckliste'), liste); };
/* Übungsmodus: erfundene Beispiel-Leads, es wird nichts gespeichert und nichts angerufen. */
const UEBUNG = [
  { firma: 'Autohaus Beispiel GmbH (Übung)', ansprechpartner: 'Herr Muster', branche: 'Kfz-Werkstatt', ort: 'Celle', tel: '05141 000000',
    lage: 'Werkstatt mit 6 Mitarbeitern, Termine laufen per Telefon und Zettel. Inhaber ist skeptisch, hat wenig Zeit.',
    ziel: 'Ziel: kurzes Erstgespräch (15 Minuten) vereinbaren, nicht verkaufen.',
    antworten: [['Er sagt: „Ich habe keine Zeit.“', 'Gut: „Verstehe ich, deshalb nur 2 Minuten: Wir nehmen Ihnen Telefon und Terminchaos ab. Passt Ihnen Dienstag oder Mittwoch besser für 15 Minuten?“ Danach „Termin …“ eintragen.'],
      ['Er sagt: „Schicken Sie mir etwas per Mail.“', 'Gut: Mailadresse notieren, Wiedervorlage in 2 Tagen setzen („Gesprochen …“ mit Wiedervorlage) und im Nachfassen konkret nach einem Termin fragen.'],
      ['Er sagt: „Kein Interesse.“', 'Gut: einmal freundlich nachfragen warum, dann respektieren. „Kein Interesse“ eintragen, der Lead wird nicht mehr angerufen.']] },
  { firma: 'Friseursalon Beispiel (Übung)', ansprechpartner: 'Frau Probe', branche: 'Friseur', ort: 'Hannover', tel: '0511 000000',
    lage: 'Kleiner Salon, viele Terminausfälle, Buchung nur telefonisch.',
    ziel: 'Ziel: Interesse an Online-Terminbuchung wecken und Gespräch buchen.',
    antworten: [['Sie sagt: „Wie viel kostet das?“', 'Gut: nicht am Telefon verhandeln. „Das hängt vom Umfang ab, das zeige ich Ihnen in 15 Minuten ganz konkret. Wann passt es Ihnen?“'],
      ['Sie sagt: „Das machen wir schon über Instagram.“', 'Gut: „Super, dann sind Sie schon online. Wir ergänzen das um feste Termine mit Erinnerung, damit weniger Kunden nicht erscheinen.“'],
      ['Sie sagt: „Ja, erzählen Sie mal.“', 'Gut: in einem Satz den Nutzen nennen (weniger Ausfälle, weniger Telefon) und gleich einen Termin vorschlagen.']] },
];
V.uebung = async () => {
  const vp = await api('/api/vertrieb/verpflichtung');
  if (!vp.bestaetigt) return verpflichtungSeite(vp, 'Bevor du den Übungsmodus startest, bestätige bitte diese Verpflichtung.');
  const wahl = h('div', { class: 'stack' });
  const zeigen = (u) => wahl.replaceChildren(h('div', { class: 'card' },
    h('h2', {}, u.firma), h('p', { class: 'small muted' }, [u.ansprechpartner, u.branche, u.ort].join(' · ')),
    h('p', {}, u.lage), h('p', {}, h('b', {}, u.ziel)),
    h('p', {}, h('span', { class: 'btn sec small', style: 'pointer-events:none' }, mitSymbol('anrufe', u.tel + ' (Übung, kein Anruf)', 16))),
    h('h3', {}, 'Was könnte der Kunde sagen? Klicke an, um die passende Antwort zu sehen:'),
    u.antworten.map(([frage, antwort]) => { const box = h('div', { class: 'msg ok', hidden: true }, antwort);
      return h('div', {}, h('button', { class: 'btn sec', style: 'margin:4px 0', onclick: () => { box.hidden = !box.hidden; } }, frage), box); }),
    h('p', { class: 'small muted' }, 'Danach: Im echten Betrieb trägst du das Ergebnis unter „Heute anrufen“ ein (Nicht erreicht, Gesprochen …, Termin …, Kein Interesse). Hier wird nichts gespeichert.'),
    h('button', { class: 'btn', onclick: () => { api('/api/vertrieb/einarbeitung/uebung-gemacht', { method: 'POST', leise: true }).catch(() => {}); zeigen(UEBUNG[(UEBUNG.indexOf(u) + 1) % UEBUNG.length]); } }, 'Nächstes Übungsbeispiel')));
  zeigen(UEBUNG[0]);
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Übungsmodus'),
    h('p', {}, 'Hier übst du Gespräche mit erfundenen Betrieben. Es wird nichts gespeichert, niemand wird angerufen und die Zahlen in „Meine Zahlen“ bleiben unverändert.')), wahl);
};
V.eignung = eignungSeite; V.pruefung = pruefungSeite;
V.rolle = rolleSeite; V.einfuehrung = einfuehrungSeite; V.spielregeln = spielregelnSeite; V.verpflichtung = async () => verpflichtungSeite(await api('/api/vertrieb/verpflichtung'), '');
V.willkommen = async () => { const e = await api('/api/vertrieb/einarbeitung');
  const offen = (c) => e.punkte.some(p => p.code === c && !p.erledigt);
  const frueh = offen('vertrag') || offen('iban') ? h('div', { class: 'card' }, h('h2', {}, 'Früh erledigen: Vertrag und Bankverbindung'),
    h('p', { class: 'small muted' }, 'Damit deine Provision später ohne Wartezeit abgerechnet werden kann, brauchst du zwei Dinge. Beides dauert nur ein, zwei Minuten.'),
    h('ul', {}, offen('vertrag') ? h('li', {}, h('a', { href: '#vertrag' }, 'Handelsvertretervertrag'), ': lesen, bestätigen oder bei Markentrix anfordern.') : '', offen('iban') ? h('li', {}, h('a', { href: '#konto' }, 'Bankverbindung'), ': Kontoinhaber und IBAN unter „Mein Konto“ eintragen.') : '')) : '';
  return h('div', { class: 'stack' }, checkKarte(e, false), frueh, await anleitungSeite('vertrieb')); };
{ const heuteOrig = V.heute;
  V.heute = async () => { const [el, e, k, cl, ab] = await Promise.all([heuteOrig(), api('/api/vertrieb/einarbeitung').catch(() => ({ fertig: true })), startKarten().catch(() => ({ oben: '', unten: '' })), closerKarte().catch(() => ''), abwesenheitKarte().catch(() => '')]); return h('div', { class: 'stack' }, k.oben, cl, ab, el, e.fertig ? '' : checkKarte(e, true), k.unten); }; }
const leitfadenSuche = async () => {
  const t = await api('/api/vertrieb/telefonleitfaden-text'), erg = h('div'), q = h('input', { type: 'search', placeholder: 'Im Leitfaden suchen, z. B. „Einwand“ oder „Preis“', 'aria-label': 'Im Leitfaden suchen', maxlength: 80 });
  const suche = () => { const w = q.value.trim().toLowerCase(); if (w.length < 3) { erg.replaceChildren(h('p', { class: 'small muted' }, 'Mindestens drei Buchstaben eingeben.')); return; }
    const treffer = []; for (const s of t.seiten) { const z = s.text.split(/\n+/); z.forEach((l, i) => { if (l.toLowerCase().includes(w)) treffer.push({ seite: s.seite, text: z.slice(Math.max(0, i - 1), i + 2).join(' ') }); }); }
    erg.replaceChildren(treffer.length ? h('div', {}, treffer.slice(0, 30).map(x => h('p', {}, h('b', {}, 'Seite ' + x.seite + ': '), x.text, ' ', h('a', { href: '/api/vertrieb/telefonleitfaden.pdf#page=' + x.seite, target: '_blank', rel: 'noopener' }, 'öffnen')))) : h('p', { class: 'muted' }, 'Nichts gefunden.')); };
  q.addEventListener('input', suche); suche();
  return h('div', { class: 'card' }, h('h2', {}, 'Im Leitfaden suchen'), q, erg);
};
V.leitfaden = async () => {
  const [d, suchKarte] = await Promise.all([api('/api/vertrieb/leitfaden'), leitfadenSuche()]), gl = h('div');
  return h('div', { class: 'stack' }, suchKarte,
    h('div', { class: 'card' }, gl, h('button', { class: 'btn sec', onclick: async () => { try { await api('/api/vertrieb/einarbeitung/leitfaden-gelesen', { method: 'POST' }); melde(gl, 'Notiert, danke. Weiter zum nächsten Schritt …', 'ok'); weiter(); } catch (x) { melde(gl, x.message); } } }, 'Ich habe den Leitfaden gelesen')),
    h('div', { class: 'card' }, h('h2', {}, 'Telefonleitfaden Kaltakquise (PDF)'), h('p', { class: 'small muted' }, 'Der ausführliche Leitfaden von Markentrix zum Ansehen, Ausdrucken und Nachschlagen. Darunter die Kurzfassung mit Einwänden und Antworten.'),
      h('p', {}, h('a', { class: 'btn', href: '/api/vertrieb/telefonleitfaden.pdf', target: '_blank', rel: 'noopener' }, 'Leitfaden öffnen'), ' ', h('a', { class: 'btn sec', href: '/api/vertrieb/telefonleitfaden.pdf', download: 'Markentrix-Telefonleitfaden.pdf' }, 'Herunterladen'))),
    h('div', { class: 'card' }, h('h2', {}, 'Gesprächsleitfaden'), h('p', { class: 'small muted' }, 'Zum Üben und Nachschlagen, nicht zum Ablesen. Bei jedem Lead gibt es zusätzlich einen persönlichen Vorschlag (KI-Entwurf) und, wenn die Branche passt, einen Branchenhinweis.')),
    d.abschnitte.map(a => h('div', { class: 'card' }, h('h2', {}, a.titel), h('ul', {}, a.punkte.map(p => h('li', {}, p))))),
    h('div', { class: 'card' }, h('h2', {}, 'Wenn der Kunde sagt …'), d.einwaende.map(e => h('details', { style: 'margin:8px 0' }, h('summary', {}, h('b', {}, '„' + e.einwand + '“')), h('p', {}, e.antwort)))),
    h('div', { class: 'card' }, h('h2', {}, 'Branchen-Hinweise'), Object.values(d.branchen).map(b => h('details', { style: 'margin:8px 0' }, h('summary', {}, h('b', {}, b.name)), h('ul', {}, b.tipps.map(t => h('li', {}, t)))))));
};

V.rechnungen = rechnungenSeite;

V.vertrag = async () => {
  const d = await api('/api/vertrieb/vertrag'), m = h('div');
  const janein = (name) => h('select', { name }, h('option', { value: '' }, 'bitte wählen'), h('option', { value: 'ja' }, 'ja'), h('option', { value: 'nein' }, 'nein'));
  const form = (z) => {
    const m2 = h('div'), box = () => h('input', { type: 'checkbox', style: 'width:auto' }), zeile = (c, t) => h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-size:14px;margin:6px 0' }, c, t);
    const f = { rechtsform: h('input', { placeholder: 'z. B. Einzelunternehmen', maxlength: 60 }), strasse: h('input', { placeholder: 'Straße, Hausnummer', maxlength: 120 }), ort_anschrift: h('input', { placeholder: 'PLZ, Ort', maxlength: 120 }), steuer: h('input', { placeholder: 'Steuernummer oder USt-IdNr.', maxlength: 60 }),
      gew_seit: h('input', { placeholder: 'Gewerbeanmeldung seit', maxlength: 60 }), gew_amt: h('input', { placeholder: 'beim Gewerbeamt / in der Stadt', maxlength: 100 }) };
    const art = h('select', {}, h('option', { value: '' }, 'bitte wählen'), h('option', { value: 'haupt' }, 'Hauptberuf'), h('option', { value: 'neben' }, 'Nebenberuf'));
    const codes = [['gewerbe', 'Mein Gewerbe ist angemeldet'], ['steuer_erfasst', 'Ich bin steuerlich erfasst'], ['betriebsmittel', 'Ich setze eigene Betriebsmittel ein (Arbeitsplatz, Telefon, Computer)'], ['andere_auftraggeber', 'Ich bin auch für andere Auftraggeber tätig oder darf dies sein'],
      ['versichert', 'Ich bin ausreichend kranken- und pflegeversichert und sorge selbst für meine Altersvorsorge'], ['weisungsfrei', 'Ich bestimme Zeit, Ort und Art meiner Tätigkeit selbst und unterliege keinen Weisungen'], ['statusfeststellung', 'Mir ist das Statusfeststellungsverfahren nach § 7a SGB IV bekannt']];
    const neben = [['nebenberuf', 'Ich übe die Vermittlung neben einem anderen Hauptberuf aus, und meine Haupteinnahmen stammen nicht aus der Vermittlung für Markentrix'], ['arbeitgeber', 'Soweit ich angestellt bin: Mein Arbeitgeber hat zugestimmt oder es ist nicht zustimmungspflichtig'], ['konkurrenz', 'Meine anderweitige Tätigkeit betrifft keine direkt konkurrierenden Leistungen oder ich habe sie Markentrix offengelegt']];
    const hk = Object.fromEntries([...codes, ...neben].map(([c]) => [c, box()])), hp = janein('hp'), ea = janein('ea'), name = h('input', { value: d.name || '', maxlength: 200, autocomplete: 'name' }), ort = h('input', { placeholder: 'Ort', maxlength: 100 }), ok = box();
    const nebenBlock = h('div', { style: 'display:none' }, h('h3', {}, 'Nur bei Nebenberuf'), neben.map(([c, t]) => zeile(hk[c], t)));
    art.addEventListener('change', () => { nebenBlock.style.display = art.value === 'neben' ? '' : 'none'; });
    return h('div', { class: 'card' }, h('h2', {}, 'Handelsvertretervertrag bestätigen'),
      h('p', { class: 'small muted' }, 'Lies den Vertrag in Ruhe, trage deine Angaben ein und bestätige ihn dann hier. Drucken und Einscannen ist nicht nötig. Du bekommst eine Kopie per Mail.'), m2,
      h('p', {}, h('a', { class: 'btn sec', href: '/api/vertrieb/vertrag/' + z.id + '/vorlage.pdf', target: '_blank', rel: 'noopener' }, 'Vertrag lesen (PDF)')),
      h('h3', {}, 'Deine Angaben'), h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Rechtsform'), f.rechtsform), h('div', {}, h('label', {}, 'Straße, Hausnummer'), f.strasse), h('div', {}, h('label', {}, 'PLZ, Ort'), f.ort_anschrift), h('div', {}, h('label', {}, 'Steuernummer / USt-IdNr.'), f.steuer)),
      h('label', {}, 'Tätigkeit'), art,
      h('h3', {}, 'Anlage 3: Angaben zur Selbständigkeit'), codes.map(([c, t]) => zeile(hk[c], t)), f.gew_seit, f.gew_amt,
      h('label', {}, 'Ich beschäftige Hilfspersonen oder Arbeitnehmer'), hp, h('label', {}, 'Markentrix ist voraussichtlich auf Dauer mein einziger Auftraggeber'), ea, nebenBlock,
      h('h3', {}, 'Bestätigung'), h('label', {}, 'Dein Name'), name, h('label', {}, 'Ort'), ort,
      h('label', { style: 'display:flex;gap:8px;align-items:flex-start;color:inherit;font-size:14px;margin-top:12px' }, ok, 'Ich habe den Handelsvertretervertrag samt Anlagen gelesen, meine Angaben sind richtig und ich bestätige den Vertrag verbindlich.'),
      h('p', {}, h('button', { class: 'btn', onclick: async () => { try {
        await api('/api/vertrieb/vertrag/' + z.id + '/bestaetigen', { method: 'POST', body: { name: name.value, ort: ort.value, akzeptiert: ok.checked, angaben: { rechtsform: f.rechtsform.value, strasse: f.strasse.value, ort_anschrift: f.ort_anschrift.value, steuer: f.steuer.value,
          gew_seit: f.gew_seit.value, gew_amt: f.gew_amt.value, steuer_nr: f.steuer.value, beauftragung: art.value, haken: Object.fromEntries(Object.entries(hk).map(([c, x]) => [c, x.checked])), janein: { hilfspersonen: hp.value, einziger_auftraggeber: ea.value } } } }); location.reload(); } catch (x) { melde(m2, x.message); } } }, 'Vertrag bestätigen')));
  };
  const anfordern = !d.dokumente.length && d.erforderlich && !d.bestaetigt_am ? h('div', { class: 'card' }, h('h2', {}, 'Dein Handelsvertretervertrag'),
    d.angefordert_am ? h('p', {}, 'Du hast den Vertrag am ' + datum(d.angefordert_am) + ' angefordert. Markentrix stellt ihn bereit, sobald er fertig ist. Er erscheint dann hier, und du bekommst eine Mail.')
      : [h('p', {}, 'Der Vertrag ist noch nicht für dich bereitgestellt. Markentrix erstellt ihn mit deinen Angaben und schickt ihn dir. Wenn du ihn schneller brauchst, kannst du ihn hier anfordern.'),
        h('p', {}, h('button', { class: 'btn', type: 'button', onclick: async (e) => { e.target.disabled = true; try { await api('/api/vertrieb/vertrag/anfordern', { method: 'POST' }); toast('Angefordert. Markentrix kümmert sich darum.', 'ok'); location.reload(); } catch (x) { melde(m, x.message); e.target.disabled = false; } } }, 'Vertrag anfordern'))]) : '';
  return h('div', { class: 'stack' }, m, anfordern, d.dokumente.filter(z => z.offen).map(form),
    h('div', { class: 'card' }, h('h2', {}, 'Mein Handelsvertretervertrag'),
      tabelle([['Bestätigt am', z => z.unterschrieben_am ? datum(z.unterschrieben_am) : 'noch offen'], ['Weg', z => z.online_am ? 'online im Portal' : z.hat_datei ? 'unterschrieben abgelegt' : 'wartet auf dich'],
        ['', z => z.hat_datei ? h('a', { class: 'btn sec small', href: '/api/vertrieb/vertrag/' + z.id + '/datei', target: '_blank', rel: 'noopener' }, 'Vertrag ansehen') : '']], d.dokumente.filter(z => !z.offen), d.dokumente.some(z => z.offen) ? 'Noch nicht bestätigt. Das Formular steht oben.' : 'Markentrix hat dir noch keinen Vertrag bereitgestellt. Er kommt per Mail und liegt dann hier.')));
};

V.angebote = async () => {
  const d = await api('/api/vertrieb/angebotsanfragen');
  const TXT = { angefragt: 'Angefragt', in_pruefung: 'In Prüfung', angebot_raus: 'Angebot ist raus', angenommen: 'Angenommen', abgelehnt: 'Abgelehnt' };
  return h('div', { class: 'card' }, h('h2', {}, 'Angebote'), h('p', { class: 'small muted' }, 'Ein Angebot startest du im jeweiligen Lead: Du fragst es bei Markentrix an („Angebot anfragen“) oder erstellst es selbst, sofern das für dich freigeschaltet ist. Hier siehst du, wie weit es ist.'),
    tabelle([['Firma', z => h('a', { href: '#lead/' + z.lead_id }, z.firma)], ['Paket', z => z.paket || 'offen'], ['Status', z => h('span', { class: 'pill ' + (['angenommen', 'angebot_raus'].includes(z.status) ? 'ok' : z.status === 'abgelehnt' ? 'bad' : 'warn') }, TXT[z.status])], ['Hinweis von Markentrix', z => z.admin_notiz || ''], ['Stand', z => datum(z.geaendert_am)]], d, 'Noch keine Anfragen.'));
};

V.kunden = async () => h('div', { class: 'card' }, h('h2', {}, 'Meine Kunden'),
  h('p', { class: 'small muted' }, 'Verdient: was bisher für dich berechnet wurde. „Voraussichtlich“ ist eine Schätzung je Monat im ersten Vertragsjahr aus der freigegebenen Provisionsregel; maßgeblich ist die Abrechnung.'),
  tabelle([['Nr.', z => z.kundennummer], ['Firma', z => z.firma], ['Paket', z => z.paket || '–'], ['Meine Rolle', z => z.rolle], ['Status', z => pill(z.status)], ['Bisher verdient', z => euro(z.verdient_cent)], ['Voraussichtlich pro Monat', z => z.erwartet_monat_cent === null || z.erwartet_monat_cent === undefined ? '–' : euro(z.erwartet_monat_cent)], ['Seit', z => datum(z.erstellt_am)]], start.kunden, 'Noch keine Kunden zugeordnet.'));

V.provisionen = async () => {
  const [d, regeln, frei] = await Promise.all([api('/api/vertrieb/provisionen'), api('/api/vertrieb/provisionsregeln').catch(() => []), api('/api/vertrieb/abrechnungen').catch(() => [])]);
  const freiMonate = new Set(frei.map(f => String(f.monat).slice(0, 7)));
  const team = await api('/api/vertrieb/team', { leise: true }).catch(() => null);
  const teamKarte = team ? h('div', { class: 'card' }, h('h2', {}, 'Mein Team'),
    h('p', { class: 'small muted' }, 'Von dir angeworbene Vertriebler. ' + (team.leiter_aktiv ? 'Dein Aufschlag: ' + String(team.leiter_prozent).replace('.', ',') + ' % auf deren Abschlüsse, von Markentrix gezahlt. Bisher berechnet: ' + euro(team.leiter_provision_cent) + '.' : 'Der Leiter-Aufschlag ist noch nicht eingeschaltet.')),
    tabelle([['Name', z => z.name], ['Rolle', z => ({ setter: 'Setter', closer: 'Closer', beides: 'Setter und Closer', leiter: 'Leiter' })[z.unterrolle] || z.unterrolle], ['Offene Leads', z => z.offene_leads], ['Kunden', z => z.kunden]], team.mitglieder, 'Noch niemand angeworben.')) : '';
  const nachMonat = {};
  d.filter(z => z.status !== 'storniert').forEach(z => { const k = String(z.monat).slice(0, 7); nachMonat[k] = (nachMonat[k] || 0) + z.betrag_cent; });
  const ARTEN = { laufend: 'Laufend', verlaengerung: 'Verlängerung', volumen: 'Volumen', nachlauf: 'Nachlauf', abloese: 'Ablöse' };
  const eigen = await api('/api/vertrieb/mein-provisionssatz', { leise: true }).catch(() => null);
  const eigenHinweis = eigen && eigen.persoenlich ? h('p', { class: 'msg info' }, 'Für dich gilt ein persönlicher Satz: ' + String(eigen.j1 ?? '–').replace('.', ',') + ' % in den Vertragsmonaten 1 bis 12 und ' + String(eigen.j2 ?? '–').replace('.', ',') + ' % in den Monaten 13 bis 24. Die Tabelle unten zeigt die Standardregel. Verbindlich ist die Abrechnung.') : '';
  const regelKarte = regeln.length ? h('div', { class: 'card' }, h('h2', {}, 'So wird deine Provision berechnet'), eigenHinweis,
    h('p', { class: 'small muted' }, 'Nur zur Information. Die Sätze legt Markentrix fest; maßgeblich ist dein Vertrag.'),
    tabelle([['Regel', r => r.name], ['Art', r => ARTEN[r.art] || r.art], ['Vertragsmonat', r => r.bis_monat ? r.von_monat + ' bis ' + r.bis_monat : 'ab ' + r.von_monat], ['Satz', r => String(Number(r.prozent)).replace('.', ',') + ' %']], regeln, '')) : '';
  return h('div', { class: 'stack' }, provisionsKopf(d), teamKarte, regelKarte,
    h('div', { class: 'card' }, h('h2', {}, 'Pro Monat'), tabelle([['Monat', z => z[0]], ['Summe', z => euro(z[1])], ['Abrechnung', z => freiMonate.has(z[0]) ? h('a', { href: '/api/vertrieb/abrechnung/' + z[0], target: '_blank', rel: 'noopener' }, 'PDF') : h('span', { class: 'small muted' }, 'in Prüfung')]], Object.entries(nachMonat), 'Noch keine Provisionen.')),
    h('div', { class: 'card' }, h('h2', {}, 'Einzelposten'), tabelle([['Monat', z => String(z.monat).slice(0, 7)], ['Kunde', z => z.kundennummer + ' ' + z.firma], ['Art', z => ({ laufend: 'Laufend', verlaengerung: 'Verlängerung', rueckbuchung: 'Rückbuchung', leiter: 'Leiter-Aufschlag' })[z.art] || z.art], ['Vertragsmonat', z => z.vertragsmonat || '–'], ['Basis', z => euro(z.basis_cent)], ['%', z => z.prozent], ['Betrag', z => euro(z.betrag_cent)], ['Status', z => pill(z.status)]], d, 'Noch keine Provisionen.')));
};

const LEAD_STATUS = ['neu', 'kontaktiert', 'antwort', 'termin', 'angebot', 'gewonnen', 'verloren', 'tot'];

/** Verkleinert ein Foto auf höchstens 1600 Pixel und gibt es als JPEG (Base64) zurück. */
async function fotoVorbereiten(datei) {
  const bmp = await createImageBitmap(datei);
  const f = Math.min(1, 1600 / Math.max(bmp.width, bmp.height)), c = document.createElement('canvas');
  c.width = Math.round(bmp.width * f); c.height = Math.round(bmp.height * f);
  /** @type {CanvasRenderingContext2D} */ (c.getContext('2d')).drawImage(bmp, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', 0.85).split(',')[1];
}


/** Schnell anlegen: Nummer eintippen oder einfügen, Firma dazu, Ort kommt als Vorschlag aus der Vorwahl. Dubletten und Sperrliste prüft der Server wie beim normalen Anlegen. */
function schnellAnlegen() {
  const m = h('div'), tel = h('input', { type: 'tel', inputmode: 'tel', autocomplete: 'off', placeholder: 'Telefonnummer', 'aria-label': 'Telefonnummer' }), firma = h('input', { placeholder: 'Firma', 'aria-label': 'Firma', autocomplete: 'off' }), ort = h('input', { placeholder: 'Ort', 'aria-label': 'Ort', autocomplete: 'off' });
  const hinweis = h('p', { class: 'small muted' });
  let ortVorschlag = '';
  const vorschlag = () => { const o = ortZurVorwahl(tel.value); if (o && (!ort.value || ort.value === ortVorschlag)) { ort.value = o; ortVorschlag = o; hinweis.textContent = 'Ort „' + o + '“ aus der Vorwahl vorgeschlagen. Bitte prüfen.'; } else if (!o) hinweis.textContent = ''; };
  tel.oninput = vorschlag;
  const einfuegen = h('button', { type: 'button', class: 'btn sec', onclick: async () => {
    try { const t = await navigator.clipboard.readText(), r = ausText(t); if (!r.telefon && !r.firma) { melde(m, 'In der Zwischenablage steht keine Telefonnummer.', 'info'); return; } if (r.telefon) tel.value = r.telefon; if (r.firma && !firma.value) firma.value = r.firma; vorschlag(); melde(m, ''); } catch { melde(m, 'Die Zwischenablage ist nicht freigegeben. Bitte die Nummer eintippen oder einfügen.', 'info'); } } }, '📋 Aus Zwischenablage');
  const los = h('button', { class: 'btn', onclick: async (e) => {
    if (nummerBereinigen(tel.value).length < 6) { melde(m, 'Bitte eine Telefonnummer eintragen.'); return; }
    if (!firma.value.trim()) { melde(m, 'Bitte den Namen der Firma eintragen.'); return; }
    const b = /** @type {HTMLButtonElement} */ (e.target); b.disabled = true;
    try { const r = await api('/api/vertrieb/leads', { method: 'POST', body: { firma: firma.value.trim(), telefon: tel.value.trim(), ort: ort.value.trim() || undefined } }); vibriere(20); dlg.zu(); location.hash = '#lead/' + r.id; }
    catch (x) { melde(m, x.message); b.disabled = false; } } }, 'Lead anlegen');
  const dlg = dialog('Schnell anlegen', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Nur Kontakte eintragen, bei denen eine geschäftliche Ansprache zulässig ist. Weitere Angaben ergänzt du danach im Lead.'), m,
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, h('div', { class: 'grow' }, tel), einfuegen), firma, ort, hinweis, h('div', { class: 'row' }, los)));
  setTimeout(() => tel.focus(), 80);
}

V.leads = async () => {
  const P = new URLSearchParams(location.hash.split('?')[1] || ''), g = (k) => P.get(k) || '';
  const d = await api('/api/vertrieb/leadsuche?' + P.toString()), m = h('div');
  const setze = (k, w) => { const n = new URLSearchParams(P); if (k !== 'seite') n.delete('seite'); if (w) n.set(k, w); else n.delete(k); const t = n.toString(); location.hash = '#leads' + (t ? '?' + t : ''); };
  const f = /** @type {HTMLFormElement} */ (h('form', { onsubmit: async (e) => { e.preventDefault(); const o = formular(e.target); Object.keys(o).forEach(k => { if (o[k] === '') delete o[k]; });
    try { await api('/api/vertrieb/leads', { method: 'POST', body: o }); location.reload(); } catch (x) { melde(m, x.message); } } },
    h('div', { class: 'form2' }, feld('Firma *', 'firma', { required: true }), feld('Ansprechpartner', 'ansprechpartner'), feld('E-Mail', 'email'), feld('Telefon', 'telefon'), feld('Branche', 'branche'), feld('PLZ', 'plz'), feld('Ort', 'ort'), feld('Website', 'website')),
    h('label', {}, 'Notiz'), h('textarea', { name: 'notiz', rows: 2 }), h('p', {}, h('button', { class: 'btn' }, 'Lead speichern'))));
  const datei = /** @type {HTMLInputElement} */ (h('input', { type: 'file', accept: 'image/*', hidden: true, 'aria-label': 'Foto wählen' }));
  datei.onchange = async () => {
    const bild = datei.files && datei.files[0]; if (!bild) return;
    melde(m, 'Das Foto wird gelesen …', 'info');
    try {
      const r = await api('/api/vertrieb/leads/foto', { method: 'POST', body: { typ: 'image/jpeg', daten: await fotoVorbereiten(bild) } });
      for (const [k, w] of Object.entries(r.felder)) { const feldEl = /** @type {HTMLInputElement|undefined} */ (f.elements.namedItem(k)); if (feldEl && w) feldEl.value = /** @type {string} */ (w); }
      melde(m, r.hinweis, 'ok'); f.scrollIntoView({ behavior: 'smooth' });
    } catch (x) { melde(m, x.message); }
    datei.value = '';
  };
  const tabs = h('div', { class: 'tabs' }, h('button', { class: !g('status') && !g('faellig') && !g('temperatur') ? 'on' : '', onclick: () => location.hash = '#leads' }, 'Alle (' + Object.values(d.zaehler).reduce((a, b) => a + b, 0) + ')'),
    d.faellig ? h('button', { class: g('faellig') ? 'on' : '', onclick: () => setze('faellig', g('faellig') ? '' : '1') }, mitSymbol('uhr', 'Fällig (' + d.faellig + ')', 16)) : '',
    h('button', { class: g('temperatur') === 'heiss' ? 'on' : '', onclick: () => setze('temperatur', g('temperatur') === 'heiss' ? '' : 'heiss') }, mitSymbol('flamme', 'HOT', 16)),
    LEAD_STATUS.filter(s => d.zaehler[s]).map(s => h('button', { class: g('status') === s ? 'on' : '', onclick: () => setze('status', g('status') === s ? '' : s) }, s.replace(/_/g, ' ') + ' (' + d.zaehler[s] + ')')));
  const suche = h('input', { type: 'search', placeholder: 'Suchen: Firma, Ort, Ansprechpartner, Telefon, E-Mail …', value: g('q'), 'aria-label': 'Leads durchsuchen', onkeydown: (e) => { if (e.key === 'Enter') setze('q', e.target.value.trim()); } });
  const gespraechSpalte = (z) => { const wer = z.als_closer ? (z.setter_name ? 'von ' + z.setter_name : '') : (z.closer_name ? 'bei ' + z.closer_name : ''); const t = z.termin_am ? zeit(z.termin_am) : ''; return [wer, t].filter(Boolean).join(' · ') || '–'; };
  const tel = (z) => z.telefon ? h('a', { href: 'tel:' + String(z.telefon).replace(/[^+\d]/g, ''), 'data-lead': z.id, 'data-firma': z.firma }, z.telefon) : '–';
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('div', { class: 'row', style: 'align-items:center' }, h('h2', { class: 'grow' }, 'Meine Leads'), h('button', { class: 'btn small', onclick: schnellAnlegen }, mitSymbol('blitz', 'Schnell anlegen'))),
    h('div', { class: 'row', style: 'gap:8px;margin-bottom:8px' }, h('div', { class: 'grow' }, suche), h('button', { class: 'btn small', onclick: () => setze('q', suche.value.trim()) }, 'Suchen'),
      g('q') || g('status') || g('faellig') || g('temperatur') ? h('button', { class: 'btn sec small', onclick: () => { location.hash = '#leads'; } }, 'Zurücksetzen') : ''),
    tabs, h('p', { class: 'small muted' }, d.gesamt + (d.gesamt === 1 ? ' Lead' : ' Leads') + (g('q') ? ' zu „' + g('q') + '“' : '')),
    tabelle([['Firma', z => h('a', { href: '#lead/' + z.id }, z.firma)], ['Telefon', tel], ['Ort', z => z.ort], ['Branche', z => z.branche], ['Gespräch', gespraechSpalte], ['Status', z => pill(z.status)], ['Einstufung', z => ({ kalt: '❄ Cold', warm: '☀ Warm', heiss: '🔥 HOT' })[z.temperatur] || ''], ['Wiedervorlage', z => z.wiedervorlage_am ? datum(z.wiedervorlage_am) : ''], ['Zuletzt kontaktiert', z => z.letzter_kontakt_am ? datum(z.letzter_kontakt_am) : '–'], ['Angelegt', z => datum(z.erstellt_am)]], d.leads, 'Keine Leads gefunden.'),
    d.seiten > 1 ? h('div', { class: 'row', style: 'margin-top:8px;align-items:center;gap:8px' },
      d.seite > 1 ? h('button', { class: 'btn sec small', onclick: () => setze('seite', d.seite > 2 ? String(d.seite - 1) : '') }, '← Zurück') : '', h('span', { class: 'small muted' }, 'Seite ' + d.seite + ' von ' + d.seiten),
      d.seite < d.seiten ? h('button', { class: 'btn sec small', onclick: () => setze('seite', String(d.seite + 1)) }, 'Weiter →') : '') : ''),
    h('div', { class: 'card' }, h('h2', {}, 'Neuer Lead'), h('p', { class: 'small muted' }, 'Bitte nur Kontakte eintragen, bei denen eine geschäftliche Ansprache zulässig ist.'),
      h('p', {}, h('button', { class: 'btn sec', type: 'button', onclick: () => datei.click() }, mitSymbol('kamera', 'Foto aufnehmen oder wählen')), datei, h('span', { class: 'small muted' }, ' Visitenkarte, Firmenschild oder Fahrzeug: Die Felder werden vorausgefüllt, du prüfst und speicherst. Das Foto wird nicht gespeichert.')), m, f));
};

const modus = anrufModus({ schluessel: 'mk-anrufmodus', url: '/api/vertrieb/naechster', leadHash: '#lead/', heimHash: '#heute',
  fortschritt: async () => { const z = await api('/api/vertrieb/zahlen', { leise: true }); return { ist: z.anrufe_heute, ziel: tagesZiel(z.wochenziel) }; },
  ohneModus: async (aktuell) => { const d = await api('/api/vertrieb/heute'); const n = [...d.wiedervorlagen, ...d.heiss, ...d.neu].find(x => x.id !== aktuell); return n ? n.id : null; } });
const naechsterLead = modus.naechster, anrufModusKarte = (m) => modus.karte(m), modusLeiste = modus.leiste;

function branchenKarte(lid) {
  const k = h('div');
  api('/api/vertrieb/leads/' + lid + '/branchenhinweis', { leise: true }).then(r => {
    if (r && r.tipps) k.replaceChildren(h('div', { class: 'card' }, h('h2', {}, 'Branchenhinweis: ' + r.name), h('ul', {}, r.tipps.map(t => h('li', {}, t))), h('p', { class: 'small' }, h('a', { href: '#leitfaden' }, 'Ganzen Leitfaden öffnen'))));
  }).catch(() => {});
  return k;
}

/** Angebot direkt senden (nur zu Katalogpreisen) und Preisänderung anfragen. Erscheint nur, wenn der Admin es erlaubt hat. */
function direktAngebotKarte(lid, l) {
  const k = h('div', { class: 'card' }), m = h('div');
  const TXT = { offen: ['Wartet auf Freigabe', 'warn'], genehmigt: ['Freigegeben', 'ok'], abgelehnt: ['Abgelehnt', 'bad'] };
  const preis = (o) => [['einrichtung_cent', 'Einrichtung'], ['monatlich_cent', 'monatlich'], ['projekt_cent', 'Projekt']].filter(([x]) => o && o[x]).map(([x, n]) => euro(o[x]) + ' ' + n).join(' + ') || '–';
  const laden = async () => {
    const st = await api('/api/vertrieb/leads/' + lid + '/angebot-start');
    if (!st.erlaubt) { k.replaceChildren(); return; }
    const anf = await api('/api/vertrieb/leads/' + lid + '/preisanfragen');
    const boxen = st.pakete.map(p => ({ p, cb: h('input', { type: 'checkbox', style: 'width:auto', disabled: !!p.grund, 'aria-label': p.name })}));
    const gueltig = h('select', { 'aria-label': 'Gültig für' }, [[14, '14 Tage'], [30, '30 Tage'], [60, '60 Tage']].map(([w, t]) => h('option', { value: w, selected: w === 30 }, t)));
    const senden = h('button', { class: 'btn', onclick: async (e) => {
      const codes = boxen.filter(b => b.cb.checked).map(b => b.p.code);
      if (!codes.length) { melde(m, 'Bitte mindestens ein Paket wählen.'); return; }
      if (!confirm('Angebot jetzt an ' + st.email + ' senden? Es gelten die Katalogpreise.')) return;
      e.target.disabled = true;
      try { const r = await api('/api/vertrieb/leads/' + lid + '/angebot-senden', { method: 'POST', body: { paket_codes: codes, gueltig_tage: Number(gueltig.value) } }); melde(m, r.gesendet ? 'Angebot ' + r.nummer + ' ist raus.' : 'Nicht gesendet: ' + r.grund, r.gesendet ? 'ok' : 'err'); if (r.gesendet) setTimeout(() => location.reload(), 1200); else e.target.disabled = false; }
      catch (x) { melde(m, x.message); e.target.disabled = false; }
    } }, 'Angebot senden');
    // Preisanfrage
    const mit = st.pakete.filter(p => !p.grund || /Ab/.test(p.grund));
    const pw = h('select', { 'aria-label': 'Paket für die Preisanfrage' }, mit.map(p => h('option', { value: p.code }, p.name + ' (' + preis(p) + ')')));
    const prozent = h('input', { inputmode: 'decimal', placeholder: 'z. B. 10', style: 'width:90px', 'aria-label': 'Nachlass in Prozent' });
    const bg = h('textarea', { rows: 2, maxlength: 1000, 'aria-label': 'Begründung', placeholder: 'Warum soll der Preis anders sein? (mindestens 10 Zeichen)' });
    const anfragen = h('button', { class: 'btn sec', onclick: async (e) => {
      const n = parseFloat(String(prozent.value).replace(',', '.'));
      if (!(n > 0 && n <= 100)) { melde(m, 'Bitte einen Nachlass in Prozent eintragen (zum Beispiel 10).'); return; }
      e.target.disabled = true;
      try { await api('/api/vertrieb/leads/' + lid + '/preisanfrage', { method: 'POST', body: { paket_code: pw.value, nachlass_prozent: n, begruendung: bg.value } }); await laden(); melde(m, 'Die Preisanfrage ist bei Markentrix. Du bekommst Bescheid, sobald entschieden ist.', 'ok'); }
      catch (x) { melde(m, x.message); e.target.disabled = false; }
    } }, 'Preisänderung anfragen');
    k.replaceChildren(h('h2', {}, 'Angebot senden'),
      h('p', { class: 'small muted' }, 'Zu den offiziellen Katalogpreisen. Das Angebot geht per Mail an ' + (st.email || '(keine Adresse hinterlegt)') + '. Preise kannst du hier nicht ändern. Für einen anderen Preis stellst du unten eine Preisanfrage.'), m,
      st.lead_gesperrt ? h('p', { class: 'small muted' }, 'Für diesen Lead ist kein Angebot mehr möglich.')
        : !st.email ? h('p', { class: 'small muted' }, 'Bitte zuerst eine E-Mail-Adresse beim Lead eintragen.')
          : h('div', {}, boxen.map(({ p, cb }) => h('label', { style: 'display:flex;gap:8px;align-items:center;margin:4px 0' }, cb, h('span', {}, h('b', {}, p.name), ' ', h('span', { class: 'small muted' }, p.grund ? p.grund : preis(p))))),
            h('label', {}, 'Gültig für'), gueltig, h('p', {}, senden),
            h('h3', {}, 'Anderer Preis?'), st.preisanfrage_offen ? h('p', { class: 'small muted' }, 'Es wartet bereits eine Preisanfrage auf Freigabe.')
              : mit.length ? h('div', {}, h('label', {}, 'Paket'), pw, h('label', {}, 'Nachlass in Prozent'), prozent, h('label', {}, 'Begründung'), bg, h('p', {}, anfragen)) : ''),
      anf.length ? h('ul', {}, anf.map(a => h('li', {}, h('span', { class: 'pill ' + TXT[a.status][1] }, TXT[a.status][0]), ' ' + a.paket + ': ' + preis(a.katalog) + ' → ' + preis(a.freigegeben || a.wunsch) + (a.admin_notiz ? ' · ' + a.admin_notiz : '')))) : '');
  };
  laden().catch(x => k.replaceChildren(h('h2', {}, 'Angebot senden'), h('div', { class: 'msg err' }, x.message)));
  return k;
}

function angebotKarte(lid, l) {
  const k = h('div', { class: 'card' }), m = h('div');
  const TXT = { angefragt: 'Angefragt', in_pruefung: 'In Prüfung', angebot_raus: 'Angebot ist raus', angenommen: 'Angenommen', abgelehnt: 'Abgelehnt' };
  const laden = async () => {
    const [pk, liste] = await Promise.all([api('/api/vertrieb/pakete'), api('/api/vertrieb/leads/' + lid + '/angebotsanfragen')]);
    const offen = liste.some(a => ['angefragt', 'in_pruefung'].includes(a.status));
    const paket = h('select', { name: 'paket_code', 'aria-label': 'Paket' }, h('option', { value: '' }, 'Noch offen, Markentrix berät'), pk.map(p => h('option', { value: p.code }, p.name)));
    const notiz = h('textarea', { rows: 2, maxlength: 1500, 'aria-label': 'Notiz für Markentrix', placeholder: 'Was hat der Kunde gesagt? Besonderheiten, Wunschtermin …' });
    k.replaceChildren(h('h2', {}, 'Angebot anfragen'),
      liste.length ? h('ul', {}, liste.map(a => h('li', {}, h('span', { class: 'pill ' + (['angenommen', 'angebot_raus'].includes(a.status) ? 'ok' : a.status === 'abgelehnt' ? 'bad' : 'warn') }, TXT[a.status]), ' ' + (a.paket || 'Paket offen') + ' · ' + datum(a.erstellt_am) + (a.admin_notiz ? ' · ' + a.admin_notiz : '')))) : '',
      m,
      ['gewonnen', 'verloren', 'gesperrt', 'consent_ausstehend'].includes(l.status) ? h('p', { class: 'small muted' }, 'Für diesen Lead ist keine Anfrage mehr möglich.')
        : offen ? h('p', { class: 'small muted' }, 'Es läuft bereits eine Anfrage. Markentrix meldet sich, sobald sich der Status ändert.')
          : h('div', {}, h('label', {}, 'Paket'), paket, h('label', {}, 'Notiz'), notiz, h('p', {}, h('button', { class: 'btn', onclick: async () => {
            try { await api('/api/vertrieb/leads/' + lid + '/angebotsanfrage', { method: 'POST', body: { paket_code: paket.value || null, notiz: notiz.value || null } }); await laden(); melde(m, 'Anfrage ist bei Markentrix angekommen.', 'ok'); } catch (x) { melde(m, x.message); }
          } }, 'Angebot anfragen'))));
  };
  laden().catch(x => k.replaceChildren(h('h2', {}, 'Angebot anfragen'), h('div', { class: 'msg err' }, x.message)));
  return k;
}

function nachgespraechKarte(lid) {
  const m = h('div');
  const oeffnen = async () => {
    try {
      const r = await api('/api/vertrieb/leads/' + lid + '/nachgespraech');
      const betreff = h('input', { value: r.betreff, 'aria-label': 'Betreff' }), text = h('textarea', { rows: 10, 'aria-label': 'Text' }, r.text);
      text.value = r.text;
      const d = dialog('Mail nach dem Gespräch', h('div', {}, h('p', { class: 'small muted' }, 'Entwurf zum Anpassen. Das Portal verschickt nichts: „In Mail-Programm öffnen“ startet dein eigenes Mailprogramm.'),
        h('label', {}, 'An'), h('input', { value: r.an || '', readonly: true, 'aria-label': 'Empfänger' }), h('label', {}, 'Betreff'), betreff, h('label', {}, 'Text'), text,
        h('p', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
          r.an ? h('a', { class: 'btn', href: 'mailto:' + encodeURIComponent(r.an) + '?subject=' + encodeURIComponent(betreff.value) + '&body=' + encodeURIComponent(text.value), onclick: (e) => { e.currentTarget.href = 'mailto:' + encodeURIComponent(r.an) + '?subject=' + encodeURIComponent(betreff.value) + '&body=' + encodeURIComponent(text.value); } }, 'In Mail-Programm öffnen') : h('span', { class: 'small muted' }, 'Keine E-Mail-Adresse beim Lead hinterlegt.'),
          h('button', { class: 'btn sec', onclick: async () => { try { await navigator.clipboard.writeText(betreff.value + '\n\n' + text.value); melde(m, 'Kopiert.', 'ok'); } catch { text.select(); } } }, 'Text kopieren'))), true);
      void d;
    } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Nach dem Gespräch'), h('p', { class: 'small muted' }, 'Kurze Dankes-Mail mit Zusammenfassung als Entwurf.'), m, h('button', { class: 'btn sec', onclick: oeffnen }, 'Mail-Entwurf öffnen'));
}

const GRUNDLAGEN = { anfrage: 'Hat selbst angefragt', einwilligung: 'Hat zugestimmt', b2b_mutmasslich: 'Firmenkontakt (mutmaßliches Interesse)', empfehlung: 'Empfehlung', bestandskontakt: 'Bestandskontakt' };

/** Kontaktdaten mit Anruf-/Mail-Links, Ansprache-Grundlage und Bearbeiten. */
function datenKarte(lid, l, d, m) {
  const zeigen = h('div'), felder = [['ansprechpartner', 'Ansprechpartner'], ['email', 'E-Mail'], ['telefon', 'Telefon'], ['website', 'Website'], ['branche', 'Branche'], ['plz', 'PLZ'], ['ort', 'Ort']];
  const ansicht = () => {
    zeigen.replaceChildren(leadDatenAnsicht(l),
    h('p', { class: 'small' }, 'Grundlage der Ansprache: ', h('b', {}, GRUNDLAGEN[l.ansprache_grundlage] || 'nicht festgehalten'), !l.ansprache_grundlage ? ' – bitte ergänzen' : ''),
    l.website_check ? h('p', { class: 'small muted' }, 'Website-Check liegt vor, im Gespräch nutzbar.') : '',
    d.anrufzeit ? h('p', { class: 'small' }, d.anrufzeit.text) : '',
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, h('button', { class: 'btn sec small', onclick: bearbeiten }, 'Daten ergänzen'), bestaetigungKnopf('/api/vertrieb', lid, l, d.termin, start && start.partner ? start.partner.name : '')));
  };
  const bearbeiten = () => {
    const f = h('form', { class: 'form2', onsubmit: async (e) => { e.preventDefault(); try { const o = formular(e.target); Object.keys(o).forEach(k => { if (o[k] === '') o[k] = null; }); Object.assign(l, await api('/api/vertrieb/leads/' + lid, { method: 'PATCH', body: o }).then(r => r.lead || o)); ansicht(); } catch (x) { melde(m, x.message); } } },
      felder.map(([k, t]) => h('div', {}, h('label', {}, t), h('input', { name: k, value: l[k] || '' }))),
      h('div', {}, h('label', {}, 'Grundlage der Ansprache'), h('select', { name: 'ansprache_grundlage' }, h('option', { value: '' }, 'bitte wählen'), Object.entries(GRUNDLAGEN).filter(([c]) => c !== 'anfrage' || l.ansprache_grundlage === 'anfrage').map(([c, t]) => h('option', { value: c, selected: c === l.ansprache_grundlage }, t)))),
      h('div', {}, h('label', {}, ' '), h('button', { class: 'btn' }, 'Speichern')));
    zeigen.replaceChildren(f);
  };
  ansicht();
  return h('div', { class: 'card' }, zeigen);
}

/** Erstgespräch direkt buchen: Zustimmung, Tag wählen, Uhrzeit antippen. Der Buchungslink liegt unter „Anderer Weg“. */
function terminKarte(lid, opt = {}) {
  const m = h('div'), box = h('div', { class: 'stack' });
  const laden = async () => {
    try {
      // Setter: ohne die drei Pflichtfragen (Verlust, Wert, Entscheidung) kein Termin, sonst fehlt dem Closer das Nötigste
      const bg = await api('/api/vertrieb/leads/' + lid + '/gespraechsbogen', { leise: true }).catch(() => null);
      if (bg && bg.pflicht_aktiv && (bg.fehlt || []).length) {
        box.replaceChildren(h('div', { class: 'msg warn' }, 'Vor dem Termin bitte noch beantworten: ' + bg.fehlt.join(', ') + '. So hat der Closer alles, was er zum Abschluss braucht.'),
          opt.zuFragen ? h('p', {}, h('button', { class: 'btn', type: 'button', onclick: opt.zuFragen }, 'Zu den Fragen')) : '');
        return;
      }
      const [s, b] = await Promise.all([api('/api/vertrieb/leads/' + lid + '/slots'), api('/api/vertrieb/buchungslink')]);
      const zust = h('input', { type: 'checkbox', id: 'tz', style: 'width:auto' });
      const buchen = async (x) => {
        if (!zust.checked) { melde(m, 'Bitte erst bestätigen, dass der Kunde dem Termin zugestimmt hat.'); zust.focus(); return; }
        try { await api('/api/vertrieb/leads/' + lid + '/termin', { method: 'POST', body: { start: x.start, zugestimmt: true } }); if (opt.nach) { toast('Termin gebucht.', 'ok'); opt.nach(); } else location.reload(); } catch (e) { melde(m, e.message); }
      };
      const tage = (s.tage || []).slice(0, 7); let sel = 0;
      const kurz = (t) => new Date(t.datum + 'T12:00:00').toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'numeric' });
      const lang = (t) => new Date(t.datum + 'T12:00:00').toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
      const leiste = h('div', { class: 'tagleiste', role: 'group', 'aria-label': 'Tag wählen' }), zeiten = h('div', { class: 'zeitenraster' }), tagName = h('p', { class: 'small muted', style: 'margin:0' });
      const zeichne = () => {
        leiste.replaceChildren(...tage.map((t, i) => h('button', { type: 'button', class: i === sel ? 'on' : '', 'aria-pressed': String(i === sel), onclick: () => { sel = i; zeichne(); } }, kurz(t))));
        tagName.textContent = lang(tage[sel]);
        zeiten.replaceChildren(...tage[sel].slots.map(x => h('button', { type: 'button', class: 'btn sec zeit', onclick: () => buchen(x) }, x.uhr)));
      };
      const kopf = [];
      if (s.email_ok === false) kopf.push(h('div', { class: 'msg err', role: 'alert' }, 'Für diesen Lead fehlt die E-Mail-Adresse. Bitte erst unter „Daten ergänzen“ eintragen, sonst kann keine Bestätigung mit Kalendereinladung gehen.'));
      kopf.push(h('label', { class: 'zustimmung' }, zust, h('span', {}, 'Der Kunde hat dem Termin am Telefon zugestimmt')));
      if (tage.length) { zeichne(); kopf.push(leiste, tagName, zeiten); } else kopf.push(h('p', { class: 'muted' }, s.aktiv ? 'Aktuell keine freien Zeiten.' : 'Terminbuchung ist nicht eingerichtet.'));
      if (b.link) kopf.push(h('details', {}, h('summary', { class: 'small muted' }, 'Anderer Weg: Buchungslink'), h('p', {}, h('button', { type: 'button', class: 'btn sec small', onclick: async () => { try { await navigator.clipboard.writeText(b.link); melde(m, 'Link kopiert.', 'ok'); } catch { melde(m, b.link, 'info'); } } }, 'Buchungslink kopieren'))));
      box.replaceChildren(...kopf);
    } catch (x) { melde(m, x.message); }
  };
  const karte = h('div', { class: 'card' }, h('h2', {}, 'Erstgespräch buchen'), m, box, opt.auto ? '' : h('button', { class: 'btn sec', onclick: laden }, 'Freie Zeiten zeigen'));
  if (opt.auto) setTimeout(laden, 0);
  return karte;
}

async function leadDetail(lid) {
  try { if (sessionStorage.getItem('mk-zum-angebot') === lid) leadReiterSetzen(lid, 'angebot'); } catch { /* egal */ }
  setTimeout(() => {   // kommt der Vertriebler aus dem Anruf-Dialog („Angebot für diesen Lead“), gleich zum Angebotsbereich springen
    let z = null; try { z = sessionStorage.getItem('mk-zum-angebot'); sessionStorage.removeItem('mk-zum-angebot'); } catch { /* egal */ }
    const ziel = z === lid ? document.getElementById('angebotbereich') : null;
    if (ziel) ziel.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 1200);
  const d = await api('/api/vertrieb/leads/' + lid), l = d.lead, m = h('div');
  const gesperrt = ['gewonnen', 'gesperrt', 'consent_ausstehend'].includes(l.status);
  const st = h('select', { style: 'width:auto', disabled: gesperrt, onchange: async (e) => { try { const body = { status: e.target.value }; if (body.status === 'verloren') { const t = Object.entries(d.verlustgruende || {}); const w = window.prompt('Grund (' + t.map(([c, x], i) => (i + 1) + ' = ' + x).join(', ') + ')', '1'); const g = t[Number(w) - 1]; if (!g) { e.target.value = l.status; return; } body.verlust_grund = g[0]; } await api('/api/vertrieb/leads/' + lid + '/status', { method: 'POST', body }); location.reload(); } catch (x) { melde(m, x.message); } } },
    (gesperrt ? [l.status] : ['neu', 'kontaktiert', 'antwort', 'termin', 'angebot', 'verloren']).map(s => h('option', { value: s, selected: s === l.status }, s.replace(/_/g, ' '))));
  const akt = h('form', { onsubmit: async (e) => { e.preventDefault(); try { await api('/api/vertrieb/leads/' + lid + '/aktivitaet', { method: 'POST', body: formular(e.target) }); location.reload(); } catch (x) { melde(m, x.message); } } },
    h('div', { class: 'row' }, h('div', { style: 'width:170px' }, h('select', { name: 'art' }, ['notiz', 'anruf', 'mail_gesendet', 'antwort', 'termin'].map(a => h('option', { value: a }, a.replace(/_/g, ' '))))),
      h('div', { class: 'grow' }, h('input', { name: 'inhalt', placeholder: 'Was ist passiert?', required: true })), h('button', { class: 'btn' }, 'Eintragen')));
  const mehr = mehrMenue(h('label', { class: 'small' }, 'Status (ändert sich nach jedem Anruf von selbst)', st), ['gesperrt', 'consent_ausstehend', 'tot', 'verloren'].includes(l.status) ? '' : visitenkarteKnopf('/api/vertrieb', lid, l));
  return h('div', { class: 'stack' }, modusLeiste(lid), h('div', { class: 'top leadkopf' }, h('h1', {}, l.firma), l.telefon && !gesperrt ? h('a', { class: 'btn', href: 'tel:' + String(l.telefon).replace(/[^+\d]/g, ''), 'data-lead': lid, 'data-firma': l.firma }, symbol('anrufe', 20), ' Anrufen') : '', gesperrt ? '' : leitfadenKnopf('/api/vertrieb', lid, l, '#leitfaden'), gesperrt || !(l.telefon || l.email) ? '' : nachrichtKnopf(lid, l), mehr, (() => { const k = listenKnopf(['leads', 'heute', 'pipeline']); k.classList.add('nurdesktop'); return k; })()), m,
    leadReiter(lid, [
      ['ablauf', 'Ablauf', ablauf(lid, (ctrl) => {
        const basis = '/api/vertrieb/leads/' + lid, tel = l.telefon && !gesperrt ? 'tel:' + String(l.telefon).replace(/[^+\d]/g, '') : '';
        const weiterNach = (r, w) => { const z = schrittNachAnruf(w && w.code); if (z) { ctrl.fertig('anrufen'); ctrl.gehe(z); } else location.reload(); };
        const gespraechsHilfen = async () => h('div', { class: 'stack' }, await rueckfrageKarte(basis).catch(() => ''), kurzhilfe('setter_bogen'), await bogenKarte(basis),
          h('details', {}, h('summary', { class: 'small muted' }, 'Gesprächshilfen: Leitfaden und Branchenhinweise'), h('div', { class: 'stack' }, await leitfadenKarte(basis), skriptKarte(l.skript, l.skript_am, basis + '/skript'), branchenKarte(lid))));
        if (d.rolle === 'closer') {   // Closer: Übergabe lesen → Gespräch → Ergebnis → Abschluss
          const notiz = (d.aktivitaeten || []).find(a => /^Übergabe an /.test(a.inhalt || ''));
          return [
            { k: 'lesen', titel: 'Übergabe lesen', hinweis: 'Erst lesen, was der Setter schon weiß, und dem Kunden nichts doppelt fragen. Dann zum Gespräch.', bauen: () => spaeter(async () => h('div', { class: 'stack' },
              notiz ? h('div', { class: 'card' }, h('h2', {}, 'Notiz vom Setter'), h('p', { style: 'white-space:pre-wrap;margin:0' }, String(notiz.inhalt).replace(/^Übergabe an [^:]*: /, '')), h('p', { class: 'small muted', style: 'margin-bottom:0' }, zeit(notiz.zeit) + (notiz.von ? ' · ' + notiz.von : ''))) : '',
              kurzhilfe('closer_lesen'), await closerLesen(basis),
              h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, l.telefon && !gesperrt ? h('a', { class: 'btn sec', href: 'tel:' + String(l.telefon).replace(/[^+\d]/g, ''), 'data-lead': lid, 'data-firma': l.firma }, symbol('anrufe', 20), ' ' + l.telefon) : '', gesperrt ? '' : abgebenKnopf(lid)))) },
            { k: 'gespraech', titel: 'Gespräch', hinweis: 'Stell die Fragen der Reihe nach. Was der Setter schon notiert hat, steht vorausgefüllt da. Alles wird automatisch gespeichert.', bauen: () => spaeter(gespraechsHilfen) },
            { k: 'ergebnis', titel: 'Ergebnis', hinweis: 'Ein Klick genügt. Danach geht es zum Abschluss.', bauen: () => gesperrt ? h('p', { class: 'muted' }, 'Dieser Lead ist gesperrt oder gewonnen.') : h('div', { class: 'stack' },
              kurzhilfe('closer_ergebnis'), ergebnisKnoepfe(lid, d, ctrl, () => { leadReiterSetzen(lid, 'angebot'); location.reload(); }),
              h('details', {}, h('summary', { class: 'small muted' }, 'Weitere Ergebnisse (nicht erreicht, Rückruf, Termin verschoben …)'), h('div', { class: 'stack' },
                kontaktKarte(d.kontakt_optionen, basis + '/kontakt', l.wiedervorlage_am, { titel: 'Anderes Ergebnis festhalten', hinweis: 'Für alles, was die vier Knöpfe oben nicht abdecken.', naechster: () => naechsterLead(lid), verlustgruende: d.verlustgruende, nach: () => { ctrl.fertig('ergebnis'); ctrl.gehe('abschluss'); } }),
                neuTerminKnopf(lid)))) },
            { k: 'abschluss', titel: 'Abschluss', hinweis: 'Zusammenfassung an den Kunden und Dankes-Mail vorbereiten, dann zum nächsten Lead.', bauen: () => spaeter(async () => h('div', { class: 'stack' },
              await zusammenfassungKarte(basis), nachgespraechKarte(lid), h('div', { class: 'row' }, h('button', { class: 'btn', type: 'button', onclick: () => naechsterLead(lid) }, 'Nächster Lead')))) }
          ];
        }
        return [
          { k: 'anrufen', titel: 'Anrufen', bauen: () => h('div', { class: 'stack' },
            tel ? h('p', { class: 'small muted', style: 'margin:0' }, 'Nummer: ' + l.telefon + '. Zum Anrufen oben auf „Anrufen“ tippen.') : h('p', { class: 'muted' }, gesperrt ? 'Dieser Lead ist gesperrt, es wird nicht angerufen.' : 'Keine Telefonnummer hinterlegt. Unter „Details“ ergänzen oder per E-Mail kontaktieren.'),
            schrittKarte(d.schritt, { terminvorschlag: gesperrt ? undefined : async () => { dialog('Termine vorschlagen', await terminvorschlagKarte({ lead_id: lid }, l.email, true)); } }),
            h('details', { class: 'datenzu' }, h('summary', { class: 'small' }, 'Daten ansehen oder ergänzen'), datenKarte(lid, l, d, m)),
            gesperrt ? '' : kontaktKarte(d.kontakt_optionen, basis + '/kontakt', l.wiedervorlage_am, { titel: 'Wie ging der Anruf?', hinweis: 'Ein Klick auf das Ergebnis genügt. Bei „erreicht“ geht es gleich mit den Fragen weiter.', naechster: () => naechsterLead(lid), verlustgruende: d.verlustgruende, kurzwahl: modus.aktiv(), nach: weiterNach })) },
          { k: 'fragen', titel: 'Fragen', hinweis: 'Stellen Sie die Fragen der Reihe nach. Alles wird automatisch gespeichert, Sprechen statt Tippen geht mit dem Knopf unter der Antwort.', bauen: () => spaeter(async () => h('div', { class: 'stack' },
            h('details', {}, h('summary', { class: 'small muted' }, 'Vorwissen und Übergabe ansehen'), await uebergabeKarte(basis)),
            await gespraechsHilfen())) },
          { k: 'termin', titel: 'Termin', hinweis: 'Nur buchen, wenn der Kunde am Telefon zugestimmt hat. Kein Termin gewünscht? Einfach weiter zum Abschluss.', bauen: () => h('div', { class: 'stack' },
            terminKarte(lid, { auto: true, zuFragen: () => ctrl.gehe('fragen'), nach: () => { ctrl.fertig('termin'); ctrl.gehe('abschluss'); } }),
            gesperrt ? '' : h('p', {}, h('button', { class: 'btn sec small', type: 'button', onclick: async () => { dialog('Termine vorschlagen', await terminvorschlagKarte({ lead_id: lid }, l.email, true)); } }, mitSymbol('termine', 'Stattdessen Termine per Mail vorschlagen', 16))),
            !gesperrt && l.status === 'termin' ? h('details', {}, h('summary', { class: 'small muted' }, 'Termin hat nicht geklappt?'), neuTerminKnopf(lid)) : '') },
          { k: 'abschluss', titel: 'Abschluss', hinweis: 'Zusammenfassung an den Kunden und Dankes-Mail vorbereiten, dann zum nächsten Lead.', bauen: () => spaeter(async () => h('div', { class: 'stack' },
            await zusammenfassungKarte(basis), nachgespraechKarte(lid),
            h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, h('button', { class: 'btn', type: 'button', onclick: () => naechsterLead(lid) }, 'Nächster Lead'), gesperrt ? '' : uebergabeKnopf(lid, l),
              gesperrt ? '' : h('button', { class: 'btn sec', type: 'button', onclick: () => { leadReiterSetzen(lid, 'angebot'); location.reload(); } }, 'Angebot erstellen')))) }
        ];
      })],
      ['angebot', 'Angebot & Termin', h('div', { class: 'stack' }, terminKarte(lid), h('div', { id: 'angebotbereich', class: 'stack' }, direktAngebotKarte(lid, l), angebotKarte(lid, l)))],
      ['details', 'Details & Verlauf', h('div', { class: 'stack' }, await zeitleisteKarte('/api/vertrieb/leads/' + lid + '/zeitleiste'), await mailKarte('/api/vertrieb/leads/' + lid + '/mails'),
        h('div', { class: 'card' }, h('h2', {}, 'Verlauf'), akt, h('div', { style: 'height:10px' }), tabelle([['Wann', z => zeit(z.zeit)], ['Art', z => z.art.replace(/_/g, ' ')], ['Inhalt', z => z.inhalt]], d.aktivitaeten, 'Noch keine Einträge.')))]
    ]));
}

/** Eigener Videolink: kommt automatisch in Terminmail, Erinnerung und Kalender der Gespräche, die du als Closer (oder Setter) führst. */
async function videolinkKarte() {
  const m = h('div'), d = await api('/api/vertrieb/videolink').catch(() => ({ video_link: '' }));
  const f = h('input', { type: 'url', value: d.video_link, maxlength: 300, placeholder: 'https://meet.google.com/…', 'aria-label': 'Dein Videolink' });
  return h('div', { class: 'card' }, h('h2', {}, 'Mein Videolink'),
    h('p', { class: 'small muted' }, 'Trage hier den festen Link deines Videoraums ein (z. B. Google Meet, Zoom oder Teams). Er steht dann automatisch in der Bestätigung und Erinnerung an den Kunden und in deinem Kalender. Leer lassen = es wird kein Link verschickt.'),
    m, f, h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/vertrieb/videolink', { method: 'PUT', body: { video_link: f.value.trim() } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')));
}

/** Kalender-Abo: Wiedervorlagen und Erstgespräche im Handy-Kalender. */
async function kalenderKarte() {
  const m = h('div'), box = h('div', { class: 'card' });
  const zeichne = (l) => box.replaceChildren(h('h2', {}, 'Wiedervorlagen im Handy-Kalender'),
    h('p', { class: 'small muted' }, 'Deine fälligen Wiedervorlagen und gebuchten Erstgespräche erscheinen in deinem Kalender und werden stündlich aktualisiert. Der Link ist geheim: Wer ihn kennt, sieht Firmen und Telefonnummern deiner Wiedervorlagen. Gib ihn nicht weiter. Mit „Neuen Link erzeugen“ wird der alte ungültig.'),
    l ? h('div', { class: 'stack' }, h('input', { value: l.https, readonly: true, 'aria-label': 'Kalender-Link', onfocus: (e) => e.target.select() }),
      h('div', { class: 'row', style: 'flex-wrap:wrap;gap:8px' }, h('a', { class: 'btn', href: l.webcal }, 'Im Kalender abonnieren'),
        h('button', { class: 'btn sec', onclick: async () => { try { await navigator.clipboard.writeText(l.https); melde(m, 'Link kopiert.', 'ok'); } catch (e) { melde(m, 'Bitte den Link markieren und kopieren.', 'info'); } } }, 'Link kopieren'),
        h('button', { class: 'btn sec', onclick: () => neu(true) }, 'Neuen Link erzeugen')))
      : h('p', {}, h('button', { class: 'btn', onclick: () => neu(false) }, 'Kalender-Link erzeugen')), m);
  const neu = async (ersetzen) => {
    if (ersetzen && !confirm('Der bisherige Link funktioniert danach nicht mehr. Fortfahren?')) return;
    try { const r = await api('/api/vertrieb/kalender-link/neu', { method: 'POST' }); zeichne(r.link); } catch (x) { melde(m, x.message); }
  };
  let l = null; try { l = (await api('/api/vertrieb/kalender-link')).link; } catch (e) { /* nur Anzeige */ }
  zeichne(l);
  return box;
}

V.konto = async () => {
  const m = h('div');
  const f = h('form', { class: 'form2', onsubmit: async (e) => { e.preventDefault(); try { await api('/api/vertrieb/passwort', { method: 'POST', body: formular(e.target) }); melde(m, 'Passwort geändert.', 'ok'); e.target.reset(); } catch (x) { melde(m, x.message); } } },
    feld('Aktuelles Passwort', 'alt', { type: 'password', required: true, autocomplete: 'current-password' }), feld('Neues Passwort (mind. 10 Zeichen)', 'neu', { type: 'password', required: true, minlength: 10, autocomplete: 'new-password' }),
    h('div', {}, h('label', {}, ' '), h('button', { class: 'btn' }, 'Passwort ändern')));
  const er = await api('/api/vertrieb/erinnerung').catch(() => ({ an: true })), em = h('div');
  const erBox = h('input', { type: 'checkbox', checked: er.an, style: 'width:auto', onchange: async () => { try { await api('/api/vertrieb/erinnerung', { method: 'PUT', body: { an: erBox.checked } }); melde(em, 'Gespeichert.', 'ok'); } catch (x) { erBox.checked = !erBox.checked; melde(em, x.message); } } });
  const bank = await api('/api/vertrieb/bankverbindung').catch(() => null), bm = h('div', { 'aria-live': 'polite' });
  const bankKarte = bank ? (() => {
    const inh = h('input', { value: bank.kontoinhaber || '', maxlength: 100, autocomplete: 'name', 'aria-label': 'Kontoinhaber' }), iban = h('input', { placeholder: 'DE89 3704 0044 0532 0130 00', maxlength: 42, autocomplete: 'off', inputmode: 'text', 'aria-label': 'IBAN' });
    return h('div', { class: 'card' }, h('h2', {}, 'Bankverbindung für die Provision'),
      h('p', { class: 'small muted' }, 'Dein Konto für die Auszahlung der Provision. Die IBAN wird verschlüsselt gespeichert und dir nur gekürzt angezeigt. Das Portal zahlt nichts selbst aus, Markentrix überweist anhand dieser Angabe.'),
      bank.hinterlegt ? h('p', {}, h('span', { class: 'pill ok' }, 'hinterlegt'), ' IBAN endet auf ' + bank.iban_ende + ', Kontoinhaber ' + bank.kontoinhaber + '. Zum Ändern einfach neu eintragen.') : h('p', {}, h('span', { class: 'pill warn' }, 'fehlt noch')),
      bm, h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Kontoinhaber'), inh), h('div', {}, h('label', {}, 'IBAN'), iban)),
      h('p', { class: 'row', style: 'gap:8px' }, h('button', { class: 'btn', type: 'button', onclick: async (e) => { e.target.disabled = true; try { await api('/api/vertrieb/bankverbindung', { method: 'PUT', body: { kontoinhaber: inh.value, iban: iban.value } }); toast('Gespeichert.', 'ok'); location.reload(); } catch (x) { melde(bm, x.message); e.target.disabled = false; } } }, 'Speichern'),
        bank.hinterlegt ? h('button', { class: 'btn sec', type: 'button', onclick: async () => { if (!confirm('Bankverbindung löschen?')) return; try { await api('/api/vertrieb/bankverbindung', { method: 'DELETE' }); location.reload(); } catch (x) { melde(bm, x.message); } } }, 'Löschen') : ''));
  })() : '';
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Passwort ändern'), m, f), bankKarte,
    h('div', { class: 'card' }, h('h2', {}, 'Nachfass-Erinnerung'), h('p', { class: 'small muted' }, 'Werktags morgens bekommst du eine Mail und eine Mitteilung, wenn Leads auf dein Nachfassen warten.'), em,
      h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, erBox, 'Tägliche Erinnerung per Mail')), await visitenkarteKarte('/api/vertrieb'), await videolinkKarte(), await kalenderKarte(), pushKarte('vertrieb'), passkeyKarte(), zweiFaktorKarte());
};

let aufruf = 0;
async function zeige() {
  const dieser = ++aufruf;
  const hash = (location.hash || '#heute').slice(1), seite = hash.split('/')[0].split('?')[0];
  if (seite === 'anrufen') {   // Kurzbefehl „Anruf-Modus“ vom App-Symbol
    if (!(await modus.starten())) { location.hash = '#heute'; toast('Gerade kein Lead zum Anrufen.', 'ok'); }
    return;
  }
  nutzung(V[seite] || seite === 'lead' ? seite : 'heute');
  let inhalt;
  try { inhalt = seite === 'lead' ? await leadDetail(hash.split('/')[1]) : await (V[seite] || V.heute)(); } catch (e) { inhalt = h('div', { class: 'msg err' }, e.message); }
  if (dieser !== aufruf) return;   // inzwischen wurde eine andere Seite geöffnet
  seitenWechsel(root, gerüst(seite === 'lead' ? 'leads' : (V[seite] ? seite : 'heute'), inhalt));
}
// Nach dem Anruf: App fragt „Wie lief es?“ (gemeinsamer Baustein)
anrufNachfrage({ leadApi: '/api/vertrieb/leads/', leadHash: '#lead/', angebot: true });

// Einarbeitung: Ohne bestätigte Verpflichtung auf Vertraulichkeit geht es mit Fragebogen, Einführung, Leitfaden, Spielregeln und Übung nicht weiter.
for (const k of ['eignung', 'einfuehrung', 'leitfaden', 'spielregeln']) {
  const orig = V[k];
  V[k] = async (...a) => {
    const vp = await api('/api/vertrieb/verpflichtung');
    return vp.bestaetigt ? orig(...a) : verpflichtungSeite(vp, 'Bitte bestätige zuerst diese Verpflichtung. Danach geht die Einarbeitung weiter.');
  };
}
(async () => {
  const startP = api('/api/vertrieb/start'); startP.catch(() => {});
  try { const me = await api('/api/me'); if (me.rolle !== 'vertrieb') { location.href = zielFuerRolle(me.rolle); return; }
    if (me.zwei_faktor_pflicht) { root.replaceChildren(h('div', { class: 'card', style: 'max-width:560px;margin:40px auto' }, h('h1', {}, 'Zwei-Faktor-Anmeldung einrichten'), h('p', {}, 'Für Vertriebs-Zugänge ist die Zwei-Faktor-Anmeldung Pflicht. Bitte jetzt mit einer Authenticator-App einrichten, danach geht es direkt weiter.'), zweiFaktorKarte(), h('p', {}, h('button', { class: 'btn', onclick: () => location.reload() }, 'Weiter zum Portal')))); return; }
    start = await startP; einsteiger = !(await api('/api/vertrieb/einarbeitung').catch(() => ({ fertig: true }))).fertig; } catch (e) { startFehler(root, e); return; }
  window.addEventListener('hashchange', zeige); zeige(); erstStart().then(() => setTimeout(pushNachfrage, 2500)).catch(() => {});
})();
