"""Completeaza pagini.json cu toate paginile publice din sitemap-ul site-ului live.
Paginile deja listate isi pastreaza numele; cele noi primesc un nume din adresa."""
import json
import re
import sys
import urllib.request

SITE = "https://www.giancarlocristea.com"
req = urllib.request.Request(SITE + "/sitemap.xml", headers={"User-Agent": "safari-verificare/1.0"})
try:
    xml = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
except Exception as e:  # sitemap-ul indisponibil nu opreste testul: raman paginile din fisier
    print("Sitemap indisponibil:", e, file=sys.stderr)
    sys.exit(0)

date = json.load(open("pagini.json", encoding="utf-8"))
existente = {u.rstrip("/"): i for i, u in date["pagini"]}
folosite = {i for i, _ in date["pagini"]}
noi = 0
for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
    loc = loc.strip()
    if not loc.startswith(SITE):
        continue
    if loc.rstrip("/") in existente:
        continue
    cale = loc[len(SITE):].strip("/")
    nume = re.sub(r"[^a-z0-9]+", "-", cale.lower()).strip("-") or "acasa"
    while nume in folosite:
        nume += "-x"
    folosite.add(nume)
    existente[loc.rstrip("/")] = nume
    date["pagini"].append([nume, loc])
    noi += 1
json.dump(date, open("pagini.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"pagini.json: {len(date['pagini'])} pagini publice ({noi} noi din sitemap) + {len(date.get('portal', []))} de portal")
