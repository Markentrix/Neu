// Anmeldung ohne Passwort (Fingerabdruck, Face-ID, Gerätesperre). Aus common.js ausgelagert; common.js reicht alles weiter.
import { api, datum, h, melde } from './common.js';

// ---------------------------------------------------------------- Passkey (Fingerabdruck, Face-ID, Geräte-PIN)
const pkBytes = (s) => { const p = '='.repeat((4 - s.length % 4) % 4), r = atob((s + p).replace(/-/g, '+').replace(/_/g, '/')); return Uint8Array.from(r, c => c.charCodeAt(0)); };
const pkText = (buf) => { let t = ''; for (const b of new Uint8Array(buf)) t += String.fromCharCode(b); return btoa(t).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); };
export const passkeyGeht = () => typeof window !== 'undefined' && !!window.PublicKeyCredential && !!navigator.credentials;

/** Anmeldung ohne Passwort. Gibt das Ziel (z. B. „/app“) zurück. Wirft einen Error mit verständlichem Text. */
export async function passkeyAnmelden(bleiben = false) {
  const o = await api('/api/passkey/login/start', { method: 'POST', body: {} });
  let c;
  try {
    c = await navigator.credentials.get({ publicKey: { challenge: pkBytes(o.challenge), rpId: o.rpId, timeout: o.timeout, userVerification: 'required', allowCredentials: [] } });
  } catch (e) {
    throw new Error(e && e.name === 'NotAllowedError' ? 'Abgebrochen oder auf diesem Gerät ist kein Passkey vorhanden. Melden Sie sich mit dem Passwort an und richten Sie unter „Konto“ einen Passkey ein.' : 'Die Passkey-Anmeldung hat nicht geklappt.');
  }
  const pc = /** @type {PublicKeyCredential} */ (c), r = /** @type {AuthenticatorAssertionResponse} */ (pc.response);
  const res = await api('/api/passkey/login/fertig', { method: 'POST', body: { id: pkText(pc.rawId), clientDataJSON: pkText(r.clientDataJSON), authenticatorData: pkText(r.authenticatorData), signature: pkText(r.signature) } });
  return res.ziel;
}

/** Passkey auf diesem Gerät einrichten (Konto angemeldet). */
export async function passkeyEinrichten(name) {
  const o = await api('/api/passkey/registrieren/start', { method: 'POST', body: {} });
  let c;
  try {
    c = await navigator.credentials.create({ publicKey: { challenge: pkBytes(o.challenge), rp: o.rp, user: { id: pkBytes(o.user.id), name: o.user.name, displayName: o.user.displayName }, pubKeyCredParams: o.pubKeyCredParams,
      excludeCredentials: o.excludeCredentials.map(x => ({ type: 'public-key', id: pkBytes(x.id) })), timeout: o.timeout, attestation: 'none', authenticatorSelection: o.authenticatorSelection } });
  } catch (e) {
    throw new Error(e && e.name === 'InvalidStateError' ? 'Auf diesem Gerät ist schon ein Passkey eingerichtet.' : e && e.name === 'NotAllowedError' ? 'Abgebrochen. Zum Einrichten bitte das Gerät bestätigen (Fingerabdruck, Gesicht oder PIN).' : 'Das Einrichten hat nicht geklappt. Hat Ihr Gerät eine Bildschirmsperre?');
  }
  const r = /** @type {AuthenticatorAttestationResponse} */ (/** @type {PublicKeyCredential} */ (c).response);
  await api('/api/passkey/registrieren/fertig', { method: 'POST', body: { clientDataJSON: pkText(r.clientDataJSON), attestationObject: pkText(r.attestationObject), name: name || null } });
}

/** Karte „Anmeldung mit Fingerabdruck / Face-ID“ für die Konto-Seiten. */
export function passkeyKarte() {
  const m = h('div'), box = h('div');
  const laden = async () => {
    let liste = [];
    try { liste = await api('/api/passkey'); } catch (e) { melde(m, e.message); return; }
    box.replaceChildren(
      liste.length ? h('ul', { class: 'prio' }, liste.map(p => h('li', {}, h('div', { class: 'pt' }, h('b', {}, p.name), h('span', { class: 'small muted' }, 'eingerichtet am ' + datum(p.erstellt_am) + (p.zuletzt_am ? ' · zuletzt benutzt ' + datum(p.zuletzt_am) : ''))),
        h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('Diesen Passkey entfernen?')) return; try { await api('/api/passkey/' + p.id, { method: 'DELETE' }); laden(); } catch (x) { melde(m, x.message); } } }, 'Entfernen'))))
        : h('p', { class: 'muted' }, 'Noch kein Passkey eingerichtet.'),
      passkeyGeht() ? h('p', {}, h('button', { class: 'btn', onclick: async () => {
        const name = (prompt('Wie soll das Gerät heißen? (zum Beispiel „Mein Handy“)', /iphone|ipad/i.test(navigator.userAgent) ? 'Mein iPhone' : /android/i.test(navigator.userAgent) ? 'Mein Android-Handy' : 'Dieser Computer') || '').trim();
        if (!name) return;
        try { await passkeyEinrichten(name); melde(m, 'Eingerichtet. Ab jetzt können Sie sich auf der Anmeldeseite mit „Mit Fingerabdruck / Face-ID anmelden“ einloggen.', 'ok'); laden(); } catch (x) { melde(m, x.message); }
      } }, 'Passkey auf diesem Gerät einrichten')) : h('p', { class: 'small muted' }, 'Dieser Browser unterstützt keine Passkeys. Nutzen Sie Chrome oder Safari in einer aktuellen Version.'));
  };
  laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Anmeldung mit Fingerabdruck oder Face-ID (Passkey)'),
    h('p', { class: 'small muted' }, 'Kein Passwort mehr eintippen: Sie bestätigen die Anmeldung mit Fingerabdruck, Gesicht oder der Gerätesperre. Das ist schneller und sicherer als ein Passwort und zählt als Zwei-Faktor-Anmeldung. Richten Sie es am besten auf jedem Gerät ein, das Sie benutzt.'), m, box);
}
