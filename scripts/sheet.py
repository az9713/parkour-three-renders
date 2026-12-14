"""python sheet.py FRAMES OUT.png [colour|breakdown] : C++, Blender and WebGPU pictures in columns, one frame in each row"""
import sys, cv2, numpy as np, scene as S, compare
spec, out, style = sys.argv[1], sys.argv[2], (sys.argv[3:] or ['colour'])[0]; rows = []
for f in map(int, spec.split(',')):
    k = style if S.edited(f) else 'colour'; row = [compare.cpp(f, style)] + [cv2.imread(f'{S.ROOT}/work/{n}/{k}/{f:03d}.png') for n in ('blender', 'webgpu')]
    rows.append(np.hstack([cv2.resize(x, (640, 360), interpolation=cv2.INTER_AREA) if x is not None else np.zeros((360, 640, 3), 'u1') for x in row]))
bar = np.full((34, 1920, 3), (42, 23, 15), 'u1')
for i, t in enumerate(('C++ (Peter Gostev)', 'Blender Cycles', 'WebGPU, Three.js')): cv2.putText(bar, t, (640 * i + 10, 24), cv2.FONT_HERSHEY_SIMPLEX, .65, (240, 232, 226), 1, cv2.LINE_AA)
cv2.imwrite(out, np.vstack([bar] + rows))
