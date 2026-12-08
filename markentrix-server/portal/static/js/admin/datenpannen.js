// Datenpannen-Register: Frist-Uhr, Entwürfe für Behörde und Kunden, Abschluss. Es wird nichts automatisch verschickt, Einträge werden nie gelöscht.
import { h, api, dialog, melde } from '../common.js';
import { V, fehler, knopf, kopf, tabelle } from './kern.js';

const ZEIT = (s) => new Date(s).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' });
const lokal = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
const rest = (min) => { const a = Math.abs(min), t = a >= 1440 ? Math.floor(a / 1440) + ' Tg. ' + Math.floor((a % 1440) / 60) + ' Std.' : a >= 60 ? Math.floor(a / 60) + ' Std.' : a + ' Min.'; return min < 0 ? t + ' überfällig' : 'noch ' + t; };
const PILL = { rot: 'bad', gelb: 'warn', gruen: 'ok', erledigt: '' };

function formular(p, kunden, danach) {
  const m = h('div');
  const bez = h('input', { value: p ? p.bezeichnung : '', maxlength: 200, 'aria-label': 'Bezeichnung' }), besch = h('textarea', { rows: 4, maxlength: 4000, 'aria-label': 'Was ist passiert' }, p ? p.beschreibung : '');
  const seit = h('input', { type: 'datetime-local', value: lokal(p ? new Date(p.bekannt_seit) : new Date()), 'aria-label': 'Zeitpunkt der Kenntnis' });
  const rolle = h('select', { 'aria-label': 'Rolle' }, [['auftragsverarbeiter', 'Kundendaten (wir sind Auftragsverarbeiter)'], ['verantwortlicher', 'Eigene Daten, z. B. Leads (wir sind Verantwortlicher)']].map(([w, t]) => h('option', { value: w, selected: p && p.rolle === w }, t)));
  const arten = h('input', { value: p ? p.daten_arten : '', maxlength: 500, placeholder: 'z. B. Namen, E-Mail-Adressen, Telefonnummern', 'aria-label': 'Betroffene Daten' });
  const pers = h('input', { inputmode: 'numeric', value: p && p.personen_ca != null ? String(p.personen_ca) : '', placeholder: 'ungefähr', 'aria-label': 'Zahl betroffener Personen' });
  const risiko = h('select', { 'aria-label': 'Risiko' }, [['', 'noch nicht eingeschätzt'], ['gering', 'gering'], ['mittel', 'mittel'], ['hoch', 'hoch']].map(([w, t]) => h('option', { value: w, selected: p && (p.risiko || '') === w }, t)));
  const mass = h('textarea', { rows: 3, maxlength: 4000, 'aria-label': 'Maßnahmen' }, p ? p.massnahmen : '');
  const gewaehlt = new Set(p ? p.kunden.map(k => k.id) : []);
  const kl = h('div', { class: 'stack', style: 'max-height:160px;overflow:auto' }, kunden.map(k => h('label', { class: 'row small' }, h('input', { type: 'checkbox', style: 'width:auto', checked: gewaehlt.has(k.id), onchange: (e) => { e.target.checked ? gewaehlt.add(k.id) : gewaehlt.delete(k.id); } }), ' ' + k.firma)));
  const d = dialog(p ? 'Eintrag bearbeiten' : 'Datenpanne erfassen', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Die Frist läuft ab dem Zeitpunkt, zu dem uns der Vorfall bekannt wurde. Im Zweifel früher eintragen, nicht später.'), m,
    h('label', {}, 'Bezeichnung'), bez, h('label', {}, 'Zeitpunkt der Kenntnis'), seit, h('label', {}, 'Rolle'), rolle, h('label', {}, 'Was ist passiert'), besch, h('label', {}, 'Betroffene Daten'), arten,
    h('label', {}, 'Ungefähre Zahl betroffener Personen'), pers, h('label', {}, 'Betroffene Kunden (falls Kundendaten)'), kl, h('label', {}, 'Risiko für die Betroffenen (Einschätzung)'), risiko, h('label', {}, 'Ergriffene Maßnahmen'), mass,
    h('button', { class: 'btn', onclick: async () => {
      try {
        const body = { bezeichnung: bez.value, beschreibung: besch.value, bekannt_seit: new Date(seit.value).toISOString(), rolle: rolle.value, daten_arten: arten.value, kunden_ids: [...gewaehlt], personen_ca: pers.value.trim() ? parseInt(pers.value, 10) : null, risiko: risiko.value || null, massnahmen: mass.value };
        await api('/api/admin/datenpannen' + (p ? '/' + p.id : ''), { method: p ? 'PUT' : 'POST', body }); d.zu(); danach();
      } catch (x) { fehler(m, x); }
    } }, 'Speichern')), true);
}

