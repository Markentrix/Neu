# Modulkarte des Portals

Wird von `tools/struktur.py --karte` erzeugt. **Nicht von Hand ändern.** Die Gruppen stehen in `tools/struktur_gruppen.json`.
Schichten: 1 Grundlagen, 2 Fachlogik, 3 Routen, 4 Start. Ein Modul darf beim Laden nur Module aus gleicher oder niedrigerer Schicht importieren. Verzögerte Importe in Funktionen sind erlaubt.

## Grundlagen (`kern`)

Datenbank, Sicherheit, Einstellungen, Mail, PDF, Dateien, KI und Push. Von allen anderen Bereichen genutzt, nutzt selbst keinen Fachbereich.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `__init__` | 1 | 0 | – |
| `agb` | 1 | 35 | `angebotsseiten`, `belege`, `mailer`, `routes_agb` und 2 weitere |
| `alarme` | 1 | 24 | `cli`, `fehlerhilfe`, `jobs` |
| `betrieb` | 1 | 29 | `cli`, `jobs`, `ki`, `mailer` und 2 weitere |
| `config` | 1 | 33 | `angebotserinnerung`, `angebotsfluss`, `aufgabendetail`, `closerablauf` und 66 weitere |
| `dateien` | 1 | 94 | `routes_freigabelink`, `routes_zusammenarbeit` |
| `db` | 1 | 34 | `abhaengigkeiten`, `abo`, `agb`, `angebotserinnerung` und 306 weitere |
| `einstellungen` | 1 | 54 | `angebotserinnerung`, `bankverbindung`, `cli`, `closeruebergabe` und 79 weitere |
| `fehlerhilfe` | 1 | 143 | `jobs`, `main`, `routes_system`, `sitedienste` und 1 weitere |
| `ki` | 1 | 465 | `routes_admin`, `routes_angebotsinhalte`, `routes_ausgaben`, `routes_einstellungen` und 6 weitere |
| `loginlog` | 1 | 92 | `jobs`, `routes_auth`, `routes_loginlink`, `routes_loginprotokoll` und 3 weitere |
| `mailer` | 1 | 603 | `abo`, `angebotserinnerung`, `angebotsfluss`, `bankverbindung` und 61 weitere |
| `mailfreigabe` | 1 | 175 | `abo`, `angebotserinnerung`, `jobs`, `jobs_vertrieb` und 5 weitere |
| `mailqualitaet` | 1 | 61 | `mailer`, `routes_mailqualitaet` |
| `mailvorlage` | 1 | 309 | `mailer`, `routes_sitedienste`, `sitedienste`, `t95.py` |
| `passwortliste` | 1 | 26 | `security` |
| `pdf` | 1 | 271 | `abnahme`, `angebotpdf`, `anleitung_pdf`, `avv` und 13 weitere |
| `postfach` | 1 | 124 | `routes_postfach` |
| `push` | 1 | 176 | `abo`, `angebotserinnerung`, `angebotsfluss`, `closerablauf` und 50 weitere |
| `security` | 1 | 282 | `abhaengigkeiten`, `abrechnungsklaerung`, `angebotserinnerung`, `angebotsfluss` und 170 weitere |
| `signatur` | 1 | 92 | `routes_signatur`, `t163.py` |
| `verlauf` | 1 | 98 | `mailer`, `routes_mailverlauf` |
| `vertretung` | 1 | 164 | `jobs`, `main` |
| `zustellung` | 1 | 114 | `jobs`, `mailer`, `mailtest`, `routes_betriebplus` und 2 weitere |

## Anmeldung und Zugänge (`zugang`)

