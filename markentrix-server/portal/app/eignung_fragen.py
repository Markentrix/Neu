"""Fragen und Auswertung des Vertriebler-Fragebogens (Setter oder Closer).
Drei Teile: (1) Was liegt dir? Entweder-oder ohne richtig und falsch, (2) Situationen mit Punkten (2 beste, 1 geht so, 0 schlecht), (3) Wunsch.
Die Punkte verlassen den Server nie. Das Ergebnis ist ein Vorschlag mit Begründung; die Rolle setzt der Admin."""
VERSION = 2

INTRO = [("Setter", "Du rufst Betriebe an, die uns noch nicht kennen. Das sind viele kurze Gespräche (2 bis 5 Minuten), oft mit Absagen. Ziel ist ein fester Termin für das Erstgespräch. Dir liegt das, wenn du schnell, freundlich und organisiert bist und eine Absage nicht mit nach Hause nimmst."),
         ("Closer", "Du führst die längeren Gespräche (30 bis 45 Minuten) mit Interessenten: Bedarf klären, Angebot erklären, Einwände behandeln, zum Abschluss führen. Das sind weniger Gespräche mit mehr Vorbereitung. Dir liegt das, wenn du gern zuhörst, nachfragst und sicher mit Preisen und Paketen umgehst.")]

# Teil 1: Neigung. Jede Option gehört zu einer Rolle (setter oder closer), 1 Punkt je Wahl. Keine richtige Antwort.
NEIGUNG = [
    {"id": "n1", "text": "Welcher Arbeitstag klingt für dich besser?",
     "optionen": [("a", "Viele kurze Gespräche an einem Tag, jedes Mal ein neuer Betrieb.", "setter"), ("b", "Wenige längere Gespräche, die ich gut vorbereitet habe.", "closer")]},
    {"id": "n2", "text": "Wobei fühlst du dich wohler?",
     "optionen": [("a", "Ein Gespräch freundlich eröffnen und schnell einen Termin verabreden.", "setter"), ("b", "Nachfragen, bis der echte Bedarf klar ist, und dann ein Angebot erklären.", "closer")]},
    {"id": "n3", "text": "Was motiviert dich mehr?",
     "optionen": [("a", "Jeden Tag sichtbar viele Termine zu sammeln.", "setter"), ("b", "Einen Kunden vom Gespräch bis zur Unterschrift zu begleiten.", "closer")]},
    {"id": "n4", "text": "Ein Gespräch endet mit einer klaren Absage. Was passt eher zu dir?",
     "optionen": [("a", "Ich nehme es sportlich und wähle gleich die nächste Nummer.", "setter"), ("b", "Ich überlege gern, was ich besser machen kann, und führe lieber weniger Gespräche dafür gründlicher.", "closer")]},
    {"id": "n5", "text": "Was liegt dir eher?",
     "optionen": [("a", "Schnell sein und bei Terminen und Rückrufen den Überblick behalten.", "setter"), ("b", "Pakete und Preise sicher erklären und über Einwände sprechen.", "closer")]},
]

