// Demo-Konten: Demo-Kunde und Demo-Vertriebler mit Beispieldaten zum Ansehen, Üben und Schulen. Alles ist mit „DEMO –“ gekennzeichnet.
import { h, api, melde } from '../common.js';
import { ansichtKnopf } from './ansicht.js';

export async function demoKarte() {
  const m = h('div'), inhalt = h('div'), karte = h('div', { class: 'card' }, h('h2', {}, 'Demo-Konten'), inhalt);
  const zeichne = async () => {
    const s = await api('/api/admin/demo');
    inhalt.replaceChildren(
      h('p', { class: 'small muted' }, 'Ein Demo-Kunde (alle Module, Anfragen, Termine, Aufgaben) und ein Demo-Vertriebler mit acht Leads in allen Phasen. Du kannst sie mit „Ansehen als“ so öffnen, wie ein echter Kunde bzw. Vertriebler sie sieht. Es gibt keine Anmeldedaten, nichts wird abgerechnet, alles ist mit „DEMO –“ gekennzeichnet.'),
      m,
      s.vorhanden
        ? h('div', { class: 'row' }, s.kunden_id ? ansichtKnopf({ kunden_id: s.kunden_id }, '👁 Demo-Kunde ansehen') : null, s.vertriebspartner_id ? ansichtKnopf({ vertriebspartner_id: s.vertriebspartner_id }, '👁 Demo-Vertriebler ansehen') : null,
          h('button', { type: 'button', class: 'btn bad small', onclick: async () => { if (!confirm('Alle Demo-Daten (Kunde, Vertriebler, Leads) entfernen?')) return; try { await api('/api/admin/demo', { method: 'DELETE' }); melde(m, 'Demo-Daten entfernt.', 'ok'); await zeichne(); } catch (x) { melde(m, x.message); } } }, 'Demo-Daten entfernen'))
        : h('p', {}, h('button', { type: 'button', class: 'btn', onclick: async () => { try { await api('/api/admin/demo', { method: 'POST' }); await zeichne(); melde(m, 'Demo-Daten angelegt.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Demo-Daten anlegen')));
  };
  await zeichne();
  return karte;
}
