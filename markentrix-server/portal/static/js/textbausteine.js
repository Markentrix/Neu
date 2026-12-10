// Textbausteine im Lead: fertige Nachricht wählen, anpassen, per WhatsApp, Mail-Programm oder Kopieren senden.
import { h, api, dialog, melde, toast } from './common.js';
import { mitSymbol } from './symbole.js';

/** Deutsche Rufnummer in internationale Ziffern (für wa.me), sonst ''. */
export function waNummer(tel) {
  let z = String(tel || '').replace(/[^+\d]/g, '');
  if (z.startsWith('00')) z = '+' + z.slice(2);
  if (z.startsWith('0')) z = '+49' + z.slice(1);
  return /^\+\d{8,15}$/.test(z) ? z.slice(1) : '';
}

/** Setzt die Platzhalter ein. */
export function fuelle(text, l, d) {
  const name = (l.ansprechpartner || '').trim();
  const w = { anrede: name ? 'Guten Tag ' + name : 'Guten Tag', ansprechpartner: name, firma: l.firma || '', mein_name: d.mein_name || '', videolink: d.videolink || '[Videolink bitte unter Konto hinterlegen]' };
  return String(text).replace(/\{(anrede|ansprechpartner|firma|mein_name|videolink)\}/g, (_, k) => w[k]);
}

/** Knopf „💬 Nachricht“ für die Kopfzeile eines Leads. */
export function nachrichtKnopf(lid, l) {
  return h('button', { type: 'button', class: 'btn sec small', onclick: async () => {
    let d;
    try { d = await api('/api/vertrieb/textbausteine'); } catch (x) { toast(x.message, 'err'); return; }
    const m = h('div'), feld = h('textarea', { rows: 8, maxlength: 1500, 'aria-label': 'Nachricht', style: 'width:100%' }); let titel = '';
    const merke = async (art) => { try { await api('/api/vertrieb/leads/' + lid + '/aktivitaet', { method: 'POST', body: { art: 'notiz', inhalt: 'Nachricht „' + titel + '“ ' + art + ' (Textbaustein)' }, leise: true }); } catch { /* der Verlauf ist nur ein Hinweis */ } };
    const wa = waNummer(l.telefon);
    const liste = h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap' }, d.liste.map(b => h('button', { type: 'button', class: 'btn sec small', onclick: (e) => {
      titel = b.titel; feld.value = fuelle(b.text, l, d); liste.querySelectorAll('button').forEach(x => x.classList.remove('gewaehlt')); e.currentTarget.classList.add('gewaehlt'); feld.focus(); } }, b.titel)));
    const braucht = () => { if (!feld.value.trim()) { melde(m, 'Bitte zuerst einen Baustein wählen.'); return false; } return true; };
    dialog('Nachricht an ' + l.firma, h('div', { class: 'stack' },
      h('p', { class: 'small muted' }, 'Wähle einen Baustein, passe den Text an und sende ihn aus deiner eigenen App. Schreibe nur, wenn die Ansprache zulässig ist (siehe Spielregeln).'),
      liste, feld, m,
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
        wa ? h('a', { class: 'btn', target: '_blank', rel: 'noopener', href: '#', onclick: (e) => { if (!braucht()) { e.preventDefault(); return; } e.currentTarget.href = 'https://wa.me/' + wa + '?text=' + encodeURIComponent(feld.value); merke('per WhatsApp geöffnet'); } }, 'WhatsApp') : '',
        l.email ? h('a', { class: 'btn sec', href: '#', onclick: (e) => { if (!braucht()) { e.preventDefault(); return; } e.currentTarget.href = 'mailto:' + l.email + '?subject=' + encodeURIComponent('Markentrix') + '&body=' + encodeURIComponent(feld.value); merke('per Mail geöffnet'); } }, 'E-Mail') : '',
        h('button', { type: 'button', class: 'btn sec', onclick: async () => { if (!braucht()) return; try { await navigator.clipboard.writeText(feld.value); melde(m, 'Kopiert.', 'ok'); merke('kopiert'); } catch { melde(m, 'Kopieren hat nicht geklappt. Markiere den Text und kopiere ihn von Hand.'); } } }, 'Kopieren'))));
  } }, mitSymbol('sprechblase', 'Nachricht'));
}
