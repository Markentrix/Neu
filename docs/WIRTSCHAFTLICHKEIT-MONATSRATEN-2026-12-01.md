# Wirtschaftlichkeit der Monatsraten (Schätzung, Stand 01.12.2026)

**Das ist eine grobe Schätzung aus öffentlichen Preisseiten und Drittquellen, keine Kalkulation.** Rechnungen und tatsächliche Verbräuche gehen vor. Dollar werden vorsichtig 1:1 wie Euro gerechnet.

## Preisquellen (öffentlich, teils widersprüchlich)
- ElevenLabs Agents: 0,08 $ je Gesprächsminute, LLM und Telefonie kommen laut Drittquelle zusätzlich. Quellen: elevenlabs.io (API-/Agents-Preisseite), stork.ai.
- Twilio, Deutschland, eingehend, lokale Nummer: 0,01 $ je Minute plus 1,35 $ im Monat. Quelle: twilio.com/voice/pricing/de.
- WhatsApp Business Plattform: Abrechnung je Nachricht. Drittquellen nennen für Deutschland rund 0,0456 € für Utility- und 0,1131 € für Marketing-Vorlagen (netto). Ob vom Kunden ausgelöste Antworten im 24-Stunden-Fenster kostenlos sind, ist in den Quellen widersprüchlich. Quelle: Meta-Preisseite, chatarmin.com, chatmaxima.com. **Bitte auf der Meta-Seite für Deutschland prüfen.**

## Rechnung (Obergrenze bei voll ausgeschöpftem Kontingent)
| | Stufe 2 Anfragen-System | Stufe 3 Immer erreichbar |
|---|---|---|
| Monatsrate | 400 € | 750 € |
| Nachrichten (Annahme: alle mit 0,0456 €) | 1.500 × 0,0456 = 68 € | 3.000 × 0,0456 = 137 € |
| Telefon (Annahme 0,14 €/Min: 0,08 Agent, 0,01 Leitung, 0,05 Sprachmodell) | – | 600 × 0,14 = 84 € |
| Sprachmodell Text (Annahme 0,02 €/Nachricht) | 30 € | 60 € |
| Summe Fremdkosten | rund 98 € | rund 281 € |
| Bleibt vor Zeit, Hosting, Steuer | rund 300 € | rund 470 € |

Die Rate trägt die Fremdkosten also auch im ungünstigsten Fall. Die Annahmen 0,05 €/Min und 0,02 €/Nachricht für das Sprachmodell sind **nicht belegt**, ebenso die Abrechnung von WhatsApp-Antworten. Üblicherweise wird das Kontingent nicht voll genutzt. Mehrverbrauch Telefon 0,55 € je Minute deckt die Kosten von etwa 0,14 € je Minute deutlich.

## Nicht gerechnet
Ihre Arbeitszeit für Einrichtung, Pflege, kleine Änderungen und Betreuung; Agent-Plattform- und Tool-Abos mit festen Monatsbeträgen (zum Beispiel Tarife je Konto); Portal- und Serverkosten; Umsatzsteuer; Zahlungsausfälle. Die Rate von 89 € für den Auftritt trägt Hosting, Portal und Pflege; ob 89 € Ihre Zeit deckt, ist OFFEN.

## Offen
- Echte Kosten je Agent aus den ersten Kundenmonaten messen (Minuten, Nachrichten, Sprachmodell) und die Annahmen ersetzen.
- Meta-Preise für Deutschland prüfen; Änderungen jeweils zum Quartal beachten.
- Entscheidung, wer die WhatsApp-Gebühren trägt (offen in der Paketdefinition).

## Nachtrag: Preis je zusätzliche Nachricht (Vorschlag 0,10 € netto)
Selbstkosten je Nachricht: 0,0456 € Meta (Utility/Authentication, Drittquellen ab 1.10.2026) plus rund 0,02 € Sprachmodell (Annahme) = rund 0,066 €. Preis 0,10 €: Rest rund 0,034 € je Nachricht. Marketing-Nachrichten (0,1131 €) lägen darüber und sind deshalb nicht im Kontingent. Mehrverbrauch Telefon: 0,55 € je Minute bei Kosten von rund 0,14 € je Minute.
Quellen: Meta-Preisseite (developers.facebook.com/docs/whatsapp/pricing), chatarmin.com, meetergo.com (alle Drittangaben, Stand 12/2026, bitte gegen die offizielle Rate-Card prüfen).
