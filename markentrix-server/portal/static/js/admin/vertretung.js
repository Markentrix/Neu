import { h, api, melde, zeit } from '../common.js';
import { knopf } from './kern.js';

/** Notfall-Vertretung: ein vorbereiteter Admin-Zugang, der erst bei Bedarf freigeschaltet wird (Standard aus). */
export async function vertretungKarte() {
  let d;
  try { d = await api('/api/admin/vertretung'); } catch (x) { return ''; }       // nur Vollzugriff-Admins
  const m = h('div', { role: 'status' });
  const wahl = h('select', {}, h('option', { value: '' }, 'Keine Vertretung'), d.kandidaten.map(k => h('option', { value: k.id, selected: d.zugang && d.zugang.id === k.id }, (k.name ? k.name + ' · ' : '') + k.email)));
  const auto = h('input', { type: 'checkbox', checked: d.automatik, style: 'width:auto' }), tage = h('input', { type: 'number', min: 7, max: 90, value: d.tage, style: 'width:90px' });
  const los = async (pfad, ok) => { try { await api('/api/admin/vertretung' + pfad, { method: 'POST' }); location.reload(); } catch (x) { melde(m, x.message); } return ok; };
  return h('div', { class: 'card' }, h('h2', {}, 'Vertretung im Notfall'),
    h('p', { class: 'small muted' }, 'Falls du länger ausfällst: Lege unter „Team“ einen Admin-Zugang für deine Vertretung an (die Person muss ihr Passwort gesetzt haben) und wähle ihn hier aus. Der Zugang wird gesperrt und bleibt es, bis du ihn freischaltest oder, wenn du die Automatik einschaltest, bis sich ' + 'alle anderen Vollzugriff-Admins die eingestellte Zeit nicht gemeldet haben. Du wirst ' + d.warnung_tage + ' Tage vorher per Mail gewarnt. Die Vertretung hat genau die Rechte, die ihr Zugang hat. Ab Werk ist alles aus.'),
    h('label', {}, 'Vertretung'), wahl,
    h('label', { style: 'display:flex;gap:8px;align-items:center' }, auto, 'Automatisch freischalten nach'), h('div', { class: 'row' }, tage, h('span', {}, 'Tagen ohne Lebenszeichen (7 bis 90)')),
    d.zugang ? h('p', { class: 'small' }, d.zugang.email + ': ' + (d.aktiviert_am ? 'freigeschaltet seit ' + zeit(d.aktiviert_am) + (d.art === 'automatik' ? ' (automatisch)' : ' (von Hand)') : 'gesperrt (wartet)') + (d.lebenszeichen ? ' · dein letztes Lebenszeichen: ' + zeit(d.lebenszeichen) : '')) : '', m,
    h('div', { class: 'row' }, knopf('Speichern', async () => {
      if (wahl.value && !confirm('Der Zugang dieser Person wird jetzt gesperrt, bis er gebraucht wird. Fortfahren?')) return;
      try { await api('/api/admin/vertretung', { method: 'PUT', body: { benutzer_id: wahl.value || null, automatik: auto.checked, tage: Number(tage.value) } }); location.reload(); } catch (x) { melde(m, x.message); }
    }, 'btn'),
    d.zugang && !d.aktiviert_am ? knopf('Jetzt freischalten', () => confirm('Die Vertretung bekommt sofort Zugang und eine Mail. Jetzt freischalten?') && los('/aktivieren')) : '',
    d.zugang && d.aktiviert_am ? knopf('Wieder sperren', () => los('/sperren')) : ''));
}
