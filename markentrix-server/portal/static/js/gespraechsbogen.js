// Gesprächsbogen (6 feste Fragen je Lead) und Zusammenfassung Erstgespräch (Entwurf, PDF, Mail an den Lead).
// Gemeinsam für Admin und Vertrieb; `basis` ist z. B. '/api/admin/leads/<id>' oder '/api/vertrieb/leads/<id>'.
import { h, api, dialog, melde, zeit } from './common.js';
import { sprechKnopf, sprechenGeht, zahlenAus } from './sprache.js';

const ZEILEN = 'min-height:84px';

/** Sechs Fragen mit Nachfragen, Zahlenfeldern und Kanal. Speichert automatisch kurz nach der letzten Eingabe. */
export async function bogenKarte(basis) {
  const d = await api(basis + '/gespraechsbogen');
  const a = { ...d.antworten };
  const meldung = h('div'), stand = h('span', { class: 'small muted', 'aria-live': 'polite' }, d.geaendert_am ? 'Gespeichert ' + zeit(d.geaendert_am) : '');
  let timer = null, laufend = false;
  const speichern = async () => {
    if (laufend) { timer = setTimeout(speichern, 500); return; }
    laufend = true; stand.textContent = 'Speichert …';
    try { await api(basis + '/gespraechsbogen', { method: 'PUT', body: a }); stand.textContent = 'Gespeichert ' + zeit(new Date().toISOString()); meldung.replaceChildren(); }
    catch (x) { stand.textContent = 'Nicht gespeichert'; melde(meldung, x.message); }
    laufend = false;
  };
  const offenePflicht = () => d.fragen.filter(f => f.pflicht && !(String(a[f.id] || '').trim() || f.zahlen.some(z => a[z.id] !== undefined && a[z.id] !== ''))).map(f => f.titel);
  const pflichtHinweis = h('p', { class: 'small muted', style: 'margin:0 0 6px' });
  const hinweisNeu = () => { const o = offenePflicht(); pflichtHinweis.textContent = o.length ? 'Pflicht vor dem Termin, noch offen: ' + o.join(', ') + '.' : 'Pflichtfragen beantwortet, Termin möglich.'; };
  hinweisNeu();
  const geaendert = (k, v) => { setTimeout(hinweisNeu, 0); if (v === '' || v === null) delete a[k]; else a[k] = v; clearTimeout(timer); stand.textContent = 'Ungespeichert …'; timer = setTimeout(speichern, 1200); };
  const text = (k, label, zeilen, bei) => {
    const feld = h('textarea', { rows: zeilen || 3, style: ZEILEN, maxlength: 2000, value: a[k] || '', oninput: (e) => geaendert(k, e.target.value) });
    return h('label', { class: 'small' }, label, feld, sprechKnopf(feld, bei));
  };
  // Nach dem Sprechen: erkannte Zahlen als Vorschlag, die der Vertriebler mit einem Klick in ein Zahlenfeld übernimmt (nichts wird geraten oder automatisch eingetragen).
  const vorschlag = (f) => {
    const box = h('div', { class: 'small', 'aria-live': 'polite' });
    const zeige = (t) => {
      const zahlen = zahlenAus(t); if (!zahlen.length || !f.zahlen.length) return;
      box.replaceChildren(h('span', { class: 'muted' }, 'Erkannte Zahlen übernehmen: '), zahlen.map(n => h('span', { class: 'row', style: 'gap:4px;display:inline-flex;margin-right:10px' }, h('b', {}, String(n).replace('.', ',')), ' →',
        f.zahlen.map(z => h('button', { type: 'button', class: 'btn sec small', onclick: () => {
          const feld = box.closest('.stack').querySelector('input[data-zahl="' + z.id + '"]'); a[z.id] = n; if (feld) feld.value = n;
          geaendert(z.id, n); box.replaceChildren(h('span', { class: 'muted' }, String(n).replace('.', ',') + ' als ' + z.label + ' übernommen.'));
        } }, z.label)))));
    };
    return { box, zeige };
  };
  const zahl = (z) => h('label', { class: 'small' }, z.label + ' (' + z.einheit + ')', h('input', { type: 'number', 'data-zahl': z.id, inputmode: 'decimal', min: 0, step: 'any', value: a[z.id] ?? '', placeholder: z.hinweis, onchange: (e) => geaendert(z.id, e.target.value === '' ? '' : Number(e.target.value)) }));
  const fertigFrage = (f) => !!(a[f.id] && String(a[f.id]).trim());
  const stufen = [...d.fragen.map((f, i) => ({ f, i })), { uebergabe: true }];
  let pos = Math.max(0, d.fragen.findIndex(f => !fertigFrage(f))); if (pos < 0 || d.fragen.every(fertigFrage)) pos = 0;
  const punkte = h('div', { class: 'bogenpunkte', role: 'group', 'aria-label': 'Fragen' }), inhalt = h('div', { class: 'stack bogenfrage' }), nav = h('div', { class: 'row bogennav' });
  const frage = (f, i) => {
    const v = vorschlag(f), nach = f.nachfrage ? text(f.id + '_nach', 'Antwort zur Nachfrage', 2, v.zeige) : null;
    const zahlenFelder = [...f.zahlen.map(zahl), f.auswahl ? h('label', { class: 'small' }, f.auswahl.label, h('select', { onchange: (e) => geaendert(f.auswahl.id, e.target.value) },
      h('option', { value: '' }, '– wählen –'), f.auswahl.optionen.map(o => h('option', { value: o, selected: a[f.auswahl.id] === o }, o)))) : ''].filter(Boolean);
    return h('div', { class: 'stack' },
      h('div', { class: 'row', style: 'gap:8px;align-items:center;justify-content:space-between;flex-wrap:nowrap' },
        h('p', { class: 'small muted', style: 'margin:0' }, 'Frage ' + (i + 1) + ' von ' + d.fragen.length + ' · ' + f.titel + (f.pflicht ? ' · Pflicht' : ' · frei')),
        h('select', { class: 'small', 'data-quelle': f.id, 'aria-label': 'Herkunft der Angabe', title: 'Woher kommt die Angabe?', style: 'max-width:34%;min-height:32px;flex:none', onchange: (e) => geaendert(f.id + '_quelle', e.target.value) },
          h('option', { value: '' }, 'Bestätigt'), Object.entries(d.quellen || {}).filter(([k]) => k !== 'bestaetigt').map(([k, t]) => h('option', { value: k, selected: a[f.id + '_quelle'] === k }, k === 'offen' ? 'Offen' : 'Vermutet')))),
      h('p', { class: 'bogenfragetext' }, f.frage),
      text(f.id, 'Antwort', 4, v.zeige), v.box,
      zahlenFelder.length ? h('div', { class: 'form2 bogenzahlen' }, zahlenFelder) : '',
      nach ? h('details', { open: !!a[f.id + '_nach'] }, h('summary', { class: 'small muted' }, 'Nachfrage: ' + f.nachfrage), nach) : '');
  };
  const uebergabe = () => h('div', { class: 'stack' },
    h('p', { class: 'small muted', style: 'margin:0' }, 'Zum Schluss · Übergabe an den Closer'),
    h('p', { class: 'bogenfragetext' }, 'Kurze Notizen für den Closer. Er fragt dann nicht noch einmal dasselbe. Was du nur vermutest, schreib als Einschätzung dazu.'),
    d.uebergabe.map(u => text(u.id, u.label + ' (' + u.hinweis + ')', 2)));
  const gehe = (n) => { clearTimeout(timer); if (stand.textContent.startsWith('Ungespeichert')) speichern(); pos = Math.min(Math.max(n, 0), stufen.length - 1); zeichne(); };
  const zeichne = () => {
    punkte.replaceChildren(...stufen.map((st, n) => { const ok = st.f ? fertigFrage(st.f) : d.uebergabe.some(u => a[u.id]);
      return h('button', { type: 'button', class: (n === pos ? 'on ' : '') + (ok ? 'ok' : ''), 'aria-current': n === pos ? 'step' : 'false', 'aria-label': st.f ? 'Frage ' + (n + 1) + ': ' + st.f.titel + (st.f.pflicht ? ' (Pflicht)' : ' (freiwillig)') + (ok ? ' (beantwortet)' : '') : 'Übergabe an den Closer', onclick: () => gehe(n) }, st.f ? String(n + 1) : 'C'); }));
    const st = stufen[pos];
    inhalt.replaceChildren(st.f ? frage(st.f, st.i) : uebergabe());
    nav.replaceChildren(pos > 0 ? h('button', { type: 'button', class: 'btn sec', onclick: () => gehe(pos - 1) }, '← Zurück') : '', h('span', { class: 'grow' }),
      pos < stufen.length - 1 ? h('button', { type: 'button', class: 'btn', onclick: () => gehe(pos + 1) }, pos === stufen.length - 2 ? 'Weiter: Übergabe →' : 'Nächste Frage →') : '');
  };
  zeichne();
  return h('div', { class: 'card bogenkarte' }, h('div', { class: 'row' }, h('h2', { class: 'grow' }, 'Gesprächsbogen'), stand),
    pflichtHinweis,
    sprechenGeht() ? h('p', { class: 'small muted', style: 'margin:0 0 8px' }, 'Antworten speichern sich automatisch. Mit dem Mikrofon einsprechen geht auch, bitte danach kurz prüfen.') : h('p', { class: 'small muted', style: 'margin:0 0 8px' }, 'Antworten speichern sich automatisch.'),
    meldung, punkte, inhalt, nav);
}

