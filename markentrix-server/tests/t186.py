"""Funnel-Anfragegrenze: ohne Schlüssel 20 pro Stunde je IP, mit dem Schlüssel der Website (X-Funnel-Key) deutlich mehr; falscher Schlüssel gilt wie keiner."""
import httpx, subprocess
B="http://localhost:8000"; H={"X-MK":"1","user-agent":"Mozilla/5.0"}
KEY="testfunnelkey0123456789abcdef0123456789abcdef0123456789abcd"
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
sql("delete from rate_zaehler where schluessel like 'funnel-senden:%'")
# zweitfeld = Roboterfalle: legt nie einen Lead an, zählt aber für die Grenze
body={"name":"TEST Grenze","email":"test-grenze@firma.de","einwilligung":True,"zweitfeld":"x"}
c=httpx.Client(base_url=B,headers=H,timeout=30)
ok=[c.post("/api/public/funnel/website-check",json=body).status_code for _ in range(20)]
chk("Ohne Schlüssel: 20 Anfragen gehen durch",set(ok)=={200},ok)
chk("Ohne Schlüssel: die 21. wird gedrosselt (429)",c.post("/api/public/funnel/website-check",json=body).status_code==429)
chk("Falscher Schlüssel gilt wie keiner (429)",c.post("/api/public/funnel/website-check",json=body,headers={**H,"X-Funnel-Key":"falsch"}).status_code==429)
k=[c.post("/api/public/funnel/website-check",json=body,headers={**H,"X-Funnel-Key":KEY}).status_code for _ in range(60)]
chk("Mit dem Schlüssel der Website gehen 60 Anfragen durch, obwohl die IP schon gedrosselt ist",set(k)=={200},k)
chk("Mit Schlüssel gibt es trotzdem eine Grenze (eigener Zähler, 1000 pro Stunde)",sql("select anzahl from rate_zaehler where schluessel='funnel-senden:website'")=="60")
sql("delete from rate_zaehler where schluessel like 'funnel-senden:%'")
chk("Zähler für die Folgetests zurückgesetzt",c.post("/api/public/funnel/website-check",json=body).status_code==200)
sql("delete from rate_zaehler where schluessel like 'funnel-senden:%'")