Einladungen, Passwort-Zurücksetzen, Zwei-Faktor, Passkeys, Anmelde-Links, Team-Zugänge und Mitarbeiter-Rechte.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `passkey` | 2 | 168 | `routes_passkey` |
| `zugang` | 2 | 41 | `routes_admin`, `routes_bewerbung`, `routes_mitarbeiter`, `routes_team` und 1 weitere |
| `zweifaktor` | 2 | 70 | `routes_2fa`, `routes_auth`, `t63.py`, `t8.py` |
| `routes_2fa` | 3 | 142 | `main` |
| `routes_auth` | 3 | 157 | `main` |
| `routes_loginlink` | 3 | 64 | `main` |
| `routes_loginprotokoll` | 3 | 34 | `main` |
| `routes_mitarbeiter` | 3 | 71 | `main` |
| `routes_passkey` | 3 | 130 | `main` |
| `routes_team` | 3 | 192 | `main` |

## Kunden-Websites (`website`)

Website-API, Terminbuchung, Online-Shop, Gutscheine, Upload, Domains, Statusseite und Livegang-Prüfungen.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `buchungsvorlagen` | 2 | 63 | `routes_buchungsvorlagen` |
| `domaincheck` | 2 | 247 | `jobs`, `routes_websites` |
| `fotos` | 2 | 212 | `jobs`, `offboarding`, `routes_galerie`, `routes_kunde` und 3 weitere |
| `livecheck` | 2 | 187 | `routes_webupload`, `webbetrieb` |
| `pruefung` | 2 | 74 | `routes_pruefung`, `routes_vertragportal`, `startfreigabe` |
| `publish` | 2 | 221 | `routes_admin`, `routes_angebotsinhalte`, `routes_domains`, `routes_eigeneseite` und 1 weitere |
| `shop` | 2 | 160 | `routes_galerie`, `routes_shop` |
| `sitedienste` | 2 | 958 | `funnelcheck`, `routes_betriebplus`, `routes_buchungsvorlagen`, `routes_eigeneseite` und 14 weitere |
| `webbetrieb` | 2 | 566 | `berichte`, `domaincheck`, `jobs`, `routes_kundenampel` und 7 weitere |
| `routes_aktuelles` | 3 | 201 | `main` |
| `routes_angebotsinhalte` | 3 | 221 | `main` |
| `routes_betroffene` | 3 | 232 | `main` |
| `routes_bewerbung` | 3 | 102 | `jobs`, `main` |
| `routes_buchungsvorlagen` | 3 | 47 | `main` |
| `routes_domains` | 3 | 124 | `main` |
| `routes_eigeneseite` | 3 | 63 | `main` |
| `routes_galerie` | 3 | 482 | `main` |
| `routes_gutscheinmanuell` | 3 | 132 | `main` |
| `routes_pruefung` | 3 | 87 | `main` |
| `routes_referenzseite` | 3 | 91 | `main` |
| `routes_shop` | 3 | 1165 | `jobs`, `main`, `routes_shopquittung`, `routes_shoprechnung` und 1 weitere |
| `routes_shopquittung` | 3 | 84 | `main`, `t215.py` |
| `routes_shoprechnung` | 3 | 260 | `main` |
| `routes_siteapi` | 3 | 587 | `main`, `routes_aktuelles`, `routes_galerie`, `routes_shop` und 1 weitere |
| `routes_sitedienste` | 3 | 2218 | `main`, `routes_buchungsvorlagen`, `routes_gutscheinmanuell`, `routes_leistungsfreigabe` und 3 weitere |
| `routes_status` | 3 | 127 | `main`, `routes_plattformstatus` |
| `routes_websites` | 3 | 271 | `main`, `routes_betriebplus`, `routes_offboarding`, `routes_webupload` |
| `routes_webupload` | 3 | 524 | `main` |

## Lead-Funnel und Website-Check (`funnel`)

Kampagnenseiten, Website-Check, Funnel-Mails und Folgemails an Leads.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `funnelcheck` | 2 | 630 | `funneldoi`, `funnelmail`, `jobs`, `jobs_vertrieb` und 1 weitere |
| `funneldoi` | 2 | 113 | `funnelcheck`, `jobs_vertrieb`, `main`, `routes_funnel` |
| `funnelmail` | 2 | 161 | `funnelcheck`, `mailer` |
| `routes_folgemails` | 3 | 98 | `funnelcheck`, `funneldoi`, `jobs`, `jobs_vertrieb` und 1 weitere |
| `routes_funnel` | 3 | 595 | `main` |
| `routes_websitecheck` | 3 | 181 | `main` |

