// Mail-Freigabe: Mails, die das Portal von allein an Kunden und Leads schicken würde, erst ansehen und selbst absenden.
import { h, api, zeit, melde, toast } from '../common.js';
import { V, kopf, zaehlerAdmin } from './kern.js';

V.mailfreigabe = async () => {
  const [d, auto] = await Promise.all([api('/api/admin/mail-ausgang'), api('/api/admin/mail-ausgang/automatisch?tage=7')]);
  zaehlerAdmin.mailfreigabe = d.wartend.length;
  const meld = h('div', { 'aria-live': 'polite' });
  const neuLaden = () => { location.hash = '#mailfreigabe?' + Date.now(); };

  const modusKarte = h('div', { class: 'card' },
    h('h2', {}, 'Automatischer Versand: ', h('span', { class: 'pill ' + (d.automatik ? 'warn' : 'ok') }, d.automatik ? 'AN' : 'AUS')),
    h('p', { class: 'small' }, d.automatik
      ? 'Erinnerungen, Nachfassen, Mahnungen und Berichte gehen sofort und ohne deine Freigabe an Kunden und Leads.'
      : 'Erinnerungen, Nachfassen, Mahnungen und Berichte warten hier auf dich. Erst mit deinem Klick auf „Senden“ gehen sie raus.'),
    h('p', { class: 'small muted' }, 'Immer automatisch, weil zeitkritisch: ' + d.immer_automatisch.join(', ') + '. Mails ans eigene Team und Mails, die du selbst auslöst, sind nicht betroffen.'),
    h('p', {}, h('button', { class: 'btn sec', type: 'button', onclick: async (e) => {
      const an = !d.automatik;
      if (an && !confirm('Wirklich volle Automatik einschalten? Automatische Mails gehen dann ohne deine Freigabe an Kunden und Leads.')) return;
      e.target.disabled = true;
      try { await api('/api/admin/mail-ausgang/modus', { method: 'PUT', body: { automatik: an } }); toast(an ? 'Automatik ist an.' : 'Automatik ist aus: Mails warten auf deine Freigabe.', 'ok'); neuLaden(); } catch (x) { melde(meld, x.message); e.target.disabled = false; }
    } }, d.automatik ? 'Automatik ausschalten' : 'Volle Automatik einschalten')), meld);

  const karte = (m) => {
    const betreff = h('input', { value: m.betreff, maxlength: 250, 'aria-label': 'Betreff' });
    const text = h('textarea', { rows: 10, 'aria-label': 'Text der Mail', style: 'width:100%;font:inherit' }, m.text);
    const box = h('div', { 'aria-live': 'polite' });
    const aktion = (name, f) => async (e) => { e.target.disabled = true; try { await f(); } catch (x) { melde(box, x.message); e.target.disabled = false; } };
    return h('article', { class: 'card', 'aria-label': m.betreff },
      h('p', { class: 'small muted' }, h('span', { class: 'pill ' + (m.unklar ? 'warn' : '') }, m.unklar ? 'Versand unklar' : m.laeuft ? 'Versand läuft' : 'wartet auf Freigabe'), ' ', m.quelle_text || m.art, ' · ', zeit(m.erstellt_am)),
      h('p', {}, h('b', {}, 'An: '), m.an, m.wer ? [' (', h('a', { href: m.kunden_id ? '#kunde/' + m.kunden_id : '#lead/' + m.lead_id }, m.wer), ')'] : ''),
      h('label', { class: 'small' }, 'Betreff', betreff), h('label', { class: 'small' }, 'Text', text),
      (m.anhaenge || []).length ? h('div', { class: 'small' }, h('b', {}, 'Anhänge (' + m.anhaenge.length + '):'),
        h('ul', { style: 'margin:4px 0 8px;padding-left:18px' }, m.anhaenge.map(a => h('li', {}, h('a', { href: '/api/admin/mail-ausgang/' + m.id + '/anhang/' + a.index, target: '_blank', rel: 'noopener' }, a.name), ' (' + (a.typ.split('/')[1] || a.typ) + ', ' + Math.max(1, Math.round(a.groesse / 1024)) + ' KB)')))) : h('p', { class: 'small muted' }, 'Kein Anhang.'),
      m.laeuft ? h('p', { class: 'pill warn', role: 'status' }, 'Versand läuft gerade …') : '',
      m.unklar ? h('div', { class: 'card', role: 'alert', style: 'border:2px solid #b45309' },
        h('p', {}, h('b', {}, 'Versand unklar. '), 'Der Versand wurde unterbrochen. Die Mail kann angekommen sein oder nicht. Bitte im Postausgang prüfen und dann entscheiden:'),
        h('p', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
          h('button', { class: 'btn sec', type: 'button', onclick: aktion('angekommen', async () => { if (!confirm('Die Mail ist angekommen? Sie gilt dann als versendet.')) throw new Error('Nicht geändert.'); await api('/api/admin/mail-ausgang/' + m.id + '/unklar-klaeren', { method: 'POST', body: { entscheidung: 'angekommen', bestaetigt: true } }); toast('Als versendet markiert.', 'ok'); neuLaden(); }) }, 'Ist angekommen'),
          h('button', { class: 'btn sec', type: 'button', onclick: aktion('nicht_angekommen', async () => { if (!confirm('Die Mail ist nicht angekommen? Sie wartet danach wieder auf deine Freigabe.')) throw new Error('Nicht geändert.'); await api('/api/admin/mail-ausgang/' + m.id + '/unklar-klaeren', { method: 'POST', body: { entscheidung: 'nicht_angekommen', bestaetigt: true } }); toast('Wartet wieder auf Freigabe.', 'ok'); neuLaden(); }) }, 'Ist nicht angekommen'))) : '',
      h('details', {}, h('summary', {}, 'Verlauf'), h('div', { class: 'small', 'aria-live': 'polite', ontoggle: async (e) => { if (!e.target.open || e.target.dataset.geladen) return; e.target.dataset.geladen = '1'; try { const dd = await api('/api/admin/mail-ausgang/' + m.id); const z = e.target.querySelector('div'); z.textContent = ''; (dd.historie || []).length ? dd.historie.forEach(x => z.append(h('p', { style: 'margin:2px 0' }, zeit(x.zeit) + ' · ' + x.von + ' · ' + x.aktion + (x.notiz ? ' (' + x.notiz + ')' : '')))) : z.append('Noch keine Einträge.'); } catch (x) { e.target.querySelector('div').textContent = 'Verlauf konnte nicht geladen werden.'; } } }, 'Wird beim Öffnen geladen.')),
      m.laeuft ? '' : h('p', { class: 'row', style: 'gap:8px;flex-wrap:wrap' },
        m.unklar ? '' : h('button', { class: 'btn', type: 'button', onclick: aktion('senden', async () => {
          if (betreff.value !== m.betreff || text.value !== m.text) await api('/api/admin/mail-ausgang/' + m.id, { method: 'PUT', body: { betreff: betreff.value, text: text.value } });
          await api('/api/admin/mail-ausgang/' + m.id + '/senden', { method: 'POST', body: {} }); toast('Mail gesendet.', 'ok'); neuLaden();
        }) }, 'Senden'),
        m.unklar ? '' : h('button', { class: 'btn sec', type: 'button', onclick: aktion('speichern', async () => { await api('/api/admin/mail-ausgang/' + m.id, { method: 'PUT', body: { betreff: betreff.value, text: text.value } }); melde(box, 'Änderung gespeichert.', 'ok'); }) }, 'Änderung speichern'),
        m.unklar ? '' : h('button', { class: 'btn danger', type: 'button', onclick: aktion('verwerfen', async () => { if (!confirm('Diese Mail verwerfen? Sie wird nicht gesendet.')) throw new Error('Nicht verworfen.'); await api('/api/admin/mail-ausgang/' + m.id + '/verwerfen', { method: 'POST' }); toast('Mail verworfen.', 'ok'); neuLaden(); }) }, 'Verwerfen')),
      m.fehler ? h('p', { class: 'small', role: 'alert' }, 'Letzter Versuch fehlgeschlagen: ' + m.fehler) : '', box);
  };

  return h('div', { class: 'stack' }, kopf('Mail-Freigabe', h('span', { class: 'pill ' + (d.wartend.length ? 'warn' : 'ok') }, d.wartend.length ? d.wartend.length + ' warten' : 'nichts offen')),
    modusKarte,
    h('div', { class: 'card' }, h('h2', {}, 'Automatisch verschickt (letzte 7 Tage)'),
      auto.jobs.length ? [h('p', { class: 'small' }, auto.gesamt + ' Mails von allein an Kunden und Leads' + (auto.fehler ? ', davon ' + auto.fehler + ' nicht zugestellt' : '') + '.'),
        h('ul', { class: 'small', style: 'list-style:none;padding:0;margin:0' }, auto.jobs.map(j => h('li', { style: 'padding:3px 0' }, j.text + ': ' + j.gesendet + (j.fehler ? ' (' + j.fehler + ' Fehler)' : '') + ' · zuletzt ' + zeit(j.zuletzt)))),
        h('details', {}, h('summary', {}, 'Einzelne Mails ansehen'), h('ul', { class: 'small', style: 'list-style:none;padding:0;margin:6px 0 0' }, auto.mails.map(m => h('li', { style: 'padding:3px 0' }, zeit(m.zeit) + ' · ' + m.quelle_text + ' · an ' + m.an + (m.wer ? ' (' + m.wer + ')' : '') + ' · ' + m.betreff + (m.ok ? '' : ' · FEHLER: ' + (m.fehler || ''))))))]
        : h('p', { class: 'small muted' }, 'In den letzten 7 Tagen hat das Portal nichts von allein verschickt.')),
    d.wartend.length ? d.wartend.map(karte) : h('div', { class: 'card' }, h('p', {}, 'Keine Mail wartet auf deine Freigabe.')),
    d.erledigt.length ? h('div', { class: 'card' }, h('h2', {}, 'Zuletzt entschieden'),
      h('ul', { class: 'small', style: 'list-style:none;padding:0;margin:0' }, d.erledigt.map(m => h('li', { style: 'padding:4px 0' },
        h('span', { class: 'pill ' + (m.status === 'gesendet' ? 'ok' : '') }, { gesendet: 'versendet', verworfen: 'verworfen', hinfaellig: 'überholt, nicht versendet' }[m.status] || m.status), m.status === 'hinfaellig' && m.fehler ? ' (' + m.fehler + ')' : '', ' ', m.betreff, ' · an ', m.an, ' · ', zeit(m.entschieden_am), m.entschieden_von ? ' · ' + m.entschieden_von : '')))) : '');
};
