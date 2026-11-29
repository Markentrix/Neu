// Handy-Tastatur: passende Tastatur je Feld (Zahl, Telefon, E-Mail), „Weiter“/„Fertig“-Taste und Scrollen, damit das Feld über der Tastatur bleibt.
/** @type {[RegExp, Record<string, string>][]} */
const REGELN = [
  [/mail/, { inputmode: 'email', autocapitalize: 'none', autocorrect: 'off', spellcheck: 'false' }],
  [/telefon|handy|mobil|phone|rufnummer/, { inputmode: 'tel' }],
  [/\bplz\b|postleitzahl/, { inputmode: 'numeric' }],
  [/betrag|preis|summe|netto|brutto|stunden|menge|anzahl|prozent|rabatt|cent|euro|kosten|km\b/, { inputmode: 'decimal' }],
];

/** Setzt inputmode & Co. an Textfeldern, die noch keine Vorgabe haben. Ändert nie den Typ und setzt kein Autovervollständigen (Kundendaten sollen nicht mit eigenen Adressen gefüllt werden). */
export function tastaturHinweise(wurzel = document) {
  wurzel.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]):not([type=range]):not([type=date]):not([type=datetime-local]):not([type=time]):not([type=password]),textarea').forEach((el) => {
    const f = /** @type {HTMLInputElement} */ (el);
    if (f.dataset.tastatur) return;
    f.dataset.tastatur = '1';
    const text = [f.type, f.name, f.id, f.placeholder, f.getAttribute('aria-label')].join(' ').toLowerCase();
    if (f.tagName === 'INPUT' && !f.hasAttribute('inputmode')) {
      if (f.type === 'email') { f.setAttribute('inputmode', 'email'); f.setAttribute('autocapitalize', 'none'); }
      else if (f.type === 'tel') f.setAttribute('inputmode', 'tel');
      else if (f.type === 'number') f.setAttribute('inputmode', /\.|,/.test(f.step || '') || f.step === 'any' ? 'decimal' : 'numeric');
      else if (f.type === 'search') f.setAttribute('enterkeyhint', 'search');
      else for (const [re, attr] of REGELN) if (re.test(text)) { for (const [k, v] of Object.entries(attr)) if (!f.hasAttribute(k)) f.setAttribute(k, v); break; }
    }
    if (!f.hasAttribute('enterkeyhint') && f.tagName === 'INPUT') {
      const form = f.form, felder = form ? [...form.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]),textarea,select')] : [];
      f.setAttribute('enterkeyhint', form && felder.indexOf(f) < felder.length - 1 ? 'next' : 'done');
    }
  });
}

/** Dialoge mit Formular und mindestens drei Feldern werden am Handy zur Vollseite (CSS .dlg.vollseite). */
function vollseiten() {
  document.querySelectorAll('.dlg:not(.vollseite)').forEach((d) => {
    const n = d.querySelectorAll('form input:not([type=hidden]):not([type=checkbox]):not([type=radio]),form select,form textarea').length;
    if (n >= 3) d.classList.add('vollseite');
  });
}

export function tastatur() {
  if (typeof document === 'undefined') return;
  let geplant = false;
  const plane = () => { if (geplant) return; geplant = true; requestAnimationFrame(() => { geplant = false; tastaturHinweise(); vollseiten(); }); };
  new MutationObserver(plane).observe(document.body, { childList: true, subtree: true });
  plane();
  // Fokus in ein Feld: nach dem Einblenden der Tastatur in die Mitte scrollen (nur Handy)
  document.addEventListener('focusin', (e) => {
    const t = e.target instanceof HTMLElement ? e.target : null;
    if (!t || !t.matches('input,textarea,select') || !window.matchMedia('(max-width: 700px)').matches) return;
    window.setTimeout(() => { if (document.activeElement === t) t.scrollIntoView({ block: 'center', behavior: 'smooth' }); }, 320);
  });
}
