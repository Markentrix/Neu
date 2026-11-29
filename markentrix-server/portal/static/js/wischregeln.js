// Wischen in Admin-Listen: ordnet Zeilen mit passenden Knöpfen die Wischrichtung zu (nach rechts = erledigen/freigeben, nach links = anrufen/öffnen).
// Gelöscht oder abgelehnt wird nie per Wischen. Das eigentliche Wischen steht in common.js (wischZeilen).
const RECHTS = /^(✓\s*|✔\s*)?(erledigt|freigeben|bestätigen|abhaken)\b/i;
const LINKS = /^(📞\s*)?(anrufen|öffnen|ansehen)\b/i;
const ZEILEN = 'table.stapel tbody tr, ul.prio > li, .heutezeile';

export function wischRegeln() {
  if (typeof document === 'undefined') return;
  let geplant = false;
  const lauf = () => {
    geplant = false;
    document.querySelectorAll(ZEILEN).forEach((z) => {
      if (z.hasAttribute('data-wischregel')) return;
      z.setAttribute('data-wischregel', '1');
      if (z.querySelector('[data-wisch]')) return;                          // schon von Hand festgelegt
      const knoepfe = [...z.querySelectorAll('button, a.btn, a[href^="tel:"]')].filter((k) => !k.hasAttribute('disabled') && !k.closest('[hidden]'));
      const setze = (k, richtung) => { if (k && !z.querySelector('[data-wisch="' + richtung + '"]')) { k.setAttribute('data-wisch', richtung); k.setAttribute('data-wisch-text', (k.textContent || '').trim()); } };
      setze(knoepfe.find((k) => RECHTS.test((k.textContent || '').trim())), 'rechts');
      setze(knoepfe.find((k) => LINKS.test((k.textContent || '').trim()) || (k.matches('a[href^="tel:"]'))), 'links');
    });
  };
  const plane = () => { if (!geplant) { geplant = true; requestAnimationFrame(lauf); } };
  new MutationObserver(plane).observe(document.body, { childList: true, subtree: true });
  plane();
}