# Teil 2: Situationen. achse: setter = Termine am Telefon; closer = Bedarf, Preis, Abschluss; grundlagen = Regeln und Ehrlichkeit.
FRAGEN = [
    {"id": "s1", "achse": "setter", "text": "Du rufst einen Werkstattinhaber an. Er nimmt ab und sagt nur „Ja?“. Wie beginnst du?",
     "optionen": [("a", "Ich nenne Namen und Firma, sage kurz, warum ich anrufe, und frage, ob es passt.", 2),
                  ("b", "Ich erkläre sofort ausführlich unser ganzes Angebot, solange er noch zuhört und nicht aufgelegt hat.", 0),
                  ("c", "Ich frage erst, wie es ihm geht, und rede kurz über das Wetter, um eine Verbindung aufzubauen.", 1),
                  ("d", "Ich sage, dass es nur heute eine einmalige Aktion gibt, damit er sofort aufmerksam wird.", 0)]},
    {"id": "s2", "achse": "setter", "text": "Ziel des Anrufs ist ein Termin. Der Inhaber sagt: „Schicken Sie mir einfach etwas per Mail.“ Was tust du?",
     "optionen": [("a", "Ich sage die Mail zu, frage, was ihn interessiert, schlage einen kurzen Termin vor und setze eine Wiedervorlage.", 2),
                  ("b", "Ich sage zu und schicke die Mail noch heute raus, denn mehr möchte er von mir gerade nicht haben.", 0),
                  ("c", "Ich sage ihm, dass eine Mail nichts bringt und er mir jetzt bitte kurz zuhören soll.", 0),
                  ("d", "Ich notiere die Mailadresse, schicke die Mail sofort und rufe in zwei Wochen noch einmal bei ihm an.", 1)]},
    {"id": "s3", "achse": "setter", "text": "Eine Mitarbeiterin sagt: „Der Chef steht gerade in der Werkstatt. Worum geht es denn?“ Was tust du?",
     "optionen": [("a", "Ich nenne kurz den Anlass, frage nach der besten Zeit für einen Anruf und setze eine Wiedervorlage.", 2),
                  ("b", "Ich sage, es sei eine persönliche Angelegenheit, damit sie mich sofort zum Chef durchstellt.", 0),
                  ("c", "Ich bitte sie, dem Chef auszurichten, dass er mich zurückrufen möchte, und lege dann auf.", 1),
                  ("d", "Ich erkläre ihr unser ganzes Angebot ausführlich, damit sie es dem Chef später genau weitergeben kann.", 0)]},
    {"id": "s4", "achse": "setter", "text": "Ein Interessent sagt: „Klingt ganz gut. Melden Sie sich nächste Woche mal.“ Was ist am besten?",
     "optionen": [("a", "Ich biete zwei feste Zeiten an („Dienstag 10 Uhr oder Mittwoch 15 Uhr?“) und trage den Termin ein.", 2),
                  ("b", "Ich sage „Gerne, ich melde mich dann nächste Woche bei Ihnen“ und merke mir die Sache im Kopf.", 0),
                  ("c", "Ich frage, wann es ihm besser passt, und bitte ihn, sich selbst bei mir zu melden.", 1),
                  ("d", "Ich frage, ob er jetzt schon fest zusagen möchte, damit hinterher gar nichts mehr offen bleibt.", 0)]},
    {"id": "s5", "achse": "setter", "text": "Du hast zehn Anrufe hintereinander ohne Termin geführt. Was tust du?",
     "optionen": [("a", "Ich mache kurz Pause, schaue, was gleich lief, und rufe danach ruhig weiter an.", 2),
                  ("b", "Ich rufe einfach noch schneller weiter an, denn irgendwann klappt es schon wieder von allein.", 1),
                  ("c", "Ich höre für heute auf, denn die Liste war ganz offensichtlich einfach schlecht gewählt.", 0),
                  ("d", "Ich dränge bei den nächsten Anrufen stärker, damit wenigstens einer zusagt.", 0)]},
    {"id": "s6", "achse": "setter", "text": "Wann hältst du das Ergebnis eines Gesprächs im Portal fest?",
     "optionen": [("a", "Direkt nach dem Gespräch: Bedarf, Einwand, Wiedervorlage.", 2),
                  ("b", "Abends gesammelt für alle Anrufe des Tages, solange ich noch alles im Kopf habe und Ruhe dafür finde.", 1),
                  ("c", "Nur bei Terminen, denn bei den übrigen Anrufen gibt es ja nichts Wichtiges zu notieren.", 0),
                  ("d", "Gar nicht, denn ich merke mir die Gespräche und fange am nächsten Tag neu an.", 0)]},
    {"id": "c1", "achse": "closer", "text": "Im Erstgespräch sagt der Inhaber: „Ich brauche eine neue Website. Was kostet das?“ Was tust du?",
     "optionen": [("a", "Ich frage zuerst, was die Website leisten soll und wie es heute läuft. Danach nenne ich den Preis.", 2),
                  ("b", "Ich nenne sofort das günstigste Paket, damit er auf keinen Fall wieder abspringt.", 0),
                  ("c", "Ich zeige die Preisliste und erkläre ihm alle Pakete nacheinander von klein bis groß, damit er alles kennt.", 1),
                  ("d", "Ich sage, den genauen Preis nennen wir erst nach der Unterschrift unter den Vertrag.", 0)]},
    {"id": "c2", "achse": "closer", "text": "Beim Angebot sagt der Kunde: „Das ist mir zu teuer.“ Was tust du?",
     "optionen": [("a", "Ich frage, womit er vergleicht und was ihm fehlt, und biete bei Bedarf ein kleineres Paket an.", 2),
                  ("b", "Ich biete sofort 20 Prozent Rabatt an, damit das Gespräch nicht doch noch kippt und er abspringt.", 0),
                  ("c", "Ich sage, dieser Preis gelte nur noch heute und danach werde es deutlich teurer für ihn.", 0),
                  ("d", "Ich wiederhole noch einmal alle Leistungen, damit er den Wert besser versteht.", 1)]},
    {"id": "c3", "achse": "closer", "text": "Der Kunde sagt, er wolle „irgendwas Modernes“ für seine Website. Was tust du?",
     "optionen": [("a", "Ich frage nach Beispielen, die ihm gefallen, und was Besucher auf der Seite tun sollen.", 2),
                  ("b", "Ich zeige ihm drei Beispielseiten und lasse ihn auswählen, was ihm davon am besten gefällt, bevor ich weiterfrage.", 1),
                  ("c", "Ich sage, modern sei bei uns ohnehin der Standard, und komme dann gleich zum Preis und den Paketen.", 0),
                  ("d", "Ich fülle die Lücken selbst aus und schreibe ihm ein Angebot nach meinem Geschmack.", 0)]},
    {"id": "c4", "achse": "closer", "text": "Der Kunde sagt: „Klingt gut, ich muss noch darüber nachdenken.“ Was ist dein nächster Schritt?",
     "optionen": [("a", "Ich frage, was er noch klären möchte, und vereinbare einen festen Termin für die Entscheidung.", 2),
                  ("b", "Ich erhöhe den Druck und sage, es sei in diesem Monat nur noch ein einziger Platz für ihn frei.", 0),
                  ("c", "Ich sage „Gerne, melden Sie sich einfach, wenn Sie so weit sind.“", 1),
                  ("d", "Ich schicke den Vertrag sofort zu und warte dann in Ruhe auf seine Unterschrift.", 0)]},
    {"id": "c5", "achse": "closer", "text": "Was tust du, bevor du in ein Abschlussgespräch gehst?",
     "optionen": [("a", "Ich lese Gesprächsbogen und Übergabe und bereite das passende Angebot vor.", 2),
                  ("b", "Ich bereite nichts Besonderes vor, denn im Gespräch ergibt sich das meiste von ganz allein.", 0),
                  ("c", "Ich gehe Preisliste und Folien noch einmal in Ruhe durch, damit ich alles sicher erklären kann.", 1),
                  ("d", "Ich schaue kurz bei Google nach der Firma, das reicht mir für den Einstieg.", 0)]},
    {"id": "c6", "achse": "closer", "text": "Im Termin merkst du: Die Inhaberin entscheidet nicht allein, ihr Geschäftspartner fehlt. Was tust du?",
     "optionen": [("a", "Ich vereinbare einen zweiten Termin, zu dem beide kommen.", 2),
                  ("b", "Ich führe das Gespräch ganz zu Ende und schicke ihr das Angebot, damit sie es dem Partner weitergeben kann.", 1),
                  ("c", "Ich dränge auf die Unterschrift, bevor der Partner später Einwände bringen kann.", 0),
                  ("d", "Ich beende das Gespräch und melde mich nicht wieder, denn sie kann ja nicht entscheiden.", 0)]},
    {"id": "r1", "achse": "grundlagen", "text": "Nach zwei Sätzen sagt der Inhaber deutlich: „Kein Interesse. Rufen Sie nicht mehr an.“ Was tust du?",
     "optionen": [("a", "Ich bedanke mich, verabschiede mich und trage „Kein Interesse“ im Portal ein. Er wird nicht wieder angerufen.", 2),
                  ("b", "Ich versuche es noch einmal und sage: „Darf ich nur kurz erklären, warum es sich für Sie wirklich lohnt?“", 0),
                  ("c", "Ich verabschiede mich höflich und probiere es in einem Monat noch einmal bei ihm.", 1),
                  ("d", "Ich lege auf und trage nichts ein, damit der Lead nicht gesperrt wird.", 0)]},
    {"id": "r2", "achse": "grundlagen", "text": "Der Kunde fragt, ob er mit der Website sicher mehr Anfragen bekommt. Was sagst du?",
     "optionen": [("a", "Ich sage ehrlich, dass es keine Garantie gibt, und was wir sicher liefern.", 2),
                  ("b", "Ich sage: „Ja, garantiert. Das haben bisher alle unsere Kunden gemerkt, auch gleich im ersten Monat.“", 0),
                  ("c", "Ich sage: „Das hängt von vielem ab, das kann ich Ihnen leider nicht sagen.“", 1),
                  ("d", "Ich sage: „Wer jetzt nicht handelt, verliert Monat für Monat Kunden an die Konkurrenz in Ihrer Stadt.“", 0)]},
    {"id": "r3", "achse": "grundlagen", "text": "Dir fällt auf, dass du einem Interessenten gestern einen falschen Preis genannt hast. Was tust du?",
     "optionen": [("a", "Ich melde es sofort an Markentrix und stelle es beim Kunden richtig, bevor etwas unterschrieben wird.", 2),
                  ("b", "Ich hoffe, dass es nicht auffällt, und sage von mir aus nichts, solange er nicht danach fragt.", 0),
                  ("c", "Ich korrigiere es erst im nächsten Gespräch, wenn es sich gerade anbietet.", 1),
                  ("d", "Ich halte an dem genannten Preis fest, damit der Kunde nicht verärgert ist.", 0)]},
]

