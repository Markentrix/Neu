// Einheitliche Linien-Symbole für Leiste, Kopfzeile und Hauptknöpfe (statt Emojis und Textzeichen).
// Alle Symbole sind 24 x 24, Linienstärke 1,9, Farbe folgt dem Text (currentColor).
const PFADE = {
  anrufe: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A15 15 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
  leads: '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
  pipeline: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="10" rx="1.5"/><rect x="17" y="4" width="4" height="13" rx="1.5"/>',
  zahlen: '<path d="M5 20V11M11 20V4M17 20v-6M3 20h18"/>',
  menue: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  nachrichten: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
  kunden: '<path d="M4 21V5a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1v16M14 10h5a1 1 0 0 1 1 1v10M3 21h18M8 8h2M8 12h2M8 16h2"/>',
  termine: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  anfragen: '<path d="M3 13h5l1 3h6l1-3h5M5.5 5h13L21 13v6H3v-6z"/>',
  heute: '<path d="M4 11 12 4l8 7v9H4z"/><path d="M10 20v-6h4v6"/>',
  freigaben: '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
  aufgaben: '<rect x="4" y="4" width="16" height="16" rx="2"/><path d="m8 12 3 3 5-6"/>',
  dokument: '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5M10 13h6M10 17h6"/>',
  zurueck: '<path d="m15 5-7 7 7 7"/>',
  hilfe: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7M12 17h.01"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  suche: '<circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/>',
  whatsapp: '<path d="M4 20l1.4-4.2A8 8 0 1 1 8.2 18.7z"/>',
  mehr: '<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>',
  stern: '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.9-5.2-2.8-5.2 2.8 1-5.9L3.5 9.7l5.9-.8z"/>',
  sprechblase: '<path d="M4 5h16v11H9l-5 4z"/>',
  senden: '<path d="M21 3 10 14M21 3l-7 18-4-7-7-4z"/>',
  zeitung: '<path d="M5 4h11v16H6a2 2 0 0 1-2-2V5zM16 8h4v10a2 2 0 0 1-2 2M8 8h5M8 12h5M8 16h5"/>',
  trend: '<path d="m3 17 6-6 4 4 8-8M15 7h6v6"/>',
  funke: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M18 6l-2.5 2.5M8.5 15.5 6 18"/>',
  buch: '<path d="M5 4h10a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3zM5 17a3 3 0 0 1 3-3h10"/>',
  globus: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  start: '<path d="M5 21V4M5 4h12l-2 4 2 4H5"/>',
  puls: '<path d="M3 12h4l2-6 4 12 2-6h6"/>',
  ticket: '<path d="M3 8a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4zM14 6v12"/>',
  korb: '<path d="M3 4h3l2.5 11h9.5L21 7H7M10 20h.01M17 20h.01"/>',
  preis: '<path d="M3 12V4h8l10 10-8 8zM8 8h.01"/>',
  megafon: '<path d="M4 10v4h3l9 5V5L7 10zM19 9v6"/>',
  zahnrad: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',
  personen: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20a6 6 0 0 1 12 0M16 5a3.2 3.2 0 0 1 0 6M18 14a6 6 0 0 1 3 6"/>',
  person: '<circle cx="12" cy="8" r="3.5"/><path d="M5 21a7 7 0 0 1 14 0"/>',
  ordner: '<path d="M3 6a1 1 0 0 1 1-1h5l2 2h9a1 1 0 0 1 1 1v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/>',
  euro: '<path d="M18 7a7 7 0 1 0 0 10M4 10h10M4 14h10"/>',
  schloss: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  stift: '<path d="m4 20 1-5L16.5 3.5a2 2 0 0 1 3 3L8 18zM14 6l3 3"/>',
  herz: '<path d="M12 20S4 15 4 9a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z"/>',
  uhr: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  schild: '<path d="M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6z"/>',
  trichter: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
  warnung: '<path d="M12 4 3 20h18zM12 10v4M12 17h.01"/>',
  archiv: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9M10 13h4"/>',
  schluessel: '<circle cx="8" cy="15" r="4"/><path d="m11 12 9-9M16 7l3 3"/>',
  paket: '<path d="M3 8 12 4l9 4v9l-9 4-9-4zM3 8l9 4 9-4M12 12v9"/>',
  play: '<path d="M7 4v16l13-8z"/>',
  sonne: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4"/>',
  mond: '<path d="M20 14.5A8 8 0 1 1 9.5 4 6.5 6.5 0 0 0 20 14.5z"/>',
  glocke: '<path d="M6 17V11a6 6 0 0 1 12 0v6l1.5 2h-15z"/><path d="M10 21h4"/>',
  halb: '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor"/>',
  hand: '<path d="M7 12V6a1.5 1.5 0 0 1 3 0v5M10 11V4.5a1.5 1.5 0 0 1 3 0V11M13 11V6a1.5 1.5 0 0 1 3 0v8a6 6 0 0 1-6 6h-1a5 5 0 0 1-4-2l-3-4a1.5 1.5 0 0 1 2.3-2L7 14"/>',
  bild: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="m21 16-5-5-9 9"/>',
  kamera: '<path d="M4 8h3l2-3h6l2 3h3v12H4z"/><circle cx="12" cy="13.5" r="3.5"/>',
  blitz: '<path d="M13 3 5 14h6l-1 7 8-11h-6z"/>',
  flamme: '<path d="M12 21c4 0 7-2.8 7-6.8 0-3-2-5.2-3.5-7C15 9 13.5 10 13 10c0-3-1-5.5-3-7 0 4-5 6-5 11.2C5 18.2 8 21 12 21z"/>',
  mikro: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  stopp: '<rect x="6" y="6" width="12" height="12" rx="2"/>',
  haken: '<path d="m5 12 5 5 9-10"/>',
  kreuz: '<path d="M6 6l12 12M18 6 6 18"/>',
  handschlag: '<path d="m3 12 4-4 4 1 3-2 4 3 3 3-6 6-3-2-2 1-5-3zM3 12l3 3"/>',
  wiederholen: '<path d="M20 12a8 8 0 1 1-2.5-5.8M20 4v5h-5"/>',
  punkt: '<circle cx="12" cy="12" r="3"/>',
};