const leerListe = (l) => Array.isArray(l) ? l : [];

/** Zusammenfassung Erstgespräch: Entwurf aus dem Bogen, bearbeiten, PDF ansehen, per Mail senden. */
export async function zusammenfassungKarte(basis) {
  const box = h('div');
  const meldung = h('div');
  const laden = async () => { try { zeichne(await api(basis + '/zusammenfassung')); } catch (x) { melde(meldung, x.message); } };

  const zeichne = (s) => {
    const e = s.entwurf;
    const verlauf = s.gesendet.length ? h('div', { class: 'stack' }, h('h3', {}, 'Bereits gesendet'),
      s.gesendet.map(g => h('p', { class: 'small', style: 'margin:0' }, zeit(g.gesendet_am) + ' an ' + g.an + ' · ', h('a', { href: basis + '/zusammenfassung/' + g.id + '/pdf', target: '_blank', rel: 'noopener' }, 'PDF ansehen')))) : '';
    if (!e) {
      box.replaceChildren(h('p', { class: 'small muted' }, 'Aus den Antworten im Gesprächsbogen wird ein Entwurf erstellt. Er lässt sich danach bearbeiten, als PDF ansehen und per E-Mail senden.'),
        h('p', {}, h('button', { class: 'btn', onclick: async (ev) => { ev.target.disabled = true; try { zeichne(await api(basis + '/zusammenfassung/entwurf', { method: 'POST' })); } catch (x) { melde(meldung, x.message); ev.target.disabled = false; } } }, 'Entwurf erstellen')), verlauf);
      return;
    }
    const w = JSON.parse(JSON.stringify(e));
    const feld = (k, label, zeilen) => h('label', { class: 'small' }, label, zeilen ? h('textarea', { rows: zeilen, style: ZEILEN, maxlength: 4000, value: w[k] || '', oninput: (ev) => { w[k] = ev.target.value; } })
      : h('input', { type: 'text', maxlength: 300, value: w[k] || '', oninput: (ev) => { w[k] = ev.target.value; } }));
    const paare = (k, label, a, b, la, lb) => { w[k] = leerListe(w[k]); const wrap = h('div', { class: 'stack' });
      const neu = () => wrap.replaceChildren(...w[k].map((p, i) => h('div', { class: 'stack', style: 'padding:8px;border:1px solid var(--line);border-radius:12px' },
        h('input', { type: 'text', 'aria-label': la + ' ' + (i + 1), placeholder: la, value: p[a] || '', oninput: (ev) => { p[a] = ev.target.value; } }),
        h('textarea', { rows: 3, style: ZEILEN, 'aria-label': lb + ' ' + (i + 1), placeholder: lb, value: p[b] || '', oninput: (ev) => { p[b] = ev.target.value; } }),
        h('button', { class: 'btn bad small', onclick: () => { w[k].splice(i, 1); neu(); } }, 'Entfernen'))),
        h('button', { class: 'btn sec small', onclick: () => { w[k].push({ [a]: '', [b]: '' }); neu(); } }, '+ ' + label));
      neu(); return h('div', { class: 'stack' }, h('h3', { style: 'margin:0' }, label), wrap); };
    w.schritte = leerListe(w.schritte);
    const schritte = h('textarea', { rows: 5, style: ZEILEN, 'aria-label': 'Nächste Schritte, ein Schritt pro Zeile', value: w.schritte.join('\n'), oninput: (ev) => { w.schritte = ev.target.value.split('\n').map(x => x.trim()).filter(Boolean); } });
    const an = h('input', { type: 'email', inputmode: 'email', autocomplete: 'off', value: s.email || '', placeholder: 'E-Mail-Adresse des Leads' });
    const speichern = async () => { const r = await api(basis + '/zusammenfassung', { method: 'PUT', body: w }); return r; };
    const hinweis = s.offene_platzhalter.length ? h('div', { class: 'warnbox small', role: 'status' }, 'Noch auszufüllen (Stellen in ⟦…⟧): ' + s.offene_platzhalter.length + '. Senden ist erst danach möglich.') : '';
    const senden = h('button', { class: 'btn', disabled: s.gesperrt, onclick: async (ev) => {
      if (!confirm('Zusammenfassung jetzt per E-Mail an ' + an.value.trim() + ' senden?')) return;
      ev.target.disabled = true;
      try { await speichern(); const r = await api(basis + '/zusammenfassung/senden', { method: 'POST', body: { an: an.value.trim() } }); melde(meldung, 'Gesendet an ' + r.an + '.', 'ok'); await laden(); }
      catch (x) { melde(meldung, x.message); ev.target.disabled = false; await laden().catch(() => {}); melde(meldung, x.message); }
    } }, 'Per E-Mail senden');
    box.replaceChildren(hinweis,
      h('details', { class: 'entwurfdetails', open: s.offene_platzhalter.length > 0 }, h('summary', { class: 'small' }, 'Entwurf lesen und bearbeiten'), h('div', { class: 'stack', style: 'margin-top:10px' },
        feld('gespraechspartner', 'Gesprächspartner'), feld('thema', 'Thema'), feld('naechster_schritt', 'Nächster Schritt'),
        feld('zusammenfassung', 'Gesprächszusammenfassung', 6),
        paare('probleme', 'Problempunkt', 'titel', 'text', 'Titel', 'Beschreibung'),
        feld('auf_dem_spiel', 'Was auf dem Spiel steht', 4),
        paare('loesung', 'Lösungsansatz', 'titel', 'text', 'Titel', 'Beschreibung'),
        paare('rahmen', 'Rahmen', 'label', 'wert', 'Bezeichnung', 'Wert'),
        h('label', { class: 'small' }, 'Nächste Schritte (eine Zeile pro Schritt)', schritte))),
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin-top:12px' },
        h('button', { class: 'btn sec', onclick: async (ev) => { ev.target.disabled = true; try { const r = await speichern(); melde(meldung, 'Gespeichert.' + (r.offene_platzhalter.length ? ' Noch ' + r.offene_platzhalter.length + ' Stelle(n) in ⟦…⟧ offen.' : ''), 'ok'); await laden(); melde(meldung, 'Gespeichert.', 'ok'); } catch (x) { melde(meldung, x.message); ev.target.disabled = false; } } }, 'Speichern'),
        h('button', { class: 'btn sec', onclick: async () => { try { await speichern(); window.open(basis + '/zusammenfassung/pdf', '_blank', 'noopener'); } catch (x) { melde(meldung, x.message); } } }, 'PDF ansehen'),
        h('button', { class: 'btn bad', onclick: async (ev) => { if (!confirm('Entwurf verwerfen?')) return; ev.target.disabled = true; try { await api(basis + '/zusammenfassung', { method: 'DELETE' }); await laden(); } catch (x) { melde(meldung, x.message); ev.target.disabled = false; } } }, 'Verwerfen'),
        h('button', { class: 'btn sec', onclick: async (ev) => { if (!confirm('Entwurf neu aus dem Gesprächsbogen erstellen? Ihre Änderungen gehen verloren.')) return; ev.target.disabled = true; try { zeichne(await api(basis + '/zusammenfassung/entwurf', { method: 'POST' })); } catch (x) { melde(meldung, x.message); ev.target.disabled = false; } } }, 'Neu aus Bogen')),
      h('div', { class: 'stack', style: 'margin-top:14px' }, h('h3', { style: 'margin:0' }, 'An den Lead senden'), an,
        s.gesperrt ? h('p', { class: 'small muted' }, 'Dieser Lead ist gesperrt oder verloren. Es wird nichts gesendet.') : '',
        !s.mail_eingerichtet ? h('p', { class: 'small muted' }, 'Mail-Versand ist noch nicht eingerichtet.') : '',
        senden), verlauf);
  };
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Zusammenfassung Erstgespräch'),
    h('p', { class: 'small muted' }, 'PDF und Mail an den Lead, nur auf Ihren Klick. Bitte alles vor dem Senden prüfen und nichts versprechen, was nicht abgesprochen ist. Dieser Text wurde mit KI-Unterstützung vorbereitet.'), meldung, box);
}

