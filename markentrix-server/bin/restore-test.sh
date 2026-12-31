#!/usr/bin/env bash
# Spielt die neueste Datenbank-Sicherung in eine ISOLIERTE Wegwerf-Umgebung ein und prüft sie (N11):
#  1. Sicherung lesbar (gzip/tar), 2. jeder SQL-Fehler beim Einspielen macht den Test rot (nur genau benannte Ausnahmen sind erlaubt),
#  3. Schema, Constraints, Indizes, Richtlinien (RLS), Trigger, Funktionen und Rechte stimmen mit dem Live-System überein (bei gleichem Migrationsstand per Schema-Vergleich),
#  4. Bestandszahlen, 5. Funktionsnachweis am wiederhergestellten Portal: Login, Rollen, Beleganzeige, Dateidownload.
# Temporäre Dateien liegen je Lauf in einem eigenen Ordner (mktemp), Container und Netz tragen die Prozessnummer; alles wird am Ende entfernt.
# Engine: docker (Standard, Container ohne Netz nach außen) oder local (nur für Tests: RT_PGHOST, RT_PGPORT, RT_PGUSER, RT_LIVE_DB, RT_REPO).
set -Eeuo pipefail
BASE="${MK_BASE:-/opt/markentrix}"
ENGINE="${RESTORE_ENGINE:-docker}"
HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATUS="$BASE/backup-status"
W="$(mktemp -d /tmp/mk-restore.XXXXXX)"; chmod 700 "$W"
NAME="mk-restore-test-$$"; PNAME="mk-restore-portal-$$"; NET="mk-restore-net-$$"; RDB="mk_restore_$$"
PORTAL_PID=""
status() { install -d -m 755 "$STATUS"; printf '%s\n' "$2" > "$STATUS/$1"; chmod 644 "$STATUS/$1"; }
rot() { status restore_fehler "$1"; echo "FEHLER: $1" >&2; exit 1; }
zufall() { head -c 24 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 24; }
cleanup() {
  [ -z "$PORTAL_PID" ] || kill "$PORTAL_PID" 2>/dev/null || true
  [ "$ENGINE" = docker ] || pkill -f "uvicorn app.main:app --port ${PORT:-0}\$" 2>/dev/null || true
  if [ "$ENGINE" = docker ]; then
    docker rm -fv "$PNAME" >/dev/null 2>&1 || true; docker rm -fv "$NAME" >/dev/null 2>&1 || true; docker network rm "$NET" >/dev/null 2>&1 || true
  else
    psql -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d postgres -qc "DROP DATABASE IF EXISTS $RDB" >/dev/null 2>&1 || true
  fi
  rm -rf "$W"
}
trap cleanup EXIT
trap 'status restore_fehler "Wiederherstellungstest abgebrochen (unerwarteter Fehler, Zeile $LINENO)"; echo "FEHLER beim Wiederherstellungstest (Zeile $LINENO)" >&2' ERR

# ---- Zugriff auf Live-Datenbank und Wegwerf-Datenbank (je Engine) ----
if [ "$ENGINE" = docker ]; then
  live()  { docker exec -i mk-db psql -U markentrix -d markentrix -Atq "$@"; }
  rest()  { docker exec -i "$NAME" psql -U markentrix -d markentrix -Atq "$@"; }
  live_dump() { docker exec mk-db pg_dump -U markentrix -d markentrix -s --no-owner --no-privileges; }
  rest_dump() { docker exec "$NAME" pg_dump -U markentrix -d markentrix -s --no-owner --no-privileges; }
else
  : "${RT_PGHOST:?}" "${RT_PGPORT:?}" "${RT_PGUSER:?}" "${RT_LIVE_DB:?}" "${RT_REPO:?}"
  live()  { psql -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d "$RT_LIVE_DB" -Atq "$@"; }
  rest()  { psql -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d "$RDB" -Atq "$@"; }
  live_dump() { pg_dump -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d "$RT_LIVE_DB" -s --no-owner --no-privileges; }
  rest_dump() { pg_dump -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d "$RDB" -s --no-owner --no-privileges; }
fi

