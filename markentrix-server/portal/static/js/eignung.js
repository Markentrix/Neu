// Fragebogen und Einführung für neue Vertriebler
import { h, api, melde } from './common.js';

/** Seite „Fragebogen“: 10 Situationsfragen. Das Ergebnis sieht nur der Admin. */
export async function eignungSeite() {
  const d = await api('/api/vertrieb/eignung'), m = h('div');
  if (d.abgegeben) return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Danke, dein Fragebogen ist angekommen'),
    h('p', {}, 'Wir schauen ihn uns an und legen danach deine Rolle fest. Mach in der Zwischenzeit mit der Einführung weiter.'), h('p', {}, h('a', { class: 'btn', href: '#einfuehrung' }, 'Weiter zur Einführung'))));
  const antw = {};
  const karten = d.fragen.map((f, i) => h('div', { class: 'card' }, h('p', { class: 'small muted' }, 'Frage ' + (i + 1) + ' von ' + d.fragen.length), h('h2', {}, f.text),
    f.optionen.map(o => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' },
      h('input', { type: 'radio', name: 'f_' + f.id, style: 'width:auto;margin-top:4px', onchange: () => { antw[f.id] = o.id; } }), h('span', {}, o.text)))));
  const senden = h('button', { class: 'btn', onclick: async () => {
    if (Object.keys(antw).length < d.fragen.length) { melde(m, 'Bitte beantworte alle ' + d.fragen.length + ' Fragen.'); return; }
    senden.disabled = true;
    try { await api('/api/vertrieb/eignung', { method: 'POST', body: { antworten: antw } }); location.hash = '#einfuehrung'; } catch (x) { senden.disabled = false; melde(m, x.message); } } }, 'Fragebogen abschicken');
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Kurzer Fragebogen'),
    h('p', {}, 'Zehn Situationen aus dem Alltag. Es geht nicht darum, möglichst gut dazustehen: Wähle die Antwort, die du im echten Gespräch wirklich geben würdest. So finden wir die Aufgabe, die zu dir passt, und du bekommst die richtige Unterstützung.'),
    h('p', { class: 'small muted' }, 'Es gibt keine Rückmeldung zu einzelnen Antworten. Du kannst die Seite offen lassen und später weitermachen, abgeschickt wird erst am Ende.')), karten, m, h('p', {}, senden));
}

/** Seite „Einführung“: Ablauf, Rolle, Regeln und drei Verständnisfragen. */
export async function einfuehrungSeite() {
  const d = await api('/api/vertrieb/einfuehrung'), m = h('div');
  if (d.fertig) return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Einführung abgeschlossen'), h('p', {}, 'Du kannst jederzeit nachlesen, hier steht alles noch einmal.'), h('p', {}, h('a', { class: 'btn', href: '#heute' }, 'Zu „Heute“'))),
    ablaufKarten(d));
  const regeln = new Set(), quiz = {};
  const senden = h('button', { class: 'btn', onclick: async () => {
    senden.disabled = true;
    try { await api('/api/vertrieb/einfuehrung', { method: 'POST', body: { regeln: [...regeln], quiz } }); location.hash = '#heute'; location.reload(); } catch (x) { senden.disabled = false; melde(m, x.message); } } }, 'Einführung abschließen');
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Willkommen bei Markentrix'), h('p', {}, 'So läuft die Arbeit im Portal ab. Lies die Karten durch, bestätige die Regeln und beantworte drei kurze Fragen.')),
    ablaufKarten(d),
    h('div', { class: 'card' }, h('h2', {}, 'Unsere Regeln'), d.regeln.map(r => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' },
      h('input', { type: 'checkbox', style: 'width:auto;margin-top:4px', onchange: (e) => { if (e.target.checked) regeln.add(r.id); else regeln.delete(r.id); } }), h('span', {}, r.text)))),
    d.quiz.map((q, i) => h('div', { class: 'card' }, h('p', { class: 'small muted' }, 'Verständnisfrage ' + (i + 1) + ' von ' + d.quiz.length), h('h2', {}, q.text),
      q.optionen.map(o => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' }, h('input', { type: 'radio', name: 'q_' + q.id, style: 'width:auto;margin-top:4px', onchange: () => { quiz[q.id] = o.id; } }), h('span', {}, o.text))))),
    m, h('p', {}, senden));
}

function ablaufKarten(d) {
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Der Ablauf'), h('ol', {}, d.ablauf.map(a => h('li', { style: 'margin:8px 0' }, h('b', {}, a.titel + ': '), a.text)))),
    d.rollen.map(r => h('div', { class: 'card' }, h('h2', {}, 'Deine Aufgabe als ' + r.titel), h('p', {}, r.text))),
    d.rolle ? '' : h('p', { class: 'small muted' }, 'Deine Rolle legen wir nach dem Fragebogen fest. Bis dahin siehst du beide Aufgaben.'));
}
