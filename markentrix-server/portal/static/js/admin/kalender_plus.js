import { h, api, melde, toast, dialog } from '../common.js';

const TZ = 'Europe/Berlin';
const lokal = (iso) => new Date(iso).toLocaleString('sv-SE', { timeZone: TZ });
const eingabe = (iso) => lokal(iso).slice(0, 16).replace(' ', 'T');
const tagVon = (iso) => lokal(iso).slice(0, 10);
const feld = (label, el, tipp) => h('div', {}, h('label', {}, label), el, tipp ? h('div', { class: 'small muted' }, tipp) : '');
const SERIE = { '': 'Keine', taeglich: 'Täglich', woechentlich: 'Wöchentlich', monatlich: 'Monatlich', jaehrlich: 'Jährlich' };
const ERINNERUNG = { '': 'Keine', 15: '15 Minuten vorher', 30: '30 Minuten vorher', 60: '1 Stunde vorher', 120: '2 Stunden vorher', 1440: '1 Tag vorher' };

/** Zusätzliche Quellen als einheitliche Ereignisse { tag, sort, text, art, klick }. `offen` öffnet den Termin zu einer Serien-ID. */
export function plusEreignisse(m, offen, addTage) {
  const liste = [];
  for (const s of m.serien) liste.push({ tag: tagVon(s.start), sort: s.ganztag ? '00:00' : lokal(s.start).slice(11, 16), text: (s.ganztag ? 'ganztägig ' : lokal(s.start).slice(11, 16) + ' ') + '↻ ' + s.titel, art: 'termin', klick: () => offen(s.id) });
  for (const a of m.aufgaben) liste.push({ tag: a.faellig_am, sort: '98:00', text: '✓ ' + a.titel + (a.firma ? ' · ' + a.firma : ''), art: 'aufgabe', klick: () => { location.hash = '#aufgaben'; } });
  for (const r of m.rechnungen) liste.push({ tag: r.faellig_am, sort: '98:10', text: '€ Rechnung ' + r.nummer + ' fällig' + (r.firma ? ' · ' + r.firma : ''), art: 'rechnung', klick: () => { location.hash = r.kunden_id ? '#kunde/' + r.kunden_id : '#belege'; } });
  for (const g of m.signaturen) liste.push({ tag: tagVon(g.laeuft_ab_am), sort: '98:20', text: '✎ Unterschrift läuft ab: ' + g.empfaenger_name, art: 'signatur', klick: () => {} });
  return liste;
}

