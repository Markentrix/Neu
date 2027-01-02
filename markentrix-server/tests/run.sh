#!/usr/bin/env bash
# Automatischer Test des Portals auf einer FRISCHEN Test-Datenbank (nie gegen den echten Server!).
# Braucht: PostgreSQL 16, Python-Pakete aus portal/requirements.txt + aiosmtpd + httpx + pyflakes + playwright (Chromium) + npm (axe-core), Root-Rechte (su postgres).
# Aufruf:  sudo bash tests/run.sh
set -u
HIER="$(cd "$(dirname "$0")" && pwd)"
REPO="$(dirname "$HIER")"
T=/var/tmp/pt            # Arbeitsordner der Tests (die Testskripte erwarten genau diesen Pfad)
PGD=/var/tmp/pgtest      # Testdatenbank (eigener Cluster, Port 54329)
PGB="$(ls -d /usr/lib/postgresql/*/bin | sort -V | tail -1)"
PSQL() { su postgres -c "$PGB/psql -q -h $PGD -p 54329 $*"; }

[ "$(id -u)" = 0 ] || { echo "Bitte als root starten (sudo)."; exit 2; }
pkill -f "uvicorn app.main:app" 2>/dev/null; pkill -f "$T/smtp.py" 2>/dev/null; pkill -f "$T/mock.py" 2>/dev/null
su postgres -c "$PGB/pg_ctl -D $PGD/data stop -m fast" >/dev/null 2>&1
rm -rf "$PGD" "$T"; mkdir -p "$PGD" "$T/up" "$T/s/live" "$T/sites" "$T/b/queue" "$T/bk"; chown postgres "$PGD"
cp "$HIER"/*.py "$T"/
su postgres -c "$PGB/initdb -D $PGD/data -A trust -E UTF8 --locale=C.UTF-8" >/dev/null || exit 2
su postgres -c "$PGB/pg_ctl -D $PGD/data -o '-p 54329 -k $PGD' -l $PGD/log start -w" >/dev/null || exit 2
PSQL "postgres -c \"create role markentrix superuser login\" -c \"create database markentrix owner markentrix\" -c \"create role mk_app login nosuperuser nobypassrls password 'apppw'\"" || exit 2
for f in "$REPO"/db/[0-9]*.sql; do
  PSQL "markentrix -v ON_ERROR_STOP=1 -f $f" >/dev/null 2>"$T/mig.err" || { echo "MIGRATION FEHLER in $(basename "$f")"; cat "$T/mig.err"; exit 1; }
done
PSQL "markentrix -f $REPO/db/999_rechte.sql" >/dev/null

export DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=$PGD" PORTAL_BASE_URL=http://localhost:8000 PORTAL_COOKIE_SECURE=0 \
  UPLOAD_DIR=$T/up SITES_LIVE=$T/s/live SITES_ROOT=$T/s QUEUE_DIR=$T/b/queue PORTAL_SECRET=testgeheimnis123 FUNNEL_WEBSITE_KEY=testfunnelkey0123456789abcdef0123456789abcdef0123456789abcd ANTHROPIC_BASE_URL=http://127.0.0.1:8999 PORTAL_JOBS=0 BACKUP_DIR=$T/bk PUSH_HTTP_ERLAUBT=1 PORTAL_ADMIN_2FA=0 SITE_LOKAL_ERLAUBT=1 SITE_API_LIMIT=40 PLACES_BASE_URL=http://127.0.0.1:8999 PAGESPEED_BASE_URL=http://127.0.0.1:8997/psi DNS_TEST_DATEI=$T/dns.json
export MK_REPO="$REPO"
export PYTHONPATH="$REPO/portal"
cd "$REPO/portal" || exit 2
python3 -m app.cli admin-add chef@test.de | grep PASSWORT | cut -d= -f2 > "$T/adminpw"
[ -s "$T/adminpw" ] || { echo "Admin konnte nicht angelegt werden."; exit 1; }
(cd "$T" && setsid nohup python3 smtp.py >/dev/null 2>&1 </dev/null &) >/dev/null 2>&1
(cd "$T" && setsid nohup python3 mock.py >/dev/null 2>&1 </dev/null &) >/dev/null 2>&1
# Eine aktive AGB gehört zur Grundausstattung: Angebote lassen sich ohne AGB nicht ausstellen oder senden (Tests dazu schalten sie selbst ab)
cat > "$T/agbseed.sql" <<'SQL'
insert into agb_versionen (version, dateiname, datei, sha256, aktiv, mitsenden, login_pflicht, hochgeladen_von)
values ('Teststand', 'AGB-Test.pdf', '\x255044462d312e340a2525454f460a'::bytea, 'testsha', true, true, false, 'test');
SQL
chmod a+r "$T/agbseed.sql"; PSQL "markentrix -f $T/agbseed.sql" >/dev/null
# Die alte Preisliste ist im Betrieb ausgeblendet (Migration 173). Die älteren Tests arbeiten mit ihren Paketen: für den Testlauf wieder einblenden (t174 blendet sie selbst aus und prüft den Betriebszustand)
cat > "$T/altkatalog.sql" <<'SQL'
update produkte set aktiv=true;
update konditionen set wert_zahl=50000 where schluessel in ('kombi_web_ki_cent','kombi_ci_web_cent');
update konditionen set wert_text='Stand 1. Oktober 2026' where schluessel='preisstand';
SQL
chmod a+r "$T/altkatalog.sql"; PSQL "markentrix -f $T/altkatalog.sql" >/dev/null
# Vorlage der frischen Datenbank (mit Admin) – jede Testgruppe startet mit einer frischen Kopie
pkill -f "uvicorn app.main:app"; sleep 1
PSQL "postgres -c \"alter database markentrix rename to mk_vorlage\"" >/dev/null
starten() {
  { pkill -f "uvicorn app.main:app"; } 2>/dev/null; sleep 1
  PSQL "postgres -c \"drop database if exists markentrix\" -c \"create database markentrix template mk_vorlage owner markentrix\"" >/dev/null
  rm -rf "$T/up"/* "$T/b/queue"/* "$T/mails.txt"
  (cd "$REPO/portal" && setsid nohup python3 -m uvicorn app.main:app --port 8000 >"$T/log" 2>&1 </dev/null &) >/dev/null 2>&1
  for i in $(seq 1 30); do curl -fs localhost:8000/healthz >/dev/null && return 0; sleep 1; done
  echo "Portal startet nicht:"; tail -20 "$T/log"; return 1
}
[ -f /var/tmp/axe/node_modules/axe-core/axe.min.js ] || npm i --silent --prefix /var/tmp/axe axe-core@4.10.2 >/dev/null 2>&1
FEHLER=0
cd "$T" || exit 2
for t in ${TESTS:-t4 t6 t7 t8 t9 t10 t11 t12 t13 t14 t15 t16 t17 t18 t19 t20 t21 t22 t23 t24 t25 t26 t27 t28 t29 t30 t31 t32 t33 t34 t35 t36 t37 t38 t39 t40 t41 t42 t43 t44 t45 t46 t47 t48 t49 t51 t52 t53 t54 t55 t56 t57 t58 t59 t60 t61 t62 t63 t64 t65 t66 t67 t68 t69 t70 t71 t72 t73 t74 t75 t76 t77 t78 t79 t80 t81 t82 t83 t84 t85 t86 t87 t88 t89 t90 t91 t92 t93 t94 t95 t96 t97 t98 t99 t100 t101 t102 t103 t104 t105 t106 t107 t108 t109 t110 t113 t111 t112 t114 t115 t116 t117 t118 t119 t120 t121 t122 t123 t124 t125 t126 t127 t128 t129 t130 t131 t132 t133 t134 t135 t136 t137 t138 t139 t140 t141 t142 t143 t144 t145 t146 t147 t148 t149 t150 t151 t152 t153 t154 t155 t156 t157 t158 t159 t160 t161 t162 t163 t164 t165 t166 t167 t168 t169 t170 t171 t172 t173 t174 t175 t176 t177 t178 t179 t180 t181 t182 t183 t184 t185 t186 t187 t188 t189 t190 t191 t192 t193 t194 t195 t196 t197 t198 t199 t200 t201 t202 t203 t204 t205 t206 t207 t208 t209 t210 t211 t212 t213 t214 t215 t216 t217 t218 t219 t220 t221 t222 t223 t224 t225 t226 t227 t228 t229 t230 t231 t233 t234 t235 t236 t237 t238 t239 t240 t241 t242 t243 t244 t245 t246 t247 t248 t249 t250 t252 t253 t254 t255 t256 t257 t258 t259 t260 t261 t262 t263 t264 t265 t267 t268 t269 t270 t271 t272 t273 t274 t275 t276 t277 t278 t279 t280 t281 t283 t284 t286 t290 t291 t292 t293 t294 t295 t296 t297 t298 t299 t300 t301 t302 t303 t304 t305 t306 t307 t308 t309 t310 t311 t312 t313 t314 t315 t316 t317 t318 t319 t320 t321 t322 t323 t324 t325 t326 t327 t328 t329 t330 t331 t332 t333 t334 t335 t336 t337 t338 t339 t340 t341 t342 t343 t344 smoke}; do
  starten || { FEHLER=1; break; }
  timeout 300 python3 "$t.py" >"out_$t.txt" 2>&1 </dev/null; rc=$?
  n=$(grep -c "^FAIL" "out_$t.txt"); grep -qE "Fehler [1-9]" "out_$t.txt" && n=$((n+1))
  if [ "$rc" != 0 ] || [ "$n" != 0 ]; then echo "[$t] FEHLER (Exitcode $rc, $n FAIL)"; grep -E "^FAIL|Traceback|Error" "out_$t.txt" | head -8; FEHLER=1
  else echo "[$t] ok ($(grep -c '^OK' "out_$t.txt") Prüfungen)"; fi
done
cd "$REPO/portal" && python3 -m pyflakes app && echo "[pyflakes] ok" || FEHLER=1
python3 "$REPO/tools/struktur.py" >"$T/struktur.txt" 2>&1 && echo "[struktur] ok ($(head -1 "$T/struktur.txt"))" || { echo "[struktur] FEHLER"; head -25 "$T/struktur.txt"; FEHLER=1; }
for f in static/js/*.js static/js/admin/*.js static/js/kunde/*.js; do node --input-type=module --check < "$f" 2>&1 | head -3; [ "${PIPESTATUS[0]}" = 0 ] || { echo "[js] Syntaxfehler in $f"; FEHLER=1; }; done
# Frontend: ESLint (fehlende/ungenutzte Verweise, Doppeldeklarationen) + TypeScript-Prüfung der JavaScript-Dateien (checkJs)
if [ -d /var/tmp/lint/node_modules/eslint ] || (mkdir -p /var/tmp/lint && cd /var/tmp/lint && npm i --silent eslint@9 globals typescript@5 >/dev/null 2>&1); then
  cp "$HIER"/frontend/eslint.config.js "$HIER"/frontend/tsconfig.json /var/tmp/lint/ 2>/dev/null; echo '{"type":"module"}' > /var/tmp/lint/package.json
  rm -rf /var/tmp/lint/js; cp -a "$REPO/portal/static/js" /var/tmp/lint/js; sed -i 's#../../portal/static/js#js#' /var/tmp/lint/tsconfig.json
  (cd /var/tmp/lint && npx eslint -c eslint.config.js js --max-warnings 3 >"$T/eslint.txt" 2>&1) && echo "[eslint] ok" || { echo "[eslint] FEHLER"; head -15 "$T/eslint.txt"; FEHLER=1; }
  (cd /var/tmp/lint && npx tsc -p tsconfig.json >"$T/tsc.txt" 2>&1) && echo "[typpruefung] ok" || { echo "[typpruefung] FEHLER"; head -15 "$T/tsc.txt"; FEHLER=1; }
else echo "[eslint/typpruefung] übersprungen (kein npm)"; fi
for f in $(ls "$REPO"/bin/* "$REPO"/install.sh | grep -v "\.py$"); do bash -n "$f" 2>/dev/null || { echo "[bash] Syntaxfehler in $f"; FEHLER=1; }; done
pkill -f "uvicorn app.main:app"; pkill -f "python3 smtp.py"; pkill -f "python3 mock.py"
su postgres -c "$PGB/pg_ctl -D $PGD/data stop -m fast" >/dev/null 2>&1
[ $FEHLER = 0 ] && echo "ALLES OK" || echo "FEHLER GEFUNDEN"
exit $FEHLER
