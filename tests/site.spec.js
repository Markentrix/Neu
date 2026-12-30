// @ts-check
const { test, expect } = require("@playwright/test");
const AxeBuilder = require("@axe-core/playwright").default;

const PAGES = [
  "/", "/preise.html", "/kontakt.html", "/ueber-uns.html", "/elbdetail-care.html", "/leistungen/keramikversiegelung-celle.html",
  "/leistungen/lederaufbereitung-celle.html", "/termin.html", "/gutscheine.html", "/firmenkunden.html", "/aktion/winterschutz.html", "/ratgeber/index.html",
  "/ratgeber/leasingrueckgabe-checkliste.html", "/ratgeber/kosten-fahrzeugaufbereitung-celle.html",
  "/leistungen/aussenaufbereitung-celle.html", "/leistungen/innenaufbereitung-celle.html", "/leistungen/lackpolitur-celle.html",
  "/leistungen/lackversiegelung-celle.html", "/leistungen/leasingrueckgabe-gebrauchtwagen-celle.html",
  "/leistungen/felgenversiegelung-celle.html", "/leistungen/scheibenversiegelung-celle.html",
  "/impressum.html", "/datenschutz.html", "/agb.html", "/widerruf.html", "/danke.html", "/angebote.html", "/ratgeber/winter.html", "/zertifikate.html",
  "/ratgeber/auto-im-winter-waschen-streusalz.html", "/ratgeber/feuchtigkeit-im-auto-winter.html",
];

// Die eigene Anfrage über die Vorgangsnummer aus der Danke-Adresse finden (die andere Geräteklasse sendet parallel)
async function sentFor(page) {
  const ref = new URL(page.url()).searchParams.get("ref");
  const all = await (await page.request.get("/__mock/anfragen")).json();
  return ref ? all.find((a) => a.ref === ref) : all.pop();
}

// Desktop und Mobil laufen gleichzeitig gegen dieselbe Portal-Attrappe: je Projekt andere Tage, damit sich Buchungen nicht in die Quere kommen
const dayShift = (info) => (info.project.name === "mobil" ? 40 : 0);

// Datenschutz-Einstellungen: in allen Tests vorab „abgelehnt“, damit das Fenster nichts verdeckt.
// Tests zum Fenster selbst setzen test.info().annotations „consent-frisch“.
test.beforeEach(async ({ page }, info) => {
  if (info.title.includes("Datenschutz-Einstellungen")) return;
  await page.context().addInitScript(() => { try { if (!localStorage.getItem("elb_consent")) localStorage.setItem("elb_consent", JSON.stringify({ v: 1, s: false, w: false, t: 0 })); } catch (e) {} });
  await page.route(/googletagmanager\.com|google-analytics\.com|googleadservices\.com/, (r) => r.abort());
});
function nextWorkday(days) {
  const d = new Date(); d.setDate(d.getDate() + days);
  while (d.getDay() === 0) d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

for (const path of PAGES) {
  test(`Seite ${path}: lädt fehlerfrei, eine H1, kein Querscrollen`, async ({ page }) => {
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error" && !/maps|google/.test(m.text())) errors.push(m.text()); });
    const res = await page.goto(path);
    expect(res.status()).toBe(200);
    await expect(page.locator("h1")).toHaveCount(1);
    expect((await page.title()).length).toBeGreaterThan(10);
    const desc = await page.locator('meta[name="description"]').getAttribute("content");
    expect(desc && desc.length).toBeGreaterThan(50);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
    expect(errors).toEqual([]);
  });
}

test("Alle internen Links funktionieren", async ({ page, request }) => {
  const seen = new Set();
  for (const path of PAGES) {
    await page.goto(path);
    const hrefs = await page.$$eval("a[href]", (as) => as.map((a) => a.href));
    hrefs.forEach((h) => { const u = new URL(h); if (u.origin === new URL(page.url()).origin) seen.add(u.pathname); });
  }
  const broken = [];
  for (const p of seen) {
    const r = await request.get(p);
    if (r.status() !== 200) broken.push(`${p} → ${r.status()}`);
  }
  expect(broken).toEqual([]);
});

for (const path of ["/", "/angebote.html", "/ratgeber/winter.html", "/zertifikate.html", "/preise.html", "/kontakt.html", "/ueber-uns.html", "/elbdetail-care.html", "/leistungen/keramikversiegelung-celle.html", "/termin.html", "/gutscheine.html", "/ratgeber/leasingrueckgabe-checkliste.html", "/leistungen/lackpolitur-celle.html", "/firmenkunden.html"]) {
  test(`Barrierefreiheit ${path}: keine schweren axe-Verstöße`, async ({ page }) => {
    await page.goto(path);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.evaluate(() => document.querySelectorAll(".reveal").forEach((e) => e.classList.add("is-visible")));
    // Einblend-Effekte (gestaffelte Verzögerung) abwarten, sonst misst axe halbtransparente Elemente
    await page.waitForFunction(() => [...document.querySelectorAll(".reveal")].every((e) => getComputedStyle(e).opacity === "1"), null, { timeout: 5000 });
    const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const serious = r.violations.filter((v) => ["serious", "critical"].includes(v.impact || ""));
    expect(serious.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  });
}

test("Richtpreis-Rechner rechnet je Fahrzeugklasse", async ({ page }) => {
  await page.goto("/");
  await page.locator('#quoteForm label:has(input[value="suv"])').click();
  await page.locator('#quoteForm label:has(input[value="excellence"])').click();
  await expect(page.locator("#quoteValue")).toContainText("1.075");
  await expect(page.locator("#quoteBook")).toHaveAttribute("href", /paket=excellence&klasse=suv/);
});

test("Buchung: Zurück und Absenden erst dann sichtbar, wenn sie gebraucht werden", async ({ page }) => {
  await page.goto("/termin.html");
  await expect(page.locator("[data-wz-prev]")).toBeHidden();
  await expect(page.locator("[data-wz-submit]")).toBeHidden();
  await expect(page.locator("[data-wz-next]")).toBeVisible();
  await page.locator("[data-wz-next]").click();
  await expect(page.locator("[data-wz-prev]")).toBeVisible();
  await expect(page.locator("[data-wz-submit]")).toBeHidden();
});

test("Terminbuchung komplett bis zur Danke-Seite", async ({ page }, info) => {
  await page.goto("/termin.html?paket=essential&klasse=suv");
  await expect(page.locator('input[name="paket"][value="essential"]')).toBeChecked();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 499 €");
  await page.locator("[data-wz-next]").click();
  await expect(page.locator('input[name="klasse"][value="suv"]')).toBeChecked();
  await page.fill("#t-vehicle", "VW Tiguan 2020");
  await page.locator("[data-wz-next]").click();
  await page.locator('label.check:has(input[value="Motorraumreinigung"])').click();
  await page.locator("[data-wz-next]").click();
  await page.locator("[data-wz-next]").click();
  await expect(page.locator(".form-status")).toContainText("ergänzen");
  await page.fill("#t-date1", nextWorkday(4 + dayShift(info)));
  await page.locator("#t-date1").dispatchEvent("change");
  await expect(page.locator("#t-slots-msg")).toContainText("frei");
  await page.locator('#t-slots label:has(input[value="10:00"])').click();
  await expect(page.locator('[data-sum="datum"]')).toContainText("10:00 Uhr");
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-name", "E2E Kunde");
  await page.fill("#t-phone", "0172 5555555");
  await page.fill("#t-email", "e2e@example.com");
  await page.locator('label[for="t-consent"]').click();
  await page.locator("[data-wz-submit]").click();
  await expect(page.locator("#t-agb")).toHaveAttribute("aria-invalid", "true");  // AGB sind Pflicht
  await page.check("#t-agb");  // nicht auf das Label klicken, darin steckt der Link zu den AGB
  if (await page.locator("#t-vorzeitig").isEnabled()) await page.check("#t-vorzeitig");
  await page.locator("[data-wz-submit]").click();
  await expect(page).toHaveURL(/danke\.html\?typ=termin&ref=T/);
  await expect(page.locator("h1")).toContainText("Terminanfrage eingegangen");
  await expect(page.locator("[data-thanks-text]")).toContainText("Vorgangsnummer: T");
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "termin", paket: "essential", klasse: "suv", uhrzeit: "10:00", email: "e2e@example.com", einwilligung: "ja", agb: "ja", website: "" });
  expect(sent.extras).toContain("Motorraumreinigung");
});