## Vertrieb (`vertrieb`)

Leads, Zuweisung, Sperrliste, Gesprächsleitfaden, Anruf-Modus, Erstgespräche, Rangliste und Vertriebs-Auswertung.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `anrufzeiten` | 2 | 62 | `erinnerungsautomat`, `routes_vertrieb`, `routes_vertriebfluss`, `routes_verwaltung` und 1 weitere |
| `aufgabenrecht` | 2 | 23 | `routes_aufgaben`, `routes_suche` |
| `closerablauf` | 2 | 220 | `jobs`, `leadsbulk_plus`, `main`, `routes_angebottermin` und 6 weitere |
| `closerausfall` | 2 | 34 | `jobs` |
| `closeruebergabe` | 2 | 48 | `main`, `rollenfuehrung`, `routes_leadtermin` |
| `closerzeiten` | 2 | 42 | `closerausfall`, `kapazitaet`, `routes_buchung`, `routes_closerverteilung` und 2 weitere |
| `demo` | 2 | 92 | `cli`, `main` |
| `eignung_fragen` | 2 | 153 | `routes_eignung`, `routes_vertriebsteam` |
| `erinnerungsautomat` | 2 | 112 | `jobs`, `main`, `t212.py` |
| `gespraechsbogen` | 2 | 129 | `routes_gespraechsbogen`, `routes_leadtermin` |
| `gespraechsnachlauf` | 2 | 37 | `jobs`, `t200.py` |
| `heissleads` | 2 | 46 | `routes_vertriebsplus` |
| `kalender_regeln` | 2 | 96 | `routes_kalender_plus`, `t165.py` |
| `kalenderabo` | 2 | 95 | `main` |
| `kapazitaet` | 2 | 53 | `routes_angebottermin`, `routes_buchung`, `routes_kalender`, `routes_leadtermin` und 1 weitere |
| `ki_wissen` | 2 | 69 | `main`, `routes_leitfaeden`, `routes_vertriebsplus` |
| `leadeingang` | 2 | 24 | `routes_buchung`, `routes_funnel`, `routes_websitecheck` |
| `leadkontakt` | 2 | 87 | `jobs`, `jobs_vertrieb`, `routes_vertrieb`, `routes_vertriebsplus` und 4 weitere |
| `leadpruefung` | 2 | 51 | `routes_vertrieb`, `routes_verwaltung` |
| `leadsbulk_plus` | 2 | 60 | `main` |
| `leadschritt` | 2 | 60 | `routes_leadmerge`, `routes_vertrieb` |
| `leitfaden` | 2 | 173 | `routes_vertriebwerkzeuge` |
| `mailtest` | 2 | 47 | `main` |
| `naechsterschritt` | 2 | 30 | `main` |
| `rollen` | 2 | 66 | `routes_rollen`, `routes_vertrieb`, `routes_verwaltung` |
| `rollenfuehrung` | 2 | 110 | `main` |
| `rollenstart` | 2 | 48 | `routes_eignung`, `vertriebsfeedback` |
| `sperre` | 2 | 83 | `funnelcheck`, `funneldoi`, `jobs_vertrieb`, `leadkontakt` und 7 weitere |
| `spielregeln` | 2 | 93 | `main`, `willkommen` |
| `stammdatencheck` | 2 | 25 | `routes_kundengesundheit`, `routes_mailverlauf` |
| `startcheck` | 2 | 48 | `main` |
| `startfreigabe` | 2 | 42 | `routes_vertragportal`, `routes_vertrieb`, `routes_vertriebfluss`, `routes_vertriebsplus` und 1 weitere |
| `tagesbericht` | 2 | 110 | `jobs`, `main`, `startcheck` |
| `terminpruefung` | 2 | 74 | `leadsbulk_plus`, `routes_closerverteilung`, `routes_leadtermin`, `routes_rollen` und 1 weitere |
| `textbausteine` | 2 | 72 | `main` |
| `uebergabe` | 2 | 150 | `closerablauf`, `routes_leadtermin`, `routes_leitfaeden`, `routes_rollen` und 2 weitere |
| `vertriebsfeedback` | 2 | 76 | `main` |
| `videolink` | 2 | 75 | `jobs`, `kalenderabo`, `main`, `routes_buchung` und 5 weitere |
| `visitenkarte` | 2 | 186 | `main` |
| `vorgang` | 2 | 37 | `routes_vertrieb`, `routes_verwaltung` |
| `willkommen` | 2 | 34 | `mailtest`, `routes_auth` |
| `wochenuebersicht` | 2 | 99 | `jobs`, `main`, `t211.py` |
| `zusammenfassung` | 2 | 176 | `routes_zusammenfassung` |
| `zuweisung` | 2 | 39 | `jobs`, `leadeingang`, `routes_leadimport`, `routes_leadsteuerung` und 2 weitere |
| `routes_ansicht` | 3 | 67 | `main` |
| `routes_braucht_mich` | 3 | 91 | `main` |
| `routes_buchung` | 3 | 418 | `closerausfall`, `jobs`, `main`, `routes_angebottermin` und 7 weitere |
| `routes_closerverteilung` | 3 | 368 | `jobs`, `main`, `t257.py` |
| `routes_eignung` | 3 | 179 | `main`, `t187.py`, `t252.py` |
| `routes_gespraechsbogen` | 3 | 65 | `main` |
| `routes_kalender` | 3 | 201 | `main`, `routes_kalender_plus`, `t290.py` |
| `routes_kalender_plus` | 3 | 291 | `jobs`, `main` |
| `routes_kundenbild` | 3 | 43 | `main` |
| `routes_kundenservice` | 3 | 97 | `main` |
| `routes_leadimport` | 3 | 291 | `main` |
| `routes_leadmerge` | 3 | 199 | `main`, `t307.py` |
| `routes_leadsteuerung` | 3 | 70 | `main` |
| `routes_leadtermin` | 3 | 201 | `main` |
| `routes_leitfaeden` | 3 | 99 | `main` |
| `routes_mailqualitaet` | 3 | 22 | `main` |
| `routes_mailverlauf` | 3 | 112 | `main` |
| `routes_monatsabschluss` | 3 | 121 | `main` |
| `routes_partnerloeschen` | 3 | 63 | `main` |
| `routes_rangliste` | 3 | 69 | `main` |
| `routes_rollen` | 3 | 145 | `main` |
| `routes_vertrieb` | 3 | 262 | `main`, `routes_gespraechsbogen`, `routes_leadtermin`, `routes_leitfaeden` und 5 weitere |
| `routes_vertriebfluss` | 3 | 137 | `main` |
| `routes_vertriebqualitaet` | 3 | 93 | `main` |
| `routes_vertriebsplus` | 3 | 160 | `main` |
| `routes_vertriebsteam` | 3 | 92 | `main`, `routes_braucht_mich` |
| `routes_vertriebwerkzeuge` | 3 | 232 | `main` |
| `routes_zusammenfassung` | 3 | 160 | `main` |