/** Termin anlegen oder bearbeiten. `t` = vollständiger Termin (aus GET /termine/{id}) oder Vorgabe { kunden_id | lead_id, bezug_name, teilnehmer_email, von, bis }. */
export function terminDialog(t, danach) {
  const neu = !t.id, m = h('div');
  const ganz = h('input', { type: 'checkbox', style: 'width:auto', checked: !!t.ganztag });
  const typ = () => ganz.checked ? 'date' : 'datetime-local';
  const titel = h('input', { value: t.titel || '', maxlength: 200, required: true, 'aria-label': 'Titel' });
  const von = h('input', { type: typ(), value: t.von || (t.start ? (t.ganztag ? tagVon(t.start) : eingabe(t.start)) : ''), required: true, 'aria-label': 'Beginn' });
  const bis = h('input', { type: typ(), value: t.bis || (t.ende ? (t.ganztag ? tagVon(new Date(new Date(t.ende).getTime() - 1000).toISOString()) : eingabe(t.ende)) : ''), required: true, 'aria-label': 'Ende' });
  ganz.onchange = () => { const x = typ(); for (const i of [von, bis]) { const w = i.value.slice(0, 10); i.type = x; i.value = x === 'date' ? w : w ? w + (i === von ? 'T09:00' : 'T10:00') : ''; } };
  const ort = h('input', { value: t.ort || '', maxlength: 200, 'aria-label': 'Ort', placeholder: 'z. B. Büro, Telefon, Videoanruf-Link' });
  const notiz = h('textarea', { rows: 2, maxlength: 1000, 'aria-label': 'Notiz' }, t.notiz || '');
  const serie = h('select', { 'aria-label': 'Wiederholung' }, ...Object.entries(SERIE).map(([k, n]) => h('option', { value: k, selected: (t.wiederholung || '') === k }, n)));
  const serieBis = h('input', { type: 'date', value: t.wiederholung_bis ? String(t.wiederholung_bis).slice(0, 10) : '', 'aria-label': 'Wiederholen bis' });
  const erinn = h('select', { 'aria-label': 'Erinnerung' }, ...Object.entries(ERINNERUNG).map(([k, n]) => h('option', { value: k, selected: String(t.erinnerung_min || '') === k }, n)));
  const mail = h('input', { type: 'email', value: t.teilnehmer_email || '', maxlength: 200, 'aria-label': 'E-Mail des Teilnehmers', placeholder: 'name@firma.de' });
  const lad = h('input', { type: 'checkbox', style: 'width:auto', checked: neu && !!t.teilnehmer_email });
  const bezug = t.bezug_name ? h('p', { class: 'small' }, 'Gehört zu: ', h('b', {}, t.bezug_name)) : '';
  const dlg = dialog(neu ? 'Neuer Termin' : 'Termin bearbeiten', h('form', { onsubmit: async (ev) => {
    ev.preventDefault();
    const body = { titel: titel.value, start: ganz.checked ? von.value + 'T00:00' : von.value, ende: ganz.checked ? bis.value + 'T00:00' : bis.value, ganztag: ganz.checked,
      ort: ort.value || null, notiz: notiz.value || null, wiederholung: serie.value || null, wiederholung_bis: serie.value && serieBis.value ? serieBis.value : null,
      kunden_id: t.kunden_id || null, lead_id: t.lead_id || null, teilnehmer_email: mail.value.trim() || null, einladung: lad.checked && !!mail.value.trim(), erinnerung_min: erinn.value ? Number(erinn.value) : null };
    try {
      const r = await api('/api/admin/kalender/termine' + (neu ? '' : '/' + t.id), { method: neu ? 'POST' : 'PUT', body });
      dlg.zu();
      if (r.einladung && !r.einladung.ok) toast('Gespeichert, aber die Einladung ging nicht raus: ' + r.einladung.fehler, 'err');
      else toast(r.einladung ? 'Gespeichert und Einladung gesendet.' : 'Gespeichert.', 'ok');
      danach();
    } catch (x) { melde(m, x.message); }
  } }, m, bezug, feld('Titel', titel),
  h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, ganz, 'Ganztägig'),
  h('div', { class: 'form2' }, feld('Von', von), feld('Bis', bis)),
  feld('Ort', ort), feld('Notiz (freiwillig)', notiz),
  h('div', { class: 'form2' }, feld('Wiederholung', serie), feld('Wiederholen bis (freiwillig)', serieBis)),
  feld('Erinnerung an mich', erinn, 'Als Mitteilung im Portal und auf dem Handy, wenn Push eingeschaltet ist.'),
  feld('Teilnehmer (E-Mail, freiwillig)', mail),
  h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit' }, lad, 'Einladung mit Kalenderdatei (.ics) per Mail senden'),
  h('p', { class: 'small muted' }, t.einladung_gesendet_am ? 'Einladung wurde schon einmal gesendet; bei Änderungen geht eine aktualisierte Einladung raus, wenn das Häkchen gesetzt ist.' : 'Die Mail ist mit „Ihr Markentrix-Team“ gezeichnet.'),
  h('p', { class: 'row' }, h('button', { class: 'btn' }, 'Speichern'),
    neu ? '' : h('button', { class: 'btn danger', type: 'button', onclick: async () => {
      const absage = !!t.einladung_gesendet_am && !!t.teilnehmer_email && confirm('Soll dem Teilnehmer eine Absage per Mail geschickt werden?\n\nOK = Absage senden, Abbrechen = ohne Mail löschen.');
      try { await api('/api/admin/kalender/termine/' + t.id + '?absagen=' + absage, { method: 'DELETE' }); dlg.zu(); toast('Gelöscht.', 'ok'); danach(); } catch (x) { melde(m, x.message); }
    } }, 'Löschen'))), true);
}

/** Termine zu einem Kunden oder Lead, mit Knopf „Termin anlegen“. bezug = { kunden_id } | { lead_id }. */
export async function terminKarte(bezug, name, email) {
  const q = bezug.kunden_id ? 'kunden_id=' + bezug.kunden_id : 'lead_id=' + bezug.lead_id;
  const inhalt = h('div'), box = h('div', { class: 'card' }, h('h2', {}, 'Termine'), inhalt);   // inhalt bleibt dasselbe Element, auch wenn die Karte am Handy in einen Abschnitt wandert
  const vorgabe = () => { const jetzt = new Date(Date.now() + 86400000).toLocaleDateString('sv-SE', { timeZone: TZ }); return { ...bezug, bezug_name: name, teilnehmer_email: email || '', von: jetzt + 'T10:00', bis: jetzt + 'T11:00' }; };
  const laden = async () => {
    const liste = await api('/api/admin/kalender/bezug?' + q).catch(() => []);
    inhalt.replaceChildren(h('p', {}, h('button', { class: 'btn small', type: 'button', onclick: () => terminDialog(vorgabe(), laden) }, '+ Termin anlegen')),
      liste.length ? h('ul', { class: 'liste' }, ...liste.map(x => h('li', {}, h('button', { class: 'btn sec small', type: 'button', onclick: async () => terminDialog(await api('/api/admin/kalender/termine/' + x.id), laden) },
        (x.ganztag ? tagVon(x.start) : lokal(x.start).slice(0, 16)) + ' · ' + x.titel + (x.wiederholung ? ' ↻' : '') + (x.einladung_gesendet_am ? ' ✉' : '')))))
        : h('p', { class: 'small muted' }, 'Noch keine Termine eingetragen.'));
  };
  await laden();
  return box;
}