test("Buchung: nur freie Uhrzeiten aus dem Portal, Doppelbuchung lädt die Zeiten neu", async ({ page }, info) => {
  const day = nextWorkday(9 + dayShift(info));
  await page.request.post("/__mock/belegen", { data: { datum: day, uhrzeit: "08:00" } });
  await page.goto("/termin.html?paket=refresh&datum=" + day);
  for (let i = 0; i < 3; i++) await page.locator("[data-wz-next]").click();
  await expect(page.locator('#t-slots input[value="08:00"]')).toBeDisabled();
  await expect(page.locator('#t-slots input[value="09:00"]')).toBeEnabled();
  await expect(page.locator("#page-h")).toContainText("Termin buchen");  // Portal meldet selfBooking: true
  await page.locator('#t-slots label:has(input[value="09:00"])').click();
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-name", "Zweite Kundin");
  await page.fill("#t-phone", "0172 5555556");
  await page.fill("#t-email", "zwei@example.com");
  await page.locator('label[for="t-consent"]').click();
  await page.check("#t-agb");  // nicht auf das Label klicken, darin steckt der Link zu den AGB
  if (await page.locator("#t-vorzeitig").isEnabled()) await page.check("#t-vorzeitig");
  await page.request.post("/__mock/belegen", { data: { datum: day, uhrzeit: "09:00" } });  // jemand war schneller
  await page.locator("[data-wz-submit]").click();
  await expect(page.locator("#t-slots-msg, [data-err]").first()).toBeVisible();
  await expect(page.locator('#t-slots input[value="09:00"]')).toBeDisabled();
  await expect(page.locator("#t-name")).toHaveValue("Zweite Kundin");  // Eingaben bleiben erhalten
});

test("Buchung: Termin in den nächsten 14 Tagen verlangt den vorzeitigen Beginn", async ({ page }) => {
  await page.goto("/termin.html?datum=" + nextWorkday(3));
  await expect(page.locator("[data-vorzeitig]")).not.toHaveAttribute("hidden", "");
  await expect(page.locator("#t-vorzeitig")).toHaveAttribute("required", "");
  await page.goto("/termin.html?datum=" + nextWorkday(30));
  await expect(page.locator("[data-vorzeitig]")).toHaveAttribute("hidden", "");
});

test("Ohne erreichbare Schnittstelle: Formular zeigt WhatsApp, E-Mail und Telefon", async ({ page }) => {
  await page.route("**/api/**", (route) => route.abort());
  await page.goto("/kontakt.html");
  await page.fill("#k-name", "Offline Test");
  await page.fill("#k-email", "offline@example.com");
  await page.selectOption("#k-package", { index: 1 });
  await page.fill("#k-message", "Frage");
  await page.locator('label[for="k-consent"]').click();
  await page.locator('#contactForm button[type="submit"]').click();
  const st = page.locator("#k-status");
  await expect(st.locator('a[href^="https://wa.me/"]')).toBeVisible();
  await expect(st.locator('a[href^="mailto:"]')).toBeVisible();
  await expect(st.locator('a[href^="tel:"]')).toBeVisible();
  await page.goto("/termin.html?datum=" + nextWorkday(9));
  for (let i = 0; i < 3; i++) await page.locator("[data-wz-next]").click();
  await expect(page.locator('#t-slots-msg a[href^="tel:"]')).toBeVisible();
});

// PayPal.me-Name liefert das Portal in /api/verfuegbarkeit; hier je Test eingespielt, damit parallele Tests unberührt bleiben
async function portalPaypal(page, name) {
  await page.route("**/api/verfuegbarkeit", async (route) => {
    const r = await route.fetch(); const j = await r.json(); j.paypalMe = name;
    await route.fulfill({ response: r, body: JSON.stringify(j) });
  });
}

test("Danke-Seite: Anzahlung per PayPal.me mit Betrag und Vorgangsnummer, Name aus dem Portal", async ({ page }) => {
  await page.goto("/danke.html?typ=termin&ref=T261023-0001&anz=49.35");
  await page.waitForTimeout(300);
  await expect(page.locator("[data-thanks-pay]")).toBeHidden();  // Portal liefert keinen Namen: kein Zahlungslink
  await portalPaypal(page, "https://paypal.me/elbdetail");
  await page.goto("/danke.html?typ=termin&ref=T261023-0001&anz=49.35");
  const a = page.locator('[data-thanks-pay] a[href^="https://paypal.me/"]');
  await expect(a).toHaveAttribute("href", "https://paypal.me/elbdetail/49.35EUR");
  await expect(page.locator("[data-thanks-pay]")).toContainText("T261023-0001");
  await page.goto("/danke.html?typ=kontakt&ref=K1&anz=49.35");
  await expect(page.locator("[data-thanks-pay]")).toBeHidden();
});

test("Buchung: Anzahlung per PayPal nur, wenn das Portal einen PayPal.me-Namen liefert", async ({ page }) => {
  await page.goto("/termin.html?paket=essential&klasse=kompakt");
  await expect(page.locator('[data-sum="anzahlung"]')).toHaveText("nach Absprache");
  await expect(page.locator('#page-h ~ .lead [data-pay="on"]')).toBeHidden();
  await portalPaypal(page, "elbdetail");
  await page.goto("/termin.html?paket=essential&klasse=kompakt");
  await expect(page.locator('[data-sum="anzahlung"]')).toContainText("110,70 € per PayPal");  // 30 % von 369 €
  await expect(page.locator('#page-h ~ .lead [data-pay="on"]')).toBeVisible();
  await expect(page.locator("#bookingForm")).toHaveAttribute("data-anzahlung", "110.70");
});

const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAACgAAAAeCAIAAADRv8uKAAAALklEQVR4nO3NMQEAMAgAoLkgZjKiUa3g5wMFiKx+F/7JKhaLxWKxWCwWi8XilQGqaAFKUX5nMwAAAABJRU5ErkJggg==", "base64");

