"""N11: bin/restore-test.sh (Engine „local“ gegen den Test-Cluster; Docker-Betrieb ist hier NICHT getestet): Fehler werden erkannt, Schema-Vergleich, temporäre Dateien je Lauf, Funktionsnachweis am wiederhergestellten Portal."""
import os, sys, subprocess, glob, time, shutil, gzip
REPO = os.environ.get("MK_REPO") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:600])
PG = "-h /var/tmp/pgtest -p 54329 -U postgres"
def pg(db, q): return subprocess.run(["su", "postgres", "-c", f"psql -q -t -A {PG} -d {db} -c \"{q}\""], capture_output=True, text=True)
def sh(cmd): return subprocess.run(["su", "postgres", "-c", cmd], capture_output=True, text=True)
sfx = str(int(time.time()))
LIVE = f"mk_live_n11_{sfx}"
BASE = f"/var/tmp/n11-{sfx}"; os.makedirs(BASE + "/backups/2027-01-01_0300"); sh(f"true"); os.system(f"chown -R postgres {BASE}")
pg("postgres", f"CREATE DATABASE {LIVE}")
sh(f"pg_dump {PG} -d markentrix | psql -q {PG} -d {LIVE} >/dev/null 2>&1")
pg(LIVE, "CREATE TABLE schema_migrations (name text PRIMARY KEY, angewendet_am timestamptz NOT NULL DEFAULT now()); INSERT INTO schema_migrations(name) VALUES ('236_lead_merge_archiv.sql')")
# Bestand: Kunde, Beleg, Datei
pg(LIVE, "INSERT INTO kunden (firma, email, status, strasse, plz, ort) VALUES ('N11 Kunde','n11@probe.de','aktiv','Weg 1','29221','Celle')")
kid = pg(LIVE, "SELECT id FROM kunden WHERE firma='N11 Kunde'").stdout.strip()
pg(LIVE, f"INSERT INTO belege (kunden_id, art, status, nummer, brutto_cent, netto_cent, positionen, faellig_am, datum) VALUES ('{kid}','rechnung','versendet','RE-N11-1',11900,10000,'[{{\\\"text\\\":\\\"Leistung\\\",\\\"menge\\\":1,\\\"preis_cent\\\":10000,\\\"mwst\\\":19}}]',current_date,current_date)")
pg(LIVE, f"INSERT INTO dateien (kunden_id, name, mime, groesse, bereich, kategorie, daten, von, sichtbar_kunde) VALUES ('{kid}','probe.txt','text/plain',12,'dokument','sonstiges',convert_to('Hallo Restore','UTF8'),'team',true)")
def backup(zusatz=""):
    d = BASE + "/backups/2027-01-01_0300/markentrix-db.sql.gz"
    sh(f"pg_dump {PG} -d {LIVE} | gzip > {d}")
    if zusatz:
        with gzip.open(d, "ab") as f: f.write(zusatz.encode())
    os.system(f"chown -R postgres {BASE}")
def lauf(port=8731, extra=""):
    env = f"MK_BASE={BASE} RESTORE_ENGINE=local RT_PGHOST=/var/tmp/pgtest RT_PGPORT=54329 RT_PGUSER=postgres RT_LIVE_DB={LIVE} RT_REPO={os.path.abspath(REPO)} RT_PORTAL_PORT={port} {extra}"
    return sh(f"{env} bash {os.path.abspath(REPO)}/bin/restore-test.sh")
