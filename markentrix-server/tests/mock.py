import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n=int(self.headers.get("content-length",0)); b=json.loads(self.rfile.read(n))
        open("/var/tmp/pt/mock_last.json","w").write(json.dumps({"headers":dict(self.headers),"body":b}))
        if self.headers.get("x-api-key")!="sk-test": self.send_response(401); self.end_headers(); self.wfile.write(b"{}"); return
        if "Übersetzer" in str(b.get("system","")):
            import re as _re
            daten=json.loads(_re.search(r"<daten>\n(.*)\n</daten>",b["messages"][0]["content"],_re.S).group(1))
            res={f:{sp:f"[{sp}] {t}" for sp in daten["zielsprachen"]} for f,t in daten["felder"].items()}
            if "kaputt" in json.dumps(daten): res="das ist kein JSON"
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+(res if isinstance(res,str) else json.dumps(res,ensure_ascii=False))}],"usage":{"input_tokens":100,"output_tokens":50}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Gesprächs-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+json.dumps({"einstieg":"Guten Tag, hier ist Markentrix.","fragen":["Wie kommen Kunden zu Ihnen?","Wer beantwortet Anfragen?","Haben Sie eine Website?"],"nutzen":"Wir können Anfragen automatisch bearbeiten.","einwaende":[{"einwand":"Keine Zeit","antwort":"Ich fasse mich kurz."},{"einwand":"Zu teuer","antwort":"Wir sprechen erst über Ihren Bedarf."},{"einwand":"Haben wir schon","antwort":"Gern ergänzend."}],"abschluss":"Darf ich einen kurzen Termin vorschlagen?"},ensure_ascii=False)}],"usage":{"input_tokens":50,"output_tokens":30}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Setter-Coach" in str(b.get("system","")):
            res={"ziel":"Termin mit dem Closer vereinbaren","eroeffnung":"Guten Tag, ich rufe wegen Ihrer Erreichbarkeit an.","fragen":[{"frage":f"Frage {i}","warum":"Klarheit"} for i in range(6)],"kundenfragen":[{"frage":f"Was kostet das {i}?","antwort":"Das klärt der Closer."} for i in range(5)],"einwaende":[{"einwand":"Keine Zeit","antwort":"Es dauert 20 Minuten."}]*4,"ueberzeugung":"Das Gespräch ist kostenlos und unverbindlich.","termin":"Ich schlage Donnerstag um 10 Uhr vor.","nicht_sagen":["Keine Preise","Keine Garantien","Kein Druck"]}
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+json.dumps(res,ensure_ascii=False)}],"usage":{"input_tokens":100,"output_tokens":50}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Erstgespräch-Coach" in str(b.get("system","")):
            res={"ziel":"Situation klären und zweiten Termin vereinbaren","eroeffnung":"Der Setter hat erzählt, dass abends niemand ans Telefon geht.","fragen":[{"frage":f"Frage {i}","warum":"Klarheit"} for i in range(5)],"kundenfragen":[{"frage":f"Was kostet das {i}?","antwort":"Das klären wir im zweiten Gespräch."} for i in range(5)],"einwaende":[{"einwand":"Zu teuer","antwort":"Wir sprechen über Nutzen."}]*3,"bruecke":"Dafür brauchen wir ein zweites Gespräch.","zweiter_termin":"Angebot besprechen","nicht_sagen":["Keine Preise","Keine Garantien","Kein Druck"]}
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+json.dumps(res,ensure_ascii=False)}],"usage":{"input_tokens":100,"output_tokens":50}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Abschluss-Coach" in str(b.get("system","")):
            res={"vorbereitung":["Angebot dabei","Entscheider eingeladen","Ziele wiederholen","Einwände vorbereitet"],"aufbau":[{"schritt":f"Schritt {i}","inhalt":"Ehrlich bleiben"} for i in range(5)],"ueberzeugung":[{"argument":f"Argument {i}","bezug":"Ziel des Kunden"} for i in range(4)],"psychologie":[{"prinzip":"Klarheit","einsatz":"Ehrlich"}]*4,"einwaende":[{"einwand":"Zu teuer","antwort":"Nutzen zeigen"}]*4,"abschlussfragen":["Was fehlt Ihnen noch?","Wollen wir starten?","Wer entscheidet mit?"],"vertragsschritte":["Angebot annehmen","Vertrag unterschreiben","Einrichtung","Start"],"tabus":["Kein Druck","Keine Fristen erfinden","Keine Garantien"]}
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+json.dumps(res,ensure_ascii=False)}],"usage":{"input_tokens":100,"output_tokens":50}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Beleg-Lese-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"{\"lieferant\":\"Hetzner Online GmbH\",\"datum\":\"2026-11-03\",\"belegnummer\":\"R0042\",\"bezeichnung\":\"Server November\",\"netto\":\"84.03\",\"ust_satz\":\"19\",\"brutto\":\"100.00\",\"kategorie\":\"hosting\",\"hinweis\":\"\"}"}],"usage":{"input_tokens":900,"output_tokens":90}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Kunden-Erfassungs-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"{\"firma\":\"Parkett Kauer\",\"rechtsform\":\"\",\"ansprechpartner\":\"Mike Behnke\",\"telefon\":\"0351 8305006\",\"email\":\"Parkett-Kauer@gmx.de\",\"website\":\"https://www.parkett-kauer.de/impressum\",\"branche\":\"Parkett\",\"strasse\":\"Wormser Strasse 69\",\"plz\":\"01309\",\"ort\":\"Dresden\",\"hinweis\":\"Zwei PLZ im Impressum (01309 Dresden, 01445 Radebeul).\"}"}],"usage":{"input_tokens":1200,"output_tokens":90}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Erfassungs-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"{\"firma\":\"Autohaus Foto GmbH\",\"ansprechpartner\":\"Frau Muster\",\"telefon\":\"05141 123456\",\"email\":\"info@foto-autohaus.de\",\"website\":\"foto-autohaus.de\",\"branche\":\"Kfz\",\"plz\":\"29221\",\"ort\":\"Celle\"}"}],"usage":{"input_tokens":900,"output_tokens":60}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Antwort-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"Guten Tag Herr Test,\n\nvielen Dank für Ihre Anfrage. Wir melden uns telefonisch.\n\nFreundliche Grüße\nTestbetrieb"}],"usage":{"input_tokens":50,"output_tokens":30}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Notiz-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"• Interesse an Terminbuchung\n• Inhaber ruft zurück\nNächster Schritt: Montag nachfassen"}],"usage":{"input_tokens":50,"output_tokens":30}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if "Berichts-Assistent" in str(b.get("system","")):
            out=json.dumps({"content":[{"type":"text","text":"Hier: "+json.dumps({"einordnung":"Entwurf der KI: solide Entwicklung.","schritte":["Erster KI-Schritt","Zweiter KI-Schritt"]},ensure_ascii=False)}],"usage":{"input_tokens":50,"output_tokens":30}}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        out=json.dumps({"content":[{"type":"text","text":"Hallo! Du hast 1 neue Anfrage."}],"usage":{"input_tokens":321,"output_tokens":45}}).encode()
        self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out)
    def do_GET(self):
        import datetime as _d
        if self.path.startswith("/v1/places/"):
            if self.headers.get("x-goog-api-key")!="places-test": self.send_response(403); self.end_headers(); self.wfile.write(b"{}"); return
            if "NichtDa" in self.path: self.send_response(404); self.end_headers(); self.wfile.write(b"{}"); return
            out=json.dumps({"rating":4.7,"userRatingCount":128,"googleMapsUri":"https://maps.google.com/?cid=1","reviews":[{"rating":5,"text":{"text":"Sehr gut! <b>Top</b>"},"authorAttribution":{"displayName":"Anna K."},"relativePublishTimeDescription":"vor 2 Wochen"},{"rating":4,"text":{"text":"Freundlich."},"authorAttribution":{"displayName":"Ben"}}]}).encode()
            self.send_response(200); self.send_header("content-type","application/json"); self.end_headers(); self.wfile.write(out); return
        if self.path.startswith("/ical/"):
            if "leer" in self.path: self.send_response(200); self.end_headers(); self.wfile.write(b"hallo"); return
            if "weg" in self.path: self.send_response(404); self.end_headers(); self.wfile.write(b""); return
            h=_d.date.today(); f=lambda n:(h+_d.timedelta(days=n)).strftime("%Y%m%d")
            ics="\r\n".join(["BEGIN:VCALENDAR","VERSION:2.0",
              "BEGIN:VEVENT","UID:a1","DTSTART;TZID=Europe/Berlin:"+f(2)+"T100000","DTEND;TZID=Europe/Berlin:"+f(2)+"T110000","SUMMARY:Einzeltermin","END:VEVENT",
              "BEGIN:VEVENT","UID:a2","DTSTART;TZID=Europe/Berlin:"+f(-30)+"T120000","DTEND;TZID=Europe/Berlin:"+f(-30)+"T130000","RRULE:FREQ=DAILY;INTERVAL=1","SUMMARY:Mittag taeglich","END:VEVENT",
              "BEGIN:VEVENT","UID:a3","DTSTART;VALUE=DATE:"+f(4),"DTEND;VALUE=DATE:"+f(5),"SUMMARY:Urlaub","END:VEVENT",
              "BEGIN:VEVENT","UID:a4","DTSTART:"+f(3)+"T080000Z","DTEND:"+f(3)+"T090000Z","TRANSP:TRANSPARENT","SUMMARY:Frei","END:VEVENT",
              "END:VCALENDAR",""])
            self.send_response(200); self.send_header("content-type","text/calendar"); self.end_headers(); self.wfile.write(ics.encode()); return
        self.send_response(404); self.end_headers()
    def log_message(self,*a): pass
HTTPServer(("127.0.0.1",8999),H).serve_forever()