/** Übergabe-Übersicht für den Closer: alles Wichtige auf einen Blick, wie vom Setter erfasst. */
export async function uebergabeKarte(basis) { return uebergabeAnsicht(await api(basis + '/uebergabe'), 'Übergabe vom Setter'); }

/** Setter: Rückfrage des Closers beantworten. Erscheint nur, wenn eine Rückfrage offen ist. */
export async function rueckfrageKarte(basis) {
  const u = await api(basis + '/uebergabe', { leise: true });
  if (u.uebergabe_status !== 'rueckfrage') return '';
  const m = h('div');
  return h('div', { class: 'card stack', 'data-rueckfrage-setter': '1' }, h('h2', {}, 'Rückfrage des Closers'), h('p', { style: 'margin:0;white-space:pre-wrap' }, u.rueckfrage),
    h('p', { class: 'small muted', style: 'margin:0' }, 'Ergänze die Antwort im Gesprächsbogen oder in den Übergabenotizen und gib die Übergabe dann zurück.'), m,
    h('button', { class: 'btn', onclick: async (e) => { e.target.disabled = true; try { await api(basis + '/uebergabe-ergaenzt', { method: 'POST' }); location.reload(); } catch (x) { melde(m, x.message); e.target.disabled = false; } } }, 'Ergänzt, zurück an den Closer'));
}

