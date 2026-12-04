"""Safari real (safaridriver) pe macOS: masoara zoom-ul, depasirea orizontala si face capturi.
Fereastra e limitata de ecranul virtual al masinii; se noteaza latimea reala obtinuta."""
import json
import os
import subprocess
import sys
import time

from selenium import webdriver

BAZA = os.environ.get("BAZA", "").rstrip("/")
QS = os.environ.get("BAZA_QS", "")
SESIUNE = os.environ.get("SESIUNE_CLIENT", "")
_date = json.load(open("pagini.json", encoding="utf-8"))
PARTE = int(os.environ.get("PARTE", "0") or 0)
PARTI = int(os.environ.get("PARTI", "1") or 1)
# zona de clienti (cu sesiune) se testeaza doar in prima parte
PORTAL = [] if (BAZA or not SESIUNE or PARTE != 0) else [[i, u] for i, u in _date.get("portal", [])]
pagini = [[i, (u.replace("https://www.giancarlocristea.com", BAZA) if BAZA else u) + (("&" if "?" in u else "?") + QS if BAZA and QS else "")] for i, u in json.load(open("pagini.json", encoding="utf-8"))["pagini"]]
pagini = [p for n, p in enumerate(pagini) if n % PARTI == PARTE]
LATIMI = [1280, 1440, 1700, 1900, 2560]
OUT = f"iesire/safari-{PARTE}"
os.makedirs(OUT, exist_ok=True)

MASOARA = """
const el = document.documentElement;
const t = document.querySelector('main p') || document.querySelector('p');
return {
  zoom: parseFloat(getComputedStyle(el).zoom || '1'),
  iese: el.scrollWidth - innerWidth,
  innerWidth: innerWidth,
  ecran: screen.width + 'x' + screen.height,
  dpr: devicePixelRatio,
  textPx: t ? parseFloat(getComputedStyle(t).fontSize) : null,
  textLatime: t ? Math.round(t.getBoundingClientRect().width) : null,
  cqi: CSS.supports('width', '1cqi'),
  agent: navigator.userAgent,
  cale: location.pathname,
  vis: document.visibilityState,
  focus: document.hasFocus(),
  bodyOpacity: getComputedStyle(document.body).opacity,
  ascunse: Array.from(document.querySelectorAll('main *, header *')).filter(e => parseFloat(getComputedStyle(e).opacity) < 0.05).length,
  total: document.querySelectorAll('main *, header *').length,
  grila: (function(){ var g = document.querySelector('.blog-grid'); if (!g) return null; var cs = getComputedStyle(g); var lant = []; var e = g; while (e && e !== document.documentElement) { var r = e.getBoundingClientRect(); lant.push([e.tagName, String(e.className).slice(0, 40), Math.round(r.left), Math.round(r.width), getComputedStyle(e).overflowX, getComputedStyle(e).display]); e = e.parentElement; } return {cols: cs.gridTemplateColumns, width: cs.width, clientW: document.documentElement.clientWidth, lant: lant.slice(0, 9), copii: Array.from(g.children).map(function(c){ var r = c.getBoundingClientRect(); return Math.round(r.left) + ':' + Math.round(r.width); })}; })(),
  culpabili: Array.from(document.querySelectorAll('body *')).map(e => ({e: e, r: e.getBoundingClientRect()})).filter(x => x.r.right > innerWidth + 2 && x.r.width > 0).sort((a, b) => b.r.right - a.r.right).slice(0, 8).map(x => ({tag: x.e.tagName, id: x.e.id, cls: String(x.e.className).slice(0, 90), right: Math.round(x.r.right), width: Math.round(x.r.width), pos: getComputedStyle(x.e).position, parentOvx: x.e.parentElement ? getComputedStyle(x.e.parentElement).overflowX : ''}))
};
"""

def activeaza():
    subprocess.run(['osascript', '-e', 'tell application "Safari" to activate'], check=False)

RAF = """
const done = arguments[arguments.length - 1];
let n = 0; const t = performance.now();
function f(){ n++; if (performance.now() - t < 600) requestAnimationFrame(f); else done(n); }
requestAnimationFrame(f);
"""

