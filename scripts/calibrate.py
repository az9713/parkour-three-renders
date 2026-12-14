"""blender -b -P calibrate.py : writes work/scene/depth.txt, the metres-per-unit factor of every frame.
The C++ film has no common depth for performer and set: it layers pictures with a foreground mask.
Here the largest factor wins (up to .0021, or .0016 in the return, when there is a choice) that keeps the same pixels hidden and visible as that mask: feet and hands then rest on the set."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, scene as S
from mathutils.bvhtree import BVHTree
W, H = 200, 112; K = np.geomspace(.0007, .0040, 80); table = np.full(554, .00157)
for name, lo, hi in S.SHOTS[1:4]:
    cov = np.fromfile(S.SCENE + '/cover-%s.raw' % name, 'u1').reshape(-1, 225, 400); key = None; F, best, sc = [], [], []
    for f in range(lo, hi, 2):
        a = S.read_actor(f)
        if a is None: continue
        if key is None or name != 'descent':
            P, T, key = [], [], f
            for s in [name] + ([] if name == 'descent' else ['%03d' % f]):
                v, t, _ = S.read_set(s); keep = (v['c'][t[:, 0], 3] != S.GLASS) | (name == 'crossing'); keep &= v['c'][t[:, 0], 3] != S.MIRROR; T.append(t[keep] + sum(map(len, P))); P.append(v['p'])
            tree = BVHTree.FromPolygons(np.concatenate(P).tolist(), np.concatenate(T).tolist())
        eye, B, fo, cx, cy = S.camera(f); rel = 1 + a['p'][:, 2] / fo
        x, y = (a['p'][:, 0] * W / 1600).astype(int), (a['p'][:, 1] * W / 1600).astype(int); ok = (a['p'][:, 0] >= 0) & (x < W) & (a['p'][:, 1] >= 0) & (y < H)
        img = np.full((H, W), 9.); np.minimum.at(img, (y[ok], x[ok]), rel[ok]); ys, xs = np.nonzero(img < 9)
        if not len(xs): continue
        d = np.empty(len(xs))
        for i, (u, w) in enumerate(zip(xs, ys)):
            q = np.array([((u + .5) * 8 - cx) / fo, -((w + .5) * 8 - cy) / fo, 1]) @ B; h = tree.ray_cast(eye.tolist(), q.tolist())
            d[i] = h[3] / np.linalg.norm(q) if h[0] else 99
        c = cov[f - lo][ys * 2 + 1, xs * 2 + 1] > 250; z = img[ys, xs] * fo / S.size(f)
        e = np.array([((d < z * k - .025) == c).mean() for k in K]); F.append(f); fit = K[e >= e.max() - .006]; best.append((fit.min(), fit.max())); sc.append(e)
    # far end of the allowed range; then smooth, and return to the allowed range, three times
    F = np.array(F); near, far = (np.interp(np.arange(lo, hi), F, np.log(q)) for q in np.array(best).T); low = np.clip(np.full(hi - lo, np.log(.0016 if name == 'return' else .0021)), near, far); g = np.exp(-.5 * (np.arange(-9, 10) / 1.2) ** 2); g /= g.sum()
    for i in range(3): low = np.convolve(np.pad(np.clip(low, near, far), 9, 'edge'), g, 'valid')
    table[lo:hi] = np.exp(low)
    got = [float(np.interp(table[f], K, e)) for f, e in zip(F, sc)]
    print(name, 'pixels layered as in C++: mean %.4f, worst %.4f at frame %d' % (np.mean(got), min(got), F[int(np.argmin(got))])); print('  factor e-5 every 10 frames', (table[lo:hi:10] * 1e5).round().astype(int).tolist())
np.savetxt(S.SCENE + '/depth.txt', table, fmt='%.6f')