/** Kundenakte (nur Admin): die Übergabe, wie sie beim Kundenwerden festgehalten wurde. Ohne Eintrag erscheint nichts. */
export async function kundenUebergabeKarte(kid) {
  const r = await api('/api/admin/kunden/' + kid + '/uebergabe');
  return r.uebergabe ? uebergabeAnsicht({ ...r.uebergabe, uebergabe_status: null, rueckfrage: null }, 'Übergabe aus dem Vertrieb (Stand ' + zeit(r.erstellt_am) + ')') : '';
}

const QUELLE_KLASSE = { bestaetigt: 'Vom Interessenten bestätigt', einschaetzung: 'Einschätzung des Setters', offen: 'Noch zu klären' };

/** Strukturierte Übergabe (Bereiche A bis G): Kurzfassung oben, jede Angabe mit Herkunft, offene Punkte gesammelt. */
function uebergabeStruktur(u, titel) {
  const offen = [];
  const bereich = (b) => {
    const zeilen = b.felder.filter(f => {
      const leer = !String(f.wert || '').trim();
      if (leer && f.zeigen_wenn_leer) offen.push(f.label);
      return !leer;
    });
    if (!zeilen.length) return '';
    return h('section', { class: 'uebergabe-bereich', 'aria-label': b.titel }, h('h3', { style: 'margin:10px 0 4px' }, b.id + ' · ' + b.titel),
      h('dl', { style: 'margin:0' }, zeilen.map(f => h('div', { style: 'padding:4px 0' }, h('dt', { class: 'small muted' }, f.label, ' ', h('span', { class: 'quelle quelle-' + f.quelle, style: 'font-size:12px;border:1px solid var(--line);border-radius:10px;padding:0 6px' }, QUELLE_KLASSE[f.quelle] || '')),
        h('dd', { style: 'margin:0;white-space:pre-wrap;font-weight:600' }, f.wert)))));
  };
  const teile = u.bereiche.map(bereich);
  return h('div', { class: 'card' }, h('h2', {}, titel),
    u.uebergabe_status ? h('p', { class: 'small', role: 'status', 'data-uebergabe-status': u.uebergabe_status }, h('b', {}, 'Nächste Aktion: '), u.naechste_aktion_bei === 'setter' ? 'beim Setter. ' : 'beim Closer. ', u.naechste_aktion) : '',
    u.rueckfrage ? h('p', { class: 'warnbox small', role: 'note' }, 'Rückfrage des Closers: ' + u.rueckfrage) : '',
    h('div', { class: 'uebergabe-kurz' }, u.zusammenfassung.map(z => h('p', { style: 'margin:0 0 4px' }, z))),
    teile,
    offen.length ? h('section', { class: 'uebergabe-offen', 'aria-label': 'Noch zu klären' }, h('h3', { style: 'margin:10px 0 4px' }, 'Noch zu klären'), h('ul', { style: 'margin:0;padding-left:18px' }, offen.map(o => h('li', {}, o)))) : '',
    u.zugriff && u.zugriff.length ? h('p', { class: 'small muted' }, 'Zugriff auf diese Daten und Fragen: ' + u.zugriff.join(' · ')) : '');
}

