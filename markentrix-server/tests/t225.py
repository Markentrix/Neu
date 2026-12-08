"""E-Rechnung im Eingang: ZUGFeRD-PDF und XRechnung (CII, UBL) werden exakt aus dem XML gelesen, ohne KI."""
import httpx, time, base64, subprocess
B="http://localhost:8000"; H={"X-MK":"1"}
def chk(n,c,i=""): print("OK  " if c else "FAIL",n,"" if c else str(i)[:600])
def sql(q): return subprocess.run(["su","postgres","-c",f"psql -q -t -A -h /var/tmp/pgtest -p 54329 markentrix -c \"{q}\""],capture_output=True,text=True).stdout.strip()
PW=open("/var/tmp/pt/adminpw").read().strip(); sfx=str(int(time.time())+10400)
a=httpx.Client(base_url=B,headers=H,timeout=90); assert a.post("/api/login",json={"email":"chef@test.de","password":PW}).status_code==200
a.put("/api/admin/einstellungen/firma",json={"name":"Markentrix","steuernummer":"12/345/67890","inhaber":"Christian Wien","strasse":"Teststr. 1","plz":"29221","ort":"Celle","email":"info@markentrix.de","iban":"DE89370400440532013000","bic":"COBADEFFXXX","kleinunternehmer":False,"mwst_satz":19})
b64=lambda x: base64.b64encode(x).decode()
def lesen(typ,roh): return a.post("/api/admin/ausgaben/lesen",json={"typ":typ,"daten":b64(roh)})
# 1) Eigene ZUGFeRD-Rechnung als PDF
kid=a.post("/api/admin/kunden",json={"firma":f"Eing {sfx}","ansprechpartner":"E E","email":f"e{sfx}@k.de","telefon":"0511 1","strasse":"Weg 1","plz":"29221","ort":"Celle","paket_code":"KI_ONE"}).json()["id"]
rid=a.post(f"/api/admin/kunden/{kid}/belege",json={"art":"rechnung","betreff":"Test","positionen":[{"text":"Leistung","menge":1,"einheit":"","preis_cent":100000}]}).json()["id"]
r=a.post(f"/api/admin/belege/{rid}/ausstellen",json={}); chk("Rechnung ausgestellt",r.status_code==200,r.text)
nr=a.get(f"/api/admin/belege/{rid}").json()["beleg"]["nummer"]
pdf=a.get(f"/api/admin/belege/{rid}/pdf").content
r=lesen("application/pdf",pdf); j=r.json() if r.status_code==200 else {}
chk("ZUGFeRD-PDF: ohne KI gelesen",r.status_code==200 and j.get("quelle")=="e-rechnung",r.text[:300])
f=j.get("felder",{})
chk("Lieferant, Nummer, Datum",f.get("lieferant")=="Markentrix" and f.get("belegnummer")==nr and len(f.get("datum",""))==10,f)
chk("Beträge: 1000 netto, 1190 brutto, 19 %",f.get("netto")=="1000.00" and f.get("brutto")=="1190.00" and f.get("ust_satz")=="19",f)
# 2) XRechnung CII (nur XML)
cii=b"""<?xml version="1.0" encoding="UTF-8"?><rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100" xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100" xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
<rsm:ExchangedDocument><ram:ID>RE-2026-77</ram:ID><ram:TypeCode>380</ram:TypeCode><ram:IssueDateTime><udt:DateTimeString format="102">20261105</udt:DateTimeString></ram:IssueDateTime></rsm:ExchangedDocument>
<rsm:SupplyChainTradeTransaction><ram:ApplicableHeaderTradeAgreement><ram:SellerTradeParty><ram:Name>Druckerei Mueller GmbH</ram:Name></ram:SellerTradeParty></ram:ApplicableHeaderTradeAgreement>
<ram:ApplicableHeaderTradeSettlement><ram:ApplicableTradeTax><ram:CalculatedAmount>13.30</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode><ram:BasisAmount>70.00</ram:BasisAmount><ram:CategoryCode>S</ram:CategoryCode><ram:RateApplicablePercent>19.00</ram:RateApplicablePercent></ram:ApplicableTradeTax>
<ram:SpecifiedTradeSettlementHeaderMonetarySummation><ram:TaxBasisTotalAmount>70.00</ram:TaxBasisTotalAmount><ram:GrandTotalAmount>83.30</ram:GrandTotalAmount></ram:SpecifiedTradeSettlementHeaderMonetarySummation></ram:ApplicableHeaderTradeSettlement></rsm:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>"""
r=lesen("application/xml",cii); f=r.json().get("felder",{}) if r.status_code==200 else {}
chk("CII-XML gelesen",r.status_code==200 and f.get("lieferant")=="Druckerei Mueller GmbH" and f.get("belegnummer")=="RE-2026-77" and f.get("datum")=="2026-11-05" and f.get("brutto")=="83.30" and f.get("ust_satz")=="19",(r.text[:300]))
# 3) UBL mit zwei Steuersätzen
ubl=b"""<?xml version="1.0"?><Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
<cbc:ID>U-1</cbc:ID><cbc:IssueDate>2026-12-01</cbc:IssueDate><cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
<cac:AccountingSupplierParty><cac:Party><cac:PartyLegalEntity><cbc:RegistrationName>Papier AG</cbc:RegistrationName></cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>
<cac:TaxTotal><cac:TaxSubtotal><cbc:TaxableAmount>100.00</cbc:TaxableAmount><cac:TaxCategory><cbc:Percent>7</cbc:Percent></cac:TaxCategory></cac:TaxSubtotal><cac:TaxSubtotal><cbc:TaxableAmount>300.00</cbc:TaxableAmount><cac:TaxCategory><cbc:Percent>19</cbc:Percent></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>
<cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount>400.00</cbc:TaxExclusiveAmount><cbc:TaxInclusiveAmount>464.00</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
<cac:InvoiceLine><cbc:ID>1</cbc:ID><cac:Item><cbc:Name>Kopierpapier</cbc:Name></cac:Item></cac:InvoiceLine></Invoice>"""
r=lesen("application/xml",ubl); j=r.json() if r.status_code==200 else {}; f=j.get("felder",{})
chk("UBL gelesen, Nummer aus dem Kopf (nicht aus der Position)",r.status_code==200 and f.get("lieferant")=="Papier AG" and f.get("belegnummer")=="U-1" and f.get("brutto")=="464.00" and f.get("bezeichnung")=="Kopierpapier",r.text[:300])
chk("Mehrere Steuersaetze: groesster Satz + Hinweis",f.get("ust_satz")=="19" and "mehrere Steuersätze" in j.get("hinweis",""),j)
chk("Gutschrift wird gemeldet",lesen("application/xml",ubl.replace(b"<cbc:InvoiceTypeCode>380",b"<cbc:InvoiceTypeCode>381")).json().get("hinweis","").count("Gutschrift")==1)
# 4) Abwehr
chk("DOCTYPE/Entity abgelehnt",lesen("application/xml",b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><Invoice>&a;</Invoice>').status_code==422)
chk("Kein XML/Unsinn: 422",lesen("application/xml",b"<html><body>hallo, dies ist keine Rechnung und lange genug fuer den Mindestumfang von hundert Zeichen ....</body></html>").status_code==422)
chk("PDF ohne XML ohne KI-Schlüssel: bekannte Meldung",lesen("application/pdf",b"%PDF-1.4\n"+b"x"*200).status_code==400)
# 5) Speichern und Abruf
r=a.post("/api/admin/ausgaben",json={"datum":"2026-11-05","lieferant":"Druckerei Mueller GmbH","belegnummer":f"RE-{sfx}","brutto_cent":8330,"ust_satz":19,"kategorie":"sonstiges","datei":{"typ":"application/xml","daten":b64(cii)}})
chk("Mit XML-Datei gespeichert",r.status_code==200,r.text)
g=a.get(f"/api/admin/ausgaben/{r.json()['id']}/datei"); chk("XML als Download, nicht inline",g.status_code==200 and g.headers.get("content-disposition")=="attachment" and g.content==cii,dict(g.headers))
chk("Ohne Anmeldung kein Zugriff",httpx.post(B+"/api/admin/ausgaben/lesen",headers=H,json={"typ":"application/xml","daten":b64(cii)}).status_code in (401,403))
