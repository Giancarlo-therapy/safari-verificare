"""Compara capturile iOS de acum cu cele de la rularea anterioara (inainte/dupa o publicare).
Ignora bara de sus (ceasul si bateria se schimba mereu). Scrie un tabel in sumarul rularii si,
pentru paginile schimbate, o imagine alaturata: inainte | dupa | diferente."""
import os
import sys

from PIL import Image, ImageChops, ImageStat

NOU = sys.argv[1] if len(sys.argv) > 1 else "iesire/ios"
VECHI = sys.argv[2] if len(sys.argv) > 2 else "iesire/ios-anterior"
OUT = os.path.join(NOU, "comparatie")
BARA = 140  # pixeli de sus ignorati (bara de stare)
PRAG = 40   # diferenta de culoare (suma canalelor) de la care un pixel conteaza ca schimbat

def aliniaza(a, b):
    """Safari adauga uneori o bara de file (~40-80 px) deasupra paginii: gaseste decalajul vertical
    care potriveste cel mai bine cele doua capturi si taie amandoua la partea comuna."""
    k = 4
    ga = a.convert("L").resize((a.width // k, a.height // k))
    gb = b.convert("L").resize((b.width // k, b.height // k))
    top, jos = BARA // k, int(ga.height * 0.62)  # partea de jos (banner cookie, bara Safari) nu se muta odata cu pagina: o ignoram
    best = (1e18, 0)
    for dy in range(-40, 41):
        if top + dy < 0 or jos + dy > gb.height:
            continue
        d = ImageChops.difference(ga.crop((0, top, ga.width, jos)), gb.crop((0, top + dy, gb.width, jos + dy)))
        m = ImageStat.Stat(d).mean[0]
        if m < best[0]:
            best = (m, dy)
    dy = best[1] * k
    limita = int(a.height * 0.62)
    h = min(limita, b.height - max(dy, 0)) if dy >= 0 else min(limita + dy, b.height)
    if dy >= 0:
        return a.crop((0, BARA, a.width, h)), b.crop((0, BARA + dy, b.width, h + dy)), dy
    return a.crop((0, BARA - dy, a.width, h - dy)), b.crop((0, BARA, b.width, h)), dy


linii = ["", "## Comparatie cu rularea anterioara (iOS)", "", "| Pagina | Schimbat | Verdict |", "|---|---|---|"]
if not os.path.isdir(VECHI):
    linii.append("| (toate) | | nu exista o rulare anterioara cu care sa compar |")
else:
    os.makedirs(OUT, exist_ok=True)
    for f in sorted(os.listdir(NOU)):
        if not f.endswith(".png"):
            continue
        cale_veche = os.path.join(VECHI, f)
        if not os.path.exists(cale_veche):
            linii.append(f"| {f[:-4]} | | nou, fara termen de comparatie |")
            continue
        a = Image.open(cale_veche).convert("RGB")
        b = Image.open(os.path.join(NOU, f)).convert("RGB")
        if a.size != b.size:
            linii.append(f"| {f[:-4]} | | dimensiune schimbata {a.size} -> {b.size} |")
            continue
        ca, cb, decalaj = aliniaza(a, b)
        d = ImageChops.difference(ca, cb).convert("L").point(lambda v: 255 if v * 3 > PRAG else 0)
        schimbat = sum(1 for v in d.getdata() if v) / (d.width * d.height) * 100
        verdict = "la fel" if schimbat < 0.2 else ("diferente mici" if schimbat < 5 else "DIFERENTE MARI")
        linii.append(f"| {f[:-4]} | {schimbat:.2f} % | {verdict}" + (f" (decalaj de {decalaj} px, probabil bara de file Safari)" if decalaj else "") + " |")
        if schimbat >= 0.2:
            h = 900
            s = lambda im: im.resize((int(im.width * h / im.height), h))
            sa, sb, sd = s(ca), s(cb), s(d.convert("RGB"))
            m = Image.new("RGB", (sa.width * 3 + 40, h), (30, 30, 30))
            m.paste(sa, (0, 0)); m.paste(sb, (sa.width + 20, 0)); m.paste(sd, (sa.width * 2 + 40, 0))
            m.save(os.path.join(OUT, f[:-4] + "-comparatie.png"))

sumar = "\n".join(linii)
print(sumar)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(sumar + "\n")
