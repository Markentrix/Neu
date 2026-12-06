// Vertriebler entfernen: zeigt vorher, was gelöscht wird und was aus Nachweisgründen bleibt.
import { h, api, melde } from '../common.js';
import { knopf, bestaetigtOhneReload } from './kern.js';

export async function loeschKarte(pid, p) {
  const m = h('div'), l = await api('/api/admin/vertrieb/partner/' + pid + '/loeschpruefung');
  const behalten = Object.entries(l.behalten).map(([k, n]) => n + ' ' + k).join(', ');
  const text = l.art === 'geloescht'
    ? 'Der Vertriebler und sein Zugang werden vollständig gelöscht. Zugeordnete Leads (' + l.leads + ') und Kunden (' + l.kunden + ') bleiben bei dir, nur die Zuordnung entfällt.'
    : 'Aus Nachweis- und Aufbewahrungsgründen bleiben: ' + behalten + '. Deshalb wird der Vertriebler nicht gelöscht, sondern beendet und gesperrt: Zugang weg, E-Mail, Telefon und Notizen geleert. '
      + 'Offene Leads (' + l.leads + ') gehen an dich zurück, die Zuordnung zu Kunden (' + l.kunden + ') bleibt, damit laufende Provisionen korrekt bleiben.';
  const frage = (l.art === 'geloescht' ? '„' + p.name + '“ endgültig löschen?' : '„' + p.name + '“ beenden und sperren? Die Aufbewahrungsdaten bleiben erhalten.') + '\n\n' + text;
  return h('div', { class: 'card' }, h('h2', {}, 'Vertriebler entfernen'), h('p', { class: 'small muted' }, text), m,
    knopf(l.art === 'geloescht' ? 'Endgültig löschen' : 'Beenden und sperren', () => confirm(frage) && bestaetigtOhneReload(m, async () => {
      const r = await api('/api/admin/vertrieb/partner/' + pid, { method: 'DELETE' });
      melde(m, r.art === 'geloescht' ? 'Vertriebler gelöscht.' : 'Vertriebler beendet und gesperrt.', 'ok');
      setTimeout(() => { location.hash = '#vertrieb'; }, 800);
    }), 'bad'));
}
