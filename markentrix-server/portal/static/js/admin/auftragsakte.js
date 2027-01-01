// A01–A10 am Kunden: Auftragsakte (Sicht auf vorhandene Daten), Leistungsumfang mit Änderungen, Umsetzungsübergabe, Qualitätsprüfung, Zugänge.
import { h, api, dialog, datum, melde } from '../common.js';
import { fehler, knopf } from './kern.js';

const K = (kid) => '/api/admin/kunden/' + kid;
const feld = (label, el) => h('div', {}, h('label', {}, label), el);
const STUFE = { blockiert: 'bad', hinweis: 'warn' };
const DRINGLICH = { hoch: 'bad', mittel: 'warn', niedrig: '' };
const zeile = (titel, info, ...aktionen) => h('li', {}, h('div', { class: 'pt' }, h('b', {}, titel), info ? h('span', { class: 'small muted' }, info) : ''), ...aktionen);

export async function auftragsakteKarte(kid) {
  const m = h('div'), box = h('div');
  const laden = async () => {
    const a = await api(K(kid) + '/auftragsakte'), u = a.umsetzungsuebergabe;
    const verantw = u ? (u.verantwortlich_name || 'noch niemand') : 'keine Umsetzungsübergabe';
    box.replaceChildren(
      h('p', {}, h('b', {}, 'Projektverantwortlich: '), verantw, u ? h('span', { class: 'small muted' }, ' · Übergabe: ' + u.status) : '', ' ',
        u ? knopf('Ich übernehme', async () => { try { await api(K(kid) + '/umsetzung/uebernehmen', { method: 'POST' }); await laden(); } catch (x) { fehler(m, x); } }, 'sec') :
          knopf('Umsetzungsübergabe anlegen', async () => { try { await api(K(kid) + '/umsetzung/anlegen', { method: 'POST' }); await laden(); } catch (x) { fehler(m, x); } }, 'sec')),
      h('p', { class: 'small muted' }, 'Vertrieb: Setter ' + (a.vertrieb.setter || '–') + ', Closer ' + (a.vertrieb.closer || '–') + ' · ' + a.leistungen.length + ' Leistung(en) · ' + a.aufgaben.filter(x => x.status === 'offen').length + ' offene Aufgabe(n) · ' + a.freigaben.filter(x => x.status === 'wartet').length + ' Freigabe(n) wartend'),
      a.hinweise.length ? h('ul', { class: 'prio' }, a.hinweise.map(x => h('li', {}, h('span', { class: 'pill ' + (STUFE[x.stufe] || '') }, x.stufe === 'blockiert' ? 'Blockiert' : 'Hinweis'), h('div', { class: 'pt' }, x.text)))) : h('p', { class: 'small muted' }, 'Keine fehlenden oder widersprüchlichen Verknüpfungen gefunden.'),
      a.rueckfragen.length ? h('div', {}, h('b', {}, 'Rückfragen'), h('ul', { class: 'prio' }, a.rueckfragen.map(r => zeile(r.frage, (r.status === 'offen' ? 'offen, an ' : 'beantwortet, an ') + (r.an_name || r.an_typ) + (r.antwort ? ' · Antwort: ' + r.antwort : ''),
        r.status === 'offen' ? knopf('Beantworten', () => antwort(r.id, laden), 'sec') : '')))) : '',
      h('p', {}, knopf('Rückfrage stellen', () => rueckfrage(kid, laden), 'sec')),
      h('details', {}, h('summary', {}, 'Woher kommt welche Information?'), h('ul', { class: 'small' }, Object.entries(a.massgebliche_quellen).map(([k, v]) => h('li', {}, h('b', {}, k + ': '), v)))));
  };
  const antwort = (rid, neu) => {
    const t = h('textarea', { rows: 3, maxlength: 2000, 'aria-label': 'Antwort' }), mm = h('div'); dialog('Rückfrage beantworten', h('div', {}, mm, t, h('p', {}, knopf('Speichern', async () => { try { await api(K(kid) + '/umsetzung/rueckfragen/' + rid + '/antwort', { method: 'POST', body: { antwort: t.value } }); document.querySelector('.dlgoverlay')?.remove(); neu(); } catch (x) { fehler(mm, x); } }, 'btn'))));
  };
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Auftragsakte'), h('p', { class: 'small muted' }, 'Zeigt, was vorhanden ist und woher es stammt. Nichts wird doppelt gespeichert; Lücken stehen als Hinweis da.'), m, box);
}

