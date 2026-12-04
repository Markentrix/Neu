// Angebot nach Muster (drei Seiten): Felder für die Seiteninhalte, Stufen-Vorlagen und Anzeige offener ⟦Platzhalter⟧.
import { h, api, euro } from '../common.js';

const zeilen = (t) => String(t || '').split('\n').map(x => x.trim()).filter(Boolean);
const teile = (z, n) => { const p = z.split(' | ').map(x => x.trim()); while (p.length < n) p.push(''); return p; };
const joinP = (a) => a.join(' | ').replace(/( \| )+$/, '');

/**
 * @param {{ seiten?: any, frei: boolean, onVorlage?: (v: any) => void, extraTexte?: () => string[], ansprechpartner?: string, positionen?: () => any[], betreff?: () => string }} opt
 */
export function angebotSeitenKarte(opt) {
  const S = opt.seiten || {}, frei = opt.frei;
  const feld = (label, wert, rows = 0, extra = {}) => {
    const e = rows ? h('textarea', { rows, disabled: !frei, ...extra }) : h('input', { disabled: !frei, ...extra });
    e.value = wert ?? ''; e.addEventListener('input', pruefe); return { e, el: h('div', {}, h('label', {}, label), e) };
  };
  const f = {
    anrede: feld('Anrede', S.anrede || (opt.ansprechpartner ? 'Guten Tag ' + opt.ansprechpartner + ',' : ''), 0, { placeholder: 'Guten Tag Herr Mustermann,' }),
    starttermin: feld('Starttermin (steht im Kopf)', S.starttermin),
    befunde: feld('Was ich gefunden habe (eine Zeile pro Befund)', (S.befunde || []).join('\n'), 4),
    rechnung_zeilen: feld('Was es heute kostet: Zeilen „Bezeichnung | Wert“', (S.rechnung_zeilen || []).map(z => joinP(z)).join('\n'), 5),
    rechnung_fazit: feld('Ergebniszeile „Bezeichnung | Wert“', S.rechnung_fazit ? joinP(S.rechnung_fazit) : ''),
    aenderungen: feld('Was sich ändert: „Fettgedruckt | Rest“ pro Zeile', (S.aenderungen || []).map(a => joinP([a.fett, a.text])).join('\n'), 5),
    empfehlung_titel: feld('Überschrift Seite 2', S.empfehlung_titel),
    empfehlung_text: feld('Warum genau diese Stufe passt', S.empfehlung_text, 3),
    nicht_enthalten: feld('Nicht enthalten', S.nicht_enthalten, 3),
    stufen: feld('Stufen: „Name | Text | einmalig | monatlich | empfohlen“ pro Zeile', (S.stufen || []).map(s => joinP([s.name, s.text, s.einmalig, s.monatlich, s.empfohlen ? 'empfohlen' : ''])).join('\n'), 4),
    stufen_hinweis: feld('Hinweis unter den Stufen', S.stufen_hinweis, 2),
    ablauf: feld('So läuft es ab: „Datum | Text“ pro Zeile', (S.ablauf || []).map(a => joinP([a.datum, a.text])).join('\n'), 4),
    zusage: feld('Meine Zusage', S.zusage, 3),
    brauche: feld('Was ich von Ihnen brauche (eine Zeile pro Punkt)', (S.brauche || []).join('\n'), 4),
    bedingungen: feld('Bedingungen: „Titel | Text“ pro Zeile (die AGB-Zeile kommt automatisch)', (S.bedingungen || []).map(b => joinP([b.titel, b.text])).join('\n'), 7),
    anzahlung_prozent: feld('Anzahlung bei Auftrag in %', S.anzahlung_prozent ?? 50, 0, { inputmode: 'numeric' }),
    laufzeit_monate: feld('Monate für „zusammen im ersten Jahr“', S.laufzeit_monate ?? 12, 0, { inputmode: 'numeric' }),
  };
  const werte = () => {
    const n = (e, d) => { const v = parseInt(e.value, 10); return Number.isFinite(v) ? v : d; };
    return {
      anrede: f.anrede.e.value, starttermin: f.starttermin.e.value, befunde: zeilen(f.befunde.e.value),
      rechnung_zeilen: zeilen(f.rechnung_zeilen.e.value).map(z => teile(z, 2).slice(0, 2)),
      rechnung_fazit: f.rechnung_fazit.e.value.trim() ? teile(f.rechnung_fazit.e.value.trim(), 2).slice(0, 2) : null,
      aenderungen: zeilen(f.aenderungen.e.value).map(z => { const [fett, text] = teile(z, 2); return { fett, text }; }),
      empfehlung_titel: f.empfehlung_titel.e.value, empfehlung_text: f.empfehlung_text.e.value, nicht_enthalten: f.nicht_enthalten.e.value,
      stufen: zeilen(f.stufen.e.value).map(z => { const [name, text, einmalig, monatlich, emp] = teile(z, 5); return { name, text, einmalig, monatlich, empfohlen: /^empf/i.test(emp) }; }),
      stufen_hinweis: f.stufen_hinweis.e.value, ablauf: zeilen(f.ablauf.e.value).map(z => { const [datum, text] = teile(z, 2); return { datum, text }; }),
      zusage: f.zusage.e.value, brauche: zeilen(f.brauche.e.value),
      bedingungen: zeilen(f.bedingungen.e.value).map(z => { const [titel, text] = teile(z, 2); return text ? { titel, text } : { titel: '', text: titel }; }),
      anzahlung_prozent: n(f.anzahlung_prozent.e, 50), laufzeit_monate: n(f.laufzeit_monate.e, 12),
    };
  };
  const hinweis = h('div', { class: 'small', role: 'status', style: 'margin:8px 0' });
  /** Offene ⟦Platzhalter⟧ in allen Feldern (und in Texten, die der Editor zusätzlich übergibt). */
  const offen = () => {
    const alle = [...Object.values(f).map(x => x.e.value), ...(opt.extraTexte ? opt.extraTexte() : [])].join('\n');
    return [...new Set([...alle.matchAll(/⟦([^⟧]*)⟧/g)].map(m => m[1].trim().slice(0, 60)))];
  };
  function pruefe() {
    const o = offen();
    hinweis.className = 'small ' + (o.length ? 'msg err' : 'muted');
    hinweis.textContent = o.length ? 'Noch ' + o.length + ' Platzhalter offen (⟦…⟧). Das Angebot lässt sich erst ausstellen, wenn alle ersetzt sind: ' + o.slice(0, 5).join('; ') + (o.length > 5 ? ' …' : '') : 'Keine offenen Platzhalter.';
  }
  const füllen = (v) => {
    const s = v.seiten || {};
    const set = (k, val) => { f[k].e.value = val ?? ''; };
    set('anrede', s.anrede); set('starttermin', s.starttermin); set('befunde', (s.befunde || []).join('\n'));
    set('rechnung_zeilen', (s.rechnung_zeilen || []).map(z => joinP(z)).join('\n')); set('rechnung_fazit', s.rechnung_fazit ? joinP(s.rechnung_fazit) : '');
    set('aenderungen', (s.aenderungen || []).map(a => joinP([a.fett, a.text])).join('\n')); set('empfehlung_titel', s.empfehlung_titel); set('empfehlung_text', s.empfehlung_text);
    set('nicht_enthalten', s.nicht_enthalten); set('stufen', (s.stufen || []).map(x => joinP([x.name, x.text, x.einmalig, x.monatlich, x.empfohlen ? 'empfohlen' : ''])).join('\n'));
    set('stufen_hinweis', s.stufen_hinweis); set('ablauf', (s.ablauf || []).map(a => joinP([a.datum, a.text])).join('\n')); set('zusage', s.zusage);
    set('brauche', (s.brauche || []).join('\n')); set('bedingungen', (s.bedingungen || []).map(b => joinP([b.titel, b.text])).join('\n'));
    set('anzahlung_prozent', s.anzahlung_prozent ?? 50); set('laufzeit_monate', s.laufzeit_monate ?? 12);
    if (opt.onVorlage) opt.onVorlage(v);
    pruefe();
  };
  /** Füllt die Stufen-Zeile aus den Positionen oben (Titel, Einmal- und Monatssumme), damit nichts doppelt getippt wird. */
  const ausPositionen = () => {
    const pos = (opt.positionen ? opt.positionen() : []).filter(z => (z.text || '').trim());
    if (!pos.length) { hinweis.className = 'small msg err'; hinweis.textContent = 'Es gibt noch keine Positionen.'; return; }
    const cent = (z) => Math.round(Number(z.menge || 1) * (z.preis_cent ?? z.cent ?? 0));
    const einm = pos.filter(z => !z.monatlich), mon = pos.filter(z => z.monatlich);
    const sum = (l) => l.reduce((a, z) => a + cent(z), 0);
    f.stufen.e.value = joinP([(opt.betreff ? opt.betreff() : '') || 'Angebot', pos.map(z => z.text.trim()).join(', '), einm.length ? euro(sum(einm)) + ' netto' : '', mon.length ? euro(sum(mon)) + ' netto pro Monat' : '', 'empfohlen']);
    pruefe();
  };
  const wahl = h('select', { 'aria-label': 'Angebots-Vorlage laden', disabled: !frei, onchange: async () => {
    const key = wahl.value; if (!key) return; wahl.value = '';
    if (!confirm('Vorlage laden? Positionen, Texte und Seiteninhalte dieses Entwurfs werden ersetzt. Stellen, die je Kunde neu geschrieben werden, stehen als ⟦Platzhalter⟧ drin.')) return;
    try { füllen(await api('/api/admin/belege/vorlagen/angebot?key=' + key)); } catch (x) { hinweis.className = 'msg err'; hinweis.textContent = x.message; }
  } }, h('option', { value: '' }, 'Vorlage laden …'), h('option', { value: 'auftritt' }, 'Stufe Auftritt'), h('option', { value: 'anfragen' }, 'Stufe Anfragen-System'), h('option', { value: 'erreichbar' }, 'Stufe Immer erreichbar'));
  const el = h('div', { class: 'card', id: 'angebotseiten' }, h('h3', { style: 'margin:0 0 6px' }, 'Angebot nach Muster (drei Seiten)'),
    h('p', { class: 'small muted' }, 'Seite 1: Befunde und Rechnung. Seite 2: Leistungen, Preise, Zahlung. Seite 3: Stufen, Ablauf, Bedingungen. Je Kunde neu: Befunde, Zahlen, Begründung, Termine.'),
    frei ? h('p', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, wahl, h('button', { class: 'btn sec', type: 'button', onclick: ausPositionen }, 'Stufe aus den Positionen übernehmen')) : '', hinweis,
    h('div', { class: 'form2' }, f.anrede.el, f.starttermin.el), f.befunde.el, f.rechnung_zeilen.el, f.rechnung_fazit.el, f.aenderungen.el, f.empfehlung_titel.el, f.empfehlung_text.el,
    f.nicht_enthalten.el, f.stufen.el, f.stufen_hinweis.el, f.ablauf.el, f.zusage.el, f.brauche.el, f.bedingungen.el,
    h('div', { class: 'form2' }, f.anzahlung_prozent.el, f.laufzeit_monate.el));
  pruefe();
  return { el, werte, offen, pruefe };
}

/** Zusatzfelder je Position: Beschreibung (steht im Angebot unter dem Titel) und „monatlich“ (zählt nicht zur Einmalsumme). */
export function positionsZusatz(z, frei) {
  const beschr = h('textarea', { rows: 2, disabled: !frei, placeholder: 'Beschreibung im Angebot (optional)', 'aria-label': 'Beschreibung der Position', oninput: (e) => { z.beschreibung = e.target.value; } });
  beschr.value = z.beschreibung || '';
  const mon = h('input', { type: 'checkbox', disabled: !frei, checked: !!z.monatlich, onchange: (e) => { z.monatlich = e.target.checked; } });
  return h('div', { class: 'small', style: 'margin:0 0 10px 8px' }, beschr, h('label', { style: 'display:flex;gap:8px;align-items:center;margin-top:4px' }, mon, 'Monatlich wiederkehrend (nicht in der Einmalsumme)'));
}
