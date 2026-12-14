"""Compare a render with the private Apple stills. Needs FFmpeg, NumPy, Pillow.
Usage: python scripts/4-compare-with-source.py [film.mp4 | ffmpeg concat list .txt]   (default: the lossless C++ colour film)
Reads work/reference-private/capture.json, made by scripts/3-capture-source-stills.js.
"""
import base64, io, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / 'work/reference-private'
film = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'work/cpp/colour.txt'
BIG = [48, 100, 140, 214, 294, 407, 440, 553]
GRID = list(range(0, 551, 10))
SHOTS = [('atrium', 0, 107), ('descent', 107, 257), ('crossing', 257, 335), ('return', 335, 465), ('stage', 465, 554)]

cap = json.loads((REF / 'capture.json').read_text(encoding='utf-8'))
assert all(want == got for want, got, _ in cap['log']), 'a captured still is not the requested frame'
assert [x[0] for x in cap['log']] == BIG + GRID, 'frame list changed'

def source(key, name):
    im = Image.open(io.BytesIO(base64.b64decode(cap[key].split(',')[1]))).convert('RGB')
    im.save(REF / name)
    return im

def render(frames, w, h):
    pick = '+'.join(f'eq(n,{f})' for f in frames)
    src = ['-f', 'concat', '-safe', '0'] if film.suffix == '.txt' else []
    vf = f"settb=1/1000,setpts=N,select='{pick}',scale={w}:{h}:flags=area:in_color_matrix=bt709,format=rgb24"
    raw = subprocess.check_output(['ffmpeg', '-v', 'error', *src, '-i', str(film), '-vf', vf,
                                   '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'])
    a = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
    assert len(a) == len(frames), f'{film} gave {len(a)} of {len(frames)} frames'
    return a

big = np.asarray(source('big', 'source-8-frames.png')).reshape(8, 540, 960, 3)
g = np.asarray(source('grid', 'source-56-frames.png'))
grid = np.stack([g[i // 8 * 180:(i // 8 + 1) * 180, i % 8 * 320:(i % 8 + 1) * 320] for i in range(56)])

name = film.stem if film.suffix != '.txt' else f'cpp-{film.stem}'
pair = np.concatenate([big, render(BIG, 960, 540)], axis=2)          # left = Apple, right = render
for k in (0, 4):
    Image.fromarray(pair[k:k + 4].reshape(-1, 1920, 3)).save(REF / f'side-by-side-{name}-{k // 4 + 1}.png')

rows = []
for f, a, b in zip(GRID, grid.astype(float), render(GRID, 320, 180).astype(float)):
    d, x, y = b - a, a.mean(2), b.mean(2)
    rows.append((f, abs(d).mean(), 10 * np.log10(255 ** 2 / (d ** 2).mean()), np.corrcoef(x.ravel(), y.ravel())[0, 1], *d.mean((0, 1))))
print(f"{'shot':10}{'n':>3}{'error':>8}{'PSNR':>7}{'match':>7}   mean R,G,B difference")
for s, a, b in SHOTS + [('all', 0, 554)]:
    q = np.array([r for r in rows if a <= r[0] < b]); m = q[:, 1:].mean(0)
    print(f'{s:10}{len(q):3}{m[0]:8.2f}{m[1]:7.2f}{m[2]:7.3f}   {m[3]:+.2f} {m[4]:+.2f} {m[5]:+.2f}')
w = min(rows, key=lambda r: r[3]); print(f'lowest match: frame {w[0]}, {w[3]:.3f}')