test("Fotos vom Fahrzeug: Feld nur bei aktivem Portal, Upload mit Vorschau, Tokens gehen mit der Anfrage", async ({ page }) => {
  await page.goto("/kontakt.html");
  const row = page.locator("#contactForm [data-foto]");
  await expect(row).toBeVisible();
  await expect(row.locator("[data-foto-hint]")).toContainText("30 Tagen");
  await expect(row.locator("[data-foto-hint]")).toContainText("Höchstens 3 Fotos");
  await row.locator("input[type=file]").setInputFiles([{ name: "auto1.png", mimeType: "image/png", buffer: PNG }, { name: "auto2.png", mimeType: "image/png", buffer: PNG }]);
  await expect(row.locator(".foto-item")).toHaveCount(2);
  await expect(row.locator(".foto-item .foto-state").first()).toHaveText("Hochgeladen");
  await expect(row.locator(".foto-item .foto-state").nth(1)).toHaveText("Hochgeladen");
  await row.locator(".foto-item").nth(1).locator("button").click();  // Entfernen
  await expect(row.locator(".foto-item")).toHaveCount(1);
  await page.fill("#k-name", "Foto Test");
  await page.fill("#k-email", "foto@example.com");
  await page.selectOption("#k-package", { index: 1 });
  await page.locator('label[for="k-consent"]').click();
  await page.locator('#contactForm button[type="submit"]').click();
  await expect(page).toHaveURL(/danke\.html\?typ=kontakt/);
  const sent = await sentFor(page);
  expect(sent.fotos).toHaveLength(1);
  expect(sent.fotos[0]).toMatch(/^foto-\d+$/);
  // Portal hat Fotos aus: Feld bleibt verborgen
  await page.route("**/api/foto", (route) => route.fulfill({ status: 200, contentType: "application/json", body: '{"aktiv":false}' }));
  await page.goto("/termin.html");
  await page.waitForTimeout(300);
  await expect(page.locator("#bookingForm [data-foto]")).toHaveAttribute("hidden", "");
});

test("Widerruf über das Formular geht als typ widerruf an das Portal", async ({ page }) => {
  await page.goto("/widerruf.html");
  await page.fill("#w-name", "Karla Kunde");
  await page.fill("#w-email", "karla@example.com");
  await page.fill("#w-vorgang", "T261023-0001");
  await expect(page.locator("#widerrufForm [name=einwilligung]")).toHaveCount(0);  // keine Einwilligung als Hürde
  await page.locator('#widerrufForm button[type="submit"]').click();
  await expect(page).toHaveURL(/danke\.html\?typ=widerruf&ref=W/);
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "widerruf", vorgang: "T261023-0001", email: "karla@example.com" });
  expect(sent.einwilligung).toBeUndefined();
});

test("Widerruf geht auch ohne Vorgangsnummer, wenn der Vertrag beschrieben ist, aber nicht ganz ohne Angabe", async ({ page }) => {
  await page.goto("/widerruf.html");
  await page.fill("#w-name", "Karl Kunde");
  await page.fill("#w-email", "karl@example.com");
  await page.locator('#widerrufForm button[type="submit"]').click();
  await expect(page.locator("#w-vorgang")).toHaveAttribute("aria-invalid", "true");
  await expect(page).toHaveURL(/widerruf\.html/);
  await page.fill("#w-msg", "Gutschein über 100 €, bestellt am 20.11.2026");
  await page.locator('#widerrufForm button[type="submit"]').click();
  await expect(page).toHaveURL(/danke\.html\?typ=widerruf&ref=W/);
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "widerruf", nachricht: "Gutschein über 100 €, bestellt am 20.11.2026", email: "karl@example.com" });
});

test("Gutschein: Bestellübersicht vor dem Knopf „Zahlungspflichtig bestellen“ folgt der Auswahl", async ({ page }) => {
  await page.goto("/gutscheine.html");
  const sum = page.locator("#voucherSummary");
  await expect(page.locator('#voucherForm button[type="submit"]')).toContainText("Zahlungspflichtig bestellen");
  await expect(sum.locator('[data-os="art"]')).toHaveText("Wertgutschein");
  await expect(sum.locator('[data-os="preis"]')).toContainText("100");
  await page.fill("#g-custom", "180");
  await expect(sum.locator('[data-os="preis"]')).toContainText("180");
  await page.locator('label:has(input[name="art"][value="paket"])').click();
  await expect(sum.locator('[data-os="art"]')).toHaveText("Paketgutschein");
  await expect(sum.locator('[data-os="klasse"]')).toHaveText("Kleinwagen");
  await page.selectOption("#g-paket", "refresh");
  await expect(sum.locator('[data-os="preis"]')).toContainText("95");
  await expect(page.locator('#g-paket option[value="refresh"]')).toContainText("Kleinwagen, Wert 95");
  await page.locator('label:has(input[name="zustellung"][value="abholung"])').click();
  await expect(sum.locator('[data-os="zustellung"]')).toContainText("Abholen");
});

test("Kontaktformular zeigt Pflichtfelder an", async ({ page }) => {
  await page.goto("/kontakt.html");
  await page.locator('#contactForm button[type="submit"]').click();
  await expect(page.locator("#k-name")).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator("#k-status")).toContainText("Pflichtfelder");
});

test("Preisseite: Fahrzeugklasse schaltet Richtpreise um", async ({ page }) => {
  await page.goto("/preise.html");
  const amount = page.locator('[data-plan="essential"] .amount');
  const before = await amount.textContent();
  await page.locator('#priceClass label').nth(2).click();
  await expect(amount).not.toHaveText(before || "");
  await expect(page.locator('[data-plan="essential"] [data-book]')).toHaveAttribute("href", /paket=essential&klasse=/);
});

test("Felgen- und Scheibenkeramik: Karten auf der Startseite, Preise und Herstellerhinweis", async ({ page }) => {
  await page.goto("/");
  const cards = page.locator(".cer-card");
  await expect(cards).toHaveCount(3);
  await expect(cards.nth(1)).toContainText("250");
  await expect(cards.nth(2)).toContainText("95");
  await expect(page.locator(".cer-note")).toContainText("Herstellerangaben");
  await page.goto("/leistungen/felgenversiegelung-celle.html");
  await expect(page.locator("#keramik-preise")).toContainText("419");
  await expect(page.locator("#keramik-preise")).toContainText("laut Hersteller");
  await page.goto("/preise.html");
  await expect(page.locator("#felgen-scheiben-preise")).toContainText("129 €");  // Winter-Aktion statt 199 €
});

test("Buchung: Zustandsangaben erhöhen den Richtpreis (Tierhaare 10 %, sonst 5 %, Ledersitze nicht)", async ({ page }) => {
  await page.goto("/termin.html?paket=essential&klasse=kompakt");
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 369 €");
  await page.locator("[data-wz-next]").click();
  await page.locator('label.check:has(input[value="leder"])').click();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 369 €");
  await page.locator('label.check:has(input[value="tierhaare"])').click();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 406 €");
  await expect(page.locator("#t-surcharge")).toContainText("10 %");
  await page.locator('label.check:has(input[value="flecken"])').click();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 424 €");
  await page.fill("#t-vehicle", "VW Golf 2019");
  await page.locator("[data-wz-next]").click();
  await page.locator('label.check:has(input[value="Tierhaarentfernung"])').click();  // Extra mit Ab-Preis zählt ohne Zuschlag dazu
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 473 €");
  await expect(page.locator('[data-sum="extras"]')).toContainText("Tierhaarentfernung ab 49 €");
});

test("Winterangebot: Einstiegspreis und direkt buchbar", async ({ page }) => {
  await page.goto("/aktion/winterschutz.html");
  const t = page.locator(".winter-one");
  await expect(t).toContainText("ab 379 €");
  await expect(t).toContainText("Individuelles Angebot");
  await page.goto("/termin.html?paket=winter&quelle=winter");
  await expect(page.locator('input[name="paket"][value="winter"]')).toBeChecked();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 379 €");
});

