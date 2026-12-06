"""mkctl update-zip: ZIP prüfen (Aufbau, fremde Pfade), entpacken in neuen Ordner, alte Stände aufräumen; Befehl ist eingetragen."""
import subprocess, tempfile, os, zipfile, time
R="/home/claude/markentrix-server"
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:300])
def sh(cmd): r=subprocess.run(["bash","-c",f". {R}/bin/update-zip.sh; {cmd}"],capture_output=True,text=True); return r.returncode,(r.stdout+r.stderr).strip()
d=tempfile.mkdtemp()
def zipen(name,dateien):
    p=os.path.join(d,name)
    with zipfile.ZipFile(p,"w") as z:
        for n,t in dateien.items(): z.writestr(n,t)
    return p
gut=zipen("gut.zip",{"markentrix-server/install.sh":"echo hi","markentrix-server/portal/app/main.py":"x=1","markentrix-server/db/001.sql":"--"})
rc,o=sh(f"zip_pruefen {gut}"); chk("Gültiges Paket wird akzeptiert",rc==0,o)
open(os.path.join(d,"kaputt.zip"),"w").write("das ist keine zip")
rc,o=sh(f"zip_pruefen {d}/kaputt.zip"); chk("Keine ZIP wird abgelehnt",rc!=0 and "keine gültige ZIP" in o,o)
rc,o=sh(f"zip_pruefen {d}/gibtesnicht.zip"); chk("Fehlende Datei wird gemeldet",rc!=0 and "nicht gefunden" in o,o)
rc,o=sh("zip_pruefen "+zipen("pfad.zip",{"markentrix-server/install.sh":"x","markentrix-server/portal/app/main.py":"x","../boese.txt":"x"})); chk("Pfad mit .. wird abgelehnt",rc!=0 and "unzulässige Pfade" in o,o)
rc,o=sh("zip_pruefen "+zipen("abs.zip",{"/etc/boese":"x","markentrix-server/install.sh":"x","markentrix-server/portal/app/main.py":"x"})); chk("Absoluter Pfad wird abgelehnt",rc!=0,o)
rc,o=sh("zip_pruefen "+zipen("fremd.zip",{"markentrix-server/install.sh":"x","markentrix-server/portal/app/main.py":"x","anderer/datei":"x"})); chk("Fremder Oberordner wird abgelehnt",rc!=0 and "erwarteten Aufbau" in o,o)
rc,o=sh("zip_pruefen "+zipen("ohneinstall.zip",{"markentrix-server/portal/app/main.py":"x"})); chk("Ohne install.sh wird abgelehnt",rc!=0 and "install.sh" in o,o)
rc,o=sh("zip_pruefen "+zipen("ohneportal.zip",{"markentrix-server/install.sh":"x"})); chk("Ohne Portal-Code wird abgelehnt",rc!=0 and "Portal-Code" in o,o)
ziel=os.path.join(d,"mk-update-test")
rc,o=sh(f"zip_entpacken {gut} {ziel}"); chk("Entpacken legt den neuen Ordner an",rc==0 and os.path.isfile(ziel+"/markentrix-server/install.sh") and os.path.isfile(ziel+"/markentrix-server/db/001.sql"),o)
for i in range(6):
    os.makedirs(f"{d}/mk-update-2026120{i}-000000"); os.utime(f"{d}/mk-update-2026120{i}-000000",(time.time()-1000*(6-i),)*2)
sh(f"zip_aufraeumen {d}")
rest=sorted(x for x in os.listdir(d) if x.startswith("mk-update-"))
chk("Aufräumen lässt die 3 neuesten Stände stehen",rest==["mk-update-20261205-000000","mk-update-20261204-000000","mk-update-test"] or sorted(rest)==sorted(["mk-update-20261205-000000","mk-update-20261204-000000","mk-update-test"]),rest)
rc,o=sh(f"cd {d} && cp gut.zip markentrix-server-9999.zip && zip_finden"); chk("Neueste ZIP im Ordner wird gefunden",rc==0 and "markentrix-server-9999.zip" in o,o)
mk=open(R+"/bin/mkctl").read(); ins=open(R+"/install.sh").read()
chk("mkctl kennt update-zip (Befehl und Hilfetext)","  update-zip)" in mk and "mkctl update-zip [Datei.zip]" in mk)
chk("mkctl: Sicherung kommt vor dem Entpacken und Einspielen",mk.index('echo "1/4 Sicherung')<mk.index('echo "2/4 Entpacken')<mk.index('echo "3/4 Einspielen')<mk.index('echo "4/4 Selbsttest'))
chk("install.sh installiert update-zip.sh","bin/update-zip.sh" in ins)
rc,o=sh(f"bash -n {R}/bin/mkctl && bash -n {R}/bin/update-zip.sh && echo ok"); chk("Skripte haben gültige Syntax",o.endswith("ok"),o)
