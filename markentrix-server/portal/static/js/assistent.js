import { h } from './common.js';

/**
 * Schritt-für-Schritt-Assistent für längere Formulare: „Schritt 2 von 4“, Fortschrittsbalken, Zurück/Weiter, am Ende eine Zusammenfassung.
 * Alle Felder bleiben im selben <form> (nur ein Schritt ist sichtbar), die Werte gehen also beim Zurückgehen nicht verloren.
 * @param {{ titel: string, hinweis?: string, inhalt: any[] }[]} schritte
 * @param {{ onSubmit: (e: SubmitEvent) => any, zusammenfassung?: (form: HTMLFormElement) => any, knopf?: string }} opt
 */
export function assistent(schritte, opt) {
  let aktuell = 0;
  const gesamt = schritte.length + (opt.zusammenfassung ? 1 : 0);
  const kopf = h('div', { class: 'assistentkopf', role: 'status' });
  const balken = h('div', { class: 'fortschritt', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': String(gesamt), 'aria-label': 'Fortschritt' }, h('div', { style: 'width:0%' }));
  const felder = schritte.map(s => h('section', { class: 'assistentschritt', hidden: true }, h('h2', {}, s.titel), s.hinweis ? h('p', { class: 'small muted' }, s.hinweis) : '', ...s.inhalt));
  const ende = opt.zusammenfassung ? h('section', { class: 'assistentschritt', hidden: true }, h('h2', {}, 'Prüfen und anlegen'), h('div', { class: 'assistentende' })) : null;
  const zurueck = h('button', { type: 'button', class: 'btn sec', onclick: () => gehe(aktuell - 1) }, 'Zurück');
  const weiter = h('button', { type: 'button', class: 'btn', onclick: () => weitergehen() }, 'Weiter');
  const senden = h('button', { type: 'submit', class: 'btn' }, opt.knopf || 'Anlegen');
  const form = h('form', { novalidate: true, onsubmit: (e) => { e.preventDefault(); if (!pruefe(aktuell)) return; opt.onSubmit(e); } }, kopf, balken, ...felder, ...(ende ? [ende] : []), h('p', { class: 'row', style: 'margin-top:12px' }, zurueck, weiter, senden));
  const alle = ende ? [...felder, ende] : felder;
  const pruefe = (i) => { for (const el of alle[i].querySelectorAll('input,select,textarea')) { if (!el.checkValidity()) { el.reportValidity(); return false; } } return true; };
  const weitergehen = () => { if (pruefe(aktuell)) gehe(aktuell + 1); };
  const gehe = (i) => {
    aktuell = Math.max(0, Math.min(gesamt - 1, i));
    alle.forEach((s, k) => { s.hidden = k !== aktuell; });
    const letzter = aktuell === gesamt - 1;
    kopf.textContent = 'Schritt ' + (aktuell + 1) + ' von ' + gesamt;
    balken.firstChild.style.width = Math.round(100 * (aktuell + 1) / gesamt) + '%'; balken.setAttribute('aria-valuenow', String(aktuell + 1));
    zurueck.hidden = aktuell === 0; weiter.hidden = letzter; senden.hidden = !letzter;
    if (ende && letzter) ende.querySelector('.assistentende').replaceChildren(opt.zusammenfassung(form));
  };
  // Enter in einem Feld geht zum nächsten Schritt, statt vorzeitig abzusenden
  form.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.tagName === 'INPUT' && aktuell < gesamt - 1) { e.preventDefault(); weitergehen(); } });
  gehe(0);
  return form;
}
