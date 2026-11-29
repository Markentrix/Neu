// Face-ID-Angebot: In der installierten App am Handy einmal fragen, ob die Anmeldung künftig per Fingerabdruck oder Gesicht laufen soll.
import { h, api, passkeyGeht, passkeyEinrichten, vibriere } from './common.js';

const KEY = 'mk_passkey_angebot', PAUSE_TAGE = 14;

const gemerkt = () => { try { return localStorage.getItem(KEY); } catch { return null; } };
const merke = (w) => { try { localStorage.setItem(KEY, w); } catch { /* egal */ } };

/** Ist die Seite als App installiert (Home-Bildschirm)? */
const installiert = () => window.matchMedia('(display-mode: standalone)').matches || /** @type {any} */ (navigator).standalone === true;

/**
 * @param {{erzwingen?: boolean}} [opt] erzwingen: Prüfung auf installierte App und Pause überspringen (Test)
 */
export async function passkeyAngebot(opt = {}) {
  if (typeof document === 'undefined' || !passkeyGeht()) return;
  if (!opt.erzwingen) {
    if (!installiert() || !window.matchMedia('(max-width: 700px)').matches) return;
    const g = gemerkt();
    if (g === 'nie' || g === 'ja') return;
    if (g && Date.now() - Number(g) < PAUSE_TAGE * 864e5) return;
  }
  let liste = [];
  try { liste = await api('/api/passkey'); } catch { return; }
  if (liste.length) { merke('ja'); return; }
  if (document.getElementById('passkeyangebot')) return;
  const zu = () => box.remove();
  const meld = h('p', { class: 'small', role: 'status' });
  const box = h('div', { id: 'passkeyangebot', class: 'passkeyangebot', role: 'region', 'aria-label': 'Anmeldung mit Face-ID oder Fingerabdruck' },
    h('b', {}, 'Künftig ohne Passwort anmelden?'),
    h('p', { class: 'small' }, 'Mit Face-ID oder Fingerabdruck öffnen Sie das Portal in einer Sekunde.'),
    meld,
    h('div', { class: 'row' },
      h('button', { class: 'btn', type: 'button', onclick: async (e) => {
        const k = /** @type {HTMLButtonElement} */ (e.currentTarget); k.disabled = true;
        try { await passkeyEinrichten(/iphone|ipad/i.test(navigator.userAgent) ? 'Mein iPhone' : 'Mein Handy'); merke('ja'); vibriere(20); meld.textContent = 'Eingerichtet. Ab jetzt melden Sie sich so an.'; setTimeout(zu, 2200); }
        catch (x) { k.disabled = false; meld.textContent = x.message; }
      } }, 'Einrichten'),
      h('button', { class: 'btn sec', type: 'button', onclick: () => { merke(String(Date.now())); zu(); } }, 'Später'),
      h('button', { class: 'btn sec', type: 'button', onclick: () => { merke('nie'); zu(); } }, 'Nicht mehr fragen')));
  document.body.append(box);
}

/** Nach dem Start mit etwas Abstand anbieten, damit es die erste Ansicht nicht stört. */
export function passkeyAngebotSpaeter() { setTimeout(() => { passkeyAngebot(); }, 4000); }
