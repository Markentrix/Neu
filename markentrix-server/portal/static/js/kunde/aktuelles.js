import { h, api, melde, toast, leerZustand } from '../common.js';
import { V, zeige } from './kern.js';

const STATUS = { sichtbar: ['ok', 'Sichtbar'], geplant: ['warn', 'Geplant'], abgelaufen: ['', 'Abgelaufen'] };
const tag = (s) => s ? new Date(s + 'T12:00:00').toLocaleDateString('de-DE') : '';

/** Zeitraum in einem Satz: „Ab 20.04.2027 bis 08.05.2027“, „Dauerhaft“ … */
const zeitraum = (m) => {
  if (m.dauerhaft || !m.bis) return m.ab ? 'Ab ' + tag(m.ab) + ', dauerhaft' : 'Dauerhaft sichtbar';
  return (m.ab ? 'Vom ' + tag(m.ab) : 'Bis') + (m.ab ? ' bis ' : ' ') + tag(m.bis);
};

/** Zeichenzähler unter einem Feld, wird gelb kurz vor dem Limit. */
const zaehler = (el, max) => {
  const z = h('div', { class: 'small muted', 'aria-live': 'off' });
  const f = () => { z.textContent = el.value.length + ' von ' + max + ' Zeichen'; z.style.color = el.value.length > max ? 'var(--bad, #b42318)' : ''; };
  el.addEventListener('input', f); f();
  return z;
};
const feld = (label, el, tipp, z) => h('div', {}, h('label', {}, label), el, z || '', tipp ? h('div', { class: 'small muted' }, tipp) : '');