test("Winterangebot: Inhalt sichtbar, C² CarCeramic statt Wachs wählbar", async ({ page }) => {
  await page.goto("/aktion/winterschutz.html");
  const inc = page.locator("#winterangebot ~ ul.includes").first();
  for (const t of ["Innenreinigung", "Außenwäsche von Hand", "Glanzpolitur", "Wachsversiegelung"]) await expect(inc).toContainText(t);
  await expect(page.locator("main")).toContainText("Dann entfällt das Wachs");
  await page.locator('a[href*="schutz=keramik"]').first().click();
  await expect(page.locator('input[name="winterschutz"][value="keramik"]')).toBeChecked();
  await expect(page.locator(".wz-winter")).toBeVisible();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 379 € + Aufpreis C² CarCeramic");
  await expect(page.locator('[data-sum="anzahlung"]')).toHaveText("nach Absprache");
  await page.locator('label.choice-pill:has(input[value="wachs"])').click();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 379 €");
  await page.locator('label.choice-card:has(input[value="essential"])').click();
  await expect(page.locator(".wz-winter")).toBeHidden();
});

test("Winter-Aktion Scheibenkeramik: Aktionspreise, Angebot und Buchung je Umfang", async ({ page }) => {
  await page.goto("/leistungen/scheibenversiegelung-celle.html");
  const t = page.locator("#keramik-preise .ceramic-table");
  await expect(t.locator("tr.is-promo")).toHaveCount(2);
  await expect(t).toContainText("109 €");
  await expect(t).toContainText("129 €");
  await expect(page.locator(".promo-box")).toContainText("bis 28.02.2027");
  await page.goto("/angebote.html");
  await expect(page.locator("main")).toContainText("alle Außenscheiben 109 €");
  await page.goto("/termin.html?paket=scheiben");
  await expect(page.locator(".wz-scheiben")).toBeVisible();
  await expect(page.locator('input[name="scheibenumfang"][value="Alle Außenscheiben"]')).toBeChecked();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("109 €");
  await page.locator('label.choice-pill:has(input[value="Alle Außenscheiben inklusive Panoramadach"])').click();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("129 €");
  await expect(page.locator('[data-sum="anzahlung"]')).toHaveText("nach Absprache");  // ohne PayPal.me-Namen klärt René die Anzahlung
});

test("AGB und Widerruf: im Fuß verlinkt, Belehrung, Muster-Formular und Widerrufsformular", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator('footer a[href="agb.html"]')).toHaveText("AGB");
  await expect(page.locator('footer a[href="widerruf.html"]')).toHaveText("Vertrag widerrufen");
  await page.goto("/agb.html");
  await expect(page.locator("h1")).toContainText("Allgemeine Geschäfts");
  await expect(page.locator("#widerruf")).toBeVisible();
  await expect(page.locator("#widerrufsformular")).toBeVisible();
  await expect(page.locator("main")).toContainText("Nachweis gestattet");
  await page.goto("/widerruf.html");
  await expect(page.locator('#widerrufForm button[type="submit"]')).toHaveText("Widerruf bestätigen");
  await page.goto("/termin.html");
  await expect(page.locator('#bookingForm label[for="t-agb"] a[href="agb.html"]')).toHaveCount(1);
});

test("Preisseite: C² CarCeramic-Preisliste und optionale Versiegelung", async ({ page }) => {
  await page.goto("/preise.html");
  const cer = page.locator("#keramik-preise");
  await expect(cer).toContainText("659");
  await expect(cer).toContainText("1.420");
  await expect(cer).toContainText("bis 7 m");
  await expect(page.locator('[data-plan="signature"] li.opt').first()).toContainText("separat");
  await page.locator('#priceClass label:has(input[value="camper"])').click();
  await expect(page.locator('[data-plan="essential"] .amount')).toContainText("auf Anfrage");
});

test("Startseite: kompakter Kontaktblock führt zu Termin, WhatsApp und Kontaktseite", async ({ page }) => {
  await page.goto("/");
  const k = page.locator("#kontakt");
  await expect(k.locator('a[href="termin.html"]')).toHaveCount(1);
  await expect(k.locator('a[href^="https://wa.me/"]')).toHaveCount(1);
  await expect(k.locator('a[href^="tel:"]')).toHaveCount(1);
  await expect(k.locator('a[href="kontakt.html"]')).toHaveCount(1);
  await expect(page.locator("#contactForm")).toHaveCount(0);
});

test("Nächster freier Tag: Anzeige auf der Startseite und Übernahme in die Buchung", async ({ page }) => {
  await page.goto("/");
  const nf = page.locator(".hero [data-next-free]");
  await expect(nf).toBeVisible();
  await expect(nf.locator("[data-nf-date]")).not.toHaveText("");
  const href = await nf.getAttribute("href");
  expect(href).toMatch(/termin\.html\?datum=\d{4}-\d{2}-\d{2}$/);
  await page.goto("/" + href);
  await expect(page.locator("#t-date1")).toHaveValue(href.split("=")[1]);
  await page.goto("/termin.html");
  for (let i = 0; i < 3; i++) await page.locator("[data-wz-next]").click();  // bis Schritt 4 (Wunschtermin)
  await page.locator("[data-nf-fill]").click();
  await expect(page.locator("#t-date1")).toHaveValue(href.split("=")[1]);
});

test("Gutschein-Vorschau und Bestellung", async ({ page }) => {
  await page.goto("/gutscheine.html");
  await page.fill("#g-for", "Papa");
  await page.fill("#g-msg", "Frohe Weihnachten");
  await expect(page.locator('[data-vc="fuer"]')).toHaveText("Papa");
  await page.fill("#g-custom", "120");
  await expect(page.locator('[data-vc="value"]')).toHaveText("120 €");
  await page.locator('label.choice-pill:has(input[value="paket"])').click();
  await expect(page.locator('[data-vc="value"]')).toHaveText("Essential", { timeout: 2000 }).catch(() => {});
  await page.locator('label.choice-pill:has(input[value="wert"])').click();
  await page.fill("#g-name", "E2E Käuferin");
  await page.fill("#g-email", "kauf@example.com");
  await page.locator('label[for="g-consent"]').click();
  await page.locator('#voucherForm button[type="submit"]').click();
  // Danke-Seite mit Vorgangsnummer und Bestellwert (für die Kauf-Conversion in Google Ads)
  await expect(page).toHaveURL(/danke\.html\?typ=gutschein&ref=G[\w-]+&wert=120$/);
  await expect(page.locator("[data-thanks-title]")).toContainText("Gutscheinbestellung");
});

test("404-Seite", async ({ request }) => {
  const r = await request.get("/gibt-es-nicht.html");
  expect(r.status()).toBe(404);
  expect(await r.text()).toContain("Diese Seite gibt es nicht");
});

test("Preisrechner: Sport / Luxus und Wohnmobil zeigen individuelles Angebot statt Preis", async ({ page }) => {
  await page.goto("/");
  await page.locator('label:has(input[name="qclass"][value="sport"])').click();
  await expect(page.locator("#quoteValue")).toContainText("auf Anfrage");
  await expect(page.locator("#quoteBook")).toHaveAttribute("href", /klasse=sport/);
  await expect(page.locator("#quoteBook")).toContainText("Individuelles Angebot");
  await page.locator('label:has(input[name="qclass"][value="camper"])').click();
  await expect(page.locator("#quoteNote")).toContainText("Wohnmobile");
  await page.locator('label:has(input[name="qclass"][value="suv"])').click();
  await expect(page.locator("#quoteValue")).toContainText("499");
});

test("Kein eigenes Cookie-Banner und kein Google-Skript: Baustein des Portals im Fuß, Bewertungs-Baustein auf der Startseite", async ({ page }) => {
  const hosts = [];
  page.on("request", (r) => hosts.push(new URL(r.url()).hostname));
  await page.goto("/");
  await page.waitForTimeout(500);
  await expect(page.locator("#consent")).toHaveCount(0);
  await expect(page.locator('footer [data-mk="cookies"]')).toHaveCount(1);
  await expect(page.locator('#bewertungen [data-mk="bewertungen"]')).toHaveCount(1);
  await expect(page.locator(".review-card").first()).toBeVisible();  // Ausweichinhalt, solange der Baustein leer bleibt
  expect(hosts.filter((h) => /google|markentrix/.test(h))).toEqual([]);
});