function uebergabeAnsicht(u, titel) {
  if (u.bereiche) return uebergabeStruktur(u, titel);
  const zeile = (k, v) => v ? h('tr', {}, h('th', { scope: 'row', style: 'text-align:left;vertical-align:top;padding:6px 10px 6px 0;white-space:nowrap;font-weight:600' }, k), h('td', { style: 'padding:6px 0;white-space:pre-wrap' }, v)) : '';
  const kontakt = [u.ansprechpartner, u.telefon, u.email].filter(Boolean).join(' · ');
  const zeilen = [['Betrieb und Ansprechpartner', [u.betrieb, kontakt].filter(Boolean).join(' · ')], ['Termin', u.termin], ['Videolink', u.videolink], ['Quelle', u.quelle],
    ['Das habe ich gesehen', u.gesehen], ['Das hat er gesagt', u.zitate], ['Verlust', [u.verlust, u.kanal ? 'Kanal: ' + u.kanal : ''].filter(Boolean).join('\n')],
    ['Einwände', u.einwaende], ['Zahlen', u.zahlen], ['Ziel', [u.ziel, u.ziel_nach].filter(Boolean).join('\n')], ['Entscheidung', [u.entscheidung, u.entscheidung_nach].filter(Boolean).join('\n')], ['Hinweise', u.hinweise]];
  return h('div', { class: 'card' }, h('h2', {}, titel),
    h('table', { style: 'width:100%;border-collapse:collapse' }, h('tbody', {}, zeilen.map(([k, v]) => zeile(k, v)))),
    u.zugriff && u.zugriff.length ? h('p', { class: 'small muted' }, 'Zugriff auf diese Daten und Fragen: ' + u.zugriff.join(' · ')) : '',
    u.setter ? h('p', { class: 'small', style: 'margin-bottom:0' }, 'Einstieg: „Sie hatten ' + u.setter + ' erzählt, dass …“ Bitte nicht dasselbe noch einmal abfragen.') : '');
}