/** Aktuelles: Neuigkeiten für die Website, mit Start- und Enddatum. Die Website holt sie sich selbst. */
V.aktuelles = async () => {
  const d = await api('/api/kunde/aktuelles');
  const m = h('div'), formular = h('div');
  let bearbeiten = null;

  const bauen = (x) => {
    bearbeiten = x ? x.id : null;
    const titel = h('input', { maxlength: 60, autocomplete: 'off', 'aria-label': 'Titel', value: x ? x.titel : '' });
    const text = h('textarea', { rows: 4, maxlength: 220, 'aria-label': 'Text', placeholder: 'Zum Beispiel: Wir zeigen Ihnen den Hof, die Ponys und die Reithalle.' }, x ? x.text : '');
    const thema = h('input', { maxlength: 40, autocomplete: 'off', 'aria-label': 'Thema', placeholder: 'Aktuell', value: x && x.thema !== 'Aktuell' ? x.thema : '' });
    const ab = h('input', { type: 'date', 'aria-label': 'Sichtbar ab', value: x ? x.ab : '' });
    const bis = h('input', { type: 'date', 'aria-label': 'Sichtbar bis', value: x ? x.bis : '' });
    const dauer = h('input', { type: 'checkbox', style: 'width:auto;min-width:22px;min-height:22px', checked: x ? (x.dauerhaft || !x.bis) : true });
    const veranst = h('input', { type: 'date', 'aria-label': 'Datum der Veranstaltung', value: x ? x.datum : '' });
    const link = h('input', { maxlength: 300, autocomplete: 'off', inputmode: 'url', 'aria-label': 'Link', placeholder: 'kontakt.html oder https://…', value: x ? x.link : '' });
    const linktext = h('input', { maxlength: 40, autocomplete: 'off', 'aria-label': 'Linktext', placeholder: 'Anmelden', value: x ? x.linktext : '' });
    const bisBox = h('div', {}, feld('Sichtbar bis', bis, 'Nach diesem Tag verschwindet die Meldung von selbst.'));
    const umschalten = () => { bisBox.hidden = dauer.checked; if (dauer.checked) bis.value = ''; };
    dauer.addEventListener('change', umschalten); umschalten();
    const speichern = async (ev) => {
      const b = ev.currentTarget; b.disabled = true;
      const body = { titel: titel.value, text: text.value, thema: thema.value, ab: ab.value, bis: dauer.checked ? '' : bis.value, dauerhaft: dauer.checked, datum: veranst.value, link: link.value, linktext: linktext.value };
      try {
        await api('/api/kunde/aktuelles' + (bearbeiten ? '/' + bearbeiten : ''), { method: bearbeiten ? 'PUT' : 'POST', body });
        toast(bearbeiten ? 'Meldung gespeichert. Sie ist gleich auf Ihrer Website.' : 'Meldung angelegt. Sie ist im gewählten Zeitraum auf Ihrer Website.', 'ok'); zeige();
      } catch (e) { melde(m, e.message); b.disabled = false; m.scrollIntoView({ block: 'nearest' }); }
    };
    formular.replaceChildren(h('div', { class: 'card', id: 'aktuelles-formular' }, h('h2', {}, x ? 'Meldung ändern' : 'Neue Meldung'), h('div', { class: 'stack' },
      feld('Titel', titel, '', zaehler(titel, 60)), feld('Text', text, 'Nur Text, keine Formatierung.', zaehler(text, 220)),
      feld('Thema (optional)', thema, 'Ein Stichwort, zum Beispiel „Veranstaltung“. Leer = „Aktuell“.'),
      h('label', { style: 'display:flex;gap:10px;align-items:center;color:inherit;font-weight:400;min-height:44px' }, dauer, 'Dauerhaft anzeigen'),
      feld('Sichtbar ab (optional)', ab, 'Leer = sofort sichtbar.'), bisBox,
      feld('Datum der Veranstaltung (optional)', veranst, 'Wird an der Meldung angezeigt.'),
      feld('Link (optional)', link, 'Eine Seite Ihrer Website oder eine https-Adresse.'), feld('Linktext (optional)', linktext),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, h('button', { class: 'btn', style: 'min-height:48px', onclick: speichern }, x ? 'Änderung speichern' : 'Meldung speichern'),
        x ? h('button', { class: 'btn sec', style: 'min-height:48px', onclick: () => { bauen(null); } }, 'Abbrechen') : ''))));
    if (x) formular.scrollIntoView({ block: 'start' });
  };
  bauen(null);

  const karte = (x) => h('div', { class: 'card', style: 'margin:8px 0' },
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center' }, h('span', { class: 'pill ' + STATUS[x.status][0] }, STATUS[x.status][1]), h('span', { class: 'small muted' }, x.thema)),
    h('h3', { style: 'margin:6px 0 2px;overflow-wrap:anywhere' }, x.titel), h('p', { style: 'margin:0 0 6px;overflow-wrap:anywhere' }, x.text),
    h('p', { class: 'small muted', style: 'margin:0 0 8px' }, zeitraum(x) + (x.datum ? ' · Veranstaltung am ' + tag(x.datum) : '') + (x.link ? ' · Link: ' + x.link : '')),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
      h('button', { class: 'btn sec', style: 'min-height:44px', onclick: () => bauen(x) }, 'Ändern'),
      h('button', { class: 'btn sec', style: 'min-height:44px', onclick: async () => {
        if (!confirm('Meldung „' + x.titel + '“ löschen? Das lässt sich nicht rückgängig machen.')) return;
        try { await api('/api/kunde/aktuelles/' + x.id, { method: 'DELETE' }); toast('Meldung gelöscht.', 'ok'); zeige(); } catch (e) { melde(m, e.message); }
      } }, 'Löschen')));
  const aktiv = d.meldungen.filter(x => x.status !== 'abgelaufen'), alt = d.meldungen.filter(x => x.status === 'abgelaufen');
  return h('div', { class: 'stack' }, h('div', { class: 'top' }, h('h1', {}, 'Aktuelles')), m,
    h('div', { class: 'card' }, h('p', { style: 'margin:0' }, 'Neuigkeiten für Ihre Website: Termine, Veranstaltungen, Hinweise. Mit Start- und Enddatum erscheinen und verschwinden sie von selbst. Ohne Enddatum bleibt eine Meldung dauerhaft.')),
    formular,
    h('h2', {}, 'Meine Meldungen'),
    aktiv.length ? h('div', {}, aktiv.map(karte)) : leerZustand('Noch keine aktuelle Meldung. Legen Sie oben Ihre erste an.'),
    alt.length ? h('details', { class: 'card' }, h('summary', { style: 'min-height:44px;display:flex;align-items:center' }, 'Abgelaufene Meldungen (' + alt.length + ')'), h('div', {}, alt.map(karte))) : '');
};
