/* Lohnunternehmen Linneweh – Interaktion & Motion (ohne Abhängigkeiten) */
(() => {
  'use strict';
  window.__lul = true;
  const doc = document.documentElement;
  const $ = (s, c = document) => c.querySelector(s);
  const $$ = (s, c = document) => [...c.querySelectorAll(s)];
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;

  /* ---------- Text in Wörter zerlegen ---------- */
  function split(el) {
    let wi = 0;
    const walk = (node) => {
      [...node.childNodes].forEach((n) => {
        if (n.nodeType === 3) {
          const frag = document.createDocumentFragment();
          n.textContent.split(/(\s+)/).forEach((part) => {
            if (!part) return;
            if (/^\s+$/.test(part)) { frag.append(' '); return; }
            const w = document.createElement('span');
            w.className = 'w';
            const inner = document.createElement('span');
            inner.textContent = part;
            inner.style.setProperty('--wi', wi++);
            w.append(inner);
            frag.append(w);
          });
          n.replaceWith(frag);
        } else if (n.nodeType === 1 && n.tagName !== 'BR') walk(n);
      });
    };
    el.setAttribute('aria-label', el.textContent.trim());
    walk(el);
    el.classList.add('is-split');
  }
  $$('[data-split]').forEach(split);

  /* ---------- Reveal beim Scrollen ---------- */
  $$('[data-stagger]').forEach((g) => $$('[data-reveal]', g).forEach((el, i) => el.style.setProperty('--i', i % 6)));
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); } });
  }, { rootMargin: '0px 0px -10% 0px', threshold: 0.08 });
  const lazyReveal = $$('[data-reveal], [data-split]').filter((el) => !el.hasAttribute('data-split-now') && !el.hasAttribute('data-reveal-now'));
  lazyReveal.forEach((el) => io.observe(el));
  /* Ausweg, falls der IntersectionObserver in eingebetteten Ansichten nicht auslöst */
  const pending = lazyReveal.slice();
  function revealCheck() {
    const vh = innerHeight;
    for (let i = pending.length - 1; i >= 0; i--) {
      const el = pending[i];
      if (el.classList.contains('is-in')) { pending.splice(i, 1); continue; }
      const box = el.hasAttribute('data-reveal') && el.getAttribute('data-reveal') === 'clip' ? (el.parentElement || el) : el;
      if (box.getBoundingClientRect().top < vh * 0.96) { el.classList.add('is-in'); io.unobserve(el); pending.splice(i, 1); }
    }
    if (!pending.length) clearInterval(revealTimer);
  }
  const revealTimer = setInterval(revealCheck, 500);

  /* ---------- Start / Intro ---------- */
  function ready() {
    document.body.classList.add('is-ready');
    $$('[data-split-now], [data-reveal-now]').forEach((el) => el.classList.add('is-in'));
  }
  if (doc.classList.contains('intro') && !reduced) {
    const num = $('.loader__num');
    const from = 1973; const to = new Date().getFullYear(); const t0 = performance.now(); const dur = 1400;
    const tick = (t) => {
      const p = clamp((t - t0) / dur);
      if (num) num.textContent = Math.round(from + (to - from) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) return requestAnimationFrame(tick);
      doc.classList.add('intro-out');
      setTimeout(ready, 250);
      setTimeout(() => doc.classList.remove('intro', 'intro-out'), 1300);
      try { sessionStorage.setItem('lul-intro', '1'); } catch (e) { /* egal */ }
    };
    requestAnimationFrame(tick);
  } else {
    doc.classList.remove('intro');
    requestAnimationFrame(() => requestAnimationFrame(ready));
  }

  /* ---------- Header ---------- */
  const hdr = $('[data-hdr]');
  let lastY = scrollY;
  function onHeader() {
    const y = scrollY;
    hdr.classList.toggle('is-solid', y > 40);
    if (Math.abs(y - lastY) > 6) {
      hdr.classList.toggle('is-hidden', y > lastY && y > 500 && !document.body.classList.contains('menu-open'));
      lastY = y;
    }
  }

  /* ---------- Menü ---------- */
  const menu = $('#menu');
  const toggle = $('[data-menu-toggle]');
  $$('.menu__main a').forEach((a, i) => a.style.setProperty('--i', i));
  function setMenu(open) {
    menu.classList.toggle('is-open', open);
    menu.toggleAttribute('inert', !open);
    menu.setAttribute('aria-hidden', String(!open));
    toggle.setAttribute('aria-expanded', String(open));
    const txt = $('.hdr__burger-txt', toggle);
    if (txt) txt.textContent = open ? 'Schließen' : 'Menü';
    document.body.classList.toggle('menu-open', open);
    doc.style.overflow = open ? 'hidden' : '';
    if (open) hdr.classList.remove('is-hidden');
    if (mbar && open) mbar.classList.remove('is-on');
  }
  const loadDeferred = (root) => $$('img[data-src]', root).forEach((im) => { if (im.dataset.srcset) im.srcset = im.dataset.srcset; im.src = im.dataset.src; im.removeAttribute('data-src'); im.removeAttribute('data-srcset'); });
  toggle.addEventListener('click', () => { loadDeferred(menu); setMenu(!menu.classList.contains('is-open')); });
  $$('.hdr__nav a, .hdr__burger').forEach((el) => el.addEventListener('pointerenter', () => loadDeferred(menu), { once: true }));
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && menu.classList.contains('is-open')) { setMenu(false); toggle.focus(); } });
  $$('.menu__main a').forEach((a) => a.addEventListener('pointerenter', () => {
    $$('.menu__preview img').forEach((im) => im.classList.toggle('is-on', im.dataset.name === a.dataset.img));
  }));

  /* ---------- Hero-Slider ---------- */
  const hero = $('[data-hero]');
  if (hero) {
    const slides = $$('.hero__slide', hero); const tabs = $$('.hero__tab', hero); const words = $$('.hero__swap b', hero);
    const DUR = 6500; let cur = 0; let timer;
    hero.style.setProperty('--dur', DUR + 'ms');
    setTimeout(() => loadDeferred(hero), 2500);
    const go = (i) => {
      if (i === cur) return;
      loadDeferred(hero);
      const prev = cur; cur = i;
      if (slides.length > 1) slides.forEach((s, n) => {
        const img = $('img', s);
        if (n === prev) { img.style.transform = getComputedStyle(img).transform; s.classList.add('is-prev'); s.classList.remove('is-active'); } else { s.classList.remove('is-prev'); }
        if (n === i) { img.style.transform = ''; s.classList.add('is-active'); }
      });
      words.forEach((w, n) => {
        if (n === prev) { w.classList.add('is-out'); w.classList.remove('is-active'); } else if (n === i) {
          w.style.transition = 'none'; w.classList.remove('is-out'); void w.offsetWidth; w.style.transition = ''; w.classList.add('is-active');
        }
      });
      tabs.forEach((t, n) => { t.classList.toggle('is-active', n === i); if (t.tagName === 'BUTTON') t.setAttribute('aria-selected', String(n === i)); });
      schedule();
    };
    const schedule = () => { clearTimeout(timer); if (!reduced) timer = setTimeout(() => go((cur + 1) % words.length), DUR); };
    tabs.forEach((t, n) => { if (t.tagName === 'BUTTON') t.addEventListener('click', () => go(n)); });
    document.addEventListener('visibilitychange', () => { hero.classList.toggle('is-paused', document.hidden); document.hidden ? clearTimeout(timer) : schedule(); });
    schedule();
  }

  /* ---------- Zähler ---------- */
  const cio = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (!e.isIntersecting) return;
      cio.unobserve(e.target);
      const el = e.target; const to = +el.dataset.count; const from = el.hasAttribute('data-plain') ? to - 60 : 0; const t0 = performance.now(); const dur = 1800;
      const tick = (t) => {
        const p = clamp((t - t0) / dur);
        el.textContent = Math.round(from + (to - from) * (1 - Math.pow(1 - p, 4)));
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    });
  }, { threshold: 0.6 });
  if (!reduced) $$('[data-count]').forEach((el) => cio.observe(el));

  /* ---------- Scroll-gebundene Effekte ---------- */
  const par = reduced ? [] : $$('[data-parallax]').map((el) => ({ el, f: +el.dataset.parallax, box: el.closest('.frame, .phero, .cta, .jobs') || el.parentElement }));
  const tl = $('[data-progress]');
  const word = $('.ftr__word span');
  const hs = $('[data-hscroll]');
  const mbar = $('[data-mbar]');
  const rings = $('[data-rings]');
  const endEl = $('.cta') || $('.ftr');
  let hsDist = 0;
  const hsTrack = hs && $('.hs__track', hs); const hsCount = hs && $('.hs__count b', hs); const hsBar = hs && $('.hs__bar', hs);
  function measure() {
    if (!hs) return;
    hs.classList.remove('hs--pin'); hsTrack.style.transform = '';
    const pin = innerWidth >= 900 && !reduced && innerHeight >= 620 && hsTrack.scrollWidth > hsTrack.clientWidth + 40;
    hs.classList.toggle('hs--pin', pin);
    if (pin) {
      hsTrack.style.transform = 'none';
      hsDist = Math.max(0, hsTrack.scrollWidth - innerWidth);
      hs.style.height = innerHeight + hsDist + 'px';
    } else { hs.style.height = ''; hsTrack.style.transform = ''; hsDist = 0; }
  }
  function frame() {
    ticking = false;
    const vh = innerHeight;
    onHeader();
    revealCheck();
    par.forEach(({ el, f, box }) => {
      const r = box.getBoundingClientRect();
      if (r.bottom < -100 || r.top > vh + 100) return;
      const p = clamp((r.top + r.height / 2 - vh / 2) / (vh / 2 + r.height / 2), -1, 1);
      el.style.translate = `0 ${(p * r.height * f * 0.45).toFixed(1)}px`;
    });
    if (hs && hsDist) {
      const r = hs.getBoundingClientRect();
      const p = clamp(-r.top / hsDist);
      hsTrack.style.transform = `translate3d(${(-p * hsDist).toFixed(1)}px,0,0)`;
      const n = hsTrack.children.length;
      hsCount.textContent = String(Math.min(n, Math.floor(p * n) + 1)).padStart(2, '0');
      hsBar.style.setProperty('--p', p.toFixed(3));
    }
    if (rings) {
      const max = document.documentElement.scrollHeight - vh;
      rings.style.setProperty('--p', (max > 0 ? clamp(scrollY / max) : 0).toFixed(3));
      rings.classList.toggle('is-on', scrollY > vh * 0.8);
    }
    if (mbar) {
      const end = endEl ? endEl.getBoundingClientRect().top : Infinity;
      mbar.classList.toggle('is-on', scrollY > vh * 0.6 && end > vh * 0.9 && !document.body.classList.contains('menu-open'));
    }
    if (tl) {
      const r = tl.getBoundingClientRect();
      tl.style.setProperty('--p', clamp((vh * 0.62 - r.top) / r.height).toFixed(3));
    }
    if (word) {
      const r = word.getBoundingClientRect();
      if (r.top < vh) word.style.setProperty('--fill', (clamp((vh - r.top) / (r.height * 1.1)) * 100).toFixed(1) + '%');
    }
  }
  if (hs) {
    hsTrack.addEventListener('scroll', () => {
      if (hsDist) return;
      const max = hsTrack.scrollWidth - hsTrack.clientWidth; const p = max > 0 ? clamp(hsTrack.scrollLeft / max) : 0; const n = hsTrack.children.length;
      hsCount.textContent = String(Math.min(n, Math.round(p * (n - 1)) + 1)).padStart(2, '0');
      hsBar.style.setProperty('--p', Math.max(1 / n, p).toFixed(3));
    }, { passive: true });
  }
  let ticking = false;
  const req = () => { if (!ticking) { ticking = true; requestAnimationFrame(frame); } };
  addEventListener('scroll', req, { passive: true });
  addEventListener('resize', () => { measure(); req(); });
  addEventListener('load', () => { measure(); req(); });
  measure(); frame();

  /* ---------- Ziehen zum Scrollen & Karussell ---------- */
  $$('[data-drag]').forEach((el) => {
    let down = false; let sx = 0; let sl = 0; let moved = false;
    el.addEventListener('pointerdown', (e) => { if (e.pointerType !== 'mouse' || e.button !== 0) return; down = true; moved = false; sx = e.clientX; sl = el.scrollLeft; });
    addEventListener('pointermove', (e) => {
      if (!down) return;
      const dx = e.clientX - sx;
      if (Math.abs(dx) > 5 && !moved) { moved = true; el.classList.add('is-dragging'); }
      if (moved) el.scrollLeft = sl - dx;
    });
    addEventListener('pointerup', () => { if (!down) return; down = false; setTimeout(() => el.classList.remove('is-dragging'), 0); });
    el.addEventListener('click', (e) => { if (moved) { e.preventDefault(); e.stopPropagation(); } }, true);
    el.addEventListener('dragstart', (e) => e.preventDefault());
  });
  $$('[data-carousel]').forEach((track) => {
    const sec = track.closest('section'); const prev = $('[data-prev]', sec); const next = $('[data-next]', sec);
    if (!prev || !next) return;
    const step = () => (track.firstElementChild.getBoundingClientRect().width + 24) * (innerWidth > 900 ? 2 : 1);
    const upd = () => { prev.disabled = track.scrollLeft < 8; next.disabled = track.scrollLeft > track.scrollWidth - track.clientWidth - 8; };
    prev.addEventListener('click', () => track.scrollBy({ left: -step(), behavior: 'smooth' }));
    next.addEventListener('click', () => track.scrollBy({ left: step(), behavior: 'smooth' }));
    track.addEventListener('scroll', upd, { passive: true }); upd();
  });

  /* ---------- Inhaltsverzeichnis ---------- */
  const tocLinks = $$('.toc a');
  if (tocLinks.length) {
    const map = new Map(tocLinks.map((a) => [a.getAttribute('href').slice(1), a]));
    const tio = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) tocLinks.forEach((a) => a.classList.toggle('is-active', a === map.get(e.target.id))); });
    }, { rootMargin: '-30% 0px -60% 0px' });
    map.forEach((_, id) => { const s = document.getElementById(id); if (s) tio.observe(s); });
  }

  /* ---------- Lightbox ---------- */
  const lb = $('.lb');
  const items = $$('[data-lightbox]');
  if (lb && items.length) {
    const img = $('img', lb); const cap = $('.lb__cap', lb); let group = []; let idx = 0;
    const show = (i) => { idx = (i + group.length) % group.length; img.src = group[idx].href; img.alt = group[idx].dataset.cap || ''; cap.textContent = `${group[idx].dataset.cap || ''} · ${idx + 1} / ${group.length}`; };
    items.forEach((a) => a.addEventListener('click', (e) => {
      e.preventDefault();
      group = $$('[data-lightbox]', a.parentElement);
      show(group.indexOf(a));
      lb.showModal();
    }));
    $('.lb__x', lb).addEventListener('click', () => lb.close());
    $('.lb__prev', lb).addEventListener('click', () => show(idx - 1));
    $('.lb__next', lb).addEventListener('click', () => show(idx + 1));
    lb.addEventListener('click', (e) => { if (e.target === lb) lb.close(); });
    lb.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft') show(idx - 1); if (e.key === 'ArrowRight') show(idx + 1); });
  }

  /* ---------- Cursor & magnetische Buttons ---------- */
  if (fine && !reduced) {
    const cur = $('.cursor'); const lab = $('span', cur);
    let x = -100; let y = -100; let tx = x; let ty = y; let run = false;
    const loop = () => {
      x += (tx - x) * 0.2; y += (ty - y) * 0.2;
      cur.style.setProperty('--x', x.toFixed(1) + 'px'); cur.style.setProperty('--y', y.toFixed(1) + 'px');
      if (Math.abs(tx - x) + Math.abs(ty - y) > 0.3) requestAnimationFrame(loop); else run = false;
    };
    addEventListener('pointermove', (e) => {
      tx = e.clientX; ty = e.clientY;
      const t = e.target.closest && e.target.closest('[data-cursor]');
      cur.classList.toggle('is-on', !!t && !document.querySelector('.is-dragging'));
      if (t) lab.textContent = t.dataset.cursor;
      if (!run) { run = true; requestAnimationFrame(loop); }
    }, { passive: true });
  }

  /* ---------- Anfrage-Assistent in drei Schritten ---------- */
  const wz = $('[data-wizard]');
  if (wz) {
    wz.classList.add('is-wizard');
    const steps = $$('.wz__step', wz); const back = $('[data-back]', wz); const next = $('[data-next]', wz); const send = $('button[type=submit]', wz);
    let cur = 0;
    const sync = (focus) => {
      steps.forEach((st, i) => { st.hidden = i !== cur; });
      back.hidden = cur === 0; next.hidden = cur === steps.length - 1; send.hidden = cur !== steps.length - 1;
      $('.wz__count b', wz).textContent = cur + 1;
      $('.wz__bar', wz).style.setProperty('--p', ((cur + 1) / steps.length).toFixed(2));
      const key = ($('input[name=bereich]:checked', wz) || {}).dataset;
      $$('.wz__opts', wz).forEach((o) => { const on = key && o.dataset.for === key.key; o.hidden = !on; $$('input', o).forEach((i) => { i.disabled = !on; if (!on) i.checked = false; }); });
      const lg = $('legend', steps[1]); const has = $$('.wz__opts', wz).some((o) => !o.hidden);
      if (lg) lg.textContent = has ? 'Was sollen wir übernehmen?' : 'Ein paar Eckdaten';
      if (focus) { const f = $('input:not([type=hidden]):not(:disabled), select, textarea', steps[cur]); if (f) f.focus({ preventScroll: true }); }
    };
    next.addEventListener('click', () => { cur = Math.min(cur + 1, steps.length - 1); sync(true); });
    back.addEventListener('click', () => { cur = Math.max(cur - 1, 0); sync(true); });
    wz.addEventListener('reset', () => setTimeout(() => { cur = 0; sync(false); }, 0));
    wz.addEventListener('change', (e) => { if (e.target.name === 'bereich') sync(false); });
    sync(false);
  }

  /* ---------- Bereiche: auf dem Handy als aufklappbare Zeilen ---------- */
  $$('.idx__name').forEach((a) => a.addEventListener('click', (e) => {
    if (innerWidth >= 900) return;
    e.preventDefault();
    const row = a.closest('.idx__row'); const open = !row.classList.contains('is-open');
    $$('.idx__row.is-open').forEach((r) => { r.classList.remove('is-open'); $('.idx__name', r).setAttribute('aria-expanded', 'false'); });
    row.classList.toggle('is-open', open); a.setAttribute('aria-expanded', String(open));
  }));

  /* ---------- Bereiche am Desktop: Name überfahren, Vorschau rechts wechselt ---------- */
  $$('.idx__row').forEach((row) => {
    const on = () => { if (innerWidth < 900) return; $$('.idx__row.is-active').forEach((r) => r.classList.remove('is-active')); row.classList.add('is-active'); };
    row.addEventListener('pointerenter', on);
    row.addEventListener('focusin', on);
  });

  /* ---------- Saison: aktueller Monat ---------- */
  const month = new Date().getMonth() + 1;
  const now = $('[data-now]');
  if (now) {
    const hits = $$('.now__links a', now).filter((a) => { const on = a.dataset.m.split(' ').includes(String(month)); a.hidden = !on; return on; });
    if (hits.length) {
      // Laufband: sichtbare Leistungen einmal verdoppeln, damit die Schleife nahtlos läuft
      const run = document.createElement('span'); run.className = 'now__run'; run.style.setProperty('--dur', hits.length * 4.5 + 's');
      hits.forEach((x) => run.append(x));
      hits.forEach((x) => { const c = x.cloneNode(true); c.classList.add('now__clone'); c.setAttribute('aria-hidden', 'true'); c.tabIndex = -1; run.append(c); });
      $('.now__links', now).replaceChildren(run);
    }
    if (hits.length) { $('[data-month]', now).textContent = ['Januar', 'Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'][month - 1]; now.hidden = false; }
  }
  $$('[data-cal] tr').forEach((tr) => { const c = tr.children[month]; if (c && tr.children.length === 13) c.classList.add('is-now'); });

  /* ---------- Maschinenpark filtern ---------- */
  const filt = $('[data-filter]');
  if (filt) {
    const items = $$('.mcards > details'); const sel = $('[data-brand]', filt); let sector = '';
    const apply = () => {
      let n = 0;
      items.forEach((d) => { const ok = (!sector || d.dataset.sectors.split(' ').includes(sector)) && (!sel.value || d.dataset.brand === sel.value); d.hidden = !ok; if (ok) n++; });
      $('.filt__count b', filt).textContent = n; $('.filt__none').hidden = n > 0;
    };
    $$('[data-sector]', filt).forEach((b) => b.addEventListener('click', () => { sector = b.dataset.sector; $$('[data-sector]', filt).forEach((x) => x.classList.toggle('is-on', x === b)); apply(); }));
    sel.addEventListener('change', apply);
  }

  /* ---------- Bild wächst beim Seitenwechsel in den Kopf der Zielseite ---------- */
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('.feat__item, .slist a, .idx__img, .show__item, .newsf__main, .row__media, .ncard');
    const img = a && $('img', a);
    if (!img) return;
    $$('.phero__media img').forEach((im) => { im.style.viewTransitionName = 'none'; });
    img.style.viewTransitionName = 'hero-img';
  }, true);

  /* ---------- Kontaktformular: Versand über den Server, sonst E-Mail-Programm ---------- */
  const form = $('[data-mailto]');
  if (form) {
    const note = $('.kform__note', form); const btnEl = $('button[type=submit]', form);
    const say = (t, cls) => { note.textContent = t; note.className = 'kform__note' + (cls ? ' ' + cls : ''); };
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      let ok = true;
      $$('[required]', form).forEach((f) => {
        const bad = f.type === 'checkbox' ? !f.checked : f.type === 'email' ? !/^\S+@\S+\.\S+$/.test(f.value.trim()) : !f.value.trim();
        f.classList.toggle('is-invalid', bad); if (bad && ok) { f.focus(); ok = false; }
      });
      if (!ok) { say('Bitte füllen Sie die mit * markierten Felder aus und bestätigen Sie die Einwilligung.', 'is-error'); return; }
      const d = new FormData(form);
      if (d.get('website')) return;
      btnEl.disabled = true; say('Anfrage wird gesendet …');
      let sent = false;
      try {
        const r = await fetch(form.getAttribute('action'), { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(d).toString() });
        sent = r.ok;
      } catch (err) { sent = false; }
      btnEl.disabled = false;
      if (sent) { form.reset(); say('Vielen Dank! Ihre Anfrage ist bei uns eingegangen. Wir melden uns bei Ihnen.', 'is-ok'); return; }
      const subject = `Anfrage ${d.get('bereich')} – ${d.get('name')}`;
      const names = { leistung: 'Leistung', umfang: 'Umfang', ort: 'Einsatzort', zeitraum: 'Zeitraum', name: 'Name', telefon: 'Telefon', email: 'E-Mail', bereich: 'Bereich' };
      const rows = Object.keys(names).map((k) => [names[k], d.getAll(k).filter(Boolean).join(', ')]).filter((r) => r[1]);
      const body = `${d.get('nachricht') || 'Anfrage über die Website'}\n\n—\n${rows.map((r) => r.join(': ')).join('\n')}`;
      location.href = `mailto:${form.dataset.mailto}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
      say('Der direkte Versand hat nicht geklappt. Wir haben stattdessen Ihr E-Mail-Programm mit der vorbereiteten Nachricht geöffnet – bitte senden Sie sie dort ab oder rufen Sie uns an.', 'is-error');
    });
  }
})();