function rueckfrage(kid, neu) {
  const f = h('textarea', { rows: 3, maxlength: 2000, 'aria-label': 'Frage' }), an = h('select', { 'aria-label': 'Empfänger' }, [['closer', 'Closer'], ['setter', 'Setter'], ['admin', 'Team intern']].map(([w, t]) => h('option', { value: w }, t))), mm = h('div');
  dialog('Rückfrage zur Übergabe', h('div', {}, mm, feld('Frage', f), feld('An', an), h('p', {}, knopf('Senden', async () => { try { await api(K(kid) + '/umsetzung/rueckfragen', { method: 'POST', body: { frage: f.value, an_typ: an.value } }); document.querySelector('.dlgoverlay')?.remove(); neu(); } catch (x) { fehler(mm, x); } }, 'btn'))));
}

export async function umfangKarte(kid) {
  const m = h('div'), box = h('div'), aend = h('div');
  const laden = async () => {
    await aenderungsliste(kid, aend, m, laden);
    const z = await api(K(kid) + '/umfang'), liste = z.buchungen.map(x => ({ ...(x.umfang || {}), ...x.buchung, umfang: x.umfang ? x.umfang.umfang : null, umfang_da: !!x.umfang, produkt_name: x.buchung.produkt, offene_aufgaben: x.offene_aufgaben }));
    box.replaceChildren(liste.length ? h('ul', { class: 'prio' }, liste.map(b => zeile((b.produkt_name || b.produkt_code) + ' · ' + b.status,
      b.umfang_da ? ((b.bestaetigt_am ? 'Umfang bestätigt (Version ' + b.version + ')' : 'Entwurf, noch nicht bestätigt') + (b.pruefbeduerftig ? ' · prüfbedürftig' : '') + (b.pruefhinweis ? ' · ' + b.pruefhinweis : '')) : 'Kein Umfang erfasst (Bestand: bitte prüfen)',
      knopf('Umfang', () => editor(kid, b, laden), 'sec'), b.bestaetigt_am ? knopf('Änderung', () => aenderung(kid, b, laden), 'sec') : '', knopf('Aufgaben erzeugen', async () => { try { const r = await api(K(kid) + '/buchungen/' + b.id + '/aufgaben-erzeugen', { method: 'POST' }); melde(m, (r.erzeugt ?? 0) + ' neue Aufgabe(n), als Vorlagenentwurf gekennzeichnet.', 'ok'); } catch (x) { fehler(m, x); } }, 'sec'),
      knopf('Beenden …', () => beenden(kid, b, laden), 'sec')))) : h('p', { class: 'muted' }, 'Keine Leistungen gebucht.'));
  };
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Leistungsumfang und Änderungen'),
    h('p', { class: 'small muted' }, 'Der bestätigte Umfang ist die Grundlage. Spätere Änderungen laufen nur über eine bestätigte Änderung; Preise ändert dieser Bereich nie. Aufgaben aus Vorlagen sind ungeprüfte Entwürfe, bis die Vorlage bestätigt ist.'), m, box, aend);
}

const STATUS = { entwurf: 'Entwurf', zur_bestaetigung: 'Beim Kunden', bestaetigt: 'Bestätigt', angewendet: 'Angewendet', verworfen: 'Verworfen' };