/** Menüpunkt (Seiten-ID) -> Symbolname, für die Kachelansicht des Menüs. */
export const MENUE_SYMBOL = {
  willkommen: 'hand', heute: 'heute', meintag: 'heute', uebersicht: 'zahlen', kennzahlen: 'zahlen', geldimblick: 'euro', status: 'puls',
  briefing: 'zeitung', nachrichten: 'nachrichten', postfach: 'nachrichten', freigaben: 'freigaben', mailfreigabe: 'senden', aufgaben: 'aufgaben',
  assistent: 'funke', wissen: 'buch', anfragen: 'anfragen', termine: 'termine', kalender: 'termine', stamm: 'stern', bewertungen: 'sprechblase',
  kontakte: 'personen', dokumente: 'dokument', unterlagen: 'ordner', auswertung: 'trend', berichte: 'dokument', belege: 'euro', ablage: 'archiv',
  beratung: 'termine', anrufe: 'anrufe', website: 'globus', websites: 'globus', einrichten: 'start', dienste: 'ticket', shop: 'korb',
  aktuelles: 'zeitung', wochenangebote: 'preis', werbung: 'megafon', automationen: 'zahnrad', avv: 'schloss', betroffene: 'schild',
  vertraege: 'stift', vertrag: 'stift', team: 'personen', pakete: 'paket', katalog: 'paket', hilfe: 'hilfe', einstellungen: 'zahnrad',
  kunden: 'kunden', onboarding: 'start', zufriedenheit: 'herz', sla: 'uhr', neu: 'plus', vertrieb: 'personen', leads: 'leads', pipeline: 'pipeline',
  preise: 'preis', compliance: 'schild', funnel: 'trichter', dsgvo: 'schild', datenpannen: 'warnung', aufbewahrung: 'archiv', verzeichnis: 'leads',
  berechtigungen: 'schluessel', protokoll: 'uhr', angebote: 'dokument', leitfaden: 'buch', spielregeln: 'leads', verpflichtung: 'schloss',
  uebung: 'play', provisionen: 'euro', rechnungen: 'euro', konto: 'person',
};

/**
 * @param {string} name Name des Symbols (siehe PFADE)
 * @param {number} [gr] Kantenlänge in Pixel
 * @returns {Element}
 */
export function symbol(name, gr = 22) {
  const w = document.createElement('span');
  w.className = 'sym'; w.setAttribute('aria-hidden', 'true');
  w.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="' + gr + '" height="' + gr + '" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" focusable="false">' + (PFADE[name] || PFADE.mehr) + '</svg>';
  return w;
}

/**
 * Knopfinhalt mit Linien-Symbol vor dem Text (statt Emoji).
 * @param {string} name Symbolname
 * @param {string} text
 * @param {number} [gr]
 * @returns {Node[]}
 */
export const mitSymbol = (name, text, gr = 18) => [symbol(name, gr), document.createTextNode(' ' + text)];
