"""python scripts/build-site.py : README.md -> README.html, and the public site -> work/site (the gh-pages branch). The website data is compressed."""
import glob, gzip, json, os, re, shutil, sys
from concurrent.futures import ProcessPoolExecutor
import markdown
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SITE = f'{ROOT}/work/site'; PAGES = 'https://az9713.github.io/parkour-three-renders/'
CSS = '''body{margin:0;background:#0f172a;color:#cbd5e1;font:16px/1.6 system-ui,sans-serif}main{max-width:1100px;margin:auto;padding:24px 16px 64px}h1,h2,h3,strong{color:#e2e8f0}h2{margin-top:2em;border-bottom:1px solid #334155;padding-bottom:.3em}a{color:#2dd4bf}:focus-visible{outline:2px solid #fb923c}video{width:100%;display:block;border-radius:8px}pre{background:#1e293b;padding:16px;border-radius:8px;overflow-x:auto}code{background:#1e293b;padding:.1em .3em;border-radius:4px;overflow-wrap:anywhere}pre code{padding:0}table{border-collapse:collapse;display:block;overflow-x:auto}th,td{border:1px solid #334155;padding:8px 14px;text-align:left}th{background:#1e293b;color:#e2e8f0}'''
def page():
    t = open(f'{ROOT}/README.md', encoding='utf8').read()
    t, n = re.subn(r'<!-- player -->.*?<!-- /player -->', '<video src="work/side-by-side.mp4" controls loop muted playsinline preload="metadata" aria-label="Six films at the same time"></video>', t, flags=re.S); assert n == 1
    h = markdown.markdown(t.replace(PAGES + 'work/', 'work/').replace('](DEVELOPMENT-JOURNEY.md)', '](https://github.com/az9713/parkour-three-renders/blob/main/DEVELOPMENT-JOURNEY.md)'), extensions=['tables', 'fenced_code', 'sane_lists', 'toc'])
    open(f'{ROOT}/README.html', 'w', encoding='utf8', newline='\n').write(f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><title>Parkour film in three pipelines</title><!-- made by scripts/build-site.py --><style>{CSS}</style></head><body><main>\n{h}\n</main></body></html>\n')
def pack(p):
    q = f'{SITE}/{os.path.relpath(p, ROOT)}.gz'.replace('\\', '/')
    if not os.path.exists(q): open(q, 'wb').write(gzip.compress(open(p, 'rb').read(), 9, mtime=0))
if __name__ == '__main__':
    page()
    if sys.argv[1:] == ['page']: sys.exit()
    for d in ('work', 'web/vendor', 'web/data/actor', 'web/data/sets'): os.makedirs(f'{SITE}/{d}', exist_ok=True)
    shutil.copy(f'{ROOT}/README.html', f'{SITE}/README.html'); shutil.copy(f'{ROOT}/README.html', f'{SITE}/index.html'); open(f'{SITE}/.nojekyll', 'w').close()
    shutil.copy(f'{ROOT}/LICENSE-cpp-3d-styles.txt', SITE)
    for p in glob.glob(f'{ROOT}/work/*.mp4'): shutil.copy(p, f'{SITE}/work')
    for p in ('index.html', 'engine.js'): shutil.copy(f'{ROOT}/web/{p}', f'{SITE}/web')
    shutil.copytree(f'{ROOT}/web/vendor', f'{SITE}/web/vendor', dirs_exist_ok=True); shutil.copytree(f'{ROOT}/web/data/plates', f'{SITE}/web/data/plates', dirs_exist_ok=True)
    for p in glob.glob(f'{ROOT}/web/data/sets/*.webp'): shutil.copy(p, f'{SITE}/web/data/sets')
    m = json.load(open(f'{ROOT}/web/data/frames.json')); json.dump({**m, 'gz': True}, open(f'{SITE}/web/data/frames.json', 'w'), separators=(',', ':'))
    with ProcessPoolExecutor(4) as ex: list(ex.map(pack, glob.glob(f'{ROOT}/web/data/*/*.bin'), chunksize=8))
    print(sum(os.path.getsize(os.path.join(a, f)) for a, _, c in os.walk(SITE) if '.git' not in a for f in c) / 1e6, 'MB (Pages limit: 1000)')