// B04: alle Änderungen mit Status, Kundenentscheidung, Umsetzungsfortschritt und der je Zustand passenden Aktion. Ein Entwurf bleibt hier erhalten, auch wenn ein Dialog geschlossen wird.
async function aenderungsliste(kid, box, m, neu) {
  let l = [];
  try { l = await api(K(kid) + '/aenderungen'); } catch (x) { box.replaceChildren(h('p', { class: 'msg err' }, 'Änderungen konnten nicht geladen werden.')); return; }
  const tun = (pfad, body, text) => async () => { try { await api(K(kid) + '/aenderungen/' + pfad, { method: 'POST', ...(body ? { body } : {}) }); melde(m, text, 'ok'); await neu(); } catch (x) { fehler(m, x); } };
  const aktionen = (a) => {
    const fertig = a.status === 'angewendet' || a.status === 'verworfen', v = knopf('Verwerfen', tun(a.id + '/verwerfen', null, 'Verworfen.'), 'sec');
    if (fertig) return [];
    if (a.status === 'entwurf') return [knopf('Zur Kundenbestätigung senden', tun(a.id + '/zur-bestaetigung', null, 'Dem Kunden als Freigabe gesendet.'), 'sec'), knopf('Schriftlich bestätigt …', () => nachweisDialog(kid, a, neu), 'sec'), v];
    if (a.status === 'zur_bestaetigung') return a.freigabe_status === 'freigegeben' ? [knopf('Anwenden', tun(a.id + '/anwenden', null, 'Angewendet.'), 'btn'), v] : [v];
    return [knopf('Anwenden', tun(a.id + '/anwenden', null, 'Angewendet.'), 'btn'), v];
  };
  const info = (a) => [STATUS[a.status] || a.status, a.produkt, a.freigabe_status ? 'Kunde: ' + a.freigabe_status + (a.freigabe_von ? ' (' + a.freigabe_von + ')' : '') : '', a.wirksam_ab ? 'wirksam ab ' + datum(a.wirksam_ab) : '',
    a.umsetzung ? 'Folgeschritte: ' + a.umsetzung.erledigt + ' von ' + (a.umsetzung.erledigt + a.umsetzung.offen) + ' erledigt' : '', 'Nächste Aktion: ' + a.naechste_aktion].filter(Boolean).join(' · ');
  box.replaceChildren(h('h3', {}, 'Änderungen'), l.length ? h('ul', { class: 'prio' }, l.map(a => zeile((a.art === 'zusatz' ? 'Zusatz: ' : a.art === 'beendigung' ? 'Beendigung: ' : 'Änderung: ') + a.beschreibung.slice(0, 120), info(a), ...aktionen(a)))) : h('p', { class: 'muted' }, 'Noch keine Änderungen.'));
}

function nachweisDialog(kid, a, neu) {
  const n = h('input', { maxlength: 1000, 'aria-label': 'Nachweis', placeholder: 'Nachweis, z. B. Mail vom …' }), mm = h('div');
  dialog('Schriftlich bestätigt', h('div', {}, mm, h('p', { class: 'small muted' }, 'Die Bestätigung des Kunden liegt außerhalb des Portals vor. Der Nachweis wird festgehalten.'), feld('Nachweis', n),
    h('p', {}, knopf('Bestätigen und anwenden', async () => { try { await api(K(kid) + '/aenderungen/' + a.id + '/bestaetigen', { method: 'POST', body: { nachweis: n.value } }); await api(K(kid) + '/aenderungen/' + a.id + '/anwenden', { method: 'POST' }); document.querySelector('.dlgoverlay')?.remove(); await neu(); } catch (x) { fehler(mm, x); } }, 'btn'))), true);
}

function editor(kid, b, neu) {
  const wert = (k) => (b[k] || ''), gesperrt = !!b.bestaetigt_am, mm = h('div');
  const F = { umfang: h('textarea', { rows: 4, maxlength: 4000, disabled: gesperrt, 'aria-label': 'Umfang' }, wert('umfang')), grenzen: h('textarea', { rows: 3, maxlength: 2000, disabled: gesperrt, 'aria-label': 'Grenzen' }, wert('grenzen')),
    zuarbeit: h('textarea', { rows: 3, maxlength: 2000, disabled: gesperrt, 'aria-label': 'Zuarbeit des Kunden' }, wert('zuarbeit')), zusagen: h('textarea', { rows: 3, maxlength: 2000, disabled: gesperrt, 'aria-label': 'Zusagen' }, wert('zusagen')) };
  const P = K(kid) + '/buchungen/' + b.id + '/umfang', zu = () => { document.querySelector('.dlgoverlay')?.remove(); neu(); };
  const speichern = () => api(P, { method: 'PUT', body: Object.fromEntries(Object.entries(F).map(([k, e]) => [k, /** @type {HTMLTextAreaElement} */ (e).value])) });
  dialog('Leistungsumfang', h('div', {}, mm, gesperrt ? h('div', { class: 'msg info' }, 'Bestätigt (Version ' + b.version + '). Änderungen nur über „Änderung“.') : '',
    feld('Umfang (was wird geliefert)', F.umfang), feld('Grenzen (was nicht enthalten ist)', F.grenzen), feld('Zuarbeit des Kunden', F.zuarbeit), feld('Zusagen', F.zusagen),
    gesperrt ? '' : h('p', { class: 'row' },
      knopf('Aus Angebot/Katalog vorschlagen', async () => { try { await api(P + '/uebernehmen', { method: 'POST' }); zu(); } catch (x) { fehler(mm, x); } }, 'sec'),
      knopf('Speichern', async () => { try { await speichern(); melde(mm, 'Gespeichert.', 'ok'); } catch (x) { fehler(mm, x); } }, 'sec'),
      knopf('Speichern und bestätigen', async () => { try { await speichern(); await api(P + '/bestaetigen', { method: 'POST' }); zu(); } catch (x) { fehler(mm, x); } }, 'btn'))), true);
}

