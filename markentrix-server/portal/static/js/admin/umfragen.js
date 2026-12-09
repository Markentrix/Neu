// Zufriedenheit: Auswertung der Umfragen, die Kunden im Portal beantworten (0 bis 10), mit NPS und Kommentaren.
import { h, api, datum, melde, toast } from '../common.js';
import { V, fehler, knopf, kopf, tabelle } from './kern.js';

V.zufriedenheit = async () => {
  const d = await api('/api/admin/umfragen'), m = h('div'), link = h('input', { type: 'url', value: d.bewertungslink || '', placeholder: 'https://g.page/r/… (Link zur Google-Bewertung, freiwillig)', maxlength: 400, 'aria-label': 'Bewertungslink' });
  const pr = d.projekt || {}, proj = h('input', { type: 'checkbox', style: 'width:auto', checked: !!pr.projekt_aktiv }), alle = h('input', { type: 'checkbox', style: 'width:auto', checked: !!pr.link_allen }), tage = h('input', { inputmode: 'numeric', value: String(pr.projekt_tage || 5), 'aria-label': 'Tage nach der Schlussrechnung' });
  const kg = await api('/api/admin/kuendigungsgruende').catch(() => ({ gruende: [], gesamt: 0 }));
  const ks = await api('/api/admin/kundenstimmen').catch(() => ({ aktiv: false, stimmen: [] }));
  const neuKs = () => { location.hash = '#zufriedenheit?' + Date.now(); };
  const entscheid = async (z, status) => { try { await api('/api/admin/kundenstimmen/' + z.id, { method: 'PUT', body: { status } }); neuKs(); } catch (x) { toast(x.message); } };
  const stimmenKarte = h('div', { class: 'card' }, h('h2', {}, 'Kundenstimmen ', h('span', { class: 'pill ' + (ks.aktiv ? 'warn' : 'ok') }, ks.aktiv ? 'AN' : 'AUS')),
    h('p', { class: 'small muted' }, 'Kunden mit 9 oder 10 Punkten und Kommentar können diesen Kommentar ausdrücklich zur Veröffentlichung freigeben. Erst nach deiner Freigabe hier liefert /api/public/kundenstimmen den Text. Standard aus; Wortlaut der Einwilligung und Veröffentlichung vorher vom Anwalt prüfen lassen.'),
    h('p', {}, knopf(ks.aktiv ? 'Ausschalten' : 'Einschalten', async () => {
      if (!ks.aktiv && !confirm('Kundenstimmen einschalten? Kunden sehen dann das Angebot zur Freigabe, veröffentlicht wird erst nach deiner Freigabe.')) return;
      try { await api('/api/admin/kundenstimmen/einstellung', { method: 'PUT', body: { aktiv: !ks.aktiv } }); neuKs(); } catch (x) { toast(x.message); }
    }, 'sec')),
    ks.stimmen.length ? tabelle([['Kunde', z => h('a', { href: '#kunde/' + z.kunden_id }, z.firma)], ['Text', z => z.text || '(gelöscht)'], ['Angabe', z => ({ name_firma: 'Name und Firma', firma: 'nur Firma', anonym: 'anonym' }[z.anzeige])],
      ['Stand', z => ({ zugestimmt: 'wartet auf dich', veroeffentlicht: 'veröffentlicht', abgelehnt: 'abgelehnt', widerrufen: 'vom Kunden widerrufen' }[z.status])],
      ['', z => z.status === 'widerrufen' ? '' : h('span', { class: 'row' }, z.status !== 'veroeffentlicht' ? knopf('Freigeben', () => entscheid(z, 'veroeffentlicht'), 'sec') : '', z.status !== 'abgelehnt' ? knopf('Ablehnen', () => entscheid(z, 'abgelehnt'), 'sec') : '')]], ks.stimmen)
      : h('p', { class: 'small muted' }, 'Noch keine Freigaben von Kunden.'));
  const pillP = (p) => h('span', { class: 'pill ' + (p >= 9 ? 'ok' : p >= 7 ? 'warn' : 'bad') }, p + ' / 10');
  return h('div', { class: 'stack' }, kopf('Zufriedenheit', h('span', { class: 'pill ' + (d.nps === null ? '' : d.nps >= 30 ? 'ok' : d.nps >= 0 ? 'warn' : 'bad') }, d.nps === null ? 'noch keine Antworten' : 'NPS ' + d.nps)), m,
    h('div', { class: 'card' }, h('p', {}, h('b', {}, d.anzahl), ' Antworten, ', h('b', {}, d.offen), ' Umfragen warten noch auf eine Antwort. ', h('b', {}, d.mit_einwilligung), ' Kunden haben der Umfrage per Mail zugestimmt.'),
      h('p', { class: 'small muted' }, 'Gefragt wird 30 Tage nach dem Start und danach alle 90 Tage, im Portal auf der Startseite des Kunden. Eine Mail gibt es nur bei Zustimmung. Der NPS ist der Anteil der Begeisterten (9–10) minus der Anteil der Unzufriedenen (0–6). Bei 0–6 bekommst du sofort eine Mail.')),
    h('div', { class: 'card' }, h('h2', {}, 'Bewertungslink und Projekt-Umfrage'), h('p', { class: 'small muted' }, 'Mit dem Link bitten wir nach der Umfrage um eine öffentliche Bewertung. Standard: nur bei 9 oder 10 Punkten. Neutraler (und nach den Google-Richtlinien sicherer) ist, den Link allen zu zeigen.'), link,
      h('label', { class: 'row small' }, alle, ' Bewertungslink allen zeigen, nicht nur bei 9 oder 10'),
      h('label', { class: 'row small' }, proj, ' Nach dem Projekt fragen: einige Tage nach der Schlussrechnung liegt eine kurze Umfrage im Portal bereit (Mail nur mit Zustimmung des Kunden)'),
      h('label', {}, 'Tage nach der Schlussrechnung'), tage,
      h('p', {}, knopf('Speichern', async () => { try { await api('/api/admin/umfragen/einstellungen', { method: 'PUT', body: { bewertungslink: link.value.trim(), projekt_aktiv: proj.checked, projekt_tage: parseInt(tage.value, 10) || 5, link_allen: alle.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { fehler(m, x); } }))),
    h('div', { class: 'card' }, h('h2', {}, 'Kündigungsgründe (letzte 12 Monate)'), kg.gesamt ? tabelle([['Hauptgrund', z => z.text], ['Anzahl', z => z.n]], kg.gruende) : h('p', { class: 'small muted' }, 'Noch keine Kündigung in den letzten 12 Monaten.'),
      h('p', { class: 'small muted' }, 'Kunden wählen den Hauptgrund beim Kündigen (freiwillig). Zurückgenommene Kündigungen zählen nicht.')),
    stimmenKarte,
    d.quartale.length ? h('div', { class: 'card' }, h('h2', {}, 'Verlauf'), tabelle([['Quartal', q => q.quartal], ['Antworten', q => q.n], ['Begeistert', q => q.foerderer], ['Unzufrieden', q => q.kritiker], ['NPS', q => q.nps]], d.quartale)) : '',
    h('div', { class: 'card' }, h('h2', {}, 'Antworten'), tabelle([['Kunde', a => h('a', { href: '#kunde/' + a.kunden_id }, a.firma)], ['Art', a => ({ start: 'Start', quartal: 'Quartal', projekt: 'Projekt' })[a.art] || a.art], ['Wert', a => pillP(a.punkte)], ['Kommentar', a => a.kommentar || '–'], ['Am', a => datum(a.beantwortet_am)]], d.antworten, 'Noch keine Antworten.')));
};
