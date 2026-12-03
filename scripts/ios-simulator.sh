#!/usr/bin/env bash
# Safari de iOS in simulator (iPhone si iPad): deschide paginile si face capturi de ecran.
# Fiecare pas are limita de timp, ca un simulator blocat sa nu tina jobul pana la plafon.
set -u
OUT="iesire/ios"
mkdir -p "$OUT"
LOG="$OUT/jurnal.txt"
SUM="${GITHUB_STEP_SUMMARY:-/dev/null}"
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$LOG"; }

# Rulează o comandă cu limită de timp (secunde). macOS nu are `timeout`.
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

alege() {  # $1 = prefix nume (iPhone / iPad)
  python3 - "$1" <<'PY'
import json, subprocess, sys
pref = sys.argv[1]
data = json.loads(subprocess.check_output(["xcrun", "simctl", "list", "devices", "available", "-j"]))
gasite = []
for runtime, devs in data["devices"].items():
    if "iOS" not in runtime and "iPadOS" not in runtime:
        continue
    for d in devs:
        if d["name"].startswith(pref) and d.get("isAvailable", True):
            gasite.append((runtime, d["name"], d["udid"]))
gasite.sort()
if gasite:
    ultimul = gasite[-1][0]
    din_ultimul = [g for g in gasite if g[0] == ultimul]
    pro = [g for g in din_ultimul if "Pro" in g[1]]
    g = (pro or din_ultimul)[-1]
    print(g[2] + "|" + g[1])
PY
}

PAGINI=$(python3 -c "import json;print('\n'.join(p[0]+'|'+p[1] for p in json.load(open('pagini.json'))['pagini']))")

for FAMILIE in iPhone iPad; do
  INFO=$(alege "$FAMILIE")
  if [ -z "$INFO" ]; then log "Niciun simulator $FAMILIE"; continue; fi
  UDID="${INFO%%|*}"; NUME="${INFO#*|}"
  log "== $NUME ($UDID): pornesc"
  cu_limita 120 xcrun simctl boot "$UDID" || log "boot: cod $?"
  cu_limita 300 xcrun simctl bootstatus "$UDID" -b >/dev/null 2>&1 || log "bootstatus: cod $? (continui)"
  log "$NUME: pornit"
  cu_limita 60 xcrun simctl launch "$UDID" com.apple.mobilesafari >/dev/null 2>&1 || log "launch Safari: cod $?"
  sleep 8
  # consimtamantul pentru cookie-uri nu se poate pune in Safari iOS; capturile pot avea banner
  while IFS='|' read -r ID URL; do
    cu_limita 30 xcrun simctl openurl "$UDID" "$URL" || log "openurl esuat: $ID"
    sleep 14
    if cu_limita 40 xcrun simctl io "$UDID" screenshot "$OUT/${FAMILIE}-${ID}.png"; then
      log "captura ok: $FAMILIE $ID"
    else
      log "captura esuata: $FAMILIE $ID"
    fi
  done <<< "$PAGINI"
  cu_limita 60 xcrun simctl shutdown "$UDID" || true
  echo "- $NUME: $(ls "$OUT"/${FAMILIE}-*.png 2>/dev/null | wc -l | tr -d ' ') capturi" >> "$SUM"
done
ls -la "$OUT"
