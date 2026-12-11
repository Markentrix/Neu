// Bausteine für die Lead-Arbeit (Kontakt-Ergebnisse, Wiedervorlage, Notiz-Werkzeug, Reiter, Mehr-Menü, Skript). Aus common.js ausgelagert; common.js reicht alles weiter, bestehende Importe bleiben gültig.
import { api, datum, dialog, el, h, melde, toast, vibriere, zeit } from './common.js';
import { mitSymbol } from './symbole.js';

const WV_SCHNELL = [['Morgen', 1], ['In 3 Tagen', 3], ['Nächste Woche', 7], ['In 2 Wochen', 14], ['Keine', 0]];
/** Die drei Ergebnisse, die fast jeder Anruf braucht: stehen groß oben, der Rest unter „Weitere Ergebnisse“. */
const HAEUFIG = ['anruf_nicht_erreicht', 'anruf_erreicht', 'termin'];
const tagIn = (n) => n ? new Date(Date.now() + n * 864e5).toISOString().slice(0, 10) : '';

/** Wiedervorlage-Feld mit Schnellwahl (Morgen, in 3 Tagen, nächste Woche …). Gibt { el, tag } zurück. */
export function wiedervorlageWahl(start = '') {
  const tag = h('input', { type: 'date', style: 'max-width:170px', value: start, 'aria-label': 'Wiedervorlage' });
  const zeit = h('input', { type: 'time', style: 'max-width:120px', 'aria-label': 'Uhrzeit für die Erinnerung (freiwillig)' });
  const chips = h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;margin-top:4px' }, WV_SCHNELL.map(([t, n]) => h('button', { type: 'button', class: 'btn sec small', onclick: () => { tag.value = tagIn(n); } }, t)));
  return { tag, zeit, el: h('div', { class: 'wvblock' }, h('label', { style: 'margin:0' }, 'Wiedervorlage'), h('div', { class: 'row', style: 'gap:8px;align-items:center;flex-wrap:wrap' }, tag, zeit, h('span', { class: 'small muted' }, 'Uhrzeit = Push 1 Std. und 5 Min. vorher')), chips) };
}

/**
 * Kontaktergebnis festhalten. Optionen: { nach: (r) => void } wird statt Neuladen aufgerufen,
 * { naechster: () => void } blendet „Speichern & nächster Lead“ ein.
 */
