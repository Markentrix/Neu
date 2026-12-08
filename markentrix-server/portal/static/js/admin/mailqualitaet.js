// Inhaltsprüfung für Mails: zeigt, woran sich Spamfilter stören (Link-Verkürzer, fremde Links, Anhang in Erstmails, fehlender Abmeldelink …).
import { h, api } from '../common.js';
import { fehler, knopf } from './kern.js';

export async function mailQualitaetKarte() {
  const m = h('div'), erg = h('div');
  const betreff = h('input', { maxlength: 300, placeholder: 'Betreff', 'aria-label': 'Betreff der Mail' }), text = h('textarea', { rows: 8, maxlength: 20000, placeholder: 'Text der Mail einfügen', 'aria-label': 'Text der Mail' });
  const erst = h('input', { type: 'checkbox', style: 'width:auto' }), anh = h('input', { type: 'checkbox', style: 'width:auto' }), wer = h('input', { type: 'checkbox', style: 'width:auto', checked: true });
  const los = async () => {
    try {
      const r = await api('/api/admin/mail-qualitaet', { method: 'POST', body: { betreff: betreff.value, text: text.value, erstmail: erst.checked, anhang: anh.checked, werbung: wer.checked } });
      m.replaceChildren(); erg.replaceChildren(h('p', {}, h('span', { class: 'pill ' + { rot: 'bad', gelb: 'warn', gruen: 'ok' }[r.ampel] }, { rot: 'Bitte ändern', gelb: 'Prüfen', gruen: 'Unauffällig' }[r.ampel])),
        r.hinweise.length ? h('ul', {}, r.hinweise.map(x => h('li', {}, h('b', {}, { hoch: 'Wichtig: ', mittel: 'Besser: ', info: 'Hinweis: ' }[x.stufe]), x.text))) : h('p', { class: 'muted small' }, 'Nichts Auffälliges gefunden. Das ist eine Orientierung, kein Garant gegen den Spam-Ordner.'));
    } catch (x) { fehler(m, x); }
  };
  return h('details', { class: 'card' }, h('summary', {}, h('h2', { style: 'display:inline' }, 'Mail-Inhalt prüfen (Spam-Merkmale)')),
    h('p', { class: 'small muted' }, 'Text einer Werbe-, Nachfass- oder Erstmail einfügen. Geprüft werden Link-Verkürzer, fremde Links, Anhang in Erstmails, Werbewörter, Betreff und der Abmeldelink. Mails mit Abmeldelink bekommen automatisch die technische Abmelde-Kopfzeile (Ein-Klick-Abmeldung).'),
    h('label', {}, 'Betreff'), betreff, h('label', {}, 'Text'), text,
    h('label', { class: 'row small' }, wer, ' Werbe- oder Nachfass-Mail (braucht Abmeldelink)'), h('label', { class: 'row small' }, erst, ' Erste Mail an diesen Empfänger'), h('label', { class: 'row small' }, anh, ' Mit Anhang'), m,
    h('p', {}, knopf('Prüfen', los, 'btn')), erg);
}