## Angebote, Rechnungen, Zahlung (`geld`)

Angebote, Rechnungen, Quittungen, Wartungsverträge, Zahlungsabgleich, SEPA, Preisänderung, Provisionen und Pakete.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `abo` | 2 | 184 | `abrechnungsklaerung`, `geldblick`, `jobs`, `planvertrag` und 3 weitere |
| `abrechnungsklaerung` | 2 | 79 | `abo`, `auftragsumfang`, `routes_abrechnungsklaerung` |
| `angebotpdf` | 2 | 175 | `belege` |
| `angebotserinnerung` | 2 | 262 | `jobs`, `main`, `routes_belege`, `routes_leadangebot` |
| `angebotsfluss` | 2 | 39 | `routes_belege`, `routes_leadangebot` |
| `angebotsgrund` | 2 | 51 | `main`, `routes_angebotsplus`, `routes_belege`, `routes_leadangebot` |
| `angebotsseiten` | 2 | 121 | `routes_angebotsplus`, `routes_belege`, `routes_leadangebot` |
| `angebotsstart` | 2 | 52 | `routes_teilrechnung` |
| `angebotsuebernahme` | 2 | 81 | `angebotsfluss`, `routes_angebotsuebernahme`, `routes_belege` |
| `angebotsvorlagen` | 2 | 98 | `routes_belege` |
| `belege` | 2 | 285 | `abo`, `angebotpdf`, `angebotserinnerung`, `angebotsstart` und 11 weitere |
| `datev` | 2 | 89 | `routes_belegexport` |
| `erechnung_lesen` | 2 | 129 | `routes_ausgaben` |
| `geldblick` | 2 | 86 | `routes_teilrechnung` |
| `planvertrag` | 2 | 101 | `abo`, `angebotsstart`, `routes_planvertrag` |
| `preisaenderung` | 2 | 344 | `jobs`, `main` |
| `quittung` | 2 | 26 | `routes_sitedienste` |
| `rechnungspruefung` | 2 | 30 | `routes_belege` |
| `staffel` | 2 | 53 | `abo`, `preisaenderung`, `routes_pakete`, `routes_paketverwaltung` und 1 weitere |
| `teilrechnung` | 2 | 87 | `angebotsstart`, `routes_belege`, `routes_teilrechnung` |
| `vertriebangebot` | 2 | 282 | `main` |
| `zahlungen` | 2 | 43 | `mailfreigabe`, `routes_belege`, `routes_teilrechnung`, `routes_zahlung` und 1 weitere |
| `zahlungsabgleich` | 2 | 133 | `routes_belege`, `t290.py` |
| `zugferd` | 2 | 258 | `belege` |
| `routes_abrechnungsklaerung` | 3 | 44 | `main` |
| `routes_agb` | 3 | 126 | `main` |
| `routes_angebotsplus` | 3 | 125 | `main` |
| `routes_angebotsuebernahme` | 3 | 30 | `main` |
| `routes_angebottermin` | 3 | 139 | `routes_belege`, `routes_leadangebot`, `routes_terminvorschlag` |
| `routes_ausgaben` | 3 | 186 | `main` |
| `routes_belege` | 3 | 553 | `main`, `routes_teilrechnung`, `routes_werkzeuge` |
| `routes_belegexport` | 3 | 182 | `main` |
| `routes_kontakte` | 3 | 78 | `main` |
| `routes_kundenrechnung` | 3 | 46 | `main` |
| `routes_leadangebot` | 3 | 367 | `angebotserinnerung`, `main`, `routes_angebotsplus`, `routes_belege` und 3 weitere |
| `routes_pakete` | 3 | 214 | `main`, `tipps` |
| `routes_paketverwaltung` | 3 | 189 | `main` |
| `routes_partnerrechnung` | 3 | 198 | `main` |
| `routes_planvertrag` | 3 | 69 | `main` |
| `routes_postfach` | 3 | 177 | `jobs`, `main` |
| `routes_provision` | 3 | 273 | `main` |
| `routes_signatur` | 3 | 375 | `jobs`, `main` |
| `routes_suche` | 3 | 63 | `main`, `t290.py` |
| `routes_teilrechnung` | 3 | 123 | `main` |
| `routes_terminvorschlag` | 3 | 244 | `main` |
| `routes_ustva` | 3 | 57 | `main` |
| `routes_zahlung` | 3 | 327 | `jobs`, `main`, `t25.py` |
| `routes_zeit` | 3 | 127 | `main` |

