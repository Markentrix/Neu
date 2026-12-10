// Closer im Lead: vier große Ergebnis-Knöpfe, „Kann ich nicht übernehmen“, „Kunde war nicht da“. Alles Weitere bleibt unter „Weitere Ergebnisse“.
import { h, api, dialog, melde, toast, wiedervorlageWahl } from './common.js';
import { mitSymbol } from './symbole.js';

const tageAb = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);

/** Kunde hat abgesagt oder war nicht da: Termin frei, Buchungslink per Mail, Wiedervorlage morgen. */
export function neuTerminKnopf(lid) {
  const m = h('div');
  return h('div', { class: 'stack' }, h('button', { type: 'button', class: 'btn sec', onclick: async (e) => {
    if (!confirm('Der Termin wird freigegeben und der Kunde bekommt per Mail den Link, um sich einen neuen Termin auszusuchen. Fortfahren?')) return;
    e.target.disabled = true;
    try { await api('/api/vertrieb/leads/' + lid + '/neu-terminieren', { method: 'POST' }); toast('Der Kunde hat den Buchungslink bekommen. Wiedervorlage ist morgen.', 'ok'); setTimeout(() => location.reload(), 900); } catch (x) { e.target.disabled = false; melde(m, x.message); }
  } }, mitSymbol('wiederholen', 'Kunde hat abgesagt oder war nicht da: neuen Termin per Mail anbieten')), m);
}

/** „Kann ich nicht übernehmen“: der Lead geht an den nächsten freien Closer (oder Markentrix bekommt eine Aufgabe). */
export function abgebenKnopf(lid) {
  return h('button', { type: 'button', class: 'btn sec small', onclick: () => {
    const m = h('div'), grund = h('select', { 'aria-label': 'Grund' }, [['zeit', 'Ich habe keine Zeit'], ['urlaub', 'Ich bin abwesend'], ['krank', 'Ich bin krank'], ['sonstiges', 'Anderer Grund']].map(([v, t]) => h('option', { value: v }, t)));
    const d = dialog('Kann ich nicht übernehmen', h('div', { class: 'stack' },
      h('p', { class: 'small muted' }, 'Der Lead und das Gespräch gehen an den nächsten freien Closer. Er wird informiert, du bekommst den Lead nicht zurück. Ist niemand frei, bekommt Markentrix eine Aufgabe.'), h('label', {}, 'Grund'), grund, m,
      h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { const r = await api('/api/vertrieb/leads/' + lid + '/closer-abgeben', { method: 'POST', body: { grund: grund.value } }); d.zu(); setTimeout(() => { location.hash = '#heute'; }, 150); toast(r.neu ? 'Weitergegeben an ' + r.neu : 'Weitergegeben. Markentrix sucht einen Closer.', 'ok'); } catch (x) { e.target.disabled = false; melde(m, x.message); } } }, 'Abgeben')));
  } }, 'Kann ich nicht übernehmen');
}

/**
 * @param {string} lid
 * @param {{kontakt_optionen: any[], verlustgruende?: Record<string,string>}} d
 * @param {{fertig: (k: string) => void, gehe: (k: string) => void}} ctrl
 * @param {() => void} zumAngebot  wechselt zum Reiter „Angebot & Termin“
 */
export function ergebnisKnoepfe(lid, d, ctrl, zumAngebot) {
  const basis = '/api/vertrieb/leads/' + lid, m = h('div');
  const weiter = () => { ctrl.fertig('ergebnis'); ctrl.gehe('abschluss'); };
  const knopf = (text, klasse, fn) => h('button', { type: 'button', class: 'btn ergebnisknopf ' + klasse, style: 'min-height:56px;font-size:1.05rem', onclick: async (e) => {
    const b = /** @type {HTMLButtonElement} */ (e.currentTarget); b.disabled = true; try { await fn(); } catch (x) { melde(m, x.message); } b.disabled = false;
  } }, text);
  const angebot = () => knopf(mitSymbol('dokument', 'Angebot'), '', async () => { await api(basis + '/status', { method: 'POST', body: { status: 'angebot' } }); zumAngebot(); });
  const bedenk = () => knopf('⏳ Bedenkzeit', 'sec', async () => {
    const wv = wiedervorlageWahl(tageAb(3)), notiz = h('textarea', { rows: 2, maxlength: 400, 'aria-label': 'Notiz', placeholder: 'Was braucht der Kunde noch? (freiwillig)' }), mm = h('div');
    const dl = dialog('Bedenkzeit', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Wann sollst du dich wieder melden?'), wv.el, notiz, mm,
      h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { await api(basis + '/kontakt', { method: 'POST', body: { ergebnis: 'antwort', notiz: 'Bedenkzeit' + (notiz.value.trim() ? ': ' + notiz.value.trim() : ''), wiedervorlage: wv.tag.value || null, wiedervorlage_zeit: wv.zeit.value || null } }); dl.zu(); weiter(); } catch (x) { e.target.disabled = false; melde(mm, x.message); } } }, 'Festhalten')));
  });
  const nein = () => knopf(mitSymbol('kreuz', 'Kein Interesse'), 'sec', async () => {
    const gr = Object.entries(d.verlustgruende || {}), sel = h('select', { 'aria-label': 'Grund' }, gr.map(([c, t]) => h('option', { value: c }, t))), notiz = h('textarea', { rows: 2, maxlength: 400, 'aria-label': 'Notiz', placeholder: 'Kurze Notiz (freiwillig)' }), mm = h('div');
    const dl = dialog('Kein Interesse', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Der Lead wird abgelegt und nicht mehr angerufen.'), gr.length ? h('label', {}, 'Grund') : '', gr.length ? sel : '', notiz, mm,
      h('button', { class: 'btn bad', onclick: async (e) => { e.target.disabled = true; try { await api(basis + '/kontakt', { method: 'POST', body: { ergebnis: 'kein_interesse', notiz: notiz.value.trim() || null, verlust_grund: gr.length ? sel.value : null } }); dl.zu(); weiter(); } catch (x) { e.target.disabled = false; melde(mm, x.message); } } }, 'Ablegen')));
  });
  const ja = () => knopf(mitSymbol('haken', 'Kunde sagt Ja'), '', async () => {
    const notiz = h('textarea', { rows: 3, maxlength: 400, 'aria-label': 'Notiz für Markentrix', placeholder: 'Was wurde vereinbart? Paket, Preis, Startwunsch (freiwillig)' }), mm = h('div');
    const dl = dialog('Kunde sagt Ja', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Markentrix bekommt sofort eine Aufgabe und eine Meldung, legt den Kunden an und kümmert sich um Vertrag und Abrechnung. Du musst nichts weiter tun.'), notiz, mm,
      h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { await api(basis + '/abschluss-melden', { method: 'POST', body: { notiz: notiz.value.trim() || null } }); dl.zu(); toast('Markentrix wurde informiert.', 'ok'); weiter(); } catch (x) { e.target.disabled = false; melde(mm, x.message); } } }, 'Markentrix informieren')));
  });
  return h('div', { class: 'stack' }, m, h('div', { class: 'ergebnisraster' }, angebot(), bedenk(), nein(), ja()));
}
