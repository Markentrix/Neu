// „Wissen für die KI“: Der Inhaber pflegt, was die KI über Markentrix weiß. Es fließt in den Gesprächsleitfaden (Lead) und in die Closer-Leitfäden ein.
import { h, api, melde } from '../common.js';

const FELDER = [
  ['ueber', 'Über Markentrix', 'Wer ihr seid, was euch ausmacht, warum Betriebe euch wählen (nur Wahres, keine erfundenen Zahlen).', 6, 2500],
  ['leistungen', 'Leistungen und Pakete (ohne Preise)', 'Was ihr anbietet, in euren Worten, mit Nutzen für den Betrieb. Eine Leistung pro Zeile.', 7, 3000],
  ['referenzen', 'Referenzen, die genannt werden dürfen', 'Nur Kunden, die zugestimmt haben, mit dem, was ihr belegen könnt.', 4, 1500],
  ['ton', 'So klingt Markentrix', 'Zum Beispiel: freundlich, ehrlich, kein Verkäuferdeutsch, kurze Sätze, Sie-Form.', 3, 600],
  ['termin', 'So schlagt ihr einen Termin vor', 'Euer Satz am Ende des Anrufs, zum Beispiel: „Ich schlage ein kurzes Gespräch von 15 Minuten vor, dienstags oder donnerstags.“', 3, 500],
  ['tabus', 'Das wird nie gesagt oder versprochen', 'Zum Beispiel: keine Preise am Telefon, keine Platz-1-Garantie, keine Aussagen über Mitbewerber.', 4, 1000],
];
const BEISPIELE = [
  ['Wir haben schon eine Website.', 'Das ist gut, dann gibt es schon eine Grundlage. Ich schaue nur, ob die Seite Ihnen auch Anfragen bringt und ob keine Anfrage untergeht. Wer pflegt Ihre Seite aktuell?'],
  ['Dafür habe ich keine Zeit.', 'Das verstehe ich, deshalb halte ich es kurz: Es geht um 15 Minuten, und danach wissen Sie, ob es für Sie überhaupt Sinn hat. Wann passt es Ihnen in dieser Woche am ehesten?'],
  ['Das ist mir zu teuer.', 'Preise nenne ich am Telefon bewusst nicht, weil sie von Ihrem Bedarf abhängen. Lassen Sie uns kurz klären, was für Sie überhaupt sinnvoll wäre. Wenn es sich nicht lohnt, sagen wir das ehrlich.'],
  ['Das macht mein Neffe oder ein Bekannter.', 'Das ist völlig in Ordnung. Ich möchte nichts ersetzen, sondern prüfen, ob Anfragen und Termine bei Ihnen automatisch und schnell beantwortet werden. Wie läuft das aktuell, wenn abends jemand anfragt?'],
  ['Wir haben genug Aufträge.', 'Das freut mich. Es geht auch nicht darum, mehr zu arbeiten, sondern dass keine Anfrage verloren geht und Sie weniger Zeit am Telefon und im Postfach verbringen. Wie viel Zeit geht dafür aktuell drauf?'],
  ['Schicken Sie mir etwas per Mail.', 'Gern. Damit es für Sie passt und nicht allgemein bleibt, wäre ein kurzes Gespräch besser, dann schicke ich Ihnen genau das, was zu Ihrem Betrieb passt. Welche Mailadresse und welcher Tag wäre gut?'],
  ['KI ist nichts für uns.', 'Verstehe ich. Es geht auch nicht um Technik, sondern um Ergebnis: Anfragen werden schneller beantwortet, Termine gebucht. Sie entscheiden, was automatisch läuft. Darf ich Ihnen das in 15 Minuten zeigen?'],
  ['Ich muss erst mit meinem Partner sprechen.', 'Das ist sinnvoll. Wollen wir das Gespräch gleich zu zweit machen, damit Sie nichts weitergeben müssen? Wann passt es Ihnen beiden?'],
];

export async function wissenKarte() {
  const d = await api('/api/admin/einstellungen/wissen'), m = h('div');
  const felder = {};
  const zeilen = h('div', { class: 'stack' });
  const zeile = (e = { einwand: '', antwort: '' }) => {
    const a = h('input', { type: 'text', value: e.einwand, maxlength: 200, placeholder: 'Was der Betrieb sagt', 'aria-label': 'Einwand' });
    const b = h('textarea', { rows: 3, maxlength: 800, placeholder: 'Was ihr darauf antwortet (wörtlich, wie am Telefon)', 'aria-label': 'Eure Antwort' }, e.antwort);
    const z = h('div', { class: 'card', style: 'padding:10px 12px' }, a, b, h('p', {}, h('button', { type: 'button', class: 'btn sec small', onclick: () => z.remove() }, 'Entfernen')));
    z._lesen = () => ({ einwand: a.value.trim(), antwort: b.value.trim() });
    return z;
  };
  d.einwaende.forEach(e => zeilen.append(zeile(e)));
  const bild = FELDER.map(([k, titel, hinweis, rows, max]) => {
    const t = h('textarea', { rows, maxlength: max, id: 'wissen-' + k }, d[k]); felder[k] = t;
    return h('div', {}, h('label', { for: 'wissen-' + k }, titel), h('p', { class: 'small muted', style: 'margin:0 0 4px' }, hinweis), t);
  });
  const speichern = async () => {
    const o = Object.fromEntries(Object.entries(felder).map(([k, t]) => [k, t.value]));
    o.einwaende = [...zeilen.children].map(z => z._lesen()).filter(e => e.einwand || e.antwort);
    try { await api('/api/admin/einstellungen/wissen', { method: 'PUT', body: o }); melde(m, 'Gespeichert. Der nächste KI-Leitfaden nutzt dieses Wissen.', 'ok'); } catch (x) { melde(m, x.message); }
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Wissen für die KI'),
    h('p', { class: 'small muted' }, 'Hier bringst du der KI bei, wie Markentrix klingt und was ihr verkauft. Die Gesprächsleitfäden (Lead und Closer) nutzen genau diese Texte und deine Antworten auf Einwände. Je konkreter, desto besser. Nichts hier wird an Kunden gezeigt.'),
    m, ...bild,
    h('h3', {}, 'Deine Antworten auf Einwände'),
    h('p', { class: 'small muted' }, 'Die KI übernimmt diese Antworten möglichst wörtlich, wenn der Einwand zum Betrieb passt (bis zu 20).'),
    zeilen,
    h('p', { class: 'row' },
      h('button', { type: 'button', class: 'btn sec small', onclick: () => { if (zeilen.children.length < 20) zeilen.append(zeile()); } }, '+ Einwand hinzufügen'),
      h('button', { type: 'button', class: 'btn sec small', title: 'Fügt acht Vorschläge ein, die du überarbeiten solltest', onclick: () => { for (const [e, a] of BEISPIELE) if (zeilen.children.length < 20) zeilen.append(zeile({ einwand: e, antwort: a })); } }, 'Beispiele einfügen (zum Überarbeiten)')),
    h('p', {}, h('button', { type: 'button', class: 'btn', onclick: speichern }, 'Speichern')));
}
