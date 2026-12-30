#!/usr/bin/env bash
# Baut die Website und packt dist/ als markentrix-website.zip (Dateien direkt im Wurzelverzeichnis der ZIP).
# Die ZIP ist das Übergabeformat für veroeffentlichen.bat (docs/server). Aufruf: tools/paket.sh [Zielordner]
set -euo pipefail
cd "$(dirname "$0")/.."
python3 tools/qa.py   # Qualitäts-Gate: bricht bei Fehlern ab (docs/QUALITAETSREGELN.md)
python3 tools/build.py   # qa.py baut zwischendurch mit anderem Datum, deshalb zum Schluss normal bauen
# Ende-zu-Ende-Test mit echtem PHP (Formulare, Website-Check, Mails gegen einen lokalen Mailserver, PHP-Fehlerprotokoll): bricht bei Fehlern ab.
# Ohne php, node oder Playwright (PW_DIR) wird er übersprungen, das steht dann deutlich in der Ausgabe und im Prüfbericht.
if command -v php >/dev/null && command -v node >/dev/null && [ -d "${PW_DIR:-/opt/node-tools}/node_modules/playwright" ]; then
  PW_DIR="${PW_DIR:-/opt/node-tools}" python3 tools/tests/ende-zu-ende.py
else
  echo "ACHTUNG: Ende-zu-Ende-Test übersprungen (php, node oder Playwright fehlt). Vor dem Hochladen nachholen: python3 tools/tests/ende-zu-ende.py" >&2
fi
outdir="$(cd "${1:-.}" && pwd)"
out="$outdir/markentrix-website.zip"
rm -f "$out"
(cd dist && zip -qr -X "$out" . -x '.DS_Store' '*/.DS_Store')
echo "$(unzip -l "$out" | tail -1 | awk '{print $2}') Dateien → $out"
