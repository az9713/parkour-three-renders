"""Packs the shared scene for the browser.
python pack.py            writes the website data to web/data
pack.actor(f, full=True)  is also called by serve.py, which packs full meshes on request for the film"""
import os, sys, json, struct, subprocess, numpy as np, scene as S
OUT = os.path.join(S.ROOT, 'web', 'data')
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(l): return np.where(l <= .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-9) ** (1 / 2.4) - .055)

def albedo(c, part, plate):
    """same rule as render_blender.py: 60 % of the painted light leaves the cloth colour"""
    L = lin(c); y = L @ (.2126, .7152, .0722); out = L.copy()
    for k in range(1, 6):
        for warm in (False, True):
            i = (part == k) & ((c[:, 0].astype(int) > c[:, 2].astype(int) + 8) == warm)
            if i.any(): out[i] = L[i] * np.clip((np.median(y[i]) / np.maximum(y[i], 1e-4)) ** .6, .3, 3.5)[:, None]
    out *= np.where(part < 6, 1.25 if plate else 1.6, 1.12 if plate else 1.4)[:, None]
    return (srgb(out.clip(0, .9)) * 255 + .5).astype('u1')

def actor(f, full=False):
    """u32 verts, tris | f32 lo[3], step[3] | u16 pos[4] | i8 normal[4] | u8 rgb, part | f32 uv[2] | i16 motion[4] (1/64 unit) | u32 index"""
    a = S.read_actor(f)
    if a is None: return struct.pack('<2I6f', 0, 0, *[0.] * 6)
    p, n, t, part = a['p'], a['n'].copy(), a['t'], a['part'].astype(int); col = albedo(a['c'], part, S.shot(f)[0] in ('atrium', 'stage'))
    g = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); back = (g * n[t].sum(1)).sum(1) < 0; t = t.copy(); t[back] = t[back][:, [0, 2, 1]]
    keep = np.arange(len(p)); mv = a['v']
    if not full:
        # ponytail: vertex clustering, the mean of a cell stands for all; quadric decimation if silhouettes ever matter
        cell = S.size(f) * np.where(part >= 6, 3.6, 8.5); cell = np.maximum(cell, .9)
        q = np.round(p / cell[:, None]).astype('i8') + 4096; side = (np.abs(n).argmax(1) * 2 + (n[np.arange(len(n)), np.abs(n).argmax(1)] > 0)) * (part < 6)
        own = part << 4 | side
        _, first, weld = np.unique(np.round(p * 50).astype('i8') @ np.array([1 << 40, 1 << 20, 1]), return_index=True, return_inverse=True); rep = first[weld.ravel()]
        place = np.unique(((q[rep, 0] << 13 | q[rep, 1]) << 13 | q[rep, 2]) << 8 | own[rep], return_inverse=True)[1].ravel()  # points that coincide stay together: no cracks at seams
        key = place.astype('i8') << 8 | own
        _, keep, inv = np.unique(key, return_index=True, return_inverse=True); t = inv.ravel()[t]; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
        t = t[np.unique(np.sort(t, 1) @ np.array([1 << 40, 1 << 20, 1]), return_index=True)[1]]
        mean = lambda x, g=inv.ravel(): np.stack([np.bincount(g, x[:, k]) for k in range(3)], 1) / np.bincount(g)[:, None]
        p, n, mv, col = mean(p, place)[place[keep]], mean(n), mean(mv, place)[place[keep]], mean(col.astype(float)).round(); n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-6)
    lo, hi = p.min(0), p.max(0); st = np.maximum((hi - lo) / 65535, 1e-6); z = np.zeros((len(p), 1))
    return b''.join([struct.pack('<2I6f', len(p), len(t), *lo, *st), np.hstack([(p - lo) / st, z]).round().astype('<u2').tobytes(), np.hstack([n * 127, z]).round().astype('i1').tobytes(),
                     np.hstack([col, part[keep, None]]).astype('u1').tobytes(), a['uv'][keep].astype('<f4').tobytes(), np.hstack([mv * 64, z]).clip(-32767, 32767).round().astype('<i2').tobytes(), t.astype('<u4').tobytes()])

