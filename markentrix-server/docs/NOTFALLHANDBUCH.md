# Notfallhandbuch (eine Seite)

Zuerst ruhig bleiben, nichts löschen, keine Passwörter in Chats schicken. Auf dem Server: `ssh root@5.75.146.212`. Details stehen als Hilfeartikel im Admin (Hilfe-Suche: „Notfall“).

| Situation | Erste Schritte | Mehr |
|---|---|---|
| Portal nicht erreichbar | `https://portal.markentrix.de/healthz` am Handy testen, `mkctl status`, `docker logs mk-portal --tail 100`, `mkctl restart portal`, nach Update `mkctl rollback`, danach `mkctl selbsttest` | Hilfe: „Notfall: Portal nicht erreichbar“ |
| Server komplett weg | Hetzner-Konsole prüfen, ggf. neu starten. Ohne Server: Wiederherstellung aus der Sicherung | `docs/WIEDERHERSTELLUNG.md` (externes Backup ist noch einzurichten) |
| Mails kommen nicht an | Einstellungen → E-Mail → Testmail; Einstellungen → Zustellbarkeit → „Prüfen“ (SPF, DKIM, DMARC) | `docs/MAIL-DNS.md` |
| Admin-Passwort vergessen | Auf dem Server `python -m app.cli admin-add EMAIL` setzt das Passwort neu | Hilfe: „Admin-Passwort vergessen“ |
| Zwei-Faktor-Gerät verloren | Notfallcode nutzen (10 Stück bei der Einrichtung), sonst Zurücksetzen durch den Admin | Hilfe: „Notfall: Zwei-Faktor-Gerät verloren“ |
| Kunde oder Vertriebler: Passwort verloren | Auf der Anmeldeseite „Passwort vergessen“ oder Anmelde-Link per Mail; sonst im Admin Einladung erneut senden | Hilfe: „Anmelden, Passwort vergessen …“ |
| Schlüssel `PORTAL_SECRET` verloren oder geändert | Nichts ändern. Original aus der getrennt aufbewahrten Sicherung der `.env` einsetzen | Hilfe: „Notfall: PORTAL_SECRET …“ |
| Kunde oder Lead will Auskunft oder Löschung | Anfrage unter „Datenschutz & Qualität“ erfassen (Frist läuft), Auskunft erzeugen, Daten löschen | Hilfe: „Datenschutz-Anfrage …“, `docs/LOESCHKONZEPT.md` |
| Verdacht auf Datenpanne | Betroffene Zugänge sperren, Passwörter ändern, Protokoll sichern, ohne Verzug Anwalt informieren (Meldefristen) | `docs/ANWALT-CHECKLISTE.md` |
| Vertriebler scheidet aus | Zugang sperren (Vertriebler → Zugang aus), Leads neu verteilen, Provisionen prüfen | Hilfe im Vertriebsbereich |