/** Kalender-Abo für Handy und Outlook: nur lesen, geheimer Link. */
export async function aboKarte() {
  const box = h('div', { class: 'card' }, h('h2', {}, 'Kalender auf dem Handy oder in Outlook'));
  const m = h('div');
  const zeigen = (l) => {
    box.replaceChildren(h('h2', {}, 'Kalender auf dem Handy oder in Outlook'), m,
      h('p', { class: 'small muted' }, 'Abonnieren Sie den Kalender mit dem Link unten (nur lesen). Er enthält Termine, Erstgespräche, fällige Aufgaben und Rechnungen. Wer den Link kennt, sieht den Kalender: nicht weitergeben.'),
      l ? h('div', {}, h('p', {}, h('a', { class: 'btn small', href: l.webcal }, 'Im Kalender-Programm öffnen')),
        h('input', { readonly: true, value: l.https, 'aria-label': 'Abo-Link', onfocus: (e) => e.target.select() }),
        h('p', { class: 'row' }, h('button', { class: 'btn sec small', type: 'button', onclick: () => navigator.clipboard?.writeText(l.https).then(() => toast('Link kopiert.', 'ok')) }, 'Link kopieren'),
          h('button', { class: 'btn sec small', type: 'button', onclick: async () => { if (!confirm('Der bisherige Link funktioniert danach nicht mehr. Fortfahren?')) return; try { zeigen((await api('/api/admin/kalender/abo/neu', { method: 'POST' })).link); } catch (x) { melde(m, x.message); } } }, 'Neuen Link erzeugen'),
          h('button', { class: 'btn danger small', type: 'button', onclick: async () => { try { await api('/api/admin/kalender/abo', { method: 'DELETE' }); zeigen(null); } catch (x) { melde(m, x.message); } } }, 'Abo abschalten')))
        : h('p', {}, h('button', { class: 'btn small', type: 'button', onclick: async () => { try { zeigen((await api('/api/admin/kalender/abo/neu', { method: 'POST' })).link); } catch (x) { melde(m, x.message); } } }, 'Abo-Link erzeugen')));
  };
  zeigen((await api('/api/admin/kalender/abo').catch(() => ({}))).link || null);
  return box;
}

/**
 * Tagesansicht für das Handy: Wochenstreifen oben (Punkt = es gibt etwas), darunter die Liste des gewählten Tages; Wischen wechselt den Tag.
 * p: { anker, heute, start (Montag der Woche), evs, addTage, kurz, chip, wechsle(tag) }
 */
export function tagesAnsicht(p) {
  const WT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'], proTag = (t) => p.evs.filter(e => e.tag === t);
  const streifen = h('div', { class: 'kalstreifen', role: 'group', 'aria-label': 'Woche' }, ...Array.from({ length: 7 }, (_, i) => {
    const t = p.addTage(p.start, i), n = proTag(t).length;
    return h('button', { type: 'button', class: 'kalstag' + (t === p.anker ? ' on' : '') + (t === p.heute ? ' heute' : ''), 'aria-pressed': String(t === p.anker), 'aria-label': p.kurz(t) + (n ? ', ' + n + ' Einträge' : ', frei'), onclick: () => p.wechsle(t) },
      h('span', {}, WT[i]), h('b', {}, String(Number(t.slice(8)))), h('i', { class: n ? 'punkt' : 'leer', 'aria-hidden': 'true' }));
  }));
  const liste = proTag(p.anker);
  const tag = h('section', { class: 'kaltagliste', 'aria-label': p.kurz(p.anker) },
    h('h2', { style: 'margin:0 0 8px;font-size:15px' }, p.kurz(p.anker), p.anker === p.heute ? ' · heute' : ''),
    liste.length ? h('div', { class: 'kalliste' }, ...liste.map(e => p.chip(e, true))) : h('div', { class: 'kalleer' }, h('span', { 'aria-hidden': 'true' }, '🗓️'), h('p', {}, 'Nichts eingetragen.'), h('p', { class: 'small muted' }, 'Mit „+ Termin“ legen Sie etwas an.')));
  const wurzel = h('div', { class: 'kaltag' }, streifen, tag);
  let x0 = 0, y0 = 0;                                                         // Wischen: nach links = nächster Tag, nach rechts = vorheriger
  wurzel.addEventListener('touchstart', (e) => { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; }, { passive: true });
  wurzel.addEventListener('touchend', (e) => {
    const dx = e.changedTouches[0].clientX - x0, dy = e.changedTouches[0].clientY - y0;
    if (Math.abs(dx) > 60 && Math.abs(dx) > 2 * Math.abs(dy)) { try { navigator.vibrate?.(8); } catch { /* egal */ } p.wechsle(p.addTage(p.anker, dx < 0 ? 1 : -1)); }
  }, { passive: true });
  return wurzel;
}
