# Prüfung V5 und AGB § 9a: Befund → Status (28.12.2026)

Grundlage: „Markentrix_Pruefung_V5_AGB_9a_2026-12-28.md“. Nichts veröffentlicht; Ergebnis ist ein neues ZIP. Preise, Zahlungsquoten, Design und Leistungsumfang unverändert. Keine Fristen und Geschäftskonditionen erfunden; Offenes steht als **OFFEN** hier und im Prüfauftrag, nicht auf der Seite. Der AGB-Text ist ein **Entwurf zur juristischen Prüfung**, keine Zusage rechtlicher Sicherheit.

| Nr. | Befund | Status | Was geändert wurde / Begründung | Tatsächlich durchgeführter Test |
|---|---|---|---|---|
| 1 | § 9a Abs. 3: „als bereitgestellt“ und „Vergütung unberührt“ pauschal | **BEHOBEN (Entwurf), juristisch OFFEN** | Abs. 3 neu gefasst: Nichtveröffentlichung und kein Nachholen bleiben (Entscheidung Christian). Vergütung nur für bis zur Frist **erbrachte** Leistung (Erstellung bereitgestellter Beiträge); für nicht mehr ausgeführte Leistungen gesetzliche Regeln mit Anrechnung ersparter Aufwendungen und anderweitigen Erwerbs. „Bereitgestellt“ heißt: vollständiger Inhalt einsehbar, ein bloßer Themen- oder Terminplan genügt nicht. Ausnahmen: unvollständig/nicht prüfbar bereitgestellt, Frist verkürzt, Hinweis unterlassen, rechtzeitig verlangte Korrektur nicht ausgeführt. Teilfreigaben: freigegebene Beiträge werden veröffentlicht. Keine Vertragsstrafe, keine automatische Abnahme. | Gate `qa.py` 0 Fehler; Fallprüfung der fünf Abnahmefälle am Text (Tabelle unten); keine rechtliche Prüfung. |
| 2 | § 9a Abs. 2: Ablauf, Fristberechnung, Korrekturen | **BEHOBEN (Text), Geschäftsentscheidungen OFFEN** | Abs. 2: Übermittlung in Textform mit Datum, Frist und Folge; Freigabe bis sieben Tage vor Monatsbeginn, frühestens nach angemessener Prüfzeit ab Zugang des vollständigen Plans (Angebot kann sie bestimmen); Teilfreigaben möglich; rechtzeitig verlangte Korrektur verlängert die Frist für den Beitrag; erster Monat und Blog nach Angebot. | wie Nr. 1 |
| 3 | § 9a Abs. 4: Freigabe ≠ Vertragsgemäßheit | **BEHOBEN** | Satz „gilt als vertragsgemäß“ gestrichen; neu wie vorgeschlagen: redaktionelle Freigabe erlaubt die Veröffentlichung, ersetzt eine erforderliche Abnahme nicht, Mängelrechte bleiben. | wie Nr. 1 |
| 4 | Kurztexte strenger als AGB; Einwilligung pauschal | **BEHOBEN** | Preisseite und Leistungsseite (`social-stufen*.html`): „Wir veröffentlichen Beiträge erst nach Ihrer Freigabe … Folgen einer ausbleibenden Freigabe richten sich nach dem Angebot und § 9a unserer AGB“ (Link). Bildrechte: „an von Ihnen gelieferten Fotos die erforderlichen Rechte … abgebildete Personen, soweit erforderlich“. AGB Abs. 5: ausdrückliche Ausnahme für von Markentrix selbst beschafftes oder erstelltes Material. | Gate (Karten identisch, Fragmentlink), axe 91 Seiten, Sichtprüfung 390 px. |
| 5 | Zahlungsangaben widersprüchlich (Auftrag/Livegang/Abnahme) | **BEHOBEN (Wortlaut), Zahlungsmodell bestätigt** | Einziger Ausreißer war Schritt 4 der Preisseite („Livegang … 50 % fällig“); jetzt „Livegang nach Ihrer Freigabe, die weiteren 50 % werden bei Abnahme fällig“, wie Preisübersicht, FAQ, Prozess, Leistungsumfang und AGB § 8. Quoten und Beträge unverändert. AGB § 8 Abs. 2: Teilbetrag bei Auftragserteilung ist, wenn im Angebot vereinbart, eine **ausdrücklich vereinbarte Anzahlung** (kein Abschlag nach § 632a BGB), angerechnet auf die Schlussvergütung. | Textsuche über `src` und `llms.txt` (alle Stellen „Auftrag/Abnahme/Livegang“), Gate. |
| 6 | Community-Management: Arbeitstage, Plattformen, Eskalation, Rechte | **TEILWEISE BEHOBEN, Rest OFFEN** | „werktags“ durch „an Arbeitstagen“ (AGB § 7 Abs. 1) auf Karten, FAQ, Leistungsseite und `llms.txt` vereinheitlicht. OFFEN: Feiertage am Sitz des Kunden oder von Markentrix, konkrete Plattformen und Bewertungsprofile im Angebot, interner Eskalationskontakt und Vertretungsbefugnis, benötigte Nutzungsrechte am Kundenmaterial. | Textsuche, Gate. |
| 7 | Bestandskunden: neue Fassung nicht allein durch Upload | **OFFEN (Prozess)** | Keine Seitenänderung nötig. Neue Verträge: Fassung vom 28.12.2026 vor Vertragsschluss zugänglich machen und im Angebot nennen. Bestehende Verträge: Änderungsvereinbarung bzw. wirksame Grundlage prüfen (§ 311 Abs. 1 BGB). | – |
| 8 | Aufräumroutine löscht globale Stundendatei der Messung | **BEHOBEN** | `check.php` und `messung.php`: je Dateityp eigene Aufbewahrung, IP-Zähler 10 Minuten (+60 s), globale Stundendatei 60 Minuten (+60 s). | `tools/tests/website-check-backend.py` mit isoliertem Temp-Verzeichnis: 20 Minuten alte globale Datei bleibt, alte IP-Zähler verschwinden, nach 3.700 s wird die globale Datei entfernt. Gegenprobe: Der **alte** Code (HEAD) besteht diesen Test nicht. |
| 9 | Widersprüchliche Cache-Header falsch positiv | **BEHOBEN** | Vorrang: `no-store` vor `no-cache`/0 Sekunden vor Speicherdauer; `immutable` zählt nur ohne no-store/no-cache und mit mindestens einer Stunde Speicherzeit. Zähler und Texte entsprechend. | Backend-Test mit sechs Testdateien: no-store+max-age, no-cache+max-age, max-age=0+ETag, immutable+no-cache → Warnung mit richtigen Zählern; immutable+1 Jahr und 30 Tage → „lange zwischengespeichert“. Gegenprobe mit altem Code: Test schlägt fehl. |

