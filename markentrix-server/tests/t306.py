"""N09: Bankimport: belastbare Identität (Transaktions-ID, Gegenkonto, Dateifingerabdruck); gleiche Zeilen aus anderer Datei ohne ID kommen in die Klärliste statt stillschweigend übersprungen zu werden."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "portal"))
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pgtest", PORTAL_SECRET="testgeheimnis123", PORTAL_JOBS="0")
from app import db, zahlungsabgleich as za, routes_belege as rb
def chk(n, c, i=""): print("OK  " if c else "FAIL", n, "" if c else str(i)[:400])
db.open_pool()
sfx = str(int(time.time())); user = {"email": "chef@test.de", "id": None}
def rechnung(nr, brutto=10000):
    with db.tx("system") as cur:
        cur.execute("INSERT INTO kunden (firma, email, status) VALUES (%s,%s,'aktiv') RETURNING id", (f"N09 {nr} {sfx}", f"n09{nr}{sfx}@probe.de")); kid = cur.fetchone()["id"]
        cur.execute("INSERT INTO belege (kunden_id, art, status, nummer, brutto_cent, netto_cent, positionen, faellig_am) VALUES (%s,'rechnung','versendet',%s,%s,%s,'[]',current_date) RETURNING id", (kid, nr, brutto, round(brutto / 1.19)))
        return str(cur.fetchone()["id"])
def status(bid):
    with db.tx("admin") as cur:
        cur.execute("SELECT status, bezahlt_cent FROM belege WHERE id=%s", (bid,)); return cur.fetchone()
def lauf(csv, anwenden=True, teil=False):
    return rb.zahlungsabgleich_route(rb.AbgleichIn(csv=csv, anwenden=anwenden, teilzahlungen=teil), user)
R1, R2 = f"RE-N09A-{sfx}", f"RE-N09B-{sfx}"
b1, b2 = rechnung(R1), rechnung(R2)
kopf = "Buchungstag;Betrag;Verwendungszweck;IBAN Zahlungsbeteiligter;Transaktions-ID\n"
d1 = kopf + f"05.01.2027;100,00;Rechnung {R1} Danke;DE02120300000000202051;TX-1001\n"
r = lauf(d1)
chk("N09: Zeile mit Transaktions-ID wird gebucht", r["gebucht"] == 1 and status(b1)["status"] == "bezahlt", r)
z = za.zeilen_lesen(d1)[0]
chk("N09: Zeile trägt bank_id, Gegenkonto und Dateifingerabdruck", z["bank_id"] == "TX-1001" and z["gegenkonto"] == "DE02120300000000202051" and z["datei_hash"] and z["schluessel"].startswith("id:"), z)
chk("N09: Verwendungszweck enthält weder IBAN noch ID", "TX-1001" not in z["text"] and "DE02" not in z["text"], z["text"])
# gleiche Datei erneut: bereits gebucht, nichts doppelt
r = lauf(d1)
chk("N09: dieselbe Datei erneut: bereits gebucht, nichts neu", r["gebucht"] == 0 and r["bereits_gebucht"] == 1 and not r["zu_klaeren"], r)
# gleiche ID in anderer Datei (Export mit größerem Zeitraum): weiterhin bereits gebucht
d1b = kopf + f"05.01.2027;100,00;Rechnung {R1} Danke;DE02120300000000202051;TX-1001\n" + f"06.01.2027;55,00;etwas anderes;DE99;TX-1002\n"
r = lauf(d1b, anwenden=False)
chk("N09: Überlappender Export: bekannte ID bereits gebucht, neue Zeile unbekannt", r["bereits_gebucht"] == 1 and len(r["unbekannt"]) == 1 and not r["zu_klaeren"], r)
# Zwei echte gleiche Zahlungen mit unterschiedlicher ID im selben Zeitraum, zwei Rechnungen mit Nummer im Text
R3, R4 = f"RE-N09C-{sfx}", f"RE-N09D-{sfx}"
b3, b4 = rechnung(R3), rechnung(R4)
d2 = kopf + f"07.01.2027;100,00;Rechnung {R3} {R4};DE11;TX-2001\n" + f"07.01.2027;100,00;Rechnung {R3} {R4};DE11;TX-2002\n"
r = lauf(d2, anwenden=False)
chk("N09: zwei ähnliche echte Zahlungen werden unterschieden (verschiedene IDs, verschiedene Schlüssel)", len({x["schluessel"] for x in za.zeilen_lesen(d2)}) == 2, r)
# Ohne Transaktions-ID: Ersatzschlüssel
kopf2 = "Buchungstag;Betrag;Verwendungszweck\n"
R5 = f"RE-N09E-{sfx}"; b5 = rechnung(R5)
e1 = kopf2 + f"08.01.2027;100,00;Zahlung {R5}\n"
r = lauf(e1)
chk("N09: ohne ID: eindeutiger Treffer wird gebucht", r["gebucht"] == 1 and status(b5)["status"] == "bezahlt", r)
r = lauf(e1)
chk("N09: ohne ID, gleiche Datei erneut: bereits gebucht, nicht in der Klärliste", r["bereits_gebucht"] == 1 and not r["zu_klaeren"], r)
# Andere Datei (anderer Zeitraum) mit identischer Zeile: Klärliste, nicht still übersprungen und nicht gebucht
e2 = kopf2 + f"08.01.2027;100,00;Zahlung {R5}\n" + f"09.01.2027;1,00;Sonstiges\n"
r = lauf(e2)
chk("N09: ohne ID, andere Datei mit gleicher Zeile → Klärliste", len(r["zu_klaeren"]) == 1 and r["bereits_gebucht"] == 0 and r["gebucht"] == 0 and r["zu_klaeren"][0]["frueher_rechnung"] == R5, r)
# Zwei identische Zeilen in EINER Datei und zwei offene Rechnungen mit derselben Nummer im Text: nicht doppelt auf dieselbe Rechnung
R6 = f"RE-N09F-{sfx}"; b6 = rechnung(R6)
e3 = kopf2 + f"10.01.2027;100,00;Zahlung {R6}\n" + f"10.01.2027;100,00;Zahlung {R6}\n"
r = lauf(e3)
chk("N09: zwei identische Zeilen, eine offene Rechnung: nur eine Buchung, Rest unklar", r["gebucht"] == 1 and status(b6)["bezahlt_cent"] == 10000, r)
# Gegenkonto unterscheidet sonst gleiche Zeilen ohne ID
kopf3 = "Buchungstag;Betrag;Verwendungszweck;IBAN\n"
s1 = za.zeilen_lesen(kopf3 + "11.01.2027;50,00;Miete;DE11\n")[0]["schluessel"]; s2 = za.zeilen_lesen(kopf3 + "11.01.2027;50,00;Miete;DE22\n")[0]["schluessel"]
chk("N09: ohne ID unterscheidet das Gegenkonto gleiche Zeilen", s1 != s2)
# Parallel: dieselbe Datei gleichzeitig zweimal anwenden -> nur eine Buchung
import threading
R7 = f"RE-N09G-{sfx}"; b7 = rechnung(R7, 20000)
d7 = kopf + f"12.01.2027;100,00;Teil {R7};DE33;TX-7001\n"
erg = []
def t(): erg.append(lauf(d7, True, True)["gebucht"])
ts = [threading.Thread(target=t) for _ in range(4)]; [x.start() for x in ts]; [x.join() for x in ts]
chk("N09: Parallel: dieselbe Teilzahlung wird nur einmal gebucht", sum(erg) == 1 and status(b7)["bezahlt_cent"] == 10000, (erg, status(b7)))
