#!/usr/bin/env python3
"""N11: Funktionsnachweis gegen ein WIEDERHERGESTELLTES Portal (nur Standardbibliothek). Prüft Anmeldung, Rollen, Beleganzeige und Dateidownload.
Aufruf: restore_nachweis.py <basis-url> <admin-mail> <admin-pw> <kunde-mail> <kunde-pw> <beleg-id> [<datei-id> <datei-bytes>]
Ausgabe: je Prüfung eine Zeile „OK …“ oder „FEHLER …“; Exitcode 0 nur, wenn alles bestanden ist."""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.request

basis, a_mail, a_pw, k_mail, k_pw, beleg = sys.argv[1:7]
datei, datei_n = (sys.argv[7], int(sys.argv[8])) if len(sys.argv) > 8 else (None, 0)
fehler = 0


def sitzung():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def anfrage(o, pfad, daten=None):
    r = urllib.request.Request(basis + pfad, data=json.dumps(daten).encode() if daten is not None else None, headers={"X-MK": "1", "Content-Type": "application/json", "Origin": basis})
    try:
        with o.open(r, timeout=30) as a:
            return a.status, a.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, str(e).encode()


def pruefe(name, bedingung, info=""):
    global fehler
    print(("OK     " if bedingung else "FEHLER ") + name + ("" if bedingung else f" ({info})"))
    if not bedingung:
        fehler += 1


def einloggen(mail, pw):
    o = sitzung()
    s, b = anfrage(o, "/api/login", {"email": mail, "password": pw})
    return o, s, b


adm, s, b = einloggen(a_mail, a_pw)
pruefe("Admin-Anmeldung", s == 200, f"{s} {b[:120]!r}")
s, b = anfrage(adm, "/api/me")
pruefe("Admin-Rolle", s == 200 and json.loads(b or b"{}").get("rolle") == "admin", f"{s} {b[:120]!r}")
s, b = anfrage(adm, f"/api/admin/belege/{beleg}/pdf")
pruefe("Beleg-PDF als Admin", s == 200 and b[:4] == b"%PDF" and len(b) > 500, f"{s} {len(b)} Bytes")
kd, s, b = einloggen(k_mail, k_pw)
pruefe("Kunden-Anmeldung", s == 200, f"{s} {b[:120]!r}")
s, b = anfrage(kd, "/api/me")
pruefe("Kunden-Rolle", s == 200 and json.loads(b or b"{}").get("rolle") == "kunde", f"{s} {b[:120]!r}")
s, b = anfrage(kd, f"/api/kunde/belege/{beleg}/pdf")
pruefe("Beleg-PDF im Kundenportal", s == 200 and b[:4] == b"%PDF" and len(b) > 500, f"{s} {len(b)} Bytes")
s, b = anfrage(kd, f"/api/admin/belege/{beleg}/pdf")
pruefe("Rollentrennung: Kunde darf keine Admin-Route", s in (401, 403), s)
s, b = anfrage(sitzung(), f"/api/kunde/belege/{beleg}/pdf")
pruefe("Ohne Anmeldung kein Beleg", s in (401, 403), s)
if datei:
    s, b = anfrage(kd, f"/api/kunde/dateien/{datei}")
    pruefe("Dateidownload im Kundenportal (Größe stimmt)", s == 200 and len(b) == datei_n, f"{s} {len(b)} statt {datei_n} Bytes")
sys.exit(1 if fehler else 0)