/** Knöpfe unter einem Notizfeld: Diktieren (Spracherkennung des Browsers) und Zusammenfassen (KI). Gibt '' zurück, wenn beides nicht geht. */
export function notizWerkzeug(feld, m) {
  const SR = typeof window !== 'undefined' && (/** @type {any} */ (window).SpeechRecognition || /** @type {any} */ (window).webkitSpeechRecognition);
  let erkenner = null, laeuft = false;
  const mik = SR ? h('button', { type: 'button', class: 'btn sec small', 'aria-pressed': 'false', onclick: () => {
    if (laeuft && erkenner) { erkenner.stop(); return; }
    erkenner = new SR(); erkenner.lang = 'de-DE'; erkenner.continuous = true; erkenner.interimResults = false;
    const vorher = feld.value ? feld.value.replace(/\s+$/, '') + ' ' : '';
    let gesamt = '';
    erkenner.onresult = (e) => { gesamt = Array.from(e.results).map(r => r[0].transcript).join(' '); feld.value = (vorher + gesamt).slice(0, Number(feld.maxLength) > 0 ? Number(feld.maxLength) : 1500); feld.dispatchEvent(new Event('input')); };
    erkenner.onend = () => { laeuft = false; mik.replaceChildren(...mitSymbol('mikro', 'Diktieren')); mik.setAttribute('aria-pressed', 'false'); };
    erkenner.onerror = (e) => { melde(m, e.error === 'not-allowed' ? 'Bitte erlaube dem Browser den Zugriff aufs Mikrofon.' : 'Die Spracherkennung hat nicht geklappt. Sie können auch die Mikrofon-Taste Ihrer Handy-Tastatur benutzen.'); };
    try { erkenner.start(); laeuft = true; mik.replaceChildren(...mitSymbol('stopp', 'Fertig')); mik.setAttribute('aria-pressed', 'true'); melde(m, 'Ich höre zu … Sprechen Sie jetzt. Nennen Sie keine Gesundheits- oder Zahlungsdaten.', 'info'); } catch { melde(m, 'Das Diktieren konnte nicht starten.'); }
  } }, mitSymbol('mikro', 'Diktieren')) : '';
  const ki = h('button', { type: 'button', class: 'btn sec small', onclick: async () => {
    if (feld.value.trim().length < 20) { melde(m, 'Die Notiz ist für eine Zusammenfassung noch zu kurz.'); return; }
    ki.disabled = true; melde(m, 'Wird zusammengefasst …', 'info');
    try { const r = await api('/api/vertrieb/notiz-zusammenfassen', { method: 'POST', body: { text: feld.value } }); feld.value = r.zusammenfassung.slice(0, Number(feld.maxLength) > 0 ? Number(feld.maxLength) : 1500); melde(m, 'Zusammengefasst. Bitte kurz prüfen. Dieser Text wurde mit KI-Unterstützung vorbereitet.', 'ok'); }
    catch (x) { melde(m, x.message); }
    ki.disabled = false;
  } }, mitSymbol('funke', 'Zusammenfassen'));
  return h('div', { class: 'row', style: 'gap:6px;flex-wrap:wrap;margin:4px 0' }, mik, ki, h('span', { class: 'small muted' }, SR ? 'Diktieren geht über den Browser (Google bzw. Apple).' : 'Zum Diktieren die Mikrofon-Taste der Handy-Tastatur nutzen.'));
}