driver = webdriver.Safari()
driver.set_script_timeout(10)
activeaza()
rezultate = []
try:
    for pid, url in pagini + PORTAL:
        try:
            if PORTAL and url == PORTAL[0][1] and pid == PORTAL[0][0]:
                driver.get("https://www.giancarlocristea.com/robots.txt")
                driver.add_cookie({"name": "__session", "value": SESIUNE, "path": "/"})
            driver.get(url)
            driver.execute_script(
                "try{localStorage.setItem('cc_consent', JSON.stringify({necessary:true,analytics:false,debugging:false,ts:Date.now(),version:1}))}catch(e){}"
            )
            driver.get(url)
            activeaza()
            time.sleep(8)
            for w in LATIMI:
                try:
                    driver.set_window_rect(0, 0, w, 1000)
                except Exception as e:  # fereastra poate refuza latimi peste ecran
                    rezultate.append({"pagina": pid, "latime_cerut": w, "eroare_fereastra": str(e)[:150]})
                    continue
                time.sleep(1.2)
                m = driver.execute_script(MASOARA)
                m['raf600ms'] = driver.execute_async_script(RAF)
                m.update({"pagina": pid, "latime_cerut": w})
                if any(pid == i for i, _ in PORTAL) and "portal" not in m.get("cale", ""):
                    m["sesiune_expirata"] = True
                driver.save_screenshot(f"{OUT}/{pid}-{w}.png")
                if not QS:  # captura de ecran intreg poate arata adresa cu token
                    subprocess.run(['screencapture', '-x', f"{OUT}/{pid}-{w}-ecran.png"], check=False)
                rezultate.append(m)
        except Exception as e:
            rezultate.append({"pagina": pid, "eroare": (str(e).replace(QS, "***") if QS else str(e))[:200]})
finally:
    driver.quit()

json.dump(rezultate, open(f"{OUT}/rezultate.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

linii = [
    "## Safari real pe macOS (safaridriver)",
    "",
    "| Pagina | Cerut | Obtinut | zoom | iese | text px | ecran | vis | rAF | ascunse/total |",
    "|---|---|---|---|---|---|---|---|---|---|",
]
for r in rezultate:
    if "eroare" in r or "eroare_fereastra" in r:
        linii.append(f"| {r['pagina']} | {r.get('latime_cerut', '')} | EROARE | {r.get('eroare') or r.get('eroare_fereastra')} | | | |")
    else:
        linii.append(
            f"| {r['pagina']} | {r['latime_cerut']} | {r['innerWidth']} | {r['zoom']} | {r['iese']} | {r['textPx']} | {r['ecran']} | {r['vis']} | {r['raf600ms']} | {r['ascunse']}/{r['total']} |"
        )
if rezultate and "agent" in rezultate[0]:
    linii += ["", f"Agent: `{rezultate[0]['agent']}`"]
sumar = "\n".join(linii)
print(sumar)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(sumar + "\n")

# Verdict: iese > 2 px pe orice pagina = problema (valorile negative sunt marginea barei de derulare).
# Fara nicio masuratoare valida = problema (Safari nu a pornit sau paginile nu s-au incarcat).
if any(r.get("sesiune_expirata") for r in rezultate):
    print("VERDICT: SESIUNEA DE TEST A ZONEI DE CLIENTI A EXPIRAT (reimprospateaz-o: mint_sesiune_client_mac.mjs)")
    sys.exit(1)
valide = [r for r in rezultate if "iese" in r]
probleme = [r for r in valide if r["iese"] > 2]
if not valide:
    print("VERDICT: NICIO MASURATOARE VALIDA")
    sys.exit(1)
if probleme:
    for r in probleme:
        print(f"VERDICT: {r['pagina']} la {r['latime_cerut']} px iese din ecran cu {r['iese']} px")
    sys.exit(1)
print(f"VERDICT: OK ({len(valide)} masuratori, nicio depasire)")
