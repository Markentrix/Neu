// Assistent „Start aus dem angenommenen Angebot“: Anzahlungsrechnung (Entwurf), Wartungsplan (inaktiv), Aufgaben. Nichts geht ohne Prüfung raus.
import { h, api, dialog } from '../common.js';
import { assistent } from '../assistent.js';
import { fehler, fmtEuro } from './kern.js';

const heute = () => new Date().toISOString().slice(0, 10);

export async function angebotsstartDialog(bid) {
  const inhalt = h('div', {}, h('p', { class: 'small muted' }, 'Lade …')), d = dialog('Start aus dem Angebot', inhalt, true);
  try {
    const v = await api('/api/admin/belege/' + bid + '/start');
    if (!v.angenommen || !v.kunde) { inhalt.replaceChildren(h('p', {}, 'Der Start geht nur bei einem angenommenen Angebot, das zu einem Kunden gehört.')); return; }
    const m = h('div'), mon = v.monatlich.length > 0, u = v.uebersicht;
    const prozent = h('input', { name: 'prozent', inputmode: 'decimal', placeholder: 'z. B. 30', 'aria-label': 'Anzahlung in Prozent' });
    const plan = h('input', { type: 'checkbox', style: 'width:auto', checked: mon, disabled: !mon }), titel = h('input', { name: 'titel', value: 'Wartung und Betreuung', maxlength: 200, 'aria-label': 'Titel des Plans' });
    const iv = h('select', { 'aria-label': 'Intervall' }, [[1, 'monatlich'], [3, 'vierteljährlich'], [6, 'halbjährlich'], [12, 'jährlich']].map(([w, t]) => h('option', { value: w }, t)));
    const beginn = h('input', { type: 'date', value: heute(), 'aria-label': 'Beginn' }), lz = h('input', { inputmode: 'numeric', value: '12', 'aria-label': 'Laufzeit in Monaten' });
    const verl = h('input', { type: 'checkbox', style: 'width:auto' });
    const zug = h('input', { type: 'checkbox', style: 'width:auto', checked: true }), erin = h('input', { type: 'checkbox', style: 'width:auto', checked: true }), erinDat = h('input', { type: 'date', 'aria-label': 'Erinnerung am' });
    const wert = () => ({ p: prozent.value ? parseFloat(prozent.value.replace(',', '.')) : null, plan: plan.checked && mon });
    const f = assistent([
      { titel: 'Anzahlung', hinweis: 'Es entsteht ein Entwurf. Du prüfst und stellst ihn selbst aus.', inhalt: [
        u && u.angebot_netto_cent ? h('p', {}, 'Einmalige Positionen netto: ', h('b', {}, fmtEuro(u.angebot_netto_cent))) : '',
        h('label', {}, 'Anzahlung in Prozent (leer lassen = keine)'), prozent] },
      { titel: 'Wartungsplan', hinweis: mon ? 'Der Plan wird inaktiv angelegt. Du schaltest ihn nach der Prüfung am Kunden ein.' : 'Das Angebot hat keine monatlichen Positionen.', inhalt: [
        h('label', { class: 'row small' }, plan, ' Wartungsplan aus den monatlichen Positionen anlegen'), h('label', {}, 'Titel'), titel, h('label', {}, 'Abrechnung'), iv,
        h('label', {}, 'Beginn'), beginn, h('label', {}, 'Laufzeit in Monaten (leer = unbefristet)'), lz, h('label', { class: 'row small' }, verl, ' Verlängert sich automatisch, wenn nicht gekündigt wird')] },
      { titel: 'Aufgaben', hinweis: 'Zugang und Einladung versendest du selbst. Hier entsteht nur die Aufgabe dafür.', inhalt: [
        h('label', { class: 'row small' }, zug, ' Aufgabe: Kundenzugang einrichten und Einladung senden'),
        h('label', { class: 'row small' }, erin, ' Aufgabe: Erinnerung zum Projektstart'), h('label', {}, 'Erinnerung am'), erinDat] },
    ], { knopf: 'Anlegen',
      zusammenfassung: () => { const w = wert(); return h('div', {}, h('ul', {}, [
        h('li', {}, w.p ? 'Anzahlungsrechnung ' + w.p + ' % als Entwurf' : 'Keine Anzahlung'),
        h('li', {}, w.plan ? 'Wartungsplan „' + titel.value + '“, ' + iv.selectedOptions[0].text + ', ab ' + beginn.value + (lz.value ? ', ' + lz.value + ' Monate' + (verl.checked ? ' mit Verlängerung' : '') : ', unbefristet') + ' (inaktiv)' : 'Kein Wartungsplan'),
        zug.checked ? h('li', {}, 'Aufgabe Kundenzugang') : '', erin.checked ? h('li', {}, 'Aufgabe Erinnerung' + (erinDat.value ? ' am ' + erinDat.value : '')) : '']), h('p', { class: 'small muted' }, 'Nichts wird versendet oder abgerechnet.')); },
      onSubmit: async () => {
        const w = wert(), aufgaben = [];
        if (zug.checked) aufgaben.push({ titel: 'Kundenzugang einrichten und Einladung senden' });
        if (erin.checked) aufgaben.push({ titel: 'Projektstart prüfen', faellig_am: erinDat.value || null });
        const body = { anzahlung_prozent: w.p, aufgaben };
        if (w.plan) body.plan = { titel: titel.value, intervall_monate: parseInt(iv.value, 10), beginn: beginn.value, laufzeit_monate: lz.value ? parseInt(lz.value, 10) : null, verlaengerung: verl.checked };
        try {
          const r = await api('/api/admin/belege/' + bid + '/start', { method: 'POST', body });
          if (r.anzahlung_id) { d.zu(); setTimeout(() => { location.hash = '#beleg/' + r.anzahlung_id; }, 400); return; }
          m.replaceChildren(h('div', { class: 'msg ok' }, 'Angelegt: ' + [r.plan_id ? 'Wartungsplan (inaktiv, am Kunden einschalten)' : '', r.aufgaben ? r.aufgaben + ' Aufgabe(n)' : ''].filter(Boolean).join(' und ') + '.'));
        } catch (x) { fehler(m, x); }
      } });
    inhalt.replaceChildren(f, m);
  } catch (x) { inhalt.replaceChildren(h('div', { class: 'msg err' }, x.message)); }
}
