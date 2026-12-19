import { quittungKnoepfe } from './shopquittung.js';
import { rechnungKnoepfe, rechnungKarte, importKarte } from './shoprechnung.js';
import { h, api, melde, zeit, toast, groesse, leerZustand } from '../common.js';
import { V, zeige, abschnitte } from './kern.js';

const EUR = (z) => Number(z).toLocaleString('de-DE', { style: 'currency', currency: 'EUR' });
const STATUS = { eingegangen: ['warn', 'Eingegangen'], bestaetigt: ['ok', 'Bestätigt'], bezahlt: ['ok', 'Bezahlt'], im_druck: ['ok', 'In Produktion'], versendet: ['ok', 'Versendet'], abholbereit: ['ok', 'Abholbereit'], abgeholt: ['', 'Abgeholt'], storniert: ['bad', 'Storniert'] };
const feld = (label, el, tipp) => h('div', {}, h('label', {}, label), el, tipp ? h('div', { class: 'small muted' }, tipp) : '');
const haken = (an, text) => { const c = h('input', { type: 'checkbox', checked: !!an, style: 'width:auto' }); return { c, el: h('label', { style: 'display:flex;gap:8px;align-items:center;color:inherit;font-weight:400' }, c, text) }; };
const slug = (t) => String(t).toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss').normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);
/** @param {HTMLElement} box @param {any} x */
/** Öffnet das Formular „Neuen Artikel anlegen“ (auch wenn es in einem eingeklappten Abschnitt steckt) und springt hin. */
const neuerArtikelOeffnen = () => {
  const d = /** @type {HTMLDetailsElement|null} */ (document.querySelector('[data-neu-artikel]'));
  if (!d) return;
  for (let e = /** @type {HTMLElement|null} */ (d); e; e = e.parentElement) if (e instanceof HTMLDetailsElement) e.open = true;
  d.scrollIntoView({ block: 'start' });
  const feld = d.querySelector('input'); if (feld) /** @type {HTMLElement} */ (feld).focus();
};
const fehler = (box, x) => melde(box, x && x.message ? x.message : String(x));

/** Bild für den Shop: auf 4:3 zuschneiden (1200 × 900), als WebP speichern, möglichst klein. Transparenz wird weiß. @param {File} datei */
async function alsWebp(datei) {
  const bmp = await createImageBitmap(datei);
  const B = 1200, H = 900, c = document.createElement('canvas');
  c.width = B; c.height = H;
  const ctx = c.getContext('2d');
  if (!ctx) throw new Error('Das Bild konnte nicht verarbeitet werden.');
  ctx.fillStyle = '#ffffff'; ctx.fillRect(0, 0, B, H);
  const s = Math.max(B / bmp.width, H / bmp.height), w = bmp.width * s, hh = bmp.height * s;
  ctx.drawImage(bmp, (B - w) / 2, (H - hh) / 2, w, hh);
  for (const q of [0.88, 0.78, 0.66, 0.52]) {
    const blob = await new Promise((r) => c.toBlob(r, 'image/webp', q));
    if (blob && blob.type === 'image/webp' && blob.size <= 600 * 1024) return blob;
  }
  throw new Error('Das Bild lässt sich nicht klein genug speichern. Bitte ein einfacheres Bild nehmen.');
}

