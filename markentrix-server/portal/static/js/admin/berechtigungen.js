// „Wer darf was“: Übersicht der Zugriffsrechte, direkt aus den registrierten Schnittstellen gelesen.
import { h, api } from '../common.js';
import { V, kopf, tabelle } from './kern.js';

V.berechtigungen = async () => {
  const d = await api('/api/admin/berechtigungen');
  return h('div', { class: 'stack' }, kopf('Wer darf was'),
    h('div', { class: 'card' }, h('h2', {}, 'Rollen und Schnittstellen'), h('p', { class: 'small muted' }, d.hinweis),
      tabelle([['Rolle / Schutz', z => z.beschreibung], ['Schnittstellen', z => String(z.anzahl)]], d.rollen)),
    h('div', { class: 'card' }, h('h2', {}, 'Bereiche für Mitarbeiter mit eingeschränkten Rechten'), h('p', { class: 'small muted' }, d.mitarbeiter_hinweis),
      tabelle([['Bereich', z => z.name], ['Enthaltene Admin-Module', z => z.module.join(', ') || '(alle übrigen)']], d.bereiche)),
    h('div', { class: 'card' }, h('h2', {}, 'Kundenportal: eingeschränkte Rollen'),
      h('p', {}, h('b', {}, 'Inhaber: '), d.kunde_rollen.inhaber), h('p', {}, h('b', {}, 'Büro darf: '), d.kunde_rollen.buero.join(', ')), h('p', {}, h('b', {}, 'Empfang darf: '), d.kunde_rollen.empfang.join(', '))),
    h('details', { class: 'card' }, h('summary', {}, h('b', {}, 'Schnittstellen ohne Anmeldung (' + d.oeffentlich.length + ')')),
      h('p', { class: 'small muted' }, 'Diese Pfade sind ohne Login erreichbar, meist durch einen Token, eine Signatur oder die Website-Freigabe geschützt. Prüfen, dass hier nichts steht, was nicht öffentlich sein soll.'),
      tabelle([['Pfad', z => z.pfad], ['Methoden', z => z.methoden.join(', ')]], d.oeffentlich)));
};
