// Fragebogen und Einführung für neue Vertriebler
import { h, api, melde } from './common.js';
import { weiter } from './gefuehrt.js';

/** Seite „Fragebogen“: erst Rollen erklären, dann Neigung, Situationen und Wunsch. Das Ergebnis sieht nur der Admin. */
export async function eignungSeite() {
  const d = await api('/api/vertrieb/eignung'), m = h('div');
  if (d.abgegeben) return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Danke, dein Fragebogen ist angekommen'),
    h('p', {}, 'Wir schauen ihn uns an und legen danach deine Rolle fest. Mach in der Zwischenzeit mit der Einführung weiter.'), h('p', {}, h('a', { class: 'btn', href: '#einfuehrung' }, 'Weiter zur Einführung'))));
  const antw = {}, TEIL = { 1: ['Teil 1 von 3: Was liegt dir?', 'Hier gibt es kein Richtig oder Falsch. Wähle, was eher zu dir passt.'], 2: ['Teil 2 von 3: Situationen', 'Wähle die Antwort, die du im echten Gespräch wirklich geben würdest.'], 3: ['Teil 3 von 3: Dein Wunsch', 'Zum Schluss eine Frage ohne richtig oder falsch.'] };
  const fortschritt = h('p', { class: 'small muted', 'aria-live': 'polite' }, '0 von ' + d.fragen.length + ' beantwortet');
  let teil = 0, nr = 0;
  const karten = d.fragen.flatMap((f) => { const kopf = f.teil !== teil ? [h('div', { class: 'card' }, h('h2', {}, TEIL[f.teil][0]), h('p', {}, TEIL[f.teil][1]))] : []; teil = f.teil; nr++;
    return [...kopf, h('div', { class: 'card' }, h('p', { class: 'small muted' }, 'Frage ' + nr + ' von ' + d.fragen.length), h('h2', {}, f.text),
      f.optionen.map(o => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' },
        h('input', { type: 'radio', name: 'f_' + f.id, style: 'width:auto;margin-top:4px', onchange: () => { antw[f.id] = o.id; fortschritt.textContent = Object.keys(antw).length + ' von ' + d.fragen.length + ' beantwortet'; } }), h('span', {}, o.text))))]; });
  const senden = h('button', { class: 'btn', onclick: async () => {
    if (Object.keys(antw).length < d.fragen.length) { melde(m, 'Bitte beantworte alle ' + d.fragen.length + ' Fragen. Es fehlen noch ' + (d.fragen.length - Object.keys(antw).length) + '.'); return; }
    senden.disabled = true;
    try { await api('/api/vertrieb/eignung', { method: 'POST', body: { antworten: antw } }); location.hash = '#einfuehrung'; } catch (x) { senden.disabled = false; melde(m, x.message); } } }, 'Fragebogen abschicken');
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Kurzer Fragebogen'),
    h('p', {}, 'Bei Markentrix gibt es zwei Aufgaben im Vertrieb. Lies kurz, was sie ausmacht. Danach beantwortest du ' + d.fragen.length + ' Fragen (ca. 7 Minuten), damit wir die Aufgabe finden, die zu dir passt, und du die richtige Unterstützung bekommst.'),
    d.intro.map(r => h('p', {}, h('b', {}, r.titel + ': '), r.text)),
    h('p', { class: 'small muted' }, 'Es gibt keine Rückmeldung zu einzelnen Antworten. Beide Aufgaben sind gleich wichtig. Du kannst die Seite offen lassen und später weitermachen, abgeschickt wird erst am Ende.')), karten, fortschritt, m, h('p', {}, senden));
}

/** Seite „Einführung“: Ablauf, Rolle, Regeln und drei Verständnisfragen. */
export async function einfuehrungSeite() {
  const d = await api('/api/vertrieb/einfuehrung'), m = h('div');
  if (d.fertig) return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Einführung abgeschlossen'), h('p', {}, 'Du kannst jederzeit nachlesen, hier steht alles noch einmal.'), h('p', {}, h('a', { class: 'btn', href: '#heute' }, 'Zu „Heute“'))),
    ablaufKarten(d));
  const regeln = new Set(), quiz = {};
  const karten = [], regelBox = h('div', { class: 'card' });
  const zeige = (text) => { melde(m, text); m.scrollIntoView({ block: 'center', behavior: 'smooth' }); };
  const senden = h('button', { class: 'btn', onclick: async () => {
    karten.forEach(k => { k.style.outline = ''; });
    regelBox.style.outline = '';
    if (regeln.size < d.regeln.length) { regelBox.style.outline = '2px solid #d9534f'; return zeige('Bitte hake alle ' + d.regeln.length + ' Regeln an (' + regeln.size + ' von ' + d.regeln.length + ' sind angehakt).'); }
    const offen = d.quiz.map((q, i) => quiz[q.id] ? -1 : i).filter(i => i >= 0);
    if (offen.length) { offen.forEach(i => { karten[i].style.outline = '2px solid #d9534f'; }); return zeige('Bitte beantworte noch ' + (offen.length === 1 ? 'Frage ' : 'die Fragen ') + offen.map(i => i + 1).join(' und ') + ' unten.'); }
    senden.disabled = true;
    try { await api('/api/vertrieb/einfuehrung', { method: 'POST', body: { regeln: [...regeln], quiz } }); await weiter(300); location.reload(); } catch (x) { senden.disabled = false; zeige(x.message); const nr = [...String(x.message).matchAll(/Frage ([\d und]+)\)/g)].flatMap(t => t[1].match(/\d/g) || []); nr.forEach(n => { if (karten[n - 1]) karten[n - 1].style.outline = '2px solid #d9534f'; }); } } }, 'Einführung abschließen');
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h1', {}, 'Willkommen bei Markentrix'), h('p', {}, 'So läuft die Arbeit im Portal ab. Lies die Karten durch, bestätige die Regeln und beantworte drei kurze Fragen.')),
    ablaufKarten(d),
    (regelBox.append(h('h2', {}, 'Unsere Regeln'), ...d.regeln.map(r => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' },
      h('input', { type: 'checkbox', style: 'width:auto;margin-top:4px', onchange: (e) => { if (e.target.checked) regeln.add(r.id); else regeln.delete(r.id); } }), h('span', {}, r.text)))), regelBox),
    d.quiz.map((q, i) => { const k = h('div', { class: 'card' }, h('p', { class: 'small muted' }, 'Verständnisfrage ' + (i + 1) + ' von ' + d.quiz.length), h('h2', {}, q.text),
      q.optionen.map(o => h('label', { style: 'display:flex;gap:10px;align-items:flex-start;margin:10px 0;color:inherit;font-size:15px' }, h('input', { type: 'radio', name: 'q_' + q.id, style: 'width:auto;margin-top:4px', onchange: () => { quiz[q.id] = o.id; } }), h('span', {}, o.text)))); karten[i] = k; return k; }),
    m, h('p', {}, senden));
}

function ablaufKarten(d) {
  return h('div', { class: 'stack' }, h('div', { class: 'card' }, h('h2', {}, 'Der Ablauf'), h('ol', {}, d.ablauf.map(a => h('li', { style: 'margin:8px 0' }, h('b', {}, a.titel + ': '), a.text)))),
    d.rollen.map(r => h('div', { class: 'card' }, h('h2', {}, 'Deine Aufgabe als ' + r.titel), h('p', {}, r.text))),
    d.rolle ? '' : h('p', { class: 'small muted' }, 'Deine Rolle legen wir nach dem Fragebogen fest. Bis dahin siehst du beide Aufgaben.'));
}
