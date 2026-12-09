# Kasse mit Rabattcode (Baustein für Kunden-Shops)

Gilt für jede Website mit Online-Shop (Modul „shop“). Der Inhaber legt die Codes im Portal an (Online-Shop → Rabattcodes). Die Seite zeigt nur ein Feld, das Portal entscheidet.

## Ablauf an der Kasse
1. Feld „Rabattcode“ mit Knopf „Einlösen“ (nur auf Knopfdruck, nie bei jedem Tastendruck).
2. `POST /api/rabatt/pruefen` mit `{code, zwischensumme}` (Warenwert in Euro, vor Rabatt).
   - Gültig: `{ok:true, gueltig:true, rabatt:0.56, art, wert, mindestbestellwert, ablauf}`.
   - Ungültig: `{ok:true, gueltig:false, message}` (neutrale Meldung anzeigen, nie verraten, ob es den Code gibt). `429`: „Bitte später noch einmal“.
3. Anzeige in dieser Reihenfolge: Zwischensumme, **Rabatt CODE −x,xx €**, Versand, Gesamt, dann (falls Gutschein) Gutschein und „Zu zahlen“.
4. Rechnung der Seite: `rabatt = rabatt aus der Prüfung`; `versandNeu`: Versandfrei-Grenze gilt für `zwischensumme − rabatt`; `summe = zwischensumme − rabatt + versand`.
5. Beim Absenden denselben Code als `rabattcode` mitschicken, dazu `zwischensumme` (vor Rabatt), `versand`, `summe` (nach Rabatt) und optional `rabatt`. Das Portal rechnet selbst nach. Abweichung: `422 errors.summe` (Katalog neu laden, neu rechnen). Ungültig, abgelaufen, aus, Limit erreicht oder Mindestwert nicht erreicht: `422 errors.rabattcode` (Text unter dem Feld zeigen, Eingaben behalten).
6. Erfolg: `{ok:true, ref, rabatt:{code, abgezogen}, paypalUrl?, gutschein?}`. Der Rabatt steht danach in Bestellung, Kunden-Mail und Quittung.

## Regeln
- Der Rabatt gilt nur auf den Warenwert, nie auf den Versand und nie über den Warenwert hinaus.
- Ein Rabattcode lässt sich mit einem Geschenkgutschein kombinieren (zuerst Rabatt, dann Gutschein von der Summe).
- Ändert der Besucher den Warenkorb, nach dem Rabattcode neu prüfen (Mindestbestellwert!).
- Die Seite nennt keine Codes und speichert keine. Aktionsbedingungen und Preisangaben bei Rabattaktionen (PAngV) vom Betrieb/Anwalt klären, sonst „OFFEN:“.

## Beispiel (reines JavaScript)
```js
async function rabattPruefen(code, zwischen) {
  const r = await fetch('/api/rabatt/pruefen', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MK': '1' }, body: JSON.stringify({ code, zwischensumme: zwischen }) });
  if (r.status === 429) return { gueltig: false, message: 'Bitte später noch einmal.' };
  return r.json();     // { ok, gueltig, rabatt?, message? }
}
const rechne = (zwischen, rabatt, e, abholung) => {
  const netto = zwischen - rabatt;
  const versand = abholung ? 0 : (e.versandfreiAb != null && netto >= e.versandfreiAb ? 0 : e.pauschale);
  return { rabatt, versand, summe: Math.round((netto + versand) * 100) / 100 };
};
```