# ---- 1. Sicherung finden und prüfen ----
LETZTE="$(ls -1 "$BASE/backups" 2>/dev/null | grep -E '^[0-9]{4}-' | sort | tail -1 || true)"
[ -n "$LETZTE" ] || rot "Keine Sicherung gefunden."
DUMP="$BASE/backups/$LETZTE/markentrix-db.sql.gz"
[ -f "$DUMP" ] || rot "Sicherung enthält keine Datenbank: $DUMP"
gzip -t "$DUMP" 2>/dev/null || rot "Sicherung beschädigt (gzip-Test) $LETZTE"
for T in "$BASE/backups/$LETZTE"/*.tar.gz; do [ -e "$T" ] || continue; tar -tzf "$T" >/dev/null 2>&1 || rot "Dateiarchiv beschädigt: $(basename "$T") in $LETZTE"; done

# ---- 2. Isolierte Umgebung starten ----
LOGINPW="$(zufall)"
if [ "$ENGINE" = docker ]; then
  IMG="$(docker inspect -f '{{.Config.Image}}' mk-db)"
  docker network create --internal "$NET" >/dev/null          # kein Zugang nach außen, keine veröffentlichten Ports
  docker run -d --name "$NAME" --network "$NET" -e POSTGRES_PASSWORD="$(zufall)" -e POSTGRES_USER=markentrix -e POSTGRES_DB=markentrix "$IMG" >/dev/null
  for i in $(seq 1 60); do docker exec "$NAME" pg_isready -U markentrix -d markentrix >/dev/null 2>&1 && break; sleep 1; done
  docker exec "$NAME" pg_isready -U markentrix -d markentrix >/dev/null 2>&1 || rot "Wegwerf-Datenbank startet nicht"
  sleep 2
else
  psql -h "$RT_PGHOST" -p "$RT_PGPORT" -U "$RT_PGUSER" -d postgres -qc "CREATE DATABASE $RDB" >/dev/null || rot "Wegwerf-Datenbank konnte nicht angelegt werden"
fi

# Rollen des Live-Systems nachbilden (ohne sie scheitern OWNER/GRANT beim Einspielen; die Rechte werden ja mitgeprüft)
if [ "$ENGINE" = docker ]; then
  live -c "SELECT rolname||'|'||rolcanlogin FROM pg_roles WHERE rolname !~ '^pg_' AND rolname <> 'markentrix'" > "$W/rollen.txt"
  while IFS='|' read -r R LOGIN; do
    [ -n "$R" ] || continue
    printf "DO \$\$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='%s') THEN CREATE ROLE \"%s\" %s PASSWORD '%s'; END IF; END \$\$;\n" "$R" "$R" "$([ "$LOGIN" = t ] && echo LOGIN || echo NOLOGIN)" "$(zufall)"
  done < "$W/rollen.txt" | rest > /dev/null
fi

# ---- 3. Einspielen: jeder Fehler zählt ----
zcat "$DUMP" | rest -v ON_ERROR_STOP=0 > /dev/null 2> "$W/fehler.txt" || true
grep -E 'ERROR' "$W/fehler.txt" | grep -Ev 'schema "public" already exists' > "$W/echte-fehler.txt" || true
if [ -s "$W/echte-fehler.txt" ]; then
  N="$(wc -l < "$W/echte-fehler.txt")"
  rot "$N SQL-Fehler beim Einspielen von $LETZTE: $(head -3 "$W/echte-fehler.txt" | tr '\n' ' ' | head -c 300)"
fi

# ---- 4. Struktur und Rechte gegen Live ----
STAND_R="$(rest -c "SELECT coalesce(max(name),'') FROM schema_migrations" 2>/dev/null || true)"
STAND_L="$(live -c "SELECT coalesce(max(name),'') FROM schema_migrations")"
[ -n "$STAND_R" ] || rot "Wiederhergestellte Datenbank hat keinen Migrationsstand (schema_migrations fehlt oder ist leer)"
ZAHLEN_SQL="SELECT 'tabellen='||(SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE')
 ||' constraints='||(SELECT count(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid=c.connamespace WHERE n.nspname='public')
 ||' indizes='||(SELECT count(*) FROM pg_indexes WHERE schemaname='public')
 ||' rls_tabellen='||(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' AND c.relrowsecurity)
 ||' richtlinien='||(SELECT count(*) FROM pg_policies WHERE schemaname='public')
 ||' trigger='||(SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal)
 ||' funktionen='||(SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='public')
 ||' sequenzen='||(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='S')
 ||' rechte='||(SELECT count(*) FROM information_schema.role_table_grants WHERE table_schema='public' AND grantee <> 'markentrix' AND grantee <> 'postgres')"
Z_R="$(rest -c "$ZAHLEN_SQL")"; Z_L="$(live -c "$ZAHLEN_SQL")"
echo "Sicherung $LETZTE (Migrationsstand $STAND_R): $Z_R"
if [ "$STAND_R" = "$STAND_L" ]; then
  [ "$Z_R" = "$Z_L" ] || rot "Schema weicht vom Live-System ab. Wiederhergestellt: $Z_R | Live: $Z_L"
  live_dump | grep -Ev '^(--|SET |SELECT pg_catalog.set_config|\\(un)?restrict)' > "$W/schema-live.sql"
  rest_dump | grep -Ev '^(--|SET |SELECT pg_catalog.set_config|\\(un)?restrict)' > "$W/schema-rest.sql"
  diff -q "$W/schema-live.sql" "$W/schema-rest.sql" >/dev/null || rot "Schema-Vergleich: Unterschiede zum Live-System: $(diff "$W/schema-live.sql" "$W/schema-rest.sql" | head -4 | tr '\n' ' ' | head -c 300)"
else
  echo "HINWEIS: Die Sicherung hat Migrationsstand $STAND_R, live ist $STAND_L (nach der Sicherung wurde aktualisiert). Der Schema-Vergleich entfällt, Mindestprüfungen laufen."
  T_R="${Z_R%% *}"; [ "${T_R#tabellen=}" -ge 50 ] || rot "Zu wenige Tabellen in $LETZTE ($Z_R)"
fi

# ---- 5. Bestand ----
for TB in kunden benutzer belege dateien portal_einstellungen; do
  NR="$(rest -c "SELECT count(*) FROM $TB" 2>/dev/null || echo -1)"; NL="$(live -c "SELECT count(*) FROM $TB" 2>/dev/null || echo 0)"
  [ "$NR" -ge 0 ] || rot "Tabelle $TB fehlt in $LETZTE"
  [ "$NR" -ge $(( NL > 10 ? NL - NL / 10 : NL > 0 ? NL - 1 : 0 )) ] || rot "Bestand passt nicht: $TB hat $NR Zeilen (live $NL)"
done

# ---- 6. Funktionsnachweis am wiederhergestellten Portal ----
PYHASH() { if [ "$ENGINE" = docker ]; then docker exec -i "$PNAME" python3 -c 'import sys; from app.security import hash_password; print(hash_password(sys.argv[1]))' "$1"; else (cd "$RT_REPO/portal" && PYTHONPATH="$RT_REPO/portal" DATABASE_URL=x PORTAL_SECRET=nachweis python3 -c 'import sys; from app.security import hash_password; print(hash_password(sys.argv[1]))' "$1"); fi; }
SECRET="$(zufall)"; PW_A="$(zufall)Aa1!"; PW_K="$(zufall)Bb2!"
if [ "$ENGINE" = docker ]; then
  PIMG="$(docker inspect -f '{{.Config.Image}}' mk-portal)"
  APPPW="$(zufall)"
  rest -c "ALTER ROLE mk_app PASSWORD '$APPPW'" >/dev/null 2>&1 || true
  docker run -d --name "$PNAME" --network "$NET" -e DATABASE_URL="postgresql://mk_app:$APPPW@$NAME:5432/markentrix" -e PORTAL_SECRET="$SECRET" -e PORTAL_JOBS=0 -e PORTAL_COOKIE_SECURE=0 -e PORTAL_BASE_URL=http://127.0.0.1:8000 "$PIMG" >/dev/null
  BASIS="http://127.0.0.1:8000"; RUN_PY() { docker exec -i "$PNAME" python3 - "$@" < "$HIER/restore_nachweis.py"; }
else
  PORT="${RT_PORTAL_PORT:-8731}"; BASIS="http://127.0.0.1:$PORT"
  (cd "$RT_REPO/portal" && DATABASE_URL="postgresql://mk_app:apppw@localhost:$RT_PGPORT/$RDB?host=$RT_PGHOST" PORTAL_SECRET="$SECRET" PORTAL_JOBS=0 PORTAL_COOKIE_SECURE=0 PORTAL_BASE_URL="$BASIS" \
     UPLOAD_DIR="$W/up" SITES_LIVE="$W/s/live" SITES_ROOT="$W/s" QUEUE_DIR="$W/q" setsid python3 -m uvicorn app.main:app --port "$PORT" > "$W/portal.log" 2>&1 < /dev/null & echo $! > "$W/portal.pid")
  PORTAL_PID="$(cat "$W/portal.pid")"; RUN_PY() { python3 "$HIER/restore_nachweis.py" "$@"; }
fi
if [ "$ENGINE" = docker ]; then
  for i in $(seq 1 60); do docker exec "$PNAME" python3 -c "import urllib.request; urllib.request.urlopen('$BASIS/healthz', timeout=3)" >/dev/null 2>&1 && break; sleep 1; done
else
  for i in $(seq 1 60); do curl -fs "$BASIS/healthz" >/dev/null 2>&1 && break; sleep 1; done
fi
# Prüfdaten: ein Beleg (nicht Entwurf) und, wenn vorhanden, eine Kundendatei desselben Kunden
REF="$(rest -c "SELECT b.id||'|'||b.kunden_id FROM belege b WHERE b.status <> 'entwurf' AND b.nummer IS NOT NULL AND EXISTS (SELECT 1 FROM kunden k WHERE k.id=b.kunden_id) ORDER BY (EXISTS (SELECT 1 FROM dateien d WHERE d.kunden_id=b.kunden_id AND d.bereich='dokument')) DESC, b.erstellt_am DESC LIMIT 1")"
if [ -z "$REF" ]; then
  LB="$(live -c "SELECT count(*) FROM belege WHERE status <> 'entwurf' AND nummer IS NOT NULL")"
  [ "$LB" = 0 ] || rot "Wiederherstellung enthält keinen Beleg, live gibt es $LB"
  echo "HINWEIS: Weder in der Sicherung noch live gibt es Belege – die Beleganzeige konnte nicht nachgewiesen werden."
else
  BID="${REF%%|*}"; KID="${REF##*|}"
  [ "$(rest -c "SELECT count(*) FROM belege WHERE id='$BID'")" = 1 ] || rot "Prüfbeleg $BID nicht in der wiederhergestellten Datenbank"
  DAT="$(rest -c "SELECT id||'|'||length(daten) FROM dateien WHERE kunden_id='$KID' AND bereich='dokument' ORDER BY erstellt_am DESC LIMIT 1")"
  A_MAIL="nachweis-admin-$$@restore.invalid"; K_MAIL="nachweis-kunde-$$@restore.invalid"
  HA="$(PYHASH "$PW_A")"; HK="$(PYHASH "$PW_K")"
  rest -c "INSERT INTO benutzer (email, name, rolle, passwort_hash, aktiv) VALUES ('$A_MAIL','Nachweis Admin','admin','$HA',true);
           INSERT INTO benutzer (email, name, rolle, kunden_id, kunden_rolle, passwort_hash, aktiv) VALUES ('$K_MAIL','Nachweis Kunde','kunde','$KID','inhaber','$HK',true);" >/dev/null || rot "Prüfbenutzer konnten nicht angelegt werden"
  ARGS=("$BASIS" "$A_MAIL" "$PW_A" "$K_MAIL" "$PW_K" "$BID"); [ -z "$DAT" ] || ARGS+=("${DAT%%|*}" "${DAT##*|}")
  RUN_PY "${ARGS[@]}" > "$W/nachweis.txt" 2>&1 || { cat "$W/nachweis.txt"; [ "$ENGINE" = docker ] && docker logs --tail 15 "$PNAME" 2>&1 || tail -15 "$W/portal.log"; rot "Funktionsnachweis am wiederhergestellten Portal fehlgeschlagen: $(grep FEHLER "$W/nachweis.txt" | head -2 | tr '\n' ' ' | head -c 250)"; }
  cat "$W/nachweis.txt"
  [ -n "$DAT" ] || echo "HINWEIS: Keine Kundendatei im Bestand – der Dateidownload konnte nicht nachgewiesen werden."
fi
status restore_last "$(date +%s)"; rm -f "$STATUS/restore_fehler"
echo "OK: Die Sicherung lässt sich wiederherstellen und das Portal arbeitet damit (Stand $LETZTE)."