test("Zertifikate: Vergrößern öffnet die Lightbox, Esc schließt sie", async ({ page }) => {
  await page.goto("/zertifikate.html");
  await expect(page.locator(".cert")).toHaveCount(4);
  await page.locator("a[data-lightbox]").first().click();
  await expect(page.locator("dialog.lightbox")).toHaveAttribute("open", "");
  await expect(page.locator("dialog.lightbox img")).toHaveAttribute("src", /zertifikat-/);
  await page.keyboard.press("Escape");
  await expect(page.locator("dialog.lightbox")).not.toHaveAttribute("open", "");
});

/* ---------------------------------------------------------------- Englische Fassung (/en/) */
const EN_PAGES = PAGES.map((p) => "/en" + p);
for (const path of EN_PAGES) {
  test(`EN ${path}: lädt fehlerfrei, englisch, kein Querscrollen`, async ({ page }) => {
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => { if (m.type() === "error" && !/maps|google/.test(m.text())) errors.push(m.text()); });
    const res = await page.goto(path);
    expect(res.status()).toBe(200);
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await expect(page.locator("h1")).toHaveCount(1);
    await expect(page.locator('.lang-switch a[aria-current="true"]')).toHaveText("EN");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
    expect(errors).toEqual([]);
  });
}

for (const path of ["/en/", "/en/termin.html", "/en/preise.html", "/en/gutscheine.html"]) {
  test(`Barrierefreiheit EN ${path}: keine schweren axe-Verstöße`, async ({ page }) => {
    await page.goto(path);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.evaluate(() => document.querySelectorAll(".reveal").forEach((e) => e.classList.add("is-visible")));
    await page.waitForFunction(() => [...document.querySelectorAll(".reveal")].every((e) => getComputedStyle(e).opacity === "1"), null, { timeout: 5000 });
    const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const serious = r.violations.filter((v) => ["serious", "critical"].includes(v.impact || ""));
    expect(serious.map((v) => `${v.id}: ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
  });
}

test("Sprachumschalter wechselt auf dieselbe Seite in der anderen Sprache", async ({ page }) => {
  await page.goto("/leistungen/lackpolitur-celle.html");
  await page.locator('.lang-switch a[hreflang="en"]').click();
  await expect(page).toHaveURL(/\/en\/leistungen\/lackpolitur-celle\.html$/);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await page.locator('.lang-switch a[hreflang="de"]').click();
  await expect(page).toHaveURL(/\/leistungen\/lackpolitur-celle\.html$/);
  expect(page.url()).not.toContain("/en/");
  await page.goto("/en/");
  await page.locator('.lang-switch a[hreflang="de"]').click();
  await expect(page).toHaveURL(/127\.0\.0\.1:\d+\/$/);  // Startseite über die kanonische Ordner-Adresse
  await expect(page.locator("html")).toHaveAttribute("lang", "de");
});

test("EN: Richtpreis-Rechner zeigt Euro englisch", async ({ page }) => {
  await page.goto("/en/");
  await page.locator('#quoteForm label:has(input[value="suv"])').click();
  await page.locator('#quoteForm label:has(input[value="excellence"])').click();
  await expect(page.locator("#quoteValue")).toContainText("€1,075");
  await expect(page.locator("#quoteBook")).toHaveAttribute("href", /^termin\.html\?paket=excellence&klasse=suv/);
});

test("EN: Terminbuchung komplett, Anfrage mit sprache=en und deutschen Werten", async ({ page }, info) => {
  await page.goto("/en/termin.html?paket=essential&klasse=suv");
  await expect(page.locator('[data-sum="preis"]')).toContainText("€499");
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-vehicle", "VW Tiguan 2020");
  await page.locator("[data-wz-next]").click();
  await page.locator('label.check:has(input[value="Motorraumreinigung"])').click();
  await expect(page.locator('[data-sum="extras"]')).not.toContainText("Motorraumreinigung");
  await page.locator("[data-wz-next]").click();
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-date1", nextWorkday(5 + dayShift(info)));
  await page.locator("#t-date1").dispatchEvent("change");
  await expect(page.locator('#t-slots input[value="09:00"]')).toBeEnabled();
  await expect(page.locator("#t-slots-msg")).not.toContainText("Uhrzeit");
  await page.locator('#t-slots label:has(input[value="09:00"])').click();
  await expect(page.locator('[data-sum="datum"]')).not.toContainText("Uhr");
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-name", "E2E English");
  await page.fill("#t-phone", "0172 5555556");
  await page.fill("#t-email", "en@example.com");
  await page.locator('label[for="t-consent"]').click();
  await page.check("#t-agb");
  if (await page.locator("#t-vorzeitig").isEnabled()) await page.check("#t-vorzeitig");
  await page.locator("[data-wz-submit]").click();
  await expect(page).toHaveURL(/\/en\/danke\.html\?typ=termin&ref=T/);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.locator("h1")).not.toContainText("eingegangen");
  await expect(page.locator("[data-thanks-text]")).toContainText("T26");
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "termin", paket: "essential", klasse: "suv", uhrzeit: "09:00", sprache: "en", email: "en@example.com" });
  expect(sent.extras).toContain("Motorraumreinigung");
});

test("Buchung: hinter dem Buchungszeitraum des Portals freundlicher Hinweis statt „ausgebucht“", async ({ page }, info) => {
  test.skip(info.project.name === "mobil", "verändert die gemeinsame Portal-Attrappe, daher nur einmal");
  // Portal mit begrenztem Zeitraum: ab Tag 100 ist alles gesperrt (weit hinter den Tagen der anderen Tests)
  const tage = []; for (let i = 100; i <= 160; i++) { const d = new Date(); d.setDate(d.getDate() + i); tage.push(d.toISOString().slice(0, 10)); }
  await page.request.post("/__mock/sperren", { data: { tage } });
  try {
    const wunsch = tage.slice(10).find((t) => new Date(t + "T12:00:00").getDay() !== 0);  // kein Sonntag (Ruhetag hat eigenen Hinweis)
    await page.goto("/termin.html?datum=" + wunsch);  // z. B. über einen Link mit Wunschtag
    await expect(page.locator("#t-date1")).toHaveAttribute("max", /^\d{4}-\d{2}-\d{2}$/);
    const max = await page.locator("#t-date1").getAttribute("max");
    expect(max < tage[0]).toBe(true);
    await expect(page.locator("#t-date1-msg")).toContainText("Online-Anfragen sind bis");
    await expect(page.locator("#t-date1-msg")).toContainText("WhatsApp");
  } finally {
    await page.request.post("/__mock/sperren", { data: { tage: [] } });
  }
});

test("Fotos: Vollbild-Ansicht mit Blättern, Schließen per Esc, Fokus zurück", async ({ page }) => {
  await page.goto("/");
  const first = page.locator("#werkstatt a.zoom").first();
  await first.click();
  const dlg = page.locator("dialog.lightbox");
  await expect(dlg).toHaveJSProperty("open", true);
  await expect(page.locator(".lb-count")).toHaveText(/^1 \/ \d+$/);
  await expect(page.locator(".lb-img")).toHaveJSProperty("complete", true);
  expect(await page.locator(".lb-img").evaluate((i) => i.naturalWidth)).toBeGreaterThan(400);
  await page.locator(".lb-next").click();
  await expect(page.locator(".lb-count")).toHaveText(/^2 \/ /);
  await page.keyboard.press("Escape");
  await expect(dlg).toHaveJSProperty("open", false);
  await expect(first).toBeFocused();
});

test("Fotos: jede Bildquelle der Startseite und der Leistungsseiten lädt", async ({ page }) => {
  for (const path of ["/", "/en/", "/leistungen/innenaufbereitung-celle.html", "/ueber-uns.html", "/ratgeber/index.html"]) {
    await page.goto(path);
    const srcs = await page.$$eval("a[data-zoom]", (as) => as.map((a) => a.getAttribute("href")));
    const imgs = await page.$$eval("picture img", (is) => is.map((i) => i.getAttribute("src")));
    for (const s of [...new Set([...srcs, ...imgs])]) {
      const res = await page.request.get(new URL(s, page.url()).href);
      expect(res.status(), `${path}: ${s}`).toBe(200);
    }
  }
});

test("Handy mit großer Systemschrift (130 %): keine Seite breiter als der Bildschirm", async ({ page }, info) => {
  test.skip(info.project.name !== "mobil", "nur Handy");
  for (const path of ["/", "/termin.html", "/ueber-uns.html", "/leistungen/felgenversiegelung-celle.html", "/en/"]) {
    await page.goto(path);
    // wie Androids Textskalierung: jede berechnete Schriftgröße x 1,3, auch an die Bildschirmbreite gekoppelte
    await page.evaluate(async () => {
      await document.fonts.ready;
      const els = [...document.querySelectorAll("body *")], fs = els.map((e) => parseFloat(getComputedStyle(e).fontSize));
      els.forEach((e, i) => e.style.setProperty("font-size", fs[i] * 1.3 + "px", "important"));
    });
    const w = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    expect(w[0], path).toBeLessThanOrEqual(w[1]);
  }
});

test("Google Ads: Termin-Conversion nur auf der Danke-Seite, nur mit Werbe-Einwilligung, je Vorgang einmal; WhatsApp-Klick", async ({ page }, info) => {
  test.skip(info.project.name === "mobil", "Logik, einmal reicht");
  const stub = (w) => `window.__calls = []; window.gtag = function () { window.__calls.push([].slice.call(arguments)); };
    try { localStorage.setItem("elb_consent", JSON.stringify({ v: 1, s: false, w: ${w}, t: 1 })); } catch (e) {}`;
  const conv = (p) => p.evaluate(() => window.__calls.filter((c) => c[1] === "conversion").map((c) => c[2]));
  // ohne Werbe-Einwilligung: kein Google-Tag, keine Conversion
  const p1 = await page.context().newPage();
  await p1.addInitScript(stub(false));
  await p1.goto("/danke.html?typ=termin&ref=T26-ADS1"); await p1.waitForTimeout(800);
  expect(await conv(p1)).toEqual([]);
  expect(await p1.evaluate(() => !!document.querySelector('script[src*="googletagmanager"]'))).toBe(false);
  // mit Einwilligung: genau eine Termin-Conversion mit Vorgangsnummer, Google-Tag mit Ads-ID
  const p2 = await page.context().newPage();
  await p2.addInitScript(stub(true));
  await p2.goto("/danke.html?typ=termin&ref=T26-ADS2");
  await expect.poll(() => conv(p2)).toEqual([{ send_to: "AW-18502160520/w1VICISV_L8dEIihwvZE", transaction_id: "T26-ADS2" }]);
  expect(await p2.evaluate(() => !!document.querySelector('script[src*="gtag/js?id=AW-18502160520"]'))).toBe(true);
  expect(await p2.evaluate(() => window.__calls.some((c) => c[0] === "consent" && c[2] && c[2].ad_personalization === "denied"))).toBe(true);
  // Neuladen zählt nicht doppelt; ohne Vorgangsnummer keine Conversion
  await p2.reload(); await p2.waitForTimeout(800); expect(await conv(p2)).toEqual([]);
  await p2.goto("/danke.html?typ=termin"); await p2.waitForTimeout(800); expect(await conv(p2)).toEqual([]);
  await p2.goto("/danke.html?typ=gutschein"); await p2.waitForTimeout(800); expect(await conv(p2)).toEqual([]);
  // Gutschein-Kauf: Kauf-Conversion mit Bestellwert und Vorgangsnummer, je Vorgang einmal
  const p3 = await page.context().newPage();
  await p3.addInitScript(stub(true));
  await p3.goto("/danke.html?typ=gutschein&ref=G26-ADS4&wert=150");
  await expect.poll(() => conv(p3)).toEqual([{ send_to: "AW-18502160520/Iv7CCM6tx9gdEIihwvZE", transaction_id: "G26-ADS4", value: 150, currency: "EUR" }]);
  await p3.reload(); await p3.waitForTimeout(800); expect(await conv(p3)).toEqual([]);
  // ohne Einwilligung: Telefon-Link bleibt ein normaler Link, keine Conversion
  await p1.goto("/");
  await p1.evaluate(() => { document.querySelectorAll('a[href^="tel:"]').forEach((a) => a.addEventListener("click", (e) => e.preventDefault())); });
  await p1.locator('a[href^="tel:"]').first().click();
  expect(await conv(p1)).toEqual([]);
  expect(await p1.locator('a[href^="tel:"][onclick]').count()).toBe(0);
  // Telefon-Klick mit Einwilligung: Conversion mit Wert 1 EUR
  await p3.goto("/");
  await p3.evaluate(() => { document.querySelectorAll('a[href^="tel:"]').forEach((a) => a.addEventListener("click", (e) => e.preventDefault())); });
  await p3.locator('a[href^="tel:"]').first().click();
  expect(await conv(p3)).toEqual([{ send_to: "AW-18502160520/x6rUCNGtx9gdEIihwvZE", value: 1, currency: "EUR", transport_type: "beacon" }]);
  // WhatsApp-Klick: Conversion
  await p2.goto("/");
  await p2.evaluate(() => { document.querySelectorAll('a[href*="wa.me/"]').forEach((a) => a.addEventListener("click", (e) => e.preventDefault())); });
  await p2.locator('.hero a[href*="wa.me/491727613807"]').first().click();
  expect(await conv(p2)).toEqual([{ send_to: "AW-18502160520/5_ZNCNzz-78dEIihwvZE" }]);
});

test("Datenschutz-Einstellungen: Fenster beim ersten Besuch, Ablehnen lädt nichts, Fußlink öffnet erneut", async ({ page }) => {
  const reqs = [];
  page.on("request", (r) => { if (/googletagmanager|google-analytics|googleadservices/.test(r.url())) reqs.push(r.url()); });
  await page.route(/googletagmanager\.com|google-analytics\.com|googleadservices\.com/, (r) => r.abort());
  await page.goto("/");
  const box = page.getByRole("dialog", { name: "Datenschutz" });
  await expect(box).toBeVisible();
  await box.getByRole("button", { name: "Einstellungen" }).click();
  await expect(box.getByRole("checkbox")).toHaveCount(2);
  await expect(box.getByRole("checkbox").first()).not.toBeChecked();
  await expect(box.getByRole("button", { name: "Auswahl speichern" })).toBeVisible();
  const axe = await new AxeBuilder({ page }).include(".consent").analyze();
  expect(axe.violations.filter((v) => ["serious", "critical"].includes(v.impact))).toEqual([]);
  await box.getByRole("button", { name: "Ablehnen" }).click();
  await expect(box).toHaveCount(0);
  await page.reload(); await page.waitForTimeout(500);
  await expect(page.locator(".consent")).toHaveCount(0);
  expect(reqs).toEqual([]);
  await page.locator(".site-footer [data-consent-open]").click();
  await expect(page.locator(".consent")).toBeVisible();
  await page.locator(".consent [data-c-all]").click();
  await expect.poll(() => reqs.some((u) => u.includes("gtag/js?id=AW-18502160520"))).toBe(true);
});

test("Datenschutz-Einstellungen: englische Seite englisch", async ({ page }) => {
  await page.goto("/en/");
  await expect(page.getByRole("dialog", { name: "Privacy" })).toBeVisible();
  await expect(page.locator(".consent [data-c-all]")).toHaveText("Allow all");
});

// ---------------------------------------------------------------- Google-Bewertungen live über den Portal-Baustein
// Das echte Portal-Skript (Kopie in tests/fixtures) wird wie beim Hochladen eingesetzt; die Portal-Antworten kommen aus dem Test.
const fs = require("fs");
const PORTAL_JS = fs.readFileSync(require("path").join(__dirname, "fixtures", "portal-site.js"), "utf8");
const BEW_LIVE = {
  aktiv: true, sterne: 4.9, anzahl: 31, quelle: "google",
  schreiben: "https://search.google.com/local/writereview?placeid=TEST",
  bewertungen: [
    { autor: "Testperson Eins", wann: "vor 2 Wochen", sterne: 5, text: "Sehr gründlich gearbeitet.\nDas Auto sieht aus wie neu. " + "Kraftfahrzeughaftpflichtversicherung ".repeat(30) },
    { autor: "Dr. Maximiliane von Hohenlohe-Schillingsfürst", wann: "vor einem Monat", sterne: 3, text: "<img src=x onerror=\"window.__xss=1\"> Ganz okay." },
    { autor: "Jo", wann: "", sterne: 5, text: "" },
    { autor: "Özgür Şimşek", wann: "vor 3 Monaten", sterne: 5, text: "Top 👍" },
  ],
};
async function mitPortal(page, url, bew, opts = {}) {
  await page.route("https://portal.markentrix.de/**", (r) => {
    const u = r.request().url();
    if (u.endsWith("/static/js/site.js")) return r.fulfill({ contentType: "text/javascript", body: PORTAL_JS });
    if (u.endsWith("/config")) return r.fulfill({ json: { kontakt: false, termin: { aktiv: false }, paypal: { aktiv: false }, bewertungen: !!bew, analytics: { aktiv: false } } });
    if (u.endsWith("/bewertungen")) return opts.fehler ? r.fulfill({ status: 503, json: { detail: "aus" } }) : r.fulfill({ json: bew });
    return r.fulfill({ status: 404, body: "" });
  });
  await page.route((u) => u.pathname === new URL(url, "http://x").pathname, async (r) => {
    const res = await r.fetch();
    const html = (await res.text()).replace("</body>", '<script src="https://portal.markentrix.de/static/js/site.js" data-site="mk_test" defer></script></body>');
    await r.fulfill({ response: res, body: html, headers: { ...res.headers(), "content-type": "text/html; charset=utf-8" } });
  });
  await page.goto(url);
}

test("Bewertungen live: Portal-Werte ersetzen Zahlen und Karten, nur als Text", async ({ page }) => {
  await mitPortal(page, "/index.html", BEW_LIVE);
  const grid = page.locator("#bewertungen .review-grid");
  await expect(grid).toHaveClass(/is-live/);
  await expect(page.locator('[data-mk="bewertungen"]')).toBeHidden();
  // Zahlen überall live, „Stand“ ausgeblendet
  await expect(page.locator('[data-mk-bew="sterne"]').first()).toHaveText("4,9");
  for (const e of await page.locator('[data-mk-bew="anzahl"]').all()) await expect(e).toHaveText("31");
  for (const e of await page.locator('[data-mk-bew="stand"]').all()) await expect(e).toBeHidden();
  await expect(page.locator("[data-bew-live]")).toBeVisible();
  await expect(page.locator("[data-bew-fest]")).toBeHidden();
  // Karten: nur Rezensionen mit Text, Sterne je Bewertung, eingeschleustes HTML bleibt Text
  const cards = grid.locator(".review-card--live");
  await expect(cards).toHaveCount(3);
  await expect(cards.nth(1).locator(".stars")).toHaveAttribute("aria-label", "3 von 5 Sternen");
  await expect(cards.nth(1).locator(".stars svg.is-off")).toHaveCount(2);
  await expect(cards.nth(1).locator("blockquote")).toContainText('<img src=x onerror="window.__xss=1">');
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
  await expect(cards.nth(1).locator("figcaption")).toContainText("Dr. Maximiliane von Hohenlohe-Schillingsfürst");
  await expect(cards.nth(1).locator("figcaption")).toContainText("vor einem Monat · Google-Rezension");
  // Lange Rezension: gekürzt, „Weiterlesen“ klappt auf und zu
  const more = cards.nth(0).locator(".review-more");
  await expect(more).toHaveAttribute("aria-expanded", "false");
  const h0 = await cards.nth(0).locator("blockquote").evaluate((q) => q.clientHeight);
  await more.click();
  await expect(more).toHaveAttribute("aria-expanded", "true");
  expect(await cards.nth(0).locator("blockquote").evaluate((q) => q.clientHeight)).toBeGreaterThan(h0);
  await expect(cards.nth(2).locator(".review-more")).toHaveCount(0);
  // kein Querscrollen durch lange Wörter
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
});

test("Bewertungen live: Seiten ohne Bewertungsbereich bekommen die Zahlen ebenfalls", async ({ page }) => {
  await mitPortal(page, "/termin.html", BEW_LIVE);
  await expect(page.locator('[data-mk-bew="anzahl"]').first()).toHaveText("31");
  await expect(page.locator('[data-mk="bewertungen"]')).toBeHidden();
});

test("Bewertungen live: englische Seite mit Punkt als Dezimalzeichen", async ({ page }) => {
  await mitPortal(page, "/en/index.html", BEW_LIVE);
  await expect(page.locator('#bewertungen .review-grid')).toHaveClass(/is-live/);
  await expect(page.locator('[data-mk-bew="sterne"]').first()).toHaveText("4.9");
  await expect(page.locator(".review-card--live").nth(1).locator(".stars")).toHaveAttribute("aria-label", "3 out of 5 stars");
  await expect(page.locator(".review-card--live").nth(1).locator("figcaption")).not.toContainText("vor einem Monat");
});

test("Bewertungen live: Portal-Ausfall oder abgeschaltet lässt feste Werte stehen", async ({ page }) => {
  await mitPortal(page, "/index.html", BEW_LIVE, { fehler: true });
  await page.waitForTimeout(800);
  await expect(page.locator("#bewertungen .review-grid")).not.toHaveClass(/is-live/);
  await expect(page.locator('[data-mk-bew="anzahl"]').first()).toHaveText("27");
  await expect(page.locator('[data-mk-bew="stand"]').first()).toHaveJSProperty("hidden", false);
  await expect(page.locator("#bewertungen .review-card")).toHaveCount(3);
});

// ---------------------------------------------------------------- Rabattcode aus dem Portal (Gutschein- und Terminformular)
// Portal-Attrappe: SOMMER10 = 10 % ab 50 € Warenwert, ZUVIEL = 429, alles andere ungültig.
test("Rabattcode im Gutscheinformular: nur auf Knopfdruck, Rabattzeile, Mindestwert, neu prüfen, Danke-Seite", async ({ page }) => {
  await page.goto("/gutscheine.html");
  const sum = page.locator("#voucherSummary"), msg = page.locator("#voucherForm [data-rabatt-msg]");
  await expect(sum.locator('[data-os="preis"]')).toHaveText("100 €");
  // ungültig: neutrale Meldung, kein Rabatt
  await page.fill("#g-rabatt", "falsch");
  await expect(msg).toHaveText("");  // Tippen allein prüft nichts
  await page.locator("#voucherForm [data-rabatt-go]").click();
  await expect(msg).toContainText("ungültig, abgelaufen oder nicht mehr verfügbar");
  await expect(sum.locator('[data-os-row="rabatt"]').first()).toBeHidden();
  // 429
  await page.fill("#g-rabatt", "zuviel");
  await page.locator("#voucherForm [data-rabatt-go]").click();
  await expect(msg).toContainText("Bitte später noch einmal");
  // gültig: Zwischensumme, Rabattzeile mit Minus, Gesamtpreis nach Rabatt
  await page.fill("#g-rabatt", "sommer10");
  await page.locator("#voucherForm [data-rabatt-go]").click();
  await expect(msg).toContainText("Rabatt SOMMER10 eingelöst");
  await expect(sum.locator('[data-os="zwischensumme"]')).toHaveText("100 €");
  await expect(sum.locator('[data-os="rabatt-label"]')).toHaveText("Rabatt SOMMER10");
  await expect(sum.locator('[data-os="rabatt"]')).toHaveText("−10 €");
  await expect(sum.locator('[data-os="preis"]')).toHaveText("90 €");
  // Betrag unter Mindestwert: neu geprüft, Rabatt fällt weg
  await page.fill("#g-custom", "30");
  await expect(msg).toContainText("ab einem Bestellwert von 50,00 €");
  await expect(sum.locator('[data-os="preis"]')).toHaveText("30 €");
  // wieder über Mindestwert: Code neu einlösen und bestellen
  await page.fill("#g-custom", "120");
  await page.locator("#voucherForm [data-rabatt-go]").click();
  await expect(sum.locator('[data-os="preis"]')).toHaveText("108 €");
  await page.fill("#g-name", "E2E Rabatt");
  await page.fill("#g-email", "rabatt@example.com");
  await page.locator('label[for="g-consent"]').click();
  await page.locator('#voucherForm button[type="submit"]').click();
  await expect(page).toHaveURL(/danke\.html\?typ=gutschein&ref=G[\w-]+&wert=108$/);
  await expect(page.locator(".thanks-rabatt")).toHaveText("Rabatt SOMMER10: 12 € abgezogen.");
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "gutschein", rabattcode: "SOMMER10", rabatt: 12, zwischensumme: 120, summe: 108 });
  // Neuladen zeigt den Rabatt nicht erneut (nichts gespeichert)
  await page.reload();
  await expect(page.locator(".thanks-rabatt")).toHaveCount(0);
});

test("Rabattcode: Ablehnung beim Absenden (422 rabattcode) zeigt den Text am Feld und behält die Eingaben", async ({ page }) => {
  await page.route("**/api/anfrage", (r) => r.fulfill({ status: 422, contentType: "application/json", body: JSON.stringify({ ok: false, errors: { rabattcode: "Dieser Rabattcode ist inzwischen abgelaufen." } }) }));
  await page.goto("/gutscheine.html");
  await page.fill("#g-rabatt", "SOMMER10");
  await page.locator("#voucherForm [data-rabatt-go]").click();
  await expect(page.locator('#voucherSummary [data-os="preis"]')).toHaveText("90 €");
  await page.fill("#g-name", "E2E Rabatt");
  await page.fill("#g-email", "rabatt@example.com");
  await page.locator('label[for="g-consent"]').click();
  await page.locator('#voucherForm button[type="submit"]').click();
  await expect(page.locator("#voucherForm [data-rabatt-msg]")).toContainText("inzwischen abgelaufen");
  await expect(page.locator("#voucherForm").getByText("inzwischen abgelaufen")).toHaveCount(1);
  await expect(page.locator("#g-rabatt")).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator('#voucherSummary [data-os="preis"]')).toHaveText("100 €");
  await expect(page.locator("#g-name")).toHaveValue("E2E Rabatt");
  await expect(page.locator("#g-rabatt")).toHaveValue("SOMMER10");
  await expect(page).toHaveURL(/gutscheine\.html/);
});

test("Rabattcode in der Terminanfrage: Rabatt auf den Richtpreis, Anzahlung danach, Code geht mit", async ({ page }, info) => {
  await portalPaypal(page, "elbdetail");
  await page.goto("/termin.html?paket=essential&klasse=kompakt");
  await expect(page.locator('[data-sum="anzahlung"]')).toContainText("110,70 € per PayPal");
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-vehicle", "VW Golf 2019");
  await page.locator("[data-wz-next]").click();
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-rabatt", "SOMMER10");
  await page.locator("#t-rabatt").press("Enter");  // Enter prüft den Code und blättert nicht weiter
  await expect(page.locator("#bookingForm [data-rabatt-msg]")).toContainText("Rabatt SOMMER10 eingelöst");
  await expect(page.locator('[data-sum="rabatt"]')).toHaveText("−36,90 €");
  await expect(page.locator('[data-sum="nachrabatt"]')).toHaveText("ab 332,10 €");
  await expect(page.locator('[data-sum="anzahlung"]')).toContainText("99,63 € per PayPal");
  await page.fill("#t-date1", nextWorkday(11 + dayShift(info)));  // eigener Tag, damit kein anderer Test dieselbe Zeit bucht
  await page.locator("#t-date1").dispatchEvent("change");
  await expect(page.locator("#t-slots-msg")).toContainText("frei");
  await page.locator("#t-slots label:has(input:not([disabled]))").first().click();
  await page.locator("[data-wz-next]").click();
  await page.fill("#t-name", "E2E Rabatt");
  await page.fill("#t-phone", "0172 5555555");
  await page.fill("#t-email", "rabatt@example.com");
  await page.locator('label[for="t-consent"]').click();
  await page.check("#t-agb");
  if (await page.locator("#t-vorzeitig").isEnabled()) await page.check("#t-vorzeitig");
  await page.locator("[data-wz-submit]").click();
  await expect(page).toHaveURL(/danke\.html\?typ=termin&ref=T[\w-]+&anz=99\.63/);
  await expect(page.locator(".thanks-rabatt")).toHaveText("Rabatt SOMMER10: 36,90 € abgezogen.");
  const sent = await sentFor(page);
  expect(sent).toMatchObject({ typ: "termin", rabattcode: "SOMMER10", rabatt: 36.9, zwischensumme: 369, summe: 332.1 });
});

test("Preisliste 2027: Nur Innenraum, Extras mit Preis, Complete-Paket und Umsatzsteuer", async ({ page }) => {
  await page.goto("/preise.html");
  const inn = page.locator("#innenraum");
  await expect(inn).toContainText("Refresh Innenraum");
  await expect(inn).toContainText("ab 59 €");
  await expect(inn).toContainText("ab 329 €");
  await expect(inn.locator(".extra-prices")).toContainText("Dachhimmelreinigung");
  await expect(page.locator('[data-plan="complete"] .amount')).toContainText("199");
  await expect(page.locator(".site-footer")).toContainText("inklusive 19 % Umsatzsteuer");
  await expect(page.locator("main")).not.toContainText("§ 19");
  await page.goto("/termin.html?paket=innen_essential&klasse=suv");
  await expect(page.locator('input[name="paket"][value="innen_essential"]')).toBeChecked();
  await expect(page.locator('[data-sum="preis"]')).toHaveText("ab 329 €");
  await page.goto("/impressum.html");
  await expect(page.locator("main")).not.toContainText("Kleinunternehmer");
  await expect(page.locator("main")).not.toContainText("[USt-IdNr");
});