/** Closer, Schritt „Übergabe lesen“: vier Zeilen auf einen Blick, großer Knopf für den Videolink, alles Weitere zum Aufklappen. */
export async function closerLesen(basis) {
  const u = await api(basis + '/uebergabe');
  const zeile = (k, v) => v ? h('div', {}, h('span', { class: 'small muted' }, k), h('div', { style: 'white-space:pre-wrap;font-weight:600' }, v)) : '';
  const wer = [u.ansprechpartner, u.telefon].filter(Boolean).join(' · ');
  const weh = [u.verlust || u.gesehen, u.kanal ? 'Kanal: ' + u.kanal : ''].filter(Boolean).join(' · ');
  const hat = [wer, weh, u.zahlen, u.einwaende].some(Boolean);
  const meld = h('div');
  const neuLaden = () => location.reload();
  const aktion = u.uebergabe_status === 'uebergeben' ? h('div', { class: 'card stack', 'data-uebergabe-aktion': 'closer' },
    h('p', { style: 'margin:0' }, h('b', {}, 'Diese Übergabe wartet auf dich.'), ' Übernimm sie oder gib sie mit einer konkreten Rückfrage zurück.'), meld,
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
      h('button', { class: 'btn', 'data-uebernehmen': '1', onclick: async (e) => { e.target.disabled = true; try { await api(basis + '/uebergabe-uebernehmen', { method: 'POST' }); neuLaden(); } catch (x) { melde(meld, x.message); e.target.disabled = false; } } }, 'Übergabe übernehmen'),
      h('button', { class: 'btn sec', 'data-rueckfrage': '1', onclick: () => {
        const frage = h('textarea', { rows: 4, maxlength: 1000, 'aria-label': 'Konkrete Rückfrage an den Setter', placeholder: 'Was genau fehlt dir? Zum Beispiel: Wer entscheidet außer dem Ansprechpartner?' });
        const m2 = h('div');
        dialog('Mit Rückfrage zurückgeben', h('div', { class: 'stack' }, h('p', { class: 'small muted' }, 'Der Lead bleibt dir zugeteilt. Der Setter sieht deine Frage und ergänzt die Übergabe.'), frage, m2,
          h('button', { class: 'btn', onclick: async (ev) => { ev.target.disabled = true; try { await api(basis + '/uebergabe-rueckfrage', { method: 'POST', body: { frage: frage.value } }); neuLaden(); } catch (x) { melde(m2, x.message); ev.target.disabled = false; } } }, 'Rückfrage senden')));
      } }, 'Mit Rückfrage zurückgeben'))) : u.uebergabe_status === 'rueckfrage' ? h('div', { class: 'card', 'data-uebergabe-aktion': 'setter' }, h('p', { style: 'margin:0' }, h('b', {}, 'Die Rückfrage liegt beim Setter.'), ' ', u.rueckfrage || '')) : '';
  return h('div', { class: 'stack' }, aktion,
    h('div', { class: 'card' }, h('h2', {}, u.betrieb || 'Übergabe'),
      u.zusammenfassung ? h('div', { class: 'uebergabe-kurz' }, u.zusammenfassung.map(z => h('p', { style: 'margin:0 0 4px' }, z))) : '',
      u.termin ? h('p', { style: 'margin:0 0 8px' }, '📅 ' + u.termin) : h('p', { class: 'small muted', style: 'margin:0 0 8px' }, 'Noch kein Gespräch gebucht.'),
      u.videolink && /^https:\/\//.test(u.videolink) ? h('p', { style: 'margin:0 0 10px' }, h('a', { class: 'btn videostart', href: u.videolink, target: '_blank', rel: 'noopener' }, '🎥 Videogespräch öffnen')) : '',
      hat ? h('div', { class: 'stack' }, zeile('Wer', wer), zeile('Was weh tut', weh), zeile('Zahlen', u.zahlen), zeile('Einwand', u.einwaende)) : h('p', { class: 'small muted' }, 'Der Setter hat im Gesprächsbogen noch nichts festgehalten. Frag im Gespräch von vorn.'),
      u.setter ? h('p', { class: 'small muted', style: 'margin-bottom:0' }, 'Einstieg: „Sie hatten ' + u.setter + ' erzählt, dass …“ Bitte nicht dasselbe noch einmal abfragen.') : ''),
    h('details', {}, h('summary', { class: 'small muted' }, 'Alles aus der Übergabe'), uebergabeAnsicht(u, 'Übergabe vom Setter')));
}