export function kontaktKarte(optionen, url, wiedervorlage, extra = {}) {
  const m = h('div'), notiz = h('textarea', { rows: 2, placeholder: 'Kurze Notiz (freiwillig) – Sie können sie auch diktieren', maxlength: 1500, 'aria-label': 'Notiz' }), wv = wiedervorlageWahl(); wv.el.hidden = true;
  let wahl = null; const knoepfe = [];
  const speichern = h('button', { class: 'btn', disabled: true }, 'Speichern'), weiter = extra.naechster ? h('button', { class: 'btn sec', disabled: true }, 'Speichern & nächster Lead') : '';
  const grund = h('select', { 'aria-label': 'Grund für die Absage', style: 'display:none;width:auto' }, h('option', { value: '' }, 'Grund wählen …'), Object.entries(extra.verlustgruende || {}).map(([c, t]) => h('option', { value: c }, t)));
  const waehle = (o, b) => { wahl = o; wv.el.hidden = false; knoepfe.forEach(x => x.classList.remove('gewaehlt')); b.classList.add('gewaehlt'); const mehr = b.closest('details'); if (mehr) mehr.open = true; speichern.disabled = false; if (weiter) weiter.disabled = false;
    wv.tag.value = tagIn(o.wiedervorlage_tage); grund.style.display = o.code === 'kein_interesse' && extra.verlustgruende ? '' : 'none'; };
  optionen.forEach((o, i) => { const b = h('button', { type: 'button', class: 'btn sec' + (HAEUFIG.includes(o.code) ? '' : ' small'), 'data-code': o.code, onclick: () => waehle(o, b) }, extra.kurzwahl && i < 9 ? h('span', { class: 'muted', style: 'margin-right:4px' }, (i + 1) + ' ·') : '', o.text); knoepfe.push(b); });
  const los = async (danach) => { if (!wahl) return;
    if (wv.zeit.value && !wv.tag.value) { melde(m, 'Für die Uhrzeit bitte auch ein Datum wählen.'); return; }
    if (wahl.code === 'kein_interesse' && extra.verlustgruende && !grund.value) { melde(m, 'Bitte den Grund der Absage wählen. Das hilft bei der Auswertung.'); return; }
    try { const r = await api(url, { method: 'POST', body: { ergebnis: wahl.code, notiz: notiz.value || null, wiedervorlage: wv.tag.value || null, wiedervorlage_zeit: wv.zeit.value || null, verlust_grund: grund.value || null } });
      if (r && r.queued) { toast('Kein Netz: Der Eintrag ist gespeichert und wird gesendet, sobald wieder Netz da ist.', 'ok'); notiz.value = ''; return; }
      vibriere(25);
      if (danach) danach(r); else if (extra.nach) extra.nach(r, wahl); else location.reload(); } catch (x) { melde(m, x.message); } };
  speichern.onclick = () => los(null);
  if (weiter) /** @type {any} */ (weiter).onclick = () => los(extra.naechster);
  const box = h('div', { class: 'card kontaktkarte' }, h('h2', {}, extra.titel || 'Kontakt festhalten'),
    h('p', { class: 'small muted' }, extra.hinweis || 'Was ist passiert? Der Verlauf und, wo es passt, der Status werden automatisch gesetzt.'), m,
    h('div', { class: 'row', style: 'flex-wrap:wrap;gap:8px' }, knoepfe.filter(b => HAEUFIG.includes(b.dataset.code))),
    knoepfe.some(b => !HAEUFIG.includes(b.dataset.code)) ? h('details', { style: 'margin-top:8px' }, h('summary', { style: 'cursor:pointer' }, 'Weitere Ergebnisse'), h('div', { class: 'row', style: 'flex-wrap:wrap;gap:6px;margin-top:6px' }, knoepfe.filter(b => !HAEUFIG.includes(b.dataset.code)))) : '',
    h('div', { style: 'margin-top:10px' }, notiz, notizWerkzeug(notiz, m)),
    h('div', { class: 'row', style: 'margin-top:6px;align-items:flex-end;flex-wrap:wrap' }, grund, wv.el, h('div', { class: 'aktionsleiste' }, speichern, weiter)),
    wiedervorlage ? h('p', { class: 'small muted' }, 'Aktuelle Wiedervorlage: ' + datum(wiedervorlage)) : '');
  // Tastenkürzel am Computer: 1 bis 9 wählt das Ergebnis, N speichert und springt zum nächsten Lead, S speichert
  const taste = (/** @type {KeyboardEvent} */ e) => {
    if (!document.body.contains(box)) { document.removeEventListener('keydown', taste); return; }
    const t = /** @type {HTMLElement|null} */ (e.target);
    if (e.ctrlKey || e.metaKey || e.altKey || (t && (/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) || t.isContentEditable))) return;
    if (/^[1-9]$/.test(e.key) && knoepfe[Number(e.key) - 1]) { e.preventDefault(); knoepfe[Number(e.key) - 1].click(); }
    else if (e.key.toLowerCase() === 'n' && weiter && wahl) { e.preventDefault(); /** @type {HTMLElement} */ (weiter).click(); }
    else if (e.key.toLowerCase() === 's' && wahl) { e.preventDefault(); speichern.click(); }
  };
  document.addEventListener('keydown', taste);
  return box;
}

/** Knopf „Leitfaden“: öffnet den Gesprächsleitfaden zum Lead als Blatt, ohne die Seite zu verlassen (zum Nachlesen während des Anrufs).
 * @param {string} basis '/api/vertrieb' oder '/api/admin' */
export function leitfadenKnopf(basis, lid, l, allgemein = '') {
  return h('button', { type: 'button', class: 'btn sec small', onclick: () => dialog('Leitfaden: ' + l.firma, h('div', { class: 'stack' },
    skriptKarte(l.skript, l.skript_am, basis + '/leads/' + lid + '/skript'),
    h('p', { class: 'small muted' }, 'Merkhilfe: freundlich einsteigen, zuerst zuhören und fragen, dann einen konkreten Nutzen nennen, am Ende einen kleinen nächsten Schritt vorschlagen (Rückruf oder Termin). Bei „kein Interesse“ höflich verabschieden.'),
    allgemein ? h('p', {}, h('a', { href: allgemein, onclick: () => { document.querySelector('.dlgoverlay')?.remove(); } }, 'Allgemeiner Leitfaden mit Einwand-Antworten')) : '')) }, mitSymbol('buch', 'Leitfaden', 16));
}

