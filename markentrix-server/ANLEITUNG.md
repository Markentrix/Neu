# Markentrix Server-Paket: Anleitung

Dieses Paket richtet auf deinem Hetzner-Server alles Neue mit **einem Befehl** ein:

- **PostgreSQL-Datenbank** mit fertiger Struktur (66 Tabellen): Kunden mit Kundennummer, Zugänge, Preiskatalog (Preisliste Stand September 2026) und Buchungen, Kundenbereich, Konfiguration und Prompts, Wissensbasis und Agentenläufe, Vertrieb, Akquise und Lead-Finder, Kommunikation, Datenschutz (Einwilligungen, Auskunft, Löschung) und Qualität (Befunde, Maßnahmen, Ausnahmeregister, Alarme). Jeder Kunde sieht nur seine eigenen Daten (getestet). Kein Supabase.
- **n8n** (deine Workflows), mit eigener Datenbank
- **Server-Dashboard** unter `panel.deine-domain.de` (nur lesend): zeigt Dienste, Websites, Demos, Speicher und Sicherungen
- **Tägliche Sicherung** um 03:15 Uhr, 30 Tage Aufbewahrung (laut AVV)
- **mkctl**: kleines Werkzeug für Demos, Kunden-Websites, Updates und Sicherungen
- **Caddy** (HTTPS) nur, wenn noch keiner läuft. Ein vorhandener Caddy wird **nicht verändert**.

## Schritt 1: DNS-Einträge anlegen

Bei deinem Domain-Anbieter (aktuell Squarespace) vier neue **A-Einträge** anlegen, Ziel ist die IP deines Servers (5.75.146.212):

`n8n`, `panel`, `portal`, `demo` (also z. B. `n8n.markentrix.de`)

Die bestehenden Einträge für markentrix.de und www bleiben, wie sie sind.

## Schritt 2: Paket auf den Server bringen

Auf deinem Computer im Terminal (dort, wo die Datei `markentrix-server.tar.gz` liegt):

```
scp markentrix-server.tar.gz root@5.75.146.212:/root/
ssh root@5.75.146.212
```

## Schritt 3: Installieren

Jetzt auf dem Server:

```
tar xzf markentrix-server.tar.gz
cd markentrix-server
sudo bash install.sh
```

Das Skript fragt zwei Dinge (Hauptdomain, E-Mail für die Zertifikate), dort reicht jeweils Enter, wenn die Vorgabe stimmt. Der erste Start lädt einige GB und dauert 5 bis 15 Minuten.

Am Ende steht eine Zusammenfassung mit Adressen und Passwörtern auf dem Bildschirm. **Speichere sie sofort in einem Passwortmanager.**

Bricht das Skript ab, schick mir einfach die letzten Zeilen. Es kann gefahrlos erneut gestartet werden.

## Wenn schon ein Caddy läuft (z. B. für markentrix.de)

Das Skript erkennt das, lässt ihn unverändert und schreibt die nötigen Zeilen in die Datei `/opt/markentrix/caddy-zusatz-fuer-bestehenden-caddy.txt`. Diese drei Blöcke müssen in die vorhandene Caddyfile kopiert werden, danach Caddy neu laden. Das machen wir dann gemeinsam, bevor du etwas veränderst.

## Alltag: mkctl

```
mkctl status                              Überblick
mkctl backup                              Sicherung jetzt
mkctl psql                                Datenbank-Konsole
mkctl migrate                             Datenbankstruktur anlegen/aktualisieren
mkctl demo-add anadolu                    neue Demo unter https://demo.markentrix.de/anadolu/
mkctl site-add kunde.de --kunde "Name"    Kunden-Website mit eigener Domain
mkctl update                              Sicherung, dann alles aktualisieren
mkctl update-zip /root/markentrix-server-xxxx.zip   Update aus hochgeladener ZIP in einem Schritt (Sicherung, Entpacken, install.sh, Selbsttest; Rückweg bei Fehler)
mkctl n8n-version 1.2.3                   n8n gezielt auf eine Version setzen (mit Sicherung davor)
mkctl mail-check                          SPF/DKIM/DMARC der Absender-Domain prüfen
mkctl ssh-haerten                         Passwort-Login per SSH abschalten (nur mit Schlüssel)
mkctl help                                alle Befehle
```

Eigene Dateien einer Website kopierst du mit `--from /pfad/zum/ordner` hinein.

## Sicherheit

- Alle Dienste sind nur über HTTPS und Caddy erreichbar. Die Datenbank hört nur auf dem Server selbst.
- Es gibt keine öffentliche Registrierung. Kunden legst du selbst an.
- Empfohlen: In der Hetzner Cloud Console eine **Firewall** anlegen, die nur die Ports 22, 80 und 443 erlaubt.
- `/opt/markentrix/.env` enthält alle Schlüssel. Ohne sie lässt sich nichts wiederherstellen. Die tägliche Sicherung legt eine Kopie ab, die Sicherungen liegen aber auf demselben Server. Eine Kopie außerhalb des Servers richtest du mit `mkctl offsite-setup` ein (siehe „Sicherheit und Überwachung“).

## Das Portal benutzen

**Admin (du):** `https://portal.deine-domain.de`, Login mit der E-Mail aus der Installation. Das Passwort steht am Ende der Installation. Neues Passwort jederzeit: `mkctl admin-reset deine@mail.de`.

Kunde anlegen: *Neuer Kunde* → Firma, E-Mail, Paket → „Einladungslink erzeugen". Den Link schickst du dem Kunden (7 Tage gültig). Er legt damit sein Passwort fest und sieht nur seine eigenen Daten.

Im Kunden stellst du per **Schalter** ein, welche Module er sieht (KI-Assistent, Anfragen & Termine, Wochenangebote ...). Unter *Buchungen* hältst du gebuchte Pakete samt Preis fest.

**Wochenangebote:** Bei einem Kunden mit Website: Website im Admin anlegen und einmal auf dem Server `mkctl site-add kunde.de` ausführen. Modul „Wochenangebote" einschalten. Der Kunde lädt PDF/JPG/PNG hoch, danach liegt es sofort unter `https://kunde.de/angebote/`.

**Mehrsprachige Angebotsseite:** Pro Website stellst du im Admin (Kunde öffnen → Websites → „Sprachen der Angebotsseite“) ein, welche Sprachen erscheinen: Deutsch (immer), Türkisch, Englisch, Arabisch. Der Kunde pflegt unter Wochenangebote zusätzlich **Angebote mit Preis, Events, Hinweise und „Heute geschlossen“**, jeweils mit Titel und Text pro Sprache. Fehlt eine Übersetzung, zeigt die Seite den deutschen Text. Die Seite erkennt die Browsersprache des Besuchers, es gibt Knöpfe zum Umschalten, Arabisch läuft von rechts nach links. Einträge mit Zeitraum verschwinden nach Ablauf automatisch, „Heute geschlossen“ gilt nur an den eingetragenen Tagen. Die Datei (PDF/Bild) und die Texte stehen zusammen auf `https://kunde.de/angebote/`. Nach dem Update einmal `mkctl site-add` ist nicht nötig, die Ordner bleiben bestehen. Mit dem Knopf **„Aus Deutsch übersetzen“** füllt das System leere Felder (Titel und Text) in den anderen Sprachen automatisch, der Kunde prüft kurz und speichert. Das braucht den KI-Schlüssel unter Einstellungen → KI, die Kosten stehen pro Kunde unter Kosten. Höchstens 40 Übersetzungen pro Kunde und Tag. Ohne Schlüssel trägt der Kunde die Texte selbst ein.

**KI-Chat anbinden (später):** In `/opt/markentrix/.env` `CHAT_WEBHOOK_URL` (n8n-Webhook) und `CHAT_WEBHOOK_SECRET` eintragen, dann `mkctl restart portal`.

**Vertriebler:** Menü *Vertriebler* → anlegen, Kunden im Kunden unter „Vertriebler" zuordnen, Provisionen freigeben und als ausgezahlt markieren. Leads: Menü *Leads*, Status pflegen, einem Vertriebler geben, „Zum Kunden machen".

**Preise:** Menü *Preise & Konditionen*: neue Preise gelten ab einem Datum, alte Buchungen behalten ihren Preis. Provisionsregeln stehen als Entwurf da und gelten erst nach deiner Freigabe.

**Datenschutz & Qualität:** offene Alarme, Freigaben, DSGVO-Anfragen, Workflow-Fehler und Befunde an einem Ort.

## Was noch offen ist

1. **Hetzner Cloud Firewall** (nur Ports 22, 80, 443) in der Hetzner-Konsole anlegen.
2. **n8n-Workflows:** Aus n8n Cloud exportieren und im neuen n8n importieren, Zugangsdaten neu verbinden.
3. **markentrix-core:** Im Repo liegt noch kein Code, deshalb nicht Teil dieses Pakets.
4. **Externe Sicherung einrichten** (siehe unten, `mkctl offsite-setup`).
5. **Firmendaten, SMTP und KI-Key** unter Einstellungen eintragen, Impressum und Datenschutz juristisch prüfen lassen.

## E-Mail-Versand, KI-Chat, Vertriebler-Login, Provisionen

**Einstellungen** (Admin → Einstellungen)
- *E-Mail-Versand (SMTP)*: Server, Port, Verschlüsselung (meist STARTTLS/587), Benutzername, Passwort und Absender deines Postfachs (z. B. info@markentrix.de) eintragen, speichern, dann „Testmail senden". Danach gehen Einladungen und „Passwort vergessen"-Mails automatisch raus. Das Passwort wird verschlüsselt gespeichert.
- *KI-Assistent*: API-Key aus der Anthropic-Konsole (console.anthropic.com) eintragen. Modell ist vorgegeben (günstig), dazu ein Tageslimit pro Kunde. Ohne Key nutzt der Chat weiter den n8n-Webhook (falls eingerichtet). Abgerechnet wird pro Nutzung direkt bei Anthropic.

**Vertriebler-Login**: Admin → Vertriebler → Name anklicken → „Portal-Zugang" → E-Mail eintragen → „Einladung erzeugen". Der Vertriebler bekommt die Mail, legt sein Passwort selbst fest und meldet sich unter portal.markentrix.de an (landet automatisch im Partnerportal). Er sieht nur seine eigenen Kunden, Leads und Provisionen. Sperren/Freigeben geht am selben Ort.

**Provisionen**: Zuerst unter Preise & Konditionen die Provisionsregel(n) „laufend" freigeben. Dann Admin → Vertriebler → „Provisionen berechnen": Monat wählen → Vorschau → Anlegen. Doppelte Einträge werden nie angelegt. Der Vertriebler sieht seine Beträge sofort; Freigeben/Auszahlen markierst du beim Vertriebler.

**Referenzkunden**: Beim Anlegen (oder später in den Stammdaten) „Referenzkunde" anhaken und eintragen, was der Kunde bekommt (z. B. Website, Agent). Referenzkunden werden wie alle Kunden verwaltet (Module, Websites, Portal-Zugang, Daten), Buchungen bekommen automatisch 0 €, sie zählen nicht in „Monatlich (gebucht)" und lösen keine Vertriebler-Provision aus. In der Kundenliste sind sie markiert und filterbar. „Darf als Referenz genannt werden" nur anhaken, wenn das Einverständnis des Kunden vorliegt.

## Firmendaten, Impressum, Datenschutz

Admin → Einstellungen → **Firmendaten**: Name, Inhaber, Anschrift, E-Mail, Telefon, Steuernummer oder USt-IdNr, Bankverbindung, Zahlungsziel, Umsatzsteuersatz und ob du **Kleinunternehmer (§ 19 UStG)** bist. Ohne Steuernummer oder USt-IdNr lässt das Portal keine Rechnung ausstellen. Aus diesen Daten entstehen auch Impressum (`/impressum`) und Datenschutzerklärung (`/datenschutz`), beide ohne Login erreichbar und in der Anmeldeseite verlinkt. Die Texte sind Standardvorlagen: **bitte einmal von einer Anwältin oder einem Anwalt prüfen lassen**. Eigene Texte kannst du in den Einstellungen hinterlegen. Die Vorlage für den Auftragsverarbeitungsvertrag (AVV) steht auch als Text unter `docs/AVV-Vorlage.md`; die im Portal erzeugte PDF-Fassung nutzt denselben Inhalt (siehe nächster Abschnitt).

## Auftragsverarbeitungsvertrag (AVV) pro Kunde

Jeder Kunde braucht einen unterschriebenen AVV, bevor du seine Daten verarbeitest. Im Portal beim Kunden → Karte **Auftragsverarbeitungsvertrag**:
1. „Neuen AVV erstellen“: im Dialog die **gebuchten Module ankreuzen** (E-Mail und Terminbuchung: über dein Konto oder das des Kunden), Domain bzw. „Sonstiges“ eintragen, Datum des Hauptvertrags und die weisungsberechtigte Person angeben. Daraus entstehen Anlage 1 (angekreuzte Module) und Anlage 3 (nur die dazugehörigen Unterauftragsverarbeiter). Der Vertragstext ist **Version 2** (Vorlage `Markentrix_AVV_Version_2_Vorlage.docx`, mit Anlage 2 zu den technischen Maßnahmen). Dann **Vertrag (PDF)** öffnen. Fehlt noch etwas (z. B. das Datum), sperrt das Portal Mailversand und Freigabe und zeigt unter „Module & Angaben prüfen“, was fehlt. Bereits bestätigte oder abgelegte AVV (Version 1) bleiben unverändert erhalten.
2. **Per Mail senden** schickt das PDF an die Kunden-E-Mail (Versand muss eingerichtet sein).
3. Unterschrieben zurück? Datei wählen, Unterschriftsdatum eintragen, **Ablegen** (PDF, Scan oder Foto, max. 6 MB). Der Onboarding-Punkt „AVV“ wird automatisch erledigt.
4. Der Kunde sieht den abgelegten Vertrag in seinem Portal unter **Datenschutz-Vertrag** (nur Inhaber-Zugänge).
5. In der Admin-Übersicht und in der Kundenliste steht „AVV fehlt“. Drei Tage nach Anlage ohne AVV bekommst du eine Mail, danach höchstens einmal pro Woche.

Wichtig: Unter Einstellungen → **AVV: Unterauftragsverarbeiter** die Liste prüfen und vervollständigen (E-Mail-Anbieter, Telefonie-Dienst …). Der Vertragstext ist eine Vorlage und muss einmal juristisch geprüft werden. Abgelegte, unterschriebene Fassungen lassen sich nicht löschen, nur Entwürfe.

## Zwei-Faktor-Anmeldung (2FA)

Jeder Zugang kann unter Einstellungen eine Authenticator-App koppeln (QR-Code scannen, Code eingeben). Dabei entstehen 10 Notfallcodes, die nur einmal angezeigt werden. **Für den Admin dringend empfohlen**, bis dahin zeigt das Portal einen Hinweis. Hat jemand das Handy verloren, setzt der Admin die 2FA im Zugang zurück (Kunde: Portal-Zugang, Vertriebler: Portal-Zugang).

## Benachrichtigungen und Monatsbericht

Voraussetzung: E-Mail-Versand ist eingerichtet. Das Portal prüft jede Minute im Hintergrund und mailt dem Kunden bei **neuen Anfragen** und kurz vor **Terminen** (Voreinstellung 24 Stunden). Kunden schalten das unter Einstellungen einzeln ab. Am Monatsanfang erstellt das Portal automatisch den **Monatsbericht** (PDF: Anfragen, Termine, Anrufe, Nachrichten, Chat, Agent-Läufe …) und mailt ihn; Referenz- und aktive Kunden bekommen ihn, Admin kann ihn pro Kunde auch von Hand erstellen. Fehler in Workflows melden sich per Mail an dich (Einstellungen → Benachrichtigungen, Alarm-Adresse).

## Onboarding-Checkliste

Beim Anlegen eines Kunden entsteht automatisch eine Checkliste (Vertrag, Zugang, Website, Wissen, Module …). Manches haken Portal und Server selbst ab (Zugang eingerichtet, Website live, Wissen erfasst). In der Übersicht siehst du alle Kunden mit offenen Punkten. Eigene Punkte kannst du ergänzen.

## Angebote und Rechnungen

**Zahlungsfrist:** Im Rechnungsentwurf wählbar (sofort, 7, 14, 21, 30, 60 Tage oder der Standard aus den Einstellungen); beim Ausstellen wird daraus das Fälligkeitsdatum. **GiroCode:** Der QR-Code auf der Rechnung ist ein GiroCode (EPC-Standard) als Vektorgrafik; er wird in der Banking-App der Bank gescannt („Überweisung per QR/GiroCode“), nicht mit der Handykamera (die zeigt nur den Text).

**Rechnung schreiben:** Admin → Angebote & Rechnungen → oben „+ Rechnung schreiben“ (oder beim Kunden unter Angebote & Rechnungen). Kunde wählen, Positionen eintragen, „Ausstellen“ vergibt die Nummer, danach per Mail senden. Rechnungen gibt es nur für Kunden mit Kundenkonto (auch für Referenzkunden: dort nur Zusatzleistungen eintragen, die Website selbst ist kostenlos).

**Rechnungen nach Jahr und Steuerberater-Export:** Admin → Angebote & Rechnungen → Karte „Rechnungen nach Jahr“: Umsatz netto/USt/brutto je Monat, bezahlt und offen, Liste aller Rechnungen. „Export für Steuerberater (ZIP)“ liefert den Ordner „Rechnungen <Jahr>“ (oder Monat) mit allen Rechnungen als PDF (Dateiname z. B. `RE-2026-0001_Rechnung_Kundenname.pdf`, mit E-Rechnung) und der Rechnungsliste als CSV. Das ZIP entpackst du in deinen Ordner „Rechnungen 2026“ bzw. „Rechnungen 2027“. Automatisches Ablegen auf dem PC gibt es noch nicht (offen: Abhol-Skript wie bei der Sicherung). Jeder Export steht im Protokoll.

Beim Kunden → Angebote & Rechnungen: Vorlage aus den Buchungen übernehmen, Positionen anpassen, **ausstellen** (vergibt eine lückenlose Nummer, danach nicht mehr änderbar), als PDF herunterladen oder per Mail senden. Rechnungen enthalten einen GiroCode (QR für die Banking-App). Fehler korrigierst du mit einer **Stornorechnung**, nicht durch Ändern. Mahnungen (3 Stufen) gibt es per Knopf, „Bezahlt" setzt du von Hand. Kunden sehen und laden ihre Belege im Portal und können Angebote annehmen.

**Terminvorschläge im Angebot:** Im Angebot (Kunde und Lead) gibt es „Terminvorschläge für ein Beratungsgespräch“: bis zu 3 Zeiten eintragen (Dauer aus Einstellungen → Terminbuchung). Belegte Zeiten im Kalender werden abgelehnt. Die Mail nennt die Zeiten, im Angebots-Link wählt der Empfänger eine aus, sie landet sofort im Admin-Kalender, er bekommt eine Bestätigung mit Kalendereinladung und Absage-Link, ihr bekommt Push und Mail. Auch nach dem Ausstellen änderbar, solange noch nichts gebucht ist. Angebote an bestehende Kunden bekommen beim Senden jetzt ebenfalls einen Online-Link zum Ansehen, Annehmen und Terminwählen.

**Angebote nur per Link (ohne PDF-Anhang):** Angebote an Kunden und Leads (auch die Erinnerung) gehen als Mail mit Link, ohne Anhang. Das PDF lädt der Empfänger auf der Angebotsseite herunter. So sehen Sie am grünen „geöffnet“-Hinweis, wer das Angebot angesehen hat. Rechnungen und Mahnungen bleiben als PDF im Anhang.

Wichtig:
- Du hattest dich für **sevDesk** als Buchhaltung entschieden. Das Portal erstellt Rechnungen, die du dort weiterverwenden kannst: Angebote & Rechnungen → „Rechnungen als CSV exportieren". Ob du Rechnungen im Portal oder direkt in sevDesk erstellst, solltest du **einheitlich** halten (gleiche Nummernkreise!).
- **E-Rechnung (ZUGFeRD):** Jede ausgestellte Rechnung und Stornorechnung ist ein PDF/A-3-Dokument mit eingebetteten Rechnungsdaten (Format ZUGFeRD/Factur-X, Profil EN 16931). Das PDF sieht aus wie bisher; Buchhaltungsprogramme (sevDesk, DATEV, Lexware …) lesen die Daten aus dem Anhang `factur-x.xml`. Die Rechnung geht wie gewohnt per Mail; ist die E-Rechnung enthalten, steht ein Satz dazu in der Mail. In der Rechnung steht unten, ob sie enthalten ist (sonst: was fehlt, meist Steuernummer/USt-IdNr. oder Empfängerort), dort lädst du auch die reine XML-Datei herunter. Für Rechnungen an Behörden trägst du im Entwurf die **Leitweg-ID** im Feld „Käuferreferenz“ ein. Reines XRechnung-Format (ohne PDF) gibt es nicht. Ab wann du E-Rechnungen verschicken musst, klärst du mit der Steuerberatung (Empfangspflicht seit 2025, Versandpflicht gestuft 2027/2028; Kleinunternehmer sind vom Versand ausgenommen, die Daten werden trotzdem miterzeugt).
- Referenzkunden bekommen keine Rechnungen.

## Vertriebler: Abrechnung, Verlängerung, Rückbuchung

