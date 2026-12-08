// Verzeichnis der Verarbeitungstätigkeiten (Art. 30 DSGVO): Entwurf aus dem Portal, Notizen und eigene Tätigkeiten, PDF für den Anwalt.
import { h, api, melde } from '../common.js';
import { V, kopf, knopf, tabelle } from './kern.js';

V.verzeichnis = async () => {
  const d = await api('/api/admin/verzeichnis'), m = h('div');
  const notiz = {};
  const eigene = d.eigene.filter((e) => !e.standard).map((e) => ({ ...e }));
  const feldNotiz = (e) => { const i = h('input', { maxlength: 1000, value: e.notiz || '', 'aria-label': 'Notiz zu ' + e.name }); notiz[e.id] = i; return i; };
  const karte = (e) => h('details', { style: 'margin:6px 0' }, h('summary', {}, h('b', {}, e.name), h('span', { class: 'small muted' }, ' · ' + e.zweck)),
    h('p', {}, h('b', {}, 'Betroffene: '), e.betroffene), h('p', {}, h('b', {}, 'Daten: '), e.daten), h('p', {}, h('b', {}, 'Rechtsgrundlage: '), e.grundlage),
    h('p', {}, h('b', {}, 'Empfänger: '), e.empfaenger), h('p', {}, h('b', {}, 'Löschfrist: '), e.frist), h('label', {}, 'Notiz (z. B. Anmerkung des Anwalts)'), feldNotiz(e));
  const name = h('input', { maxlength: 120, 'aria-label': 'Name der Tätigkeit', placeholder: 'Name der Tätigkeit' }), zweck = h('input', { maxlength: 500, 'aria-label': 'Zweck', placeholder: 'Zweck' });
  const am = h('input', { type: 'date', value: d.geprueft_am, 'aria-label': 'Zuletzt geprüft am' }), von = h('input', { maxlength: 120, value: d.geprueft_von, 'aria-label': 'Geprüft von', placeholder: 'z. B. Rechtsanwalt …' });
  const liste = h('div');
  const zeichne = () => liste.replaceChildren(...eigene.map((e, i) => h('p', {}, h('b', {}, e.name), ' · ' + e.zweck + ' ', knopf('Entfernen', () => { eigene.splice(i, 1); zeichne(); }))));
  zeichne();
  const speichern = async () => {
    const n = {}; for (const [k, i] of Object.entries(notiz)) if (i.value.trim()) n[k] = i.value;
    try { await api('/api/admin/verzeichnis', { method: 'PUT', body: { notizen: n, eigene: eigene.map(({ name: a, zweck: b, betroffene, daten, grundlage, empfaenger, frist }) => ({ name: a, zweck: b, betroffene: betroffene || '', daten: daten || '', grundlage: grundlage || '', empfaenger: empfaenger || '', frist: frist || '' })), geprueft_am: am.value, geprueft_von: von.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'stack' }, kopf('Verarbeitungsverzeichnis', h('a', { class: 'btn', href: '/api/admin/verzeichnis/verzeichnis.pdf', target: '_blank', rel: 'noopener' }, 'Als PDF')),
    h('div', { class: 'card' }, h('p', { class: 'small muted' }, d.hinweis), h('p', {}, h('b', {}, 'Verantwortlicher: '), d.verantwortlicher.name + ', ' + d.verantwortlicher.anschrift)),
    h('div', { class: 'card' }, h('h2', {}, 'Als Verantwortlicher (Art. 30 Abs. 1)'), d.eigene.map(karte)),
    h('div', { class: 'card' }, h('h2', {}, 'Im Auftrag für Kunden (Art. 30 Abs. 2)'), h('p', { class: 'small muted' }, 'Aktuell ' + d.auftraggeber_anzahl + ' Auftraggeber. ' + d.drittland),
      tabelle([['Tätigkeit', z => z.name], ['Kategorien', z => z.kategorien], ['Betroffene', z => z.betroffene]], d.auftrag), h('p', { class: 'small muted' }, d.tom)),
    h('div', { class: 'card' }, h('h2', {}, 'Eingesetzte Dienstleister'), tabelle([['Dienstleister', z => z.name], ['Zweck', z => z.zweck], ['Standort', z => z.ort], ['Garantien', z => z.garantien]], d.dienstleister)),
    h('div', { class: 'card' }, h('h2', {}, 'Eigene Ergänzungen'), liste, h('div', { class: 'form2' }, name, zweck),
      h('p', {}, knopf('Tätigkeit hinzufügen', () => { if (name.value.trim().length < 3 || !zweck.value.trim()) return melde(m, 'Name und Zweck angeben.'); eigene.push({ id: 'neu', name: name.value.trim(), zweck: zweck.value.trim() }); name.value = ''; zweck.value = ''; zeichne(); }))),
    h('div', { class: 'card' }, h('h2', {}, 'Prüfung'), h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Zuletzt geprüft am'), am), h('div', {}, h('label', {}, 'Geprüft von'), von)), m, h('p', {}, knopf('Speichern', speichern, 'btn'))));
};
