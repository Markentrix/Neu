import { h, api, melde, datum, zeit } from '../common.js';
import { V, zeige } from './kern.js';

/** Eine Seite für alle Betriebe: E-Mail-Adresse und Passwort eintragen, Server und Port erkennen wir selbst. */
const feld = (titel, el, hinweis) => h('label', { class: 'feld' }, h('span', {}, titel), el, hinweis ? h('small', { class: 'muted' }, hinweis) : '');

V.mailpostfach = async () => {
  const d = await api('/api/kunde/website-dienste');
  const s = d.mail.smtp || {};
  const gesetzt = !!s.gesetzt;
  const z = await api('/api/kunde/website-dienste/zustellung').catch(() => null);
  const m = h('div');
  const neu = () => zeige();

  const adresse = h('input', { type: 'email', value: s.absender || '', placeholder: 'info@ihrefirma.de', maxlength: 200, autocomplete: 'email', 'aria-label': 'Ihre E-Mail-Adresse' });
  const pw = h('input', { type: 'password', placeholder: gesetzt ? 'leer lassen = unverändert' : 'Passwort Ihres Postfachs', autocomplete: 'new-password', maxlength: 300, 'aria-label': 'Passwort des Postfachs' });
  const host = h('input', { value: s.host || '', placeholder: 'smtp.ihranbieter.de', maxlength: 253 });
  const port = h('input', { type: 'number', value: s.port || 587 });
  const sich = h('select', {}, [['starttls', 'STARTTLS (meist Port 587)'], ['ssl', 'SSL (meist Port 465)']].map(([v, t]) => h('option', { value: v, selected: (s.sicherung || 'starttls') === v }, t)));
  const benutzer = h('input', { value: s.benutzer || '', placeholder: 'meist Ihre komplette Adresse', maxlength: 200, autocomplete: 'off' });
  const erweitert = h('details', { class: 'hilfe', open: false }, h('summary', {}, 'Weitere Einstellungen (nur wenn nötig)'),
    h('div', { class: 'form2', style: 'margin-top:8px' }, feld('Server (SMTP)', host), feld('Port', port), feld('Verschlüsselung', sich), feld('Benutzername', benutzer)));
  const tipp = h('div', { class: 'msg info', style: 'display:none', role: 'status' });

  const erkennen = async () => {
    if (!/.+@.+\..+/.test(adresse.value)) return;
    try {
      const v = await api('/api/kunde/website-dienste/anbieter?email=' + encodeURIComponent(adresse.value));
      if (v.host) { host.value = v.host; port.value = v.port; sich.value = v.sicherung; erweitert.open = false; }
      else erweitert.open = true;
      if (!benutzer.value || benutzer.dataset.auto !== '0') { benutzer.value = v.benutzer || adresse.value; benutzer.dataset.auto = '1'; }
      tipp.style.display = '';
      tipp.textContent = v.anbieter ? 'Erkannt: ' + v.anbieter + '. ' + (v.hinweis || '') : (v.hinweis || 'Wir kennen Ihren Anbieter noch nicht. Bitte tragen Sie unter „Weitere Einstellungen“ den SMTP-Server ein.');
    } catch { /* nur eine Hilfe */ }
  };
  adresse.addEventListener('change', erkennen);
  benutzer.addEventListener('input', () => { benutzer.dataset.auto = '0'; });

  const testen = async (e) => {
    const b = e && e.target; if (b) b.disabled = true; melde(m, '');
    try {
      await api('/api/kunde/website-dienste/mail/test', { method: 'POST', body: { an: s.absender || adresse.value } });
      melde(m, 'Testmail ist unterwegs. Schauen Sie in Ihrem Postfach nach (auch im Spam-Ordner).', 'ok');
    } catch (x) { melde(m, x.message); }
    if (b) b.disabled = false;
  };
  const verbinden = async (e) => {
    const b = e.target; b.disabled = true; const alt = b.textContent; b.textContent = 'Verbindung wird geprüft …'; melde(m, '');
    try {
      await api('/api/kunde/website-dienste/smtp', { method: 'PUT', body: { absender: adresse.value, host: host.value, port: Number(port.value), sicherung: sich.value, benutzer: benutzer.value || adresse.value, passwort: pw.value } });
      await api('/api/kunde/website-dienste/mail/test', { method: 'POST', body: { an: adresse.value } }).catch(() => null);
      melde(m, 'Fertig. Ihr Postfach ist verbunden, und wir haben Ihnen eine Testmail geschickt.', 'ok');
      setTimeout(neu, 1800);
    } catch (x) { melde(m, x.message); b.disabled = false; b.textContent = alt; }
  };
  const weg = async () => {
    if (!confirm('Postfach entfernen? Danach verschicken wir keine Mails mehr an Ihre Kundschaft, bis Sie es neu einrichten.')) return;
    try { await api('/api/kunde/website-dienste/smtp', { method: 'DELETE' }); neu(); } catch (x) { melde(m, x.message); }
  };

  const fehler = z && z.kennzahlen && z.kennzahlen.letzte_fehler ? z.kennzahlen.letzte_fehler : [];
  const status = gesetzt
    ? h('div', { class: 'card' }, h('h2', {}, 'Ihr Postfach ist verbunden'),
      h('p', {}, ['Mails an Ihre Kundschaft gehen von ', h('b', {}, s.absender), ' raus. Antworten landen in Ihrem eigenen Postfach.']),
      s.geprueft_am ? h('p', { class: 'small muted' }, 'Zuletzt geprüft: ' + datum(s.geprueft_am) + ' ' + zeit(s.geprueft_am)) : '',
      m, h('div', { class: 'row' }, h('button', { class: 'btn', onclick: testen }, 'Testmail an mich senden'), h('button', { class: 'btn sec', onclick: weg }, 'Entfernen')),
      fehler.length ? h('details', { style: 'margin-top:10px' }, h('summary', {}, 'Letzte Fehler beim Versand'), fehler.map(f => h('p', { class: 'small' }, zeit(f.zeit) + ' · ' + (f.an_domain || '') + ' · ' + (f.fehler || '')))) : '')
    : h('div', { class: 'msg warn', role: 'alert' }, 'Ohne Postfach verschicken wir keine Mails an Ihre Kundschaft, also auch keine Terminbestätigungen oder Bestellmails. Es dauert nur zwei Minuten.');

  return h('div', { class: 'stack' }, status,
    h('div', { class: 'card' }, h('h2', {}, gesetzt ? 'Postfach ändern' : 'Postfach verbinden'),
      h('p', { class: 'small muted' }, 'Tragen Sie die E-Mail-Adresse ein, die Ihre Kundschaft sehen soll, und ihr Passwort. Server und Port erkennen wir selbst. Wir prüfen die Verbindung, bevor wir speichern. Das Passwort wird verschlüsselt abgelegt.'),
      gesetzt ? '' : m,
      feld('Ihre E-Mail-Adresse', adresse), tipp, feld('Passwort', pw), erweitert,
      h('div', { class: 'row', style: 'margin-top:10px' }, h('button', { class: 'btn', onclick: verbinden }, gesetzt ? 'Prüfen und speichern' : 'Verbinden und testen')),
      h('details', { class: 'hilfe', style: 'margin-top:12px' }, h('summary', {}, 'Wo finde ich das Passwort? (Google, GMX, Telekom, Microsoft …)'),
        h('p', {}, h('b', {}, 'IONOS, STRATO, Hetzner & Co.: '), 'Meist die normale Adresse und das Passwort, mit dem Sie das Postfach öffnen.'),
        h('p', {}, h('b', {}, 'Google Mail: '), 'Google-Konto → Sicherheit → „Bestätigung in zwei Schritten“ einschalten → „App-Passwörter“ → neues erstellen. Das 16-stellige Passwort hier eintragen.'),
        h('p', {}, h('b', {}, 'GMX / WEB.DE: '), 'Im Postfach unter Einstellungen → „POP3 und IMAP“ den Zugriff für externe Programme erlauben.'),
        h('p', {}, h('b', {}, 'Telekom: '), 'Im Kundencenter ein eigenes „E-Mail-Passwort“ für externe Programme anlegen.'),
        h('p', {}, h('b', {}, 'Microsoft 365 / Outlook: '), 'Der „Authentifizierte SMTP-Versand“ muss für das Postfach erlaubt sein. Das kann Ihr IT-Betreuer einstellen.'),
        h('p', {}, 'Klappt es nicht? Schreiben Sie uns unter „Nachrichten“, wir richten es gemeinsam mit Ihnen ein.'))));
};
