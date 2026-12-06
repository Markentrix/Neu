// Mail-Qualitäts-Check: Beispiele der Vertriebsmails an die eigene Adresse und DNS-Prüfung der Absenderdomain.
import { h, api, melde } from '../common.js';

const DNS = { ok: ['ok', 'in Ordnung'], warn: ['warn', 'prüfen'], fehlt: ['bad', 'fehlt'], unbekannt: ['', 'unbekannt'] };

export function mailtestKarte() {
  const m = h('div'), ausgabe = h('div');
  const knopf = h('button', { type: 'button', class: 'btn', onclick: async () => {
    knopf.disabled = true; melde(m, '');
    try {
      const r = await api('/api/admin/mailtest/vertrieb', { method: 'POST' });
      if (r.fehler) { melde(m, r.fehler); return; }
      ausgabe.replaceChildren(
        h('p', { class: 'small' }, `Beispiele gingen an ${r.an}${r.absender ? ', Absender ' + r.absender : ''}. Prüfe: Kommen alle an (auch im Spam)? Stimmen Absender, Anrede (Vertriebler: „du“) und Signatur?`),
        h('ul', {}, r.mails.map(x => h('li', {}, h('span', { class: 'pill ' + (x.ok ? 'ok' : 'bad') }, x.ok ? 'gesendet' : 'Fehler'), ' ' + x.titel + (x.fehler ? ': ' + x.fehler : '')))),
        r.dns ? h('p', {}, 'Absenderdomain ' + r.dns.domain + ': ', ['spf', 'dkim', 'dmarc'].map(n => h('span', { class: 'pill ' + DNS[r.dns[n]][0], style: 'margin-right:6px' }, n.toUpperCase() + ': ' + DNS[r.dns[n]][1]))) : '');
      melde(m, r.ok ? 'Alle Beispielmails wurden gesendet.' : 'Mindestens eine Mail ging nicht raus.', r.ok ? 'ok' : 'err');
    } catch (x) { melde(m, x.message); } finally { knopf.disabled = false; }
  } }, 'Vertriebsmails testen');
  return h('div', { class: 'card' }, h('h2', {}, 'Mail-Check vor dem Start'),
    h('p', { class: 'small muted' }, 'Schickt dir je ein Beispiel von Einladung, Willkommen, Closer-Zuteilung, Nachfass-Erinnerung und Gesprächserinnerung und prüft SPF, DKIM und DMARC. Mache das einmal, bevor du Vertriebler einlädst.'), m, knopf, ausgabe);
}
