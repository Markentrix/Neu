# Agentursystem A01–A10: Überblick, Einführung, Grenzen

Stand: Branch `agentursystem`, Migration `238_agentursystem.sql`. Alles baut auf vorhandenen Tabellen auf; es gibt keine zweite Kundenakte, keine zweite Aufgabenverwaltung und keine neue Statuswelt.

## Was es gibt
| A | Funktion | Endpunkte (Admin, `/api/admin/…`) | Tabellen |
|---|---|---|---|
| A01 | Auftragsakte als Sicht auf vorhandene Daten mit Quellenkarte und Hinweisen auf fehlende/widersprüchliche Verknüpfungen | `GET kunden/{id}/auftragsakte` | keine eigene (liest kunden, leads, belege, buchungen, aufgaben, kundenfreigaben …) |
| A02 | Verbindlicher Leistungsumfang je Buchung, Änderungsprozess (Zusatz, Änderung, Beendigung) mit Auswirkung, Kundenbestätigung oder schriftlichem Nachweis, Versionen | `…/umfang`, `…/buchungen/{b}/umfang/*`, `…/aenderungen/*` | `buchung_umfang`, `buchung_umfang_staende`, `buchung_aenderungen` |
| A03 | Aufgabenvorlagen je Leistungsart, einmal je Vorgang, Vorlagen ohne Prüfung als „Entwurf“ gekennzeichnet | `…/buchungen/{b}/aufgaben-erzeugen`, `GET/PUT leistungsvorlagen` | `leistung_vorlagen`, `aufgaben` (+`buchung_id`, `vorlage_status`) |
| A04 | Umsetzungsübergabe Vertrieb → Umsetzung, Projektverantwortlicher, Übernahme/Vertretung, Rückfragen mit sichtbarem Empfänger | `…/umsetzung/*`, Vertrieb: `/api/vertrieb/rueckfragen` | `umsetzungsuebergaben`, `umsetzung_rueckfragen` |
| A05 | Blockaden als Live-Abfrage (Zuständiger, nächste Aktion, Dringlichkeit) | `GET blockaden` | keine (Live-Abfrage, keine Aufgabenflut) |
| A06 | Kundenfreigaben an Version und Inhaltsstand gebunden (`stand_hash`, 409 bei Abweichung) | bestehende Freigabe-Endpunkte (Feld `stand_hash`) | `kundenfreigaben` (+`stand_hash`, `freigegebener_stand`) |
| A07 | Qualitätsprüfung je Leistungsart: automatische Hinweise und menschliche Kontrolle, Ausnahme nur voller Admin mit Begründung | `…/qualitaet*` | `qualitaetspruefungen` |
| A08 | Geldarten getrennt (Rechnungsbetrag, Zahlungseingang, offene Forderung, Kosten für Kunden, eigene Kosten, Provisionen) | `GET geldarten` (Recht „Finanzen“) | keine |
| A09 | Zugänge/Domains/Konten: Eigentümer, Berechtigung, Kostenträger, Vorgehen bei Vertragsende; nur Metadaten und Verweis auf sichere Ablage | `…/zugaenge*` | `kunden_zugaenge` |
| A10 | Vertragsende je Leistung oder ganz: Prüfung, nur betroffene Abläufe stoppen, Nachweise bleiben | `…/vertragsende-pruefung`, `…/buchungen/{b}/beenden` | `buchungen` (+`beendet_grund`, `beendet_am`) |

## Bewusste Grenzen (nichts erfunden)
- Preise, Provisionen und Vertragsbedingungen werden von keinem dieser Module geändert. Änderungen erfassen Preise nur als Vermerk.
- Bestandskunden: fehlender Umfang erscheint als „fehlt/prüfbedürftig“ und wird nie automatisch „bestätigt“. Eigentum/Berechtigung/Kosten bleiben „unbekannt“.
- Aufgabenvorlagen sind Entwürfe und erzeugen Aufgaben mit Vermerk „Vorlage ungeprüft“, bis ein Verantwortlicher die Vorlage bestätigt. Für Personal Branding und Lead-Leistungen gibt es keine Vorlage, weil dafür keine belegte Grundlage im Katalog steht.
- Qualitätsprüfung ist keine rechtliche oder fachliche Zertifizierung. Einwilligung/Tracking prüft der Anwalt.
- Abwesenheit ist nur für Closer/Setter (`vertriebspartner.abwesend_*`) modelliert. Vertretung bei Admins läuft über „Umsetzung übernehmen/zuweisen“.
- Geldarten: Honorar/Werbebudget/Fremdkosten nur dort, wo eine Rechnungsposition das Feld `geldart` trägt; der Rest ist „nicht zuordenbar“. Keine Liquiditätsprognose.
- Zugänge: Eingaben, die nach Passwort/Token aussehen, werden abgewiesen; Kunden sehen diese Daten nie.

## Einführung
1. `git pull origin agentursystem` (nach Freigabe in `server-paket` mergen), dann wie üblich `sudo bash install.sh`, `sudo mkctl selbsttest`. Die Migration 238 läuft mit `mkctl migrate`/`install.sh`; sie ändert keine vorhandenen Daten.
2. Aufgabenvorlagen unter Einstellungen prüfen und bestätigen (`PUT /api/admin/leistungsvorlagen/{kategorie}/{schluessel}`), sonst bleiben erzeugte Aufgaben als „Vorlage ungeprüft“ markiert.
3. Für Bestandskunden: in der Kundenakte pro Leistung „Umfang“ öffnen → „Aus Angebot/Katalog vorschlagen“ → prüfen → bestätigen.
4. Der Tagesjob `auftragsumfang.lauf` erzeugt Leistungsaufgaben für aktive Leistungen (idempotent); er läuft mit dem täglichen Umfragejob.

## Prüfungen vor/nach dem Deployment (nur Lesen)
```
select count(*) from buchung_umfang where bestaetigt_am is null;      -- unbestätigte Umfänge
select count(*) from buchungen b where b.status in ('beauftragt','in_einrichtung','aktiv') and not exists (select 1 from buchung_umfang u where u.buchung_id=b.id);
select count(*) from aufgaben where vorlage_status='entwurf' and status='offen';
select count(*) from kunden_zugaenge where bei_vertragsende='unklar';
```
Tests: `t312` (Hauptablauf), `t313` (Freigabestand, Rechte, Parallelität mit echter PostgreSQL), `t314` (Unterbrechung, Vertretung, Lead→Kunde, Bestandsschutz), `t315` (Browser-Emulation 320–1440 px, Volladmin und eingeschränkter Admin).