# Teil 3: Wunsch (wird nicht bewertet, nur als Hinweis gespeichert und mitgewogen)
WUNSCH = {"id": "w1", "text": "Welche Aufgabe möchtest du am Anfang übernehmen?",
          "optionen": [("setter", "Setter: anrufen und Termine vereinbaren"), ("closer", "Closer: Gespräche führen und Angebote erklären"),
                       ("beides", "Beides, ich möchte es ausprobieren"), ("offen", "Das weiß ich noch nicht")]}

ANZAHL = len(NEIGUNG) + len(FRAGEN) + 1
MAX = {"setter": 12, "closer": 12, "grundlagen": 6, "neigung": len(NEIGUNG)}
MAX_V1 = {"setter": 8, "closer": 8, "grundlagen": 4, "neigung": 0}
VORSCHLAG_TEXT = {"setter": "Setter", "closer": "Closer", "beides": "Setter und Closer", "einarbeiten": "erst einarbeiten (Grundlagen oder beide Bereiche noch schwach)"}
GUT = 8   # ab 8 von 12 Punkten gilt ein Bereich als sicher


def bewerten(antworten: dict) -> dict:
    p = {"setter": 0, "closer": 0, "grundlagen": 0, "neigung_setter": 0, "neigung_closer": 0}
    for f in FRAGEN:
        for oid, _, pt in f["optionen"]:
            if oid == antworten.get(f["id"]):
                p[f["achse"]] += pt
    for n in NEIGUNG:
        for oid, _, rolle in n["optionen"]:
            if oid == antworten.get(n["id"]):
                p["neigung_" + rolle] += 1
    return p