## Verträge und Datenschutz (`recht`)

AVV, Verträge, Datenschutz-Anfragen (DSGVO), Rechtstexte, Unterauftragsverarbeiter und Vertragsende.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `avv` | 2 | 160 | `routes_avv`, `routes_system`, `routes_uav` |
| `avv_text` | 2 | 192 | `avv`, `verzeichnis` |
| `offboarding` | 2 | 312 | `routes_betriebplus`, `routes_offboarding`, `t243.py` |
| `rechtstexte` | 2 | 75 | `abnahme`, `abo`, `angebotserinnerung`, `belege` und 22 weitere |
| `vertraege` | 2 | 144 | `routes_vertraege`, `routes_vertragportal` |
| `routes_avv` | 3 | 426 | `main`, `routes_admin`, `routes_aufgaben`, `routes_braucht_mich` und 2 weitere |
| `routes_dsgvo` | 3 | 230 | `main` |
| `routes_offboarding` | 3 | 256 | `main` |
| `routes_public` | 3 | 13 | `main` |
| `routes_uav` | 3 | 129 | `main` |
| `routes_vertraege` | 3 | 369 | `main`, `routes_signatur`, `routes_vertragportal` |
| `routes_vertragportal` | 3 | 273 | `erinnerungsautomat`, `main`, `routes_vertraege`, `routes_vertriebsteam` |

