import { api, melde, el } from './common.js';
const m = el('m'), f = el('f');
try {
  const s = await api('/api/public/bewerbung');
  el('tage').textContent = s.aufbewahrung_tage; el('tage2').textContent = s.aufbewahrung_tage;
  if (s.aktiv) f.hidden = false; else melde(m, 'Im Moment nehmen wir keine Bewerbungen an. Schauen Sie gern später wieder vorbei.', 'info');
} catch (x) { melde(m, x.message); }
f.addEventListener('submit', async (e) => {
  e.preventDefault();
  const v = (i) => el(i).value.trim() || null;
  try {
    await api('/api/public/bewerbung', { method: 'POST', body: { name: el('name').value.trim(), email: el('email').value.trim(), telefon: v('telefon'), ort: v('ort'), erfahrung: v('erfahrung'), nachricht: v('nachricht'), einwilligung: el('ok').checked, website: el('website').value } });
    f.hidden = true; melde(m, 'Vielen Dank! Wir haben Ihre Bewerbung erhalten und melden uns bei Ihnen.', 'ok');
  } catch (x) { melde(m, x.message); }
});
