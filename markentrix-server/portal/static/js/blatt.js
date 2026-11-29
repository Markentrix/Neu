// Blätter am Handy: Dialog am Kopf nach unten ziehen schließt ihn; bei Vollseiten schließt ein Wisch vom linken Rand (wie „Zurück“). Dazu: Zahl am App-Symbol nach jedem Seitenwechsel auffrischen.
import { badgeAktualisieren } from './common.js';

const SCHWELLE = 90;

function schliessen(dlg) {
  const k = dlg.querySelector('.dlgkopf button[aria-label="Schließen"]');
  if (k instanceof HTMLElement) k.click();
}

export function blaetter() {
  if (typeof document === 'undefined') return;
  /** @type {{dlg: HTMLElement, x: number, y: number, art: 'ziehen' | 'rand', aktiv: boolean, d: number} | null} */
  let z = null;
  const reset = (dlg) => { dlg.style.transition = 'transform .18s ease-out'; dlg.style.transform = ''; setTimeout(() => { dlg.style.transition = ''; }, 200); };
  document.addEventListener('touchstart', (e) => {
    z = null;
    if (!window.matchMedia('(max-width: 700px)').matches || e.touches.length !== 1) return;
    const t = e.target instanceof Element ? e.target : null, dlg = t && /** @type {HTMLElement|null} */ (t.closest('.dlg'));
    if (!t || !dlg) return;
    const x = e.touches[0].clientX, y = e.touches[0].clientY;
    if (dlg.classList.contains('vollseite')) { if (x < 24) z = { dlg, x, y, art: 'rand', aktiv: false, d: 0 }; }
    else if (t.closest('.dlgkopf') && !t.closest('button, a, input')) z = { dlg, x, y, art: 'ziehen', aktiv: false, d: 0 };
  }, { passive: true });
  document.addEventListener('touchmove', (e) => {
    if (!z) return;
    const dx = e.touches[0].clientX - z.x, dy = e.touches[0].clientY - z.y;
    if (z.art === 'ziehen') {
      if (!z.aktiv && (dy < 8 || Math.abs(dx) > dy)) { if (Math.abs(dx) > 14) z = null; return; }
      z.aktiv = true; z.d = Math.max(0, dy); z.dlg.style.transform = 'translateY(' + z.d + 'px)';
    } else {
      if (!z.aktiv && (dx < 10 || Math.abs(dy) > dx)) { if (Math.abs(dy) > 14) z = null; return; }
      z.aktiv = true; z.d = Math.max(0, dx); z.dlg.style.transform = 'translateX(' + z.d + 'px)';
    }
  }, { passive: true });
  const ende = () => {
    if (!z) return;
    const { dlg, d, aktiv } = z; z = null;
    if (aktiv && d >= SCHWELLE) { try { navigator.vibrate?.(8); } catch { /* egal */ } schliessen(dlg); } else if (aktiv) reset(dlg);
  };
  document.addEventListener('touchend', ende);
  document.addEventListener('touchcancel', () => { if (z) { reset(z.dlg); z = null; } });

  let t0 = 0;
  window.addEventListener('hashchange', () => { clearTimeout(t0); t0 = window.setTimeout(() => { if (document.visibilityState === 'visible') badgeAktualisieren(); }, 900); });
}
