# Funktions- und Rollenübersicht (Stand UX-Überarbeitung, Branch `ux-ueberarbeitung`)

Zweck: Nachweis, dass beim Umbau der Menüs keine Funktion verloren geht. Seiten-IDs und Adressen (`#id`) bleiben unverändert; nur Gruppierung und Beschriftung der Menüs ändern sich.

## Kundenportal (`js/kunde/kern.js`, SEITEN und GRUPPEN)
Rollen: Inhaber (alles), Büro (Belege, Ablage plus Büro-Seiten), Empfang (nur Empfang-Seiten). Module blenden Seiten aus (`ki_chat`, `anfragen_termine`, `website`, `shop`, `galerie`, …).

| Neuer Bereich | Seiten (unverändert erreichbar) |
|---|---|
| Start | heute, willkommen („So geht’s“), uebersicht (Mein Monat), briefing, status |
| Anfragen & Termine | anfragen, termine, kalender, stamm, bewertungen, anrufe, kontakte, dokumente |
| Zusammenarbeit | nachrichten, freigaben (Zur Prüfung), unterlagen, berichte, auswertung, beratung, assistent, wissen |
| Meine Website | website, einrichten, mailpostfach, dienste, shop, galerie, aktuelles, wochenangebote, werbung, automationen |
| Rechnungen & Konto | belege, ablage, avv, betroffene, vertraege, team, pakete, hilfe, einstellungen |

Erhalten bleiben: Onboarding beim ersten Login (Erste-Woche-Karte, Einrichtungs-Assistent, Onboarding-Schritte inkl. Postfach), Freigaben mit Bestätigung, Abnahmen, Datenschutz-Vertrag, Rollen- und Modulprüfung (`sichtbar()`), serverseitige Rechte unverändert.

## Vertriebsportal (`js/vertrieb.js`)
Gruppen: Mein Tag (heute, leads, pipeline, angebote), Zahlen & Lernen (uebersicht, leitfaden, spielregeln, verpflichtung, uebung), Kunden & Geld (kunden, provisionen, vertrag, rechnungen, konto, willkommen). Einsteiger sehen ein vereinfachtes Menü (`einfachesMenue`); Setter und Closer haben unterschiedliche feste Tabs. Verschwiegenheit, Spielregeln und Übungsmodus bleiben Pflicht vor Freischaltung.

## Adminportal (`js/admin/kern.js`, NAV und NAV_GRUPPEN)
Gruppen: Täglich, Kunden, Vertrieb, Geld, Recht, System. „Datenschutz & Recht“ (`datenschutz`) wird in `admin/datenschutz.js` an NAV angehängt; compliance, dsgvo, datenpannen, aufbewahrung und verzeichnis sind Reiter darunter und über die alten Adressen weiter erreichbar (Prüfung vom 30.12.2026: kein Fehler).

## Nicht geändert
Preise, Provisionsregeln, Vertragsinhalte, Berechnungen, serverseitige Berechtigungen, Datenbank.
