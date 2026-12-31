import { h, api, melde } from '../common.js';

/** Einstellungen: Übergabe Setter → Closer ein- oder ausschalten (Standard aus, weil sie die Provisionsaufteilung berührt). */
export async function uebergabeKarte() {
  const ca = await api('/api/admin/einstellungen/closer-angebote'), cam = h('div'), caa = h('input', { type: 'checkbox', id: 'ca-an', checked: ca.aktiv });
  const d = await api('/api/admin/einstellungen/uebergabe'), v = await api('/api/admin/einstellungen/closer-verteilung'), m = h('div'), an = h('input', { type: 'checkbox', id: 'ue-an', checked: d.aktiv });
  const vm = h('div'), va = h('input', { type: 'checkbox', id: 'cv-an', checked: v.aktiv }), vs = h('input', { type: 'number', min: 1, max: 48, value: v.stunden, id: 'cv-std', style: 'width:90px', 'aria-label': 'Stunden bis zur Neuverteilung' }), vd = h('input', { type: 'number', min: 1, max: 24, value: v.stunden_dringend, id: 'cv-dr', style: 'width:90px', 'aria-label': 'Stunden bei Gespräch in unter 24 Stunden' }), vg = h('input', { type: 'checkbox', id: 'cv-gew', checked: v.gewichtet });
  return h('div', { class: 'card' }, h('h2', {}, 'Übergabe an Closer'),
    h('p', { class: 'small muted' }, 'Wenn eingeschaltet, können Setter einen eigenen Lead mit Zusammenfassung an einen Closer übergeben. Der Closer wird im Lead eingetragen und benachrichtigt. Das beeinflusst die Provisionsaufteilung nach den Regeln, deshalb ist die Funktion standardmäßig aus.'), m,
    h('p', {}, h('label', {}, an, ' Übergabe erlauben')),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/einstellungen/uebergabe', { method: 'PUT', body: { aktiv: an.checked } }); melde(m, 'Gespeichert.', 'ok'); } catch (x) { melde(m, x.message); } } }, 'Speichern')),
    h('hr'), h('h3', {}, 'Closer erstellen Angebote selbst'),
    h('p', { class: 'small muted' }, 'Wenn eingeschaltet, kann der Closer eines Leads Angebote aus dem Katalog selbst erstellen und senden. Es sind nur Pakete mit festem Preis möglich, Preise lassen sich nicht ändern. Alles andere läuft weiter über die Angebotsanfrage. Standardmäßig aus, weil es Preise betrifft.'), cam,
    h('p', {}, h('label', {}, caa, ' Closer dürfen Katalog-Angebote selbst senden')),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/einstellungen/closer-angebote', { method: 'PUT', body: { aktiv: caa.checked } }); melde(cam, 'Gespeichert.', 'ok'); } catch (x) { melde(cam, x.message); } } }, 'Speichern')),
    h('hr'), h('h3', {}, 'Automatische Neuverteilung'),
    h('p', { class: 'small muted' }, 'Reagiert ein Closer nicht (er öffnet die Übergabe nicht), lehnt er ab oder ist er abwesend, geht der Lead mit dem Gespräch an den nächsten freien Closer. Gezählt werden nur Stunden zwischen 8 und 20 Uhr. Das entscheidet, wer die Closer-Provision bekommt, deshalb ist es standardmäßig aus. Der Knopf „Kann ich nicht übernehmen“ funktioniert auch bei ausgeschalteter Verteilung: Dann bekommst du eine Aufgabe.'), vm,
    h('p', {}, h('label', {}, va, ' Automatisch neu verteilen')),
    h('div', { class: 'row', style: 'gap:8px;align-items:center;flex-wrap:wrap' }, h('label', { style: 'margin:0' }, 'Nach'), vs, h('span', {}, 'Stunden ohne Reaktion, bei Gespräch in unter 24 Stunden nach'), vd, h('span', {}, 'Stunden.')),
    h('p', {}, h('label', {}, vg, ' Nach Abschlussquote gewichten'), h('span', { class: 'small muted', style: 'display:block' }, 'Wer in den letzten 12 Monaten häufiger abgeschlossen hat, bekommt bei der Neuverteilung etwas mehr Leads. Bei weniger als 5 entschiedenen Leads zählt neutral. Das beeinflusst, wer Closer-Provision bekommt, deshalb standardmäßig aus.')),
    h('p', {}, h('button', { class: 'btn', onclick: async () => { try { await api('/api/admin/einstellungen/closer-verteilung', { method: 'PUT', body: { aktiv: va.checked, stunden: Number(vs.value), stunden_dringend: Number(vd.value), gewichtet: vg.checked } }); melde(vm, 'Gespeichert.', 'ok'); } catch (x) { melde(vm, x.message); } } }, 'Neuverteilung speichern')));
}
