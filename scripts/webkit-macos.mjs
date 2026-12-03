// WebKit (Playwright) pe macOS: masoara zoom-ul paginii, depasirea orizontala si face capturi
// la mai multe latimi de ecran. Doar pagini publice.
import { webkit } from 'playwright'
import fs from 'node:fs'

const BAZA = (process.env.BAZA || '').replace(/\/$/, '')
const { pagini: paginiOriginale } = JSON.parse(fs.readFileSync('pagini.json', 'utf8'))
const QS = process.env.BAZA_QS || ''
const pagini = paginiOriginale.map(([id, u]) => [id, (BAZA ? u.replace('https://www.giancarlocristea.com', BAZA) : u) + (BAZA && QS ? (u.includes('?') ? '&' : '?') + QS : '')])
const LATIMI = [[390, 844], [768, 1024], [1440, 900], [1920, 1080], [2048, 1152], [2560, 1440]]
const OUT = 'iesire/webkit'
fs.mkdirSync(OUT, { recursive: true })

const browser = await webkit.launch()
const rezultate = []
for (const [id, url] of pagini) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
  await ctx.addInitScript(() => {
    try { localStorage.setItem('cc_consent', JSON.stringify({ necessary: true, analytics: false, debugging: false, ts: Date.now(), version: 1 })) } catch {}
  })
  const page = await ctx.newPage()
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 })
    await page.waitForTimeout(4000)
    for (const [w, h] of LATIMI) {
      await page.setViewportSize({ width: w, height: h })
      await page.waitForTimeout(700)
      const m = await page.evaluate(() => {
        const el = document.documentElement
        const t = document.querySelector('main p') || document.querySelector('p')
        return {
          zoom: parseFloat(getComputedStyle(el).zoom || '1'),
          iese: el.scrollWidth - innerWidth,
          innerWidth,
          textPx: t ? parseFloat(getComputedStyle(t).fontSize) : null,
          textLatime: t ? Math.round(t.getBoundingClientRect().width) : null,
          cqi: CSS.supports('width', '1cqi'),
        }
      })
      await page.screenshot({ path: `${OUT}/${id}-${w}.jpg`, type: 'jpeg', quality: 70 })
      rezultate.push({ pagina: id, latime: w, ...m })
    }
  } catch (e) {
    rezultate.push({ pagina: id, eroare: (QS ? String(e).split(QS).join('***') : String(e)).slice(0, 200) })
  }
  await ctx.close()
}
await browser.close()
fs.writeFileSync(`${OUT}/rezultate.json`, JSON.stringify(rezultate, null, 2))

const linii = ['## WebKit pe macOS (Playwright)', '', '| Pagina | Latime | zoom | iese | text px | latime text |', '|---|---|---|---|---|---|']
for (const r of rezultate) {
  linii.push(r.eroare ? `| ${r.pagina} | EROARE | ${r.eroare} | | | |` : `| ${r.pagina} | ${r.latime} | ${r.zoom} | ${r.iese} | ${r.textPx} | ${r.textLatime} |`)
}
const sumar = linii.join('\n')
console.log(sumar)
if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, sumar + '\n')

// Verdict: iese > 2 px = problema; fara nicio masuratoare valida = problema.
const valide = rezultate.filter((r) => typeof r.iese === 'number')
const probleme = valide.filter((r) => r.iese > 2)
if (!valide.length) { console.log('VERDICT: NICIO MASURATOARE VALIDA'); process.exit(1) }
if (probleme.length) {
  for (const r of probleme) console.log(`VERDICT: ${r.pagina} la ${r.latime} px iese din ecran cu ${r.iese} px`)
  process.exit(1)
}
console.log(`VERDICT: OK (${valide.length} masuratori, nicio depasire)`)
