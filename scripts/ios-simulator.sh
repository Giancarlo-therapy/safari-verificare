#!/usr/bin/env bash
# Safari de iOS in simulator (iPhone si iPad): deschide paginile si face capturi de ecran.
# Fiecare pas are limita de timp, ca un simulator blocat sa nu tina jobul pana la plafon.
# Stabilizat 4 dec 2026: dispozitiv mai usor (iPhone 17, nu Pro Max), Safari oprit intre pagini,
# reincercari, detectarea capturilor blocate (identice cu pagina de dinainte).
set -u
OUT="iesire/ios"
mkdir -p "$OUT"
LOG="$OUT/jurnal.txt"
SUM="${GITHUB_STEP_SUMMARY:-/dev/null}"
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

# Ruleaza o comanda cu limita de timp (secunde). macOS nu are `timeout`.
cu_limita() {
  local s="$1"; shift
  "$@" & local pid=$!
  ( sleep "$s"; kill -9 "$pid" 2>/dev/null ) & local w=$!
  wait "$pid" 2>/dev/null; local rc=$?
  kill "$w" 2>/dev/null; wait "$w" 2>/dev/null
  return $rc
}

xcrun simctl list devices available > "$OUT/dispozitive.txt" 2>&1
head -40 "$OUT/dispozitive.txt"

alege() {  # $1 = nume exact al dispozitivului; ia ultima versiune de iOS care il are
  python3 - "$1" <<'PY'
import json, subprocess, sys
nume = sys.argv[1]
data = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "devices", "available", "-j"]))
gasite = []
for runtime, devs in data["devices"].items():
    if "iOS" not in runtime and "iPadOS" not in runtime:
        continue
    for d in devs:
        if d["name"] == nume and d.get("isAvailable", True):
            gasite.append((runtime, d["name"], d["udid"]))
gasite.sort()
if gasite:
    print(gasite[-1][2] + "|" + gasite[-1][1])
PY
}

PAGINI=$(python3 -c "import json;print('\n'.join(p[0]+'|'+p[1] for p in json.load(open('pagini.json'))['pagini'][:6]))")

# Familie|nume exact al dispozitivului (un telefon obisnuit si o tableta mica)
for DISP in "iPhone|iPhone 17" "iPad|iPad mini (A17 Pro)"; do
  FAMILIE="${DISP%%|*}"; CAUTA="${DISP#*|}"
  INFO=$(alege "$CAUTA")
  if [ -z "$INFO" ]; then log "Niciun simulator $CAUTA"; continue; fi
  UDID="${INFO%%|*}"; NUME="${INFO#*|}"
  log "== $NUME ($UDID): pornesc"
  cu_limita 120 xcrun simctl boot "$UDID" || log "boot: cod $?"
  cu_limita 300 xcrun simctl bootstatus "$UDID" -b >/dev/null 2>&1 || log "bootstatus: cod $? (continui)"
  log "$NUME: pornit"
  sleep 10
  # incalzire: prima captura dupa pornire e lenta; o facem pe gol, cu limita mare, ca sa nu pice prima pagina
  cu_limita 60 xcrun simctl launch "$UDID" com.apple.mobilesafari >/dev/null 2>&1 || true
  sleep 8
  cu_limita 150 xcrun simctl io "$UDID" screenshot "$OUT/incalzire.png" >/dev/null 2>&1 || log "incalzire: cod $?"
  mv -f "$OUT/incalzire.png" "$OUT/incalzire.tmp" 2>/dev/null
  ULTIMA=""
  while IFS='|' read -r ID URL; do
    FISIER="$OUT/${FAMILIE}-${ID}.png"
    BUN=0
    for INCERCARE in 1 2 3; do
      cu_limita 30 xcrun simctl terminate "$UDID" com.apple.mobilesafari >/dev/null 2>&1 || true
      sleep 2
      cu_limita 60 xcrun simctl launch "$UDID" com.apple.mobilesafari >/dev/null 2>&1 || log "launch Safari: cod $?"
      sleep 5
      if ! cu_limita 45 xcrun simctl openurl "$UDID" "$URL"; then log "openurl esuat: $ID (incercarea $INCERCARE)"; sleep 5; continue; fi
      sleep $((12 + 6 * INCERCARE))
      if ! cu_limita 40 xcrun simctl io "$UDID" screenshot "$FISIER" >/dev/null 2>&1; then log "captura esuata: $FAMILIE $ID (incercarea $INCERCARE)"; continue; fi
      H=$(md5 -q "$FISIER" 2>/dev/null || true)
      if [ -n "$ULTIMA" ] && [ "$H" = "$ULTIMA" ]; then log "captura blocata (la fel ca pagina dinainte): $FAMILIE $ID (incercarea $INCERCARE)"; continue; fi
      ULTIMA="$H"; BUN=1; log "captura ok: $FAMILIE $ID (incercarea $INCERCARE)"; break
    done
    if [ "$BUN" = 0 ]; then mv -f "$FISIER" "$FISIER.esuat" 2>/dev/null; log "FARA CAPTURA: $FAMILIE $ID"; fi
  done <<< "$PAGINI"
  cu_limita 60 xcrun simctl shutdown "$UDID" || true
  echo "- $NUME: $(ls "$OUT"/${FAMILIE}-*.png 2>/dev/null | wc -l | tr -d ' ') capturi din 6" >> "$SUM"
done
ls -la "$OUT"