function aenderung(kid, b, neu) {
  const art = h('select', { 'aria-label': 'Art' }, [['zusatz', 'Zusatzleistung'], ['aenderung', 'Änderung des Umfangs']].map(([w, t]) => h('option', { value: w }, t)));
  const text = h('textarea', { rows: 3, maxlength: 4000, 'aria-label': 'Beschreibung' }), umfang = h('textarea', { rows: 3, maxlength: 4000, 'aria-label': 'Neuer Umfang' }), mm = h('div'), erg = h('div');
  const einmal = h('input', { type: 'number', min: 0, 'aria-label': 'Einmalpreis in Cent' }), monat = h('input', { type: 'number', min: 0, 'aria-label': 'Monatspreis in Cent' }), nachweis = h('input', { maxlength: 1000, placeholder: 'Nachweis, z. B. Mail vom …', 'aria-label': 'Nachweis' });
  const zu = () => { document.querySelector('.dlgoverlay')?.remove(); neu(); };
  let aid = null;
  const anlegen = async () => {
    if (aid) return;     // B04: nie zweimal anlegen; der Entwurf steht außerdem in der Liste unter „Änderungen“
    const r = await api(K(kid) + '/buchungen/' + b.id + '/aenderungen', { method: 'POST', body: { art: art.value, beschreibung: text.value, neue_werte: { umfang: umfang.value }, preis_einmalig_cent: einmal.value === '' ? null : +einmal.value, preis_monatlich_cent: monat.value === '' ? null : +monat.value } });
    aid = r.aenderung.id; neu(); const w = r.auswirkung || {};
    erg.replaceChildren(h('div', { class: 'msg info' }, 'Auswirkung (noch nichts angewendet): ' + Object.entries(w).filter(([, v]) => typeof v === 'string').map(([k, v]) => k + ': ' + v).join(' · ')));
  };
  dialog('Änderung erfassen', h('div', {}, mm, feld('Art', art), feld('Beschreibung', text), feld('Neuer Wortlaut des Umfangs', umfang),
    h('div', { class: 'form2' }, feld('Einmalpreis (Cent, nur Vermerk)', einmal), feld('Monatspreis (Cent, nur Vermerk)', monat)), erg,
    h('p', { class: 'small muted' }, 'Die Preise werden hier nur festgehalten und nicht in die Buchung übernommen. Preisänderungen laufen über das Angebot.'),
    h('p', { class: 'row' }, knopf('Erfassen und Auswirkung zeigen', async () => { try { await anlegen(); } catch (x) { fehler(mm, x); } }, 'sec'),
      knopf('Zur Kundenbestätigung senden', async () => { try { if (!aid) await anlegen(); await api(K(kid) + '/aenderungen/' + aid + '/zur-bestaetigung', { method: 'POST' }); melde(mm, 'Dem Kunden als Freigabe gesendet. Anwenden, sobald freigegeben (unter „Änderungen“).', 'ok'); neu(); } catch (x) { fehler(mm, x); } }, 'sec')),
    feld('Oder: schriftlich außerhalb bestätigt', nachweis),
    h('p', { class: 'row' }, knopf('Bestätigen und anwenden', async () => { try { if (!aid) await anlegen(); await api(K(kid) + '/aenderungen/' + aid + '/bestaetigen', { method: 'POST', body: { nachweis: nachweis.value } }); await api(K(kid) + '/aenderungen/' + aid + '/anwenden', { method: 'POST' }); zu(); } catch (x) { fehler(mm, x); } }, 'btn'))), true);
}