vorher = set(glob.glob("/tmp/mk-restore.*"))
backup()
r = lauf()
ausg = r.stdout + r.stderr
chk("N11: gesunde Sicherung → Exitcode 0 und Erfolgsmeldung", r.returncode == 0 and "OK: Die Sicherung lässt sich wiederherstellen" in r.stdout, ausg)
chk("N11: Funktionsnachweis: Anmeldung, Rollen, Beleg-PDF, Rollentrennung, Dateidownload", all(x in r.stdout for x in ("OK     Admin-Anmeldung", "OK     Admin-Rolle", "OK     Beleg-PDF als Admin", "OK     Kunden-Anmeldung", "OK     Kunden-Rolle", "OK     Beleg-PDF im Kundenportal", "OK     Rollentrennung", "OK     Dateidownload")) and "HINWEIS: Keine Kundendatei" not in r.stdout, ausg)
chk("N11: Schema-Vergleich lief (gleicher Migrationsstand)", "HINWEIS: Die Sicherung hat Migrationsstand" not in r.stdout and "constraints=" in r.stdout, r.stdout)
chk("N11: keine Reste: temporärer Ordner und Wegwerf-Datenbank entfernt", not (set(glob.glob("/tmp/mk-restore.*")) - vorher) and pg("postgres", "SELECT count(*) FROM pg_database WHERE datname LIKE 'mk_restore_%'").stdout.strip() == "0", glob.glob("/tmp/mk-restore.*"))
chk("N11: Prüfbenutzer stehen nicht in der Live-Datenbank", pg(LIVE, "SELECT count(*) FROM benutzer WHERE email LIKE 'nachweis-%@restore.invalid'").stdout.strip() == "0")
chk("N11: Statusdatei restore_last gesetzt, kein restore_fehler", os.path.exists(BASE + "/backup-status/restore_last") and not os.path.exists(BASE + "/backup-status/restore_fehler"))
# Fehler im Dump werden erkannt (früher: ignoriert)
backup("\nINSERT INTO gibt_es_nicht_n11 VALUES (1);\n")
r = lauf()
chk("N11: SQL-Fehler im Dump → rot (Exitcode 1, restore_fehler benennt den Fehler)", r.returncode == 1 and os.path.exists(BASE + "/backup-status/restore_fehler") and "SQL-Fehler" in open(BASE + "/backup-status/restore_fehler").read(), r.stdout + r.stderr)
backup("\nCREATE TABLE kunden (id int);\n")
r = lauf()
chk("N11: „already exists“ wird nicht mehr verschluckt → rot", r.returncode == 1 and "SQL-Fehler" in open(BASE + "/backup-status/restore_fehler").read(), r.stdout + r.stderr)
chk("N11: auch nach Fehlern keine Reste", not (set(glob.glob("/tmp/mk-restore.*")) - vorher) and pg("postgres", "SELECT count(*) FROM pg_database WHERE datname LIKE 'mk_restore_%'").stdout.strip() == "0")
# Schema-Abweichung bei gleichem Migrationsstand
backup()
pg(LIVE, "CREATE INDEX n11_extra_idx ON kunden (firma)")
r = lauf()
chk("N11: Schema weicht vom Live-System ab (zusätzlicher Index) → rot", r.returncode == 1 and "Schema weicht" in open(BASE + "/backup-status/restore_fehler").read(), r.stdout + r.stderr)
pg(LIVE, "DROP INDEX n11_extra_idx")
# Älterer Migrationsstand der Sicherung: Hinweis statt Fehlalarm
pg(LIVE, "INSERT INTO schema_migrations(name) VALUES ('237_spaeter.sql')")
r = lauf()
chk("N11: Sicherung älter als live → Hinweis, Mindestprüfungen und Nachweis laufen weiter", r.returncode == 0 and "HINWEIS: Die Sicherung hat Migrationsstand" in r.stdout and "OK     Beleg-PDF als Admin" in r.stdout, r.stdout + r.stderr)
pg(LIVE, "DELETE FROM schema_migrations WHERE name='237_spaeter.sql'")
# Zwei Läufe gleichzeitig stören sich nicht (eigene Ordner, Datenbanken, Ports)
import threading
erg = []
t = [threading.Thread(target=lambda p=p: erg.append(lauf(p).returncode)) for p in (8741, 8742)]
[x.start() for x in t]; [x.join() for x in t]
chk("N11: zwei parallele Läufe gelingen beide", erg == [0, 0], erg)
# Nachweis allein: falsches Passwort wird erkannt
r = subprocess.run([sys.executable, os.path.join(REPO, "bin", "restore_nachweis.py"), "http://127.0.0.1:9", "a@x.de", "falsch", "k@x.de", "falsch", "00000000-0000-0000-0000-000000000000"], capture_output=True, text=True)
chk("N11: Nachweisskript meldet Fehler und Exitcode 1, wenn Anmeldung nicht klappt", r.returncode == 1 and "FEHLER Admin-Anmeldung" in r.stdout, r.stdout)
pg("postgres", f"DROP DATABASE IF EXISTS {LIVE}"); shutil.rmtree(BASE, ignore_errors=True)
