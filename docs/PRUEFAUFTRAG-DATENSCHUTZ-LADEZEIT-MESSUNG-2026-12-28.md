# Prüfauftrag: Datenschutzerklärung zur optionalen Ladezeit-Messung

Stand 28.12.2026. Für die rechtliche Prüfung vor dem Einschalten der Funktion. Dies ist kein Rechtsrat und keine Bewertung durch Markentrix; die Formulierungen auf der Seite stammen von Claude (KI-Assistent) und sind **nicht rechtlich geprüft**.

## 1. Worum es geht
Der kostenlose Website-Check (markentrix.de/website-check) prüft eine vom Besucher eingegebene öffentliche Website. Nach dem Ergebnis kann (nur wenn freigeschaltet) eine **Ladezeit-Messung** angeboten werden: Erst nach Klick sendet unser Server die geprüfte Adresse an die **PageSpeed-Insights-API von Google** (Lighthouse). Zurück kommen Messwerte, die wir dem Besucher anzeigen. Technik und Freischaltung: `docs/LIGHTHOUSE-MESSUNG-2026-12-28.md`. Solange der Server-Schlüssel `MX_PSI_KEY` nicht gesetzt ist, ist die Funktion aus.

## 2. Datenfluss
| Schritt | Was passiert | Daten |
|---|---|---|
| 1 | Besucher gibt die Adresse seiner (oder einer fremden) Website ein, Check läuft auf unserem Server | Adresse; Abruf der Seite durch unseren Server (bereits in Abschnitt 5a beschrieben) |
| 2 | Ergebnis liegt höchstens 2 Stunden im temporären Serverspeicher (Zufalls-Kennung, ohne Personenbezug zum Besucher) | Ergebnis, Adresse |
| 3 | Besucher klickt „Ladezeit jetzt messen“ | nur ein Token an unseren Server |
| 4 | Unser Server fragt bei Google PageSpeed Insights an, mit unserem API-Schlüssel im Header | **geprüfte Adresse**, Strategie „mobile“; keine Besucher-IP, keine Kontaktdaten |
| 5 | Messwerte zurück, im Ergebnis gespeichert (≤ 2 Stunden), dem Besucher angezeigt | Zahlen (Scores, Ladezeiten, ggf. Nutzerdaten-Kategorien von Google) |
| – | Nicht in der internen Benachrichtigung an Markentrix, nicht in der Kurzfassung per E-Mail | – |

Zur Missbrauchsbegrenzung wird die IP des Besuchers nur gehasht und kurzzeitig im temporären Speicher gehalten (3 Messungen je 10 Minuten; 60 je Stunde insgesamt).

## 3. Wo der Text steht
`/datenschutz`, Abschnitt 5a, Unterabschnitt „Optionale Ladezeit-Messung (Google PageSpeed Insights)“ (`#ladezeit-messung`); außerdem ergänzt in Abschnitt 17 (Speicherdauer) und Abschnitt 18 (Empfänger); Stand der Erklärung auf 28. Dezember 2026 gesetzt. Hinweis im Check selbst: Abschnitt „Ladezeit auf dem Smartphone messen (optional)“ nennt Google und den Ablauf vor dem Klick.

## 4. Fragen an die Prüfung
1. **Rechtsgrundlage:** Genügt „Einwilligung durch Klick“ (Art. 6 Abs. 1 lit. a DSGVO) oder ist Art. 6 Abs. 1 lit. b/f passender? Ist die Information vor dem Klick (Hinweis im Check plus Datenschutzerklärung) ausreichend, oder braucht es einen Link zur Erklärung direkt am Button?
2. **Personenbezug:** Ist die geprüfte Adresse ein personenbezogenes Datum (Einzelunternehmer, Privatperson)? Wessen Daten sind betroffen (Besucher, Betreiber der geprüften Seite)? Genügt der Satz „kann ein personenbezogenes Datum sein“?
3. **Rolle von Google:** Verantwortlicher, gemeinsamer Verantwortlicher oder Auftragsverarbeiter für diesen API-Aufruf? Welche Vertragsbedingungen der Google-Cloud-/API-Nutzung gelten, braucht es einen Auftragsverarbeitungsvertrag, und stimmt die Angabe der Anbieterfirma (in der Erklärung steht nur „Google“, bewusst ohne Firmenangabe, weil ich sie nicht belegen konnte)?
4. **Drittland:** Ist „Verarbeitung auch außerhalb der EU, etwa in den USA, möglich“ als Angabe ausreichend, oder braucht es die Nennung der Garantie (Angemessenheitsbeschluss, Standardvertragsklauseln)? Ist die Aussage „Ihre IP-Adresse geht nicht an Google“ richtig und ausreichend, da die Anfrage vom Server kommt?
5. **Fremde Website:** Der Check kann beliebige öffentliche Adressen prüfen (bestehender Hinweis: „Bitte prüfen Sie nur Websites, deren Abruf Sie veranlassen dürfen“). Ergibt sich aus der Messung durch Google (Abruf der fremden Seite durch einen Dritten auf unsere Veranlassung) ein zusätzliches Risiko, zum Beispiel aus Nutzungsbedingungen der geprüften Seite oder aus Wettbewerbsrecht? Soll die Messung auf die Adresse beschränkt werden, die der Besucher erkennbar selbst betreibt (zum Beispiel Bestätigungshäkchen „Ich darf diese Seite prüfen lassen“)?
6. **Speicherdauer und Löschung:** Reichen zwei Stunden im temporären Speicher; gibt es Protokolle (Server-Logs des Hosters mit der Anfrage an Google) und müssen sie genannt werden?
7. **Verzeichnis und Transparenz:** Muss der Vorgang in das Verzeichnis der Verarbeitungstätigkeiten (Art. 30) und gegebenenfalls in die Datenschutzhinweise im Portal-Check (Abschnitt 6, dort läuft ein eigener Website-Check) aufgenommen werden?
8. **Google-Quellen:** Ist die Nennung „Chrome-Nutzerbericht“ für die Besucherdaten, die Google mitliefert, zutreffend und unbedenklich?
9. **Gesamttext:** Sprache, Verständlichkeit, Vollständigkeit. Änderungen bitte als Wortlaut zurück, ich baue sie ein.

## 5. Was ich geprüft habe und was nicht
- **Technisch geprüft:** Der Datenfluss entspricht dem Code (`static/api/messung.php`): nur die gespeicherte Adresse und der Schlüssel gehen an Google, kein Besucher-Datum; Ablauf lokal gegen eine Attrappe der Google-API getestet.
- **Nicht geprüft:** das tatsächliche Verhalten und die Datenverarbeitung bei Google, die Vertragsbedingungen von Google, jede rechtliche Bewertung. Die Aussagen zu Drittland und Rechtsgrundlage sind Vorschläge, keine Feststellungen.

## 6. Entscheidung vor dem Einschalten
Funktion erst einschalten (`MX_PSI_KEY` setzen), wenn die Prüfung zurück ist und der Text angepasst wurde. Bis dahin steht der Absatz in der Erklärung („sofern diese Funktion freigeschaltet ist“) und die Funktion ist aus. Falls die Prüfung abrät, den Unterabschnitt samt Hinweisen in Abschnitt 17 und 18 entfernen (ein Commit, `git revert` des Commits dieses Nachtrags genügt).
