import { h, api, dialog, melde, zeit } from '../common.js';
import { knopf } from './kern.js';
import { terminvorschlagKarte } from './terminvorschlag.js';

/** Mögliche Dubletten zu diesem Lead zeigen; „Hierher zusammenführen“ übernimmt Verlauf, Angebote und Termine des anderen Leads und löscht ihn. */
export async function dublettenDialog(lid, firma) {
  const liste = await api('/api/admin/leads/' + lid + '/dubletten');
  const m = h('div');
  const grund = (z) => [z.gleiche_mail ? 'gleiche E-Mail' : '', z.gleiche_nummer ? 'gleiche Nummer' : '', z.gleiche_firma ? 'gleiche Firma und PLZ' : ''].filter(Boolean).join(', ');
  const inhalt = liste.length ? h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Behalten wird „' + firma + '“. Der andere Lead wird eingearbeitet und danach gelöscht. Leere Felder werden ergänzt. Das lässt sich nicht rückgängig machen.'),
    ...liste.map(z => h('div', { class: 'card' }, h('b', {}, z.firma), ' ', h('span', { class: 'pill' }, z.status), h('div', { class: 'small muted' }, [z.ansprechpartner, z.email, z.telefon, z.ort].filter(Boolean).join(' · ')),
      h('div', { class: 'small' }, 'Treffer: ' + grund(z) + ' · angelegt ' + zeit(z.erstellt_am) + ' · ' + z.eintraege + ' Verlaufseinträge'),
      h('p', {}, knopf('Hierher zusammenführen', async () => {
        try {
          const v = await api('/api/admin/leads/' + lid + '/zusammenfuehren-vorschau?mit=' + encodeURIComponent(z.id));
          const teile = [];
          if (Object.keys(v.umgehaengt || {}).length) teile.push('Übernommen: ' + Object.entries(v.umgehaengt).map(([t, n]) => n + ' × ' + t).join(', '));
          if ((v.ergaenzt || []).length) teile.push('Leere Felder ergänzt: ' + v.ergaenzt.join(', '));
          if (Object.keys(v.felder_abweichend || {}).length) teile.push('Nicht übernommen (bleiben nur im Archiv): abweichende Felder ' + Object.entries(v.felder_abweichend).map(([k, w]) => k + ' („' + w.doppelt + '“ statt „' + w.behalten + '“)').join(', '));
          if (Object.keys(v.konflikte || {}).length) teile.push('Nicht übernommen (Archiv): ' + Object.entries(v.konflikte).map(([t, n]) => n + ' Eintrag/Einträge in ' + t).join(', '));
          if (Object.keys(v.bogen_abweichend || {}).length) teile.push('Gesprächsbogen: ' + Object.keys(v.bogen_abweichend).length + ' abweichende Antwort(en) bleiben im Archiv');
          const text = '„' + z.firma + '“ in „' + firma + '“ zusammenführen und löschen?\n\n' + (teile.join('\n') || 'Es gehen keine Daten verloren.') + '\n\nAlles, was nicht übernommen wird, wird vollständig archiviert. Das Zusammenführen lässt sich nicht rückgängig machen.';
          if (!confirm(text)) return;
          await api('/api/admin/leads/' + lid + '/zusammenfuehren', { method: 'POST', body: { mit: z.id, konflikte_bestaetigt: !!v.braucht_bestaetigung } });
          location.reload();
        } catch (x) { melde(m, x.message); }
      }, 'small')))))
    : h('p', {}, 'Keine Dubletten gefunden (geprüft wurden E-Mail, Telefonnummer sowie Firma mit PLZ).');
  dialog('Dubletten prüfen', h('div', { class: 'stack' }, inhalt, m));
}

/** Terminvorschläge senden aus einem Dialog (z. B. direkt nach einem Anruf). */
export async function terminDialog(lid, email) {
  dialog('Termine vorschlagen', await terminvorschlagKarte({ lead_id: lid }, email));
}
