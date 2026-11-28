import { h, api, zeit } from './common.js';

const ART = { passwort: 'Passwort', passkey: 'Passkey', link: 'Anmelde-Link' };
const GRUND = { passwort: 'falsches Passwort', code: 'falscher Code', gesperrt: 'Konto gesperrt', inaktiv: 'Zugang nicht aktiv', passkey: 'Passkey abgelehnt' };

/** Karte „Anmeldungen“: wer hat sich wann angemeldet (Gerät, gekürzte IP) und gab es Fehlversuche. `url` liefert { eintraege, fehler_7_tage, erfolge_7_tage }. */
export async function anmeldungenKarte(url, titel = 'Anmeldungen', mitName = true) {
  const d = await api(url).catch(() => null);
  if (!d) return '';
  const kopf = h('div', { class: 'row', style: 'align-items:center;gap:8px;flex-wrap:wrap' }, h('h2', { class: 'grow', style: 'margin:0' }, titel),
    d.fehler_7_tage ? h('span', { class: 'pill bad' }, d.fehler_7_tage + ' Fehlversuch' + (d.fehler_7_tage === 1 ? '' : 'e') + ' in 7 Tagen') : h('span', { class: 'pill ok' }, 'keine Fehlversuche in 7 Tagen'));
  if (!d.eintraege.length) return h('div', { class: 'card' }, kopf, h('p', { class: 'small muted' }, 'Noch keine Anmeldungen protokolliert (das Protokoll beginnt mit dem Update).'));
  const tab = h('table', {}, h('thead', {}, h('tr', {}, ['Zeit', ...(mitName ? ['Zugang'] : []), 'Weg', 'Gerät', 'IP (gekürzt)', 'Ergebnis'].map(t => h('th', {}, t)))),
    h('tbody', {}, d.eintraege.map(x => h('tr', {}, h('td', {}, zeit(x.zeit)), ...(mitName ? [h('td', {}, x.name || x.email, h('div', { class: 'small muted' }, x.email))] : []), h('td', {}, ART[x.art] || x.art), h('td', {}, x.geraet || ''), h('td', {}, x.ip || ''),
      h('td', {}, x.ok ? h('span', { class: 'pill ok' }, 'angemeldet') : h('span', { class: 'pill bad' }, GRUND[x.grund] || 'fehlgeschlagen'))))));
  return h('div', { class: 'card' }, kopf, h('p', { class: 'small muted' }, 'Letzte Anmeldung: ' + zeit(d.eintraege[0].zeit) + '. Das Protokoll wird nach 180 Tagen gelöscht.'),
    h('details', {}, h('summary', {}, 'Alle anzeigen'), h('div', { class: 'tablewrap' }, tab)));
}