- **Provisionsabrechnung (PDF)** pro Monat: Admin → Vertriebler → Name → „Abrechnung als PDF". Der Vertriebler lädt sie selbst im Partnerportal (Provisionen → Pro Monat). Es ist eine Abrechnung, keine Rechnung im steuerlichen Sinn.
- **Verlängerungsprovision**: Wird bewusst von Hand erfasst („Verlängerung erfassen", Buchungs-ID und Monat). Betrag = Prozentsatz der freigegebenen Regel × Monatsbetrag × 12 Monate. Das ist meine Auslegung deiner Regel (5 %): bitte prüfen, bevor du die Regel freigibst.
- **Nachlauf**: Wird ein Vertriebler auf „beendet" gesetzt, laufen seine Provisionen noch so viele Monate weiter, wie in `provision.nachlauf_monate` steht (Standard 6).
- **Rückbuchung**: Bei einer bereits ausgezahlten Provision „Zurückbuchen" wählen, die negative Zeile wird im gewählten Monat verrechnet.

## Kosten pro Kunde

Im Kunden steht die Karte „Kosten (KI-Chat) pro Monat" mit Tokens, Kosten in Euro und dem Anteil am Monatsumsatz. Die Preise je 1 Mio. Tokens stehen unter Einstellungen → KI-Assistent (Voreinstellung 3 € / 15 €); bitte mit der aktuellen Anthropic-Preisliste abgleichen. Andere Kosten (Telefonie, Domain, Werbung …) trägst du in derselben Karte unten von Hand ein (Kostenart, Betrag, optional Datum); sie fließen in die Monatssumme ein und werden zusätzlich nach Kostenart aufgeteilt angezeigt.

## Team-Zugänge, Branding, App

- **Mehrere Zugänge pro Kunde**: Der Kunde lädt im Menü **Team** selbst Kolleginnen und Kollegen ein. Rollen: *Inhaber* (alles), *Mitarbeiter* (alles außer Team und Rechnungen), *Nur ansehen*. Der Admin sieht die Rolle in der Zugangs-Tabelle des Kunden.
- **Branding**: Beim Kunden Logo (PNG/JPG, max. 400 KB) und Akzentfarbe setzen; der Kunde sieht beides in seinem Portal.
- **Als App installieren**: Das Portal ist installierbar (Handy: Browser-Menü → „Zum Startbildschirm“; Chrome/Edge am Rechner: Installieren-Symbol in der Adressleiste). Es werden keine Daten auf dem Gerät zwischengespeichert.

## Sicherheit und Überwachung

- **Externe Sicherung**: Eine Hetzner Storage Box bestellen, dann auf dem Server `mkctl offsite-setup u123456@u123456.your-storagebox.de markentrix`. Der Befehl zeigt einen öffentlichen Schlüssel, den du in der Storage-Box-Verwaltung hinterlegst; danach `mkctl offsite-test`. Die Sicherungen werden verschlüsselt hochgeladen. **Die Datei `/opt/markentrix/offsite/passphrase` außerhalb des Servers aufbewahren** (Passwortmanager), sonst sind die Sicherungen nicht lesbar.
- **Wiederherstellungstest**: läuft sonntags automatisch (`mkctl restore-test` von Hand). Er spielt die letzte Sicherung in einen Wegwerf-Container ein und prüft sie. Das Ergebnis steht im Server-Panel.
- **Überwachung (Watchdog)**: Alle 5 Minuten werden Container, Portal, Speicherplatz und Sicherungen geprüft. Alarme kommen per E-Mail, optional zusätzlich per Telegram (`mkctl alarm-telegram <Bot-Token> <Chat-ID>`).
- **Ausfall von außen**: Der Watchdog läuft auf demselben Server. Für den Fall, dass der ganze Server aus ist, zusätzlich einen kostenlosen externen Dienst wie UptimeRobot auf `https://portal.markentrix.de/healthz` einrichten.
- **Testsystem**: siehe `docs/TESTSYSTEM.md`.

## Server-Härtung (wird bei der Installation eingerichtet)

- **Automatische Sicherheitsupdates** des Betriebssystems (unattended-upgrades). Braucht ein Update einen Neustart, meldet der Watchdog das erst nach 7 Tagen per E-Mail; dann `reboot` in der Hetzner-Konsole.
- **fail2ban** sperrt IPs nach 5 falschen SSH-Anmeldungen für 1 Stunde.
- **Log-Rotation**: Docker-Logs sind auf 3 × 10 MB je Container begrenzt, damit die Platte nicht vollläuft.
- **n8n-Version festgehalten**: Die Installation merkt sich die laufende n8n-Version in `.env` (`N8N_VERSION`). Ein `mkctl update` springt dadurch nicht ungewollt auf eine neue Hauptversion. Gezielt wechseln: `mkctl n8n-version <Version>`; vorher wird eine Sicherung gemacht.
- **SSH nur mit Schlüssel**: Erst sicherstellen, dass ein eigener Schlüssel in `/root/.ssh/authorized_keys` steht und du dich damit anmelden kannst (zweites Fenster offen lassen!). Dann `mkctl ssh-haerten`. Rückgängig: `mkctl ssh-haerten --rueckgaengig`. Die Hetzner-Web-Konsole funktioniert unabhängig davon immer weiter.
- **Hetzner Cloud Firewall** (im Hetzner-Konto, nicht auf dem Server): nur Ports 22, 80 und 443 eingehend erlauben.

## Zahlungseingänge abgleichen

Unter „Angebote & Rechnungen" ganz oben: Kontoauszug als CSV aus dem Online-Banking exportieren, Datei auswählen, „Vorschau". Das Portal sucht in den Verwendungszwecken nach Rechnungsnummern offener Rechnungen.

- **Passt genau** (Nummer und Betrag stimmen): kann mit einem Klick als bezahlt gebucht werden.
- **Betrag weicht ab** (Teilzahlung, Skonto, Überzahlung): wird nie automatisch gebucht, bitte selbst prüfen.
- **Nicht zugeordnet**: nur zur Info. Ausgänge werden ignoriert.

Erst die Vorschau, dann „buchen". Derselbe Auszug kann gefahrlos zweimal hochgeladen werden.

## Kunde beendet den Vertrag (Offboarding)

Im Kunden, wenn der Status „gekündigt" oder „beendet" ist, gibt es die Karte „Vertragsende: Datenexport und Löschung":

1. **Datenexport (ZIP)**: alle Daten des Kunden (Anfragen, Kontakte, Wissensbasis, Chat, Rechnungen als PDF, Berichte, AVV, hochgeladene Dateien) zum Übergeben an den Kunden. Passwörter sind nicht enthalten.
2. **Löschen**: Haken „Export wurde übergeben" setzen und die Kundennummer eintippen. Gelöscht werden Inhalte, Zugänge, Kontaktdaten und die Website-Dateien (Website-Ordner erst nach 14 Tagen endgültig, Papierkorb). **Bleiben müssen** aus gesetzlichen Gründen Stammdaten, Rechnungen/Angebote, Verträge, Buchungen, Provisionen, AVV und das Protokoll. Das Löschprotokoll hält fest, was wann gelöscht wurde. Aufbewahrungsfristen (i. d. R. 6 bzw. 8 bis 10 Jahre) bitte mit der Steuerberatung bestätigen.

## Fehler im Portal

Unerwartete Fehler zeigen dem Nutzer nur „Interner Fehler" und erscheinen als Warnung in der Übersicht (unter Alarme), höchstens einmal je Seite und 10 Minuten. Dort bestätigen, wenn erledigt.

## Zusammenarbeit mit Kunden (Nachrichten, Freigaben, Aufgaben, Dokumente)

**Nachrichten (Admin → Nachrichten):** Kunden schreiben im Portal unter „Nachrichten“ (Frage, Auftrag, Änderungswunsch, Problem). Du bekommst eine E-Mail und einen roten Zähler. Antwort mit „Senden“; Status setzen (offen, in Arbeit, wartet auf Kunde, erledigt). „Nur intern“ ist eine Notiz, die der Kunde nie sieht. Bei „erledigt“ wird der Kunde um eine Bewertung (0 bis 10) gebeten. Du kannst auch selbst eine Nachricht oder einen Auftrag an einen Kunden schicken (Kunde öffnen → Nachrichten → Neue Nachricht).

**Freigaben (Kunde öffnen → Neue Freigabe-Bitte):** Text, Beitrag oder Entwurf (optional mit Datei) zur Prüfung schicken. Der Kunde gibt frei oder wünscht eine Änderung (Kommentar Pflicht). Datum, Uhrzeit, Name und IP werden gespeichert. Übersicht aller Freigaben: Admin → Freigaben.

**Aufgaben (Admin → Aufgaben):** Eigene To-dos mit Zuständigem und Fälligkeit. Das System legt selbst Aufgaben an (unbeantwortete Nachrichten, wartende Freigaben) und schickt täglich eine Zusammenfassung. Automatische Aufgaben nur „Erledigt“ markieren.

**Kennzahlen (Admin → Kennzahlen):** Antwortzeit, Bearbeitungsdauer, Freigabedauer, Zufriedenheit und NPS der letzten 90 Tage, dazu eine Tabelle pro Kunde. Kunden sehen auf ihrer Übersicht die eigenen Zahlen und werden einmal pro Quartal um eine Bewertung gebeten.

**Dokumente (Kunde öffnen → Dokumente):** Verträge, Briefings, Logos pro Kunde ablegen, mit Schalter „für Kunden sichtbar“. Kunden haben unter „Dokumente“ ihre eigene Ablage. Erlaubt: PDF, Bilder, Word, Excel, PowerPoint, Text, CSV, ZIP bis 8 MB. Passwörter gehören nicht hierher.

**Selbstbedienung:** Kunden (Inhaber) ändern ihre Rechnungsanschrift selbst, fragen Zusatzmodule per Knopf „Anfragen“ an (landet als Nachricht bei dir) und schalten E-Mails zu Antworten ein oder aus. Firmenname und Rechtsform änderst du.

Beim Beenden eines Kunden (Offboarding) sind Nachrichten, Freigaben, Bewertungen und Dokumente im Datenexport enthalten und werden danach gelöscht.

**Briefing:** Neue Kunden sehen im Portal einen Hinweis und das Menü „Briefing“ (Fragebogen zu Unternehmen, Öffnungszeiten, Auftritt, Inhalten, Zielen). Sie können zwischenspeichern und später abschicken. Beim Abschicken bekommst du eine E-Mail und eine Aufgabe. Die Antworten stehen beim Kunden unter „Briefing“.

**Auswertung:** Kunden sehen unter „Auswertung“ Anfragen, Termine, Anrufe und Agent-Aktionen im laufenden Monat mit Vergleich zum Vormonat, den Verlauf über 12 Wochen, die Quellen der Anfragen und, wenn du sie einträgst, Besucher und Google-Zahlen. Letztere trägst du beim Kunden unter „Zahlen für die Auswertung“ monatlich ein (Besucher, Google-Aufrufe, Bewertungen, Sterne). Sie kommen nicht automatisch.

**Hilfe:** Kunden finden im Menü „Hilfe“ Antworten auf häufige Fragen mit Suche. Funktionen, die ein Kunde nicht gebucht hat, werden ausgeblendet. Die Texte stehen in `portal/static/js/kunde.js` (Liste `HILFE`).

**Website-Check → Leads:** Wer den Check auf markentrix.de nutzt, erscheint als Lead (Admin → Leads) mit Ergebnis und Mail ans Team. Einrichtung: `docs/WEBSITE-CHECK.md`.

## Leads, Onboarding und AVV (Stand Oktober 2026)

- **Übersicht „Heute zu tun“**: oben auf der Admin-Übersicht stehen Nachrichten ohne Antwort, fällige Aufgaben, neue Leads, wartende Freigaben, hängende Onboardings, überfällige Rechnungen und fehlende AVV.
- **Leads**: Einstufung Cold / Warm / HOT (Auswahl in Liste und Detail), Löschen-Knopf, „Angebot erstellen“ (legt bei Bedarf den Kunden an). Leads aus dem Website-Check starten als „Warm“, Anfragen über das Kontaktformular als „HOT“. Schlüssel und Einrichtung: `docs/WEBSITE-CHECK.md`, Schlüssel ablegen mit `bash bin/lead-key.sh`.
- **Onboarding**: Der Kunde sieht auf seiner Übersicht „Dein Start“ mit Fortschritt und den Schritten, bei denen er etwas tun muss. Nach 3 Tagen bekommt er einmal pro Woche eine Erinnerung per Mail, nach 5 Tagen entsteht für dich eine Aufgabe „Onboarding nachfassen“. In der Kundenliste steht bei Kunden im Onboarding „Start: x von y“.
- **Module** sind in der Kundenliste einzeln sichtbar und dort schaltbar.
- **AVV per Klick**: Kunde → AVV → „Im Portal zur Bestätigung freigeben“. Der Kunde bekommt eine Mail, liest den Vertrag und bestätigt mit Namen und Häkchen. Das PDF enthält danach einen Bestätigungsvermerk (Name, Zeit, Prüfsumme), der Nachweis liegt zusätzlich in der Datenbank. Der Weg über Mail und Upload eines unterschriebenen PDFs bleibt möglich.
- **Unterauftragsverarbeiter im AVV**: Einstellungen → „AVV: Unterauftragsverarbeiter“. Leer lassen = Standardliste.

## Weitere Funktionen (Oktober 2026)

- **Kontaktergebnis** bei Leads (Admin und Vertriebler): per Klick „Angerufen: erreicht / nicht erreicht", „E-Mail geschickt", „Termin vereinbart" usw. Status und Wiedervorlage ziehen automatisch nach, der Verlauf wird geführt.
- **Monatsbericht**: unter dem Kunden „Texte" öffnen, Einordnung und nächste Schritte schreiben (oder KI-Entwurf), speichern, erneut senden. Beides steht im PDF und im Kundenportal.
- **Status-Seite** im Kundenportal: offene Anfragen, was auf den Kunden wartet, Erreichbarkeit der Websites, aktive Module.
- **Folgemails** (Einstellungen → Folgemails): standardmäßig aus. Nur Leads mit Einwilligung, mit Abmeldelink. Vor dem Einschalten rechtlich prüfen lassen.
- **Terminbuchung** (Einstellungen → Terminbuchung): Seite `/buchen` im Portal, Link auf die Website setzen. Interessenten wählen einen Slot, du bekommst Mail mit Kalendereinladung, der Lead steht auf „Termin".
- **Kalender** (Admin → Täglich → Kalender, Migration 150): Monats- und Wochenansicht mit gebuchten Erstgesprächen, eigenen Terminen, Sperren und Wiedervorlagen. Eigene Termine und Sperren blockieren die Online-Buchung. Gespräche verschieben oder absagen (Mail mit neuer .ics an den Interessenten). Nur im Portal, kein Abgleich mit Google oder Handy. **Website-Baustein:** `<div data-mk-erstgespraech></div>` plus `<script src="https://portal.markentrix.de/static/js/erstgespraech.js" defer></script>`; erlaubte Domains unter Einstellungen → Terminbuchung (Standard markentrix.de, nur https). Nach erfolgreicher Buchung löst der Baustein das Browser-Ereignis `mk-erstgespraech-gebucht` aus (ohne persönliche Daten, `detail.wann`) für die Messung. Kein iframe: die Website-CSP braucht `portal.markentrix.de` nur bei `script-src` und `connect-src`.
- **Mitarbeiter & Rechte** (Einstellungen): Mitarbeiter einladen und nur Bereiche freigeben (Kunden, Nachrichten, Leads, Rechnungen & Preise, Einstellungen). Nur Konten mit vollem Zugriff verwalten das.
- **Leads aus Excel/CSV importieren** (Leads, weiter unten): Datei wählen, mit „Datei prüfen“ die Vorschau ansehen (erkannte Spalten, Dubletten, Fehler), dann importieren. Listenname, Einstufung und Vertriebler legst du gleich fest. Die Leadliste hat Filter für Suche, Quelle, Einstufung, Vertriebler und Importliste.
- **Leads-Übersicht**: 50 Leads pro Seite, Haken vorne für Sammelaktionen (Einstufung, Vertriebler, Status setzen, löschen), auch für alle Treffer eines Filters.
- **Vertriebler einladen**: Beim Anlegen (Haken „Einladung senden“) oder später in der Vertriebsliste über „Einladung senden“. Der Vertriebler bekommt eine Mail mit Link zum Passwort setzen für das Vertriebsportal.
- **Vertriebler: „Heute anrufen“** ist die Startseite des Vertriebsportals: fällige Wiedervorlagen, heiße Leads ohne Anruf, neu zugewiesene Leads, mit Telefon-Button.
- **Gesprächsleitfaden (KI)** in jedem Lead (Admin und Vertrieb): Einstieg, Fragen, Nutzen, drei Einwände mit Antworten, Abschluss. Braucht den KI-Schlüssel (Einstellungen → KI). Nur ein Vorschlag, nichts ablesen oder versprechen.
- **Vertriebs-Auswertung** (Admin, links): Trichter von Leads über Bearbeitet, Erreicht, Termine bis Kunden, je Vertriebler, Importliste, Branche und Quelle.
- **Systemstatus** oben in der Admin-Übersicht: Sicherung, externe Sicherung, Festplatte, Zertifikat, E-Mail-Versand. Die Daten liefert die Server-Überwachung (watchdog), nach dem Update ab dem nächsten 5-Minuten-Lauf. Meldet sie sich länger als eine Stunde nicht, kommt eine Mail.
- **Anmelde-Link per E-Mail** auf der Login-Seite für Kunden und Vertriebler ohne Zwei-Faktor-Anmeldung (15 Minuten gültig, einmalig). Administratoren und Konten mit 2FA melden sich weiter mit Passwort.
- **Änderungshistorie** bei jedem Kunden: wer hat wann was geändert.
- **Kunden-Frühwarnung** (oben in der Admin-Übersicht): Kunden mit Anzeichen für eine Kündigung (lange nicht angemeldet, Anfragen eingebrochen, überfällige Rechnung, schlechte Zufriedenheit, unbeantwortete Nachricht). Jeden Montag kommt dazu eine Mail.
- **Lastschrift oder Überweisung**: Einstellungen → „Zahlung & Mahnwesen“: Gläubiger-ID (kostenlos bei der Bundesbank) eintragen, IBAN in den Firmendaten. Danach kann der Kunde unter Angebote & Rechnungen ein SEPA-Mandat erteilen (Bestätigungsmail inklusive). Unter Angebote & Rechnungen → „Lastschrift-Einzug“ wählst du Rechnungen und das Einzugsdatum, das Portal erstellt die Datei (pain.008) für das Online-Banking und kündigt den Einzug per Mail an. Den Zahlungseingang bucht wie bisher der Kontoauszug-Abgleich. Bei Rücklastschrift: „Zurücksetzen“. Es gibt kein Zahlungsdienst-Konto und keine Online-Kartenzahlung.
- **Automatische Zahlungserinnerungen** (gleiche Einstellung, standardmäßig aus): Erinnerung, 1. und 2. Mahnung nach einstellbaren Tagen, werktags, nicht bei angekündigtem Einzug und nicht bei Referenzkunden. Keine Gebühren oder Zinsen.
- **Anrufprotokoll** (Einstellungen → Telefon-Assistent): Geheimnis erzeugen, beim Anbieter des Telefon-Assistenten (z. B. Famulor) einen Webhook auf `/api/webhook/telefon/KUNDENNUMMER?s=GEHEIMNIS` eintragen. Anrufe erscheinen beim Kunden unter „Anrufe“, eingehende zusätzlich als Anfrage. Nummern, Namen und Zusammenfassungen werden nach 180 Tagen gelöscht. Das genaue Format des Anbieters wird tolerant gelesen, bitte mit einem Testanruf prüfen. **Besser:** Je Kunde eine eigene Adresse (dort „Adresse zeigen“ mit der Kundennummer): Das Geheimnis gilt nur für diesen Kunden. Sind alle Anbieter umgestellt, „Gemeinsames Geheimnis abschalten“ aktivieren. Ein neues Hauptgeheimnis macht alle Adressen ungültig.
- **Branchenvorlagen**: beim Kunden unten „Branchenvorlage“ (Kfz, Friseur, Restaurant, Handwerk, Einzelhandel, Fitness): legt Wissenseinträge (inaktiv, mit Platzhaltern), Beitrags-Entwürfe und Aufgaben an. Nichts wird veröffentlicht oder vom Assistenten benutzt, bevor du es prüfst und aktivierst.
- **App & Push-Nachrichten**: in Einstellungen (Admin), Konto (Vertrieb) und Einstellungen (Kunde) gibt es die Karte „App & Benachrichtigungen“. Anlässe: neue Anfrage/Anruf (Kunde), neue Leads und „Heute anrufen“ am Morgen (Vertrieb), Gespräch gebucht, Kundennachricht, Website-Check, Frühwarnung (Admin). Die Nachrichten enthalten keine Namen. Auf dem iPhone geht es erst, wenn das Portal zum Home-Bildschirm hinzugefügt wurde.
- **Befehlspalette (Strg+K)**: im Admin-Menü oben „Suchen“ – findet Kunden, Leads, Rechnungen/Angebote, Nachrichten und Aufgaben und bietet Aktionen an (z. B. „Neuer Kunde“, „Rechnung für …“). Der Knopf **+ Neu** darunter zeigt nur die Anlegen-Aktionen. Alles nur für Bereiche, für die dein Konto Rechte hat.
- **Zustand & Verlauf**: auf jeder Kundenseite ganz oben – Risiko, offene Beträge, letzter Login, nächste Aufgabe und eine Zeitachse aller Ereignisse.
- **Jetzt wichtig**: erste Karte der Admin-Übersicht – eine Liste, nach Dringlichkeit sortiert (Systemprobleme, überfällige Rechnungen, Kündigungsrisiko, Nachrichten, Aufgaben …). Bereiche ohne Handlungsbedarf erscheinen nur als grüne Markierung. Die älteren Einzelkarten (System, Heute, Frühwarnung) sind standardmäßig ausgeblendet; über „Ansicht anpassen“ kannst du sie wieder einblenden.
- **Geschäftszahlen**: auf der Admin-Übersicht (MRR, Kündigungen, offene Rechnungen, Zahlungseingang 12 Monate) mit Vergleich zum Vormonat, anklickbaren Kacheln, **MRR-Ziel** (Button „MRR-Ziel setzen“), Verkaufstrichter der letzten 90 Tage und einer 30-Tage-Prognose der erwarteten Zahlungseingänge. Vergleiche und Trichter werden erst mit Daten aussagekräftig. Am Monatsanfang kommt eine Zusammenfassung per Mail.
- **Dein Monat mit Markentrix** (Kunden-Übersicht): Anfragen, Anrufe und Termine dieses Monats im Vergleich zum Vormonat, „Dein nächster Schritt“ und ein Knopf „Zusammenfassung kopieren“.
- **Ansicht anpassen**: Button oben rechts auf der Übersicht (Admin und Kunde) – nicht benötigte Karten ausblenden. Gilt pro Person.
- **Zahlungserinnerung mit Klick**: In „Jetzt wichtig“, auf „Mein Tag“ und in der Rechnungsliste („Zahlungserinnerungen prüfen“, auch über Strg+K) öffnet sich ein Fenster mit allen überfälligen Rechnungen, der nächsten Stufe (Erinnerung, 1. Mahnung, 2. Mahnung) und einem fertigen Mailtext. Du kannst jeden Text ansehen und ändern und sendest dann die ausgewählten Mails (mit PDF). Es wird nichts automatisch verschickt. Warnung, wenn gerade erst gemahnt wurde. Das automatische Mahnwesen bleibt davon unabhängig und bis zur Rechtsprüfung aus.
- **Sammelaktionen**: In Kundenliste und Rechnungsliste Haken setzen. Kunden: Aufgabe für alle anlegen, Sammelmail (mit Vorlage und Platzhaltern, höchstens 40, jeder bekommt seine eigene Mail), Aufgabenpaket, CSV. Rechnungen: Erinnerungen dazu prüfen, CSV. Leads hatten das schon.
- **Gespeicherte Filter**: In Kunden (Suche, Status, AVV fehlt, Referenz), Leads und Rechnungen: Filter setzen, „Aktuelle Auswahl speichern“. Danach im Auswahlfeld oder unter „Mein Tag → Meine Filter“ mit einem Klick öffnen. „Link kopieren“ gibt eine Adresse, die den Filter enthält.
- **Mein Tag**: Eigene Seite im Menü: deine fälligen Aufgaben (mit „Erledigt“), Wiedervorlagen, wartende Nachrichten, überfällige Rechnungen, hängende Freigaben, fehlende AVV und deine gespeicherten Filter.
- **Textvorlagen** (Einstellungen): Mail-Vorlagen (Willkommen, Rückfrage zum Briefing, Terminbestätigung, Freigabe-Erinnerung) mit Platzhaltern {firma}, {name}, {kundennummer}, {ort}. Sie lassen sich in Nachrichten-Antworten einfügen und in Sammelmails nutzen. Aufgabenpakete (z. B. „Neuer Kunde: 8 Schritte“) legst du beim Kunden mit „Aufgabenpaket anlegen“ an; doppelt anlegen erzeugt nichts doppelt.
- **Betriebs-Ampel** (Übersicht): Server-Überwachung, lokale und externe Sicherung, Zertifikat, Speicherplatz, Hintergrundjobs und Mailversand als Ampel. Rot erscheint auch in „Jetzt wichtig“. Grau heißt: noch keine Messwerte (z. B. Wächter noch nicht eingerichtet).
- **Betriebsalarm**: Wird ein Punkt der Betriebs-Ampel rot (Sicherung, Zertifikat, Speicher, Mailversand, stumme Überwachung), bekommen alle Admins sofort eine Push-Nachricht (auch in der Glocke) und eine Mail. Bleibt es rot, kommt nach 24 Stunden eine Erinnerung; wird es wieder grün, eine Entwarnung. Abschalten unter „App & Benachrichtigungen“ → „Betriebsalarm“.
- **Glocke 🔔**: in allen drei Portalen; sammelt die Benachrichtigungen, auch ohne Push. Welche Anlässe als Push kommen, stellst du in der Karte „App & Benachrichtigungen“ ein.

## Automatische Tests

Weitere Unterlagen: `docs/ARCHITEKTUR.md` (Aufbau für Entwickler), `docs/LOESCHKONZEPT.md`, `docs/PILOT-CHECKLISTE.md`. Beispieldaten zum Üben: `mkctl demo-daten` (wieder löschen: `mkctl demo-daten-entfernen`).

`sudo bash tests/run.sh` auf einem Entwicklungsrechner (nie auf dem Produktivserver) legt eine eigene Test-Datenbank an und prüft alle Funktionen. Bei GitHub läuft derselbe Test bei jedem Push (Reiter „Actions").

## Vertriebler-Portal: Mein Tag, Leitfaden, Zahlen, Angebotsanfrage

- **Heute anrufen** (Startseite, handytauglich): oben der Wochenfortschritt, darunter fällige Wiedervorlagen, heiße und neue Leads. Pro Lead: *Anrufen* (Telefon wählt), *Nicht erreicht* (ein Klick, Wiedervorlage in 2 Tagen), *Gesprochen …* und *Termin …* (Dialog mit Notiz und Wiedervorlage mit Schnellwahl Morgen / In 3 Tagen / Nächste Woche), *Kein Interesse* (mit Rückfrage). Erledigte Leads verschwinden aus der Liste.
- **Lead-Detail**: „Kontakt festhalten“ mit Schnellwahl und „Speichern & nächster Lead“; Branchenhinweis (wenn die Branche erkannt wird); „Angebot anfragen“; „Nach dem Gespräch“ (Mail-Entwurf, öffnet das eigene Mailprogramm, das Portal verschickt nichts).
- **Leitfaden**: Eröffnung, Fragen, Einwände, Abschluss und Branchenhinweise. Admin: *Einstellungen → Gesprächsleitfaden* (Textformat, „Auf Standard zurücksetzen“). Es sind Vorschläge ohne Preise und Zusagen; Formulierungen bitte rechtlich prüfen lassen.
- **Meine Zahlen**: Anrufe, erreicht, Termine, neue Kunden (Woche/Monat, Vergleich zur Vorwoche), Quoten, Wochenziel (änderbar) und ein *Rechenbeispiel* zur Provision. Das Beispiel ist keine Zusage.
- **Angebotsanfragen**: Der Vertriebler wählt Paket und Notiz. Du erhältst eine Aufgabe und eine Mitteilung, im Lead (Admin) setzt du den Status (Angefragt / In Prüfung / Angebot ist raus / Angenommen / Abgelehnt) und einen Hinweis; der Vertriebler wird benachrichtigt.

## Kunden-Portal: Heute, Anfragen-Inbox, Bewertungen

- **Heute** ist die Startseite der Kunden (handytauglich): offene Anfragen und Rückrufe (Anrufen, Antworten, Erledigt, Spam), Termine heute und morgen (Bestätigen, Erledigt, Nicht erschienen, Absagen), was auf ihn wartet (Freigaben, Nachrichten) und Bewertungsvorschläge.
- **Antworten** (auch in der Anfragen-Liste): fünf Standardvorlagen (Termin bestätigen, Rückruf, Wir melden uns, Rückfrage, Absage) plus eigene Vorlagen; Platzhalter {name} und {firma} werden gefüllt. Das Portal verschickt nichts: Der Kunde öffnet damit sein eigenes Mailprogramm, WhatsApp oder SMS; danach wird die Anfrage als beantwortet markiert.
- **Bewertungen** (Modul Anfragen & Termine): Der Kunde hinterlegt seinen Google-Bewertungslink, bereitet Bitten vor (Vorschläge aus erledigten Terminen der letzten 30 Tage, oder manuell), prüft den Text und sendet selbst. Dieselbe Person wird innerhalb von 90 Tagen nur einmal gefragt. Hinweise zu Freiwilligkeit und Werbung per Mail stehen auf der Seite; bitte rechtlich prüfen lassen (docs/ANWALT-CHECKLISTE).
- **Admin-Übersicht**: Einträge unter „Jetzt wichtig“ lassen sich pro Browser 7 Tage ausblenden („Wieder anzeigen“ holt sie zurück). Die Ursache bleibt bestehen, nur der Hinweis wird ruhiggestellt.

## Diagramme, Reise-Karte, Onboarding-Board, Pipeline, Suche, Rückgängig

- **Kunden → Auswertung → „Dein Verlauf“**: Anfragen und Termine pro Woche (26 volle Wochen), Quellen-Ring, Trichter Anfrage → Termin, Anfragen nach Wochentag, Antwortzeit (ab 2 Monaten Daten) und Klartext-Sätze. Bei weniger als 10 Anfragen in 90 Tagen steht ehrlich, dass es noch keine Aussage gibt. Jedes Diagramm hat eine Tabelle als Alternative; „Drucken / als PDF speichern“ nutzt die Druckfunktion des Browsers.
- **Reise-Karte** (Kunden-Übersicht, solange der Kunde im Onboarding ist): Phasen Start, Briefing & Material, Aufbau, Live & Übergabe mit Haken; darunter nur die Schritte der aktuellen Phase.
- **Admin → Onboarding**: Spalten pro Phase. Die Phase ergibt sich automatisch aus der Checkliste (erste Phase mit offenem Punkt), Karten werden deshalb nicht von Hand gezogen. „Hängt am Start“ erscheint nach 5 Tagen ohne erledigte Startpunkte.
- **Admin → Pipeline** und **Vertriebler → Pipeline**: Leads als Spalten (Neu bis Gewonnen), Verschieben per Ziehen oder Auswahlfeld, danach 10 Sekunden „Rückgängig“. Pro Spalte werden 25 Leads gezeigt (heiß zuerst), der Rest steht in der Liste. Trichter mit Abschlussquote der letzten 180 Tage (erst ab 8 entschiedenen Leads). Die **Prognose** (nur Admin) rechnet: offene Angebote × Abschlussquote × durchschnittlicher Monatswert je Kunde. Das ist eine Schätzung, keine Zusage.
- **Suche (Strg+K)** findet zusätzlich Kundenanfragen, Termine und Vertriebler und zeigt ohne Eingabe die zuletzt geöffneten Seiten (nur in diesem Browser).
- **Rückgängig** gibt es bei Sammelaktionen (Aufgaben, Aufgabenpakete; erledigte bleiben erhalten), „Ausblenden“ in der Übersicht, Pipeline-Verschiebungen und bei Anfragen/Terminen auf der Kunden-Seite „Heute“. Versendete Sammelmails lassen sich nicht zurückholen.

## Menü, „Heute zuerst“ und Darstellung
- **Menü in Gruppen** (Admin, Kunden-Portal, Vertriebler-Portal): Die Punkte sind nach Arbeitsablauf sortiert, zum Beispiel „Täglich“, „Verstehen“, „Mein Betrieb“, „Verwaltung“. Ein Klick auf den Gruppennamen klappt sie auf oder zu; das merkt sich das Gerät. Die Gruppe der gerade geöffneten Seite ist immer offen. Ist eine Gruppe zu, zeigt sie die Zahl der offenen Hinweise. Auf dem Handy bleibt das Menü eine durchgehende Leiste.
- **Admin „Heute zuerst“**: Oben auf der Übersicht stehen die 3 wichtigsten Dinge des Tages mit einem Knopf. Die Reihenfolge kommt aus derselben Liste wie „Jetzt wichtig“; ausgeblendete Hinweise erscheinen auch hier nicht. Die Karte lässt sich über „Ansicht anpassen“ ausblenden.
- **Kunden „Dein nächster Schritt“**: Auf „Heute“ steht genau ein Schritt, zum Beispiel die älteste Anfrage beantworten, einen Termin bestätigen oder eine Freigabe prüfen. Ist nichts offen, steht dort „Alles erledigt“.
- **Wochenrückblick**: Montags ab 8 Uhr bekommen Kunden, Vertriebler und Admins eine Push-Nachricht mit den Zahlen der letzten Woche (nur Zahlen, keine Namen). Abschaltbar unter „App & Benachrichtigungen“ → „Montags: Wochenrückblick“.
- **Dunkelmodus**: Der Knopf neben der Glocke wechselt zwischen automatisch (folgt dem Gerät), hell und dunkel. Die Wahl wird je Gerät gemerkt.

## Angebot direkt an einen Lead senden
- Im Lead oben auf **„Angebot senden“**. Im Dialog Paket aus dem Katalog wählen (Preise kommen aus „Preise & Konditionen“, du kannst sie anpassen), bei Bedarf eigene Positionen ergänzen, Empfänger-Mail prüfen, **„PDF-Vorschau“** ansehen und **„Angebot jetzt senden“**. Der Lead wird dafür nicht zum Kunden.
- Der Lead bekommt eine Mail mit dem PDF und einem **Online-Link**. Auf der Seite sieht er das Angebot, öffnet das PDF und kann mit Namen und einem Klick **verbindlich annehmen** oder ablehnen. Der Link ist geheim, nur für dieses Angebot und bei erneutem Senden wird ein neuer erzeugt (der alte erlischt).
- Du bekommst Push, Glocke und bei Annahme eine Mail: **angesehen**, **angenommen**, **abgelehnt**. Bei Annahme legt das Portal eine Aufgabe „Kunde anlegen“ an. Dann im Lead **„Zum Kunden machen“**: Das Angebot wandert mit zum Kunden, daraus lässt sich die Rechnung erstellen.
- Ist der E-Mail-Versand nicht eingerichtet, bekommst du den Link zum Kopieren (für WhatsApp oder dein Mailprogramm).
- Der Vertriebler sieht den Stand seiner Angebotsanfrage automatisch („Angebot ist raus“, „angenommen“). Gesperrte Leads, Leads ohne Einwilligung, verlorene und tote Leads bekommen kein Angebot. Wird ein Lead gelöscht, verschwinden auch seine Angebote.
- **Nummer falsch / nicht erreichbar** im Lead legt ihn ab (Status „tot“, keine Wiedervorlage mehr).

## Handy-Leiste, Erststart-Tour und Nutzungsmessung

- **Handy-Leiste (Kunden):** Am Handy gibt es unten eine feste Leiste mit „Heute“, „Anfragen“, „Termine“ und „Mehr“. „Mehr“ öffnet das ganze Menü samt Dunkelmodus und Abmelden. Buttons und Eingabefelder sind größer, damit man sie mit dem Daumen trifft. Ein Wischen zwischen Seiten gibt es bewusst nicht.
- **Erststart-Tour:** Beim ersten Login zeigt das Kunden-Portal drei kurze Schritte (Heute, Anfragen/Nachrichten, Hilfe). „Überspringen“ oder „Fertig“ merkt sich das Konto. Unter „Hilfe“ gibt es „Tour nochmal ansehen“.
- **Nutzungsmessung:** Unter Admin → Protokoll steht, welche Seiten genutzt werden, wie viele Personen in den letzten 7/30 Tagen aktiv waren und wie viele Kunden die Tour gesehen haben. Gespeichert werden nur Seitenname, Tag und Rolle (keine Inhalte), nach 180 Tagen wird gelöscht. Der Satz steht in der Standard-Datenschutzerklärung; falls ihr einen eigenen Text habt, bitte ergänzen.

## Angebot an Neukunden

Unter Admin → Angebote & Rechnungen gibt es oben „+ Angebot an Neukunden“. Du trägst nur Firma und E-Mail ein (Ansprechpartner, Telefon, Ort sind optional), der Kontakt wird als Lead angelegt und es öffnet sich direkt der Angebotsdialog. Das PDF kommt im Markentrix-Design (Navy-Kopf, Farbverlauf, Inter/Space Grotesk), der Kunde bekommt Mail mit PDF und Link und kann online annehmen oder ablehnen. Nach der Annahme legst du ihn mit „Zum Kunden machen“ an, das Angebot wandert mit.

Im Angebotsdialog steht unter den Positionen **„Das bekommt der Kunde“**. Der Text kommt aus dem gewählten Paket (Leistungsumfang je Produkt) und lässt sich pro Angebot frei ändern: eine Zeile pro Punkt, „## “ davor macht eine Zwischenüberschrift. Er erscheint im PDF als Karte „Das bekommen Sie“ mit Häkchen und auf der Online-Angebotsseite. Die Standardtexte der Pakete (außer BUSINESS WEB) sind aus der Katalogbeschreibung abgeleitet, bitte einmal prüfen.

**Angebote im Blick:** Auf der Admin-Übersicht zeigt die Karte „Angebote im Blick“ alle offenen Angebote (an Leads und Kunden) mit Stand: *Angenommen*, *Angesehen* (der Kunde hat den Link geöffnet, aber noch nicht geantwortet), *Gesendet, noch nicht geöffnet*, *Abgelaufen*, *Abgelehnt*. Angenommene und abgelehnte bleiben 30 Tage sichtbar. Dazu melden sich „Heute zuerst“ und „Jetzt wichtig“: angenommen → Kunde anlegen, angesehen → jetzt anrufen, seit 3 Tagen ungeöffnet → nachfassen. Die Karte lässt sich unter „Ansicht anpassen“ aus- und einblenden. Beim Versenden bekommt der Entwurf automatisch die nächste Angebotsnummer und das heutige Datum, die Gültigkeit (14/30/60 Tage) rechnet ab dann.

**Lead-Daten ändern:** In der Lead-Ansicht gibt es oben in der Karte „Daten“ den Knopf „Daten bearbeiten“ (Firma, Ansprechpartner, E-Mail, Telefon, Website, Branche, PLZ, Ort). Feld leeren = Angabe entfernen. Praktisch, wenn die E-Mail fehlt: eintragen, dann beim Angebot „Erneut per Mail senden“.

## Angebote: Nachfassen, Kopieren, Pflege und Auswertung (Oktober 2026)

- **Entwurf weiterbearbeiten:** „Bearbeiten und senden“ lädt jetzt den gespeicherten Entwurf (Positionen, Texte, „Das bekommt der Kunde“).
- **Angebot kopieren:** In der Angebotsliste des Leads und im Belege-Editor gibt es „Kopieren“ (neuer Entwurf mit denselben Positionen und Texten). Bei „+ Angebot an Neukunden“ kann man oben ein früheres Angebot als **Vorlage** wählen; der Firmenname im Text wird auf den neuen Empfänger umgestellt.
- **Erinnerung senden:** Bei einem verschickten Lead-Angebot gibt es „Erinnerung senden“ (kurze Nachfrage-Mail mit Angebot und neuem Link; der alte Link gilt dann nicht mehr). Erscheint auch im Verlauf des Leads.
- **Leistungstexte der Pakete pflegen:** Unter „Preise & Konditionen“ gibt es die Karte „Leistungstexte der Pakete“. Änderungen gelten für neue Angebote, versendete bleiben unverändert.
- **Belege-Editor:** Angebote an bestehende Kunden haben jetzt auch „Das bekommt der Kunde“ (mit Paket-Auswahl).
- **Bedingungen im Angebot:** Unter Einstellungen → Firmendaten gibt es „Bedingungen unter jedem Angebot“. Der Text erscheint im PDF und auf der Online-Seite. Bitte selbst festlegen und rechtlich prüfen lassen (AGB, Laufzeit, Kündigung, Zahlung).
- **Datenschutz:** Hast du eine eigene Datenschutzerklärung hinterlegt, erscheint unter Einstellungen → Rechtstexte ein Hinweis mit Knopf „Satz am Ende einfügen“, solange die Nutzungsstatistik dort nicht genannt wird.
- **Auswertung:** Auf „Angebote & Rechnungen“ steht oben die Karte „Angebote: Auswertung“ (verschickt, angesehen, angenommen, Quote, Zeit bis zur Annahme, Pakete).
- **Nutzung:** Unter Protokoll steht „Nie geöffnet“ und „Selten“ erst, wenn die Messung 14 Tage läuft (vorher wäre es Zufall).


## Zusagen aus dem AVV und wie das Portal sie umsetzt (Stand Oktober 2026)
- **Zwei-Faktor-Anmeldung für Admins ist Pflicht** (AVV Anlage 2). Ein Admin ohne 2FA kann sich anmelden, sieht aber nur die Einrichtungsseite, bis die Authenticator-App gekoppelt ist. Kunden- und Vertriebskonten: freiwillig. Notfall: `mkctl admin-reset <E-Mail>` setzt auch die 2FA zurück. Zum Abschalten der Pflicht (nicht empfohlen) `PORTAL_ADMIN_2FA=0` in der Umgebung des Portals setzen, dann steht aber der AVV-Text nicht mehr.
- **Aufbewahrung**: Chatverläufe 6 Monate (180 Tage), Audit-Log 12 Monate, Telefon-Zusammenfassungen 180 Tage, Sicherungen 30 Tage. Das läuft täglich automatisch und steht im Löschprotokoll. Das Audit-Log ist für die Anwendung unveränderlich; nur eine feste Datenbankfunktion löscht Einträge, die älter als 12 Monate sind.
- **Alte AVV (Version 1) ersetzen**: Beim Kunden erscheint ein Hinweis „Neue Fassung (Version 2) vorbereiten“, in der Übersicht „Heute“ steht „AVV: neue Fassung fehlt noch“. Der Dialog hat eine **Vorschau (PDF)**, ohne etwas zu speichern. Die alte Fassung bleibt als Nachweis liegen.
- **Änderung bei Unterauftragsverarbeitern ankündigen** (Einstellungen → „AVV: Änderung bei Unterauftragsverarbeitern ankündigen“): Anbieter, Leistung, Modul und Datum eintragen (mindestens vier Wochen Vorlauf, sonst lehnt das Portal ab). Betroffene Kunden bekommen eine Mail, im Kundenportal steht die Ankündigung unter „Datenschutz-Vertrag“ mit Knopf **Widerspruch einlegen** (bis zum Datum). Du bekommst bei Widerspruch eine Mail, in der Liste steht der Kunde mit Begründung. Die Anbieterliste änderst du erst zum angekündigten Datum, und nicht für Kunden, die widersprochen haben.
- **Überwachung und Wiederherstellungstest** liefen schon vorher: Prüfung alle 5 Minuten (Container, Portal von außen, Festplatte, Zertifikat, Sicherungsalter, Hintergrundjobs, Mailversand) mit Alarm per Mail und optional Telegram; wöchentlicher automatischer Wiederherstellungstest. Details und der Jahres-Probelauf: `docs/WIEDERHERSTELLUNG.md`.

## Domains, Freigaben mit Dateien und Versionen, Vertretung (Stand Oktober 2026)

**Domains pro Kunde.** Im Kundenblatt gibt es die Karte „Domains“: Domain, Registrar (Standard INWX), Inhaber (Kunde oder Markentrix) mit Name und Kontakt, Registrierung, Ablaufdatum, automatische Verlängerung, Jahrespreis, Status und Notiz. Auth-Codes werden bewusst nicht gespeichert. Wer in 60 Tagen abläuft, steht unter „Heute“ (als Aufgabe, ohne Doppelungen). Die Domains landen im Datenexport beim Offboarding, die Jahrespreise in der Kostenübersicht. Beim AVV schlägt das Portal Domains vor, die Markentrix bei INWX für den Kunden hält. Im Onboarding gilt der Schritt „Domain erfasst“ automatisch als erledigt, sobald Inhaber und Ablaufdatum eingetragen sind.

**Freigaben mit mehreren Dateien.** Im Kundenblatt unter „Freigaben“ → „Neue Freigabe-Bitte“: Titel, Art, Text, beliebig viele Bilder oder PDFs anhängen, optional geplante Veröffentlichung. Der Kunde bekommt eine Mail mit Link; im Portal sieht er dasselbe.

**Vorlagen.** Über das Auswahlfeld „Vorlage wählen“ füllst du Titel und Text vor (fünf Standardvorlagen sind angelegt, zum Beispiel Social-Post Wochenangebot). „Als Vorlage speichern“ legt eigene an, „Vorlage löschen“ entfernt sie.

**Freigabe per Mail-Link ohne Anmeldung.** Der Link ist 14 Tage gültig und führt auf eine Seite mit Text, Bildern und zwei Knöpfen („Freigeben“ / „Änderung wünschen“). Pflicht ist der volle Name; bei einer Änderung zusätzlich eine Begründung. Gespeichert werden Datum, Uhrzeit, Name, IP-Adresse und der Vermerk „per Link“. Im Link steht nur ein Zufallswert, in der Datenbank liegt nur dessen Prüfsumme. Ist der Link abgelaufen, kann der Kunde sich im Portal anmelden oder ihr schickt eine neue Bitte.

**Versionen.** Wünscht der Kunde Änderungen, steht in der Liste „Neue Version senden“. Die Überarbeitung geht als Version 2, 3 … an den Kunden, der frühere Kommentar steht dabei. Pro Ablehnung gibt es genau eine neue Version; der geplante Termin wird übernommen.

**Freigabe-Kalender.** Unter „Freigaben“ oben: die nächsten 14 Tage mit allen geplanten Veröffentlichungen, gelb = wartet, grün = freigegeben, rot = Änderung gewünscht, darunter wartende Freigaben ohne Termin. Fehlt eine Freigabe zwei Tage vor dem Termin, erscheint unter „Heute“ eine Aufgabe „jetzt anrufen“.

**Telefonat nach 5 Tagen.** Reagiert ein Kunde fünf Tage nicht auf eine Freigabe, schlägt „Heute“ einen Anruf vor (mit Telefonnummer als Direktlink).

**Vertretung.** Der Inhaber trägt unter Konto → Vertretung eine zweite Person mit Zeitraum ein (zum Beispiel Urlaub). Nur in diesem Zeitraum bekommt sie die Freigabe-Mails zusätzlich. Eine Entscheidung per Link zählt wie jede andere und wird mit dem Namen festgehalten.

**Vertragsstand.** Unter Verwaltung zeigt „Vertragsstand“ auf einen Blick, ob die Zusagen aus dem AVV eingehalten werden: 2FA, Audit-/Chat-Aufbewahrung, Sicherung, Restore-Test, AVV-Fassung, Widersprüche, ablaufende Domains.

**Bewertungsanfrage und Monatsbericht** gab es schon: Der Monatsbericht geht automatisch per Mail raus, die Bewertungsanfrage nach einem erledigten Termin verschickst du bewusst selbst über deinen eigenen Kanal.

## App auf dem Handy installieren (Android und iPhone)

Das Portal ist eine installierbare Web-App. Es gibt keine eigene APK-Datei und keinen App-Store-Eintrag. Deshalb ist sie immer sofort auf dem neuesten Stand, Updates muss niemand einspielen.

- **Android:** In **Google Chrome** das Menü ⋮ öffnen und „App installieren“ wählen. Nicht über andere Browser (Samsung Internet, Opera, Vivaldi …) und nicht über eine heruntergeladene Datei installieren: Das erzeugt teils eine App, die Google Play Protect als „unsichere App blockiert“ meldet. Eine schon so angelegte App einfach löschen und über Chrome neu installieren.
- **iPhone:** In **Safari** auf das Teilen-Symbol tippen, „Zum Home-Bildschirm“, „Hinzufügen“. Erst dann sind auch Benachrichtigungen möglich.
- Im Portal steht dieselbe Anleitung unter Konto bzw. Einstellungen in der Karte „App & Benachrichtigungen“, passend zum Gerät. Öffnet jemand das Portal in einem anderen Android-Browser, weist die Karte auf Chrome hin.
- Echte Store-Apps (Google Play, Apple App Store) wären nur mit Entwicklerkonten möglich (Google einmalig ca. 25 US-Dollar, Apple ca. 99 US-Dollar pro Jahr) und einem eigenen Paket pro Store. Das Portal bräuchte dafür keine Änderung, nur einen Einpack-Schritt.

### So führst du Kunden und Vertriebler durch die Installation

1. **Einladung:** Die Einladungs-Mail nennt schon den richtigen Browser (Android: Chrome, iPhone: Safari) und die beiden Installationsschritte.
2. **Erster Login:** Beim allerersten Anmelden öffnet sich automatisch die Seite „So geht’s“, mit Bildern in Schritten: Teil 1 die App aufs Handy legen (Reiter Android/iPhone, vorgewählt nach Gerät), Teil 2 so arbeitest du im Portal. Kunden und Vertriebler bekommen **unterschiedliche** Anleitungen: Der Kunde sieht Heute, Freigaben, Anfragen, Nachrichten und Menü; der Vertriebler zusätzlich Anrufliste, Ergebnis festhalten, Leads, Pipeline, Angebotsanfragen, Zahlen, Provisionen und Leitfaden. Mit „Los geht’s“ ist sie erledigt und kommt nicht von allein wieder. Wiederfinden: Menü → „So geht’s“.
3. **Banner:** Solange die App am Handy noch nicht installiert ist, steht oben ein kleines Banner „Markentrix als App aufs Handy legen“ mit Link zur Anleitung. Es lässt sich wegklicken, am Rechner erscheint es nie.
4. **QR-Code:** Im Kundenblatt und beim Vertriebler gibt es die Karte „Portal aufs Handy“: QR-Code zum Scannen mit der Handy-Kamera, dazu „Text mit Link kopieren“ und „Per WhatsApp senden“.
5. **Falscher Browser:** Öffnet jemand das Portal auf Android in Samsung Internet, Opera oder Vivaldi, weist die Karte „App & Benachrichtigungen“ auf Chrome hin.

## Website-Dienste: Formular, Termine, PayPal, Bewertungen (Stand Oktober 2026)
Unsere Kunden-Websites (von uns gebaut, auf unserem Server, Domains bei INWX) nutzen vier Dienste. Der Kunde (Inhaber) trägt seine Daten unter **Website-Dienste** im Kundenportal ein, wir bauen die Bausteine ein.

- **App-Optik Teil 2 (Dezember 2026, Test `t268`, angepasst `t36`, `t208`):** (1) Das „Menü“ bzw. „Mehr“ am Handy ist in Admin, Vertrieb und Kundenportal ein Kachelraster (3 Spalten) mit Linien-Symbolen aus `symbole.js` (`MENUE_SYMBOL` ordnet jeder Seiten-ID ein Symbol zu, unbekannte Seiten bekommen einen Punkt); die Emoji-Regeln im CSS sind entfernt. Neue Seiten bekommen ihr Symbol durch einen Eintrag in `MENUE_SYMBOL`. (2) Lange Erklärtexte direkt unter einer Kartenüberschrift (ab 110 Zeichen, `kompakt.js`) werden bis 900 px auf zwei Zeilen gekürzt, „mehr“ klappt sie auf; Pipeline-Balken sind schmaler. (3) Emojis in den Hauptknöpfen sind durch Linien-Symbole ersetzt (Anrufen, Foto, Sprechen, Diktieren, Zusammenfassen, Schnell anlegen, Fällig, HOT, Nachricht, An Closer übergeben, Angebot, Ja/Nein, Hilfe). Bewusst unverändert: Wisch-Texte, Temperatur-Zeichen in Lead-Zeilen, Emojis in Hinweistexten und im Desktop-Seitenmenü des Admins. (4) Karten sind am Handy ohne Rahmen und Schatten (weiße Flächen auf Creme), ein farbiger linker Rand bleibt. Bugfix: Auf der Lead-Liste erschien neben dem eigenen Foto-Knopf ein zweiter („Foto aufnehmen“); Felder, die die Seite selbst versteckt, bekommen keinen Zusatzknopf mehr. Am Rechner ändert sich nichts.
  Nachtrag: Admin-Lead-Seite am Handy wie im Vertrieb (großer Anruf-Knopf, „← Liste“ ausgeblendet, Symbole statt Emojis bei Leitfaden und Termine vorschlagen); Rest-Emoji im Kundenmenü (Anfragen, Anrufe) entfernt.
  Nachtrag nach Rückmeldung vom echten Handy (Android): Kunden-/Leads-/Rechnungslisten haben Name über die volle Breite (Nr. und Kennzahl darunter, Abzeichen in eigener Zeile; vorher brach der Name mitten im Wort), Karten ohne Rand-Rest links (Akzent-Karten `.hero`/`.top3karte` behalten den Streifen), Zeilen in Karten und der Betriebs-Status sind flache Listenzeilen statt Kasten in Kasten, „Was braucht heute mich?“ ohne falschen Einzug, doppeltes Häkchen bei „Alles erledigt“ behoben, Zwei-Faktor-Hinweis bricht den Link nicht mehr mitten im Wort.

**App-Optik am Handy (Kundenportal, bis 900 px):** „Mehr“ in der unteren Leiste öffnet ein Kachel-Menü mit Symbolen (3 Spalten). Unterseiten haben in der festen Kopfzeile einen Zurück-Pfeil. „Formulare & Buchung“ klappt am Handy (bis 700 px) jede Karte einzeln auf und hat oben Schnellzugriffe (Gutscheine, Buchungen, Urlaub, Leistungen, Kontaktformular, PayPal). Am Desktop und im Vertriebsportal ändert sich nichts. Test t134.

**Einrichtungs-Assistent (Kundenportal → „Website einrichten“, Karte auf „Heute“):** führt den Inhaber Schritt für Schritt durch Anfragen-Adresse, Logo (Upload durch den Kunden, PNG/JPG bis 400 KB), Signatur (Vorschlag aus den Firmendaten), Testmail und Testanfrage. Zeigt immer nur den nächsten offenen Schritt; „Später“ überspringt. Die Karte verschwindet, wenn die Start-Checkliste fertig ist.

**Leistungen, Anzahlung, Zahlungsstand, Excel (Kundenportal → Website-Dienste):**
- Je Leistung: Dauer (Pflicht), Pause, Preis, Anzahlung (fester Betrag oder Prozent vom Preis) und das Häkchen „bestätige ich selbst“. Hat die Leistung eine Anzahlung, bekommt der Besucher den PayPal-Link sofort in der Mail, auch bei Sofortbuchung. Bei „bestätige ich selbst“ ist die Zeit nur vorgemerkt, bis der Inhaber bestätigt.
- „Anzahlung und Absage“: Kostenlos absagen bis X Stunden vorher (Standard 24), danach ist der volle Betrag zu zahlen. Optional eine Frist für die Anzahlung: Ist bis dahin nichts als erhalten markiert, gibt das Portal den Termin frei und informiert Besucher und Betrieb.
- Beim Termin klickt der Inhaber **„Anzahlung erhalten“** und später **„Alles bezahlt“**. Das Portal sieht PayPal nicht, die Markierung stammt vom Inhaber.
- **Absage und Umbuchen durch den Besucher:** Der Link in der Mail zeigt erst die Regel und sagt erst nach einem Klick ab. Bis zur Frist (Standard 24 Std.) ist es kostenlos und der Besucher kann stattdessen einen neuen Termin wählen. Danach ist der volle Betrag fällig, die Anzahlung bleibt beim Betrieb.
- **Erstattung:** Bei rechtzeitiger Absage oder wenn der Betrieb absagt, erscheint „Anzahlung zurückzahlen“. Nach der Rückzahlung per PayPal klickt der Inhaber **„Erstattet“**.
- **Quittung:** Beim Termin mit erhaltener Anzahlung: **„Quittung (PDF)“** oder **„Quittung per Mail“**. Es ist eine Zahlungsbestätigung, keine Rechnung mit Umsatzsteuer; die steuerliche Behandlung klärt die Steuerberatung.
- **Zusatzfragen je Leistung:** Feld „Zusatzfragen“, z. B. `Haarlänge*, Haarzustand` (Stern = Pflicht). Die Website zeigt sie im Formular.
- **Mehrere Leistungen in einem Termin:** Dauer, Preis und Anzahlung werden addiert; die Person muss alle Leistungen anbieten.
- Datenschutz-Texte für Zahlung/Anzahlung/Gutschein: `docs/DATENSCHUTZ-BAUSTEIN-ZAHLUNG.md` (vom Anwalt prüfen lassen).
- **Übersicht als Excel:** Woche, Monat oder eigener Zeitraum. Blätter: Termine (mit Preis, Anzahlung, Zahlungsstand, Rest), Zusammenfassung, Gutscheine.
- Leistungen, Preise und Dauer stehen automatisch in der Wissensdatenbank (Eintrag „Leistungen und Preise (automatisch)“) und im Baustein `data-mk="preise"` der Website. Im Kundenblatt (Admin) stellst du je Kunde ein, ob seine Änderungen **sofort live** gehen (Standard) oder **deine Freigabe** brauchen (Karte „Leistungen und Preise: Freigabe“).

**Gutscheine (Kunden-Websites):** Fragt ein Besucher über das Formular einen Gutschein an (`typ=gutschein`), erscheint er im Kundenportal unter Website-Dienste → **Gutschein-Anfragen**. Der Inhaber klickt **„Zahlungslink senden“** (braucht den PayPal.Me-Link bei PayPal; Betrag aus der Anfrage oder von Hand) und, sobald das Geld da ist, trägt er einen Code ein und klickt **„Gutschein senden“**. Beide Mails gehen im Namen des Betriebs raus. Das Portal sieht PayPal-Zahlungen nicht, deshalb prüft der Inhaber den Zahlungseingang selbst. Gilt für jede Kunden-Website ohne Änderung an der Seite.

**Einbau in die Website** (Admin → Kunde → Karte „Website-Dienste“ zeigt den fertigen Code zum Kopieren):
`<script src="https://portal.markentrix.de/static/js/site.js" data-site="mk_…" defer></script>` einmal vor `</body>`, dann je Dienst `<div data-mk="kontakt|termin|bewertungen"></div>` und `<div data-mk="paypal" data-betrag="49,90" data-titel="Gutschein"></div>`. Die Seite enthält nie ein Passwort.

- **Kontaktformular:** Anfragen landen im Kundenportal unter „Anfragen“ und per E-Mail beim Kunden (Antwort-an = Besucher). Standard: Versand über unseren Mailserver mit dem Firmennamen als Absendername. Optional eigenes Postfach des Kunden (Gmail, GMX, Telekom, IONOS …): Server und Port werden aus der Adresse vorbelegt, die Verbindung wird vor dem Speichern geprüft, bei späteren Fehlern springen wir automatisch auf unseren Versand zurück (im Status sichtbar).
- **Terminbuchung:** Der Kunde fügt die geheime iCal-Adresse seines Kalenders ein (Google, Outlook, iCloud, IONOS …). Belegte Zeiten (auch wiederkehrende, ganztägige, andere Zeitzonen) werden nicht angeboten. Buchungen erscheinen in „Heute“/„Termine“ des Kunden, beide Seiten bekommen eine E-Mail mit Kalender-Einladung, Besucher können per Link absagen.
- **PayPal:** Nur die öffentliche Client-ID (oder ein PayPal.Me-Link). Das Geld geht direkt an den Kunden, wir verarbeiten keine Zahlungen.
- **Google-Bewertungen:** Place-ID des Kunden; wir holen mit **einem** Places-API-Schlüssel von uns (Admin → Einstellungen → „Google-Bewertungen“) alle 12 Stunden Sterne und die neuesten Bewertungen. Ohne Schlüssel tragen Kunden Sterne und Anzahl von Hand ein.

- **Google Analytics:** Der Kunde trägt die Mess-ID (G-…) ein. Das Skript zeigt automatisch eine Abfrage „Statistik erlauben?“ und lädt Google erst nach Zustimmung (Wahl wird im Browser gemerkt, Widerruf über `<span data-mk="cookies"></span>`, z. B. im Footer). Hat die Website schon ein eigenes Cookie-Banner, die Mess-ID dort statt hier einbinden und den Dienst ausgeschaltet lassen.

**Sicherheit:** Zugangsdaten (SMTP-Passwort, Kalender-Adresse) werden mit dem Server-Schlüssel (`PORTAL_SECRET`) verschlüsselt, sind nie wieder lesbar (auch nicht für Admins) und nur vom Inhaber ersetzbar. Die öffentlichen Aufrufe (`/site/<ID>/…`) funktionieren nur von den Domains des Kunden (Domainverwaltung bzw. Websites), sind je IP und je Website begrenzt und haben ein Lockfeld gegen Bots. SMTP-Server und Kalender-Adressen werden nur geholt, wenn sie ins öffentliche Internet zeigen (kein Zugriff auf interne Dienste), Kalender nur über https. Gebuchte Termine werden 180 Tage nach dem Termin gelöscht, das Ereignisprotokoll nach 90 Tagen.

**Vor dem ersten Kunden:** Domain des Kunden in der Domainverwaltung eintragen (sonst lehnt der Server die Website ab); Datenschutzerklärung der Website um Kontaktformular, Terminbuchung und ggf. Google-Bewertungen/PayPal ergänzen; AVV-Beschreibung der Leistungen und Anlage 3 (Unterauftragsverarbeiter: Google Places) vom Anwalt prüfen lassen (docs/ANWALT-CHECKLISTE.md).

**Papierkorb:** Gelöschte Seiten liegen 14 Tage im Papierkorb (Websites & Demos, ganz unten). Dort gibt es „Wiederherstellen“, „Endgültig löschen“ (je Eintrag, mit Rückfrage) und „Papierkorb leeren“. Endgültig gelöscht ist nicht rückholbar, nur noch aus einer Sicherung.

**Demo-Adresse bei bestehendem Caddy:** `install.sh` legt `demo.<domain>` im vorhandenen Caddy selbst an (Datei im Caddy-Ordner), sofern dort noch kein Block dafür steht. Ohne diesen Eintrag zeigt der Browser bei Demos „ERR_SSL_PROTOCOL_ERROR“. Nachträglich: `mkctl caddy-neu`.

**Agentur-Standard (Fristen, Bericht, Startpaket):**
- **Änderungswünsche haben eine Frist:** „Änderung“ 3 Werktage, „Problem“ 2 Werktage ab Eingang. Der Kunde sieht unter Nachrichten „bis <Datum>“ und nach Erledigung „erledigt am <Datum>“. Ist die Frist überschritten, erscheint es in der Frühwarnung des Kunden (Admin → Start).
- **Monatsbericht** enthält jetzt „Was wir für Sie erledigt haben“ (erledigte Änderungen, Aufträge, Probleme und Website-Updates des Monats).
- **Livecheck** prüft zusätzlich Bild-Beschreibungen, Hauptüberschrift, Favicon und einen Telefon-/Mail-Link (nur Hinweise, die Ampel bleibt dadurch grün).
- **Vertrag:** Der Onboarding-Punkt „Angebot/Vertrag unterschrieben“ hakt sich selbst ab, sobald ein Angebot als angenommen markiert ist. Hat der Kunde einen im Portal bereitgestellten AVV nach 3 Tagen nicht bestätigt, bekommt er eine höfliche Erinnerung (höchstens zwei, alle 3 Tage).
- **Startpaket (Kunde öffnen → Onboarding-Checkliste → „Startpaket auslösen“):** legt Checkliste und die ersten Team-Aufgaben mit Fristen an (AVV, Material, Briefing, Domain falls Website-Modul, Abnahme-Termin) und schickt einmalig die Willkommensmail mit den Wünschen an den Kunden. Mehrfach klickbar, nichts wird doppelt angelegt.

**Statusseite der Plattform (nur für Angemeldete):** `https://portal.<domain>/status` ist nur sichtbar, wer im Portal angemeldet ist (Kunden, Vertriebler, Team); wer nicht angemeldet ist, landet bei der Anmeldung. In der Fußzeile jedes Portals steht der Link „Systemstatus“. Die Seite zeigt automatisch Portal, Datenbank, Kunden-Websites (nur „x von y erreichbar“, keine Namen), E-Mail-Versand, Datensicherung (gelb, wenn älter als 2 Tage) und die Erreichbarkeit der letzten 30 Tage. Störungen und Wartungen trägst du im Admin unter **Websites & Demos → Statusseite** ein und beendest sie dort wieder; sie erscheinen oben und danach 30 Tage im Verlauf. Eine geplante Wartung bleibt grün, bis sie beginnt. Die Seite lädt alle 2 Minuten neu. Die Statusseite je Kunde (geheimer Link) bleibt davon unberührt.

**Kunde informieren, wenn die Website online ist:** Beim Hochladen einer Live-Website (und bei „Live schalten“ einer Demo) ist der Haken „Kunden per Mail und Glocke informieren“ standardmäßig an. Optional trägst du ein, was geändert wurde; das steht dann in der Mail. Der Kunde bekommt die Nachricht erst, wenn die Seite wirklich erreichbar ist (der Server-Dienst hat veröffentlicht und die Prüfung meldet „erreichbar“): bei einer neuen Website also erst nach der DNS-Umstellung („Ihre neue Website ist online“), bei einem Update meist innerhalb von 1–2 Minuten („Ihre Website ist aktualisiert“). Dazu kommt eine Meldung in der Glocke und per Push im Kundenportal. Nichts wird doppelt gesendet; schlägt das Veröffentlichen fehl, geht keine Mail raus. Demos lösen nie eine Mail aus. Hat der Kunde Benachrichtigungen abgeschaltet, bleibt es still.

## Website als ZIP hochladen (Admin → Websites & Demos → „Website hochladen“)
So veröffentlichst du eine fertige Kunden-Website, ohne SSH oder WinSCP:
1. Website als ZIP packen. Entweder die fertige Website (`index.html` oben) oder ein ganzes Projekt: Das Portal findet den Website-Ordner selbst (bevorzugt `website-fertig`, `dist`, `public`, sonst den höchsten Ordner mit `index.html`) und übernimmt nur diesen. Server-Code, Build-Skripte, Docker-Dateien und Doku bleiben draußen. Nach dem Hochladen steht, aus welchem Ordner die Dateien kamen.
2. Im Admin **Websites & Demos** → **Website hochladen**: Art (Live oder Demo), Domain ohne www (z. B. `elbdetail.de`), **Kunde mit Kundennummer** (MK-1001 · Firma; die Domain des Kunden wird vorgeschlagen), ZIP wählen, **Hochladen und veröffentlichen**.
   **Mehrere ZIPs (Zip 1 + Zip 2):** Beim Auswählen mehrere ZIP-Dateien gleichzeitig markieren (bis 10). Sie werden in der gewählten Reihenfolge zu einer Website zusammengeführt, gleichnamige Dateien aus einer späteren ZIP ersetzen frühere; mindestens eine ZIP braucht die `index.html`. Bei einem Fehler nennt die Meldung die betroffene ZIP, dann wird nichts veröffentlicht.

3. Das Portal prüft die ZIP (keine Skripte wie .php/.exe, keine Symlinks, keine unsicheren Pfade, keine versteckten Dateien, Größenlimits: 120 MB ZIP, 400 MB entpackt) und legt einen Auftrag ab. Der Server-Dienst (läuft jede Minute) richtet bei einer neuen Domain den Webserver-Eintrag für `domain` und `www.domain` ein (HTTPS-Zertifikat automatisch, sobald die Domain per A-Eintrag auf den Server zeigt) und schaltet die Seite live. Das Ergebnis erscheint unter dem Formular, mit Link zur Seite.
4. Haken „Website-Dienste automatisch einbauen“: fügt das Skript für Formular, Termine, Bewertungen und Statistik (Cookie-Abfrage) vor `</body>` jeder HTML-Seite ein, mit der Kennung dieses Kunden. Die Bausteine selbst (`data-mk=…`) setzt du dort, wo sie erscheinen sollen (Code im Kundenblatt → Website-Dienste).

**Aktualisieren:** Dieselbe Domain nochmal hochladen. Die vorige Version wird gesichert (die letzten 3, höchstens 30 Tage), die Wochenangebote des Kunden (`angebote/`) und die Kennung bleiben erhalten. **Vorige Version zurückholen** (Name oben eintragen) stellt sie in einer Minute wieder her, ein weiterer Klick wechselt zurück.

**Zuordnung:** Die Website wird dem Kunden zugeordnet (Kundenblatt → Websites, Domain beim Kunden vermerkt, Website-Dienste erlauben genau diese Domain) und trägt Kundennummer und Firma in ihrer Kennung (`site.json`). Domain bei IONOS/INWX: nur der A-Eintrag (und www) muss auf den Server zeigen, siehe oben.

Der alte Weg `mkctl site-add … --from Ordner` funktioniert weiter. Eine Windows-.bat mit SSH ist nicht mehr nötig.


## Website-API: Termine, Anfragen und Statistik für jede Kunden-Website (Friseur, Werkstatt, Praxis …)

Jede fertige Website ruft unter ihrer eigenen Domain `/api/anfrage`, `/api/slots`, `/api/verfuegbarkeit` und `/api/e` auf. Die Domain wird beim Hochladen eingerichtet, Caddy leitet genau diese Pfade ans Portal, das Portal erkennt den Kunden an der Domain. Es gibt pro Kunde kein eigenes Backend und keinen eigenen Admin: Alles pflegt der Inhaber im Kundenportal unter **Website-Dienste**. Vertrag und Grenzen: `docs/WEBSITE-API.md`. Prompt für Claude Code, damit jede neue Seite passt: `docs/WEBSITE-PROMPT.md`.

**Einrichtung für einen Kunden mit Terminbuchung (z. B. Friseursalon):**
1. Website nach dem Prompt bauen lassen, ZIP im Admin hochladen (Websites & Demos → Website hochladen, Kunde und Domain wählen). Ganze Projektordner sind ok, der Ordner `website-fertig` wird automatisch gefunden.
2. Im Kundenportal (oder für den Kunden) **Website-Dienste**: Kontaktformular einschalten (Empfänger), Terminbuchung einschalten. Dort einstellen: Öffnungstage, Beginn/Ende und Dauer **oder** feste Uhrzeiten, Höchstzahl pro Tag, Vorlauf, Ort, optional den iCal-Kalender.
3. „Ich bestätige jede Buchung selbst“ ein: Neue Wünsche sind vorgemerkt und warten unter „Buchungen über die Website“ auf **Bestätigen** (mit optionaler Anzahlung und PayPal.Me-Link) oder **Ablehnen**. Aus: Buchungen gelten sofort, der Kunde bekommt die Einladung automatisch.
4. Urlaub und Feiertage unter **Urlaub und Sperrtage** eintragen. Unbestätigte Reservierungen geben die Zeit nach der Haltefrist (Standard 72 Stunden) wieder frei.
5. **Leistungen und Mitarbeiter** (Friseur, Kosmetik, Praxis): Unter „Leistungen und Mitarbeiter“ jede Leistung mit Dauer und Pause eintragen (Herrenschnitt 30 Min., Färben 120 Min. + 15 Min. Pause) und jede Person mit Arbeitstagen, Zeiten, eigenem Kalender und den Leistungen, die sie anbietet. Die Website fragt die Listen unter `/api/leistungen` und `/api/mitarbeiter` ab und bietet nur Zeiten an, in denen die gewünschte Person (oder irgendjemand bei „egal“) die ganze Dauer Zeit hat. Urlaub einer einzelnen Person unter „Urlaub und Sperrtage“ mit „Gilt für“.
6. Besucherzahlen (ohne Cookies) stehen unter „Besucher der letzten 30 Tage“.

**Wichtig:** Die Uhrzeiten, die die Website anbietet, müssen zu den „Festen Uhrzeiten“ im Portal passen. Bestehende Websites bekommen die Weiterleitung automatisch (der Server-Dienst ergänzt unveränderte Standard-Einträge innerhalb einer Minute).

## Betrieb der Kunden-Websites: Erinnerungen, Wachdienst, Vorschau-Freigabe, Sicherung (Stand Oktober 2026)
**Terminerinnerungen an die Besucher.** Das Portal schickt jedem Besucher mit gültiger Buchung eine E-Mail 24 und 2 Stunden vorher (mit Ort, Leistung, Mitarbeiter und Absage-Link). Der Kunde ändert die Zeiten oder schaltet sie ab unter Website-Dienste → Terminbuchung (0 = aus). Wer erst kurz vor dem Erinnerungszeitpunkt gebucht hat, bekommt keine zweite Mail direkt nach der Bestätigung.

**Nichterschienen-Zähler.** Unter Buchungen steht „Vergangene Termine – hat es geklappt?“ mit zwei Knöpfen. Das Ergebnis erscheint in der Statistik und im Monatsbericht; bei Besuchern, die schon einmal nicht kamen, steht „1× nicht erschienen“. Der Termin im Portal bekommt den Status „erledigt“ bzw. „nicht erschienen“.

**Wachdienst.** Alle fünf Minuten prüft der Server jede Live-Website: Startseite, Website-API (`/api/health`, beweist die Weiterleitung von Caddy zum Portal) und Zertifikat. Nach zwei Fehlschlägen in Folge kommt eine Mail (und Push) an die Alarm-Adresse unter Einstellungen → Benachrichtigungen; bei Erholung eine Entwarnung. Zertifikate mit weniger als 14 Tagen Rest werden alle 3 Tage gemeldet. Eine frisch veröffentlichte Seite, deren Domain noch nicht auf den Server zeigt, löst keinen Alarm aus. Den Stand sieht man in Admin → Websites & Demos (Spalte Status) und der Kunde in den Website-Diensten; die Erreichbarkeit der letzten 30 Tage steht außerdem im Monatsbericht.

**Vorschau vom Kunden freigeben lassen.** Admin → Websites & Demos → „Vorschau vom Kunden freigeben lassen“: Demo und Kunde wählen. Der Kunde bekommt eine Mail mit Link (ohne Anmeldung, 14 Tage gültig), sieht die Demo-Adresse und klickt auf „Freigeben“ oder „Änderung wünschen“. Name, Zeit und IP werden festgehalten; der Stand steht in der Websites-Liste und unter Freigaben.

**Website aus der Tagessicherung zurückholen.** Admin → Websites & Demos → „Aus Tagessicherung wiederherstellen“: Seite und Datum wählen. Der Server holt nur diese Seite aus der Nachtsicherung (`sites.tar.gz`), die jetzige Version bleibt als Vorversion erhalten (wieder holbar über „Vorige Version zurückholen“), die aktuellen Wochenangebote bleiben. Termine, Anfragen und Einstellungen in der Datenbank werden nicht verändert; dafür gilt weiterhin die Datenbanksicherung (Anleitung im Abschnitt Sicherung; prüfbar mit `mkctl restore-test`).


## Mail-Zustellbarkeit, Kunden-Frühwarnung, Datenexport, Kündigung, Daten aus der Sicherung (Stand Oktober 2026)
**Mail-Zustellbarkeit (Admin → Einstellungen → „Mail-Zustellbarkeit“).** Jeder Versand wird mit Ergebnis protokolliert (nur die Empfänger-Domain, nie die Adresse; 90 Tage). Täglich gegen 5 Uhr prüft der Server SPF, DKIM und DMARC der Absender-Domain und der eigenen Kunden-Postfächer; bei Problemen mit deiner Absender-Domain kommt eine Push-Nachricht. DKIM wird über die üblichen Selektoren gesucht; hat dein Anbieter einen eigenen, kann „fehlt“ ein Fehlalarm sein. Rückläufer, die der Zielserver erst später meldet, sieht das Portal nicht. Der Kunde sieht dasselbe für sein eigenes Postfach unter Website-Dienste („Kommen die Mails an?“).

**Kunden-Frühwarnung** (Übersicht) kennt jetzt zusätzlich: Website seit über einer Stunde nicht erreichbar, drei oder mehr nicht zugestellte Mails pro Woche, Freigabe wartet seit über 7 Tagen, Kündigungswunsch eingegangen (sofort Stufe „hoch“).

**Meine Daten und Kündigung (Kundenportal → Einstellungen, nur Inhaber).** „Meine Daten herunterladen“ liefert eine ZIP mit Anfragen, Terminen, Rechnungen und Berichten als PDF, Dokumenten und den Dateien der Website (ohne interne Team-Notizen; höchstens dreimal pro Stunde). Die Kündigung im Portal ist verbindlich (Textform): Das Vertragsende wird aus der Kündigungsfrist (Admin → Einstellungen → „Kündigung durch Kunden“, Standard 30 Tage) und der Mindestlaufzeit der Buchungen berechnet, jeweils zum Monatsende; ein späterer Wunschtermin gilt. Der Kunde sieht das Ende schon vor dem Absenden und bekommt sofort eine Bestätigung per Mail, du eine Mitteilung. Versehentliche Kündigungen kann er 24 Stunden lang zurücknehmen. Zum Vertragsende setzt der Server den Kunden automatisch auf „gekündigt“ und beendet die Buchungen; danach übergibst du Domains und löschst wie gewohnt (Kunde → Vertragsende). Offene Kündigungen erscheinen in der Frühwarnung.

**Daten eines einzelnen Kunden aus der Datenbanksicherung zurückholen (Admin → Kunde → „Daten aus der Sicherung zurückholen“).** Sicherung wählen, „Sicherung prüfen“: der Server lädt die Sicherung in eine Wegwerf-Datenbank und liest nur die Zeilen dieses Kunden aus (Minuten). Du siehst je Bereich, wie viele Zeilen damals da waren und heute fehlen, und holst gezielt zurück. Es werden nur fehlende Zeilen eingefügt, nichts überschrieben oder gelöscht; Zugangsdaten, Protokolle und Dateien/Dokumente (bytea) sind ausgenommen. Der Auszug enthält personenbezogene Daten und wird nach dem Zurückspielen oder spätestens nach einem Tag gelöscht.


## Livegang-Hilfen, Bewertungsanfragen, Wartungsverträge, Ladezeit-Prüfung (Stand Oktober 2026)
**DNS-Assistent (Admin → Websites & Demos → Spalte „DNS“ → „DNS prüfen“).** Zeigt, wohin die Domain (und www) heute zeigt, erkennt typische Anbieter (Squarespace, Wix, Shopify, IONOS, …), meldet fremde IPv6-Einträge (AAAA), die Besucher und Zertifikat ins Leere führen, und liefert eine fertige Mail für den Kunden zum Kopieren. Die Server-Adresse ermittelt der Server stündlich selbst; mit eigener Adresse (z. B. hinter einem Load-Balancer) in der `.env` `SERVER_IPV4=…` setzen. Alle 10 Minuten werden Live-Domains, die noch nicht stimmen, neu geprüft; sobald eine Domain auf den Server zeigt, bekommst du einmal eine Push-Nachricht „Domain ist live“.

**Neue Seite wartet auf DNS.** Eine frisch veröffentlichte Seite, deren Domain noch nicht auf den Server zeigt, steht als „wartet auf DNS“ (gelb) und löst keinen Ausfall-Alarm aus. „Jetzt prüfen“ in der Zeile testet sofort DNS, Startseite, Website-API und Zertifikat. Sobald die Seite erreichbar ist, kommt eine Push-Meldung „Website ist live“.

**DNS-Anleitung an den Kunden mailen.** Im DNS-Fenster schickt „An Kunden mailen“ die fertige Anleitung an den Kunden. Stimmt die Domain nach 3 Tagen noch nicht, erinnert der Server automatisch (höchstens zweimal, nur an Werktagen).

**Sicherheit (Einstellungen).** Übersicht, welche Admin- und Vertriebs-Zugänge die Zwei-Faktor-Anmeldung haben. Für Vertriebs-Zugänge lässt sie sich zur Pflicht machen (dann sehen sie bis zur Einrichtung nur die Einrichtungsseite); bei Admins ist sie immer Pflicht.

**Onboarding-Checkliste.** Neu: Schritte „DNS zeigt auf den Server“ und „Google-Unternehmensprofil geprüft“; „DNS“ und „Erste Rechnung gestellt“ werden automatisch erkannt. Auf dem Start-Bildschirm zeigt die Liste je Kunde den nächsten Schritt und markiert Kunden, bei denen seit 7 Tagen nichts abgehakt wurde, als „hängt“.

**Vorhandener Caddy (z. B. Container „server-caddy-1“).** `install.sh` erkennt den Container und den Ordner, aus dem er Domain-Dateien liest (`/etc/caddy/sites`, auf dem Server z. B. `/srv/caddy-sites`), und merkt sich beides. Neue Kunden-Websites schreibt der Server-Dienst dann dorthin und lädt den Caddy neu. Sobald die DNS einer Domain stimmt, wird der Caddy noch einmal neu geladen, damit er das Zertifikat sofort holt. Klappt der Reload nicht, steht das in der Upload-Meldung; Abhilfe auf dem Server: `mkctl caddy-neu`. Der Selbsttest (`mkctl selbsttest`, läuft auch am Ende jedes Updates) prüft, ob die Webserver-Konfiguration gültig ist und ob jede Kunden-Domain lokal mit Zertifikat ausgeliefert wird. Zeigt eine Domain noch nicht auf den Server, ist das nur eine Warnung; zeigt sie auf den Server und es klappt trotzdem nicht, ist es ein Fehler mit Alarm-Mail.

**Livegang-Check.** Beim Hochladen einer Seite und per Knopf „Check“ in der Liste: Impressum und Datenschutz verlinkt, Titel, Beschreibung, Viewport, tote Verweise und Bilder, Bilder über 1,5 MB, http-Verweise, localhost, Platzhaltertext, Formular ohne Ziel, Google Fonts/Analytics/Facebook/Maps/YouTube (Hinweis für die Datenschutzerklärung). Ampel grün/gelb/rot; der Upload wird nie blockiert, du siehst nur die Liste.

**Bewertungsanfrage nach dem Termin (Kunde → Website-Dienste → Google-Bewertungen).** Opt-in je Kunde. Markiert der Kunde einen Termin als „erschienen“, bekommt der Besucher nach der gewählten Zeit (1 bis 72 Stunden) eine Mail mit dem Bewertungs-Link und einem Abmeldelink. Abgemeldete Adressen erhalten für diesen Kunden nie wieder eine Anfrage. Voraussetzung: Place-ID oder Link „Rezension schreiben“ hinterlegt.

**Wartungsverträge (Admin → Kunde → „Wartungsvertrag & wiederkehrende Rechnungen“).** Plan mit Turnus (monatlich, vierteljährlich, halbjährlich, jährlich), Positionen aus den aktiven Buchungen (Monatspreis mal Turnus, abzüglich Rabatt) oder fest, Startdatum und optionalem Ende. Der Server erzeugt gegen 6 Uhr am Stichtag die Rechnung für den folgenden Zeitraum, stellt sie aus (Rechnungsnummer, Fälligkeit nach deinem Zahlungsziel) und sendet sie auf Wunsch automatisch an den Kunden; sonst bekommst du eine Push-Nachricht und versendest unter Belege. Pro Zeitraum entsteht nur eine Rechnung. Referenzkunden, nicht aktive Kunden und Kunden nach Vertragsende werden nicht abgerechnet; Voraussetzung sind vollständige Firmendaten inkl. Steuernummer oder USt-IdNr. Ein Rückstand wird mit bis zu drei Rechnungen pro Lauf nachgeholt. „Jetzt erzeugen“ löst die nächste Rechnung sofort aus.

**Ladezeit und tote Links.** Täglich ruft der Wachdienst die Startseite und bis zu 25 interne Seiten jeder Live-Website ab. Ergebnis (typische Ladezeit, tote Verweise, langsame Seiten über 3 Sekunden) steht in der Websites-Liste, in der Kunden-Statistik und im Monatsbericht. Neue tote Verweise melden dir Mail und Push.


## Statusseite, Zahlungsverzug, Preiserhöhung, Empfang-Zugang, Selbsttest (Stand Oktober 2026)
**Selbsttest (`mkctl selbsttest`).** Läuft automatisch am Ende von `install.sh` und kann jederzeit von Hand gestartet werden. Er prüft: Container, Portal und Anmeldung, Datenbank, Anmeldung am Mail-Server (es wird keine Mail gesendet), Website-API, Hintergrundaufgaben, den Server-Dienst für Aufträge (Cron), Alter der Sicherung, Erreichbarkeit von außen und Speicherplatz. Bei Fehlern geht eine Alarm-Mail an dich; der Exitcode ist dann 1.

**Statusseite (Kunde → Einstellungen → „Statusseite für deine Website“).** Der Inhaber schaltet sie ein und bekommt einen geheimen Link (`/status/…`). Die Seite zeigt je Domain: erreichbar oder gestört, Erreichbarkeit der letzten 30 Tage, Zertifikat, typische Ladezeit, defekte Verweise, letzte Veröffentlichung, außerdem die letzte tägliche Sicherung und die letzten Änderungen. Keine Rechnungen, keine Anfragen, keine Namen. Ein neuer Link macht den alten ungültig; bei gekündigten Kunden ist die Seite aus.

**Zahlungsverzug (Admin → Einstellungen → Zahlung & Mahnwesen → „Bei langem Zahlungsverzug“).** Du legst fest, nach wie vielen Tagen nach der 2. Mahnung der Wartungsplan des Kunden pausiert wird (0 = nie). Optional pausiert das Portal zusätzlich Formular und Terminbuchung der Kunden-Website; die Seite selbst bleibt online, Besucher sehen dort eine höfliche Fehlermeldung. Sobald nichts Überfälliges mehr offen ist, wird automatisch alles wieder freigegeben. Von Hand pausierte Pläne bleiben pausiert. Du bekommst jedes Mal eine Meldung. Vertraglich vorher prüfen lassen.

**Preiserhöhung (Admin → Preise & Konditionen → „Preiserhöhung ankündigen“).** Prozentsatz, Stichtag (mindestens 30 Tage Frist) und optionaler Text; die Vorschau zeigt für jeden Kunden alt und neu. Nach „Jetzt ankündigen“ bekommt jeder Kunde eine Mail mit seinem persönlichen Link: Er kann zur Kenntnis nehmen oder einen Einwand schicken (du bekommst eine Meldung). Am Stichtag werden die monatlichen Preise der Buchungen und feste Positionen in Wartungsplänen automatisch angepasst; Kunden mit Einwand bleiben unverändert und stehen in der Detailansicht. Referenzkunden und Kunden mit laufender Kündigung sind ausgenommen.

**Rolle „Empfang“ und befristete Zugänge (Kunde → Team).** Empfang sieht nur Heute, Anfragen, Termine, Nachrichten, Kontakte und das eigene Konto, keine Rechnungen, Verträge, Kündigung, Datenexport oder Einstellungen der Website. Bei jedem Zugang kann der Inhaber ein Enddatum setzen („Zugang bis“): danach ist der Login gesperrt und laufende Sitzungen enden. Praktisch für Urlaubsvertretungen und Aushilfen.

## Verträge aus dem Portal senden

- **Referenzvertrag (Kunde):** Admin → Kunden → Kunde öffnen → Karte „Referenzvertrag“. Daten des Kunden sind vorausgefüllt, Projekt/Zeitraum ergänzen, dann „Erstellen und per Mail senden“ (oder „Nur erstellen“). Die Anlage 1 (was veröffentlicht werden darf) kreuzt der Kunde selbst an – es ist nichts vorangekreuzt. Der Kunde unterschreibt und schickt ihn zurück.
- **Handelsvertretervertrag (Vertriebler):** Admin → Vertrieb → Vertriebler öffnen → Karte „Handelsvertretervertrag“. Name und E-Mail sind vorausgefüllt; Rechtsform, Anschrift, Steuernummer, Haupt-/Nebenberuf und abweichende Provisionssätze optional eintragen. Anlage 3 füllt der Partner selbst aus.
- **Unterschriebene Fassung ablegen:** in der jeweiligen Karte „Unterschrieben ablegen“ (PDF/PNG/JPG, max. 6 MB, mit Datum). Beim Handelsvertretervertrag wird dadurch das Vereinbarungsdatum des Vertrieblers gesetzt.
- **Telefonleitfaden:** Vertriebler finden ihn im Vertriebsportal unter „Leitfaden“ (PDF öffnen/herunterladen). Nur für eingeloggte Vertriebler.

### Verträge online bestätigen, Erinnerungen, Übersicht

- **Online bestätigen:** Wurde ein Referenz- oder Handelsvertretervertrag per Mail gesendet, kann ihn der Empfänger auch direkt im Portal bestätigen (Kunde: Menü „Referenzvertrag“, Vertriebler: „Mein Vertrag“). Er trifft seine Auswahl bzw. trägt seine Angaben ein und bestätigt mit Name und Ort. Das Portal füllt das PDF aus, hängt eine Protokollseite an (Name, Konto, Zeitpunkt, IP, Prüfsumme), legt es ab und schickt dem Empfänger eine Kopie. Du bekommst eine Mail. Beim Handelsvertretervertrag wird das Vereinbarungsdatum gesetzt. Das ist eine einfache elektronische Signatur wie beim AVV; Markentrix‑Seite ist vorausgefüllt und gilt mit dem Versand als erklärt.
- **Erinnerungen:** Werktags prüft das Portal. Ist ein Vertrag nach 7 und nach 14 Tagen noch offen, bekommt der Empfänger eine freundliche Erinnerung (danach keine mehr), du eine Sammelmail.
- **Admin → Verträge:** Übersicht „Was fehlt noch?“ mit AVV, Referenzvertrag, Handelsvertretervertrag und Einarbeitung. Darunter die Referenzliste: Was hat welcher Kunde freigegeben (Elemente, Kanäle, Einschränkungen)? Nur das darf genutzt werden.
- **Widerruf:** Der Kunde kann die Freigabe im Portal widerrufen (du bekommst eine Mail, Inhalte innerhalb von 7 Tagen entfernen). Kam der Widerruf per Mail oder Telefon, vermerkst du ihn in der Referenzliste.
- **Einarbeitung:** Im Vertriebsportal steht auf „So geht’s“ und oben bei „Heute anrufen“ eine Checkliste (Vertrag, Leitfaden, Zwei-Faktor, IBAN, erster Anruf). Du siehst sie beim Vertriebler und in Admin → Verträge.
- **Leitfaden:** Unter „Leitfaden“ gibt es jetzt eine Suche im Text des Telefonleitfadens und den Knopf „Ich habe den Leitfaden gelesen“.

### Referenzseite, Zufriedenheit, Rangliste, Erinnerungen, Tipp im Monatsbericht

- **Gegenzeichnung:** Die Protokollseite eines online bestätigten Vertrags nennt jetzt auch, wann Markentrix den Vertrag versendet und damit seine Erklärung abgegeben hat.
- **Referenzseite (Admin → Verträge):** Die öffentliche Seite `/referenzen` zeigt nur, was Kunden für „Website von Markentrix“ freigegeben und mit Wortlaut angegeben haben (Kurzbeschreibung, Kennzahlen, Zitat, Link). Sie ist erst sichtbar, wenn du „Seite veröffentlichen“ einschaltest. Widerrufene Freigaben verschwinden sofort. Logos und Abbildungen fügst du bei Bedarf von Hand ein.
- **Zufriedenheit (Admin → Zufriedenheit):** Kunden werden 30 Tage nach dem Start und danach alle 90 Tage auf ihrer Startseite im Portal gefragt (0 bis 10). Eine Mail dazu gibt es nur, wenn der Kunde unter Einstellungen → „Meine Einwilligungen“ zugestimmt hat (Umfragen per Mail gelten als Werbung). Bei 0–6 bekommst du sofort eine Mail, bei 9–10 sieht der Kunde deinen Bewertungslink. Du siehst NPS, Verlauf und Kommentare.
- **Einwilligungen:** Der Kunde kann seine Zustimmung jederzeit im Portal widerrufen. Zustimmung und Widerruf werden mit Zeit und IP protokolliert.
- **Rangliste (Admin → Vertriebs-Auswertung):** Einschalten zeigt den Vertrieblern ihre Monatsplatzierung (Anrufe, Termine, Abschlüsse). Auf Wunsch mit Vornamen, sonst „Vertriebler 2“.
- **Nachfass-Erinnerung:** Werktags morgens bekommt jeder aktive Vertriebler eine Mail und eine Mitteilung mit den Leads, deren Wiedervorlage fällig ist oder bei denen seit einer Woche nichts passiert ist. Abschaltbar unter Konto.
- **Monatsbericht:** Enthält jetzt „Unser Tipp für den nächsten Monat“ (ein konkreter Vorschlag aus den Zahlen), im PDF und in der Mail.

## Vertrieb, Onboarding und Kundenportal: Neuerungen (Stand Oktober 2026)

**Vertrieb**
- *Sperrliste* (Admin → Vertrieb → Steuerung): Wer „kein Interesse“ sagt, widerspricht oder sich abmeldet, landet automatisch auf der Sperrliste (Mail, Telefon, Website-Domain). Beim Anlegen und Importieren wird abgewiesen, eingehende Anfragen werden trotzdem angenommen. Einträge lassen sich von Hand ergänzen oder entfernen. Die rechtliche Bewertung (Art. 14 DSGVO, UWG) klärt bitte der Anwalt.
- *Eingänge*: Neue Anfragen setzen den Lead auf „antwort“ mit Wiedervorlage heute. Automatische Verteilung an aktive Vertriebler ist **standardmäßig aus** (wegen der Provisionsansprüche), einschaltbar in der Steuerung. Dort stehen auch die Reaktionszeit für heiße Anfragen und die Sichtbarkeit der Paketpreise für Vertriebler (standardmäßig aus).
- *Ansprache-Grundlage* je Lead (Anfrage, Einwilligung, Firmenkontakt, Empfehlung, Bestandskontakt) und *Verlustgrund* bei „kein Interesse“ / „verloren“; die Auswertung zeigt die Gründe.
- *Angebot → Kunde*: Nimmt ein Interessent das Angebot an (Link oder Telefon), entsteht eine Aufgabe „Kunde anlegen“. Der Assistent „Zum Kunden machen“ legt Kunde, Paket, Buchung und Einladung in einem Schritt an. Angebotslinks bleiben bei Erinnerungen gültig; „neuer Link“ macht den alten ungültig.
- *Erstgespräch*: Vertriebler buchen freie Zeiten direkt im Lead (mit Zustimmung des Kunden), Erinnerungen 24 h und 2 h vorher.

**Onboarding**
- Wöchentliche Aufgaben für das Team: „Zugang prüfen, Einladung neu senden“ und nach 14 Tagen Stillstand „Kunde anrufen“. Kunden-Erinnerungen nennen jetzt auch Logo/Fotos, Zugänge und die Domain-Umstellung. Die Startkarte zeigt, wer gerade am Zug ist. Das Team bekommt eine Push-Meldung, wenn ein Kunde im Onboarding Unterlagen hochlädt.

**Kundenportal**
- Push-Meldungen bei neuen Freigaben und Team-Antworten, Freigaben mit Veröffentlichungsdatum und Bestätigungsschritt, Nachrichtenformular mit Anhang, Entwurfsspeicher und Doppelsend-Schutz, Fehlermeldungen als Einblendung statt Browser-Fenster, klarere Menünamen, Hilfe zur Domain-Umstellung unter „Website“.

**Betrieb**
- Bei Passwortwechsel enden alle anderen Sitzungen. Abstürzende Hintergrundjobs geben ihre Tagesmarke frei und lösen nach 10 Fehlern in Folge eine rote Ampel aus. Veröffentlichungsfehler lösen einen Alarm aus. Uploads werden auf Größe, Dateityp und Kunden-Kontingent (500 MB) geprüft. Nicht geändert: Upload-Grenzen je Datei und Offsite-Backup (braucht ein Ziel, z. B. Hetzner Storage Box), Image-Tags (`latest`) und `--forwarded-allow-ips`.

## Wissensbasis für den Assistenten (Kundenblatt → „Wissensbasis für den Assistenten“)
Hier pflegst du, was der KI-Assistent eines Kunden wissen darf. **Dateien hochladen** (TXT, MD oder PDF, bis 10 MB, mehrere auf einmal): Das Portal liest den Text und speichert ihn als Eintrag (Titel = Dateiname, Bereich frei wählbar, z. B. „preise“ oder „faq“). Die Datei selbst wird nicht aufbewahrt. Gescannte PDFs ohne Texterkennung, passwortgeschützte PDFs und Texte über 200.000 Zeichen werden mit einer verständlichen Meldung abgelehnt. Gleicher Titel im selben Bereich ersetzt den alten Eintrag. Einträge lassen sich ansehen, ändern, an- und ausschalten (nur „an“ nutzt der Assistent) und löschen. Zusätzlich kannst du Einträge von Hand schreiben. Nur für Admin.

**Kunde pflegt sein Wissen mit (Kundenportal → Mein Betrieb → „Mein Wissen für den Assistenten“, nur Inhaber):** Der Kunde sieht, was der Assistent weiß, und schlägt vor: neues Wissen (Text oder TXT/PDF-Datei), eine Änderung oder „nicht mehr nutzen“. Nichts wird sofort wirksam. Im Kundenblatt erscheint die Karte „Änderungswünsche des Kunden“ (zusätzlich eine Aufgabe und eine Push-Nachricht an dich). Mit **Übernehmen** gilt die Änderung, mit **Ablehnen** (optional mit Begründung) bekommt der Kunde die Antwort. Der Kunde kann offene Vorschläge zurückziehen.

**Gutschein-Erinnerung:** Ist eine Gutschein-Anfrage nach einem Tag noch offen (Zahlungslink oder Code fehlt), bekommt der Betrieb einmal eine Mail und eine Push-Nachricht. Derselbe Code lässt sich nicht an zwei Käufer senden.

## Hilfe-Suche und PDF-Anleitungen (Stand Oktober 2026)
- **Suchfeld „Hilfe“** oben in Vertriebs-, Kunden- und Admin-Portal. Eine Frage eintippen (z. B. „Leads anlegen“, „Wo trage ich meinen PayPal-Link ein?“) liefert die passende, auf das Portal zugeschnittene Anleitung mit Schritten und Menüweg.
- Nach jeder Anleitung fragt das Portal „Ist dein Problem damit gelöst?“. Bei **Nein** (mit kurzer Beschreibung) oder wenn keine Anleitung gefunden wurde („Frage an das Team senden“) bekommst du eine Mail (an die Firmen-Mailadresse aus Einstellungen → Firmendaten) und eine Karte **„Hilfe-Rückmeldungen“** auf der Admin-Übersicht, mit Knopf „Erledigt“. Die Karte zeigt auch, wie oft die Hilfe in 30 Tagen geholfen hat.
- **Artikel erweitern:** Dateien `portal/app/hilfe/vertrieb.json`, `kunde.json`, `admin.json` (Felder: `t` Titel, `k` Suchwörter, `wo` Menüweg, `s` Schritte, `n` Hinweise, `l` Link). Dieselben Dateien speisen die Suche **und** die PDF. Dort stehen auch Einleitung (`intro`), Einstieg (`start`) und `einstellungen`.
- **PDF-Anleitungen:** Vertriebler und Kunden bekommen die PDF automatisch als Anhang der Einladungs-Mail. Im Portal steht unter dem Suchfeld „Anleitung als PDF“ zum Herunterladen. Im Admin gibt es alle drei (Vertrieb, Kunden, Admin) zum Weitergeben.

## Kalender, Wochenplan, Stammkunden, Rollen, Warteliste (Stand Oktober 2026)
- **Wochenplan:** Zeiten je Wochentag mit Pausen (Betrieb und je Mitarbeiter), Urlaub/Sperrtage. Ohne Wochenplan gelten die alten einfachen Zeiten.
- **Branchen-Vorlagen** (Admin → Kunde → Buchungsvorlage): Friseur, Kfz, Fahrzeugpflege, Kosmetik, Handwerk, Fitness. Leistungen starten inaktiv und ohne Preis.
- **Kalender** im Kundenportal mit manuellen und wiederkehrenden Terminen, Gruppentermin (Personenzahl), **Stammkunden** mit Notizen.
- **Mitarbeiter-Zugang:** Team-Mitglieder lassen sich einem Kalender-Mitarbeiter zuordnen und sehen dann nur ihre Termine.
- **Weniger Ausfälle:** „Ich komme“-Link in der Erinnerung, **Warteliste** (bei Absage werden bis zu 3 Wartende benachrichtigt). SMS ist nicht gebaut.
- **Kunden-Ampel** und **Hilfe-Rückmeldungen** auf der Admin-Übersicht.
- **Vertrieb:** Übungsmodus (nichts wird gespeichert), Provisionssätze als Anzeige unter „Provisionen“. Mahnwesen automatisch ist standardmäßig aus.
- Datenbank-Migrationen 127 bis 129 laufen mit `install.sh`.

## Server härten, Rücknahme von Updates, automatische Tests (Stand Oktober 2026)
- `sudo mkctl haerten --status` zeigt den Sicherheitsstand (automatische Updates, fail2ban, SSH, Firewall, Neustart nötig). `sudo mkctl haerten --anwenden` richtet automatische Sicherheitsupdates (ohne automatischen Neustart) und fail2ban für SSH ein. `sudo mkctl haerten --firewall` schaltet die lokale Firewall (SSH, 80, 443) nach Rückfrage ein. Zusätzlich empfohlen: Hetzner-Firewall in der Cloud-Konsole. Der Selbsttest weist auf Neustart, fehlende Updates und fehlendes fail2ban hin (nur als Warnung).
- **Rücknahme:** `install.sh` hebt vor jedem Update den vorigen Programmstand auf (`/opt/markentrix/releases`, die letzten 5). `sudo mkctl rollback` setzt den Code auf den Stand davor zurück (mit Sicherung und Selbsttest), `mkctl rollback --liste` zeigt die Stände. Die Datenbank wird nicht zurückgesetzt; neue Tabellen bleiben und stören den alten Code nicht. Bei einem Datenproblem hilft die Wiederherstellung aus der Sicherung.
- **Automatische Tests:** `.github/workflows/tests.yml` führt bei jedem Push auf `server-paket` die Prüfungen aus (Shell-Skripte, pyflakes, danach der Volltest `tests/run.sh`). Ergebnis unter „Actions“ auf GitHub; rot heißt: nicht auf den Server einspielen.

## Wert-Karte, Vertriebler im Blick, Preislogik (Stand Oktober 2026)
- **Kundenportal → Heute:** Karte „Das hat Markentrix im <Monat> für dich getan“ mit Anfragen, automatischen Antworten, Terminen, erschienenen Kunden, Erinnerungen, Warteliste, Umsatz aus Terminen und erhaltenen Anzahlungen. Es erscheint nur, was es wirklich gab. Die Zeitersparnis ist eine gekennzeichnete Schätzung (3 Minuten je Vorgang, Wert `MINUTEN_JE_VORGANG` in `routes_wert.py`). Für den Empfang-Zugang ist die Karte nicht sichtbar.
- **Admin → Übersicht:** Karte „Vertriebler im Blick“ (Anrufe 7 Tage mit Vorwoche, Termine 30 Tage, Quote, offene Leads). Warnzeichen: keine Anrufe in 7 Tagen, Anrufe halbiert, Leads über 7 Tage unberührt, überfällige Wiedervorlagen, Leads über 14 Tage ohne Kontakt, viele Anrufe ohne Termine. Rot ab drei Warnzeichen.
- **`docs/PREISLOGIK.md`:** Entwurf zu Zusatzleistungen, Mitarbeiter-Grenzen, Laufzeit und Upgrade-Provision, mit Entscheidungsliste für dich.

## Pakete dazubuchen und Aktivität je Vertriebler (Stand Oktober 2026)
- **Kundenportal → Pakete & Zusatzleistungen** (nur Inhaber): Preisliste aus dem Katalog (`produkte`, `produkt_preise`, netto). „Dazubuchen“ legt eine Buchung mit Status `angefragt` und eingefrorenem Preis an, dazu Aufgabe, Mail an Admin und Kunde, Push. Pakete „auf Anfrage“ sind ein Angebotswunsch ohne Preis. Doppelbuchung ist gesperrt (409).
- **Referenzkunden** können ebenfalls dazubuchen: Preise 0 €, der reguläre Preis wird zur Info angezeigt (Regel wie bei `POST /api/admin/kunden/{id}/buchungen`).
- **Admin → Übersicht → „Neue Paketbuchungen“:** Bestätigen (Status `beauftragt`, Module werden freigeschaltet, Kunde bekommt Mail) oder Ablehnen. Nichts wird automatisch aktiv. Preisfragen und Provisionsfolgen: `docs/PREISLOGIK.md`.
- **Admin → Vertriebler → Karte „Aktivität“** (`GET /api/admin/vertrieb/partner/{id}/aktivitaet?tage=7|30|90`): Leads bearbeitet, Anrufe (erreicht), Termine, Notizen, aktive Tage, neue Leads/Kunden, Tagesbalken, letzte 25 Einträge. Erreichbar auch über den Namen in „Vertriebler im Blick“. Tests: t88, t89.
- **Nachlässe beim Dazubuchen** (Migration 130): Kombi Website + KI (ab BUSINESS) und Kombi Identität + Website je 500 € (Werte in `konditionen`), je Kunde einmal; Pilot-Nachlass 50 % auf die Einrichtung für die ersten 2 KI-Kunden (`pilot_plaetze_ki`, `pilot_nachlass_prozent`; 0 Plätze = aus). Abgezogen wird vom Projektpreis bzw. der Einrichtung, nie vom Monatspreis; der Grund steht in der Buchung und auf der Admin-Karte. Referenzkunden zahlen weiter 0 €. Prüfe bei „Bestätigen“, ob der Nachlass passt (z. B. wenn die andere Buchung später abgelehnt wird).
- **Neu buchbar (Preis auf Anfrage):** Website-Relaunch, Website-Pflege, SEO und GEO, Google-Unternehmensprofil. Preise trägst du im Admin unter Preise & Konditionen ein; dann sind sie direkt buchbar. Preisstand: 1. Oktober 2026. Werbebudget-Hinweis steht bei Leads/Anzeigen und oben auf der Seite.


## Website-Wachdienst: Fehler erklärt, www und Altlasten
- Zeigt die **Kunden-Ampel** „Website antwortet nicht richtig“, führt **Öffnen** zur Kundenseite. Ganz oben steht die Karte **Website-Problem** mit der genauen Fehlermeldung, der Ursache und den Lösungsschritten (z. B. fehlendes Zertifikat, DNS, Webserver, Website-API).
- „www.firma.de“ wird nicht extra überwacht, wenn „firma.de“ desselben Kunden überwacht wird. Websites bitte **ohne „www.“** anlegen (Admin lehnt „www.“ ab).
- Auf „offline“ gestellte Websites lösen keine Ampel und keinen Status mehr aus (alte Messwerte werden ignoriert).

## Vertriebler senden Angebote (mit Preisfreigabe)
- Einschalten: Admin → Leads → Steuerung → „Vertriebler dürfen Angebote zu den Katalogpreisen selbst senden“. Standard: **aus**. Ist der Schalter aus, bleibt nur die bisherige Angebotsanfrage.
- Der Vertriebler wählt im Lead (Karte „Angebot senden“) ein oder mehrere Pakete und die Gültigkeit. Das Angebot geht per Mail an den Lead. Die Preise kommen vom Server aus dem Katalog („Preise & Konditionen“), der Vertriebler kann sie nicht ändern. Pakete „nur auf Anfrage“, „ab“-Preise und Pakete ohne Preis kann er nicht direkt senden.
- Du bekommst bei jedem Angebot einen Push und einen Eintrag im Lead-Verlauf. Das Angebot erscheint wie gewohnt unter „Angebote im Blick“ (Erinnerung und Grund funktionieren wie bei deinen eigenen).
- **Anderer Preis:** Der Vertriebler stellt eine Preisanfrage (Nachlass in Prozent plus Begründung, mindestens 10 Zeichen). Du bekommst Push, Aufgabe und die Karte **Preisfreigaben** auf der Übersicht. „Prüfen und freigeben“ lässt dich die Preise noch ändern und sendet das Angebot sofort mit den freigegebenen Preisen. „Ablehnen“ informiert den Vertriebler, es gilt der Katalogpreis. Vor der Freigabe geht nichts an den Lead.
- Alles steht im Protokoll (Audit): Angebot vom Vertriebler, Preisanfrage, Freigabe mit Preisen, Ablehnung.

## Angebote: Grund festhalten und Auswertung
- Beim Angebot (Lead-Karte oder Angebotsseite beim Kunden) gibt es **Grund festhalten**: Auswahl (zu teuer, Umfang, Zeitpunkt, Konkurrenz, kein Bedarf, interne Entscheidung, keine Antwort, sonstiges) plus kurze Anmerkung. Das geht bei gesendeten und abgelehnten Angeboten, nicht bei angenommenen.
- Lehnt der Empfänger online ab und wählt einen Grund, wird er automatisch übernommen. Beim Ablehnen durch das Team kann der Grund gleich mitgegeben werden.
- Die Karte **Angebote: Auswertung** zeigt „Woran Angebote scheitern“ nach Häufigkeit. Bei Leads steht der Grund außerdem im Verlauf.

## Angebot ohne Antwort: Erinnerung senden
- Gilt für Angebote an Leads und an bestehende Kunden, solange das Angebot „gesendet“ ist (nicht angenommen, nicht abgelehnt, nicht abgelaufen).
- Knopf **Erinnern** in „Angebote im Blick“ (Übersicht; erscheint, wenn die letzte Mail mindestens 3 Tage her ist), im Lead bei dem Angebot und auf der Angebotsseite beim Kunden.
- Es öffnet sich eine Vorschau mit Betreff und Text zum Ändern. Erst „Erinnerung jetzt senden“ verschickt die Mail, das Angebot hängt als PDF an. Von Hand geht nichts ohne deinen Klick raus.
- Drei Stufen: 1 freundliche Nachfrage, 2 Rückfrage, woran es liegt, dass noch nicht entschieden wurde (Preis, Umfang, Zeitpunkt, anderes Angebot), 3 letzte offene Nachfrage (ohne weitere Mails). Mehr als 3 Erinnerungen und Erinnerungen vor Ablauf von 3 Tagen sind gesperrt.
- Bei Leads bleibt der Online-Link gleich gültig, die Wiedervorlage springt auf 3 Tage später und im Lead steht ein Eintrag. Kunden-Angebote verweisen ins Kundenportal. Für Kunden-Angebote braucht ein Teil-Admin das Recht „Angebote, Rechnungen & Preise“. Leads, die sich von Mails abgemeldet haben, bekommen nichts.
- **Automatisch** (Einstellungen → „Angebote: automatisch erinnern“, Standard **aus**): Nach 3 Tagen ohne Antwort geht werktags ab 9 Uhr Erinnerung 1 raus, nach weiteren 3 Tagen Erinnerung 2. Die dritte schickst du selbst. Jede automatische Mail steht im Protokoll und im Lead.

## Fehler-Hilfe (Ursache und Lösungsvorschlag)
- Code: `portal/app/fehlerhilfe.py`. Eine Liste von Regeln (Muster, Ursache, Schritte, wer es behebt); die erste passende gewinnt, sonst kommt ein allgemeiner Hinweis. Neue Regel = ein Eintrag in `REGELN` plus ein Fall in `tests/t90.py`.
- Eingebunden an: unerwartete Fehler im Portal (Antwort nennt die Fehler-Nr.), abgestürzte Hintergrundjobs, Website-Protokoll beim Kunden (Zeile „Tipp: …“), Admin-Karte „Fehler-Hilfe“ in der Übersicht („Jetzt alles prüfen“ ohne Mailversand, „Fehler erklären“), Alarmliste unter Datenschutz & Qualität.
- Passwörter, Schlüssel und lange Zeichenketten werden vor dem Speichern entfernt. Gleiche Fehlerart wird je Quelle höchstens alle 30 Minuten (Jobs 60, Portal 10) neu gemeldet.

## Sicherheit: Schutz des Servers und der Pakete
- Der Root-Dienst (`bin/worker.py`) schreibt im Auftragsordner nie durch Symlinks. Ein Upload wird zuerst in `/srv/sites/.privat` (nur root) verschoben und erst dort geprüft. Neue Caddy-Dateien werden mit `caddy validate` geprüft und bei erkennbarem Fehler (z. B. doppelte Domain) nicht behalten.
- `install.sh` gibt veröffentlichte Website-Dateien nicht mehr an das Portal zurück (nur `live/` selbst und `angebote/`).
- Einzeln gesperrte Zugänge bleiben auch nach „Kunde pausiert → aktiv“ gesperrt.
- GitHub prüft wöchentlich die Python-Pakete (`pip-audit`) und das Repository auf versehentliche Schlüssel (gitleaks); Dependabot schlägt Updates vor. Meldet die Prüfung ein Paket: Version in `portal/requirements.txt` anheben, `bash tests/run.sh`, dann `mkctl update`.

## Mails im Namen des Kunden (Layout, Logo, Signatur)
- Alle Mails, die über die Website-Dienste im Namen eines Kunden verschickt werden (Eingangsbestätigung, Terminbestätigung, Absage, Erinnerung, Anfragen ans Team), kommen als HTML-Mail: Kopf mit Logo (oder Firmenname) in der Markenfarbe, Angaben als Tabelle, Absage/Bezahlen als Knopf, Signatur. Die Textfassung bleibt als Alternative erhalten.
- **Logo und Farbe:** Admin → Kunden → (Kunde) → Branding (PNG oder JPG, bis 400 KB; SVG zeigen Mail-Programme nicht). Das Logo erscheint auch auf der Absage-Seite.
- **Signatur:** Der Kunde stellt sie unter Website-Dienste → Kontaktformular ein („Vorschlag aus meinen Firmendaten einfügen“). Leer = „Mit freundlichen Grüßen“ und Firmenname. Der Knopf „Testmail senden“ zeigt das Ergebnis.
- Beschriftungen der Formularfelder kommen aus der Website (`name`-Feld) bzw. aus der Liste in `routes_siteapi.py` (`LABELS`); fehlt eine, steht der Feldname.

## Fotos von Besuchern mit Löschfrist (Stand Oktober 2026)
- Kundenportal → Website-Dienste → **Fotos von Besuchern**: Schalter (Standard **aus**) und **Löschfrist** (Standard 90 Tage, 7 bis 365). Die Frist gilt für neue Fotos, vorhandene behalten ihr Datum.
- Besucher laden bis zu 5 Fotos (JPG, PNG, WebP) im Kontaktformular, in der Terminbuchung (Baustein `site.js`) oder über die Website-API (`/api/foto`, Feld `fotos` bei `/api/anfrage`, siehe `docs/WEBSITE-API.md`). Der Besucher sieht beim Hochladen, nach wie vielen Tagen die Fotos gelöscht werden.
- Das Portal prüft den Bildinhalt, entfernt Standort und Kameradaten, speichert das Foto in der Datenbank (`website_fotos`, nur für den eigenen Betrieb lesbar) und zeigt es bei Anfragen, Terminen und Buchungen. Zusätzlich hängt es an der Mail an den Betrieb (bis 8 MB zusammen).
- **Löschen:** Der Betrieb kann jedes Foto selbst löschen. Der Hintergrunddienst löscht abgelaufene Fotos und nie abgeschickte Uploads (nach 24 Stunden) und schreibt beides ins Löschprotokoll. Mit einer gelöschten Anfrage verschwinden ihre Fotos. Speichergrenze je Betrieb: 200 MB.
- Der Datenexport bei Vertragsende enthält die Fotos (Ordner `fotos/`), die Löschung bei Offboarding entfernt sie.
- Rechtlich: Hinweis in der Datenschutzerklärung des Betriebs nötig, Punkt steht in `docs/ANWALT-CHECKLISTE.md`.

## Sicherheit: Rate-Limit, Kunden-2FA, Dubletten, Push (Stand Oktober 2026)
- **Versuchsbegrenzung** (Login, Einladungen, Formulare): Die Zähler liegen jetzt in der Datenbank (Tabelle `rate_zaehler`), gelten also für alle Prozesse und überleben einen Neustart. Das Zeitfenster ist fest (ein Ansturm genau an der Fenstergrenze kann bis zu doppelt so viele Versuche durchlassen). Ist die Datenbank kurz nicht erreichbar, greift automatisch die alte Begrenzung im Speicher. Alte Zähler räumt der tägliche Job `rate_aufraeumen` weg.
- **Zwei-Faktor für Kunden-Inhaber:** Admin → Einstellungen → Sicherheit → „Zwei-Faktor-Anmeldung für Kunden-Inhaber verpflichtend“. Standard **aus**, damit Pilotkunden nicht ausgesperrt werden. Eingeschaltet sieht ein Inhaber nach dem Login nur die Einrichtung (Authenticator-App); Mitarbeiter-Zugänge des Kunden sind nicht betroffen. Ausschalten hebt die Pflicht sofort auf. Beide Schalter (Vertrieb und Kunden) werden im Protokoll festgehalten.
- **2FA zurücksetzen** (Zugang verloren) darf nur ein Haupt-Admin, kein Teil-Admin mit eingeschränkten Rechten.
- **Dubletten-Meldung:** Ein Vertriebler erfährt bei einer Dublette nicht, wem der Kontakt gehört oder ob es ein Kunde ist; er sieht nur „Dieser Kontakt ist bei Markentrix bereits erfasst. Bitte sprich kurz mit dem Team …“. Nur die eigenen Leads werden namentlich genannt. Der Admin sieht weiter alle Details.
- **Push-Absicherung:** Geräte-Adressen werden nur angenommen, wenn sie zu einem bekannten Push-Dienst gehören (Google/Chrome, Mozilla, Windows, Apple, Samsung), per https, ohne Portangabe und mit öffentlicher IP; Weiterleitungen werden nicht verfolgt. Meldet sich ein Gerät mit einer anderen Adresse an, wird es mit „Diese Geräte-Adresse gehört nicht zu einem bekannten Push-Dienst“ abgelehnt. Wird später ein weiterer Push-Dienst gebraucht, muss er in `push.ERLAUBTE_PUSH_DIENSTE` ergänzt werden.

## Angebote: abgelaufen, verlängern, Zustellfehler (Stand Oktober 2026)
- **Abgelaufene Angebote:** Der Job `angebote_abgelaufen` (täglich ab 8 Uhr) meldet jedes gesendete, aber nicht beantwortete Angebot mit überschrittener Gültigkeit einmal: Glocke/Push an alle Admins und den zuständigen Vertriebler, Eintrag im Lead-Verlauf und Wiedervorlage „heute“.
- **Gültigkeit verlängern:** Knopf „Gültigkeit verlängern“ in „Angebote im Blick“ (bei „Abgelaufen“), im Angebot selbst und im Lead. Wahl: 7, 14, 30 oder 60 Tage ab heute. Link und PDF bleiben gleich, der Erinnerungszähler beginnt von vorn, es wird nichts automatisch verschickt. Danach „Erinnerung senden“ nutzen. Nur offene (gesendete) Angebote lassen sich verlängern.
- **Zustellfehler:** Scheitert der Versand eines Angebots oder einer Erinnerung (zum Beispiel Server lehnt ab), steht am Angebot „Mail nicht zugestellt: Grund“ (Angebote im Blick, Angebot, Lead). Ein späterer erfolgreicher Versand löscht den Hinweis. **Grenze:** Mails, die erst später zurückkommen (Postfach voll, Adresse existiert nicht, „Bounce“), erkennt das Portal nicht, dafür fehlt ein Postfach-Abruf. Fehlt jede Reaktion, bitte telefonisch nachfassen.

## Löschkonzept: Prüfung (Stand Oktober 2026)
- Beim Vertragsende werden jetzt auch die Daten der Website-Besucher gelöscht (Buchungen, Wartelisten, Gutscheine, Meldungen, Statistik, Wachdienst, Mitarbeiter und Leistungen der Website-Dienste, Umfragen, Hilfe-Rückmeldungen, Onboarding-Punkte). Vorher blieben diese Tabellen stehen.
- Bewusst behalten (Aufbewahrung/Nachweis): Rechnungen und Angebote, Verträge, AVV, Buchungen, Provisionen, Abrechnungspläne, SEPA-Mandate, Einwilligungsnachweise, Kündigungen, Protokolle. Die Liste mit Begründung steht in `offboarding.AUFBEWAHREN`.
- **Automatischer Test (t105):** Jede Datenbanktabelle mit `kunden_id` muss entweder in der Löschliste oder in `AUFBEWAHREN` stehen. Wer eine neue Tabelle mit `kunden_id` anlegt, muss sie dort eintragen, sonst scheitert der Testlauf.
- Die Aufbewahrungsfristen selbst bleiben beim Anwalt/Steuerberater (siehe `docs/ANWALT-CHECKLISTE.md`).

## App: Frage nach Benachrichtigungen (Stand Oktober 2026)
In der auf dem Handy installierten App (nicht im normalen Browser) fragt das Portal einmal freundlich: „Möchtest du Benachrichtigungen aufs Handy bekommen?“ (Ja / Später / Nein danke). „Später“ fragt nach 7 Tagen erneut, „Nein danke“ nie wieder. Erst nach „Ja“ erscheint die Abfrage des Handys. Zu sehen für Kunden, Vertriebler und Admins. Jederzeit änderbar unter Konto → „App & Benachrichtigungen“. Auf dem iPhone geht Push nur aus der installierten App heraus.

## Anmeldung mit Fingerabdruck / Face-ID (Passkey)
Jeder Benutzer kann in seinem Konto bis zu 10 Passkeys einrichten. Die Anmeldeseite zeigt dann „Mit Fingerabdruck / Face-ID anmelden“. Ein Passkey zählt als zweiter Faktor. Migration 139. Funktioniert nur über die Portal-Adresse (`BASE_URL`). Auf echten Handys noch nicht getestet.

## Hilfe-Knopf, „Deine erste Woche“, Anruf-Nachfrage, Sprachnotiz, heiße Leads
- Runder „?“-Knopf unten rechts öffnet die Anleitung zur aktuellen Seite oder die Suche.
- Kunden sehen 30 Tage lang auf „Heute“ die Karte „Deine erste Woche“ mit Fortschrittsbalken (`ersteswoche.py`).
- Vertriebler: Nach Tippen auf eine Telefonnummer fragt die App bei Rückkehr nach dem Ergebnis (8 Sekunden bis 3 Stunden). Notizen lassen sich diktieren (Browser-Spracherkennung, Aufnahme kann an Google/Apple gehen, Anwaltsthema) und per KI zusammenfassen (braucht den KI-Schlüssel).
- „Heute“ zeigt heiße Leads mit Begründung (`heissleads.py`).

## Lead-Funnel (Admin → Lead-Funnel)
Je Kampagne eine Seite unter `/f/<name>` mit Formular, Einwilligung, Roboterfalle und Bremse (20/Stunde je IP). Der Lead entsteht heiß mit Kampagne und UTM-Angaben, das Team bekommt Push, Mail und die Aufgabe „innerhalb einer Stunde anrufen“, danach kann der Besucher einen Termin buchen. **Eine Seite geht nur live, wenn „Rechtlich geprüft“ gesetzt ist.** Auswertung: Aufrufe, Leads, Termine, Kunden, Kosten pro Lead/Kunde (Kosten manuell). Migration 140.

### Vorlage „Website-Check“ (Migration 141)
Beim Anlegen einer Seite „Vorlage: Website-Check“ wählen. Die Seite fragt Website, Name, Telefon, E-Mail und Einwilligung ab. Nach dem Absenden prüft das Portal die Startseite (Handy, https, Ladezeit, Google, Anruf-Link, Anfrage/Termin, Preise, Bewertungen, Impressum/Datenschutz), zeigt sofort eine Ampel und legt das Ergebnis beim Lead ab (Admin → Lead → „Website-Check“, mit PDF).
- **Ergebnis-Mail mit PDF**: je Seite einschaltbar (ab Werk aus). Betreff und Text mit Platzhaltern, Gruß „Ihr Markentrix-Team“ und Abmeldelink kommen automatisch dazu.
- **Nachfass-Mails**: je Seite bis zu 3 Stufen (Vorgabe Tag 1, 3, 7), ab Werk aus. Nur mit Einwilligung, 8 bis 19 Uhr, stoppen bei Termin, Antwort, Abmeldung oder Status ab „Antwort“. Die allgemeinen Folgemails lassen diese Leads aus.
- **Google PageSpeed**: freiwillig (Karte „Website-Check“), ohne wird vom Server aus gemessen. Mit PageSpeed geht die Website-Adresse an Google: in der Datenschutzerklärung nennen.
- **Probe-Check**: Karte „Website-Check“ → Adresse eingeben → PDF, ohne Lead.
- **Double-Opt-In (Migration 210, Standard an)**: Schalter in der Karte „Website-Check“. Wer sich anmeldet, bekommt zuerst nur eine Bestätigungsmail (nur wenn die Seite Ergebnis- oder Nachfass-Mails vorsieht). Ergebnis-Mail mit PDF und Nachfass-Mails gehen erst nach Klick auf „Ja, bestätigen“ raus (Mail-Scanner lösen nichts aus). Nachweis (Zeit, IP, Browser) steht am Lead und im Verlauf. Aus = bisheriger Ablauf. Test: `t242`.
- Eigene Landingpages statt der Vorlage: `docs/FUNNEL-LANDINGPAGE.md`.

## Empfehlungsprogramm
Ab Werk aus. Einschalten: Seite „Empfehlung durch Kunden“ prüfen lassen und live setzen, dann in der Karte „Empfehlungsprogramm“ aktivieren. Kunden bekommen einen persönlichen Link (`/f/empfehlung?ref=CODE`). Prämien legt der Admin je Empfehlung fest, es gibt keinen Standardbetrag und keine automatische Auszahlung.

## Datenschutz-Anfragen (Admin → Datenschutz-Anfragen)
Erfassen (auch per Mail/Brief), Frist ein Monat mit Aufgabe und Erinnerung 7 Tage vorher, Datensuche, Auskunftsdatei (JSON), Lead-Löschung mit Löschprotokoll und optionaler Sperrliste. Öffentliches Formular: `/datenschutz-anfrage` (in der Datenschutzerklärung verlinken). Kundenkonten werden weiter über Export/Offboarding behandelt. Rechtliche Bewertung: Anwalt.

## Funnel: Zeitraum, KI-Antwortvorschlag
- Auswertung nach Zeitraum (7/30/90 Tage) mit Vergleich zum Zeitraum davor. Aufrufe ohne Roboter und ohne angemeldete Besucher.
- Kunden: „✨ Antwort vorschlagen lassen“ im Antwort-Dialog (Entwurf der KI, Versand wie bisher nur durch den Kunden, Tagesgrenze 40).
- Vertrieb: „Angebot für diesen Lead“ im Anruf-Dialog.


## Hinweise, Kündigungsgrund, Kalender-Abo, Messung, Visitenkarte (Migrationen 144 und 145)
- **Hinweise im Kundenportal** („Ein Tipp für dich“): ab Werk aus, Schalter unter Pakete (Katalog). Regeln siehe Hilfe. Keine Preise, 90 Tage Ruhe nach „Nein danke“.
- **Kündigungsgrund**: Auswahl beim Kündigen (freiwillig), Auswertung unter Zufriedenheit.
- **Kalender-Abo** für Vertriebler (Konto): geheimer .ics-Link mit Wiedervorlagen und Erstgesprächen, stündlich aktualisiert, jederzeit erneuerbar.
- **Messung auf Funnel-Seiten**: Meta-Pixel-ID, Google-Tag-ID, Conversion-Label je Seite. Laden erst nach Zustimmung im Banner (Einverstanden/Ablehnen). Die Sicherheitsrichtlinie der Seite wird nur dann um Meta/Google erweitert. Datenschutzerklärung und Banner-Text vom Anwalt prüfen lassen (`docs/ANWALT-CHECKLISTE.md`).
- **Digitale Visitenkarte** (nur Team, nicht für Kunden): eigene Karte unter Konto bzw. Einstellungen, Versand aus dem Lead per E-Mail (.vcf-Anhang), Teilen/WhatsApp oder Datei. Vermerk im Lead-Verlauf. Nicht an gesperrte Leads, Leads ohne Einwilligung oder verlorene Leads.
- **Migrations-Hinweis**: Nach dem Zusammenführen mit dem Funnel-Website-Check gibt es 141 (Check), 142 (Plätze), 143 (Mail-Layout), 144 und 145 (diese Funktionen). Die Ampel aus der früheren Fassung entfällt.

## Vertrieb schneller arbeiten, KI-Fehlergrund
- **Meine Leads**: Suche, Reiter (Status, ⏰ Fällig, 🔥 HOT), 50 pro Seite. Der Zurück-Knopf im Lead führt zur Liste mit denselben Filtern.
- **Anruf-Modus** (Heute anrufen): nach „Speichern & nächster Lead“ geht es automatisch zum nächsten heißen Lead (Reihenfolge oder zufällig), danach fällige Wiedervorlagen und neue Leads. Tasten 1 bis 9, N und S am Computer.
- **Anruf-Modus im Admin** (Leads, Karte oben): wie beim Vertrieb, wahlweise über alle Leads, nur nicht zugeordnete oder nur die eines Vertrieblers.
- **Lead per Foto**: KI liest Visitenkarte, Schild oder Fahrzeug, Vertriebler prüfen und speichern. Das Foto wird nicht gespeichert. Kosten wie andere KI-Aufrufe (Protokoll Kosten).
- **KI-Fehler**: Admins sehen den genauen Grund in der Meldung, der letzte Fehler steht im Systemstatus („KI-Dienst“).

## Lead-Seite übersichtlicher (Vertrieb und Admin)
- Die Lead-Seite zeigt vier Reiter: **Anrufen** (Daten, Kontakt festhalten), **Gespräch** (Leitfaden, Branchenhinweis, Nachgespräch, Website-Check), **Angebot** (Angebote, Erstgespräch) und **Verlauf**. Der gewählte Reiter bleibt je Lead erhalten.
- Selten gebrauchte Knöpfe (Visitenkarte, Zum Kunden machen, Löschen) stehen im Menü „⋯ Mehr“.
- Die Daten zeigen nur ausgefüllte Felder, Telefon, E-Mail und Website sind anklickbar, lange Notizen sind eingeklappt.

## Push-Erinnerung vor vereinbarten Anrufen
- Beim Festhalten eines Kontakts lässt sich neben dem Datum der Wiedervorlage eine **Uhrzeit** eintragen (Vertrieb und Admin). Das Portal sendet dem zuständigen Vertriebler **1 Stunde und 5 Minuten vorher** eine Push-Nachricht aufs Handy (Admins, wenn der Lead niemandem zugeordnet ist). Bei weniger als einer Stunde Vorlauf kommt nur die 5-Minuten-Erinnerung.
- Dasselbe gilt für gebuchte Erstgespräche. Die frühere Push-Meldung „Gespräch in 2 Stunden“ entfällt; die Mails an den Interessenten (24 und 2 Stunden vorher) bleiben.
- Technik: Job `anruf_pushes` (jede Minute), Spalten `leads.rueckruf_am`, `leads.rueckruf_push`, `gespraechstermine.push_60/push_5` (Migration 146). Push braucht, dass das Gerät Benachrichtigungen erlaubt hat (Konto).

## Terminbestätigung und beste Anrufzeit
- **Terminbestätigung:** Steht ein Anruf fest (Rückrufzeit oder gebuchtes Erstgespräch), zeigt der Lead „✉ Bestätigung senden“. Der Text mit Datum und Uhrzeit ist vorgeschrieben und änderbar; WhatsApp, SMS oder E-Mail öffnen die jeweilige App, gesendet wird erst dort. Der Verlauf vermerkt es. Rechtlich wie die Visitenkarte: nur an Leads, mit denen schon gesprochen wurde (Anwaltsliste).
- **Beste Anrufzeit:** `anrufzeiten.py` wertet je Branche und Stunde aus, wie oft ein Anruf „erreicht“ war (letzte 12 Monate, nur Zähler, keine Personen). Ab 20 Anrufen je Branche erscheint im Lead „🕒 Beste Anrufzeit für …“, und der Anruf-Modus bietet „Heiße Leads, beste Uhrzeit zuerst“.

## Untere Menüleiste am Handy
- **Kunde:** Heute, Anfragen, Termine, Nachrichten, Mehr. Freigaben stehen im Menü „Mehr“ mit Zähler.
- **Admin:** Heute (= Mein Tag), Nachrichten, Kunden, Leads, Menü. Übersicht und Freigaben stehen im Menü (Zähler am Menü-Knopf).
- **Vertrieb:** Anrufen, Leads, Pipeline, Zahlen, Menü; im Lead steht oben der Knopf „📞 Anrufen“ (Vertrieb und Admin).

## Handy-Betrieb (Offline, Bedienung)
- **Warteschlange:** Kontakt-Einträge zu Leads (`/leads/<id>/kontakt`, `/aktivitaet`) werden bei fehlendem Netz im Browser (localStorage `mk-queue`) gemerkt und beim nächsten Netz, beim Start und jede Minute nachgesendet. Orange Leiste `#offlineleiste` zeigt Stand. Risiko: bricht die Verbindung nach dem Senden ab, kann ein Eintrag doppelt ankommen.
- **Offline-Ansicht** (Einstellungen → Sicherheit → „Offline-Ansicht“, Standard **aus**): Heute- und Lead-Seiten werden in localStorage (`mk-oc:`) zwischengespeichert, beim Abmelden und beim Ausschalten gelöscht. Datenschutzfrage an den Anwalt.
- **Angemeldet bleiben** (Standard **aus**): Haken im Login, 30 Tage, nie für Admins.
- Service Worker (`sw.js`) speichert nur `/static/…`, nie `/api`. Manifest hochkant, `viewport-fit=cover`, Dialoge als Blatt von unten, Ziehen zum Aktualisieren, Tastatur-Hinweise (`eingabeHilfen`). Test: t121.
- Nicht gebaut: Teilen-Ziel für Fotos (share_target).

## Kurzbefehle, Zahl am Symbol und „Dein Tag“
- **Kurzbefehle** (lange auf das App-Symbol drücken): `/manifest.webmanifest?r=<vertrieb|kunde|admin>` liefert je Rolle Ziele (in `main.py` `_KURZBEFEHLE`). `#anrufen` startet im Vertriebs- und Admin-Portal den Anruf-Modus (heiße Leads). Neue Kurzbefehle erscheinen erst nach Neuinstallation der App (Android).
- **Zahl am Symbol:** `GET /api/me/badge` (`tagesblick.py`: Vertrieb = fällige Leads, Kunde = neue Anfragen + Freigaben + Nachrichten, Admin = Nachrichten + Freigaben + überfällige Aufgaben). Die App ruft sie beim Öffnen, bei Rückkehr und alle 5 Minuten ab und setzt `navigator.setAppBadge`; ein Push setzt im Service Worker einen Punkt.
- **Morgen-Push „Dein Tag“** (Job `tag_pushes`, ersetzt `vertrieb_morgens`): Uhrzeit je Benutzer in der Ansicht (`tag_zeit`, „aus“ möglich). Standard Vertrieb 08:00 (wie bisher), Kunden **aus**. Nur werktags, höchstens einmal am Tag, bis 3 Stunden nach der Zeit, nie ohne Inhalt; Text ohne Namen. Test: t123.

## Vertrieb: Schnell anlegen, Leitfaden-Blatt, Tagesziel; Kunde: Antwort umschreiben
- **Schnell anlegen** (Leads → ⚡): Telefon, Firma, Ort-Vorschlag aus der Vorwahl (`static/js/vorwahl.js`, nur größere Städte und Celle/Region; reiner Hinweis). Speichert über das normale `POST /api/vertrieb/leads`, daher gelten Dubletten- und Sperrlistenprüfung. Eine Suche im Internet nach Firmendaten gibt es nicht (kein externer Suchdienst angebunden).
- **Leitfaden-Blatt** (`leitfadenKnopf` in `common.js`): zeigt den vorhandenen KI-Leitfaden (`skriptKarte`) als Dialog, in Vertrieb und Admin.
- **Tagesziel** = aufgerundet Wochenziel ÷ 5, Balken auf Heute, Zeile im Anruf-Modus, Meldung einmal pro Tag (localStorage `mk-ziel-…`).
- **Antwort umschreiben:** `POST /api/kunde/anfragen/<id>/ki-vorschlag` mit `{anweisung: kuerzer|freundlicher|foermlicher|rueckfrage, text}`; es geht nur der Entwurfstext an die KI. Kosten stehen im `kosten_log`. Test: t113.


## Online-Shop für Kunden-Websites (Migration 147, Modul „shop“)
- Neue Tabellen `shop_*` (Einstellungen, Kategorien, Farben, Artikel, Bilder, Bestellungen, Positionen) mit Row-Level-Security je Kunde. Neues Modul „Online-Shop“ (Admin → Kunde → Module buchen).
- Öffentlich (über die Kundendomain, wie die übrige Website-API): `GET /api/produkte`, `/api/produkte/{id}`, `/api/farben`, `/api/kategorien`, `/api/gutschein`, `/api/medien/{id}.webp` und `POST /api/anfrage` mit `typ="bestellung"`. Vertrag und Regeln: `docs/WEBSITE-API.md`, Abschnitt „Online-Shop“. Code: `app/shop.py` (Logik), `app/routes_shop.py` (Routen), Aufruf der Bestellung aus `routes_siteapi.anfrage`.
- Kundenportal: Menü „Online-Shop“ (Mein Betrieb, nur Inhaber): Bestellungen bearbeiten, Artikel und Bilder pflegen, Farben und Kategorien, Einstellungen. Oberfläche `static/js/kunde/shop.js`; Bilder werden im Browser zugeschnitten und als WebP gesendet (keine neue Bibliothek auf dem Server).
- Inbetriebnahme je Kunde: Modul buchen, im Portal Farben/Kategorien/Artikel anlegen (Artikel auf „aktiv“), PayPal unter Website-Dienste eintragen, in „Online-Shop → Einstellungen“ den Shop einschalten. Erst dann liefert die Schnittstelle aus; bis dahin nutzt die Website ihre eingebaute Liste.
- Die Middleware setzt überall `Cache-Control: no-store`, nur `public,…` unter `/siteapi/api/` bleibt erhalten (Katalog mit ETag).
- Beim Vertragsende werden Shop-Daten exportiert und gelöscht (Bestellungen enthalten Daten der Endkundschaft). Ob Bestellungen länger aufbewahrt werden müssen, ist Sache des Betriebs und des Anwalts.
- Tests: `t125` (Schnittstelle, Bestellungen, Mandantentrennung, Mails), `t126` (Oberfläche mit Handy/Desktop/dunkel, Bild-Upload, Bestellung bearbeiten).

### Gutscheine im Shop einlösen (Migration 148)
- `website_gutscheine` bekommt `gueltig_bis` (beim Senden des Codes: Shop-Einstellung „Gültig (Monate)“, Standard 36) und `eingeloest`. `shop_bestellungen` merkt sich Gutschein, Code und abgezogenen Betrag.
- Kasse: `POST /api/gutschein/pruefen` (stark begrenzt) und Feld `gutscheincode` in `typ="bestellung"`. Abzug höchstens bis zur Summe, Rest bleibt stehen, Storno bucht zurück. Ist alles bezahlt, steht die Bestellung sofort auf „Bezahlt“.
- Portal: Website-Dienste → Gutscheine zeigt Gültigkeit und Restguthaben, „Code erzeugen“ liefert einen nicht erratbaren Code (XXXX-XXXX-XXXX). Handgeschriebene kurze Codes bleiben möglich, sind aber leichter zu erraten.
- Die tägliche Aufräumregel löscht gültige Gutscheine mit Restguthaben nicht mehr nach 400 Tagen.
- Tests: `t125` (159 Prüfungen, mit Gutschein-Einlösung).

### Rabattcodes im Shop (Migration 208)
- Tabelle `shop_rabattcodes` (RLS, je Kunde): Code (nicht groß/klein unterschieden), Prozent oder Festbetrag, Gültig ab/bis, Mindestbestellwert, Einlösungslimit, aktiv, Notiz. `shop_bestellungen` merkt `rabatt_id`, `rabatt_code`, `rabatt_cent`.
- Portal: Online-Shop → Rabattcodes (nur Inhaber, Modul „shop“). Kasse der Website: `POST /api/rabatt/pruefen` (stark begrenzt) und Feld `rabattcode` in `typ="bestellung"`. Rabatt nur auf den Warenwert; Versandfrei-Grenze zählt nach dem Rabatt; Mails, Quittung und Bestellansicht zeigen die Zeile „Rabatt CODE“. Storno gibt die Einlösung zurück. Kombinierbar mit Geschenkgutscheinen. Standard: kein Code vorhanden, also keine Wirkung. Siehe `docs/WEBSITE-API.md`.
- **Rechtlich offen (Anwalt):** Preisangaben bei Rabattaktionen (PAngV, Bezug auf vorherigen Preis), Mindestbestellwert-Hinweis, Aktionsbedingungen auf der Website.
- Test: `t238` (48 Prüfungen); Oberfläche läuft in `t126` mit. Kassen-Baustein für Kundenseiten: `docs/KASSE-RABATTCODE.md` (auch im Skill „website-mit-portal-shop“).

### Gutschein von Hand anlegen (Migration 209)
- Website-Dienste → Gutschein-Anfragen → „Gutschein von Hand anlegen“ (`POST /api/kunde/website-dienste/gutscheine/manuell`, Modul `routes_gutscheinmanuell.py`, dort auch Code erzeugen und Code senden). Spalte `website_gutscheine.herkunft` ('website'|'manuell'). Schon bezahlt: sofort Code (eigener oder erzeugter), Mail nur mit Adresse und Haken. Nicht bezahlt: Status „angefragt“, danach Zahlungslink und Code wie gewohnt. Einlösung im Shop unverändert. Die Shop-Grenzen (min/max) gelten nur für Website-Gutscheine. Test `t239` (27 Prüfungen). Die Karte „Gutschein-Anfragen“ ist jetzt immer sichtbar.

## Anrede im Kundenportal: Sie
Das Kundenportal (`/app`, `portal/static/js/kunde/`, gemeinsame Texte in `common.js`, `hilfe.js`, Kunden-Anleitung) und alle Texte, die Kunden aus dem Portal sehen (Fehlermeldungen, Briefing, Website-Dienste, Tipps, Wochenrückblick-Push), sprechen mit **Sie**. Admin und Vertrieb bleiben bei **du**. Der Portal-Assistent (`ki.py`) antwortet ebenfalls mit Sie. Noch nicht umgestellt: einzelne Kunden-Mails in `mailer.py`/`routes_betriebplus.py` (z. B. Kündigungsbestätigung); bei Gelegenheit prüfen.

## Zuverlässigkeit und Sicherheit (Stand November 2026)

- **Alarme werden zusammengefasst.** Dieselbe Meldung steht nur einmal im Admin unter „Datenschutz & Qualität → Alarme“, mit „seit … · 12× gemeldet, zuletzt …“. Meldet der Wachdienst „Alles wieder in Ordnung“, schließen sich seine Alarme von selbst. Alte doppelte Alarme fasst das Update einmalig zusammen.
- **Selbstheilung.** Ist ein Container gestoppt oder „unhealthy“, startet der Wachdienst ihn einmal neu (höchstens einmal pro Stunde und Container). Hilft das nicht, kommt der Alarm wie gewohnt nach der zweiten Prüfung. Jeder automatische Neustart steht in `/var/lib/markentrix-watchdog/heilung.log` und als gelber Hinweis „Selbstheilung“ in der Ampel. Startet ein Container ständig von selbst neu (3 oder mehr Neustarts in 5 Minuten), gibt es einen Alarm.
- **Mehr Prüfungen.** Der Wachdienst meldet jetzt auch: Arbeitsspeicher unter 8 % frei, Dateisystem fast voll an Einträgen (Inodes), Mail-Versand mit mehreren Fehlern bei Anmeldung oder Verbindung ohne anschließenden Erfolg. `mkctl selbsttest` zeigt zusätzlich Hinweise, wenn SSH noch Passwörter erlaubt (dann `mkctl ssh-haerten`, erst nach Schlüssel-Test), wenn außer SSH, 80 und 443 Ports nach außen offen sind und wenn ein Container oft von Docker neu gestartet wurde.
- **Update aus ZIP in einem Befehl.** ZIP nach `/root` hochladen, dann `mkctl update-zip /root/<Datei>.zip` (ohne Datei nimmt er die neueste `markentrix-server-*.zip` in `/root`). Er prüft die ZIP (Aufbau, keine fremden Pfade), sichert, entpackt in einen neuen Ordner `/root/mk-update-<Zeit>` (die letzten 3 bleiben), spielt mit `install.sh` ein und führt den Selbsttest aus. Der Befehl kommt ohne Sonderzeichen aus (US-Tastatur der Hetzner-Konsole). Er ist ab dem Stand verfügbar, der ihn mitbringt: das erste Mal noch von Hand einspielen.
- **Update mit Rückweg.** Vor dem Neubau merkt sich `install.sh` bzw. `mkctl update` die laufende Portal-Version. Danach prüft ein Kurztest (Portal antwortet, Anmeldung weist falsche Daten ab). Fällt er durch, geht das System automatisch auf die vorherige Version zurück, schickt eine Alarm-Mail und nennt den Befehl für das Log. Neue Datenbank-Einträge bleiben bestehen (sie sind nur ergänzend). Zurückgenommen wird nur das Portal, nicht n8n oder die Datenbank-Images. Der Code in `/root/Neu` bleibt neu: ein erneutes `install.sh` spielt das Update wieder ein, deshalb erst den Fehler beheben.
- **Verfügbarkeit.** In der Ampel steht „Verfügbarkeit: 99,9 % in den letzten 30 Tagen, letzter Ausfall …“. Grundlage ist eine Zeile je Wachdienst-Lauf (`backup-status/verfuegbarkeit.log`). Stille über 15 Minuten zählt als Ausfall des Servers. Aussagekräftig ab etwa einer Stunde Messzeit. Ein Ausfall von außen sehen Sie damit erst nach der Wiederkehr: ein externer Uptime-Monitor bleibt empfohlen.

## App-Gefühl am Handy (Stand November 2026)

- **Zurück-Taste und Zurück-Wisch** schließen zuerst ein offenes Fenster (Menü, Dialog), erst danach verlässt man die Seite. Nach Zurück steht die Liste wieder an derselben Stelle.
- **Runterziehen** ganz oben baut die Seite neu auf („✓ Aktualisiert“), ohne die App neu zu laden.
- **Lang drücken** auf einen Listeneintrag mit mehreren Knöpfen (zum Beispiel Anfrage, Lead, Termin) öffnet ein Menü mit allen Aktionen des Eintrags.
- **Aktionen ohne Warten:** Knöpfe wie „Erledigt“ und „Nicht erreicht“ blenden den Eintrag sofort aus. Meldet der Server einen Fehler, kommt der Eintrag zurück, mit „Erneut versuchen“. Neue Knöpfe dieser Art bekommen im Code das Attribut `data-sofort`.
- **Installierte App** öffnet dort, wo man aufgehört hat (bis zu 12 Stunden), nicht immer auf der Startseite.
- **Teilen mit Markentrix** (Android, installierte App): In anderen Apps „Teilen → Markentrix“. Kunden schicken Text und Dateien als Nachricht an das Team, Admins legen sie intern bei einem Kunden ab, Vertriebler speichern Text als Notiz bei einem Lead. Das iPhone kennt dieses Ziel nicht.
- **Foto aufnehmen** erscheint am Handy bei allen Dateifeldern für Bilder. **Spracheingabe** ist standardmäßig aus und wird je Gerät im Menü eingeschaltet (mit Hinweis auf die Verarbeitung durch den Browser-Hersteller).
- **Menü → „Bequem“** vergrößert Schrift, Tippflächen und Abstände auf diesem Gerät.
- **Push-Meldungen** tragen Schnellaktionen (Android): „Öffnen“ und „In 1 Std. erinnern“. Tippen auf die Meldung springt direkt zur Seite, auch wenn die App schon läuft.

## Sicherheits-Kopfzeilen der Kundenseiten (26.11.2026)
Alle Kundenseiten senden HSTS, X-Content-Type-Options, X-Frame-Options, Referrer-Policy, Permissions-Policy und eine Content-Security-Policy. Der Block steht in den Domain-Dateien unter `/srv/caddy-sites` (vom Worker erzeugt, bestehende unveränderte Dateien werden automatisch nachgerüstet). Anders als in der PDF-Anleitung gibt es hier kein `systemctl reload caddy`: Caddy läuft im Docker-Container, der Worker lädt ihn selbst neu und behält die alte Datei, falls Caddy die neue ablehnt.
- Start im Testmodus (Report-Only): nichts wird blockiert. Nach 3 bis 7 Tagen ohne Meldungen in der Browser-Konsole: `mkctl kunden-csp scharf`. Zurück: `mkctl kunden-csp testen`.
- `mkctl selbsttest` meldet je Kundendomain, ob alle 6 Kopfzeilen ankommen. Von Hand geänderte Domain-Dateien (evtl. elbdetail.de) bekommen den Block nicht und müssen ihn von Hand erhalten.
- Details und Prüfliste: `docs/CADDY-KUNDEN-KOPFZEILEN.md`. Test: t144.

## Ansehen als, Wissen für die KI, Demo-Konten, Ablauf nach der Terminbuchung (6.12.2026, Migration 187/188)
- **Ansehen als (Admin, nur Vollrechte):** Knopf „👁 Ansehen als Kunde/Vertriebler“ beim Kunden bzw. Vertriebler. Eigene Sitzung, 30 Minuten, nur lesend (alle Schreibzugriffe außer „Ansicht beenden“ sind gesperrt), im Protokoll (`ansicht_start`/`ansicht_ende`).
- **Wissen für die KI:** Einstellungen → „Wissen für die KI“ (verschlüsselt gespeichert, Schlüssel `wissen`). Fließt in Gesprächsleitfaden und Closer-Leitfäden ein.
- **Demo-Konten:** Einstellungen → „Demo-Konten“ oder `mkctl demo-daten` / `mkctl demo-daten-entfernen`. Alles „DEMO – “, ohne Zugangsdaten, Referenzkunde (nie abgerechnet).
- **Ablauf nach der Terminbuchung:** Bestätigung und Einladung an den Interessenten, Push und Mail an den Admin, Erinnerungen 24 h und 2 h (Interessent), 60 und 5 Minuten (Setter, Closer). Neu: Zuteilung des Closers meldet ihm per Push und Mail den Lead (Setter erfährt es auch). 1 h nach dem Termin Push „Wie lief das Gespräch?“, nach 24 h ohne Ergebnis Wiedervorlage heute plus Verlaufseintrag und Push (Job `gespraech_nachlauf`, Spalte `gespraechstermine.nachlauf`). Absage durch den Interessenten meldet auch dem Closer. Ohne E-Mail im Lead zeigt die Karte „Erstgespräch buchen“ einen Hinweis.

## Professioneller Vertriebsstart: Mail-Check, Spielregeln, Kurzbericht, Startcheck (6.12.2026, Migration 189/190)
- **Mails einheitlich:** Mails an Vertriebler sind per „du“ und „Dein Markentrix-Team“, Mails an Leads und Kunden per „Sie“. Einladung, Willkommensmail (nach angenommener Einladung), Closer-Zuteilung und Nachfass-Erinnerung folgen dem.
- **Mail-Check:** Einstellungen → „Mail-Check vor dem Start“ sendet fünf Beispielmails an den Admin und zeigt die DNS-Prüfung (SPF/DKIM/DMARC) der Absender-Domain. Route `/api/admin/mailtest/vertrieb` (5 pro 10 Minuten).
- **Spielregeln:** Einstellungen → „Spielregeln für Vertriebler“ (verschlüsselter Schlüssel `spielregeln`: fünf Textblöcke, Erreichbarkeit, https-Videolink). Vertriebler: Menü „Spielregeln“, Bestätigung und Übungsmodus erscheinen in der Einarbeitungs-Checkliste (9 Punkte, nur Anzeige). Die Erreichbarkeit steht in der Willkommensmail und nach einer Hilfe-Rückmeldung.
- **Täglicher Kurzbericht:** Einstellungen → „Täglicher Kurzbericht Vertrieb“ (Schlüssel `tagesbericht`, Standard **aus**, 18:00, werktags, höchstens einmal am Tag, bis 3 Stunden nach der Uhrzeit). Nur an die Alarm-Adresse bzw. den ersten Admin, mit Probe-Knopf.
- **Hilfe-Rückmeldung mit Kontext:** Seite und Gerät werden mitgeschickt (Spalten `seite`, `geraet`), erscheinen in der Admin-Übersicht und in der Mail.
- **Startcheck:** Einstellungen → „Startcheck Vertrieb“, lesend, Ampel je Punkt (`/api/admin/startcheck`). Nicht prüfbar: Anwalt, externes Backup, Uptime-Monitor, echter Probe-Termin.
- Tests: t200 bis t205.
- **Problem melden (Fehlermelder, Migration 191):** Im Hilfe-Fenster („?“) und unter dem Hilfe-Suchfeld gibt es „🐞 Problem melden“ (Vertrieb, Kunden, Admin). Die Meldung geht an `/api/hilfe/rueckmeldung` mit `art="fehler"`, Seite, Gerät und auf Wunsch den letzten 5 Browser-Fehlern (`static/js/fehlermelder.js`, keine Eingaben). Admin: Glocke/Push „Fehler gemeldet“, Mail an die Firmen-Adresse, Anzeige in Übersicht → Hilfe-Rückmeldungen. Test t205.
- **Foto im Fehlermelder (Migration 192):** optionales JPEG (im Browser auf 1200 px und unter 600 KB verkleinert), Spalte `foto`, Abruf nur Admin `/api/admin/hilfe-rueckmeldungen/<id>/foto`, wird bei „Erledigt“ gelöscht. **Provisionsseite** zeigt oben drei Summen (`provisionskopf.js`). Tests t205, t206.
- **Geführter Start:** Banner „Als Nächstes“ auf jeder Vertriebsseite (`static/js/gefuehrt.js`) bis alle Startschritte erledigt sind. Optionale Sperre: Einstellungen → Spielregeln → „Leads erst nach den Startschritten freischalten“ (Schlüssel `spielregeln.pflicht_start`, Standard **aus**). Pflicht: Fragebogen/Einführung (nur wo verlangt), Vertrag, Spielregeln. Gesperrt (403 mit Klartext): Lead-Liste, Lead-Details und -Änderungen, Heute-Liste, Anruf-Modus (`startfreigabe.frei`). Offen bleiben Einarbeitung, Vertrag, Spielregeln, Konto. Test t207.

## Vertrieb: Bedienung nach dem Anruf (Dezember 2026)
- **Heute-Seite:** Der nächste Anruf steht oben; die Startcheckliste ist eine eingeklappte Zeile „Dein Start: noch X Schritte“ unter der Liste.
- **Kontakt festhalten:** Die drei häufigen Ergebnisse (erreicht, nicht erreicht, Termin vereinbart) stehen groß oben, die übrigen unter „Weitere Ergebnisse“. Wiedervorlage-Schnellwahl (Morgen, in 3 Tagen, nächste Woche …) und Diktieren (Browser-Spracherkennung) waren schon da.
- **Textbausteine:** Admin → Einstellungen → „Textbausteine für Vertriebler“ (verschlüsselt, Schlüssel `textbausteine`, Standardtexte in Sie-Form, bis 20 Stück). Im Lead „💬 Nachricht“: Platzhalter werden eingesetzt, Versand per WhatsApp (wa.me), mailto oder Kopieren aus der eigenen App des Vertrieblers; im Verlauf steht ein Hinweis. Die Texte sollte der Anwalt prüfen.
- **Einsteiger-Menü:** Solange die Startschritte offen sind, zeigt das Vertriebsmenü nur Heute, Leads, Pipeline, Zahlen und „So geht’s“; alles andere unter „Mehr“.
- **Zwei-Faktor:** Einrichtung in vier beschrifteten Schritten (App, QR-Code, Code, Notfallcodes); „Fertig“ erst nach Bestätigung, dass die Notfallcodes gesichert sind.

## Praktikanten und Testvertriebler (Dezember 2026)
Im Vertriebler-Datensatz (Admin → Vertrieb → Name) gibt es das Häkchen „Praktikant / Test: kein Handelsvertretervertrag nötig“ (auch beim Anlegen per API: `vertrag_erforderlich=false`). Dann fehlt der Vertrag in der Startcheckliste, zählt nicht für die Startfreigabe-Sperre und nicht bei „HV-Vertrag offen“ in Admin → Verträge. Standard bleibt: Vertrag nötig. Hinweis: Provisionen und Auszahlung hängen weiter an Status und Bankverbindung, nicht am Vertrag; bei Praktikanten bitte selbst entscheiden, ob Provisionen anfallen sollen.

## Fragebogen für Vertriebler, Version 2 (Dezember 2026)
Der Fragebogen erklärt zuerst Setter und Closer und hat 21 Fragen in drei Teilen: (1) fünf Entweder-oder-Fragen „Was liegt dir?“ ohne richtig oder falsch (Neigung), (2) 15 Situationsfragen mit Punkten (je sechs Setter und Closer, drei Grundlagen; Antworten sind in Länge und Reihenfolge gemischt, damit die beste nicht auffällt), (3) die Wunschrolle. Die Fragen stehen in `portal/app/eignung_fragen.py`.
Der Vorschlag kombiniert Können (Punkte, sicher ab 8 von 12), Neigung und Wunsch. Er ist „eindeutig“ oder „knapp“ und kommt mit einer Begründung im Klartext (Admin → Vertriebler → Eignung und Einführung). „Beides“ wird nur vorgeschlagen, wenn beide Bereiche sehr stark sind (ab 10 von 12) und die Neigung ausgewogen ist; sonst entscheidet die Gesamtwertung aus Punkten, Neigung und Wunsch. Bei „knapp“ bitte kurz mit dem Vertriebler sprechen. Die Rolle setzt weiterhin der Admin. Bereits abgegebene Fragebögen bleiben als „alter Fragebogen“ erhalten.

## Vertriebsstart: Team-Übersicht, Rollenstart, Feedback (Dezember 2026)
- **Team-Übersicht** (Admin → Vertrieb, oben): Ampel je Vertriebler (rot: Einladung seit 3 Tagen offen oder Startschritte offen und 5 Tage ohne Aktivität oder 7 Tage ohne Anruf; gelb: im Start oder Rolle wartet auf Bestätigung; grün: läuft), Fortschritt, letzte Aktivität. „Erinnern“ sendet Push und Glocke (optional Mail), höchstens alle 20 Stunden pro Person; ohne angenommene Einladung nur per Mail. Die vorgeschlagene Rolle lässt sich dort mit einem Klick bestätigen.
- **Rollenstart:** Nach „Rolle bestätigen“ bekommt der Vertriebler Glocke und Push. Auf „Heute“ steht „Deine erste Woche“ (14 Tage ab Bestätigung bzw. Anlage) mit rollenbezogenen Schritten (Setter: Übung, 10 Anrufe, erster Termin; Closer: Übung, Leitfaden, erstes Angebot; beides: alle; dazu erstes Feedback). Gezählt wird nur, was im Portal festgehalten ist. Im Einsteiger-Menü sehen Closer „Angebote“ statt „Meine Zahlen“.
- **Feedback und Fokus:** Admin → Vertriebler → „Feedback und Fokus“ (bis 600 Zeichen, optional mit Themenlink). Der Vertriebler sieht es 14 Tage lang auf „Heute“ und bestätigt mit „Verstanden“.
- **Wochenübersicht** (Admin → Einstellungen, Standard aus): montags 8 bis 11 Uhr bekommt jeder aktive Vertriebler mit Portal-Zugang seine eigenen Vorwochen-Zahlen und den Fokus als Glocke und Push, auf Wunsch zusätzlich per Mail. Es gibt bewusst keine Sicht auf fremde Zahlen und keine Leiter-Auswertung (Datenschutz: noch zu entscheiden).

## Admin-Verbesserungen: Cockpit, Erinnerungen, Monatsabschluss (Dezember 2026)
- **„Was braucht heute mich?“** (Übersicht, oberste Karte, `GET /api/admin/braucht-mich`): rote Vertriebler (Knopf „Erinnern“), Rollen zu bestätigen, neue Leads, überfällige Rechnungen und eigene Aufgaben (Knopf „Erledigt“), Kundenfreigaben über 3 Tage, Provisionen zur Freigabe, Fehlermeldungen. Leer: „Alles erledigt“.
- **Erinnerungs-Automatik** (Einstellungen → „Erinnerungen an Vertriebler“, Standard **aus**, Job in `erinnerungsautomat.py`): Stufen nach Tagen ohne Aktivität (Standard 2 und 5), Meldung an den Admin nach 7 Tagen, Texte änderbar, Du-Form. Höchstens eine Meldung pro Person in 20 Stunden, nur Mo–Fr 9 bis 12 Uhr, nur bei offenen Startschritten und vorhandenem Zugang. Reagiert die Person, beginnt die Zählung von vorn. Mail nur auf Wunsch.
- **Monatsabschluss** (Vertrieb → „Monatsabschluss starten“, `#monatsabschluss/JJJJ-MM`): 1 Vorschau, 2 Auffälliges (Praktikant, Bankverbindung fehlt, über 2,5-fach des Vormonats oder über 3-fach des Team-Mittels, Rückbuchungen), 3 Freigeben (Ausnahmen anhakbar), 4 Auszahlungsliste als CSV oder Druck. Das Portal überweist nichts; „Als ausgezahlt vermerken“ nur nach eigener Bestätigung. Die Aktionen stehen im Protokoll.
- **Suche (Strg+K):** gab es schon (Kunden, Leads, Rechnungen, Vertriebler, Aufgaben); neu sind die Schnellaktionen „Provisionen: Monatsabschluss“ und „Vertriebsteam: Wer braucht Hilfe?“.

## Zweite Verbesserungsrunde: Admin, Vertrieb, Kundenportal (Dezember 2026)
- **Admin:** Zahlenkarten der Übersicht sind Links in die gefilterten Listen. Lead-Sammelleiste um „Wiedervorlage setzen“ und „Closer zuordnen“ ergänzt (`POST /api/admin/leads/bulk-plus`, `leadsbulk_plus.py`, nur ausgewählte Leads, Closer nur Rolle closer/beides). Team-Übersicht: Knopf „Alle roten erinnern“ (überspringt, wer heute schon erinnert wurde). Mitarbeiter & Rechte: Vorlagen Buchhaltung, Vertriebsleitung, Support, Alles außer Einstellungen (nur Häkchen setzen, `admin/rechtevorlagen.js`).
- **Vertrieb:** Karte „Dein nächster Schritt“ auf Heute (`naechsterschritt.py`: Gespräch in unter 2 Stunden, Angebot seit 3 Tagen ohne Antwort, sonst nächstes Gespräch; ohne Treffer keine Karte). **Übergabe an Closer** (`closeruebergabe.py`, Standard **aus**, Einstellungen → „Übergabe an Closer“): Setter wählt Closer und schreibt eine Zusammenfassung; `leads.closer_id` wird gesetzt, Notiz im Verlauf, Meldung an den Closer. Berührt die Provisionsaufteilung nach den Regeln, deshalb bewusst aus. Das Modul `uebergabe.py` (Übergabe-Übersicht beim Zum-Kunden-Machen) ist unverändert.
- **Kundenportal:** Neue Rolle **„Büro“** (Migration 197, `require_inhaber_oder_buero`): sieht Rechnungen und Angebote (mit PDF) und „Dokumente von Markentrix“, kann Nachrichten schreiben, sonst nur Lesen; kein Lastschrift-Mandat, keine Zahlen, kein Team, keine Verträge. Leere Zustände bei Verträgen, Leistungen, Aufträgen, Projekten, Uploads und Buchungen erklären jetzt, was dort erscheint.
- **Schon vorhanden (nicht neu gebaut):** Wochen- und Tagesziel mit Fortschritt auf Heute, KI-Leitfaden mit Einwänden im Lead, Massenaktionen für Kunden, Rechnungen und Leads, Monatsbericht als PDF im Kundenportal unter „Berichte“.

## Shop-Quittung und Vertriebs-Bewerbungen (Dezember 2026)
- **Shop-Quittung:** An bezahlten Bestellungen (Status bezahlt, im Druck, versendet, abholbereit, abgeholt) gibt es „Quittung (PDF)“ und „Quittung senden“ (Mail mit PDF an die Käuferin/den Käufer). Keine Rechnung mit Umsatzsteuerausweis. Eine automatische Zahlungsprüfung ist mit PayPal.Me-Links nicht möglich; „bezahlt“ setzt der Inhaber selbst.
- **Bewerbungsseite:** `/bewerbung` (Standard aus; Schalter in Admin → Vertriebler → Bewerbungen). Einwilligung, Honigtopf, Begrenzung 10 pro Stunde und IP. Migration 198. Einladen legt den Vertriebler an. Rechtlich (Einwilligungstext, Datenschutz, Aufbewahrung 180 Tage) vom Anwalt prüfen lassen.

## Einarbeitungs-Prüfung, Auswertung nach Ansprache, Notfallhandbuch (Dezember 2026)
- **Einarbeitungs-Prüfung:** Admin → Vertrieb → „Einarbeitungs-Prüfung“ (Standard aus, Migration 199). Wissenstest (10 Fragen, Auswertung auf dem Server, Grenze einstellbar) und optional Probeanruf mit Abnahme. Wirkt nur zusammen mit der Startsperre unter Einstellungen → Spielregeln. Die Fragen stehen in `portal/app/pruefung.py` und sind ein Vorschlag, bitte lesen und anpassen.
- **Auswertung:** Admin → Vertrieb → Auswertung hat neue Reiter „Je Ansprache-Grundlage“ und „Je Erstkontakt“.
- **Mail-Zustellung:** Die Prüfung von SPF, DKIM und DMARC gibt es schon: Einstellungen → Zustellbarkeit → „Prüfen“ (oder `mkctl mail-check markentrix.de`). Ob die DNS-Einträge für markentrix.de gesetzt sind, muss dort einmal geprüft werden.
- **Monatsbericht:** Der Kunden-Monatsbericht als PDF mit Kennzahlen und Empfehlung existiert und wird automatisch zu Monatsbeginn versendet.
- **Notfallhandbuch:** `docs/NOTFALLHANDBUCH.md` und Hilfeartikel „Notfallhandbuch: Übersicht“.

## Einfacheres Menü und Assistenten (Dezember 2026)
- **Einfaches Menü** (Admin und Kundenportal, `static/js/menue.js`): zeigt standardmäßig nur die wichtigsten Punkte, dazu Favoriten und die aktuelle Seite. „Alle Bereiche anzeigen“ unten im Menü zeigt den Rest; die Wahl wird je Gerät gemerkt. Zähler versteckter Punkte stehen am Umschalter. Am Handy bleibt „Mehr“ unverändert. Im Vertriebsportal gab es schon ein Einsteiger-Menü. Welche Seiten wirklich genutzt werden, zeigt Admin → Nutzung; danach lässt sich die Auswahl in `admin/kern.js` bzw. `kunde/kern.js` anpassen.
- **Startkarten je Rolle** gab es schon: Admin „Was braucht heute mich?“, Vertrieb „Dein nächster Schritt“, Kunde „Ihr nächster Schritt“.
- **Assistent „Neuer Kunde“** (`static/js/assistent.js`, wiederverwendbar): vier Schritte mit Fortschritt, Zurück/Weiter und Zusammenfassung. Weitere Abläufe (Angebot bis Rechnung, Shop-Bestellung) sind noch Formulare und können denselben Baustein nutzen.

## Teilrechnungen, Teilzahlungen, Vertragslaufzeit (Dezember 2026, Migration 200)
- **Anzahlung/Teil-/Schlussrechnung:** beim angenommenen Angebot „Anzahlung / Teilrechnung“ (`teilrechnung.py`, `routes_teilrechnung.py`). Nur Entwürfe; Schlussrechnung zieht Bisheriges netto ab. „Rechnung daraus erstellen“ ist danach gesperrt.
- **Teilzahlungen:** Tabelle `beleg_zahlungen`, in der Rechnung „Zahlungen“. Die Rechnung gilt erst bei voller Summe als bezahlt. Kontoabgleich: Haken „Teilbeträge buchen“ (Standard aus).
- **Wartungsvertrag:** `planvertrag.py`: Laufzeit mit optionaler automatischer Verlängerung (Standard aus), Meldung 60 Tage vor Ende; Preisänderung in Prozent ab Stichtag, wirkt erst nach Freigabe. Kein automatischer Kundenbrief.
- **Offen für Steuerberater/Anwalt:** steuerliche Darstellung der Anzahlung, Preisanpassungsklausel im Vertrag, Verlängerungsklausel.
- Tests: t218 (API), t219 (Oberfläche).

## Kundenportal: Zahlen und E-Rechnung (Dezember 2026)
- Kundenportal → Angebote & Rechnungen: Knopf „Zahlen“ je Rechnung (`routes_kundenrechnung.py`, `static/js/kunde/rechnungzahlen.js`): offener Rest, bisherige Zahlungen, IBAN/Verwendungszweck zum Kopieren, PDF mit eingebetteter E-Rechnung, XML-Download.
- E-Rechnung: Jede ausgestellte Rechnung bekommt das ZUGFeRD-XML im PDF. Ausstellen ist ohne vollständige Kundenanschrift gesperrt, fehlen Firmendaten für die E-Rechnung, steht eine Warnung im Hinweis. Abzüge (Anzahlung, Rabatt) gehen als negative Menge mit positivem Einzelpreis (EN 16931, BR-27).
- **Nicht geprüft:** Ein externer Validator (KoSIT/Mustang) lief hier nicht. Bitte einmal eine echte Schlussrechnung als XML durch einen Validator laufen lassen, bevor sie an Kunden geht.
- Tests: t220.

## Mail-Qualität, Start aus dem Angebot, Geld im Blick (Dezember 2026)
- **Abmelde-Kopfzeile:** `mailqualitaet.kopfzeilen` setzt in `mailer._senden` `List-Unsubscribe` und `List-Unsubscribe-Post` (One-Click, RFC 8058), wenn der Text den Abmeldelink `/api/public/abmelden?t=…` enthält (Lead- und Funnel-Mails). `POST /api/public/abmelden` nimmt den Token auch aus der Adresse. Nur bei https (lokal auch http).
- **Inhaltsprüfung:** Einstellungen → „Mail-Inhalt prüfen“ (`routes_mailqualitaet.py`): Link-Verkürzer, fremde Links, Anhang in Erstmails, Werbewörter, Betreff, Abmeldelink. Orientierung, kein Garant.
- **DMARC-Bericht (Google, 07.12.2026):** 23 Mails, SPF und DKIM bestanden, Richtlinie `p=none`. Authentifizierung ist also nicht die Ursache; Inhalt und Reputation sind die Kandidaten. Später `p=quarantine` mit `rua`-Adresse erwägen.
- **Start aus dem Angebot:** `angebotsstart.py`, Knopf am angenommenen Angebot. Anzahlung als Entwurf, Wartungsplan inaktiv (Monatspreis mal Intervall, optional Laufzeit), Aufgaben. Alles oder nichts.
- **Geld im Blick:** `geldblick.py`, Seite `#geldimblick` (Recht „finanzen“). Nur Lesen.
- Tests: t221, t222, t223.

## Umfrage nach dem Projekt (Dezember 2026, Migration 201)
- `projektumfrage.py`: Täglich (im Job `umfragen_anlegen`) legt das Portal einige Tage nach einer ausgestellten Schlussrechnung eine Umfrage `art='projekt'` an (Spalte `beleg_id`, je Schlussrechnung nur einmal, nicht bei offener oder jüngster Umfrage, nicht bei Referenzkunden). Antwort im Kundenportal wie bei den anderen Umfragen; Mail nur mit Einwilligung (`umfrage_mail`).
- Einstellungen (Kunden → Zufriedenheit): `projekt_aktiv` (Standard aus), `projekt_tage` (Standard 5), `link_allen` (Standard aus = Bewertungslink nur bei 9/10). **Offen für den Anwalt:** Bewertungslink nur für Zufriedene ist „Review Gating“ (Google-Richtlinien, UWG); empfohlen ist „allen zeigen“.
- Test: t224.

## E-Rechnung, Reaktionszeiten, Abnahme (Dezember 2026, Migrationen 202 bis 204)
- **E-Rechnung im Eingang (202):** `erechnung_lesen.py` liest ZUGFeRD-PDF (eingebettetes XML) und XRechnung (CII/UBL) ohne KI; DOCTYPE/ENTITY werden abgelehnt. Upload bei Ausgaben. Test t225. Keine externe Validierung gegen einen offiziellen Prüfer erfolgt.
- **Reaktionszeiten (203):** `sla.py`, Seite `#sla` (Recht nachrichten). Arbeitsstunden Mo bis Fr 8 bis 17 Uhr Europa/Berlin, keine Feiertage. Alarm und Zeile im Monatsbericht Standard aus. Test t226. **Offen für den Anwalt:** Zusagen zu Reaktionszeiten gegenüber Kunden.
- **Go-live und Abnahme (204):** Tabelle `abnahmen` (aufbewahrt beim Offboarding). Admin: Karte am Kunden; Kunde: Karte auf „Heute“ (nur Inhaber). Nach Bestätigung unveränderlich, speichert Name, Zeit, IP. Erzeugt nur eine Aufgabe, keine Rechnung. Test t227. **Offen für den Anwalt:** Wortlaut und Beweiswert der Online-Bestätigung.

## Anpassungen Frühwarnung, Wächter, Empfehlungen (Dezember 2026, Migration 205)
- **Kunden-Gesundheit** (`routes_kundengesundheit.py`) rechnet jetzt auch ein: letzte Umfrage 6 oder weniger (+20), Anfragen über der Reaktionsfrist (+15), Abnahme seit über 14 Tagen beim Kunden (+10). Nur Anzeige, nichts wird verschickt.
- **Website-Wächter:** Die tägliche Qualitätsprüfung (`webbetrieb.pflichtlinks_fehlen`) meldet, wenn auf der Startseite kein Verweis auf Impressum oder Datenschutz zu finden ist (Link-Ziel oder Link-Text). Hinweis per Mail/Push einmalig, Anzeige in Websites & Demos. **Keine Rechtsprüfung**, nur ein Hinweis. Domain-Ablauf wurde schon vorher gemeldet (Job in `jobs.py`).
- **Empfehlungsprogramm:** Admin → Lead-Funnel → Eingegangene Empfehlungen zeigt „Zahlung: bezahlt“, sobald der empfohlene Kunde eine Rechnung bezahlt hat. Die Prämie bleibt „offen“, Betrag und Auszahlung entscheidest du. Test t228.

## Datenpannen-Register und Aufbewahrung (Dezember 2026, Migration 206)
- **Datenpannen** (`datenpanne.py`, `routes_datenpanne.py`, Seite `#datenpannen`, Recht „einstellungen“): Eintrag mit Zeitpunkt der Kenntnis, Rolle (eigene Daten = Verantwortlicher, 72 Stunden; Kundendaten = Auftragsverarbeiter, interner Richtwert 24 Stunden für „unverzüglich“). Ampel, Push einmal bei „bald“ und einmal bei „überfällig“ (Job `datenpanne.lauf`). Entwürfe für Behörde (Art. 33 Abs. 3) und Kunden; nichts wird verschickt. Nicht-Meldung nur mit Begründung (mind. 20 Zeichen). Abschluss nur mit Maßnahmen, Beschreibung, Risiko und gestoppter Uhr. Einträge unveränderlich nach Abschluss, nie löschbar (`REVOKE DELETE` in `999_rechte.sql`). Test t229. **Offen für den Anwalt:** Richtwert 24 Stunden, Wortlaut der Entwürfe, Bewertung des Risikos, Meldung an Betroffene (Art. 34, nicht abgebildet).
- **Aufbewahrung und Verfahrensdoku** (`gobd.py`, `routes_gobd.py`, Seite `#aufbewahrung`, Recht „finanzen“): Fristen 8/6/10 Jahre als Orientierung, Lückenprüfung der Belegnummern, PDF-Entwurf. Die Beschreibung der Abläufe stammt aus dem Code. **Offen für den Steuerberater:** Fristen, ob der Entwurf als Verfahrensdokumentation genügt, Ergänzung von Verantwortlichem und Änderungshistorie.

## Verpflichtung auf Vertraulichkeit und Datenschutz (Vertriebler)
- Jeder Vertriebler (auch Praktikant/Testvertriebler) bestätigt im Vertriebsportal unter „Verschwiegenheit“ Name + Häkchen. Gespeichert: Name, Zeit, IP, Fassung, Prüfsumme des Textes (Tabelle `vertrieb_verpflichtungen`, Migration 207, nicht änderbar/löschbar).
- Ohne Bestätigung gesperrt: Übungsmodus (Testanruf) und das Abnehmen des Probeanrufs durch den Admin. Für echte Leads nur bei eingeschalteter Startsperre (Standard aus).
- Text pflegen: Admin → Vertrieb → Karte „Verpflichtung“. Eine Textänderung erhöht die Fassung, alle müssen neu bestätigen.
- Der Text ist ein Entwurf (KI-unterstützt): Anwalt prüfen lassen, dabei auch den Widerspruch AVV (Weisungsbindung) gegen Handelsvertretervertrag §11 klären. Test: t230.

## Absender-Adressen und Signaturen
- Mails aus Admin-Aktionen (an Kunden, Vertriebler): Absender `Christian.Wien@markentrix.de`, Signatur „Christian Wien / Markentrix / Anschrift / Adresse“.
- Rechnungen und Mahnungen: `rechnung@markentrix.de`, Signatur „Rechnungswesen“. Website-Check, Nachfassen, automatische Mails: allgemeine Adresse (info@), Signatur „Ihr Markentrix-Team“.
- Einstellbar unter Admin → Einstellungen → E-Mail. Die Adressen müssen beim Mail-Anbieter als Absender erlaubt sein (Gmail: „Senden als“), sonst ersetzt der Anbieter sie durch die Hauptadresse. Test: t231.

## Sicherheit und Recht: Anmelde-Alarm, Wartungsmodus, Berechtigungen, Verarbeitungsverzeichnis, Einarbeitungs-Auswertung
- **Anmelde-Alarm** (`loginlog.py`, Test t233): Mail an den Kontoinhaber bei der ersten Anmeldung von einem bisher nie genutzten Gerät (die allerste Anmeldung meldet nichts) und einmalig bei 5 Fehlversuchen in 15 Minuten. Eine neue IP bei bekanntem Gerät wird nur protokolliert. Der Versand läuft im Hintergrund und hält den Login nie auf.
- **Wartungsmodus** (`wartung.py`, Admin → Einstellungen, Test t234): Hinweisband vorab (Text, Zeitpunkt) für alle; „Wartung läuft jetzt“ sperrt `/api/kunde/` und `/api/vertrieb/` mit 503 und zeigt eine Sperrseite. Admin, Anmeldung, Website-API und Funnel laufen weiter, damit keine Anfragen verloren gehen. Vor `mkctl update` einschalten, danach ausschalten.
- **Wer darf was** (Admin → Recht, `berechtigungen.py`, Test t235): wird beim Aufruf aus den registrierten Schnittstellen gelesen, nicht von Hand gepflegt. Zeigt auch alle Pfade ohne Anmeldung zur Kontrolle.
- **Verarbeitungsverzeichnis** (Art. 30, Admin → Recht, `verzeichnis.py`, Test t236): Entwurf aus den tatsächlichen Abläufen, mit Notizen, eigenen Ergänzungen, Prüfvermerk und PDF. Rechtsgrundlagen und Fristen muss der Anwalt bestätigen.
- **Einarbeitungs-Auswertung** (Admin → Vertrieb, `einarbeitung_auswertung.py`, Test t237): Median-Dauer je Schritt, Tage bis zum ersten Anruf, Hänger (über 3 Tage ohne Fortschritt).
- Pakete: ausgeblendete Pakete stehen im Admin unter „Archiv“ eingeklappt.

## Passwortprüfung und Bewerbungs-Löschfrist (Dezember 2026)
- **Passwörter:** Neben Länge und Zeichenarten lehnt das Portal häufige Passwörter, Zahlen- und Tastaturfolgen ab (`passwortliste.py`, gilt bei Einladung, Passwortwechsel und Zurücksetzen). Test `t240`.
- **Bewerbungen:** Der Tagesjob löscht Bewerbungen (außer eingeladene) nach 180 Tagen und trägt das ins Löschprotokoll ein. Die Bewerbungsseite enthält einen Datenschutzhinweis nach Art. 13 DSGVO. Test `t241`.

## Datenschutz-Anfragen von Endkunden, Vertriebler-Rechnungen, Vertretung (Dezember 2026, Migrationen 211/212)
- **Datenschutz-Anfragen (Kundenportal → Verwaltung, nur Inhaber):** Auskunft, Löschung u. a. für Besucher, Besteller und Terminbucher eines Kunden. Anfrage erfassen (Frist 30 Tage), Identität bestätigen, dann „Was ist gespeichert?“, „Auskunft als Datei“ (JSON) und „Anonymisieren / löschen“. Gesucht wird über exakte E-Mail oder Telefonnummer (nur Ziffern) in Anfragen, Kontakten, Terminen, Online-Terminen, Warteliste, Gutscheinen, Shop-Bestellungen und Bewertungsanfragen. Shop-Bestellungen bleiben 10 Jahre (Richtwert, Steuerberater bestätigt) vollständig, danach werden sie auf Anfrage anonymisiert. Test `t243`.
- **Vertriebler: Steuerdaten und Rechnung (Migration 212):** Der Vertriebler trägt Anschrift, Gewerbe, Kleinunternehmer-Status, Steuernummer oder USt-IdNr. ein und lädt zu jeder freigegebenen Provisionsabrechnung seine Rechnung als PDF hoch (5 MB). Admin prüft in der Vertriebler-Akte (Geprüft, Ablehnen mit Grund, Bezahlt). Das Portal zahlt nichts aus. „Rechnung vor Auszahlung verlangen“ ist ab Werk aus und zeigt nur Hinweise. Test `t244`.
- **Vertretung im Notfall (Admin → Einstellungen, nur Vollzugriff):** Ein von dir angelegter Admin-Zugang wird gesperrt und bleibt es, bis du ihn freischaltest oder die Automatik greift (7 bis 90 Tage ohne Lebenszeichen der anderen Vollzugriff-Admins, Warnmail 3 Tage vorher). Lebenszeichen = Anmeldung, protokollierte Aktion oder neue Sitzung. Beim Sperren werden die Sitzungen der Vertretung beendet. Ab Werk aus. Test `t245`.

## Automatisch verschickte Mails, Schlüssel-Sicherung, leere Seiten (Dezember 2026)
- **Admin → Mail-Freigabe → „Automatisch verschickt (letzte 7 Tage)“:** zeigt je Hintergrundjob, wie viele Mails von allein an Kunden und Leads gingen (mit Fehlern) und die einzelnen Mails. Grundlage ist `mail_verlauf.quelle` (Migration 213). Von Hand ausgelöste Mails erscheinen dort nicht.
- **Admin → Datenschutz & Qualität → „Stand der AVV-Zusagen“:** neuer Punkt „Schlüssel (PORTAL_SECRET) getrennt vom Server gesichert“. Der Knopf „Schlüssel-Sicherung bestätigt“ hält nur fest, dass Sie die `.env` an einem zweiten Ort abgelegt haben. Das Portal prüft das nicht. Nach 365 Tagen springt der Punkt wieder auf „prüfen“.
- **Kundenportal:** leere Anfragen, Termine und Kontakte erklären, wie man es mit eigenen Daten testet.

## Sprechen statt tippen und Kundenstimmen (Dezember 2026)
- **Gesprächsbogen (Lead, Vertrieb und Admin):** unter jeder Antwort, Nachfrage und Übergabe-Zeile steht ein Knopf „Sprechen“ (nur wo der Browser Spracherkennung kann, z. B. Chrome, Edge, Safari). Der Text wird ans Feld angehängt und wie getippter Text automatisch gespeichert. Erkannte Zahlen erscheinen als Vorschlag mit Knopf je Zahlenfeld, nichts wird automatisch eingetragen. Die Erkennung macht der Browser (Google bzw. Apple), das Portal speichert keine Aufnahme (Code: `static/js/sprache.js`).
- **Kundenstimmen (Admin → Zufriedenheit):** Standard aus. Kunden mit 9 oder 10 Punkten und Kommentar können ihn im Kundenportal (Heute) freigeben, du gibst frei, `GET /api/public/kundenstimmen` liefert nur freigegebene Texte. Widerruf löscht den Text sofort (Migration 214, Modul `kundenstimmen.py`).

## Geführter Ablauf am Lead (Dezember 2026, Vertriebsportal)
Der Lead öffnet jetzt im Reiter **Ablauf** mit vier Schritten: 1 Anrufen (Anrufknopf, Daten, „Wie ging der Anruf?“) → 2 Fragen (Gesprächsbogen mit Sprechen-Knopf, Übergabe, Gesprächshilfen) → 3 Termin (freie Zeiten laden von allein) → 4 Abschluss (Zusammenfassung, Dankes-Mail, „Nächster Lead“, „Angebot erstellen“). Erreicht, Hat geantwortet und Rückruf springen zu den Fragen, Termin vereinbart zum Termin; alle anderen Ergebnisse (nicht erreicht, kein Interesse …) beenden den Ablauf wie bisher. Der Schritt bleibt je Lead beim Neuladen erhalten. Zeitleiste, Mails und Verlauf liegen unter **Details & Verlauf**, das Angebot unter **Angebot & Termin** (unverändert). Code: `static/js/leadablauf.js`, Einbau in `vertrieb.js`. Die Admin-Lead-Seite ist noch die alte Ansicht.

- **Vertrag anfordern und IBAN (Vertriebler, Dezember 2026):** Liegt beim Vertriebler noch kein Handelsvertretervertrag, zeigt „Mein Vertrag“ eine Erklärung und den Knopf „Vertrag anfordern“; das Team bekommt Aufgabe und Mail, der Vertrag wird weiter von Hand im Admin gesendet (Vertrieb → Partner). Unter „Mein Konto“ trägt der Vertriebler Kontoinhaber und IBAN selbst ein (Prüfziffer, verschlüsselt, nur gekürzt sichtbar). Admin sieht die IBAN gekürzt, „IBAN anzeigen“ ruft sie voll ab und wird im Protokoll festgehalten. Das Portal zahlt nichts aus. Migration 215.

- **Persönlicher Provisionssatz (Dezember 2026):** Admin → Vertrieb → Vertriebler öffnen → Karte „Persönlicher Provisionssatz“: Jahr 1 (Vertragsmonate 1–12) und Jahr 2 (13–24) in Prozent. Leer = Standardregel unter Preise & Konditionen. Gilt für den Vertriebler am Kunden (bei Setter/Closer-Aufteilung für die gesamte Provision, die dann wie gewohnt geteilt wird) und nur für noch nicht berechnete Monate; bereits berechnete Provisionen bleiben. Ab Monat 25 gilt die Standardregel. Jede Änderung steht im Protokoll. Der Vertriebler sieht seinen Satz unter „Provisionen“. Migration 216.

- **Einarbeitung: Assistent und Stillstand (Dezember 2026):** Nach „Verpflichtung bestätigen“, „Einführung abschließen“ sowie „Leitfaden/Spielregeln gelesen“ springt das Portal von allein zum nächsten offenen Startschritt. Auf „So geht’s“ steht „Früh erledigen: Vertrag und Bankverbindung“, solange beides fehlt. Admin → Vertrieb → Einarbeitung: Auswertung mit „Ohne Fortschritt (Tage)“ und neuem Schritt „Bankverbindung“; Schalter „Aufgabe anlegen, wenn ein Vertriebler mehr als 3 Tage hängt“ (Standard **aus**, nur eine Aufgabe für dich, keine Mail an den Vertriebler, je Vertriebler und Schritt einmal). `install.sh` zeigt den Testlauf-Stand bei GitHub als Hinweis (blockiert nie).

- **Closer-Ablauf (Dezember 2026, Migration 217, `closerablauf.py`, `closerliste.js`):** Übergabe, Termin und Erinnerungen hängen jetzt zusammen. (1) Der Übergabetext wird aus dem Gesprächsbogen vorgeschlagen (`GET /api/vertrieb/leads/{id}/uebergabe-vorschlag`, höchstens 1000 Zeichen, mit Hinweisen „Bogen leer“ und „noch kein Termin“); der Setter prüft und gibt frei. (2) Ein Gespräch gehört dem Closer des Leads (`gespraechstermine.closer_id`): beim Buchen durch den Setter, bei der Übergabe, bei Zuteilung oder Entzug durch den Admin und bei der öffentlichen Buchung. Der Closer bekommt Push, Terminmail mit Kalendereinladung und sieht es unter „Deine nächsten Gespräche“. (3) Auf Heute zeigt die Karte „Als Closer“ neu übergebene Leads mit Wartezeit, Gespräche ohne Ergebnis und die nächsten 14 Tage (`GET /api/vertrieb/closer/uebersicht`). „Gesehen“ wird beim Öffnen des Leads durch den Closer gesetzt. (4) Job `closer_nachfassen`: Übergabe nach 3 Stunden ungesehen und Gespräch 2 Stunden vorbei mit Lead noch auf „Termin“ lösen je eine Push-Meldung aus (8 bis 20 Uhr, jede nur einmal; beim Einspielen werden Bestandsfälle als erledigt markiert). (5) Im Lead hat der Closer einen eigenen Ablauf: Übergabe lesen → Gespräch → Ergebnis → Abschluss; der Setter-Abschluss enthält den Knopf „An Closer übergeben“. Die Übergabe-Funktion bleibt standardmäßig **aus** (berührt die Provisionsaufteilung); die Zuteilung durch den Admin funktioniert unabhängig davon. Test: `t253`.

- **Closer-Kommunikation (Dezember 2026, Nachtrag):** Der Closer bekommt je Anlass eine Meldung und eine eigene Mail „Gespräch für dich: …“ mit Kalendereinladung, Namen des Leads und Link (statt der allgemeinen Team-Mail); beim Buchen nennt die Bestätigung an den Interessenten den Closer, wenn er schon feststeht. Bei der Übergabe kann der Setter **ausdrücklich** ankreuzen, dass der Kunde per Mail erfährt, wer das Gespräch führt (Standard aus, nicht bei abgemeldeten Leads, Eintrag im Verlauf). Hält der Closer ein Ergebnis oder einen Status fest, bekommt der Setter eine Rückmeldung („Rückmeldung vom Closer“). Die beiden Erinnerungen des Jobs `closer_nachfassen` gehen zusätzlich per Mail, wenn der Empfänger kein Push-Gerät eingerichtet hat. Der Endpunkt `POST /api/vertrieb/leads/{id}/uebergabe` liegt jetzt in `routes_leadtermin.py` (URL unverändert). Der Übergabeknopf steht nur noch im Abschluss-Schritt des Setters. Test: `t253` (68 Prüfungen).

- **Closer-Neuverteilung und Feinschliff (Dezember 2026, Migration 218, `routes_closerverteilung.py`, `closerergebnis.js`):** Admin → Einstellungen → „Übergabe an Closer“ → „Automatische Neuverteilung“ (Standard **aus**; entscheidet, wer die Closer-Provision bekommt). Eingeschaltet geht ein Lead mit Gespräch an den nächsten freien Closer, wenn der Closer die Übergabe nicht öffnet (nach 6 Arbeitsstunden, bei Gespräch in unter 24 Stunden nach 2; gezählt wird nur 8 bis 20 Uhr), ablehnt („Kann ich nicht übernehmen“) oder abwesend ist. Auswahl: Closer ohne Überschneidung, nicht abwesend, mit den wenigsten offenen Leads; frühere Closer des Leads sind ausgeschlossen. Ist niemand frei, entsteht eine Aufgabe „Closer gesucht“ und Markentrix wird benachrichtigt. Der Kunde bekommt nur dann eine Korrektur-Mail, wenn er vorher den Namen des alten Closers erfahren hat. Weiter: Abwesenheit (Karte auf Heute, filtert auch die buchbaren Tage), Meldung 10 Minuten vor dem Gespräch, Kurzkarte der Übergabe, vier Ergebnis-Knöpfe, „Kunde war nicht da“ (neuer Buchungslink per Mail), „Kunde sagt Ja“ (Aufgabe für Markentrix), Closer-Leads und Gesprächsspalte in der Leadliste. Test `t254`.

- **Kunde verschiebt selbst, Sperrzeiten, gewichtete Verteilung, Closer-Auswertung (Dezember 2026, Migration 219, `closerzeiten.py`, Test `t255`):** Die Absage-Seite (Link in Bestätigung und Erinnerung) bietet jetzt „Anderen Termin wählen“ und „Termin absagen“. Beim Verschieben sieht der Kunde nur freie Zeiten, in die kein Urlaub und keine Sperrzeit des Closers fällt (frühestens bis 2 Stunden vor dem Termin; danach „bitte anrufen“). Der Termin behält Closer und Link, Erinnerungen laufen neu, Kunde und Closer bekommen eine aktualisierte Einladung, Setter und Closer eine Meldung. Closer tragen feste Sperrzeiten (z. B. Mittagspause) auf „Heute“ in der Karte „Abwesend?“ ein; sie filtern die Terminauswahl, die Buchung und die Neuverteilung. Admin → Einstellungen → „Übergabe an Closer“: „Nach Abschlussquote gewichten“ (Standard **aus**; Last geteilt durch 0,5 plus Quote der letzten 12 Monate, unter 5 entschiedenen Leads neutral 30 %). Admin → Auswertung: Karte „Je Closer“ (90 Tage: übernommen, Gespräche geführt, abgesagt, gewonnen, verloren, Quote, Reaktionszeit, abgegeben). „Was braucht heute mich?“ zeigt zusätzlich „Closer gesucht“, „Abschluss gemeldet“ und Übergaben, die seit über 24 Stunden nicht geöffnet sind.
- **Sicherere Abläufe (Dezember 2026, ohne Migration, Tests `t256`, `t257`, `t258`):** (1) *Eskalation bei ausgeschalteter Verteilung:* Öffnet der Closer eine Übergabe nach der Wartezeit nicht (Einstellung „Stunden“, bei Gespräch in 24 h „Stunden dringend“, nachts zählt nicht), legt der Auto-Lauf einmal die Aufgabe „Übergabe offen: Firma“ für Markentrix an und schickt den Admins eine Meldung. Die Zuteilung bleibt; die Aufgabe wird automatisch erledigt, sobald der Closer den Lead öffnet. Bei eingeschalteter Verteilung geht der Lead wie bisher an den nächsten Closer. (2) *Zuteilung zurücknehmen:* Admin → Lead → Gespräch zeigt „Bisherige Wechsel“ und den Knopf „Zurück an …“ (`GET …/closer-wechsel`, `POST …/closer-zurueck`, nur Admin). Der frühere Closer bekommt Lead und Gespräch wieder, die Wartezeit beginnt neu, er bekommt „Neue Übergabe“, der Verlauf nennt die Rücknahme. (3) *Abmeldung gilt überall:* Für abgemeldete oder gesperrte Leads gehen keine Erinnerungen (24 h/2 h) mehr raus; der Termin bleibt bestehen. Ein Eintrag auf der Sperrliste (E-Mail oder Telefon) sagt kommende Gespräche der Person ab, ohne Mail an sie, mit Verlaufseintrag. (4) *Löschen räumt auf:* Lead löschen (einzeln und Sammelaktion) entfernt auch seine Gesprächstermine und Terminvorschläge, sofern der Lead keinen Kunden hat. (5) „Kunde sagt Ja“ fragt schon vor dem Absenden nach („Markentrix informieren“), daran wurde nichts geändert. `t257` prüft Sperrzeiten, Arbeitsstunden und Terminzeiten an den Zeitumstellungstagen, `t258` die Rechte (Admin, Setter, Closer, ohne Anmeldung, fremde Leads, öffentliche Verschiebe-Seite). Rechtlich offen (Anwalt): Erinnerungsstopp bei Abmeldung und Absage ohne Mail bei Sperrlisten-Eintrag.
- **Admin-Menü „Datenschutz & Recht“ (Dezember 2026, Test `t259`):** Die fünf Einzelpunkte Prüfungen (compliance), Anfragen (dsgvo), Datenpannen, Aufbewahrung und Verzeichnis stehen jetzt als Reiter auf einer Seite `#datenschutz/<bereich>` (Recht „einstellungen“; Aufbewahrung nur mit Recht „finanzen“). Die alten Adressen `#dsgvo`, `#datenpannen` usw. gehen weiter und markieren im Menü „Datenschutz & Recht“. Leere Listen im Admin können einen Knopf für den nächsten Schritt zeigen (`tabelle(…, leer, aktion)`, genutzt bei Kundenliste und Belegen). Im Kundenportal heißt der Punkt „Datenschutz-Anfragen“ jetzt „Auskunft & Löschung (DSGVO)“, damit er nicht mit dem Admin-Punkt verwechselt wird.
- **Bedienung (Dezember 2026, Tests `t260`, `t261`, `t262`):** (1) *Nächster Schritt im Kunden:* Oben im Kunden steht eine Karte mit dem einen wichtigsten Schritt (`GET /api/admin/kunden/{id}/naechster-schritt`; Reihenfolge: überfällige Rechnung, ungelesene Nachricht, Freigabe wartet seit über 3 Tagen, offenes Onboarding, fehlender Datenschutz-Vertrag; sonst „wartet nichts“). (2) *Startseiten:* „Übersicht“ (Überblick, Zahlen, Ampel) und „Mein Tag“ (Liste zum Abarbeiten) verweisen aufeinander; das Cockpit „Was braucht heute mich?“ steht auf beiden. (3) *Angebote:* Im Lead führt „Alle Angebote ansehen“ zur gemeinsamen Liste „Angebote & Rechnungen“ (Leads und Kunden). (4) *Rückgängig:* Nach „Aufgabe erledigt“ (Mein Tag und Cockpit) gibt es 10 Sekunden lang „Rückgängig“ (öffnet die Aufgabe wieder). (5) *Handy:* `t262` misst im Vertrieb (390 px) die Tippflächen; es gibt keine Knöpfe unter 36 px Höhe. Ohne Änderung vorhanden und hier nur festgehalten: Dunkelmodus und „Bequem“ (Schriftgröße), einfaches Menü mit „Alle Bereiche anzeigen“, einklappbare Einstellungen, Nutzungsmessung, Schnell-Anlegen mit Ort aus der Vorwahl.
- **Onboarding-Erinnerung nutzt den echten Stand (Dezember 2026, ohne Migration, Test `t263`):** Was das System selbst erkennt (Zugang, Website live, Domain erfasst, DNS ok, Rechnung, Angebot, Wissen, AVV, Briefing), galt in der Oberfläche als erledigt, in Jobs und SQL aber nur das gespeicherte Häkchen. Folge: Anadolu Market bekam den Mailentwurf „Domain auf unseren Server umstellen“, obwohl die Domain schon lief. Jetzt gleicht `onboarding.abgleichen()` zu Beginn von `jobs.aufgaben_automatisch` die Häkchen mit dem erkannten Stand ab; Erinnerungsmail, Liste „Heute“ und Karte „Nächster Schritt“ lesen über `onboarding.offene()`. Ein bereits erzeugter Entwurf in der Mail-Freigabe wird nicht automatisch zurückgezogen: im Zweifel „Verwerfen“.
- **App-Gefühl, Teil 2 (Dezember 2026, Test `t264`):** (1) *Weiche Seitenwechsel* am Handy (bis 900 px): tiefer hinein gleitet die Seite von rechts herein, zurück von links, sonst blendet sie weich über (`seitenWechsel()` in `common.js`, Animation in `portal.css`). Aus bei „Bewegung reduzieren“, am Rechner und beim ersten Aufbau. (2) *Display bleibt an:* Läuft der Anruf-Modus und ist ein Lead offen, geht der Bildschirm nicht aus (Wake Lock; nur wo der Browser es kann, sonst wie bisher). (3) *Kontaktmenü:* Lang drücken auf eine Telefonnummer öffnet Anrufen, WhatsApp und Kopieren, auf eine Mail-Adresse Schreiben und Kopieren. Normales Tippen bleibt unverändert (wichtig für den Anruf-Modus).
- **Gesten-Hilfe (Dezember 2026, Test `t265`):** Am Handy öffnet sich einmal pro Gerät eine kurze Übersicht „Gesten und Tipps“ (Runterziehen, Lang drücken, Wischen, Telefonnummer lang drücken, Fenster wegziehen, Rand-Wisch zurück). Danach jederzeit über Menü → „Gesten“. In automatisierten Browsern öffnet sie sich nie von selbst (außer `localStorage mk-gesten-auto=1`, nur für Tests). Plus-Knopf (`fab`) und einrastende Pipeline-Spalten gab es schon.
- **App-Optik am Handy (Dezember 2026, Tests `t267`, angepasst `t87`):** Bis 900 px Breite ersetzt eine schmale, angeheftete Kopfzeile (52 px, `mobilkopf.js`) das große Logo-Band: Bildmarke oder Zurück-Pfeil, Seitentitel, „?“-Hilfe, Glocke (Admin zusätzlich Suche). Namenszeile, Hilfe-Suchfeld und die Startkarte „Dein Start“ (nur noch auf der Startseite) sind am Handy ausgeblendet, die Namenszeile bleibt für Screenreader als Überschrift erhalten. Überschriften, die den Seitentitel wiederholen, entfallen. Alle Symbole in Leiste, Kopfzeile und Anruf-Knopf sind einheitliche Linien-Symbole (`symbole.js`). Listenzeilen in Karten sind flache Zeilen mit Trennlinie. Lead (Vertrieb): Name, ein großer Anruf-Knopf, drei gleich breite Werkzeuge, Status darunter. Statusleiste der App-Seiten ist dunkelblau wie die Kopfzeile (`theme-color`, iPhone: `black-translucent`). **Offline:** ohne Netz zeigt die App eine eigene Hinweisseite (`offline.html`) statt der Browser-Fehlerseite. Bugfix: Ein Artikel aus dem „?“-Hilfefenster öffnete sich am Handy und wurde sofort wieder geschlossen (Zurück-Verlauf), jetzt mit kurzer Verzögerung.

### App-Optik Teil 4: Admin-Lead mit Ablauf, Kundenübersicht
- Admin-Lead (Handy und Desktop): Reiter „Ablauf“ mit denselben Schritten wie beim Setter: 1 Anrufen, 2 Fragen, 3 Termin, 4 Abschluss. Der Reiter „Details & Verlauf“ bündelt Zeitleiste, Mails, Website-Check und Verlauf. Nach „erreicht“ springt der Ablauf zu den Fragen.
- Kunde (Admin): Übersichtskarte unter „Nächster Schritt“ (Ansprechpartner mit Anrufen/E-Mail, Paket, Domain, Vertriebler, Module, Buchungen, Zugänge). Abschnitte am Handy als Chip-Leiste mit Linien-Symbolen.
- Firmenname steht am Handy wieder über Lead und Kunde. Schrittleiste hat Namen für Screenreader (axe-Fehler behoben, galt auch für den Setter). Test t269.

### App-Optik Teil 5: Ablauf schlanker (Setter und Admin)
- Gesprächsbogen: eine Frage pro Bildschirm mit Punkten 1 bis 6 und C (Übergabe an den Closer), Zahlenfelder kompakt, Nachfrage zum Aufklappen, Autospeichern auch beim Weiterklicken.
- Terminbuchung: Zustimmung als eigene Zeile, Tag wählen, Uhrzeit antippen. Buchungslink unter „Anderer Weg“. Behoben: Anzeige „[object HTMLDivElement]“ (Liste wurde als Text eingesetzt).
- Fragen-Schritt: Vorwissen/Übergabe zugeklappt. Zusammenfassung: Entwurf zum Aufklappen. Details & Verlauf am Handy als aufklappbare Abschnitte. Ablauf am Desktop max. 860 px breit. Test t270 (Setter), t269 (Admin).

### App-Optik Teil 6: nur noch zwei Ebenen, weniger Knöpfe, keine Emojis
- Lead-Seite (Setter, Closer, Admin): keine Reiter mehr. Oben der Ablauf 1 bis 4, darunter „Angebot“ und „Details“ als einzeilige, zugeklappte Abschnitte. Ein Anrufen-Knopf pro Seite (oben). Daten zugeklappt („Daten ansehen oder ergänzen“). Wiedervorlage erscheint erst nach der Ergebniswahl. Status (und im Admin Temperatur) liegt unter „Mehr“, weil er sich nach jedem Anruf von selbst ändert.
- Admin-Kunde: vier Reiter Übersicht, Einrichtung, Abrechnung, Verlauf (Zuordnung der Karten nach Überschrift in `kundenReiter`, `admin/kunden.js`). Kopf, nächster Schritt und Übersichtskarte bleiben immer sichtbar. Der gewählte Reiter bleibt pro Kunde erhalten.
- Vertrieb „Heute anrufen“: der nächste Lead mit großem „Anrufen“, weitere Aktionen (Termin, Kein Interesse, Angebot) unter „Mehr“; die Listen darunter sind aufklappbare Abschnitte.
- Emojis ersetzt: Admin-Seitenmenü am Desktop zeigt Liniensymbole (`navSymbol`), Knöpfe „Ansehen als …“, Temperaturen (Cold/Warm/HOT als Text), Sprachknopf, Hinweise. Test t271.
- Pflichtfragen vor dem Termin (nur Setter): Verlust, Wert, Entscheidung. Ohne diese drei Antworten lehnt `POST /api/vertrieb/leads/{id}/termin` mit 400 ab; im Termin-Schritt steht statt der Zeiten ein Hinweis mit Knopf „Zu den Fragen“. Auflockerung bei Wert: eine Zahl (z. B. Auftragswert) reicht. Auffindbarkeit, Ablauf und Ziel sind freiwillig. Closer und „Setter+Closer in einer Person“ sind nicht gesperrt. Quelle: `PFLICHT` in `app/gespraechsbogen.py`. Test t272.

### Shop: Bestand und Lieferzeit je Artikel (Migration 220)
- Je Artikel: Bestand (leer = unbegrenzt, 0 = ausverkauft) und eigene Lieferzeit (leer = Lieferzeit aus den Shop-Einstellungen). Im Kundenportal beim Artikel einzutragen; die Liste zeigt „ausverkauft“ bzw. „Bestand n“.
- Website-API `/api/produkte`: neue Felder `bestand`, `verfuegbar`, `lieferzeit`. Ausverkaufte Artikel bleiben in der Liste. Die Website muss „ausverkauft“ anzeigen und den Bestellknopf sperren, sonst lehnt das Portal die Bestellung mit 422 ab.
- Bestellung zählt den Bestand herunter (Zeile gesperrt, mehrere Positionen desselben Artikels zählen zusammen). Storno bucht zurück, ein zweites Storno nicht. Keine Reservierung für unbezahlte Bestellungen. Tests t125 und t126.

### Shop-Ausbau (Migration 221)
- **Varianten** (Tabelle `shop_varianten`): je Artikel Name, optional eigener Preis (leer = Artikelpreis), optional eigener Bestand. Beim Artikel im Kundenportal pflegbar; `ProduktIn.varianten` ersetzt die Liste (Einträge mit `id` werden geändert, fehlende gelöscht). Bestellungen speichern `variante_id`/`variante_name` je Position, Storno bucht den Bestand der Variante zurück.
- **Aktionspreis**: `aktion_preis_cent`, `aktion_bis`, optional `aktion_vorher_cent` (Streichpreis, vom Betrieb eingetragen). Der Preis an der Kasse wird immer aus der Datenbank berechnet (`shop.preis_cent`).
- **Bestandswarnung**: `shop_einstellungen.bestand_warnung` (leer = aus). Meldung an den Inhaber, wenn eine Bestellung den Bestand auf die Grenze oder darunter bringt (nur einmal beim Überschreiten).
- **Auto-Storno**: `shop_einstellungen.autostorno_tage` (leer = aus). Täglich ab 8 Uhr (`jobs.shop_autostorno` → `routes_shop.autostorno_lauf`): unbezahlte PayPal-Bestellungen im Status eingegangen/bestätigt werden storniert; Bestand, Gutschein und Rabattcode werden über `_storno_zurueck` zurückgebucht, die Kundschaft bekommt eine Mail.
- **Rechnung durch den Betrieb** (`routes_shoprechnung.py`, Standard aus): Angaben unter Shop → Rechnungen; `POST /bestellungen/{id}/rechnung` vergibt einmalig die Nummer (`RE-JJJJ-NNNN`, je Betrieb und Jahr), `GET …/rechnung.pdf`, `POST …/rechnung-senden`. Kleinunternehmer-Hinweis oder enthaltene Umsatzsteuer (Preise sind Endpreise). Rechtliche Prüfung: `docs/ANWALT-CHECKLISTE.md`.
- **Kopieren** (`POST /produkte/{id}/kopie`, Entwurf ohne Bilder) und **Import** (`POST /produkte-import`, Text mit Semikolon oder Tab; `?pruefen=true` prüft nur; alles als Entwurf, höchstens 200 Zeilen).

## Galerie für Kunden-Websites (Migration 222, Modul „galerie“)
- Tabellen `galerie_einstellungen` und `galerie_eintraege` (Foto bzw. Video als `bytea`, Miniatur/Standbild, Titel, Beschreibung, Album, Reihenfolge, sichtbar ja/nein) mit Row-Level-Security; beide stehen in der Löschliste des Offboardings.
- Öffentlich über die Kundendomain: `GET /api/galerie`, `/api/galerie/medien/{id}.webp|.mp4|.webm` und `-vorschau.webp`; Videos mit Range-Anfragen (206). Details und Einbau-Baustein: `docs/WEBSITE-API.md` (Abschnitt „Galerie“), `docs/bausteine/galerie.js`.
- Kundenportal: Menü „Galerie“ (Mein Betrieb, nur Inhaber): mehrere Dateien auf einmal hochladen, Album, Titel, Beschreibung, Reihenfolge per Pfeil, Ausblenden, Löschen, Galerie ein/aus. Der Browser verkleinert Fotos (WebP, 1600 px, mit Miniatur) und erzeugt das Standbild der Videos.
- Grenzen: Foto 800 KB, Video 50 MB (MP4 oder WebM), 200 Einträge und 1 GB je Kunde. Das Upload-Limit der Web-Schicht (Caddy) darf nicht unter 52 MB liegen.
- Inbetriebnahme je Kunde: Admin → Kunde → Module „Galerie“ einschalten; Kunde lädt hoch und schaltet unter „Einstellungen“ die Galerie ein; die Website bekommt `galerie.html` mit dem Baustein.
- Tests: `t273` (API, Rechte, Range, Mandantentrennung), `t274` (Oberfläche mit echtem Upload, 390/1280 px, dunkel, Barrierefreiheit).
- Alben (Migration 223): Tabelle `galerie_alben` (in der Löschliste), Verwaltung unter Galerie → Alben mit Branchenvorlagen; Tests in `t273`/`t274`.

## E-Mail-Postfach der Kunden (seit 23.12.2026)
Mails an die Kundschaft eines Betriebs (Terminbestätigungen, Eingangsbestätigungen, Bestell- und Rechnungsmails, Gutscheine, Testmail) gehen nur über das eigene Postfach des Betriebs (Kundenportal → „Mein E-Mail-Postfach“, E-Mail-Adresse und Passwort, Server und Port werden erkannt). Ohne Postfach oder bei Ausfall verschickt das Portal an Dritte nichts, der Grund steht im Protokoll („Kommen die Mails an?“). Nur interne Mails an den Betrieb selbst (neue Anfrage, neuer Termin) laufen ersatzweise als „Markentrix-Portal“-Mail. Das Postfach ist ein Onboarding-Schritt und wird automatisch abgehakt. In der Testumgebung (SITE_LOKAL_ERLAUBT) bleibt der Ersatzversand erlaubt, damit ältere Tests laufen.