V.shop = async () => {
  const d = await api('/api/kunde/shop');
  const neu = () => zeige();
  const e = d.einstellungen;
  const offen = d.bestellungen.filter((b) => ['eingegangen', 'bestaetigt', 'bezahlt', 'im_druck'].includes(b.status)).length;
  const KAT = Object.fromEntries(d.kategorien.map((k) => [k.schluessel, k.name]));

  const kopf = h('div', { class: 'card' },
    h('p', {}, 'Hier pflegen Sie die Artikel Ihres Shops und bearbeiten die Bestellungen. Ihre Website holt Artikel, Preise und Bilder automatisch von hier.'),
    d.domains.length ? h('p', { class: 'small' }, 'Aktiv für: ', d.domains.join(', ')) : h('p', { class: 'msg info' }, 'Für Sie ist noch keine Website-Adresse hinterlegt. Wir tragen sie ein, sobald Ihre Seite online ist.'),
    h('p', { class: 'small' }, h('span', { class: 'pill ' + (e.aktiv ? 'ok' : 'warn') }, e.aktiv ? 'Shop ist eingeschaltet' : 'Shop ist ausgeschaltet'), ' ',
      e.aktiv ? '' : 'Bevor Besucher etwas sehen, Artikel auf „aktiv“ stellen und unten in den Einstellungen den Shop einschalten.'),
    d.paypal_bereit ? '' : h('p', { class: 'msg info' }, 'PayPal ist noch nicht eingetragen (Website-Dienste → PayPal). Ohne PayPal.Me-Link bekommen Kundinnen und Kunden keinen Zahlknopf.'));

  // ------------------------------------------------------------ Bestellungen
  const bestellung = (b) => {
    const st = h('select', {}, Object.entries(STATUS).filter(([k]) => (k !== 'abholbereit' && k !== 'abgeholt') || b.lieferart === 'abholung').filter(([k]) => k !== 'versendet' || b.lieferart === 'versand')
      .map(([k, v]) => h('option', { value: k, selected: k === b.status }, v[1])));
    const sendung = h('input', { value: b.sendungsnummer, maxlength: 80, placeholder: 'Sendungsnummer' });
    const abholung = h('input', { value: b.abholtermin, maxlength: 120, placeholder: 'z. B. Sa, 14.11., 10 bis 12 Uhr' });
    const notiz = h('textarea', { rows: 2, maxlength: 1000, placeholder: 'Interne Notiz (nur für Sie sichtbar)' }, b.notiz);
    const mail = haken(true, 'Kundin bzw. Kunden per Mail über den neuen Status informieren');
    const m = h('div');
    const speichern = async () => {
      try {
        const r = await api('/api/kunde/shop/bestellungen/' + b.id, { method: 'PUT', body: { status: st.value, sendungsnummer: sendung.value, abholtermin: abholung.value, notiz: notiz.value, mail: mail.c.checked } });
        toast(r.mail ? 'Gespeichert, Mail ist raus.' : 'Gespeichert.', 'ok'); neu();
      } catch (x) { fehler(m, x); }
    };
    const a = b.adresse;
    return h('details', { class: 'hilfe', open: b.status === 'eingegangen' },
      h('summary', {}, b.ref + ' · ' + b.name + ' · ' + EUR(b.zu_zahlen) + ' · ', h('span', { class: 'pill ' + STATUS[b.status][0] }, STATUS[b.status][1])),
      h('div', { style: 'margin-top:8px' },
        h('p', { class: 'small muted' }, zeit(b.erstellt_am) + ' · ' + b.email + (b.telefon ? ' · ' + b.telefon : '')),
        h('ul', {}, b.positionen.map((p) => h('li', {}, p.menge + ' × ' + p.name + (p.variante ? ' – ' + p.variante : '') + (p.farbe ? ' (' + p.farbe + ')' : '') + (p.text ? ', Wunschtext: „' + p.text + '“' : '') + ' · ' + EUR(p.einzelpreis * p.menge)))),
        h('p', { class: 'small' }, 'Zwischensumme ' + EUR(b.zwischensumme) + ' · Versand ' + EUR(b.versand) + ' · ', h('b', {}, 'Gesamt ' + EUR(b.summe))),
        b.rabatt > 0 ? h('p', { class: 'small' }, 'Rabattcode ' + b.rabatt_code + ': −' + EUR(b.rabatt)) : '',
        b.gutschein > 0 ? h('p', { class: 'small' }, 'Gutschein ' + b.gutschein_code + ': −' + EUR(b.gutschein) + ' · ', h('b', {}, 'zu zahlen ' + EUR(b.zu_zahlen))) : '',
        h('p', { class: 'small' }, b.lieferart === 'abholung' ? 'Abholung' : 'Versand an: ' + (a ? a.strasse + ', ' + a.plz + ' ' + a.ort + (a.land && a.land !== 'DE' ? ', ' + a.land : '') : ''), ' · Zahlung: ' + (b.zahlungsart === 'paypal' ? 'PayPal' : 'bei Abholung')),
        b.anmerkung ? h('p', { class: 'small' }, 'Anmerkung der Kundschaft: ' + b.anmerkung) : '',
        h('div', { class: 'form2' }, feld('Status', st), b.lieferart === 'versand' ? feld('Sendungsnummer', sendung) : feld('Abholtermin', abholung)), notiz, mail.el, m,
        h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichern }, 'Speichern'),
          h('a', { class: 'btn sec', href: 'mailto:' + b.email + '?subject=' + encodeURIComponent('Ihre Bestellung ' + b.ref) }, 'Mail schreiben'), ...quittungKnoepfe(b, m), ...rechnungKnoepfe(b, m, d.rechnung.re_aktiv, neu))));
  };
  const bestellungen = h('div', { class: 'card' }, h('h2', {}, 'Bestellungen' + (offen ? ' (' + offen + ' offen)' : '')),
    d.bestellungen.length ? d.bestellungen.map(bestellung) : h('p', { class: 'muted' }, 'Noch keine Bestellung. Sobald jemand im Shop bestellt, erscheint sie hier und Sie bekommen eine E-Mail.'),
    h('p', { class: 'small muted' }, 'Bei einer neuen Bestellung bekommen Sie eine Meldung und eine Mail. Zahlung per PayPal prüfen Sie selbst in Ihrem PayPal-Konto und stellen die Bestellung dann auf „Bezahlt“. Ist alles mit einem Gutschein bezahlt, steht sie schon auf „Bezahlt“. Storniert ein Betrieb eine Bestellung, bekommt ein eingelöster Gutschein sein Guthaben zurück.'));

  // ------------------------------------------------------------ Artikel
  const artikel = (p) => {
    const m = h('div');
    const name = h('input', { value: p ? p.name : '', maxlength: 120 });
    const schl = h('input', { value: p ? p.schluessel : '', maxlength: 60, disabled: !!p, placeholder: 'wird aus dem Namen gebildet' });
    const preis = h('input', { type: 'number', min: '0', step: '0.01', value: p ? String(p.preis) : '' });
    const kat = h('select', {}, h('option', { value: '' }, '(keine)'), d.kategorien.map((k) => h('option', { value: k.schluessel, selected: !!p && p.kategorie === k.schluessel }, k.name)));
    const kurz = h('input', { value: p ? p.kurz : '', maxlength: 400 });
    const lang = h('textarea', { rows: 4, maxlength: 4000 }, p ? p.lang : '');
    const material = h('input', { value: p ? p.material : '', maxlength: 120 }), masse = h('input', { value: p ? p.masse : '', maxlength: 120 }), gewicht = h('input', { value: p ? p.gewicht : '', maxlength: 60 });
    const fs = d.farben.map((f) => ({ f, c: h('input', { type: 'checkbox', checked: !!p && p.farben.includes(f.schluessel), style: 'width:auto' }) }));
    const tags = h('input', { value: p ? p.tags.join(', ') : '', placeholder: 'neu, bestseller' });
    const verw = h('input', { value: p ? p.verwandt.join(', ') : '', placeholder: 'Kurznamen anderer Artikel, durch Komma' });
    const pers = haken(p && p.personalisierbar, 'mit Wunschtext (Kundschaft tippt einen Text ein)');
    const tlabel = h('input', { value: p ? p.textlabel : '', maxlength: 80, placeholder: 'Wunschtext' }), tmax = h('input', { type: 'number', min: '0', max: '200', value: p ? String(p.textmax || 20) : '20' });
    const sort = h('input', { type: 'number', min: '0', value: p ? String(p.sort) : '100' });
    const bestand = h('input', { type: 'number', min: '0', max: '1000000', step: '1', value: p && p.bestand != null ? String(p.bestand) : '', placeholder: 'leer = unbegrenzt' });
    const lieferzeit = h('input', { value: p ? p.lieferzeit || '' : '', maxlength: 120, placeholder: 'leer = Lieferzeit aus den Einstellungen' });
    const aktiv = haken(p && p.aktiv, 'aktiv (auf der Website sichtbar). Ohne Haken ist der Artikel ein Entwurf.');
    const aPreis = h('input', { type: 'number', min: '0', step: '0.01', value: p && p.aktion_preis != null ? String(p.aktion_preis) : '', placeholder: 'leer = keine Aktion' });
    const aVorher = h('input', { type: 'number', min: '0', step: '0.01', value: p && p.aktion_vorher != null ? String(p.aktion_vorher) : '', placeholder: 'leer = kein Streichpreis' });
    const aBis = h('input', { type: 'date', value: p && p.aktion_bis ? p.aktion_bis : '' });
    // Varianten (Größe, Ausführung …): eigener Preis und eigener Bestand je Variante
    const vZeilen = [];
    const vBox = h('div');
    const vZeile = (v) => {
      const z = { id: v ? v.id : '', name: h('input', { value: v ? v.name : '', maxlength: 60, placeholder: 'z. B. Groß (30 cm)', 'aria-label': 'Name der Variante' }),
        preis: h('input', { type: 'number', min: '0', step: '0.01', value: v && v.preis != null ? String(v.preis) : '', placeholder: 'Artikelpreis', style: 'width:110px', 'aria-label': 'Preis der Variante' }),
        bestand: h('input', { type: 'number', min: '0', step: '1', value: v && v.bestand != null ? String(v.bestand) : '', placeholder: 'unbegrenzt', style: 'width:110px', 'aria-label': 'Bestand der Variante' }) };
      z.el = h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center;margin:4px 0' }, z.name, z.preis, z.bestand,
        h('button', { class: 'btn sec small', type: 'button', onclick: () => { vZeilen.splice(vZeilen.indexOf(z), 1); z.el.remove(); } }, 'Entfernen'));
      vZeilen.push(z); vBox.append(z.el);
    };
    (p ? p.varianten : []).forEach(vZeile);
    const varianten = h('div', {}, h('label', {}, 'Varianten (z. B. Größen)'),
      h('div', { class: 'small muted' }, 'Pro Zeile: Name, eigener Preis (leer = Preis des Artikels) und eigener Bestand (leer = unbegrenzt). Mit Varianten wählt die Kundschaft eine aus; der Bestand des Artikels gilt dann nicht mehr.'),
      vBox, h('button', { class: 'btn sec small', type: 'button', onclick: () => vZeile(null) }, '+ Variante'));
    const body = () => ({ name: name.value, schluessel: schl.value, kategorie: kat.value || null, preis: Number(String(preis.value).replace(',', '.')) || 0, kurz: kurz.value, lang: lang.value, material: material.value,
      masse: masse.value, gewicht: gewicht.value, farben: fs.filter((x) => x.c.checked).map((x) => x.f.schluessel), tags: tags.value.split(',').map((x) => x.trim()).filter(Boolean),
      verwandt: verw.value.split(',').map((x) => x.trim()).filter(Boolean), personalisierbar: pers.c.checked, textlabel: tlabel.value, textmax: Number(tmax.value) || 0, sort: Number(sort.value) || 100, aktiv: aktiv.c.checked,
      bestand: String(bestand.value).trim() === '' ? null : Math.max(0, Math.floor(Number(bestand.value) || 0)), lieferzeit: lieferzeit.value,
      varianten: vZeilen.filter((z) => z.name.value.trim()).map((z) => ({ id: z.id, name: z.name.value, preis: z.preis.value === '' ? null : Number(String(z.preis.value).replace(',', '.')),
        bestand: z.bestand.value === '' ? null : Math.max(0, Math.floor(Number(z.bestand.value) || 0)) })),
      aktion_preis: aPreis.value === '' ? null : Number(String(aPreis.value).replace(',', '.')), aktion_vorher: aVorher.value === '' ? null : Number(String(aVorher.value).replace(',', '.')), aktion_bis: aBis.value || null });
    const kopieren = async () => { try { await api('/api/kunde/shop/produkte/' + p.id + '/kopie', { method: 'POST' }); toast('Kopie als Entwurf angelegt.', 'ok'); neu(); } catch (x) { fehler(m, x); } };
    const speichern = async () => {
      if (!name.value.trim()) { melde(m, 'Bitte einen Namen angeben.'); return; }
      try { await api('/api/kunde/shop/produkte' + (p ? '/' + p.id : ''), { method: p ? 'PUT' : 'POST', body: body() }); toast(p ? 'Gespeichert.' : 'Artikel angelegt.', 'ok', p ? undefined : { text: 'Weiteren anlegen', fn: neuerArtikelOeffnen }); neu(); } catch (x) { fehler(m, x); }
    };
    const weg = async () => { if (!p || !confirm('„' + p.name + '“ samt Bildern löschen? Bestellungen bleiben erhalten.')) return; try { await api('/api/kunde/shop/produkte/' + p.id, { method: 'DELETE' }); neu(); } catch (x) { fehler(m, x); } };
    // Bilder (nur bei bestehendem Artikel)
    const bm = h('div');
    const hoch = h('input', { type: 'file', accept: 'image/*', multiple: true });
    const hochladen = async () => {
      if (!p || !hoch.files || !hoch.files.length) { melde(bm, 'Bitte zuerst ein Bild wählen.'); return; }
      try {
        for (const datei of Array.from(hoch.files)) {
          const blob = await alsWebp(datei);
          await api('/api/kunde/shop/produkte/' + p.id + '/bilder?alt=' + encodeURIComponent(name.value), { method: 'POST', body: blob });
        }
        toast('Bild gespeichert.', 'ok'); neu();
      } catch (x) { fehler(bm, x); }
    };
    const bilder = p ? h('div', {},
      h('h4', {}, 'Bilder (das erste ist das Hauptbild)'),
      h('div', { class: 'row', style: 'gap:10px;flex-wrap:wrap' }, p.bilder.map((b) => {
        const alt = h('input', { value: b.alt, maxlength: 200, placeholder: 'Bildbeschreibung', style: 'width:160px' });
        return h('div', { style: 'width:170px' }, h('img', { src: '/api/kunde/shop/bilder/' + b.id, alt: b.alt, loading: 'lazy', style: 'width:100%;border-radius:8px;display:block' }), alt,
          h('div', { class: 'row', style: 'gap:6px' },
            h('button', { class: 'btn sec small', onclick: async () => { try { await api('/api/kunde/shop/bilder/' + b.id, { method: 'PUT', body: { alt: alt.value, sort: 100 } }); toast('Gespeichert.', 'ok'); } catch (x) { fehler(bm, x); } } }, 'Text'),
            h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('Bild löschen?')) return; try { await api('/api/kunde/shop/bilder/' + b.id, { method: 'DELETE' }); neu(); } catch (x) { fehler(bm, x); } } }, 'Löschen')));
      })),
      h('div', { class: 'row', style: 'gap:8px;margin-top:8px;flex-wrap:wrap' }, hoch, h('button', { class: 'btn sec', onclick: hochladen }, 'Bild hochladen')),
      h('p', { class: 'small muted' }, 'Das Bild wird automatisch auf 4:3 zugeschnitten und als WebP gespeichert. Höchstens 8 Bilder je Artikel.'), bm) : h('p', { class: 'small muted' }, 'Bilder können Sie hochladen, sobald der Artikel einmal gespeichert ist.');
    return h('details', { class: 'hilfe', open: !p, 'data-neu-artikel': p ? undefined : '1' },
      h('summary', {}, p ? p.name + ' · ' + EUR(p.preis) + (p.kategorie && KAT[p.kategorie] ? ' · ' + KAT[p.kategorie] : '') + (p.varianten.length ? ' · ' + p.varianten.length + ' Varianten' : p.bestand === 0 ? ' · ausverkauft' : p.bestand != null ? ' · Bestand ' + p.bestand : '') + (p.aktion_laeuft ? ' · Aktion ' + EUR(p.aktion_preis) : '') + (p.aktiv ? '' : ' (Entwurf)') : '+ Neuen Artikel anlegen'),
      h('div', { style: 'margin-top:8px' },
        h('div', { class: 'form2' }, feld('Name', name), feld('Preis in Euro (Endpreis)', preis), feld('Kategorie', kat), feld('Kurzname für die Website', schl, p ? 'Lässt sich nicht mehr ändern.' : 'Nur Kleinbuchstaben, Ziffern, Bindestrich.'),
          feld('Material', material), feld('Maße', masse), feld('Gewicht', gewicht), feld('Reihenfolge (kleinere zuerst)', sort),
          feld('Bestand (Stück auf Lager)', bestand, 'Leer = unbegrenzt. Bei 0 steht der Artikel als „ausverkauft“ im Shop. Jede Bestellung zählt herunter, eine Stornierung bucht zurück.'),
          feld('Lieferzeit dieses Artikels', lieferzeit, 'Zum Beispiel „2 bis 3 Werktage“. Leer = die Lieferzeit aus den Shop-Einstellungen.')),
        varianten,
        h('div', { class: 'form2' }, feld('Aktionspreis (Euro)', aPreis, 'Gilt anstelle des Preises, bis das Enddatum vorbei ist.'), feld('Aktion bis (inklusive)', aBis, 'Leer = bis Sie den Aktionspreis wieder löschen.'),
          feld('Früherer Preis (Streichpreis)', aVorher, 'Nur eintragen, wenn es der niedrigste Preis der letzten 30 Tage war (Preisangabenverordnung).')),
        feld('Kurztext (Kachel im Shop)', kurz), feld('Langtext (Artikelseite)', lang),
        d.farben.length ? h('div', {}, h('label', {}, 'Farben (die erste ist die Vorauswahl)'), h('div', { class: 'row', style: 'gap:10px;flex-wrap:wrap' }, fs.map((x) => h('label', { style: 'display:flex;gap:4px;align-items:center;color:inherit;font-weight:400' }, x.c, h('span', { style: 'display:inline-block;width:14px;height:14px;border-radius:50%;border:1px solid #8884;background:' + x.f.hex }), x.f.name)))) : h('p', { class: 'small muted' }, 'Farben legen Sie weiter unten unter „Farben und Kategorien“ an.'),
        h('div', { class: 'form2' }, feld('Kennzeichen (Tags)', tags, 'z. B. neu, bestseller'), feld('Oft zusammen bestellt mit', verw)),
        pers.el, h('div', { class: 'form2' }, feld('Beschriftung des Textfelds', tlabel), feld('Höchstens … Zeichen', tmax)), aktiv.el, m,
        h('div', { class: 'row', style: 'margin:8px 0' }, h('button', { class: 'btn', onclick: speichern }, p ? 'Speichern' : 'Anlegen'), p ? h('button', { class: 'btn sec', onclick: kopieren }, 'Kopieren') : '', p ? h('button', { class: 'btn sec', onclick: weg }, 'Löschen') : ''),
        bilder));
  };
  const artikelKarte = h('div', { class: 'card' }, h('h2', {}, 'Artikel (' + d.produkte.length + ')'), d.produkte.length ? '' : leerZustand('Noch kein Artikel. Legen Sie den ersten an, dann erscheint er im Shop auf Ihrer Website.', h('button', { class: 'btn small', onclick: neuerArtikelOeffnen }, 'Ersten Artikel anlegen')), d.produkte.map(artikel), artikel(null),
    importKarte(neu),
    h('p', { class: 'small muted' }, 'Bilderspeicher: ' + groesse(d.speicher) + ' von ' + groesse(d.speicher_max) + '.'));

  // ------------------------------------------------------------ Farben und Kategorien
  const liste = (titel, art, zeilen, mitFarbe) => {
    const m = h('div');
    const zeile = (z) => {
      const name = h('input', { value: z ? z.name : '', maxlength: 80, placeholder: titel === 'Farben' ? 'z. B. Orange Silk (glänzend)' : 'z. B. Wohnen & Deko' });
      const hex = h('input', { type: 'color', value: z ? z.hex : '#C67432', style: 'width:48px;padding:0;height:36px' });
      const sort = h('input', { type: 'number', min: '0', value: z ? String(z.sort) : '100', style: 'width:80px', 'aria-label': 'Reihenfolge' });
      const speichern = async () => {
        if (!name.value.trim()) { melde(m, 'Bitte einen Namen angeben.'); return; }
        try { await api('/api/kunde/shop/' + art + (z ? '/' + z.id : ''), { method: z ? 'PUT' : 'POST', body: { name: name.value, hex: hex.value, sort: Number(sort.value) || 100, schluessel: z ? z.schluessel : slug(name.value) } }); neu(); } catch (x) { fehler(m, x); }
      };
      return h('div', { class: 'row', style: 'gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0' }, name, mitFarbe ? hex : '', sort,
        h('button', { class: 'btn sec small', onclick: speichern }, z ? 'Speichern' : 'Anlegen'),
        z ? h('button', { class: 'btn sec small', onclick: async () => { if (!confirm('„' + z.name + '“ löschen? Sie wird bei allen Artikeln entfernt.')) return; try { await api('/api/kunde/shop/' + art + '/' + z.id, { method: 'DELETE' }); neu(); } catch (x) { fehler(m, x); } } }, 'Löschen') : '');
    };
    return h('div', {}, h('h3', {}, titel), zeilen.map(zeile), zeile(null), m);
  };
  const listen = h('div', { class: 'card' }, h('h2', {}, 'Farben und Kategorien'),
    h('p', { class: 'small muted' }, 'Farben pflegen Sie hier einmal und wählen sie dann bei den Artikeln aus. Kategorien erscheinen im Shop nur, wenn sie mindestens einen aktiven Artikel haben. Die Zahl rechts bestimmt die Reihenfolge.'),
    liste('Farben', 'farben', d.farben, true), liste('Kategorien', 'kategorien', d.kategorien, false));

  // ------------------------------------------------------------ Rabattcodes
  const rabattZeile = (r) => {
    const m = h('div');
    const code = h('input', { value: r ? r.code : '', maxlength: 40, placeholder: 'z. B. SOMMER10', style: 'text-transform:uppercase' });
    const art = h('select', {}, h('option', { value: 'prozent', selected: !r || r.art === 'prozent' }, 'Prozent (%)'), h('option', { value: 'betrag', selected: !!r && r.art === 'betrag' }, 'Festbetrag (€)'));
    const wert = h('input', { type: 'number', min: '1', step: '0.01', value: r ? String(r.wert) : '10' });
    const von = h('input', { type: 'date', value: r ? r.gueltig_von : '' }), bis = h('input', { type: 'date', value: r ? r.gueltig_bis : '' });
    const mind = h('input', { type: 'number', min: '0', step: '0.01', value: r ? String(r.mindest) : '0' });
    const maxE = h('input', { type: 'number', min: '1', step: '1', value: r && r.max_einloesungen ? String(r.max_einloesungen) : '', placeholder: 'leer = unbegrenzt' });
    const notiz = h('input', { value: r ? r.notiz : '', maxlength: 200, placeholder: 'Nur für Sie, z. B. Sommeraktion' });
    const aktiv = haken(r ? r.aktiv : true, 'aktiv (Kundschaft kann den Code an der Kasse eingeben)');
    const body = () => ({ code: code.value.trim(), art: art.value, wert: Number(String(wert.value).replace(',', '.')) || 0, gueltig_von: von.value, gueltig_bis: bis.value,
      mindest: Number(String(mind.value).replace(',', '.')) || 0, max_einloesungen: maxE.value === '' ? null : Number(maxE.value), aktiv: aktiv.c.checked, notiz: notiz.value });
    const speichern = async () => {
      try { await api('/api/kunde/shop/rabattcodes' + (r ? '/' + r.id : ''), { method: r ? 'PUT' : 'POST', body: body() }); toast(r ? 'Gespeichert.' : 'Rabattcode angelegt.', 'ok'); neu(); } catch (x) { fehler(m, x); }
    };
    const weg = async () => { if (!r || !confirm('Code „' + r.code + '“ löschen? Bestellungen, die ihn schon genutzt haben, bleiben unverändert.')) return; try { await api('/api/kunde/shop/rabattcodes/' + r.id, { method: 'DELETE' }); neu(); } catch (x) { fehler(m, x); } };
    const text = r ? r.code + ' · ' + (r.art === 'prozent' ? r.wert + ' %' : EUR(r.wert)) + ' · ' + r.eingeloest + (r.max_einloesungen ? ' von ' + r.max_einloesungen : '') + ' mal genutzt' + (r.aktiv ? '' : ' (aus)') : '+ Neuen Rabattcode anlegen';
    return h('details', { class: 'hilfe' },
      h('summary', {}, text),
      h('div', { style: 'margin-top:8px' },
        h('div', { class: 'form2' }, feld('Code', code, 'Buchstaben, Zahlen, Bindestrich. Groß-/Kleinschreibung egal.'), feld('Art', art), feld('Höhe (Prozent oder Euro)', wert, 'Der Rabatt gilt auf den Warenwert, nicht auf den Versand.'),
          feld('Gültig ab', von), feld('Gültig bis (inklusive)', bis), feld('Mindestbestellwert (Euro)', mind, 'Warenwert vor dem Rabatt. 0 = kein Minimum.'), feld('Höchstens … Einlösungen', maxE), feld('Notiz', notiz)),
        aktiv.el, m, h('div', { class: 'row', style: 'margin:8px 0' }, h('button', { class: 'btn', onclick: speichern }, r ? 'Speichern' : 'Anlegen'), r ? h('button', { class: 'btn sec', onclick: weg }, 'Löschen') : '')));
  };
  const rabatte = h('div', { class: 'card' }, h('h2', {}, 'Rabattcodes'),
    h('p', { class: 'small muted' }, 'Mit einem Rabattcode gewähren Sie auf Ihren Shop einen Preisnachlass, z. B. „SOMMER10“ = 10 % auf alles. Die Kundschaft gibt den Code an der Kasse Ihrer Website ein, das Portal rechnet den Rabatt nach und zeigt ihn in der Bestellung. Er wirkt nur im Shop, nicht auf Geschenkgutscheine, und lässt sich mit einem Geschenkgutschein zusammen einlösen.'),
    d.rabattcodes.length ? d.rabattcodes.map(rabattZeile) : h('p', { class: 'muted' }, 'Noch kein Rabattcode.'), rabattZeile(null),
    h('p', { class: 'small muted' }, 'Ein Code mit Mindestbestellwert wird nur akzeptiert, wenn der Warenkorb ihn erreicht. Storniert ein Betrieb eine Bestellung, wird die Einlösung zurückgegeben. Wichtig: Wenn Sie vorher einen höheren Preis ausweisen, achten Sie bitte auf die Regeln zur Preisangabe bei Rabattaktionen.'));

  // ------------------------------------------------------------ Einstellungen
  const em = h('div');
  const aktivS = haken(e.aktiv, 'Shop einschalten (Artikel erscheinen auf der Website)');
  const pausch = h('input', { type: 'number', min: '0', step: '0.01', value: String(e.versand_pauschale) });
  const frei = h('input', { type: 'number', min: '0', step: '0.01', value: e.versandfrei_ab === null ? '' : String(e.versandfrei_ab), placeholder: 'leer = nie' });
  const abh = haken(e.abholung, 'Abholung ist möglich (Versand kostet dann nichts)');
  const prod = h('input', { value: e.produktionszeit, maxlength: 200, placeholder: 'z. B. 2 bis 4 Werktage' }), lief = h('input', { value: e.lieferzeit, maxlength: 200, placeholder: 'z. B. 2 bis 3 Werktage nach Versand' });
  const praef = h('input', { value: e.ref_praefix, maxlength: 6, style: 'width:90px' });
  const stornoT = h('input', { type: 'number', min: '1', max: '60', value: e.autostorno_tage == null ? '' : String(e.autostorno_tage), placeholder: 'leer = aus' });
  const warnT = h('input', { type: 'number', min: '0', max: '1000', value: e.bestand_warnung == null ? '' : String(e.bestand_warnung), placeholder: 'leer = aus' });
  const gAn = haken(e.gutschein_aktiv, 'Geschenkgutscheine anbieten');
  const gBetr = h('input', { value: e.gutschein_betraege.join(', ') }), gMin = h('input', { type: 'number', min: '1', value: String(e.gutschein_min) }), gMax = h('input', { type: 'number', min: '1', value: String(e.gutschein_max) });
  const gMon = h('input', { type: 'number', min: '1', max: '120', value: String(e.gutschein_monate) }), gZu = h('input', { value: e.gutschein_zustellung.join(', ') });
  const speichernE = async () => {
    try {
      await api('/api/kunde/shop/einstellungen', { method: 'PUT', body: { aktiv: aktivS.c.checked, ref_praefix: (praef.value || 'B').toUpperCase(), versand_pauschale: Number(String(pausch.value).replace(',', '.')) || 0,
        versandfrei_ab: frei.value === '' ? null : Number(String(frei.value).replace(',', '.')), abholung: abh.c.checked, produktionszeit: prod.value, lieferzeit: lief.value, gutschein_aktiv: gAn.c.checked,
        gutschein_betraege: gBetr.value.split(',').map((x) => parseInt(x, 10)).filter((x) => x > 0), gutschein_min: Number(gMin.value) || 1, gutschein_max: Number(gMax.value) || 1,
        gutschein_monate: Number(gMon.value) || 36, gutschein_zustellung: gZu.value.split(',').map((x) => x.trim()).filter(Boolean),
        autostorno_tage: stornoT.value === '' ? null : Number(stornoT.value), bestand_warnung: warnT.value === '' ? null : Number(warnT.value) } });
      toast('Gespeichert.', 'ok'); neu();
    } catch (x) { fehler(em, x); }
  };
  const einstellungen = h('div', { class: 'card' }, h('h2', {}, 'Einstellungen'),
    aktivS.el, h('div', { class: 'form2' }, feld('Versandpauschale (Euro)', pausch), feld('Versandkostenfrei ab (Euro)', frei), feld('Produktionszeit', prod), feld('Lieferzeit', lief), feld('Bestellnummer beginnt mit', praef, 'z. B. SA ergibt SA-2026-0001')), abh.el,
    h('h3', {}, 'Unbezahlte Bestellungen und Bestand'),
    h('div', { class: 'form2' }, feld('Unbezahlte PayPal-Bestellungen automatisch stornieren nach … Tagen', stornoT, 'Leer = nie. Ware, Gutschein und Rabattcode werden zurückgebucht, die Kundschaft bekommt eine Mail.'),
      feld('Melden, wenn der Bestand auf … Stück oder weniger fällt', warnT, 'Leer = nie. Sie bekommen eine Meldung im Portal. 0 meldet erst bei ausverkauft.')),
    h('h3', {}, 'Geschenkgutscheine'), gAn.el, h('div', { class: 'form2' }, feld('Betragsauswahl (Euro, durch Komma)', gBetr), feld('Kleinster Betrag', gMin), feld('Größter Betrag', gMax), feld('Gültig (Monate)', gMon), feld('Zustellarten', gZu)),
    h('p', { class: 'small muted' }, 'Gutschein-Bestellungen finden Sie unter „Website-Dienste“ → Gutscheine, dort senden Sie auch den Code. Gesendete Codes können Kundinnen und Kunden an der Kasse des Shops einlösen. Der Rest bleibt stehen, bis der Gutschein abläuft (Gültig-Monate ab dem Versand des Codes).'), em,
    h('div', { class: 'row', style: 'margin-top:8px' }, h('button', { class: 'btn', onclick: speichernE }, 'Speichern')));

  return abschnitte(h('div', { class: 'stack' }, h('div', { class: 'top' }, h('h1', {}, 'Online-Shop')), kopf, bestellungen, artikelKarte, listen, rabatte, einstellungen, rechnungKarte(d.rechnung, neu)),
    [['📦', 'Bestellungen', 'Bestellungen'], ['🛍️', 'Artikel', 'Artikel'], ['🎨', 'Farben & Kategorien', 'Farben'], ['🏷️', 'Rabattcodes', 'Rabattcodes'], ['🎟️', 'Gutscheine & Versand', 'Einstellungen'], ['🧾', 'Rechnungen', 'Rechnungen']], /^Bestellungen \(/);
};