function beenden(kid, b, neu) {
  const grund = h('input', { maxlength: 500, 'aria-label': 'Grund', placeholder: 'Grund der Beendigung' }), ende = h('input', { type: 'date', 'aria-label': 'Enddatum (leer = sofort)' }), mm = h('div'), vor = h('div');
  const P = K(kid) + '/buchungen/' + b.id + '/beenden', zu = () => { document.querySelector('.dlgoverlay')?.remove(); neu(); };
  dialog('Leistung beenden', h('div', {}, mm, h('p', { class: 'small muted' }, 'Beendet nur diese Leistung. Andere Leistungen laufen weiter. Es wird nichts gelöscht; offene Aufgaben dieser Leistung werden mit Vermerk geschlossen.'), feld('Grund', grund), feld('Enddatum (leer = sofort; in der Zukunft läuft die Leistung bis dahin weiter)', ende), vor,
    h('p', { class: 'row' }, knopf('Vorschau', async () => { try { const r = await api(P, { method: 'POST', body: { grund: grund.value, ende: ende.value || null } }); const v = r.vorschau; vor.replaceChildren(h('div', { class: 'msg info' }, v.leistung + ': ' + v.offene_aufgaben_werden_abgeschlossen + ' offene Aufgabe(n) werden geschlossen. Andere Leistungen bleiben: ' + v.andere_leistungen_bleiben + '. ' + v.monatliche_abrechnung + ' ' + v.daten)); } catch (x) { fehler(mm, x); } }, 'sec'),
      knopf('Jetzt beenden', async () => { try { await api(P, { method: 'POST', body: { grund: grund.value, ende: ende.value || null, bestaetigt: true } }); zu(); } catch (x) { fehler(mm, x); } }, 'btn'))));
}

export async function qualitaetKarte(kid) {
  const m = h('div'), box = h('div');
  const opt = await api(K(kid) + '/qualitaet/optionen').catch(() => ({ leistungen: [], freigaben: [] }));
  const frText = (f) => f.titel + ' · v' + f.version + ' · ' + ({ freigegeben: f.gueltig ? 'freigegeben, gilt' : 'freigegeben, überholt', wartet: 'wartet', abgelehnt: 'abgelehnt', zurueckgezogen: 'zurückgezogen' }[f.status] || f.status) + ' · ' + datum(f.angefragt_am);
  const laden = async () => {
    const z = await api(K(kid) + '/qualitaet');
    box.replaceChildren(z.length ? h('ul', { class: 'prio' }, z.map(q => h('li', {}, h('span', { class: 'pill ' + (q.status === 'bestanden' && q.gueltigkeit?.verwendbar ? 'ok' : q.status === 'offen' ? '' : 'warn') }, q.status === 'bestanden' ? (q.gueltigkeit?.verwendbar ? 'Bestanden' : 'Überholt') : q.status === 'ausnahme' ? 'Ausnahme' : 'Offen'),
      h('div', { class: 'pt' }, h('b', {}, q.titel + ' (' + q.art + ')'), h('span', { class: 'small muted' }, q.status === 'ausnahme' ? 'Ausnahme: ' + q.ausnahme_grund : q.status === 'offen' ? 'Offen: ' + (q.offene_punkte.join('; ') || 'alles erfüllt') : 'abgeschlossen ' + datum(q.abgeschlossen_am) + ' · ' + (q.gueltigkeit?.grund || '')),
        h('span', { class: 'small muted' }, 'Leistung: ' + (opt.leistungen.find(l => l.id === q.buchung_id)?.name || 'keine') + ' · Freigabe: ' + (opt.freigaben.find(f => f.id === q.freigabe_id) ? frText(opt.freigaben.find(f => f.id === q.freigabe_id)) : 'keine'))),
      q.status === 'offen' ? knopf('Prüfen', () => pruefen(kid, q, laden, opt, frText), 'sec') : ''))) : h('p', { class: 'muted' }, 'Noch keine Qualitätsprüfung.'));
  };
  const art = h('select', { 'aria-label': 'Art' }, [['website', 'Website'], ['anzeigen', 'Anzeigen'], ['druck', 'Druck'], ['betreuung', 'Betreuung'], ['sonstiges', 'Sonstiges']].map(([w, t]) => h('option', { value: w }, t))), titel = h('input', { maxlength: 200, value: 'Prüfung vor Veröffentlichung', 'aria-label': 'Titel' });
  const leist = h('select', { 'aria-label': 'Leistung' }, [h('option', { value: '' }, 'Keine Leistung')].concat(opt.leistungen.map(l => h('option', { value: l.id }, l.name + ' (' + l.status + ')'))));
  const frei = h('select', { 'aria-label': 'Kundenfreigabe' }, [h('option', { value: '' }, 'Keine Freigabe')].concat(opt.freigaben.map(f => h('option', { value: f.id }, frText(f)))));
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Qualitätsprüfung'), h('p', { class: 'small muted' }, 'Automatische Punkte sind Hinweise aus vorhandenen Daten, keine rechtliche oder fachliche Zertifizierung. Menschliche Punkte bestätigt ein Mitarbeiter. Eine bestandene Prüfung gilt nur, solange die Freigabe für den heutigen Stand gilt.'), m, box,
    h('div', { class: 'form2' }, feld('Art', art), feld('Titel', titel), feld('Leistung', leist), feld('Kundenfreigabe', frei)), h('p', {}, knopf('Prüfung anlegen', async () => { try { await api(K(kid) + '/qualitaet', { method: 'POST', body: { art: art.value, titel: titel.value, buchung_id: leist.value || null, freigabe_id: frei.value || null } }); await laden(); } catch (x) { fehler(m, x); } }, 'btn')));
}

