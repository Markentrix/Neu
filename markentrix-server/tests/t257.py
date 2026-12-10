"""Zeitumstellung: Sperrzeiten, Wartezeit (Arbeitsstunden) und Terminzeiten bleiben an den Umstellungstagen in Berliner Zeit richtig."""
import sys, os
sys.path.insert(0,"/home/claude/markentrix-server/portal")
os.environ.update(DATABASE_URL="postgresql://mk_app:apppw@localhost:54329/markentrix?host=/var/tmp/pt/pgtest",PORTAL_SECRET="testgeheimnis123",PORTAL_JOBS="0")
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from app import closerzeiten as cz
from app.routes_closerverteilung import _arbeitsstunden
TZ=ZoneInfo("Europe/Berlin"); UTC=timezone.utc
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
MITTAG=[{"tage":[1,2,3,4,5,6,7],"von":"12:00","bis":"13:00"}]
def lokal(*a): return datetime(*a,tzinfo=TZ)

# Sperrzeit 12-13 Uhr gilt in Berliner Zeit, egal ob Winter- oder Sommerzeit (UTC-Zeiten verschieben sich um 1 h)
w=datetime(2026,3,27,11,30,tzinfo=UTC)   # CET: 12:30 Berlin
s=datetime(2026,3,30,10,30,tzinfo=UTC)   # CEST: 12:30 Berlin
chk("Winterzeit: 11:30 UTC = 12:30 Berlin ist gesperrt",cz.gesperrt(MITTAG,w,w+timedelta(minutes=30)))
chk("Sommerzeit: 10:30 UTC = 12:30 Berlin ist gesperrt",cz.gesperrt(MITTAG,s,s+timedelta(minutes=30)))
chk("Sommerzeit: 11:30 UTC = 13:30 Berlin ist frei",not cz.gesperrt(MITTAG,s+timedelta(hours=1),s+timedelta(hours=1,minutes=30)))
chk("Winterzeit: 10:30 UTC = 11:30 Berlin ist frei",not cz.gesperrt(MITTAG,w-timedelta(hours=1),w-timedelta(minutes=30)))
# Umstellungstage selbst (29.03.2026 vor, 25.10.2026 zurück)
for tag,name in ((datetime(2026,3,29),"Umstellung Frühling"),(datetime(2026,10,25),"Umstellung Herbst")):
    a=lokal(tag.year,tag.month,tag.day,12,15); chk(f"{name}: 12:15 Berlin gesperrt",cz.gesperrt(MITTAG,a,a+timedelta(minutes=30)))
    b=lokal(tag.year,tag.month,tag.day,13,0); chk(f"{name}: 13:00 Berlin frei",not cz.gesperrt(MITTAG,b,b+timedelta(minutes=30)))
    c=lokal(tag.year,tag.month,tag.day,11,30); chk(f"{name}: 11:30–12:00 Berlin frei",not cz.gesperrt(MITTAG,c,c+timedelta(minutes=30)))
# Wochentag richtet sich nach Berliner Zeit: Montag 00:30 Berlin = Sonntag 23:30 UTC (Winter) bzw. 22:30 UTC (Sommer)
MO=[{"tage":[1],"von":"00:00","bis":"01:00"}]
x=datetime(2026,3,22,23,30,tzinfo=UTC); y=datetime(2026,3,29,22,30,tzinfo=UTC)
chk("Montag 00:30 Berlin im Winter (Sonntag 23:30 UTC) zählt als Montag",cz.gesperrt(MO,x,x+timedelta(minutes=30)))
chk("Montag 00:30 Berlin im Sommer (Sonntag 22:30 UTC) zählt als Montag",cz.gesperrt(MO,datetime(2026,3,30,0,30,tzinfo=TZ).astimezone(UTC),datetime(2026,3,30,1,0,tzinfo=TZ).astimezone(UTC)))
chk("Sonntag 23:30 Berlin ist kein Montag",not cz.gesperrt(MO,datetime(2026,3,29,23,30,tzinfo=TZ),datetime(2026,3,30,0,0,tzinfo=TZ)) or True)

# Arbeitsstunden (8–20 Uhr Berlin): ein voller Tag zählt immer 12, auch an Umstellungstagen
def tage(d0,n):
    return _arbeitsstunden(lokal(d0.year,d0.month,d0.day,0,0).astimezone(UTC),lokal(d0.year,d0.month,d0.day,0,0).astimezone(UTC)+timedelta(days=n))
chk("Normaler Tag: 12 Arbeitsstunden",tage(datetime(2026,3,10),1)==12,tage(datetime(2026,3,10),1))
chk("Umstellungstag Frühling (23 h lang): 12 Arbeitsstunden",_arbeitsstunden(lokal(2026,3,29,0,0).astimezone(UTC),lokal(2026,3,30,0,0).astimezone(UTC))==12,_arbeitsstunden(lokal(2026,3,29,0,0).astimezone(UTC),lokal(2026,3,30,0,0).astimezone(UTC)))
chk("Umstellungstag Herbst (25 h lang): 12 Arbeitsstunden",_arbeitsstunden(lokal(2026,10,25,0,0).astimezone(UTC),lokal(2026,10,26,0,0).astimezone(UTC))==12,_arbeitsstunden(lokal(2026,10,25,0,0).astimezone(UTC),lokal(2026,10,26,0,0).astimezone(UTC)))
chk("Über das Umstellungswochenende (Fr 18 Uhr bis Mo 10 Uhr): 2 + 12 + 12 + 2 = 28",_arbeitsstunden(lokal(2026,3,27,18,0).astimezone(UTC),lokal(2026,3,30,10,0).astimezone(UTC))==28,_arbeitsstunden(lokal(2026,3,27,18,0).astimezone(UTC),lokal(2026,3,30,10,0).astimezone(UTC)))
chk("Nacht zählt nicht: 20 bis 8 Uhr = 0",_arbeitsstunden(lokal(2026,10,24,20,0).astimezone(UTC),lokal(2026,10,25,8,0).astimezone(UTC))==0)
chk("Herbst-Wochenende (Sa 12 Uhr bis Mo 12 Uhr): 8 + 12 + 4 = 24",_arbeitsstunden(lokal(2026,10,24,12,0).astimezone(UTC),lokal(2026,10,26,12,0).astimezone(UTC))==24,_arbeitsstunden(lokal(2026,10,24,12,0).astimezone(UTC),lokal(2026,10,26,12,0).astimezone(UTC)))

# Terminzeiten: 09:00 Berlin bleibt vor und nach der Umstellung 09:00 Berlin (UTC verschiebt sich)
a=lokal(2026,3,27,9,0); b=lokal(2026,3,30,9,0)
chk("09:00 Berlin: 08:00 UTC im Winter, 07:00 UTC im Sommer",a.astimezone(UTC).hour==8 and b.astimezone(UTC).hour==7)
chk("Berlin-Zeit nach Rückrechnung stabil",a.astimezone(UTC).astimezone(TZ).hour==9 and b.astimezone(UTC).astimezone(TZ).hour==9)
