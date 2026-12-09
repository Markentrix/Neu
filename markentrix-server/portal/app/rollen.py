"""Vertriebs-Unterrollen (Setter, Closer, beides, Leiter) und die Provisionsaufteilung dazu.
Alles ab Werk aus: ohne Einstellung im Admin ändert sich keine Provision."""
from . import einstellungen

ROLLEN = ("setter", "closer", "beides", "leiter")
ROLLEN_TEXT = {"setter": "Setter", "closer": "Closer", "beides": "Setter und Closer", "leiter": "Vertriebsleiter (Setter und Closer)"}


def einstellung(cur) -> dict:
    e = einstellungen.lesen(cur, "vertrieb_rollen") or {}
    return {"aufteilung_aktiv": bool(e.get("aufteilung_aktiv")), "setter_anteil": min(100.0, max(0.0, float(e.get("setter_anteil", 25)))),
            "leiter_aktiv": bool(e.get("leiter_aktiv")), "leiter_prozent": min(100.0, max(0.0, float(e.get("leiter_prozent", 5))))}


def speichern(cur, aufteilung_aktiv: bool, setter_anteil: float, leiter_aktiv: bool, leiter_prozent: float):
    einstellungen.schreiben(cur, "vertrieb_rollen", {"aufteilung_aktiv": aufteilung_aktiv, "setter_anteil": setter_anteil, "leiter_aktiv": leiter_aktiv, "leiter_prozent": leiter_prozent})


def aufteilen(zeilen: list[dict], e: dict) -> list[dict]:
    """Erweitert die Basiszeilen (Provision für den Setter = Vertriebler am Kunden) um den Closer-Anteil und die Leiter-Provision.
    Setter und Closer teilen sich die Provision der Regel (Setter-Anteil in Prozent der Provision). Der Leiter bekommt zusätzlich
    einen Aufschlag auf die Basis, bezahlt von Markentrix, nicht aus dem Anteil des Vertrieblers."""
    aus = []
    for z in zeilen:
        z = {**z, "art": "laufend", "rolle": ""}
        closer = z.get("closer_id")
        if e["aufteilung_aktiv"] and closer and str(closer) != str(z["pid"]):
            s_betrag = round(z["betrag_cent"] * e["setter_anteil"] / 100)
            s_proz = round(float(z["prozent"]) * e["setter_anteil"] / 100, 2)
            aus.append({**z, "betrag_cent": s_betrag, "prozent": s_proz, "rolle": "Setter"})
            aus.append({**z, "pid": closer, "partner": z.get("closer_name") or "Closer", "betrag_cent": z["betrag_cent"] - s_betrag, "prozent": round(float(z["prozent"]) - s_proz, 2), "rolle": "Closer"})
        else:
            aus.append(z)
        if e["leiter_aktiv"]:
            leiter = z.get("leiter_closer_id") if (e["aufteilung_aktiv"] and closer) else z.get("leiter_setter_id")
            if leiter:
                aus.append({**z, "pid": leiter, "partner": z.get("leiter_closer_name") if (e["aufteilung_aktiv"] and closer) else z.get("leiter_setter_name"),
                            "art": "leiter", "rolle": "Leiter", "prozent": e["leiter_prozent"], "betrag_cent": round(z["basis_cent"] * e["leiter_prozent"] / 100)})
    return [x for x in aus if x["betrag_cent"] > 0]


def meine_anteile(cur, pid, kunden: list[dict]) -> None:
    """Ergänzt die Kundenliste eines Vertrieblers um seine Rolle am Kunden, das bisher Berechnete und eine Schätzung je Monat (1. Vertragsjahr).
    Die Schätzung nutzt die freigegebene Provisionsregel und die aktuellen Rollen-Einstellungen; verbindlich ist allein die Abrechnung."""
    e = einstellung(cur)
    cur.execute("SELECT prozent FROM provisionsregeln WHERE art='laufend' AND status='freigegeben' AND von_monat<=1 AND (bis_monat IS NULL OR bis_monat>=1) ORDER BY von_monat DESC LIMIT 1")
    regel = cur.fetchone()
    for k in kunden:
        setter = str(k["vertriebspartner_id"] or "") == str(pid)
        closer = str(k["closer_id"] or "") == str(pid)
        k["rolle"] = "Setter und Closer" if (setter and closer) or (setter and not k["closer_id"]) else ("Setter" if setter else "Closer")
        cur.execute("SELECT coalesce(sum(betrag_cent),0)::bigint AS s FROM provisionen WHERE vertriebspartner_id=%s AND kunden_id=%s AND status<>'storniert'", (str(pid), k["id"]))
        k["verdient_cent"] = cur.fetchone()["s"]
        k["erwartet_monat_cent"] = None
        if regel and not k.get("referenzkunde"):
            cur.execute("SELECT coalesce(sum(monatlich_cent - rabatt_cent),0)::bigint AS b FROM buchungen WHERE kunden_id=%s AND status IN ('beauftragt','in_einrichtung','aktiv') AND monatlich_cent > 0", (k["id"],))
            basis = cur.fetchone()["b"]
            cur.execute("SELECT provision_j1 FROM vertriebspartner WHERE id=%s", (k["vertriebspartner_id"],))
            eigen = cur.fetchone()
            satz = float(eigen["provision_j1"]) if eigen and eigen["provision_j1"] is not None else float(regel["prozent"])   # persönlicher Satz (Jahr 1), sonst Standardregel
            voll = basis * satz / 100
            anteil = 1.0
            if e["aufteilung_aktiv"] and k["closer_id"] and str(k["closer_id"]) != str(k["vertriebspartner_id"]):
                anteil = e["setter_anteil"] / 100 if setter else 1 - e["setter_anteil"] / 100
            if basis > 0:
                k["erwartet_monat_cent"] = round(voll * anteil)