function pruefen(kid, q, neu, opt, frText) {
  const mm = h('div'), P = K(kid) + '/qualitaet/' + q.id, zu = () => { document.querySelector('.dlgoverlay')?.remove(); neu(); };
  const grund = h('input', { maxlength: 1000, placeholder: 'Begründung für eine Ausnahme (mind. 10 Zeichen)', 'aria-label': 'Begründung' });
  const lsel = h('select', { 'aria-label': 'Leistung' }, [h('option', { value: '' }, 'Keine Leistung')].concat(opt.leistungen.map(l => h('option', { value: l.id, selected: l.id === q.buchung_id }, l.name)))), fsel = h('select', { 'aria-label': 'Kundenfreigabe' }, [h('option', { value: '' }, 'Keine Freigabe')].concat(opt.freigaben.map(f => h('option', { value: f.id, selected: f.id === q.freigabe_id }, frText(f)))));
  dialog('Qualitätsprüfung', h('div', {}, mm, h('div', { class: 'form2' }, feld('Leistung', lsel), feld('Kundenfreigabe', fsel)), h('p', {}, knopf('Verknüpfung speichern', async () => { try { await api(P + '/verknuepfung', { method: 'PUT', body: { buchung_id: lsel.value || null, freigabe_id: fsel.value || null } }); zu(); } catch (x) { fehler(mm, x); } }, 'sec')), h('ul', { class: 'prio' }, q.punkte.map(p => h('li', {}, h('div', { class: 'pt' }, h('b', {}, p.text), h('span', { class: 'small muted' }, (p.art === 'auto' ? 'automatisch: ' : 'manuell: ') + p.status + (p.notiz ? ' · ' + p.notiz : ''))),
    p.art === 'mensch' ? h('select', { 'aria-label': p.text, onchange: async (e) => { try { await api(P + '/punkt', { method: 'PUT', body: { schluessel: p.schluessel, status: e.target.value, notiz: e.target.value === 'entfaellt' ? 'entfällt laut Auftrag' : null } }); } catch (x) { fehler(mm, x); } } },
      [['offen', 'offen'], ['ok', 'geprüft'], ['nicht_ok', 'nicht in Ordnung'], ['entfaellt', 'entfällt']].map(([w, t]) => h('option', { value: w, selected: p.status === w }, t))) : ''))),
    h('p', { class: 'row' }, knopf('Prüfung abschließen', async () => { try { await api(P + '/abschliessen', { method: 'POST' }); zu(); } catch (x) { fehler(mm, x); } }, 'btn')),
    h('details', {}, h('summary', {}, 'Ausnahme (nur voller Admin-Zugriff)'), grund, h('p', {}, knopf('Mit Ausnahme fortfahren', async () => { try { await api(P + '/ausnahme', { method: 'POST', body: { grund: grund.value } }); zu(); } catch (x) { fehler(mm, x); } }, 'sec')))), true);
}