def sets(name, seg=False):
    """u32 verts, tris, edges | f32 pos[3] | f32 uv[2] | u8 rgb, class | u32 index | f32 edge[6]"""
    v, t, _ = S.read_set(name)
    if name == 'descent':
        for p, q in S.handles():
            x = np.zeros(len(p), S.VTX); x['p'] = p; x['uv'] = -1; x['c'] = (130, 130, 128, S.METAL); t = np.concatenate([t, (q + len(v)).astype('<u4')]); v = np.concatenate([v, x])
    e = creases(v['p'], t, v['c'][t[:, 0], 3]) if seg else np.zeros((0, 2, 3))
    return struct.pack('<3I', len(v), len(t), len(e)) + v['p'].tobytes() + v['uv'].tobytes() + v['c'].tobytes() + t.tobytes() + e.astype('<f4').tobytes()

def creases(p, t, cls):
    """feature edges: folds over 25 degrees, borders, changes of material (same rule as render_blender.py)"""
    _, ids = np.unique(np.round(p / .0015).astype('i8'), axis=0, return_inverse=True); ids = ids.ravel(); q = ids[t]
    rep = np.zeros(ids.max() + 1, int); rep[ids] = np.arange(len(p))
    nrm = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-9; q, nrm, cl = q[ok], nrm[ok] / ln[ok, None], cls[ok]
    e = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 0]]]), 1); own = np.tile(np.arange(len(q)), 3); good = e[:, 0] != e[:, 1]; e, own = e[good], own[good]
    key = e[:, 0] * (ids.max() + 1) + e[:, 1]; o = np.argsort(key, kind='stable'); key, e, own = key[o], e[o], own[o]
    _, first, cnt = np.unique(key, return_index=True, return_counts=True); a, b = own[first], own[first + np.minimum(cnt - 1, 1)]
    return p[rep[e[first[(cnt == 1) | (np.abs((nrm[a] * nrm[b]).sum(1)) < .906) | (cl[a] != cl[b])]]]]

def put(path, b):
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'wb').write(b)
def one(f): put(f'{OUT}/actor/{f:03d}.bin', actor(f)); return f

if __name__ == '__main__':
    from multiprocessing import Pool
    import cv2
    frames = []
    for f in range(554):
        eye, B, fo, cx, cy = S.camera(f); live = S.read_actor(f) is not None
        frames.append([round(float(x), 6) for x in (*eye, *B.ravel(), fo, cx, cy, fo * S.metre(f) / S.size(f) if live else 0, *((S.doors(f)[0][1], S.doors(f)[1][0]) if 107 <= f < 257 else (0, 0)))])
    put(f'{OUT}/frames.json', json.dumps(dict(about='eye[3] right[3] up[3] forward[3] focal cx cy performer-depth door-left door-right', shots=S.SHOTS, frames=frames), separators=(',', ':')).encode())
    for s in ('descent', 'crossing', 'return'):
        put(f'{OUT}/sets/{s}.bin', sets(s, s != 'return')); im = cv2.imread(f'{S.SCENE}/sets/{s}.png'); cv2.imwrite(f'{OUT}/sets/{s}.webp', im, [cv2.IMWRITE_WEBP_QUALITY, 92])
    for f in range(257, 335): put(f'{OUT}/sets/{f}.bin', sets(str(f), True))
    for f in range(335, 465, 5): put(f'{OUT}/sets/{f}.bin', sets(str(f)))
    for f in [*range(107), *range(465, 554)]:
        os.makedirs(f'{OUT}/plates', exist_ok=True); cv2.imwrite(f'{OUT}/plates/{f:03d}.webp', cv2.imread(f'{S.SCENE}/plates/{f:03d}.png'), [cv2.IMWRITE_WEBP_QUALITY, 90])
    with Pool(3) as p:
        for f in p.imap_unordered(one, range(554)): pass
    print(sum(os.path.getsize(os.path.join(d, x)) for d, _, fs in os.walk(OUT) for x in fs) // 2 ** 20, 'MiB in', OUT)
