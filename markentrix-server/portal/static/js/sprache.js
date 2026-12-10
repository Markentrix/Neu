// Sprechen statt tippen: Diktierknopf für ein Textfeld und Zahlenvorschläge aus dem Gesagten.
// Die Erkennung macht der Browser des Geräts (Google bzw. Apple); das Portal speichert keine Aufnahme, nur den Text, den die Person danach selbst prüft.
import { h } from './common.js';
import { mitSymbol } from './symbole.js';

const SR = () => /** @type {any} */ (window).SpeechRecognition || /** @type {any} */ (window).webkitSpeechRecognition;
export const sprechenGeht = () => !!SR();

/** Zahlen aus gesprochenem Text: „3.000“, „3000“, „2,5“, „12 Prozent“. Wörter wie „fünf“ werden bewusst nicht geraten. */
export function zahlenAus(text) {
  const out = [];
  for (const m of String(text || '').matchAll(/\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?/g)) {
    const roh = m[0].replace(/\./g, '').replace(',', '.'), n = Number(roh);
    if (Number.isFinite(n) && !out.includes(n)) out.push(n);
  }
  return out;
}

/** Knopf „Sprechen“ neben einem Textfeld. `bei(text)` bekommt den neu erkannten Text, der bereits ans Feld angehängt wurde. Gibt '' zurück, wenn der Browser es nicht kann. */
export function sprechKnopf(feld, bei) {
  const R = SR(); if (!R) return '';
  let erk = null;
  const knopf = h('button', { type: 'button', class: 'btn sec small mikroknopf', 'aria-pressed': 'false', 'aria-label': 'Antwort sprechen' }, mitSymbol('mikro', 'Sprechen'));
  const aus = () => { if (erk) { try { erk.stop(); } catch { /* schon beendet */ } erk = null; } knopf.setAttribute('aria-pressed', 'false'); knopf.replaceChildren(...mitSymbol('mikro', 'Sprechen')); knopf.classList.remove('an'); };
  knopf.addEventListener('click', () => {
    if (erk) { aus(); return; }
    erk = new R(); erk.lang = 'de-DE'; erk.continuous = true; erk.interimResults = false;
    erk.onresult = (e) => {
      let t = ''; for (let i = e.resultIndex; i < e.results.length; i++) if (e.results[i].isFinal) t += e.results[i][0].transcript;
      t = t.trim(); if (!t) return;
      feld.value = (feld.value && !/\s$/.test(feld.value) ? feld.value + ' ' : feld.value) + t;
      feld.dispatchEvent(new Event('input', { bubbles: true }));
      if (bei) bei(t);
    };
    erk.onend = aus; erk.onerror = aus;
    try { erk.start(); knopf.setAttribute('aria-pressed', 'true'); knopf.textContent = '⏹ Fertig'; knopf.classList.add('an'); } catch { aus(); }
  });
  return knopf;
}
