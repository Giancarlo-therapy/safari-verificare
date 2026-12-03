"""Safari real (safaridriver) pe macOS: masoara zoom-ul, depasirea orizontala si face capturi.
Fereastra e limitata de ecranul virtual al masinii; se noteaza latimea reala obtinuta."""
import json
import os
import time

from selenium import webdriver

pagini = json.load(open("pagini.json", encoding="utf-8"))["pagini"]
LATIMI = [1280, 1440, 1700, 1900, 2560]
OUT = "iesire/safari"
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
  agent: navigator.userAgent
};
"""

driver = webdriver.Safari()
rezultate = []
try:
    for pid, url in pagini:
        try:
            driver.get(url)
            driver.execute_script(
                "try{localStorage.setItem('cookie-consent', JSON.stringify({analytics:false,decidedAt:Date.now(),version:1}))}catch(e){}"
            )
            driver.get(url)
            time.sleep(5)
            for w in LATIMI:
                try:
                    driver.set_window_rect(0, 0, w, 1000)
                except Exception as e:  # fereastra poate refuza latimi peste ecran
                    rezultate.append({"pagina": pid, "latime_cerut": w, "eroare_fereastra": str(e)[:150]})
                    continue
                time.sleep(1.2)
                m = driver.execute_script(MASOARA)
                m.update({"pagina": pid, "latime_cerut": w})
                driver.save_screenshot(f"{OUT}/{pid}-{w}.png")
                rezultate.append(m)
        except Exception as e:
            rezultate.append({"pagina": pid, "eroare": str(e)[:200]})
finally:
    driver.quit()

json.dump(rezultate, open(f"{OUT}/rezultate.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)

linii = [
    "## Safari real pe macOS (safaridriver)",
    "",
    "| Pagina | Cerut | Obtinut | zoom | iese | text px | ecran |",
    "|---|---|---|---|---|---|---|",
]
for r in rezultate:
    if "eroare" in r or "eroare_fereastra" in r:
        linii.append(f"| {r['pagina']} | {r.get('latime_cerut', '')} | EROARE | {r.get('eroare') or r.get('eroare_fereastra')} | | | |")
    else:
        linii.append(
            f"| {r['pagina']} | {r['latime_cerut']} | {r['innerWidth']} | {r['zoom']} | {r['iese']} | {r['textPx']} | {r['ecran']} |"
        )
if rezultate and "agent" in rezultate[0]:
    linii += ["", f"Agent: `{rezultate[0]['agent']}`"]
sumar = "\n".join(linii)
print(sumar)
if os.environ.get("GITHUB_STEP_SUMMARY"):
    open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(sumar + "\n")
