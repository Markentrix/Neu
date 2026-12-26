/* Markentrix · Consent-Banner (TDDDG § 25 / DSGVO) + Google Analytics 4 nur nach Einwilligung.
   GA wird erst nach aktiver Zustimmung geladen. Vorher: keine Verbindung zu Google. */
(function () {
  var GA_ID = 'G-E1VP4SYQ7K';
  var METRICOOL_HASH = 'd4608fdaed9383e42d93839cf230e49f';
  var KEY = 'mx-consent', VERSION = 2, MAX_AGE = 1000 * 60 * 60 * 24 * 180; // 6 Monate
  var DS = '/datenschutz#s11';
  // Die geprüfte Adresse wird nur an das lokale Check-Formular übergeben, nicht als URL an Statistikdienste.
  // Alte Direktlinks mit ?url= bleiben nutzbar; neue Einstiege verwenden den Fragment-Transport.
  try {
    if (/^\/(?:website-check|lp\/website-check)(?:\.html)?\/?$/.test(location.pathname)) {
      var checkUrl = new URL(location.href), params = new URLSearchParams(checkUrl.hash.replace(/^#/, ''));
      var pre = params.get('url') || checkUrl.searchParams.get('url');
      if (pre !== null) {
        window.__mxCheckPrefill = pre.slice(0, 300);
        checkUrl.searchParams.delete('url');
        if (params.has('url')) checkUrl.hash = '';
        history.replaceState(history.state, '', checkUrl.pathname + checkUrl.search + checkUrl.hash);
      }
    }
  } catch (e) {}


  /* Gültige Einwilligung: richtige Version, Zeitstempel in der Vergangenheit und höchstens 6 Monate alt, Wahl als Wahrheitswert.
     Alles andere (fehlend, abgelaufen, alte Version, beschädigt) gilt als „keine Entscheidung“; dann fragt das Banner erneut.
     Ein abgelaufener Eintrag bleibt als Nachweis der früheren Entscheidung gespeichert, er wird nur nicht mehr als Zustimmung gewertet. */
  function read() {
    try {
      var c = JSON.parse(localStorage.getItem(KEY)), now = Date.now();
      if (c && c.v === VERSION && typeof c.ts === 'number' && isFinite(c.ts) && c.ts <= now + 60000 && now - c.ts < MAX_AGE && typeof c.analytics === 'boolean') return c;
    } catch (e) {}
    return null;
  }
  /* Optionale Herkunftsdaten (Kampagnenparameter) der Sitzung entfernen: bei Widerruf, Ablehnung, Ablauf oder ungültigem Eintrag. */
  function purgeOptional() { try { sessionStorage.removeItem('mx-utm'); } catch (e) {} }
  function save(analytics) {
    var c = { v: VERSION, ts: Date.now(), analytics: !!analytics };
    try { localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {}
    if (!c.analytics) purgeOptional();
    apply(c);
  }

  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }
  window.gtag = window.gtag || gtag;
  gtag('consent', 'default', { analytics_storage: 'denied', ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', wait_for_update: 500 });

  /* Eigene Besuche markieren: einmal /?intern=1 aufrufen (pro Browser), mit /?intern=0 wieder aufheben. */
  function isInternal() {
    try {
      var m = /[?&]intern=([01])/.exec(location.search);
      if (m) { if (m[1] === '1') localStorage.setItem('mx-intern', '1'); else localStorage.removeItem('mx-intern'); }
      return localStorage.getItem('mx-intern') === '1';
    } catch (e) { return false; }
  }
  isInternal();

  var loaded = false;
  var mcLoaded = false;
  function loadMetricool() {
    if (mcLoaded || !METRICOOL_HASH) return; mcLoaded = true; loaded = loaded || false;
    var s = document.createElement('script'); s.src = 'https://tracker.metricool.com/resources/be.js';
    s.onload = function () { try { window.beTracker.t({ hash: METRICOOL_HASH }); } catch (e) {} };
    document.head.appendChild(s);
  }
  function apply(c) {
    if (c && c.analytics) {
      loadMetricool();
      gtag('consent', 'update', { analytics_storage: 'granted' });
      if (!loaded && /^G-[A-Z0-9]{6,}$/.test(GA_ID) && GA_ID !== 'G-XXXXXXXXXX') {
        loaded = true;
        var s = document.createElement('script'); s.async = true; s.src = 'https://www.googletagmanager.com/gtag/js?id=' + GA_ID;
        document.head.appendChild(s);
        gtag('js', new Date());
        var cfg = { anonymize_ip: true, allow_google_signals: false, allow_ad_personalization_signals: false };
        if (isInternal()) cfg.traffic_type = 'internal'; // Eigene Besuche: in Analytics per Datenfilter ausschließen
        gtag('config', GA_ID, cfg);
      }
    } else {
      gtag('consent', 'update', { analytics_storage: 'denied' });
      if (loaded || mcLoaded) { // Widerruf: GA-Cookies entfernen und neu laden, damit das Skript nicht weiterläuft
        document.cookie.split(';').forEach(function (k) {
          var n = k.split('=')[0].trim();
          if (/^_ga/.test(n)) ['', '; domain=' + location.hostname, '; domain=.' + location.hostname.replace(/^www\./, '')].forEach(function (d) {
            document.cookie = n + '=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/' + d;
          });
        });
        location.reload();
      }
    }
  }

  var F = "'Source Sans 3','Segoe UI',system-ui,sans-serif";
  var BTN = 'flex:1 1 150px;min-height:46px;padding:12px 18px;border-radius:4px;font:600 16px ' + F + ';cursor:pointer;';
  var BTN_A = BTN + 'background:#0C2128;color:#FFFFFF;border:2px solid #0C2128;';
  var BTN_B = BTN + 'background:#FFFFFF;color:#0C2128;border:2px solid #0C2128;';
  var el, lastFocus;

  function build() {
    el = document.createElement('div');
    el.id = 'mx-consent';
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-modal', 'false');
    el.setAttribute('aria-labelledby', 'mxc-t');
    el.setAttribute('aria-describedby', 'mxc-d');
    el.style.cssText = 'position:fixed;left:16px;right:16px;bottom:16px;z-index:10000;max-width:560px;margin:0 auto;background:#FFFFFF;color:#0C2128;border:1px solid rgba(12,33,40,.14);border-radius:8px;box-shadow:0 24px 60px rgba(12,33,40,.22);padding:22px 22px 18px;font:15px/1.5 ' + F + ';max-height:calc(100vh - 32px);overflow:auto';
    el.innerHTML =
      '<h2 id="mxc-t" style="margin:0 0 8px;font:800 18px/1.3 \'Archivo\',\'Arial\',sans-serif;color:#0C2128">Datenschutz-Einstellungen</h2>' +
      '<p id="mxc-d" style="margin:0 0 14px;color:#4E5C5F">Wir möchten mit <b style="color:#0C2128">Google Analytics</b> und <b style="color:#0C2128">Metricool</b> messen<span class="mxc-rest">, welche Inhalte genutzt werden, um die Website zu verbessern</span>. Das geschieht nur mit Ihrer Einwilligung. <span class="mxc-rest">Dabei werden Cookies gesetzt und Daten an die Anbieter übermittelt (bei Google auch in die USA). Sie können Ihre Wahl jederzeit über „Cookie-Einstellungen“ im Seitenfuß ändern.</span> <a href="' + DS + '" style="color:#045268;text-decoration:underline">Datenschutzerklärung</a><span class="mxc-rest"> · <a href="/impressum" style="color:#045268;text-decoration:underline">Impressum</a></span></p>' +
      '<div id="mxc-det" hidden style="border:1px solid rgba(12,33,40,.12);border-radius:8px;margin:0 0 14px;overflow:hidden">' +
        '<div style="display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-bottom:1px solid rgba(12,33,40,.08)"><input type="checkbox" id="mxc-n" checked disabled style="width:20px;height:20px;margin-top:2px;flex-shrink:0;accent-color:#0C2128"><label for="mxc-n" style="flex:1"><b>Notwendig</b> <span style="color:#4E5C5F">(immer aktiv)</span><br><span style="color:#4E5C5F;font-size:13px">Speichert Ihre Datenschutz-Auswahl, Anzeige- und Barrierefreiheits-Einstellungen lokal im Browser. Keine Übertragung an Dritte.</span></label></div>' +
        '<div style="display:flex;gap:12px;align-items:flex-start;padding:12px 14px"><input type="checkbox" id="mxc-a" style="width:20px;height:20px;margin-top:2px;flex-shrink:0;accent-color:#045268"><label for="mxc-a" style="flex:1;cursor:pointer"><b>Statistik – Google Analytics 4 &amp; Metricool</b><br><span style="color:#4E5C5F;font-size:13px">Anbieter: Google Ireland Ltd., Dublin (Cookies _ga, _ga_*, nach Google-Voreinstellung bis zu zwei Jahre, von Browsern teils gekürzt) und Metricool Software S.L., Spanien. Zweck: Reichweitenmessung. Rechtsgrundlage: Einwilligung (Art. 6 Abs. 1 lit. a DSGVO, § 25 Abs. 1 TDDDG).</span></label></div>' +
      '</div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:10px">' +
        '<button type="button" id="mxc-no" style="' + BTN_B + '">Nur notwendige</button>' +
        '<button type="button" id="mxc-yes" style="' + BTN_A + '">Alle akzeptieren</button>' +
        '<button type="button" id="mxc-save" hidden style="' + BTN_A + '">Auswahl speichern</button>' +
        '<button type="button" id="mxc-more" aria-expanded="false" aria-controls="mxc-det" style="flex:0 0 auto;align-self:center;background:none;border:none;padding:6px 8px;min-height:36px;color:#045268;font:600 13.5px ' + F + ';text-decoration:underline;cursor:pointer">Einstellungen</button>' +
      '</div>';
    document.body.appendChild(el);
    var $ = function (id) { return el.querySelector('#' + id); };
    $('mxc-yes').onclick = function () { save(true); close(); };
    $('mxc-no').onclick = function () { save(false); close(); };
    $('mxc-save').onclick = function () { save($('mxc-a').checked); close(); };
    $('mxc-more').onclick = function () {
      var d = $('mxc-det'), open = d.hidden;
      d.hidden = !open; $('mxc-save').hidden = !open; $('mxc-yes').hidden = open; el.classList.toggle('mxc-open', open);
      this.setAttribute('aria-expanded', open ? 'true' : 'false');
      this.textContent = open ? 'Weniger' : 'Einstellungen';
    };
  }

  function open(detailed) {
    if (!el) build();
    var c = read();
    el.querySelector('#mxc-a').checked = !!(c && c.analytics);
    el.hidden = false;
    if (detailed && el.querySelector('#mxc-det').hidden) el.querySelector('#mxc-more').click();
    lastFocus = document.activeElement;
    el.querySelector('#mxc-t').setAttribute('tabindex', '-1');
    el.querySelector('#mxc-t').focus({ preventScroll: true });
  }
  function close() { if (el) el.hidden = true; if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true }); }

  window.mxConsent = { open: open, get: read, analytics: function () { var c = read(); return !!(c && c.analytics); } };

  function addFooterLink() {
    var nav = document.querySelector('footer');
    if (!nav || nav.querySelector('[data-consent-open]')) return;
    var ref = nav.querySelector('a[href*="datenschutz"]');
    var a = document.createElement('a');
    a.href = '#cookie-einstellungen'; a.setAttribute('data-consent-open', ''); a.setAttribute('role', 'button');
    a.textContent = 'Cookie-Einstellungen';
    if (ref) { a.style.cssText = ref.getAttribute('style') || ''; a.className = ref.className; }
    if (ref) ref.parentNode.insertBefore(a, ref.nextSibling); else nav.appendChild(a);
  }

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-consent-open],a[href$="#cookie-einstellungen"]');
    if (t) { e.preventDefault(); open(true); }
  });

  function init() {
    addFooterLink();
    var c = read();
    if (c && c.analytics) apply(c); else { purgeOptional(); if (c) apply(c); else open(false); }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
