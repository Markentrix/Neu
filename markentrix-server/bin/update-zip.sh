#!/usr/bin/env bash
# Wird von "mkctl update-zip" eingelesen (nicht direkt ausführen). Prüft und entpackt ein hochgeladenes Update-Paket.
# Bewusst ohne Sonderzeichen-Eingaben: der Aufruf ist  mkctl update-zip /root/markentrix-server-xxxx.zip

# Neueste Update-ZIP in /root oder im aktuellen Ordner
zip_finden() {
  local f
  f="$(ls -1t /root/markentrix-server-*.zip ./markentrix-server-*.zip 2>/dev/null | head -1 || true)"
  [ -n "$f" ] && echo "$f"
}

# Inhalt prüfen: gültige ZIP, genau ein Oberordner markentrix-server, install.sh und Portal-Code vorhanden, keine fremden Pfade
zip_pruefen() {
  local z="$1" liste
  [ -f "$z" ] || { echo "Datei nicht gefunden: $z"; return 1; }
  liste="$(python3 -m zipfile -l "$z" 2>/dev/null | awk 'NR>1{print $1}')" || true
  [ -n "$liste" ] || { echo "Das ist keine gültige ZIP-Datei: $z"; return 1; }
  if echo "$liste" | grep -Eq '(^/|(^|/)\.\.(/|$))'; then echo "Die ZIP enthält unzulässige Pfade und wird nicht entpackt."; return 1; fi
  if echo "$liste" | grep -Evq '^markentrix-server(/|$)'; then echo "Die ZIP hat nicht den erwarteten Aufbau (Ordner markentrix-server)."; return 1; fi
  echo "$liste" | grep -qx 'markentrix-server/install.sh' || { echo "Die ZIP enthält keine install.sh. Falsches Paket?"; return 1; }
  echo "$liste" | grep -qx 'markentrix-server/portal/app/main.py' || { echo "Die ZIP enthält keinen Portal-Code. Falsches Paket?"; return 1; }
  return 0
}

# Entpackt in einen neuen, leeren Ordner (nie über einen alten Stand drüber)
zip_entpacken() {
  local z="$1" ziel="$2"
  mkdir -p "$ziel" || return 1
  python3 -m zipfile -e "$z" "$ziel" >/dev/null 2>&1 || { echo "Entpacken fehlgeschlagen."; return 1; }
  [ -f "$ziel/markentrix-server/install.sh" ] || { echo "Nach dem Entpacken fehlt install.sh."; return 1; }
  return 0
}

# Alte entpackte Stände aufräumen: die letzten 3 bleiben
zip_aufraeumen() {
  local root="$1"
  # shellcheck disable=SC2012
  ls -1dt "$root"/mk-update-* 2>/dev/null | tail -n +4 | while read -r d; do rm -rf -- "$d"; done
}
