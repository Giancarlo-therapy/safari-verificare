#!/usr/bin/env bash
# Safari de iOS in simulator (iPhone si iPad): deschide paginile si face capturi de ecran.
set -u
OUT="iesire/ios"
mkdir -p "$OUT"

xcrun simctl list devices available | tee "$OUT/dispozitive.txt" | head -60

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
# cel mai nou runtime, apoi un model "Pro" daca exista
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
  if [ -z "$INFO" ]; then echo "Niciun simulator $FAMILIE"; continue; fi
  UDID="${INFO%%|*}"; NUME="${INFO#*|}"
  echo "== $NUME ($UDID)"
  xcrun simctl boot "$UDID" || true
  xcrun simctl bootstatus "$UDID" -b || true
  sleep 5
  while IFS='|' read -r ID URL; do
    xcrun simctl openurl "$UDID" "$URL"
    sleep 14
    xcrun simctl io "$UDID" screenshot "$OUT/${FAMILIE}-${ID}.png" || echo "captura esuata: $ID"
  done <<< "$PAGINI"
  xcrun simctl shutdown "$UDID" || true
  echo "- $NUME: capturi in $OUT/${FAMILIE}-*.png" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
done
ls -la "$OUT"