## Die fünf Abnahmefälle nach dem neuen Text (§ 9a Abs. 2 bis 4)
| Fall | Folge |
|---|---|
| Fertiger, mangelfreier Inhalt bereitgestellt, Kunde schweigt | Nicht veröffentlicht, kein Nachholen; Vergütung für die Erstellung bleibt, für nicht mehr ausgeführte Leistungen gesetzliche Regeln mit Anrechnung |
| Korrektur rechtzeitig verlangt | Frist für den Beitrag verlängert bis zur Prüfung der korrigierten Fassung; wird sie nicht ausgeführt, tritt der Verfall nicht ein |
| Markentrix liefert zu spät | Prüfzeit läuft erst ab Zugang des vollständigen Plans; bei verkürzter Frist tritt der Verfall nicht ein |
| Nur Themen- oder Terminplan vorhanden | Gilt nicht als bereitgestellt, der Verfall tritt nicht ein (OFFEN: Ablauf, wann ausgearbeitete Beiträge geliefert werden) |
| Einzelne Beiträge freigegeben | Diese werden veröffentlicht; die Folge gilt nur für die übrigen |

## Bereits erledigt, beibehalten (aus der Prüfung)
Zählweise 30 Inhalte, YouTube nur mit Videos, zwei Korrekturschleifen, Freistellung nach § 6 Abs. 3 (Grenzen unverändert), Community-Management-Rahmen, Messfehler getrennt, URL-Auflösung, Formulare je Formular, Ablaufzeit ab Erstellung. **BEREITS ERLEDIGT**, in dieser Runde nur gegengeprüft (Backend-Test grün).

