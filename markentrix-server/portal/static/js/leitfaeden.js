// KI-Leitfäden für den Closer: nur fürs Erstgespräch und fürs Abschlussgespräch. `basis` z. B. '/api/vertrieb/leads/<id>'.
import { h, api, melde, zeit } from './common.js';

const liste = (titel, eintraege) => eintraege && eintraege.length ? [h('h3', {}, titel), h('ul', {}, eintraege.map(x => h('li', {}, x)))] : '';
const paare = (titel, eintraege, a, b) => eintraege && eintraege.length ? [h('h3', {}, titel), eintraege.map(e => h('p', {}, h('b', {}, e[a]), h('br'), e[b]))] : '';

function setterAnsicht(i) {
  return h('div', {}, h('h3', {}, 'Ziel'), h('p', {}, i.ziel), h('h3', {}, 'Eröffnung'), h('p', {}, i.eroeffnung),
    liste('Fragen (Themen des Gesprächsbogens)', (i.fragen || []).map(f => f.frage + (f.warum ? ' (' + f.warum + ')' : ''))),
    paare('Fragen des Betriebs und Antworten', i.kundenfragen, 'frage', 'antwort'), paare('Wenn der Betrieb sagt …', i.einwaende, 'einwand', 'antwort'),
    h('h3', {}, 'Warum das Gespräch mit dem Closer sich lohnt'), h('p', {}, i.ueberzeugung), h('h3', {}, 'Termin vereinbaren'), h('p', {}, i.termin), liste('Nicht versprechen', i.nicht_sagen));
}
function erstAnsicht(i) {
  return h('div', {}, h('h3', {}, 'Ziel'), h('p', {}, i.ziel), h('h3', {}, 'Eröffnung'), h('p', {}, i.eroeffnung),
    liste('Fragen', (i.fragen || []).map(f => f.frage + (f.warum ? ' (' + f.warum + ')' : ''))),
    paare('Fragen des Kunden und Antworten', i.kundenfragen, 'frage', 'antwort'), paare('Wenn der Kunde sagt …', i.einwaende, 'einwand', 'antwort'),
    h('h3', {}, 'Weg zum zweiten Gespräch'), h('p', {}, i.bruecke), h('p', {}, h('b', {}, 'Zweiter Termin: '), i.zweiter_termin), liste('Nicht versprechen', i.nicht_sagen));
}
function abschlussAnsicht(i) {
  return h('div', {}, liste('Vorbereitung', i.vorbereitung), paare('Aufbau des Gesprächs', i.aufbau, 'schritt', 'inhalt'), paare('Überzeugung (aus den Zielen des Kunden)', i.ueberzeugung, 'argument', 'bezug'),
    paare('Ehrlich eingesetzte Verkaufspsychologie', i.psychologie, 'prinzip', 'einsatz'), paare('Einwände', i.einwaende, 'einwand', 'antwort'),
    liste('Entscheidungsfragen', i.abschlussfragen), liste('Vom Zusagen bis zum Start', i.vertragsschritte), liste('Nicht tun oder sagen', i.tabus));
}

export async function leitfadenKarte(basis) {
  const d = await api(basis + '/leitfaeden');
  const m = h('div');
  const block = (art, titel, knopfText, ansicht) => {
    const box = h('div'), kopf = h('p', { class: 'small muted' });
    const zeige = (e) => { box.replaceChildren(e ? ansicht(e.inhalt) : ''); kopf.textContent = e ? 'Erstellt ' + zeit(e.erstellt_am) + ' (KI-Entwurf, bitte prüfen).' : 'Noch nicht erstellt.'; };
    zeige(d[art]);
    const k = h('button', { class: 'btn sec', onclick: async () => { k.disabled = true; melde(m, 'Wird erstellt …', 'info');
      try { zeige(await api(basis + '/leitfaden/' + art, { method: 'POST' })); melde(m, 'Leitfaden erstellt.', 'ok'); } catch (x) { melde(m, x.message); } k.disabled = false; } }, d[art] ? 'Neu erstellen' : knopfText);
    return h('details', { open: !!d[art] }, h('summary', { style: 'min-height:44px;display:flex;align-items:center;font-weight:600' }, titel), kopf, box, h('p', {}, k));
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Leitfäden für Setter und Closer (KI)'),
    h('p', { class: 'small muted' }, 'Gebaut aus den erfassten Daten dieses Leads. Nichts ablesen, nichts versprechen, keine Preise außer aus dem freigegebenen Angebot. Dieser Text wurde mit KI-Unterstützung vorbereitet.'), m,
    block('setter', 'Setter: Anruf, Fragen und Weg zum Termin', 'Anruf-Leitfaden für den Setter erstellen', setterAnsicht),
    block('erst', '1. Gespräch: Fragen, Antworten, Weg zum zweiten Termin', 'Leitfaden fürs 1. Gespräch erstellen', erstAnsicht),
    block('abschluss', '2. Gespräch: Abschluss vorbereiten', 'Abschlussgespräch vorbereiten', abschlussAnsicht));
}