## Kundenportal und Betreuung (`kunde`)

Heute-Seite, Anfragen, Briefing, Onboarding, Zusammenarbeit, Wissen, Berichte, Diagramme, Telefon-Assistent und Hilfe.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `abhaengigkeiten` | 2 | 102 | `auftragsakte`, `main`, `routes_aufgaben` |
| `ablaeufe` | 2 | 31 | `routes_ablaeufe` |
| `abnahme` | 2 | 69 | `routes_abnahme` |
| `anleitung_pdf` | 2 | 72 | `routes_hilfe`, `zugang` |
| `aufgabendetail` | 2 | 68 | `jobs`, `t96.py` |
| `auftragsakte` | 2 | 239 | `main`, `t342.py` |
| `auftragsumfang` | 2 | 688 | `auftragsakte`, `jobs`, `main` |
| `bankverbindung` | 2 | 121 | `main` |
| `berechtigungen` | 2 | 75 | `main` |
| `berichte` | 2 | 232 | `jobs`, `offboarding`, `routes_admin`, `routes_briefing` und 2 weitere |
| `branchenvorlagen` | 2 | 130 | `routes_vorlagen` |
| `datenpanne` | 2 | 116 | `jobs`, `routes_datenpanne`, `t229.py` |
| `diagramme` | 2 | 32 | `routes_diagramme` |
| `einarbeitung_auswertung` | 2 | 60 | `einarbeitung_stillstand`, `main` |
| `einarbeitung_stillstand` | 2 | 56 | `jobs`, `main` |
| `ersteswoche` | 2 | 47 | `main` |
| `freigabestand` | 2 | 138 | `abhaengigkeiten`, `auftragsakte`, `qualitaet`, `routes_freigabelink` und 3 weitere |
| `geldarten` | 2 | 62 | `main` |
| `gobd` | 2 | 96 | `routes_gobd` |
| `kundenstimmen` | 2 | 128 | `main` |
| `kundenwerkzeuge` | 2 | 32 | `routes_kundenwerkzeuge` |
| `onboarding` | 2 | 190 | `aufgabendetail`, `demo`, `jobs`, `routes_admin` und 7 weitere |
| `partnersatz` | 2 | 67 | `main` |
| `projektumfrage` | 2 | 48 | `jobs`, `routes_umfrage`, `t224.py` |
| `qualitaet` | 2 | 309 | `abhaengigkeiten`, `main`, `routes_webupload` |
| `sla` | 2 | 95 | `berichte`, `jobs`, `routes_kundengesundheit`, `routes_sla` und 1 weitere |
| `tagesblick` | 2 | 66 | `jobs`, `routes_dashboard` |
| `tipps` | 2 | 101 | `main` |
| `umsetzung` | 2 | 354 | `angebotsuebernahme`, `auftragsakte`, `auftragsumfang`, `main` und 1 weitere |
| `verpflichtung` | 2 | 116 | `main`, `routes_eignung`, `routes_pruefung`, `routes_vertragportal` und 2 weitere |
| `verzeichnis` | 2 | 136 | `main` |
| `wartung` | 2 | 72 | `main` |
| `zugaenge` | 2 | 220 | `main` |
| `routes_ablaeufe` | 3 | 111 | `jobs`, `main` |
| `routes_abnahme` | 3 | 221 | `main` |
| `routes_aufgaben` | 3 | 284 | `main`, `routes_admin`, `t342.py` |
| `routes_briefing` | 3 | 181 | `main` |
| `routes_datenpanne` | 3 | 159 | `main` |
| `routes_diagramme` | 3 | 131 | `main` |
| `routes_freigabelink` | 3 | 87 | `main` |
| `routes_fruehwarnung` | 3 | 101 | `jobs`, `main`, `routes_dashboard`, `t67.py` |
| `routes_gobd` | 3 | 22 | `main` |
| `routes_hilfe` | 3 | 114 | `main` |
| `routes_kunde` | 3 | 592 | `main` |
| `routes_kundenampel` | 3 | 101 | `main`, `routes_kundengesundheit` |
| `routes_kundengesundheit` | 3 | 89 | `main` |
| `routes_kundenwerkzeuge` | 3 | 269 | `main` |
| `routes_mailfreigabe` | 3 | 262 | `main` |
| `routes_onboarding` | 3 | 131 | `main` |
| `routes_sla` | 3 | 43 | `main` |
| `routes_telefon` | 3 | 210 | `main` |
| `routes_umfrage` | 3 | 121 | `jobs`, `main` |
| `routes_vorlagen` | 3 | 54 | `main` |
| `routes_wert` | 3 | 56 | `main` |
| `routes_wissen` | 3 | 329 | `main` |
| `routes_zeitleiste` | 3 | 157 | `main`, `t176.py` |
| `routes_zusammenarbeit` | 3 | 746 | `angebotsfluss`, `auftragsumfang`, `bankverbindung`, `closerausfall` und 31 weitere |

