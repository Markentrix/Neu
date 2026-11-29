// Listen am Handy als kompakte Karten: Kürzel-Kreis, Name, Status und eine Kennzahl; Tipp auf die Zeile öffnet die Akte.
// Erkennt die großen Listen an ihren Spaltenüberschriften (kein Eingriff in die Seiten). Die übrigen Spalten bleiben im Dokument (Wischen, Lang-Drücken), sind aber am Handy ausgeblendet; Details stehen in der Akte.
const PROFILE = [
  { braucht: ['Nr.', 'Firma', 'Status', 'AVV'], titel: 'Firma', unter: 'Nr.', status: 'Status', rechts: 'AVV' },                 // Kunden
  { braucht: ['Nr.', 'Art', 'Kunde', 'Betrag', 'Status'], titel: 'Kunde', unter: 'Nr.', status: 'Status', rechts: 'Betrag' },    // Angebote und Rechnungen
  { braucht: ['Firma', 'Kontakt', 'Einstufung', 'Status', 'Angelegt'], titel: 'Firma', status: 'Status', rechts: 'Angelegt' },    // Leads (Admin)
  { braucht: ['Firma', 'Telefon', 'Ort', 'Status', 'Einstufung'], titel: 'Firma', unter: 'Ort', status: 'Status', rechts: 'Einstufung' }, // Leads (Vertrieb)
];

const kuerzel = (text) => (text.trim().replace(/^\d+\s+/, '').split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join('') || '·').toUpperCase();
const farbe = (text) => { let n = 0; for (const c of text) n = (n * 31 + c.charCodeAt(0)) % 6; return String(n); };

export function kartenListen() {
  if (typeof document === 'undefined') return;
  const lauf = () => {
    document.querySelectorAll('table:not([data-kompakt])').forEach((t) => {
      const kopf = [...t.querySelectorAll('thead th')].map((x) => (x.textContent || '').trim());
      if (!kopf.length) return;
      const p = PROFILE.find((x) => x.braucht.every((b) => kopf.includes(b)));
      if (!p) return;
      t.setAttribute('data-kompakt', '1'); t.classList.add('kompakt');
      const rolle = new Map([[kopf.indexOf(p.titel), 'titel'], [p.unter ? kopf.indexOf(p.unter) : -1, 'unter'], [kopf.indexOf(p.status), 'status'], [kopf.indexOf(p.rechts), 'rechts']]);
      t.querySelectorAll('tbody tr').forEach((r) => {
        [...r.children].forEach((c, i) => { const x = rolle.get(i); if (x && i >= 0) c.setAttribute('data-rolle', x); });
        const name = (r.querySelector('[data-rolle=titel]') || r).textContent || '';
        r.setAttribute('data-kuerzel', kuerzel(name)); r.setAttribute('data-farbe', farbe(name));
      });
    });
  };
  let geplant = false;
  new MutationObserver(() => { if (!geplant) { geplant = true; requestAnimationFrame(() => { geplant = false; lauf(); }); } }).observe(document.body, { childList: true, subtree: true });
  lauf();
  // Tipp auf die Zeile (außer auf Knöpfe, Links, Felder) öffnet die Akte
  document.addEventListener('click', (e) => {
    const t = e.target instanceof Element ? e.target : null, zeile = t && t.closest('table.kompakt tbody tr');
    if (!zeile || !window.matchMedia('(max-width: 700px)').matches || t.closest('a, button, input, select, textarea, label, summary')) return;
    const a = zeile.querySelector('a[href^="#"]');
    if (a) location.hash = a.getAttribute('href') || '';
  });
}