export async function zugaengeKarte(kid) {
  const m = h('div'), box = h('div');
  const laden = async () => {
    const z = await api(K(kid) + '/zugaenge');
    box.replaceChildren(z.zugaenge.length ? h('ul', { class: 'prio' }, z.zugaenge.map(x => zeile(x.bezeichnung + ' (' + x.art + ')', 'Eigentümer: ' + x.eigentuemer + ' · Berechtigung: ' + x.berechtigung + ' · Kosten: ' + x.kostentraeger + ' · Vertragsende: ' + x.uebergabeschritt + (x.uebergabe_status === 'erledigt' ? ' · erledigt (' + (x.erledigt_art === 'technisch_bestaetigt' ? 'Entzug/Übertragung bestätigt' : 'dokumentiert') + ')' : '') + (x.wieder_geoeffnet_am ? ' · wieder geöffnet wegen Änderung (' + datum(x.wieder_geoeffnet_am) + ')' : '') + (x.luecken.length ? ' · offen: ' + x.luecken.join(', ') : ''),
      x.bei_vertragsende !== 'unklar' && x.uebergabe_status === 'offen' ? knopf('Übergabe erledigt', async () => { try { await api(K(kid) + '/zugaenge/' + x.id + '/erledigt', { method: 'POST' }); await laden(); } catch (e) { fehler(m, e); } }, 'sec') : ''))) : h('p', { class: 'muted' }, 'Noch keine Zugänge erfasst.'));
  };
  const art = h('select', { 'aria-label': 'Art' }, [['domain', 'Domain'], ['hosting', 'Hosting'], ['werbekonto', 'Werbekonto'], ['unternehmensprofil', 'Unternehmensprofil'], ['social_konto', 'Social-Konto'], ['sonstiges', 'Sonstiges']].map(([w, t]) => h('option', { value: w }, t)));
  const bez = h('input', { maxlength: 200, 'aria-label': 'Bezeichnung', placeholder: 'z. B. beispiel.de' }), verweis = h('input', { maxlength: 300, 'aria-label': 'Verweis auf sichere Ablage', placeholder: 'Verweis auf sichere Ablage (kein Passwort!)' });
  await laden();
  return h('div', { class: 'card' }, h('h2', {}, 'Zugänge und Eigentum'), h('p', { class: 'small muted' }, 'Hier stehen nur Angaben zu Zugängen, niemals Passwörter oder Schlüssel. Unklare Punkte bleiben „unbekannt“, bis sie geklärt sind.'), m, box,
    h('div', { class: 'form2' }, feld('Art', art), feld('Bezeichnung', bez), feld('Verweis auf sichere Ablage', verweis)),
    h('p', { class: 'row' }, knopf('Zugang erfassen', async () => { try { await api(K(kid) + '/zugaenge', { method: 'POST', body: { art: art.value, bezeichnung: bez.value, ablage_verweis: verweis.value || null } }); bez.value = ''; verweis.value = ''; await laden(); } catch (x) { fehler(m, x); } }, 'btn'),
      knopf('Aus Websites übernehmen', async () => { try { const r = await api(K(kid) + '/zugaenge/aus-websites', { method: 'POST' }); melde(m, r.neu + ' Domain(s) übernommen.', 'ok'); await laden(); } catch (x) { fehler(m, x); } }, 'sec')));
}

export async function vertragsendeKarte(kid) {
  const v = await api(K(kid) + '/vertragsende-pruefung');
  return h('div', { class: 'card' }, h('h2', {}, 'Vertragsende prüfen'), h('p', { class: 'small muted' }, v.bleibt_erhalten),
    v.schritte.length ? h('ul', {}, v.schritte.map(s => h('li', {}, s))) : h('p', { class: 'muted' }, 'Nichts Offenes.'), h('p', { class: 'small muted' }, v.hinweis));
}
