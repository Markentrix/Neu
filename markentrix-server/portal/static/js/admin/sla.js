// Reaktionszeiten: Frist je Anfrage in Arbeitsstunden (Mo bis Fr), Ampel, Quote der letzten 90 Tage, Einstellungen. Gemessen wird immer; Alarm und Monatsbericht sind Standard aus.
import { h, api, melde } from '../common.js';
import { V, fehler, knopf, kopf } from './kern.js';

const rest = (min) => { const a = Math.abs(min), t = a >= 1440 ? Math.floor(a / 1440) + ' Tg.' : a >= 60 ? Math.floor(a / 60) + ' Std.' : a + ' Min.'; return min < 0 ? t + ' überfällig' : 'noch ' + t; };

V.sla = async () => {
  const d = await api('/api/admin/sla'), e = d.einstellungen, m = h('div'), a = d.auswertung_90_tage;
  const std = h('input', { inputmode: 'decimal', value: String(e.stunden_standard), 'aria-label': 'Reaktionszeit in Arbeitsstunden' });
  const von = h('input', { inputmode: 'numeric', value: String(e.von), 'aria-label': 'Arbeitsbeginn (Uhr)' }), bis = h('input', { inputmode: 'numeric', value: String(e.bis), 'aria-label': 'Arbeitsende (Uhr)' });
  const vor = h('input', { inputmode: 'numeric', value: String(e.alarm_vorlauf_min), 'aria-label': 'Minuten vor Ablauf' });
  const alarm = h('input', { type: 'checkbox', style: 'width:auto', checked: !!e.alarm }), ber = h('input', { type: 'checkbox', style: 'width:auto', checked: !!e.im_bericht });
  const pk = d.pakete.map(p => [p, h('input', { inputmode: 'decimal', placeholder: String(e.stunden_standard), value: e.pakete[p.code] != null ? String(e.pakete[p.code]) : '', 'aria-label': 'Reaktionszeit ' + p.name })]);
  const zahl = (x) => parseFloat(String(x).replace(',', '.'));
  const speichern = async () => {
    try {
      const pakete = {}; for (const [p, i] of pk) if (i.value.trim()) pakete[p.code] = zahl(i.value);
      await api('/api/admin/sla/einstellungen', { method: 'PUT', body: { alarm: alarm.checked, im_bericht: ber.checked, stunden_standard: zahl(std.value) || 8, pakete, von: parseInt(von.value, 10), bis: parseInt(bis.value, 10), alarm_vorlauf_min: parseInt(vor.value, 10) || 0 } });
      melde(m, 'Gespeichert.', 'ok');
    } catch (x) { fehler(m, x); }
  };
  return h('div', { class: 'stack' }, kopf('Reaktionszeiten', h('span', { class: 'pill ' + (a.quote === null ? '' : a.quote >= 90 ? 'ok' : a.quote >= 70 ? 'warn' : 'bad') }, a.quote === null ? 'noch keine Daten' : a.quote + ' % in der Frist')), m,
    h('div', { class: 'card' }, h('p', {}, h('b', {}, a.in_frist), ' von ', h('b', {}, a.anzahl), ' ersten Antworten der letzten 90 Tage kamen innerhalb der Frist.'),
      h('p', { class: 'small muted' }, 'Die Frist läuft in Arbeitsstunden (Montag bis Freitag, ohne Feiertage) ab Eingang der Anfrage bis zur ersten Antwort des Teams. Gemessen wird immer, nur für dich. Eine Zusage an Kunden ist erst mit Alarm und Monatsbericht-Zeile und besser mit einer Vertragsklausel sinnvoll (Anwalt).')),
    h('div', { class: 'card' }, h('h2', {}, 'Offene Anfragen ohne erste Antwort'),
      d.offen.length ? h('ul', { class: 'prio' }, d.offen.map(r => h('li', {}, h('span', { class: 'pill ' + { rot: 'bad', gelb: 'warn', gruen: 'ok' }[r.ampel] }, rest(r.rest_min)), h('div', { class: 'pt' }, h('b', {}, r.firma), h('span', { class: 'small muted' }, r.betreff + ' · Frist ' + r.stunden + ' Std.')), h('a', { class: 'btn sec small', href: '#postfach' }, 'Öffnen'))))
        : h('p', { class: 'muted' }, 'Alle Anfragen sind beantwortet.')),
    h('div', { class: 'card' }, h('h2', {}, 'Einstellungen'), h('label', {}, 'Standard-Reaktionszeit (Arbeitsstunden)'), std,
      pk.length ? h('div', {}, h('h3', {}, 'Je Paket (leer = Standard)'), pk.map(([p, i]) => h('label', {}, p.name, i))) : '',
      h('div', { class: 'form2' }, h('div', {}, h('label', {}, 'Arbeitsbeginn (Uhr)'), von), h('div', {}, h('label', {}, 'Arbeitsende (Uhr)'), bis)),
      h('label', { class: 'row small' }, alarm, ' Push an dich, bevor eine Frist abläuft'), h('label', {}, 'Minuten vor Ablauf'), vor,
      h('label', { class: 'row small' }, ber, ' Im Monatsbericht an den Kunden nennen, wie oft die Antwortzeit eingehalten wurde'),
      h('p', {}, knopf('Speichern', speichern, 'btn'))));
};
