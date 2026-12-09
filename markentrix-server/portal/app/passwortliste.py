"""Passwortprüfung ohne Internet: häufige und leicht zu erratende Passwörter werden abgelehnt (lokale Liste, nichts wird an Dritte gesendet)."""
import re

HAEUFIG = set("""
passwort password passwort1 passwoerter geheim geheim123 admin administrator qwertz qwerty qwertzuiop qwertyuiop asdfgh asdfghjkl yxcvbn zxcvbnm
test testtest testen hallo hallo123 hallowelt willkommen welcome login letmein monkey dragon master sunshine princess football baseball iloveyou
abc123 abcdef abcdefgh abcdefghij abcd1234 aaaaaa aaaaaaaa zzzzzz secret secret123 changeme changeit default guest user root toor
fussball bayern borussia hamburg berlin muenchen celle hannover deutschland sommer winter fruehling herbst schatz schatzi liebe ichliebedich
sonnenschein superman batman spiderman starwars pokemon minecraft fortnite computer internet google facebook instagram whatsapp
markentrix markentrix1 markentrix123 portal portal123 kunde kunden vertrieb vertrieb123 inhaber inhaber123 handwerk werkstatt
michael thomas andreas stefan christian daniel sebastian alexander jennifer jessica nicole sabine petra
1234 12345 123456 1234567 12345678 123456789 1234567890 12345678910 11111111 00000000 0123456789 987654321 9876543210 123123123 112233445566
password1 password12 password123 password1234 qwerty123 qwertz123 welcome1 welcome123 hallo1234 test1234 admin123 admin1234 abc12345
""".split())
FOLGEN = ("0123456789", "1234567890", "9876543210", "abcdefghijklmnopqrstuvwxyz", "qwertzuiopasdfghjkl", "qwertyuiopasdfghjkl", "yxcvbnm")


def zu_einfach(pw: str) -> bool:
    """True, wenn das Passwort auf einer Liste häufiger Passwörter steht (auch mit angehängten Ziffern und Zeichen), nur aus einer Wiederholung oder Tastaturfolge besteht."""
    p = pw.lower()
    kern = re.sub(r"^[^a-zäöüß]+|[^a-zäöüß]+$", "", p)          # führende und angehängte Ziffern/Zeichen weg: „Passwort2026!“ → „passwort“
    if p in HAEUFIG or (kern and kern in HAEUFIG):
        return True
    if len(set(p)) <= 2:
        return True
    return any(len(p) >= 8 and p in f or (len(p) >= 8 and p[::-1] in f) for f in FOLGEN)
