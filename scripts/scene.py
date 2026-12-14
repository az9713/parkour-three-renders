"""Reader for the shared scene in work/scene. Used by the Blender and the web stages. Needs numpy only.
World: right handed, +y up, metres. Picture: 1600 x 900, +y down."""
import os, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENE = os.path.join(ROOT, 'work', 'scene')
SHOTS = [('atrium', 0, 107), ('descent', 107, 257), ('crossing', 257, 335), ('return', 335, 465), ('stage', 465, 554)]
STONE, FLOOR, METAL, GLASS, OUTDOOR, DARK, MIRROR = range(7)  # MIRROR: seen only in reflections
VTX = np.dtype([('p', '<f4', 3), ('uv', '<f4', 2), ('c', 'u1', 4)])

def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def mix(a, b, t): return a + (b - a) * t
def shot(f): return next(s for s in SHOTS if s[1] <= f < s[2])
# frames where the breakdown film differs from the colour film
def edited(f): return 19 <= f <= 75 or 139 <= f <= 241 or 267 <= f <= 331 or 391 <= f <= 450

def read_set(name):
    b = open(os.path.join(SCENE, 'sets', name + '.bin'), 'rb').read()
    v, t, l = np.frombuffer(b, '<u4', 3)
    o = 12 + 24 * int(v)
    return (np.frombuffer(b, VTX, v, 12), np.frombuffer(b, '<u4', t * 3, o).reshape(-1, 3),
            np.frombuffer(b, '<f4', l * 6, o + 12 * int(t)).reshape(-1, 2, 3))

def read_actor(f):
    """dict of arrays, or None when the performer is not in the picture"""
    path = os.path.join(SCENE, 'actor', '%03d.bin' % f)
    if not os.path.exists(path): return None
    b = open(path, 'rb').read(); P, F = (int(x) for x in np.frombuffer(b, '<u4', 2))
    v = np.frombuffer(b, '<f4', P * 11, 8).reshape(-1, 11); o = 8 + 44 * P
    c = np.frombuffer(b, 'u1', P * 4, o).reshape(-1, 4)
    return dict(p=v[:, :3], n=v[:, 3:6], v=v[:, 6:9], uv=v[:, 9:11], c=c[:, :3], part=c[:, 3],
                t=np.frombuffer(b, '<u4', F * 3, o + 4 * P).reshape(-1, 3))

_cam, _size = {}, {}
def camera(f):
    """(eye, basis rows right/up/forward, focal, cx, cy) at a frame; fractions interpolate inside the shot"""
    name, a, b = shot(min(553, max(0, int(round(f)))))
    if name in ('atrium', 'stage'):
        # the sets of these shots are pictures, so the camera stands still at the origin
        return np.zeros(3), np.array([[1., 0, 0], [0, 1, 0], [0, 0, -1]]), 1610., 800., 450.
    if name not in _cam: _cam[name] = np.loadtxt(os.path.join(SCENE, 'sets', name + '.cam'))
    T = _cam[name]; x = min(max(f - a, 0), b - a - 1); i = min(int(x), b - a - 2); r = T[i] * (1 - x + i) + T[i + 1] * (x - i)
    B = r[4:13].reshape(3, 3); B = B / np.linalg.norm(B, axis=1, keepdims=True)
    return r[1:4], B, r[13], r[14], r[15]

def size(f):
    """picture units per model unit at a frame"""
    if not _size:
        for line in open(os.path.join(SCENE, 'actor.log')):
            w = line.split()
            if len(w) > 4 and w[3] == 'size': _size[int(w[0])] = float(w[4])
    i = int(np.floor(f)); s = _size.get(i) or _size.get(i + 1) or _size[i - 1]; e = _size.get(i + 1, s)
    if shot(min(i + 1, 553)) != shot(min(max(i, 0), 553)): e = s
    return s + (e - s) * (f - i)

_metre = []
def metre(f):
    """metres per model unit; calibrate.py sets one value per frame (a leg of 534 units is 0.84 m at .00157)"""
    if not _metre:
        path = os.path.join(SCENE, 'depth.txt'); _metre.extend(np.loadtxt(path) if os.path.exists(path) else [.00157] * 554)
    _, a, b = shot(min(553, max(0, int(round(f))))); return float(np.interp(f, np.arange(a, b), _metre[a:b]))

def place(p, f):
    """picture-space performer points to world space: every point stays on its own picture ray"""
    eye, B, fo, cx, cy = camera(f)
    depth = fo * metre(f) / size(f); z = depth * (1 + p[:, 2] / fo)
    q = np.stack([(p[:, 0] - cx) / fo * z, -(p[:, 1] - cy) / fo * z, z], 1)
    return eye + q @ B

def world(a, f):
    """world positions, world velocity per frame, world normals"""
    _, B, *_ = camera(f); lo, hi = shot(f)[1:]
    w = place(a['p'], f)
    f0, f1 = max(f - .5, lo), min(f + .5, hi - 1)
    v = (place(a['p'] + a['v'] * (f1 - f), f1) - place(a['p'] + a['v'] * (f0 - f), f0)) / max(f1 - f0, .5)
    return w, v, (a['n'] * (1, -1, 1)) @ B

def doors(f):
    """glass leaves of the descent: (x0, x1, z, height)"""
    d = np.loadtxt(os.path.join(SCENE, 'sets', 'descent.doors')); r = d[f - 107]
    return [(r[4], r[1], r[3], r[6]), (r[2], r[5], r[3], r[6])]

def handles():
    """the two bent steel pulls on the left leaf (constants of descent.cpp: DL, HD, DO), as tubes"""
    a = np.linspace(np.pi / 2, np.pi, 7); path = np.concatenate([[[-.173, 1.0575]], np.c_[-.634 + .044 * np.cos(a), 1.0135 + .044 * np.sin(a)], [[-.678, .6845]]]); out = []
    for z in (2.3706 + .049, 2.3706 - .034):
        d = np.gradient(path, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); b = np.linspace(0, 2 * np.pi, 12, endpoint=False); n = len(path)
        p = np.array([[path[i, 0] - d[i, 1] * .014 * np.cos(x), path[i, 1] + d[i, 0] * .014 * np.cos(x), z + .014 * np.sin(x)] for i in range(n) for x in b])
        t = np.array([q for i in range(n - 1) for j in range(12) for q in ((i * 12 + j, i * 12 + (j + 1) % 12, i * 12 + 12 + (j + 1) % 12), (i * 12 + j, i * 12 + 12 + (j + 1) % 12, i * 12 + 12 + j))])
        out.append((p, t))
    return out

if __name__ == '__main__':
    # a placed point must return to its own pixel
    for f in (120, 300, 400, 530):
        a = read_actor(f); eye, B, fo, cx, cy = camera(f); q = (place(a['p'], f) - eye) @ B.T
        assert np.abs(q[:, 0] / q[:, 2] * fo + cx - a['p'][:, 0]).max() < .01 and np.abs(-q[:, 1] / q[:, 2] * fo + cy - a['p'][:, 1]).max() < .01
        assert np.abs(B @ B.T - np.eye(3)).max() < 1e-4 and np.linalg.det(np.array([B[0], B[1], -B[2]])) > .99
    print('scene.py: ok')