## Admin und Betrieb (`admin`)

Kunden- und Systemverwaltung, Einstellungen, Dashboard, Werkzeuge, Systemstatus und Nutzungsmessung.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `routes_admin` | 3 | 556 | `main`, `routes_verwaltung` |
| `routes_betriebplus` | 3 | 543 | `main` |
| `routes_dashboard` | 3 | 291 | `jobs`, `main` |
| `routes_einstellungen` | 3 | 203 | `main` |
| `routes_leistungsfreigabe` | 3 | 89 | `main` |
| `routes_nutzung` | 3 | 52 | `jobs`, `main` |
| `routes_plattformstatus` | 3 | 182 | `main` |
| `routes_push` | 3 | 81 | `main` |
| `routes_system` | 3 | 314 | `jobs`, `main`, `t142.py`, `t73.py` |
| `routes_verwaltung` | 3 | 834 | `jobs_vertrieb`, `main` |
| `routes_werkzeuge` | 3 | 319 | `main` |

## Start und Hintergrund (`start`)

Programmstart, Kommandozeile und Hintergrundaufgaben. Dürfen alles laden, werden von Fachbereichen nicht importiert.

| Modul | Schicht | Zeilen | Genutzt von |
|---|---|---|---|
| `cli` | 4 | 174 | `install.sh`, `mkctl`, `selbsttest.sh`, `t142.py` und 4 weitere |
| `jobs` | 4 | 1233 | `main`, `routes_admin`, `routes_einstellungen`, `routes_kalender_plus` und 11 weitere |
| `jobs_basis` | 4 | 19 | `jobs`, `jobs_vertrieb` |
| `jobs_vertrieb` | 4 | 221 | `jobs` |
| `main` | 4 | 436 | `restore-test.sh`, `smoke.py`, `t16.py`, `t28.py` und 3 weitere |

