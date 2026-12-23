import { h, api, melde, datum, zeit, toast } from '../common.js';
import { V, zeige, fotoReihe, abschnitte } from './kern.js';

/** @param {string} t @param {Element[]|string[]} inhalt */
const hilfe = (t, ...inhalt) => h('details', { class: 'hilfe' }, h('summary', {}, t), h('div', { class: 'small', style: 'margin-top:6px' }, ...inhalt));
const feld = (label, el, tipp) => h('div', {}, h('label', {}, label), el, tipp ? h('div', { class: 'small muted' }, tipp) : '');
const schalter = (an, text) => { const c = h('input', { type: 'checkbox', checked: an, style: 'width:auto' }); return { c, el: h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-weight:600' }, c, text) }; };
const ZEIT = (x) => (x ? zeit(x) : '');

/** Kleine Statuszeile je Dienst: letzte Nutzung und Fehler der letzten 30 Tage. */
function statusZeile(s, art, wort) {
  const e = (s || {})[art];
  if (!e || (!e.ok && !e.fehler)) return h('p', { class: 'small muted' }, 'Noch nichts über die Website gelaufen.');
  const letzte = e.letzte;
  return h('p', { class: 'small' }, h('span', { class: 'pill ' + (e.fehler ? 'warn' : 'ok') }, e.fehler ? e.fehler + ' Fehler' : 'läuft'), ' ',
    (e.ok || 0) + ' ' + wort + ' in 30 Tagen. ' + (letzte && !letzte.ok && letzte.hinweis ? 'Zuletzt: ' + letzte.hinweis : ''));
}

V.dienste = async () => {
  const d = await api('/api/kunde/website-dienste');
  const neu = () => zeige();
  return abschnitte(h('div', { class: 'stack' },
    h('div', { class: 'top' }, h('h1', {}, 'Website-Dienste')),
    h('div', { class: 'card' }, h('p', {}, 'Hier tragen Sie ein, was Ihre Website braucht: wohin Anfragen gehen, welcher Kalender gilt, Ihr PayPal und Ihre Google-Bewertungen. Wir bauen es in Ihre Website ein und die Dienste laufen über unseren Server.'),
      h('p', { class: 'small muted' }, 'Ihre Zugangsdaten werden verschlüsselt gespeichert. Sie sind danach nirgends mehr lesbar, auch nicht für uns. Sie können sie jederzeit ersetzen oder löschen. Ihre Website selbst bekommt nie ein Passwort.'),
      d.domains.length ? h('p', { class: 'small' }, 'Aktiv für: ', d.domains.join(', ')) : h('p', { class: 'msg info' }, 'Für Sie ist noch keine Website-Adresse hinterlegt. Wir tragen sie ein, sobald Ihre Seite online geht.')),
    startKarte(d.start), await domainKarte(), mailKarte(d, neu), fotoKarte(d), await zustellKarte(), kalenderKarte(d, neu), await teamKarte(d, neu), await buchungenKarte(d, neu), uebersichtKarte(d), await gutscheineKarte(neu), await sperrtageKarte(d), paypalKarte(d, neu), bewertungKarte(d, neu), analyticsKarte(d), await statistikKarte(d)), SCHNELL, /^So startet Ihre Website/);
};

const SCHNELL = [['🎟️', 'Gutscheine', 'Gutschein-Anfragen'], ['📅', 'Buchungen', 'Buchungen über die Website'], ['🏖️', 'Urlaub & Sperrtage', 'Urlaub und Sperrtage'], ['✂️', 'Leistungen & Team', 'Leistungen und Mitarbeiter'], ['✉️', 'Kontaktformular', 'Kontaktformular: Anfragen per E-Mail'], ['💳', 'PayPal', 'PayPal']];

// ---------------------------------------------------------------- Domain-Stand
/** Wo steht meine Website? Wartet sie noch auf die Domain-Umstellung, steht hier in einfachen Worten, was zu tun ist. */
async function domainKarte() {
  let z; try { z = (await api('/api/kunde/website-dienste/domains')).domains; } catch { return ''; }
  if (!z.length) return '';
  const farbe = { live: 'ok', zertifikat: 'warn', wartet_dns: 'warn', neu: 'warn', gestoert: 'bad' };
  return h('div', { class: 'card', id: 'domain-stand' }, h('h2', {}, 'Meine Website-Adresse'),
    ...z.map(x => h('div', { style: 'margin:10px 0' },
      h('p', {}, h('span', { class: 'pill ' + (farbe[x.stand] || 'warn') }, x.titel), ' ', h('b', {}, x.domain)),
      h('p', { class: 'small' }, x.text),
      x.stand === 'wartet_dns' && x.schritte.length ? h('div', {}, h('p', { class: 'small' }, h('b', {}, 'Das ist zu tun' + (x.dns_anbieter ? ' (Verwaltung der Domain bei ' + x.dns_anbieter + ')' : '') + ':')), h('ol', { class: 'small' }, ...x.schritte.map(t => h('li', {}, t))),
        h('p', { class: 'small muted' }, 'Das ändert nur, wohin die Adresse zeigt. Ihre E-Mails und andere Einträge bleiben unverändert. Bei Fragen helfen wir gern.')) : '',
      x.stand === 'live' && x.seit ? h('p', { class: 'small muted' }, 'Online seit ' + datum(x.seit)) : '')));
}

// ---------------------------------------------------------------- E-Mail
function mailKarte(d, neu) {
  const m = h('div'), mm = h('div');
  const an = schalter(d.mail.aktiv, 'Kontaktformular einschalten');
  const emp = h('input', { value: d.mail.empfaenger, placeholder: 'info@ihrefirma.de, zweite@…', maxlength: 400 });
  const betreff = h('input', { value: d.mail.betreff, placeholder: 'Neue Anfrage über die Website', maxlength: 120 });
  const name = h('input', { value: d.mail.name, placeholder: 'Absendername, z. B. Ihre Firma', maxlength: 80 });
  const sig = h('textarea', { rows: 6, maxlength: 600, placeholder: 'Leer = „Mit freundlichen Grüßen“ und der Firmenname', 'aria-label': 'Signatur' }, d.mail.signatur || '');
  const fb = h('input', { value: d.mail.facebook, placeholder: 'https://facebook.com/ihrefirma', maxlength: 300, 'aria-label': 'Facebook-Link' });
  const ig = h('input', { value: d.mail.instagram, placeholder: 'https://instagram.com/ihrefirma', maxlength: 300, 'aria-label': 'Instagram-Link' });
  const hin = h('textarea', { rows: 3, maxlength: 600, placeholder: 'z. B. „Diese E-Mail enthält vertrauliche Informationen …“', 'aria-label': 'Hinweistext unter der Signatur' }, d.mail.hinweis || '');
  const speichern = async () => {
    try { await api('/api/kunde/website-dienste/mail', { method: 'PUT', body: { aktiv: an.c.checked, empfaenger: emp.value, betreff: betreff.value, name: name.value, signatur: sig.value, bewertung: false, facebook: fb.value, instagram: ig.value, hinweis: hin.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); }
  };
  const vorschauBox = h('div');
  const vorschau = async (art) => {
    melde(m, '');
    try {
      const r = await api('/api/kunde/website-dienste/mail/vorschau', { method: 'POST', body: { art, signatur: sig.value, bewertung: false, facebook: fb.value, instagram: ig.value, hinweis: hin.value } });
      const rahmen = h('iframe', { title: 'Vorschau der E-Mail', sandbox: '', srcdoc: r.html, style: 'width:100%;height:560px;border:1px solid var(--line,#ddd);border-radius:8px;background:#fff' });
      vorschauBox.replaceChildren(h('p', { class: 'small' }, h('b', {}, 'Betreff: '), r.betreff), rahmen,
        r.logo ? '' : h('p', { class: 'small muted' }, 'Es ist noch kein Logo hinterlegt, deshalb steht der Firmenname im Kopf. Das Logo hinterlegt das Team von Markentrix.'));
    } catch (x) { melde(m, x.message); }
  };
  const test = async (e) => {
    const b = e.target; b.disabled = true; melde(m, '');
    try { const r = await api('/api/kunde/website-dienste/mail/test', { method: 'POST', body: { an: emp.value.split(/[,;\s]+/)[0] } }); melde(m, 'Testmail gesendet' + (r.ueber === 'eigen' ? ' (über Ihr Postfach).' : ' (über Markentrix).') + ' Schau in Ihrem Posteingang und im Spam-Ordner nach.', 'ok'); } catch (x) { melde(m, x.message); }
    b.disabled = false;
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Kontaktformular: Anfragen per E-Mail'),
    h('p', { class: 'small muted' }, 'Wer das Formular auf Ihrer Website ausfüllt, landet hier im Portal unter „Anfragen“ und bekommt zusätzlich per E-Mail bei Ihnen an. Wenn Sie antworten, geht die Antwort direkt an die Person.'),
    h('p', { class: 'small' }, d.mail.antwort_an ? ['Antworten Ihrer Kunden auf Bestätigungen, Termin-, Bestell- und Rechnungsmails gehen an: ', h('b', {}, d.mail.antwort_an), '. ', d.mail.smtp && d.mail.smtp.gesetzt ? 'Die Mails werden über Ihr eigenes Postfach verschickt.' : 'Als Absender erscheint noch Markentrix. Mit einem eigenen Postfach (weiter unten) kommen die Mails direkt von Ihrer Adresse.'] : h('span', { class: 'msg warn' }, 'Es ist noch keine Adresse hinterlegt, an die Kunden-Antworten gehen. Bitte unten bei „Wohin sollen die Anfragen?“ Ihre E-Mail-Adresse eintragen.')),
    m, an.el, h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Wohin sollen die Anfragen? *', emp, 'Bis zu 5 Adressen, mit Komma getrennt.'), feld('Betreff der E-Mail', betreff), feld('Absendername', name)),
    h('div', { style: 'margin-top:8px' }, feld('Signatur unter Mails an Ihre Kunden', sig, 'Erscheint am Ende von Bestätigungen und Terminmails. Das Logo im Kopf der Mail kommt aus Ihren Firmendaten (Logo bitte beim Team von Markentrix hinterlegen lassen).'),
      h('button', { class: 'btn sec', type: 'button', onclick: () => { sig.value = d.mail.signatur_vorschlag || ''; } }, 'Vorschlag aus meinen Firmendaten einfügen'),
      h('p', { class: 'small muted' }, 'Aufbau: erste Zeile „Mit freundlichen Grüßen“, dann Firmenname (fett), darunter Adresse, Telefon, E-Mail, Web. Das Logo steht links neben dem Text.'),
      h('p', { class: 'small muted' }, 'Die Bitte um eine Google-Bewertung steht nicht in der Terminbestätigung. Sie geht separat nach dem Termin raus (siehe „Bewertungen anfragen“ weiter unten).'),
      h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Facebook (optional)', fb), feld('Instagram (optional)', ig)), feld('Hinweistext ganz unten (optional)', hin)),
    h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichern }, 'Speichern'), h('button', { class: 'btn sec', onclick: test }, 'Testmail senden')),
    h('div', { class: 'row', style: 'margin-top:8px;gap:8px;flex-wrap:wrap' }, h('button', { class: 'btn sec', type: 'button', onclick: () => vorschau('bestaetigung') }, 'Vorschau: Terminbestätigung'), h('button', { class: 'btn sec', type: 'button', onclick: () => vorschau('eingang') }, 'Vorschau: Eingangsbestätigung')),
    h('p', { class: 'small muted' }, 'Die Vorschau zeigt auch, was Sie gerade eingetippt, aber noch nicht gespeichert haben. Es wird nichts verschickt.'), vorschauBox,
    statusZeile(d.status, 'kontakt', 'Anfragen'),
    smtpBereich(d, mm, neu), mm);
}

// ---------------------------------------------------------------- Start-Checkliste
function startKarte(s) {
  if (!s || s.fertig) return '';
  return h('div', { class: 'card' }, h('h2', {}, 'So startet Ihre Website richtig (' + s.erledigt + ' von ' + s.gesamt + ')'),
    h('p', { class: 'small muted' }, 'Diese Punkte prüfen wir laufend. Sobald alles erledigt ist, verschwindet diese Karte.'),
    h('p', {}, h('a', { class: 'btn', href: '#einrichten' }, 'Schritt für Schritt einrichten')),
    s.punkte.map(p => h('div', { style: 'margin:6px 0' }, h('span', { class: 'pill ' + (p.erledigt ? 'ok' : 'warn') }, p.erledigt ? 'erledigt' : 'offen'), ' ', h('b', {}, p.titel), p.erledigt ? '' : h('div', { class: 'small muted' }, p.hinweis))));
}

// ---------------------------------------------------------------- Fotos
function fotoKarte(d) {
  const f = d.fotos || { aktiv: false, tage: 90 };
  const m = h('div'), an = schalter(f.aktiv, 'Besucher dürfen Fotos zu Anfragen und Terminen hochladen');
  const tage = h('input', { type: 'number', min: 7, max: 365, value: f.tage, style: 'width:90px', 'aria-label': 'Löschfrist in Tagen' });
  const sp = async () => { try { await api('/api/kunde/website-dienste/fotos', { method: 'PUT', body: { aktiv: an.c.checked, tage: Number(tage.value) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Fotos von Besuchern'),
    h('p', { class: 'small muted' }, 'Besucher können bis zu 5 Fotos mitschicken, zum Beispiel vom Auto oder von den Haaren, damit Sie Aufwand und Preis besser einschätzen können. Sie sehen sie bei „Anfragen“, bei „Termine“ und bei den Buchungen hier und im Anhang der E-Mail. Standortdaten und Kameradaten werden aus den Bildern entfernt.'),
    h('p', { class: 'small muted' }, 'Die Fotos werden nach der Löschfrist automatisch gelöscht (Standard 90 Tage). Sie können jedes Foto vorher selbst löschen. Der Besucher sieht den Hinweis zur Löschfrist direkt beim Hochladen. Nehmen Sie das Hochladen von Fotos bitte in Ihre Datenschutzerklärung auf.'),
    m, an.el, h('div', { class: 'row', style: 'margin-top:6px;gap:8px;align-items:center' }, h('span', {}, 'Löschen nach'), tage, h('span', {}, 'Tagen (7 bis 365)'), h('button', { class: 'btn', onclick: sp }, 'Speichern')),
    h('p', { class: 'small muted' }, 'Die Frist gilt für neue Fotos. Schon gespeicherte behalten ihr Löschdatum.'));
}

function smtpBereich(d, mm, neu) {
  const s = d.mail.smtp || {};
  const absender = h('input', { type: 'email', value: s.absender || '', placeholder: 'info@ihrefirma.de', maxlength: 200 });
  const host = h('input', { value: s.host || '', placeholder: 'smtp.ihranbieter.de', maxlength: 253 });
  const port = h('input', { type: 'number', value: s.port || 587 });
  const sich = h('select', {}, [['starttls', 'STARTTLS (meist Port 587)'], ['ssl', 'SSL (meist Port 465)']].map(([v, t]) => h('option', { value: v, selected: (s.sicherung || 'starttls') === v }, t)));
  const benutzer = h('input', { value: s.benutzer || '', placeholder: 'meist Ihre komplette Adresse', maxlength: 200, autocomplete: 'off' });
  const pw = h('input', { type: 'password', placeholder: s.gesetzt ? 'leer lassen = unverändert' : 'Passwort oder App-Passwort', autocomplete: 'new-password', maxlength: 300 });
  const tipp = h('div', { class: 'msg info', style: 'display:none' });
  const vorschlag = async () => {
    if (!/.+@.+\..+/.test(absender.value)) return;
    try {
      const v = await api('/api/kunde/website-dienste/anbieter?email=' + encodeURIComponent(absender.value));
      if (v.host) { host.value = v.host; port.value = v.port; sich.value = v.sicherung; }
      if (!benutzer.value) benutzer.value = v.benutzer || absender.value;
      tipp.style.display = v.hinweis ? '' : 'none'; tipp.textContent = (v.anbieter ? v.anbieter + ': ' : '') + (v.hinweis || '');
    } catch { /* Vorschlag ist nur eine Hilfe */ }
  };
  absender.addEventListener('change', vorschlag);
  const speichern = async (e) => {
    const b = e.target; b.disabled = true; b.textContent = 'Prüfen Sie Verbindung …'; melde(mm, '');
    try { await api('/api/kunde/website-dienste/smtp', { method: 'PUT', body: { absender: absender.value, host: host.value, port: Number(port.value), sicherung: sich.value, benutzer: benutzer.value, passwort: pw.value } }); melde(mm, 'Verbindung geprüft und gespeichert. Ab jetzt versenden wir die Anfragen über Ihr Postfach.', 'ok'); setTimeout(neu, 1200); }
    catch (x) { melde(mm, x.message); b.disabled = false; b.textContent = 'Prüfen und speichern'; }
  };
  const weg = async () => { if (!confirm('Eigenes Postfach entfernen? Die Mails laufen dann wieder über Markentrix.')) return; try { await api('/api/kunde/website-dienste/smtp', { method: 'DELETE' }); neu(); } catch (x) { melde(mm, x.message); } };
  return h('details', { class: 'hilfe', open: !!s.gesetzt, style: 'margin-top:12px' }, h('summary', {}, s.gesetzt ? 'Eigenes Postfach: eingerichtet (' + s.absender + ')' : 'Optional: Mails über Ihr eigenes Postfach senden (Gmail, GMX, IONOS …)'),
    h('div', { style: 'margin-top:8px' },
      h('p', { class: 'small muted' }, 'Ohne diese Einstellung verschicken wir die Anfragen über Markentrix. Das funktioniert sofort und zuverlässig. Wenn die Mails aus Ihrem eigenen Postfach kommen sollen (und in Ihrem „Gesendet“-Ordner stehen), tragen Sie es hier ein. Wir prüfen die Verbindung, bevor wir speichern. Klappt später etwas nicht, springen wir automatisch auf Markentrix zurück.'),
      feld('Ihre E-Mail-Adresse', absender, 'Wir füllen Server und Port passend zu Ihrem Anbieter aus.'), tipp,
      h('div', { class: 'form2' }, feld('Server (SMTP)', host), feld('Port', port), feld('Verschlüsselung', sich), feld('Benutzername', benutzer), feld('Passwort', pw)),
      h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichern }, 'Prüfen und speichern'), s.gesetzt ? h('button', { class: 'btn sec', onclick: weg }, 'Entfernen') : ''),
      s.gesetzt && s.geprueft_am ? h('p', { class: 'small muted' }, 'Zuletzt geprüft: ' + datum(s.geprueft_am) + ' ' + ZEIT(s.geprueft_am)) : '',
      hilfe('Wo finde ich das Passwort? (Google, GMX, Telekom …)',
        h('p', {}, h('b', {}, 'Google Mail: '), 'Google-Konto → Sicherheit → „Bestätigung in zwei Schritten“ einschalten → „App-Passwörter“ → neues erstellen. Das 16-stellige Passwort hier eintragen, nicht Ihr normales.'),
        h('p', {}, h('b', {}, 'GMX / WEB.DE: '), 'Im Postfach unter Einstellungen → „POP3 und IMAP“ den Zugriff für externe Programme erlauben.'),
        h('p', {}, h('b', {}, 'Telekom: '), 'Im Kundencenter ein eigenes „E-Mail-Passwort“ für externe Programme anlegen.'),
        h('p', {}, h('b', {}, 'Microsoft 365 / Outlook: '), 'Microsoft sperrt das oft. Dann lass es einfach bei Markentrix, das klappt immer.'),
        h('p', {}, h('b', {}, 'IONOS, STRATO, Hetzner & Co.: '), 'Meist reichen Ihre normale Adresse und das Postfach-Passwort.'))));
}

// ---------------------------------------------------------------- Kalender
const TAGE = [[1, 'Mo'], [2, 'Di'], [3, 'Mi'], [4, 'Do'], [5, 'Fr'], [6, 'Sa'], [7, 'So']];
// Arbeitszeiten je Wochentag, auch mit Pause: „09:00-12:00, 13:00-18:00“. Leer = geschlossen.
function planEditor(plan, hinweis) {
  const felder = TAGE.map(([n, t]) => ({ n, t, i: h('input', { value: (plan || {})[String(n)] || '', placeholder: 'geschlossen / wie oben', maxlength: 60, 'aria-label': 'Arbeitszeit ' + t }) }));
  return {
    el: h('details', { class: 'hilfe', open: !!(plan && Object.keys(plan).length) }, h('summary', {}, 'Zeiten je Wochentag mit Pausen (optional)'),
      h('p', { class: 'small muted' }, hinweis || 'Zum Beispiel Montag 09:00-12:00, 13:00-18:00 und Samstag 09:00-14:00. Sobald hier etwas steht, gelten diese Zeiten statt „Von/Bis“ und Arbeitstage.'),
      h('div', { class: 'form2' }, felder.map(f => feld(f.t, f.i)))),
    werte: () => Object.fromEntries(felder.filter(f => f.i.value.trim()).map(f => [String(f.n), f.i.value.trim()])),
  };
}

function kalenderKarte(d, neu) {
  const k = d.kalender, m = h('div');
  const an = schalter(k.aktiv, 'Online-Terminbuchung einschalten');
  const url = h('input', { placeholder: k.ical_gesetzt ? 'Adresse ist gespeichert (zum Ersetzen neu einfügen)' : 'https://calendar.google.com/calendar/ical/…/basic.ics', maxlength: 1500, autocomplete: 'off' });
  const dauer = h('input', { type: 'number', min: 10, max: 240, value: k.dauer });
  const tage = h('input', { type: 'number', min: 1, max: 180, value: k.tage });
  const von = h('input', { type: 'time', value: k.von }), bis = h('input', { type: 'time', value: k.bis });
  const vorlauf = h('input', { type: 'number', min: 0, max: 240, value: k.vorlauf_std });
  const ort = h('input', { value: k.ort, placeholder: 'z. B. Praxis, Hauptstr. 1 – oder „Videocall, Link folgt“', maxlength: 300 });
  const emp = h('input', { value: k.empfaenger, placeholder: 'leer = wie beim Kontaktformular', maxlength: 400 });
  const zeiten = h('input', { value: k.zeiten, placeholder: 'leer = Raster aus Von, Bis und Dauer; sonst z. B. 08:00, 10:00, 13:30', maxlength: 300 });
  const kap = h('input', { type: 'number', min: 0, max: 200, value: k.kapazitaet });
  const halte = h('input', { type: 'number', min: 1, max: 336, value: k.halte_std });
  const frei = schalter(k.freigabe, 'Ich bestätige jede Buchung selbst (sonst ist sie sofort gültig)');
  const erin = schalter(k.erinnerung !== false, 'Besucher per E-Mail an den Termin erinnern (mit Absage-Link)');
  const erin1 = h('input', { type: 'number', min: 0, max: 168, value: k.erinnerung_std1 ?? 24 }), erin2 = h('input', { type: 'number', min: 0, max: 48, value: k.erinnerung_std2 ?? 2 });
  const wt = TAGE.map(([n, t]) => ({ n, c: h('input', { type: 'checkbox', checked: k.wochentage.includes(n), style: 'width:auto' }), t }));
  const pe = planEditor(k.plan);
  const speichern = async () => {
    melde(m, '');
    try {
      await api('/api/kunde/website-dienste/kalender', { method: 'PUT', body: { aktiv: an.c.checked, ical_url: url.value, dauer: Number(dauer.value), tage: Number(tage.value), von: von.value, bis: bis.value, wochentage: wt.filter(x => x.c.checked).map(x => x.n), plan: pe.werte(), vorlauf_std: Number(vorlauf.value), ort: ort.value, empfaenger: emp.value, zeiten: zeiten.value, kapazitaet: Number(kap.value), freigabe: frei.c.checked, halte_std: Number(halte.value), erinnerung: erin.c.checked, erinnerung_std1: Number(erin1.value), erinnerung_std2: Number(erin2.value) } });
      melde(m, 'Gespeichert.', 'ok'); if (url.value) setTimeout(neu, 1000);
    } catch (x) { melde(m, x.message); }
  };
  const test = async (e) => {
    const b = e.target; b.disabled = true; melde(m, '');
    try { const r = await api('/api/kunde/website-dienste/kalender/test', { method: 'POST', body: {} }); melde(m, (r.belegt === null ? 'Kein Kalender verbunden. ' : 'Ihr Kalender wurde gelesen (' + r.belegt + ' belegte Zeiten in den nächsten Tagen). ') + r.freie + ' freie Termine werden angeboten' + (r.beispiele.length ? ', zum Beispiel ' + r.beispiele.join(', ') : '') + '.', 'ok'); } catch (x) { melde(m, x.message); }
    b.disabled = false;
  };
  const weg = async () => { if (!confirm('Kalender-Adresse löschen? Dann werden nur noch über die Website gebuchte Termine berücksichtigt.')) return; try { await api('/api/kunde/website-dienste/kalender-adresse', { method: 'DELETE' }); neu(); } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Terminbuchung mit Ihrem Kalender'),
    h('p', { class: 'small muted' }, 'Besucher wählen auf Ihrer Website einen freien Termin. Zeiten, in denen Sie laut Kalender belegt sind, werden nicht angeboten. Beide Seiten bekommen eine E-Mail mit Kalender-Einladung, der Termin steht bei Ihnen unter „Heute“.'),
    m, an.el,
    h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Geheime Kalender-Adresse (iCal)', url, k.ical_gesetzt ? 'Gespeichert' + (k.ical_geprueft_am ? ' am ' + datum(k.ical_geprueft_am) : '') + '. Aus Sicherheitsgründen zeigen wir sie nicht mehr an.' : 'Funktioniert mit Google, Outlook, Apple, IONOS und vielen mehr. Anleitung unten.'),
      feld('Termin dauert (Minuten)', dauer), feld('Von', von), feld('Bis', bis), feld('So viele Tage im Voraus buchbar (1 bis 180)', tage), feld('Frühestens in … Stunden', vorlauf),
      feld('Ort / Hinweis in der Einladung', ort), feld('Benachrichtigung an', emp),
      feld('Feste Uhrzeiten (optional)', zeiten, 'Zum Beispiel für Fahrzeugabgabe oder feste Termine. Muss zu den Uhrzeiten auf Ihrer Website passen.'),
      feld('Höchstens so viele Buchungen pro Tag (0 = unbegrenzt)', kap), feld('Unbestätigte Reservierung hält … Stunden', halte)),
    h('div', { style: 'margin:8px 0' }, frei.el),
    h('div', { style: 'margin:8px 0' }, erin.el),
    h('div', { class: 'form2' }, feld('Erste Erinnerung … Stunden vorher (0 = aus)', erin1), feld('Zweite Erinnerung … Stunden vorher (0 = aus)', erin2)),
    h('div', { class: 'row', style: 'gap:12px;margin:8px 0;flex-wrap:wrap' }, h('span', { class: 'small' }, 'Buchbar an:'), wt.map(x => h('label', { style: 'display:flex;gap:4px;align-items:center;color:inherit' }, x.c, x.t))),
    pe.el,
    h('div', { class: 'row' }, h('button', { class: 'btn', onclick: speichern }, 'Speichern'), h('button', { class: 'btn sec', onclick: test }, 'Kalender testen'), k.ical_gesetzt ? h('button', { class: 'btn sec', onclick: weg }, 'Adresse löschen') : ''),
    k.offene_termine ? h('p', { class: 'small' }, k.offene_termine + ' kommende Termine über die Website gebucht.') : '',
    statusZeile(d.status, 'termin', 'Ereignisse'),
    hilfe('Wo finde ich die Kalender-Adresse?',
      h('p', {}, h('b', {}, 'Google Kalender (am Computer): '), 'calendar.google.com → links beim Kalender auf die drei Punkte → „Einstellungen und Freigabe“ → ganz unten „Integrieren“ → ', h('b', {}, '„Geheime Adresse im iCal-Format“'), ' kopieren und oben einfügen.'),
      h('p', {}, h('b', {}, 'Outlook: '), 'Einstellungen → Kalender → Freigegebene Kalender → Kalender veröffentlichen → „ICS“-Link kopieren.'),
      h('p', {}, h('b', {}, 'Apple iCloud: '), 'Kalender-App → Kalender teilen → „Öffentlicher Kalender“ → Link kopieren (webcal://…).'),
      h('p', {}, h('b', {}, 'Anderer Anbieter: '), 'Suche in den Kalender-Einstellungen nach „iCal“, „ICS“ oder „Abonnieren“.'),
      h('p', { class: 'muted' }, 'Tipp: Wer die Adresse kennt, kann Ihren Kalender lesen. Geben Sie sie niemandem weiter. Sie lässt sich bei Google jederzeit zurücksetzen.')));
}

// ---------------------------------------------------------------- PayPal
function paypalKarte(d, neu) {
  const p = d.paypal, m = h('div');
  const an = schalter(p.aktiv, 'PayPal auf der Website anbieten');
  const cid = h('input', { value: p.client_id, placeholder: 'AaBb…', maxlength: 140, autocomplete: 'off' });
  const waehr = h('select', {}, ['EUR', 'CHF', 'USD', 'GBP', 'PLN', 'CZK', 'DKK', 'SEK', 'NOK'].map(w => h('option', { value: w, selected: w === p.waehrung }, w)));
  const link = h('input', { value: p.me_link, placeholder: 'https://paypal.me/ihrname', maxlength: 200 });
  const speichern = async () => { try { await api('/api/kunde/website-dienste/paypal', { method: 'PUT', body: { aktiv: an.c.checked, client_id: cid.value, waehrung: waehr.value, me_link: link.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'PayPal'),
    h('p', { class: 'small muted' }, 'Das Geld geht direkt auf Ihr PayPal-Konto. Wir verarbeiten keine Zahlungen und sehen kein Geld. PayPal schickt Ihnen und Ihren Kunden die übliche Zahlungsmail.'),
    m, an.el, h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Ihr PayPal.Me-Link', link, 'Reicht völlig aus. Ihr normales PayPal-Konto genügt.'), feld('Währung', waehr)),
    hilfe('Wo finde ich meinen PayPal.Me-Link? (1 Minute)',
      h('p', {}, 'PayPal-App öffnen → unten auf „Profil“ bzw. oben auf Ihr Profilbild → „PayPal.Me“ → Link kopieren und oben einfügen. Er sieht so aus: ', h('b', {}, 'https://paypal.me/ihrname'), '.'),
      h('p', {}, 'Falls Sie noch keinen haben: dort auf „PayPal.Me-Link erstellen“ tippen und einen Namen wählen.'),
      h('p', { class: 'muted' }, 'Auf der Website steht dann ein Knopf „Mit PayPal zahlen“. Ist ein Betrag hinterlegt (z. B. beim Gutschein), ist er schon eingetragen, sonst gibt der Zahler ihn selbst ein.')),
    hilfe('Erweitert: PayPal-Knopf direkt auf der Seite (nur mit Geschäftskonto)',
      feld('Client-ID (Live)', cid, 'Die Zeichenfolge aus Ihrer PayPal-App. Ein Secret brauchen wir nicht.'),
      h('p', {}, 'developer.paypal.com → anmelden → „Apps & Credentials“ → oben auf ', h('b', {}, '„Live“'), ' stellen → „Create App“ → Name vergeben → die ', h('b', {}, 'Client-ID'), ' kopieren. Ist sie eingetragen, bezahlen Besucher direkt auf der Seite, ohne zu PayPal zu wechseln.')),
    h('p', {}, h('button', { class: 'btn', onclick: speichern }, 'Speichern')));
}

// ---------------------------------------------------------------- Bewertungen
function anfrageBlock(b) {
  const m = h('div'), an = schalter(b.nach_termin, 'Nach einem erschienenen Termin um eine Bewertung bitten');
  const std = h('input', { type: 'number', min: 1, max: 72, value: b.verzoegerung_std ?? 3, style: 'width:80px' });
  const sp = async () => { try { await api('/api/kunde/website-dienste/bewertungen/anfrage', { method: 'PUT', body: { aktiv: an.c.checked, verzoegerung_std: Number(std.value) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } };
  return h('div', { style: 'margin-top:14px;border-top:1px solid var(--line,#ddd);padding-top:10px' }, h('h3', {}, 'Bewertungen anfragen'),
    h('p', { class: 'small muted' }, 'Wenn Sie einen Termin als „erschienen“ markieren, bekommt der Besucher nach der gewählten Zeit eine freundliche Mail mit Ihrem Bewertungs-Link. Jede Mail enthält einen Abmeldelink. Schalten Sie das nur ein, wenn Ihre Besucher bei der Buchung damit rechnen können (Hinweis in Ihrer Datenschutzerklärung).'),
    m, an.el, h('div', { class: 'row', style: 'margin-top:6px' }, h('span', {}, 'Mail nach'), std, h('span', {}, 'Stunden (zum Beispiel 24 oder 48)'), h('button', { class: 'btn', onclick: sp }, 'Speichern')));
}

function bewertungKarte(d, neu) {
  const b = d.bewertungen, m = h('div');
  const an = schalter(b.aktiv, 'Google-Bewertungen auf der Website zeigen');
  const pid = h('input', { value: b.place_id, placeholder: 'ChIJ…', maxlength: 200, autocomplete: 'off' });
  const sterne = h('input', { type: 'number', step: '0.1', min: 1, max: 5, value: b.sterne ?? '' });
  const anzahl = h('input', { type: 'number', min: 0, value: b.anzahl ?? '' });
  const link = h('input', { value: b.link, placeholder: 'https://g.page/r/…/review', maxlength: 400 });
  const body = () => ({ aktiv: an.c.checked, place_id: pid.value, sterne: sterne.value ? Number(sterne.value) : null, anzahl: anzahl.value ? Number(anzahl.value) : null, link: link.value });
  const speichern = async () => { try { await api('/api/kunde/website-dienste/bewertungen', { method: 'PUT', body: body() }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } };
  const test = async (e) => {
    const bt = e.target; bt.disabled = true; melde(m, '');
    try { await api('/api/kunde/website-dienste/bewertungen', { method: 'PUT', body: body() }); const r = await api('/api/kunde/website-dienste/bewertungen/test', { method: 'POST', body: {} }); melde(m, 'Google meldet ' + String(r.sterne).replace('.', ',') + ' Sterne aus ' + r.anzahl + ' Bewertungen.', 'ok'); } catch (x) { melde(m, x.message); }
    bt.disabled = false;
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Google-Bewertungen'),
    h('p', { class: 'small muted' }, 'Ihre Sterne und die neuesten Bewertungen erscheinen auf der Website, dazu ein Knopf „Jetzt bewerten“. Die Daten holen wir regelmäßig bei Google, die Besucher laden nichts direkt von Google.'),
    d.places_verfuegbar ? '' : h('p', { class: 'msg info' }, 'Die automatische Anzeige schalten wir gerade frei. Bis dahin können Sie Sterne und Anzahl von Hand eintragen.'),
    m, an.el,
    h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Place-ID Ihres Google-Profils', pid, 'Für die automatische Anzeige.'), feld('Link „Rezension schreiben“', link, 'Nur nötig, wenn Sie keine Place-ID eintragen können.'),
      feld('Oder von Hand: Sterne (z. B. 4,8)', sterne), feld('Anzahl der Bewertungen', anzahl)),
    h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichern }, 'Speichern'), h('button', { class: 'btn sec', onclick: test }, 'Bei Google abfragen')),
    anfrageBlock(b),
    b.stand ? h('p', { class: 'small muted' }, 'Zuletzt von Google geholt: ' + datum(b.stand) + ' ' + ZEIT(b.stand)) : '',
    hilfe('Wo finde ich die Place-ID?',
      h('p', {}, 'Öffnen Sie den „Place ID Finder“ von Google (suchen Sie im Netz nach „Google Place ID Finder“), geben Sie den Namen Ihrer Firma ein und kopieren Sie die Kennung, die mit ', h('b', {}, 'ChIJ'), ' beginnt.'),
      h('p', {}, 'Den Link „Rezension schreiben“ finden Sie in Google Maps bei Ihrem Profil unter „Bewertungen“ → „Bewertungen anfordern“ bzw. in Ihrem Google-Unternehmensprofil.')));
}

// ---------------------------------------------------------------- Google Analytics
function analyticsKarte(d) {
  const a = d.analytics, m = h('div');
  const an = schalter(a.aktiv, 'Besucher-Statistik (Google Analytics) einschalten');
  const gid = h('input', { value: a.id, placeholder: 'G-AB12CD34EF', maxlength: 20, autocomplete: 'off' });
  const speichern = async () => { try { await api('/api/kunde/website-dienste/analytics', { method: 'PUT', body: { aktiv: an.c.checked, id: gid.value } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Google Analytics'),
    h('p', { class: 'small muted' }, 'Zeigt Ihnen, wie viele Besucher auf Ihre Website kommen und woher. Auf der Website erscheint automatisch eine Abfrage („Statistik erlauben?“). Nur wer zustimmt, wird gezählt. Vorher wird nichts an Google gesendet.'),
    m, an.el, h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Mess-ID', gid, 'Beginnt mit „G-“.')),
    h('p', {}, h('button', { class: 'btn', onclick: speichern }, 'Speichern')),
    hilfe('Wo finde ich die Mess-ID?',
      h('p', {}, 'analytics.google.com → unten links „Verwalten“ (Zahnrad) → „Datenstreams“ → „Web“ → Ihren Stream öffnen → oben rechts steht die ', h('b', {}, 'Mess-ID'), ' (G-…).'),
      h('p', {}, 'Noch kein Konto? Dort „Messung starten“ wählen, ein Konto und eine „Property“ anlegen und einen Web-Datenstream mit der Adresse Ihrer Website erstellen. Das dauert etwa 5 Minuten. Wenn Sie mögen, machen wir das gemeinsam am Telefon.')));
}

// ---------------------------------------------------------------- Excel-Übersicht
/** Übersicht über Termine, Anzahlungen und Gutscheine als Excel-Datei (Woche, Monat oder eigener Zeitraum). */
function uebersichtKarte(d) {
  if (!d.kalender.aktiv) return '';
  const heute = new Date().toISOString().slice(0, 10);
  const von = h('input', { type: 'date', value: heute, 'aria-label': 'Von' }), bis = h('input', { type: 'date', value: heute, 'aria-label': 'Bis' });
  const link = (text, q) => h('a', { class: 'btn sec', href: '/api/kunde/website-dienste/uebersicht.xlsx?' + q }, text);
  return h('div', { class: 'card' }, h('h2', {}, 'Übersicht als Excel'),
    h('p', { class: 'small muted' }, 'Alle Termine mit Leistung, Preis, Anzahlung und Zahlungsstand, dazu eine Zusammenfassung und Ihre Gutschein-Anfragen. Zahlungen stehen nur drin, wenn Sie sie beim Termin als „Anzahlung erhalten“ oder „Alles bezahlt“ markiert haben.'),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, link('Diese Woche', 'zeitraum=woche'), link('Letzte Woche', 'zeitraum=vorwoche'), link('Dieser Monat', 'zeitraum=monat'), link('Letzter Monat', 'zeitraum=vormonat')),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center;margin-top:8px' }, 'Eigener Zeitraum:', von, bis, h('button', { class: 'btn sec', onclick: () => { location.href = '/api/kunde/website-dienste/uebersicht.xlsx?zeitraum=eigen&von=' + von.value + '&bis=' + bis.value; } }, 'Herunterladen')));
}

// ---------------------------------------------------------------- Gutscheine
const GUT_STATUS = { angefragt: ['warn', 'neu'], zahlungslink_gesendet: ['warn', 'wartet auf Zahlung'], gesendet: ['ok', 'Code gesendet'], storniert: ['', 'storniert'] };

/** Gutschein-Anfragen der Website: Zahlungslink (PayPal.Me) senden, nach dem Zahlungseingang den Code senden. */
async function gutscheineKarte(neu) {
  let r; try { r = await api('/api/kunde/website-dienste/gutscheine'); } catch { return ''; }
  const m = h('div');
  const neuerGutschein = () => {
    const nm = h('input', { maxlength: 120, placeholder: 'Wer kauft den Gutschein?' }), em = h('input', { type: 'email', maxlength: 200, placeholder: 'für die Mail, kann leer bleiben, wenn Sie den Code selbst übergeben' }), tel = h('input', { maxlength: 40 });
    const bt = h('input', { placeholder: 'z. B. 50', maxlength: 20 }), fuer = h('input', { maxlength: 120, placeholder: 'Für wen? (optional)' }), wid = h('input', { maxlength: 500, placeholder: 'Widmung (optional)' });
    const bez = h('input', { type: 'checkbox', checked: true, style: 'width:auto' }), mail = h('input', { type: 'checkbox', checked: true, style: 'width:auto' });
    const cd = h('input', { maxlength: 40, placeholder: 'leer = wird erzeugt' });
    const ok = h('div');
    const speichern = async () => {
      try {
        const x = await api('/api/kunde/website-dienste/gutscheine/manuell', { method: 'POST', body: { name: nm.value, email: em.value, telefon: tel.value, betrag: bt.value, empfaenger: fuer.value, widmung: wid.value, bezahlt: bez.checked, code: cd.value, mail: mail.checked } });
        toast(x.code ? 'Gutschein angelegt. Code: ' + x.code + (x.mail ? ' (Mail ist raus).' : '') : 'Gutschein angelegt.', 'ok'); neu();
      } catch (e) { melde(ok, e.message); }
    };
    return h('details', { class: 'hilfe' }, h('summary', {}, '+ Gutschein von Hand anlegen (Kauf per Mail, Telefon oder im Laden)'),
      h('div', { style: 'margin-top:8px' },
        h('div', { class: 'form2' }, feld('Name', nm), feld('Betrag in Euro', bt), feld('E-Mail', em), feld('Telefon', tel), feld('Für', fuer), feld('Widmung', wid)),
        h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-weight:400' }, bez, 'Schon bezahlt (bar, Überweisung, PayPal). Dann bekommt der Gutschein sofort einen Code.'),
        h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-weight:400' }, mail, 'Code per Mail an den Käufer senden (nur mit E-Mail-Adresse)'),
        h('div', { class: 'form2' }, feld('Eigener Code (optional)', cd)),
        h('p', { class: 'small muted' }, 'Nicht bezahlt? Dann Haken weglassen: Der Gutschein steht wie eine Anfrage in der Liste, Sie senden den Zahlungslink und danach den Code. Der Gutschein lässt sich im Shop an der Kasse einlösen (Modul „Online-Shop“). Der Betrag wird nicht gegen die Shop-Grenzen für Website-Gutscheine geprüft.'), ok,
        h('button', { class: 'btn', onclick: speichern }, 'Gutschein anlegen')));
  };
  const zeile = (g) => {
    const betrag = h('input', { placeholder: 'Betrag in €', value: g.betrag.replace('.', ','), style: 'max-width:130px', maxlength: 20, 'aria-label': 'Betrag in Euro' });
    const code = h('input', { placeholder: 'Code', value: g.code, style: 'max-width:200px', maxlength: 40, 'aria-label': 'Gutschein-Code' });
    const tun = async (pfad, body, ok) => { try { await api('/api/kunde/website-dienste/gutscheine/' + g.id + '/' + pfad, { method: 'POST', body }); toast(ok, 'ok'); neu(); } catch (x) { melde(m, x.message); } };
    const offen = g.status === 'angefragt' || g.status === 'zahlungslink_gesendet';
    const st = GUT_STATUS[g.status] || ['', g.status];
    return h('div', { class: 'card', style: 'margin:8px 0' },
      h('p', {}, h('b', {}, g.name), ' ', h('span', { class: 'pill ' + st[0] }, st[1]), g.herkunft === 'manuell' ? h('span', { class: 'pill' }, 'von Hand') : '', g.betrag ? ' · ' + g.betrag.replace('.', ',') + ' €' : ' · Betrag fehlt noch'),
      h('p', { class: 'small' }, (g.email || 'keine E-Mail') + (g.telefon ? ' · ' + g.telefon : '') + ' · ' + g.ref + ' · ' + datum(g.erstellt_am)),
      g.empfaenger || g.widmung ? h('p', { class: 'small muted' }, [g.empfaenger ? 'Für: ' + g.empfaenger : '', g.widmung ? 'Widmung: ' + g.widmung : ''].filter(Boolean).join(' · ')) : '',
      g.zahlungslink_am ? h('p', { class: 'small muted' }, 'Zahlungslink gesendet am ' + datum(g.zahlungslink_am)) : '',
      g.gesendet_am ? h('p', { class: 'small muted' }, 'Code ' + g.code + ' gesendet am ' + datum(g.gesendet_am) + (g.gueltig_bis ? ' · gültig bis ' + datum(g.gueltig_bis) : '')) : '',
      g.status === 'gesendet' && g.rest !== '' ? h('p', { class: 'small' }, 'Restguthaben: ', h('b', {}, g.rest.replace('.', ',') + ' €'), Number(g.eingeloest) > 0 ? ' (eingelöst: ' + g.eingeloest.replace('.', ',') + ' €)' : '') : '',
      g.status !== 'storniert' && g.email ? h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin-top:6px' },
        offen ? [betrag, h('button', { class: 'btn', disabled: !r.paypal_bereit, onclick: () => tun('zahlungslink', { betrag: betrag.value }, 'Zahlungslink gesendet.') }, g.status === 'angefragt' ? 'Zahlungslink senden' : 'Zahlungslink erneut senden')] : '',
        [code, h('button', { class: 'btn sec', onclick: async () => { try { code.value = (await api('/api/kunde/website-dienste/gutscheine/code-vorschlag')).code; } catch (x) { melde(m, x.message); } } }, 'Code erzeugen'),
          h('button', { class: 'btn ' + (offen ? 'sec' : ''), onclick: () => tun('code', { code: code.value }, 'Gutschein gesendet.') }, g.status === 'gesendet' ? 'Gutschein erneut senden' : 'Gutschein senden')],
        offen ? h('button', { class: 'btn sec', onclick: () => { if (confirm('Diese Anfrage stornieren?')) tun('storno', {}, 'Storniert.'); } }, 'Stornieren') : '') : '');
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Gutschein-Anfragen'),
    h('p', { class: 'small muted' }, 'So läuft es: 1. „Zahlungslink senden“ schickt dem Kunden Ihren PayPal.Me-Link mit dem Betrag. 2. Sobald das Geld bei Ihnen angekommen ist, tragen Sie einen Code ein und klicken „Gutschein senden“. Das Portal sieht Ihre PayPal-Zahlungen nicht, deshalb prüfen Sie den Eingang selbst.'),
    r.paypal_bereit ? '' : h('p', { class: 'msg info' }, 'Für den Zahlungslink tragen Sie unten bei PayPal Ihren PayPal.Me-Link ein und schalten PayPal ein.'),
    m, r.gutscheine.length ? r.gutscheine.map(zeile) : h('p', { class: 'muted' }, 'Noch keine Gutscheine. Bestellt jemand über Ihre Website einen Gutschein, erscheint er hier.'), neuerGutschein());
}

// ---------------------------------------------------------------- Buchungsanfragen bestätigen
async function buchungenKarte(d, neu) {
  if (!d.kalender.aktiv) return '';
  const r = await api('/api/kunde/website-dienste/buchungen');
  const m = h('div');
  const zeile = (b) => {
    const betrag = h('input', { placeholder: 'Anzahlung in € (optional)', value: b.anzahlung ? b.anzahlung.replace('.', ',') : '', style: 'max-width:200px', maxlength: 20, 'aria-label': 'Anzahlung in Euro' });
    const info = Object.entries(b.details).filter(([k]) => k !== 'leistung' && k !== 'mitarbeiter').map(([k, v]) => k.replace(/_/g, ' ') + ': ' + (Array.isArray(v) ? v.join(', ') : v)).join(' · ');
    const tun = async (pfad, body) => { try { await api('/api/kunde/website-dienste/buchungen/' + b.id + '/' + pfad, { method: 'POST', body }); neu(); } catch (x) { melde(m, x.message); } };
    return h('div', { class: 'card', style: 'margin:8px 0' },
      h('p', {}, h('b', {}, ZEIT(b.start)), ' · ' + b.name, ' ', h('span', { class: 'pill ' + (b.status === 'reserviert' ? 'warn' : 'ok') }, b.status === 'reserviert' ? 'wartet auf Sie' : 'bestätigt')),
      (b.leistung || b.mitarbeiter) ? h('p', { class: 'small' }, [b.leistung, b.mitarbeiter ? 'bei ' + b.mitarbeiter : ''].filter(Boolean).join(' · ')) : '',
      h('p', { class: 'small' }, b.email + (b.telefon ? ' · ' + b.telefon : '') + (b.ref ? ' · ' + b.ref : '')),
      info ? h('p', { class: 'small muted' }, info) : '', b.nachricht ? h('p', { class: 'small' }, b.nachricht) : '', fotoReihe(b.fotos),
      b.anzahlung ? h('p', { class: 'small' }, 'Anzahlung: ' + b.anzahlung.replace('.', ',') + ' € ', h('span', { class: 'pill ' + (b.anzahlung_erhalten_am ? 'ok' : 'warn') }, b.anzahlung_erhalten_am ? 'erhalten' : 'noch offen'), b.preis ? ' · Preis ' + b.preis.replace('.', ',') + ' €' : '', b.bezahlt_am ? [' ', h('span', { class: 'pill ok' }, 'komplett bezahlt')] : '') : '',
      h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
        b.status === 'reserviert' ? [betrag, h('button', { class: 'btn', onclick: () => tun('bestaetigen', { anzahlung: betrag.value }) }, 'Bestätigen')] : '',
        b.anzahlung && !b.anzahlung_erhalten_am ? h('button', { class: 'btn', onclick: () => tun('anzahlung-erhalten', {}) }, 'Anzahlung erhalten') : '',
        b.status === 'gebucht' && !b.bezahlt_am ? h('button', { class: 'btn sec', onclick: () => tun('bezahlt', {}) }, 'Alles bezahlt') : '',
        b.anzahlung_erhalten_am && b.anzahlung ? [h('a', { class: 'btn sec', href: '/api/kunde/website-dienste/buchungen/' + b.id + '/quittung.pdf', target: '_blank', rel: 'noopener' }, 'Quittung (PDF)'),
          h('button', { class: 'btn sec', onclick: async () => { try { await api('/api/kunde/website-dienste/buchungen/' + b.id + '/quittung-senden', { method: 'POST', body: {} }); toast('Quittung gesendet.', 'ok'); neu(); } catch (x) { melde(m, x.message); } } }, b.quittung_am ? 'Quittung erneut senden' : 'Quittung per Mail')] : '',
        h('button', { class: 'btn sec', onclick: () => { const g = prompt('Kurze Begründung für die Absage (optional):', ''); if (g !== null) tun('ablehnen', { grund: g }); } }, b.status === 'reserviert' ? 'Ablehnen' : 'Absagen')));
  };
  let erst = [];
  try { erst = (await api('/api/kunde/website-dienste/erstattungen')).erstattungen; } catch { /* Karte bleibt ohne Erstattungen */ }
  return h('div', { class: 'card' }, h('h2', {}, 'Buchungen über die Website'),
    h('p', { class: 'small muted' }, r.freigabe
      ? 'Neue Wünsche sind für den Kunden vorgemerkt, bis Sie sie bestätigen. Mit „Bestätigen“ bekommt er eine E-Mail mit Kalender-Einladung, auf Wunsch mit PayPal-Link für die Anzahlung.'
      : 'Buchungen sind sofort gültig. Hier sehen Sie die kommenden und können absagen.'),
    m, erst.length ? h('div', { class: 'msg warn' }, h('b', {}, 'Anzahlung zurückzahlen'),
      h('p', { class: 'small' }, 'Diese Termine wurden rechtzeitig abgesagt. Bitte zahle die Anzahlung per PayPal zurück und klicken Sie danach „Erstattet“.'),
      erst.map(e => h('div', { class: 'row', style: 'gap:8px;align-items:center;margin:4px 0' }, h('span', {}, ZEIT(e.start) + ' · ' + e.name + ' · ' + e.betrag.replace('.', ',') + ' €'),
        h('button', { class: 'btn sec', onclick: async () => { try { await api('/api/kunde/website-dienste/buchungen/' + e.id + '/erstattet', { method: 'POST', body: {} }); neu(); } catch (x) { melde(m, x.message); } } }, 'Erstattet')))) : '',
    r.buchungen.length ? r.buchungen.map(zeile) : h('p', { class: 'small muted' }, 'Keine kommenden Buchungen. Neue Termine von Ihrer Website erscheinen hier automatisch, und Sie bekommen eine Benachrichtigung.'),
    r.vergangen.length ? h('div', {}, h('h3', {}, 'Vergangene Termine – hat es geklappt?'),
      h('p', { class: 'small muted' }, 'Ein Klick genügt. So sehen Sie, wer öfter nicht kommt, und die Statistik zeigt Ihre Nichterschienen-Quote.'),
      r.vergangen.map(b => {
        const set = async (erg) => { try { await api('/api/kunde/website-dienste/buchungen/' + b.id + '/ergebnis', { method: 'POST', body: { ergebnis: erg } }); neu(); } catch (x) { melde(m, x.message); } };
        return h('div', { class: 'card', style: 'margin:8px 0' }, h('p', {}, h('b', {}, ZEIT(b.start)), ' · ' + b.name,
          b.fehlt_bisher ? h('span', { class: 'pill warn', style: 'margin-left:6px' }, b.fehlt_bisher + '× nicht erschienen') : ''),
          h('div', { class: 'row', style: 'gap:8px' }, h('button', { class: 'btn', onclick: () => set('erschienen') }, 'Ist gekommen'), h('button', { class: 'btn sec', onclick: () => set('nicht_erschienen') }, 'Nicht erschienen')));
      })) : '');
}

// ---------------------------------------------------------------- Sperrtage
async function sperrtageKarte(d) {
  const r = await api('/api/kunde/website-dienste/sperrtage');
  const team = d.kalender.aktiv ? await api('/api/kunde/website-dienste/team') : { mitarbeiter: [] };
  const m = h('div');
  const von = h('input', { type: 'date' }), bis = h('input', { type: 'date' }), grund = h('input', { placeholder: 'z. B. Urlaub', maxlength: 80 });
  const wer = h('select', {}, h('option', { value: '' }, 'Ganzer Betrieb'), team.mitarbeiter.map(x => h('option', { value: x.id }, x.name)));
  const liste = h('div');
  const laden = async () => { const n = await api('/api/kunde/website-dienste/sperrtage'); zeigen(n.tage); };
  const zeigen = (tage) => { liste.replaceChildren(...(tage.length ? tage.map(t => h('span', { class: 'pill', style: 'margin:2px;cursor:pointer', title: 'Zum Entfernen anklicken', onclick: async () => { try { await api('/api/kunde/website-dienste/sperrtage/' + t.tag + (t.mitarbeiter_id ? '?mitarbeiter=' + t.mitarbeiter_id : ''), { method: 'DELETE' }); await laden(); } catch (x) { melde(m, x.message); } } }, datum(t.tag) + (t.mitarbeiter ? ' · ' + t.mitarbeiter : '') + (t.grund ? ' · ' + t.grund : '') + ' ×')) : [h('span', { class: 'small muted' }, 'Keine Sperrtage eingetragen.')])); };
  zeigen(r.tage);
  const add = async () => { melde(m, ''); try { await api('/api/kunde/website-dienste/sperrtage', { method: 'POST', body: { von: von.value, bis: bis.value, grund: grund.value, mitarbeiter_id: wer.value } }); await laden(); von.value = ''; bis.value = ''; grund.value = ''; } catch (x) { melde(m, x.message); } };
  return h('div', { class: 'card' }, h('h2', {}, 'Urlaub und Sperrtage'),
    h('p', { class: 'small muted' }, 'An diesen Tagen kann nicht gebucht werden: für den ganzen Betrieb oder nur für eine Person (z. B. Urlaub).'), m,
    h('div', { class: 'form2' }, feld('Von', von), feld('Bis (optional)', bis), feld('Gilt für', wer), feld('Grund (nur für Sie)', grund)),
    h('p', {}, h('button', { class: 'btn', onclick: add }, 'Sperren')), liste);
}

// ---------------------------------------------------------------- Leistungen und Mitarbeiter
async function teamKarte(d, neu) {
  if (!d.kalender.aktiv) return '';
  const t = await api('/api/kunde/website-dienste/team');
  const m = h('div');
  const melden = (x) => melde(m, x.message);
  const frei = t.einstellung.leistungen_freigabe;
  const ANZ = [['keine', 'keine Anzahlung'], ['betrag', 'fester Betrag (€)'], ['prozent', 'Prozent vom Preis']];
  const anzahlungFelder = (l) => {
    const art = h('select', { 'aria-label': 'Anzahlung', onchange: () => { wert.style.display = art.value === 'keine' ? 'none' : ''; } }, ANZ.map(([v, n]) => h('option', { value: v, selected: v === (l ? l.anzahlung_art : 'keine') }, n)));
    const wert = h('input', { type: 'number', min: 0, step: '0.01', value: l && l.anzahlung_wert != null ? l.anzahlung_wert : '', style: 'max-width:90px;' + ((l ? l.anzahlung_art : 'keine') === 'keine' ? 'display:none' : ''), 'aria-label': 'Höhe der Anzahlung' });
    return { art, wert, el: h('div', {}, h('label', {}, 'Anzahlung'), h('div', { class: 'row', style: 'gap:6px' }, art, wert), l && l.anzahlung ? h('div', { class: 'small muted' }, '= ' + l.anzahlung.replace('.', ',') + ' €') : '') };
  };
  // Zusatzfragen als eine Zeile: „Haarlänge*, Haarzustand“ (Stern = Pflichtangabe)
  const felderText = (l) => ((l && l.felder) || []).map(f => f.label + (f.pflicht ? '*' : '')).join(', ');
  const felderLesen = (text, l) => text.split(',').map(x => x.trim()).filter(Boolean).map(x => {
    const pflicht = x.endsWith('*'), label = x.replace(/\*+$/, '').trim(), alt = ((l && l.felder) || []).find(f => f.label === label);
    return { label, pflicht, key: alt ? alt.key : '' };
  });
  const felderEingabe = (l) => h('input', { value: felderText(l), maxlength: 300, placeholder: 'z. B. Haarlänge*, Haarzustand', 'aria-label': 'Zusatzfragen im Formular' });
  const leistungZeile = (l) => {
    const name = h('input', { value: l.name, maxlength: 80 }), dauer = h('input', { type: 'number', min: 5, max: 720, value: l.dauer_min, style: 'max-width:90px', required: true });
    const puffer = h('input', { type: 'number', min: 0, max: 240, value: l.puffer_min, style: 'max-width:90px' }), preis = h('input', { value: l.preis, maxlength: 40, placeholder: 'z. B. 45 €', style: 'max-width:110px' });
    const an = schalter(l.aktiv, 'aktiv'), fg = schalter(l.freigabe, 'bestätige ich selbst'), anz = anzahlungFelder(l), fe = felderEingabe(l);
    const body = () => ({ name: name.value, schluessel: l.schluessel, dauer_min: Number(dauer.value), puffer_min: Number(puffer.value), preis: preis.value, aktiv: an.c.checked, freigabe: fg.c.checked, anzahlung_art: anz.art.value, anzahlung_wert: anz.art.value === 'keine' ? null : Number(anz.wert.value), felder: felderLesen(fe.value, l) });
    const ergebnis = (r) => { if (r.wartet) { toast('Änderung gesendet. Sie wird nach Prüfung durch das Team live.', 'ok'); neu(); } else melde(m, 'Gespeichert.', 'ok'); };
    return h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:end;margin:6px 0;border-top:1px solid var(--linie, #e5e7eb);padding-top:8px' }, feld('Leistung', name, 'Name auf der Website: ' + l.schluessel), feld('Dauer (Min.)', dauer), feld('Pause danach', puffer), feld('Preis (Anzeige)', preis), anz.el, feld('Zusatzfragen (* = Pflicht)', fe), fg.el, an.el,
      h('button', { class: 'btn sec', onclick: async () => { if (!(Number(dauer.value) >= 5)) { melde(m, 'Bitte die Dauer in Minuten eintragen.'); return; } try { ergebnis(await api('/api/kunde/website-dienste/leistungen/' + l.id, { method: 'PUT', body: body() })); } catch (x) { melden(x); } } }, 'Speichern'),
      h('button', { class: 'btn sec', onclick: async () => { if (!confirm('Leistung „' + l.name + '“ löschen?')) return; try { const r = await api('/api/kunde/website-dienste/leistungen/' + l.id, { method: 'DELETE' }); if (r.wartet) { toast('Löschwunsch gesendet.', 'ok'); neu(); } else neu(); } catch (x) { melden(x); } } }, 'Löschen'));
  };
  const nName = h('input', { placeholder: 'z. B. Damenhaarschnitt', maxlength: 80 }), nDauer = h('input', { type: 'number', min: 5, max: 720, style: 'max-width:90px', required: true, placeholder: 'Min.' }), nPuffer = h('input', { type: 'number', min: 0, max: 240, value: 0, style: 'max-width:90px' }), nPreis = h('input', { maxlength: 40, placeholder: 'z. B. 45 €', style: 'max-width:110px' });
  const nFg = schalter(false, 'bestätige ich selbst'), nAnz = anzahlungFelder(null), nFe = felderEingabe(null);
  const neuL = async () => {
    if (!(Number(nDauer.value) >= 5)) { melde(m, 'Bitte die Dauer in Minuten eintragen. Ohne richtige Dauer plant das Portal die Termine falsch.'); return; }
    try { const r = await api('/api/kunde/website-dienste/leistungen', { method: 'POST', body: { name: nName.value, dauer_min: Number(nDauer.value), puffer_min: Number(nPuffer.value), preis: nPreis.value, freigabe: nFg.c.checked, anzahlung_art: nAnz.art.value, anzahlung_wert: nAnz.art.value === 'keine' ? null : Number(nAnz.wert.value), felder: felderLesen(nFe.value, null) } }); if (r.wartet) toast('Gesendet. Die Leistung geht nach Prüfung durch das Team live.', 'ok'); neu(); } catch (x) { melden(x); }
  };
  const fr = h('input', { type: 'number', min: 0, max: 720, value: t.einstellung.frist_std, style: 'max-width:90px', 'aria-label': 'Frist in Stunden' }), st = h('input', { type: 'number', min: 0, max: 168, value: t.einstellung.storno_std, style: 'max-width:90px', 'aria-label': 'Kostenlos absagen bis Stunden vorher' });
  const regeln = h('div', { class: 'card', style: 'margin:8px 0' }, h('h3', {}, 'Anzahlung und Absage'),
    h('p', { class: 'small muted' }, 'Hat eine Leistung eine Anzahlung, bekommt der Besucher sofort den PayPal-Link in der Mail. Wenn die Zahlung bei Ihnen angekommen ist, klicken Sie beim Termin „Anzahlung erhalten“.' + (t.einstellung.paypal_bereit ? '' : ' Dafür brauchen Sie unten bei PayPal Ihren PayPal.Me-Link.')),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:end' }, feld('Kostenlos absagen bis (Std. vorher)', st, 'Danach ist der volle Betrag zu zahlen.'), feld('Frist für die Anzahlung (Std., 0 = keine)', fr, 'Kommt bis dahin nichts an, gibt das Portal den Termin frei.'),
      h('button', { class: 'btn sec', onclick: async () => { try { await api('/api/kunde/website-dienste/anzahlung', { method: 'PUT', body: { frist_std: Number(fr.value), storno_std: Number(st.value) } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melden(x); } } }, 'Speichern')));
  const offen = (await api('/api/kunde/website-dienste/leistungen/aenderungen').catch(() => ({ aenderungen: [] }))).aenderungen;
  const ST = { offen: ['warn', 'wartet auf Freigabe'], uebernommen: ['ok', 'live'], abgelehnt: ['bad', 'abgelehnt'], zurueckgezogen: ['', 'zurückgezogen'] };
  const AK = { neu: 'Neue Leistung', aendern: 'Änderung', loeschen: 'Löschen' };
  const wartend = offen.length ? h('div', { class: 'card', style: 'margin:8px 0' }, h('h3', {}, 'Meine Änderungen'), ...offen.map(a => h('p', { class: 'small' }, h('span', { class: 'pill ' + ST[a.status][0] }, ST[a.status][1]), ' ' + AK[a.aktion] + ': ' + a.name + (a.notiz ? ' – Antwort: ' + a.notiz : ''), ' ',
    a.status === 'offen' ? h('button', { class: 'btn sec small', onclick: async () => { try { await api('/api/kunde/website-dienste/leistungen/aenderungen/' + a.id, { method: 'DELETE' }); neu(); } catch (x) { melden(x); } } }, 'Zurückziehen') : ''))) : '';
  const aktive = t.leistungen;
  const maBlock = (ma) => {
    const name = h('input', { value: ma ? ma.name : '', maxlength: 80, placeholder: 'Name' });
    const an = schalter(ma ? ma.aktiv : true, 'nimmt Termine an');
    const wt = TAGE.map(([n, tx]) => ({ n, c: h('input', { type: 'checkbox', checked: ma ? ma.wochentage.includes(n) : false, style: 'width:auto' }), tx }));
    const von = h('input', { type: 'time', value: ma ? ma.von : '' }), bis = h('input', { type: 'time', value: ma ? ma.bis : '' });
    const zeiten = h('input', { value: ma ? ma.zeiten : '', maxlength: 300, placeholder: 'leer = wie der Betrieb' });
    const pe = planEditor(ma ? ma.plan : null, 'Nur ausfüllen, wenn diese Person andere Zeiten hat als der Betrieb, zum Beispiel nur Dienstag und Donnerstag nachmittags. Leer = wie der Betrieb (oder die Angaben oben).');
    const url = h('input', { maxlength: 1500, autocomplete: 'off', placeholder: ma && ma.ical_gesetzt ? 'Kalender ist gespeichert (zum Ersetzen neu einfügen)' : 'Eigener Kalender (iCal), optional' });
    const ls = aktive.map(l => ({ id: l.id, c: h('input', { type: 'checkbox', checked: ma ? ma.leistungen.includes(l.id) : false, style: 'width:auto' }), n: l.name }));
    const body = () => ({ name: name.value, aktiv: an.c.checked, wochentage: wt.filter(x => x.c.checked).map(x => x.n), von: von.value, bis: bis.value, plan: pe.werte(), zeiten: zeiten.value, leistungen: ls.filter(x => x.c.checked).map(x => x.id), ical_url: url.value });
    const speichern = async () => { try { await api('/api/kunde/website-dienste/mitarbeiter' + (ma ? '/' + ma.id : ''), { method: ma ? 'PUT' : 'POST', body: body() }); neu(); } catch (x) { melden(x); } };
    return h('details', { class: 'hilfe', open: !ma }, h('summary', {}, ma ? ma.name + (ma.aktiv ? '' : ' (pausiert)') : '+ Mitarbeiter hinzufügen'),
      h('div', { style: 'margin-top:6px' },
        h('div', { class: 'form2' }, feld('Name', name, ma ? 'Name auf der Website: ' + ma.schluessel : ''), feld('Eigener Kalender (iCal)', url, 'Belegte Zeiten in diesem Kalender werden nicht angeboten.'), feld('Arbeitet von', von), feld('bis', bis), feld('Feste Uhrzeiten (optional)', zeiten)),
        an.el,
        h('div', { class: 'row', style: 'gap:12px;margin:8px 0;flex-wrap:wrap' }, h('span', { class: 'small' }, 'Arbeitstage (leer = wie der Betrieb):'), wt.map(x => h('label', { style: 'display:flex;gap:4px;align-items:center;color:inherit' }, x.c, x.tx))),
        pe.el,
        ls.length ? h('div', { class: 'row', style: 'gap:12px;margin:8px 0;flex-wrap:wrap' }, h('span', { class: 'small' }, 'Bietet an (nichts angehakt = alles):'), ls.map(x => h('label', { style: 'display:flex;gap:4px;align-items:center;color:inherit' }, x.c, x.n))) : '',
        h('div', { class: 'row', style: 'gap:8px' }, h('button', { class: 'btn', onclick: speichern }, ma ? 'Speichern' : 'Anlegen'),
          ma && ma.ical_gesetzt ? h('button', { class: 'btn sec', onclick: async () => { try { await api('/api/kunde/website-dienste/mitarbeiter/' + ma.id + '/kalender-adresse', { method: 'DELETE' }); neu(); } catch (x) { melden(x); } } }, 'Kalender-Adresse löschen') : '',
          ma ? h('button', { class: 'btn sec', onclick: async () => { if (!confirm(ma.name + ' löschen? Bestehende Termine bleiben erhalten.')) return; try { await api('/api/kunde/website-dienste/mitarbeiter/' + ma.id, { method: 'DELETE' }); neu(); } catch (x) { melden(x); } } }, 'Löschen') : '')));
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Leistungen und Mitarbeiter'),
    h('p', { class: 'small muted' }, 'Optional, zum Beispiel für Friseur, Kosmetik, Fahrzeugpflege, Werkstatt oder Praxis: Jede Leistung hat ihre eigene Dauer, auf Wunsch eine Anzahlung und ein Häkchen „bestätige ich selbst“ (dann ist der Termin erst nach Ihrer Bestätigung fest). Wer Mitarbeiter einträgt, bei dem wird ein Termin nur angeboten, wenn die gewünschte Person (oder irgendjemand, wenn der Besucher „egal“ wählt) für die ganze Dauer Zeit hat. Ohne Einträge gilt die Dauer aus der Terminbuchung oben.'), m,
    frei ? h('p', { class: 'msg info' }, 'Änderungen an Leistungen und Preisen prüft das Team, bevor sie auf Ihrer Website erscheinen.') : '', wartend, regeln,
    h('h3', {}, 'Leistungen'), t.leistungen.map(leistungZeile),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:end;margin:6px 0' }, feld('Neue Leistung', nName), feld('Dauer (Min.) *', nDauer), feld('Pause danach', nPuffer), feld('Preis (Anzeige)', nPreis), nAnz.el, feld('Zusatzfragen (* = Pflicht)', nFe), nFg.el, h('button', { class: 'btn', onclick: neuL }, 'Hinzufügen')),
    h('h3', {}, 'Mitarbeiter'), t.mitarbeiter.map(maBlock), maBlock(null));
}

// ---------------------------------------------------------------- Besucher-Statistik (ohne Cookies, ohne Einwilligung)
async function statistikKarte(d) {
  const s = await api('/api/kunde/website-dienste/statistik?tage=30');
  const w = (await api('/api/kunde/website-dienste/wacht').catch(() => ({ seiten: [] }))).seiten;
  const m = h('div');
  const an = schalter(d.analytics.statistik, 'Einfache Besucherzahlen auf unserem Server mitzählen');
  an.c.addEventListener('change', async () => { try { await api('/api/kunde/website-dienste/statistik-schalter', { method: 'PUT', body: { aktiv: an.c.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } });
  const kachel = (z, t) => h('div', { class: 'card', style: 'text-align:center;min-width:110px' }, h('div', { style: 'font-size:26px;font-weight:700' }, String(z)), h('div', { class: 'small muted' }, t));
  return h('div', { class: 'card' }, h('h2', {}, 'Besucher der letzten 30 Tage'),
    h('p', { class: 'small muted' }, 'Gezählt ohne Cookies und ohne IP-Adresse (anonym, nur auf unserem Server). Das ist keine Google-Statistik. Sie gilt nur für Websites, die dieses Zählen eingebaut haben.'),
    m, an.el,
    w.map(x => h('p', { class: 'small' }, h('span', { class: 'pill ' + (x.ok ? 'ok' : 'warn') }, x.ok ? 'erreichbar' : 'gestört'), ' ' + x.domain + (x.ms ? ' · ' + x.ms + ' ms' : '') + (x.prozent != null ? ' · ' + String(x.prozent).replace('.', ',') + ' % in 30 Tagen' : '') + (x.cert_tage != null ? ' · Zertifikat noch ' + x.cert_tage + ' Tage' : '') + (x.qualitaet ? ' · typische Ladezeit ' + x.qualitaet.median_ms + ' ms · ' + (x.qualitaet.tote.length ? x.qualitaet.tote.length + ' tote Verweise' : 'keine toten Verweise') + (x.qualitaet.langsam.length ? ' · ' + x.qualitaet.langsam.length + ' langsame Seiten' : '') : ''))),
    h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;margin:8px 0' }, kachel(s.besucher, 'Besucher'), kachel(s.aufrufe, 'Seitenaufrufe'), kachel(s.anfragen, 'Anfragen'), kachel(s.whatsapp, 'WhatsApp-Klicks'), kachel(s.anrufe, 'Anruf-Klicks'), s.erschienen + s.nicht_erschienen ? kachel(s.nicht_erschienen + ' von ' + (s.erschienen + s.nicht_erschienen), 'Nicht erschienen') : '', s.erreichbarkeit != null ? kachel(String(s.erreichbarkeit).replace('.', ',') + ' %', 'Erreichbarkeit') : ''),
    s.seiten.length ? h('p', { class: 'small' }, h('b', {}, 'Beliebteste Seiten: '), s.seiten.slice(0, 5).map(x => x.pfad + ' (' + x.aufrufe + ')').join(' · ')) : '',
    s.quellen.length ? h('p', { class: 'small' }, h('b', {}, 'Woher: '), s.quellen.slice(0, 5).map(x => x.quelle + ' (' + x.besucher + ')').join(' · ')) : '');
}


// ---------------------------------------------------------------- Zustellung der Mails
const DNS_TXT = { ok: ['ok', 'in Ordnung'], warn: ['warn', 'prüfen'], fehlt: ['bad', 'fehlt'], unbekannt: ['', 'unbekannt'] };
export function dnsZeile(dns) {
  return h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap' }, ['spf', 'dkim', 'dmarc'].map(n => h('span', { class: 'pill ' + DNS_TXT[dns[n]][0], title: (dns.details || {})[n] || '' }, n.toUpperCase() + ': ' + DNS_TXT[dns[n]][1])));
}
async function zustellKarte() {
  const z = await api('/api/kunde/website-dienste/zustellung').catch(() => null);
  if (!z || (!z.eigenes_postfach && !z.kennzahlen.gesamt)) return '';
  const m = h('div');
  const k = z.kennzahlen;
  const neuPruefen = async (e) => { e.target.disabled = true; try { await api('/api/kunde/website-dienste/zustellung/pruefen', { method: 'POST', body: {} }); location.reload(); } catch (x) { melde(m, x.message); e.target.disabled = false; } };
  return h('div', { class: 'card' }, h('h2', {}, 'Kommen die Mails an?'),
    h('p', { class: 'small muted' }, 'Wir zeigen, was der Mailserver beim Versand meldet. Landet eine Mail beim Empfänger im Spam, sieht das niemand – deshalb prüfen wir bei einem eigenen Postfach die Absender-Einträge (SPF, DKIM, DMARC) Ihrer Domain.'),
    m, h('p', {}, k.gesamt ? [h('b', {}, k.gesamt - k.fehler + ' von ' + k.gesamt), ' Mails der letzten 30 Tage wurden angenommen.', k.fehler ? ' ' + k.fehler + ' nicht' + (k.adresse ? ' (davon ' + k.adresse + ' wegen ungültiger Empfänger-Adresse)' : '') + '.' : ''] : 'In den letzten 30 Tagen wurden keine Mails verschickt.'),
    z.eigenes_postfach && z.dns ? [h('p', { class: 'small' }, 'Absender: ' + z.absender + ' · geprüft ' + zeit(z.dns.geprueft_am)), dnsZeile(z.dns),
      ...['spf', 'dkim', 'dmarc'].filter(n => z.dns[n] === 'fehlt' || z.dns[n] === 'warn').map(n => h('p', { class: 'small' }, (z.dns.details || {})[n])),
      h('p', {}, h('button', { class: 'btn sec', onclick: neuPruefen }, 'Jetzt neu prüfen'))] : '',
    k.letzte_fehler.length ? h('details', {}, h('summary', {}, 'Letzte Fehler'), k.letzte_fehler.map(f => h('p', { class: 'small' }, zeit(f.zeit) + ' · ' + (f.an_domain || '') + ' · ' + (f.fehler || '')))) : '');
}