/** Lead-Daten in Kurzform: nur ausgefüllte Felder, Telefon und E-Mail zum Anklicken, lange Notizen eingeklappt. */
export function leadDatenAnsicht(l, zusatz = []) {
  const felder = [['Ansprechpartner', l.ansprechpartner], ['Telefon', l.telefon, 'tel'], ['E-Mail', l.email, 'mail'], ['Website', l.website, 'web'], ['Branche', l.branche], ['Ort', [l.plz, l.ort].filter(Boolean).join(' ')],
    ['Größe', [l.groessenwert !== null && l.groessenwert !== undefined ? 'Wert ' + l.groessenwert + ' von 14' : '', l.groessenklasse || ''].filter(Boolean).join(' · ')], ['Mitarbeiter', l.mitarbeiter], ['Standorte', l.standorte], ['Rechtsform', l.rechtsform],
    ['Stellenanzeigen', l.stellenanzeigen ? 'ja' : ''], ['Google-Bewertungen', l.google_bewertungen], ...zusatz].filter(f => f[1] !== undefined && f[1] !== null && f[1] !== '' && f[1] !== '–');
  const wert = ([, w, art]) => art === 'tel' ? h('a', { href: 'tel:' + String(w).replace(/[^+\d]/g, ''), 'data-lead': l.id, 'data-firma': l.firma }, w)
    : art === 'mail' ? h('a', { href: 'mailto:' + w }, w)
      : art === 'web' ? h('a', { href: /^https?:/.test(w) ? w : 'https://' + w, target: '_blank', rel: 'noopener' }, String(w).replace(/^https?:\/\//, '').replace(/\/$/, '')) : String(w);
  const lang = l.notiz && l.notiz.length > 140;
  return h('div', {}, felder.length ? h('div', { class: 'form2 leaddaten' }, felder.map(f => h('div', {}, h('div', { class: 'small muted' }, f[0]), h('div', {}, wert(f))))) : h('p', { class: 'muted' }, 'Noch keine Kontaktdaten. Mit „Daten bearbeiten“ ergänzen.'),
    l.notiz ? (lang ? h('details', { class: 'leadnotiz' }, h('summary', { class: 'small muted' }, 'Notiz: ' + l.notiz.slice(0, 90) + ' …'), h('p', { class: 'muted' }, l.notiz)) : h('p', { class: 'muted leadnotiz' }, l.notiz)) : '');
}

/**
 * Lead-Seite: der erste Bereich (der Ablauf) ist immer sichtbar, alle weiteren (Angebot, Details und Verlauf) liegen als einzeilige, zugeklappte Abschnitte darunter.
 * Ein vorher gemerkter Bereich (z. B. „Angebot“ nach dem Anruf-Dialog) wird aufgeklappt.
 */
export function leadReiter(lid, reiter) {
  let gemerkt = null; try { const o = JSON.parse(sessionStorage.getItem('mk-leadreiter') || 'null'); if (o && o.lid === lid) gemerkt = o.k; sessionStorage.removeItem('mk-leadreiter'); } catch { /* egal */ }
  const [haupt, ...weitere] = reiter;
  return h('div', { class: 'stack' }, haupt[2], ...weitere.map(([key, text, inhalt]) => {
    const d = /** @type {HTMLDetailsElement} */ (h('details', { class: 'card abschnitt leadabschnitt', 'data-bereich': key }, h('summary', {}, h('h2', {}, text)), h('div', { class: 'abschnittinhalt' }, inhalt)));
    if (gemerkt === key) { d.open = true; setTimeout(() => d.scrollIntoView({ behavior: 'smooth', block: 'start' }), 600); }
    return d;
  }));
}
/** Merkt den Reiter vor dem Öffnen eines Leads (z. B. „Angebot“ direkt nach dem Anruf-Dialog). */
export function leadReiterSetzen(lid, k) { try { sessionStorage.setItem('mk-leadreiter', JSON.stringify({ lid, k })); } catch { /* egal */ } }

/** „⋯ Mehr“: selten gebrauchte Knöpfe in einem kleinen Menü. */
export function mehrMenue(...knoepfe) {
  const items = knoepfe.flat().filter(Boolean);
  if (!items.length) return '';
  const d = /** @type {HTMLDetailsElement} */ (h('details', { class: 'mehr' }, h('summary', { class: 'btn sec small' }, '⋯ Mehr'), h('div', { class: 'mehr-liste' }, items)));
  const aus = (/** @type {Event} */ e) => { if (!document.body.contains(d)) { document.removeEventListener('click', aus); return; } if (!d.contains(/** @type {Node} */ (e.target))) d.open = false; };
  document.addEventListener('click', aus);
  return d;
}

// Gesprächsleitfaden (KI) für einen Lead: zeigt den gespeicherten Entwurf, Knopf erzeugt oder erneuert ihn
export function skriptKarte(skript, skriptAm, url) {
  const m = h('div'), box = h('div');
  const zeige = (s) => box.replaceChildren(...[
    s.aufhaenger ? [h('h3', {}, 'Warum dieser Betrieb'), h('p', {}, s.aufhaenger)] : null,
    h('h3', {}, 'Einstieg (wörtlich)'), h('p', {}, s.einstieg),
    (s.fragen || []).length ? [h('h3', {}, 'Fragen an den Betrieb'), h('ul', {}, s.fragen.map(f => typeof f === 'string' ? h('li', {}, f)
      : h('li', {}, h('b', {}, f.frage), f.warum ? h('span', { class: 'muted' }, ' – ' + f.warum) : null)))] : null,
    h('h3', {}, 'Was Markentrix für den Betrieb tun kann'), h('p', {}, s.nutzen),
    (s.einwaende || []).length ? [h('h3', {}, 'Einwände und was Sie sagen'), ...s.einwaende.map(e => h('div', { class: 'card', style: 'margin:8px 0;padding:10px 12px' },
      h('p', { style: 'margin:0 0 4px' }, h('b', {}, 'Kunde: '), '„' + e.einwand + '“'),
      h('p', { style: 'margin:0 0 4px' }, h('b', {}, 'Sie: '), e.antwort),
      e.rueckfrage ? h('p', { class: 'small muted', style: 'margin:0' }, 'Rückfrage: ' + e.rueckfrage) : null))] : null,
    h('h3', {}, 'Abschluss (wörtlich)'), h('p', {}, s.abschluss),
    s.wenn_nein ? [h('h3', {}, 'Bei einem klaren Nein'), h('p', {}, s.wenn_nein)] : null,
    (s.nicht_sagen || []).length ? [h('h3', {}, 'Lieber nicht sagen'), h('ul', {}, s.nicht_sagen.map(x => h('li', {}, x)))] : null,
  ].flat().filter(Boolean));
  if (skript) zeige(skript);
  const knopf = h('button', { class: 'btn sec small', onclick: async () => { knopf.disabled = true; melde(m, 'Wird erstellt …', 'info');
    try { zeige(await api(url, { method: 'POST' })); melde(m, 'Neuer Entwurf erstellt.', 'ok'); } catch (x) { melde(m, x.message); } knopf.disabled = false; } }, skript ? 'Neu erstellen' : 'Gesprächsleitfaden erstellen');
  return h('div', { class: 'card' }, h('h2', {}, 'Gesprächsleitfaden (KI-Entwurf)'),
    h('p', { class: 'small muted' }, 'Ein Vorschlag aus den Daten dieses Betriebs. Bitte nicht ablesen, nichts versprechen und keine Preise nennen. Wer kein Interesse hat, wird respektiert. Dieser Text wurde mit KI-Unterstützung vorbereitet.' + (skriptAm ? ' Erstellt am ' + datum(skriptAm) + '.' : '')), m, box, h('p', {}, knopf));
}