## Geschäftsentscheidungen vom 28.12.2026 (Christian, einzeln beantwortet) und Umsetzung
| Nr. | Entscheidung | Umsetzung |
|---|---|---|
| 1 | Plan 14 Tage vor Monatsbeginn, Freigabe bis 7 Tage vorher (7 Tage Prüfzeit) | AGB § 9a Abs. 2; Social-Karten (Preis- und Leistungsseite). Verspätete Übermittlung verlängert die Frist, sodass mindestens sieben Tage Prüfzeit bleiben |
| 2 | Erster Plan: verkürzte Frist am Start | AGB § 9a Abs. 2: Angebot kann kürzere Vorlauf- und Freigabefrist festlegen und nennt Zeitraum und Frist |
| 3 | Blogfreigabe wie Social (7 Tage vor Monatsbeginn) | AGB § 9a Abs. 3: Blogbeiträge „mit derselben Freigabefrist“ |
| 4 | Dauerhafte Nichtmitwirkung: Leistung läuft ohne Pause weiter | AGB § 9a Abs. 8 neu; Rechte nach § 6 und § 9 unberührt |
| 5 | Ohne Freigabe entfallen nur die Beiträge; Community-Management, Kurzbericht, Plan für den Folgemonat laufen weiter | AGB § 9a Abs. 3 |
| 6 | Feiertage am Sitz von Markentrix | AGB § 9a Abs. 6 (Montag bis Freitag ohne gesetzliche Feiertage am Sitz, Celle, Niedersachsen); Karten: „ohne gesetzliche Feiertage in Niedersachsen“ |
| 7 | Bewertungsprofile nur die im Angebot genannten | AGB § 9a Abs. 6; Karten, FAQ, Leistungsseite, `llms.txt` |
| 8 | Eskalation bei Beschwerden, Rechtsfragen, Krisen: Christian Wien persönlich | AGB § 9a Abs. 6 („entscheidet der Inhaber von Markentrix“); nicht auf den Angebotsseiten |
| 9 | Bestandskunden erhalten die neuen AGB im Portal | **Portal-Code nicht verfügbar**, keine Seitenänderung. OFFEN: Zustimmungsmechanismus (z. B. Bestätigung im Portal mit Zeitstempel) und ob Bereitstellung allein eine Vertragsänderung bewirkt (§ 311 Abs. 1 BGB, juristisch klären) |

Tests dazu: Gate `qa.py` 0 Fehler, `keyword_check`, axe, Masterclass, Sichtprüfung 390 px (siehe PRUEFBERICHT-Nachtrag).

## OFFEN
Juristische Prüfung von § 8 Abs. 2 (Anzahlung) und § 9a (insbesondere Abs. 3 Vergütungsfolge, Abs. 8); Portal: Bereitstellung der AGB und Zustimmung der Bestandskunden (Portal-Auftrag nötig); konkrete Videos und Plattformen im Angebot; Betreuungspause ist laut Entscheidung 4 nicht vorgesehen. Zahlungsmodell 50 % bei Auftrag als Anzahlung, 50 % bei Abnahme: bestätigt.

## Nicht geprüft
Rechtliche Wirksamkeit; Live-Betrieb; echte Formular- oder Buchungsabläufe; Server-Cron für Löschung ohne Zugriffe; Ranking.
