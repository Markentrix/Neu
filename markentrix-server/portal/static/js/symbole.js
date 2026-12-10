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