async function detail(id, danach) {
  const p = await api('/api/admin/datenpannen/' + id), m = h('div');
  const aktion = (pfad, body) => async () => { try { await api('/api/admin/datenpannen/' + id + '/' + pfad, { method: 'POST', body }); d.zu(); danach(); } catch (x) { fehler(m, x); } };
  const kopieren = (t) => knopf('Text kopieren', async (e) => { try { await navigator.clipboard.writeText(t); e.target.textContent = 'Kopiert ✓'; } catch { melde(m, 'Kopieren nicht möglich, bitte Text markieren.', 'err'); } });
  const grund = h('textarea', { rows: 3, maxlength: 2000, placeholder: 'Begründung, warum nicht gemeldet wird (mindestens 20 Zeichen)', 'aria-label': 'Begründung Nicht-Meldung' });
  const offen = !p.abgeschlossen;
  const d = dialog('Datenpanne', h('div', { class: 'stack' }, m,
    h('p', {}, h('span', { class: 'pill ' + PILL[p.ampel] }, p.ampel === 'erledigt' ? (p.abgeschlossen ? 'abgeschlossen' : 'Uhr gestoppt') : rest(p.rest_min)), ' ', h('b', {}, p.bezeichnung)),
    h('p', { class: 'small muted' }, p.rolle_name + ' · bekannt seit ' + ZEIT(p.bekannt_seit) + ' · Frist (' + p.stunden + ' Std.' + (p.rolle === 'auftragsverarbeiter' ? ', interner Richtwert für „unverzüglich“' : ', gesetzlich') + '): ' + ZEIT(p.frist)),
    p.beschreibung ? h('p', {}, p.beschreibung) : '', p.keine_meldung_begruendung ? h('div', { class: 'msg info' }, 'Nicht gemeldet, Begründung: ' + p.keine_meldung_begruendung) : '',
    p.behoerde_gemeldet_am ? h('p', { class: 'small' }, 'Behörde gemeldet am ' + ZEIT(p.behoerde_gemeldet_am)) : '', p.kunden_informiert_am ? h('p', { class: 'small' }, 'Kunden informiert am ' + ZEIT(p.kunden_informiert_am)) : '',
    p.fehlt.length && offen ? h('p', { class: 'small muted' }, 'Zum Abschließen fehlt: ' + p.fehlt.join('; ') + '.') : '',
    p.entwurf_behoerde ? h('div', {}, h('h3', {}, 'Entwurf: Meldung an die Aufsichtsbehörde'), h('pre', { class: 'small', style: 'white-space:pre-wrap' }, p.entwurf_behoerde), kopieren(p.entwurf_behoerde)) : '',
    p.entwuerfe_kunden.map(k => h('div', {}, h('h3', {}, 'Entwurf: Mitteilung an ' + (k.firma || 'den Kunden')), h('pre', { class: 'small', style: 'white-space:pre-wrap' }, k.text), kopieren(k.text))),
    h('p', { class: 'small muted' }, 'Diese Texte sind Entwürfe. Ob und was gemeldet werden muss, entscheidet der Verantwortliche mit dem Anwalt. Das Portal verschickt nichts.'),
    offen ? h('div', { class: 'row' }, p.rolle === 'verantwortlicher' ? knopf('Behörde ist gemeldet', aktion('behoerde-gemeldet')) : knopf('Kunden sind informiert', aktion('kunden-informiert')), knopf('Bearbeiten', () => { d.zu(); formular(p, kundenListe, danach); }), knopf('Abschließen', aktion('abschliessen'), 'btn')) : '',
    offen && !p.uhr_gestoppt ? h('div', {}, grund, knopf('Nicht melden (begründet)', async () => { try { await api('/api/admin/datenpannen/' + id + '/keine-meldung', { method: 'POST', body: { begruendung: grund.value } }); d.zu(); danach(); } catch (x) { fehler(m, x); } })) : ''), true);
}
let kundenListe = [];

V.datenpannen = async () => {
  const lade = async () => { const d = await api('/api/admin/datenpannen'); kundenListe = d.kunden; return d; };
  const wurzel = h('div', { class: 'stack' });
  const zeichne = async () => {
    const d = await lade();
    wurzel.replaceChildren(kopf('Datenpannen', knopf('Datenpanne erfassen', () => formular(null, d.kunden, zeichne), 'btn')),
      h('div', { class: 'card' }, h('p', { class: 'small muted' }, 'Jede Verletzung des Datenschutzes wird hier dokumentiert, auch wenn nicht gemeldet wird (Nachweispflicht). Bei eigenen Daten gilt eine Meldefrist von 72 Stunden ab Kenntnis. Bei Kundendaten müssen die Kunden ohne unangemessene Verzögerung informiert werden; als internen Richtwert nutzt das Portal ' + d.fristen.auftragsverarbeiter + ' Stunden. Einträge werden nicht gelöscht. Bei Verdacht sofort den Anwalt informieren (Notfallhandbuch).')),
      h('div', { class: 'card' }, tabelle([['Frist', z => h('span', { class: 'pill ' + PILL[z.ampel] }, z.ampel === 'erledigt' ? (z.abgeschlossen ? 'abgeschlossen' : 'gestoppt') : rest(z.rest_min))], ['Vorfall', z => h('b', {}, z.bezeichnung)], ['Bekannt seit', z => ZEIT(z.bekannt_seit)], ['Rolle', z => z.rolle === 'verantwortlicher' ? 'eigene Daten' : 'Kundendaten'], ['', z => knopf('Öffnen', () => detail(z.id, zeichne))]], d.eintraege, 'Noch keine Einträge.')));
  };
  await zeichne();
  return wurzel;
};