def vorschlag(p: dict, wunsch: str = "offen") -> dict:
    """Rolle, Sicherheit (eindeutig oder knapp) und eine Begründung in Klartext für den Admin."""
    s, c, g, ns, nc = p["setter"], p["closer"], p["grundlagen"], p["neigung_setter"], p["neigung_closer"]
    fit_s, fit_c = s + ns + (1 if wunsch == "setter" else 0), c + nc + (1 if wunsch == "closer" else 0)
    d = fit_s - fit_c
    stark = "Setter" if ns > nc else "Closer"
    kopf = f"Setter {s}/12, Closer {c}/12, Grundlagen {g}/6. Neigung: {ns} für Setter, {nc} für Closer. Wunsch: {({'setter': 'Setter', 'closer': 'Closer', 'beides': 'beides', 'offen': 'offen'}).get(wunsch, 'offen')}."
    if g < 4 or (s < 6 and c < 6):
        return {"vorschlag": "einarbeiten", "sicherheit": "eindeutig", "begruendung": kopf + " Grundlagen oder beide Bereiche sind noch zu schwach: zuerst einarbeiten, dann erneut beurteilen."}
    s_ok, c_ok = s >= GUT, c >= GUT
    if s_ok and c_ok:
        if abs(d) >= 3:
            r, sich, warum = ("setter" if d > 0 else "closer"), "eindeutig", "Beide Bereiche sind stark, Neigung und Wunsch sprechen klar für eine Seite."
        elif s >= 10 and c >= 10 and ns in (2, 3):
            r, sich, warum = "beides", "knapp", "Beide Bereiche sind sehr stark und die Neigung ist ausgewogen. Beides ist möglich, besser zuerst mit einer Rolle starten."
        else:
            r = "setter" if d > 0 else "closer" if d < 0 else ("closer" if wunsch == "closer" else "setter")
            sich, warum = "knapp", "Beide Bereiche sind stark, Neigung und Wunsch liegen eng beieinander. Im Gespräch klären."
    elif s_ok or c_ok:
        r = "setter" if s_ok else "closer"
        passt = (ns >= 3) if s_ok else (nc >= 3)
        sich = "eindeutig" if passt else "knapp"
        warum = "Nur dieser Bereich ist sicher." + ("" if passt else f" Die Neigung zeigt eher {stark}: im Gespräch klären.")
    else:
        r = "setter" if d >= 0 else "closer"
        sich, warum = "knapp", "Kein Bereich ist sicher. Mit Begleitung in dieser Rolle starten und nach den ersten Wochen neu beurteilen."
    return {"vorschlag": r, "sicherheit": sich, "begruendung": kopf + " " + warum}
