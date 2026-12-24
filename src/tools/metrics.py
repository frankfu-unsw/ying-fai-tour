"""Work out the floor-comparison figures for every flat on every floor, and write them to ../metrics.json.

The page's own code does the work (window.__tour.flatFigures: the best sea view in degrees, hours of direct sun on
21 Dec reaching any window, hours of direct sun after 1 pm on 21 Jun, and the share of open sky from the living room,
each flat as handed over, without the tree canopy), in headless Chrome, from the built ../../index.html. The wider
terrain of Hong Kong isn't loaded here; checked against a run with it loaded, the figures come out the same.
Run it after anything that changes those figures, then build again:  python3 tools/metrics.py && python3 build.py
Needs Playwright (pip) and Chrome, plus three.js r128 and OrbitControls, which it fetches from GitHub once.
"""
import asyncio, json, os, sys, urllib.request
from playwright.async_api import async_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.dirname(HERE); REPO = os.path.dirname(SRC)
CACHE = os.path.join(HERE, '.cache'); os.makedirs(CACHE, exist_ok=True)
LIBS = {'three.min.js': 'https://raw.githubusercontent.com/mrdoob/three.js/r128/build/three.min.js',
        'OrbitControls.js': 'https://raw.githubusercontent.com/mrdoob/three.js/r128/examples/js/controls/OrbitControls.js'}
for f, u in LIBS.items():
    if not os.path.exists(os.path.join(CACHE, f)): urllib.request.urlretrieve(u, os.path.join(CACHE, f))
JOB = """async () => {
  const T = window.__tour, ids = Object.keys(YF.FLATKEY).sort((a, b) => a[0].localeCompare(b[0]) || (+a.slice(1)) - (+b.slice(1))), out = {};
  for (const id of ids) {
    const f0 = T.forFlat(id, 1, () => T.floor), f1 = T.forFlat(id, 99, () => T.floor), rows = [f0];
    for (let F = f0; F <= f1; F++) { const f = T.flatFigures(id, F); rows.push([f.sea, Math.round(f.dec * 10), Math.round(f.pm * 10), Math.round(f.sky * 100)]); }
    out[id] = rows;
  }
  return out;
}"""
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME', '/usr/bin/google-chrome'), args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = await b.new_page(viewport={'width': 1000, 'height': 700})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        async def route(r):
            u = r.request.url
            if u.startswith('https://yingfai.test/'): return await r.fulfill(path=os.path.join(REPO, 'index.html'))
            for f in LIBS:
                if u.endswith(f): return await r.fulfill(path=os.path.join(CACHE, f), content_type='application/javascript')
            return await r.abort()
        await pg.route('**/*', route)
        await pg.add_init_script("try{localStorage.setItem('yf-map','simple')}catch(e){}")
        await pg.goto('https://yingfai.test/index.html'); await pg.wait_for_timeout(6000)
        out = await pg.evaluate(JOB)
        await b.close()
        if errs: sys.exit('page errors: ' + '; '.join(errs))
    open(os.path.join(SRC, 'metrics.json'), 'w').write(json.dumps(out, separators=(',', ':')))
    print(len(out), 'flats,', sum(len(v) - 1 for v in out.values()), 'flat-floors')
asyncio.run(main())
