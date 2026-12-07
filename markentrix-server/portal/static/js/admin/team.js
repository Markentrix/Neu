// Team-Übersicht „Wer steht wo?“: Ampel, Fortschritt, Rolle bestätigen und Erinnern je Vertriebler.
import { h, api, melde, toast } from '../common.js';

const ROLLE = { setter: 'Setter', closer: 'Closer', beides: 'Setter und Closer', leiter: 'Leiter' };
const AMPEL = { rot: ['bad', '● Jetzt kümmern'], gelb: ['warn', '● Im Blick'], gruen: ['ok', '● Läuft'] };
const vor = (z) => { if (!z) return 'noch nie'; const t = Math.floor((Date.now() - new Date(z).getTime()) / 864e5); return t <= 0 ? 'heute' : t === 1 ? 'gestern' : 'vor ' + t + ' Tagen'; };

export async function teamKarte() {
  const box = h('div', { class: 'card' }), m = h('div');
  const laden = async () => {
    const d = await api('/api/admin/vertrieb/team');
    const aktion = async (fn, ok) => { try { await fn(); toast(ok, 'ok'); await laden(); } catch (x) { melde(m, x.message); } };
    const zeile = (z) => h('tr', {},
      h('td', {}, h('a', { href: '#partner/' + z.id }, z.name), h('br'), h('span', { class: 'small muted' }, (ROLLE[z.rolle] || z.rolle) + (z.status !== 'aktiv' ? ' · ' + z.status : ''))),
      h('td', {}, h('span', { class: 'pill ' + AMPEL[z.ampel][0] }, AMPEL[z.ampel][1]), h('br'), h('span', { class: 'small' }, z.hinweis)),
      h('td', {}, h('progress', { max: z.gesamt, value: z.erledigt, 'aria-label': 'Startschritte' }), h('br'), h('span', { class: 'small muted' }, z.erledigt + ' von ' + z.gesamt)),
      h('td', { class: 'small' }, 'Aktiv: ' + vor(z.letzte_aktivitaet || z.letzter_login), h('br'), z.anrufe_7t + ' Anrufe (7 Tage)'),
      h('td', {}, h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' },
        z.rolle_offen && z.vorschlag !== 'einarbeiten' ? h('button', { class: 'btn small', onclick: () => confirm((z.vorschlag_text || '') + ' für ' + z.name + ' bestätigen?') && aktion(() => api('/api/admin/vertrieb/partner/' + z.id + '/eignung/bestaetigen', { method: 'POST', body: { rolle: z.vorschlag } }), 'Rolle bestätigt. ' + z.name + ' wurde benachrichtigt.') }, 'Als ' + z.vorschlag_text + (z.sicherheit === 'knapp' ? ' (knapp)' : '') + ' bestätigen') : '',
        z.ampel !== 'gruen' ? h('button', { class: 'btn sec small', onclick: () => { if (!confirm('Erinnerung an ' + z.name + ' senden (Push und Glocke)?')) return; const mail = confirm('Zusätzlich per E-Mail senden?'); aktion(() => api('/api/admin/vertrieb/partner/' + z.id + '/erinnern', { method: 'POST', body: { per_mail: mail } }), 'Erinnerung gesendet.'); } }, 'Erinnern') : '')));
    box.replaceChildren(h('h2', {}, 'Team: Wer steht wo?', h('span', { class: 'pill bad', style: 'margin-left:8px' }, d.zahl.rot + ' rot'), h('span', { class: 'pill warn', style: 'margin-left:4px' }, d.zahl.gelb + ' gelb'), h('span', { class: 'pill ok', style: 'margin-left:4px' }, d.zahl.gruen + ' grün')), m,
      d.team.length ? h('div', { class: 'tablewrap' }, h('table', {}, h('thead', {}, h('tr', {}, ['Vertriebler', 'Stand', 'Start', 'Aktivität', 'Aktion'].map(t => h('th', {}, t)))), h('tbody', {}, d.team.map(zeile)))) : h('p', { class: 'muted' }, 'Noch keine Vertriebler.'),
      d.team.some(z => z.ampel === 'rot' && z.hat_zugang) ? h('p', {}, h('button', { class: 'btn sec small', onclick: () => { const ziel = d.team.filter(z => z.ampel === 'rot' && z.hat_zugang); if (!confirm(ziel.length + ' Vertriebler mit roter Ampel jetzt erinnern (Push und Glocke)?')) return; aktion(async () => { for (const z of ziel) { try { await api('/api/admin/vertrieb/partner/' + z.id + '/erinnern', { method: 'POST', body: { per_mail: false } }); } catch (x) { /* heute schon erinnert: überspringen */ } } }, 'Erinnerungen verschickt (wer heute schon erinnert wurde, wurde übersprungen).'); } }, 'Alle roten erinnern')) : '',
      h('p', { class: 'small muted' }, 'Rot: nichts passiert oder Einladung unbeantwortet. Gelb: im Start oder wartet auf dich. Erinnerungen gehen höchstens einmal am Tag an dieselbe Person.'));
  };
  try { await laden(); } catch (x) { box.replaceChildren(h('h2', {}, 'Team'), h('div', { class: 'msg err' }, x.message)); }
  return box;
}
