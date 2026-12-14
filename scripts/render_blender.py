"""Cycles renderer for the shared scene.
blender -b --factory-startup -P render_blender.py -- STYLE OUTDIR FRAMES [samples] [percent]
STYLE colour|breakdown ; FRAMES "0-553" or "120,300-310" ; a finished frame is skipped, so a stopped run can resume."""
import sys, os, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np, scene as S
from mathutils import Matrix
style, outdir, spec, *rest = sys.argv[sys.argv.index('--') + 1:]
samples = int(rest[0]) if rest else 64; percent = int(rest[1]) if len(rest) > 1 else 100
frames = [f for r in spec.split(',') for f in range(int(r.split('-')[0]), int(r.split('-')[-1]) + 1)]
os.makedirs(outdir, exist_ok=True)

# per shot: paint = share of the C++ colour that glows, bounce = share that reflects Cycles light,
# sky = even light, key = sun (strength, direction it travels, angle), outside = strength of the exterior
LOOK = {
    'descent':  dict(glass=.2, paint=.54, bounce=.80, sky=.75, key=(1.6, (-.45, -.75, -.45), 25), outside=.95),
    'crossing': dict(seen=(.62, .60, .63), fresnel=.4, paint=.50, bounce=.80, sky=.6, key=(1.4, (.75, -.60, -.25), 25), outside=1.0),
    'return':   dict(seen=(.50, .56, .57), glass=.40, paint=.50, bounce=.80, sky=.7, key=(1.4, (.35, -.85, .35), 25), outside=.95),
    'atrium':   dict(sky=.75, key=(1.5, (.35, -.35, -.87), 60)),
    'stage':    dict(sky=.75, key=(1.5, (.30, -.35, -.89), 60)),
}

# ---------- scene and device ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'
pref = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):  # a Colab machine can have no OptiX library
    pref.compute_device_type = kind; pref.get_devices()
    for d in pref.devices: d.use = d.type == kind
    if any(d.use for d in pref.devices): break
else: sys.exit('no OptiX or CUDA device: the render would run on the CPU')
print('DEVICE', kind, [d.name for d in pref.devices if d.use], flush=True)
c = sc.cycles; c.device = 'GPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .02
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = True
c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 3; c.transparent_max_bounces = 12; c.sample_clamp_indirect = 4; c.caustics_reflective = False
r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, percent
r.use_motion_blur = True; r.motion_blur_shutter = .45; r.motion_blur_position = 'CENTER'
r.fps = 30; r.fps_base = 1.001; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.compression = 30
sc.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.sensor_width = 36; cam.data.clip_start = .02; cam.data.clip_end = 400; cam.rotation_mode = 'QUATERNION'
sun = bpy.data.objects.new('key', bpy.data.lights.new('key', 'SUN')); sc.collection.objects.link(sun)
sc.world = bpy.data.worlds.new('sky'); sc.world.use_nodes = True; sky = sc.world.node_tree.nodes['Background']
# the light of the sky stays; only what the lens sees of it turns navy in the blueprint
w = sc.world.node_tree; lp = w.nodes.new('ShaderNodeLightPath'); seen = w.nodes.new('ShaderNodeBackground'); mx = w.nodes.new('ShaderNodeMixShader')
hit = w.nodes.new('ShaderNodeMath'); hit.operation = 'MAXIMUM'; w.links.new(lp.outputs['Is Camera Ray'], hit.inputs[0]); w.links.new(lp.outputs['Is Glossy Ray'], hit.inputs[1])
for a, b in ((hit.outputs[0], mx.inputs[0]), (sky.outputs[0], mx.inputs[1]), (seen.outputs[0], mx.inputs[2]), (mx.outputs[0], w.nodes['World Output'].inputs[0])): w.links.new(a, b)

# ---------- small node language ----------
class N:
    def __init__(s, mat): s.t = mat.node_tree; s.t.nodes.clear()
    def node(s, kind, inp={}, **kw):
        n = s.t.nodes.new('ShaderNode' + kind)
        for k, v in kw.items(): setattr(n, k, v)
        for k, v in inp.items(): s.put(n.inputs[k], v)
        return n
    def put(s, sock, v):
        if hasattr(v, 'is_output'): s.t.links.new(v, sock)
        else: sock.default_value = (*v, 1) if sock.type == 'RGBA' and len(v) == 3 else v
    def m(s, op, *a, clamp=False): return s.node('Math', dict(enumerate(a)), operation=op, use_clamp=clamp).outputs[0]
    def ss(s, a, b, x):
        # also correct for a > b, where Map Range with steps is not
        t = s.m('DIVIDE', s.m('SUBTRACT', x, a), s.m('SUBTRACT', b, a), clamp=True)
        return s.m('MULTIPLY', s.m('MULTIPLY', t, t), s.m('SUBTRACT', 3., s.m('MULTIPLY', t, 2.)))
    def attr(s, name, out='Fac'): return s.node('Attribute', attribute_name=name).outputs[out]
    def col(s, t, a, b):
        n = s.node('Mix', data_type='RGBA'); s.put(n.inputs[0], t); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def gain(s, a, k): return s.node('VectorMath', {0: a, 'Scale': k}, operation='SCALE').outputs[0]
    def mixs(s, t, a, b): return s.node('MixShader', {0: t, 1: a, 2: b}).outputs[0]
    def end(s, shader): s.t.links.new(shader, s.node('OutputMaterial').inputs[0])
    def knob(s, name): n = s.node('Value'); n.name = name; return n.outputs[0]
def lin(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def rgb(*c): return tuple(float(x) for x in lin(c))
def material(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.cycles.emission_sampling = 'NONE'; return m, N(m)

def set_materials(shot, image):
    """index = material class of the scene file"""
    k = LOOK[shot]; out = []
    for cls in range(7):
        m, n = material('%s-%d' % (shot, cls)); out.append(m)
        tex = n.node('TexImage', extension='EXTEND'); tex.image = image
        C = n.col(n.attr('tex'), n.attr('tint', 'Color'), tex.outputs[0])
        if cls == S.GLASS:
            lw = n.node('LayerWeight', {'Blend': .12}).outputs[0]
            n.end(n.mixs(n.m('ADD', n.m('MULTIPLY', lw, k.get('fresnel', .8)), k.get('glass', .03), clamp=True), n.node('BsdfTransparent', {0: (.97, .985, .98)}).outputs[0], n.node('BsdfGlossy', {'Roughness': .02}).outputs[0])); continue
        if cls == S.MIRROR:
            n.end(n.mixs(n.node('LightPath').outputs['Is Glossy Ray'], n.node('BsdfTransparent').outputs[0], n.node('Emission', {0: n.gain(C, 1.15)}).outputs[0])); continue
        glow = {S.OUTDOOR: k['outside'], S.METAL: .25, S.DARK: .6}.get(cls, k['paint'])
        base, light = n.gain(C, 0. if cls == S.OUTDOOR else k['bounce']), n.gain(C, glow)
        geo = n.node('NewGeometry'); pos = n.node('SeparateXYZ', {0: geo.outputs['Position']}).outputs; nor = n.node('SeparateXYZ', {0: geo.outputs['True Normal']}).outputs
        if style == 'breakdown' and shot == 'descent':
            # white section model with ruled lines every 0.72 m; it spreads from the hand plant
            d = n.m('SQRT', n.m('ADD', n.m('ADD', n.m('POWER', n.m('SUBTRACT', pos[0], .5), 2.), n.m('POWER', n.m('SUBTRACT', pos[2], .29), 2.)), n.m('POWER', n.m('MULTIPLY', pos[1], .885), 2.)))
            edge = n.m('MINIMUM', n.m('SUBTRACT', n.knob('open'), d), n.m('SUBTRACT', d, n.knob('close')))
            t = n.ss(-.067, .119, edge); ink = None
            for i, off in enumerate((.038, .067, .29)):
                g = n.m('PINGPONG', n.m('SUBTRACT', pos[i], off), .36)
                g = n.m('MULTIPLY', n.ss(.0042, .0018, g), n.ss(.8, .5, n.m('ABSOLUTE', nor[i]))); ink = g if ink is None else n.m('MAXIMUM', ink, g)
            lip = n.ss(.067, .005, n.m('ABSOLUTE', n.m('SUBTRACT', edge, .013)))
            white = n.col(n.m('MULTIPLY', ink, .55), rgb(206, 204, 200), rgb(29, 53, 74))
            white = n.col(n.m('MULTIPLY', lip, .85), white, rgb(38, 72, 98))
            base, light = n.col(t, base, white), n.col(t, light, n.gain(white, .22))
        if style == 'breakdown' and shot == 'crossing':
            win = n.node('SeparateXYZ', {0: n.node('TexCoord').outputs['Window']}).outputs; U = n.m('SUBTRACT', win[0], .5); V = n.m('SUBTRACT', 1., win[1])
            rr = n.m('ADD', V, n.m('MULTIPLY', n.m('ABSOLUTE', n.m('SUBTRACT', U, .022)), .52)); up = n.m('ADD', win[1], n.m('MULTIPLY', n.m('ABSOLUTE', n.m('SUBTRACT', U, .08)), .45))
            d = n.m('MINIMUM', n.m('SUBTRACT', n.knob('open'), rr), n.m('SUBTRACT', up, n.knob('close'))); t = n.ss(-.052, .051, d)
            grey = n.node('RGBToBW', {0: C}).outputs[0]; e = n.m('MULTIPLY', grey, 1.15, clamp=True); ink = None
            for i, off in enumerate((.019, .031, .0)):
                g = n.m('PINGPONG', n.m('SUBTRACT', pos[i], off), .26); g = n.m('MULTIPLY', n.ss(.0050, .0018, g), n.ss(.8, .5, n.m('ABSOLUTE', nor[i]))); ink = g if ink is None else n.m('MAXIMUM', ink, g)
            e = n.m('MULTIPLY', e, e); navy = n.col(e, rgb(9, 19, 33), rgb(78, 112, 144)); navy = n.col(n.m('MULTIPLY', ink, .22), navy, rgb(110, 150, 182))
            navy = n.col(n.m('MULTIPLY', n.ss(.06, 0., n.m('ABSOLUTE', d)), .4), navy, rgb(150, 190, 215))
            base, light = n.col(t, base, rgb(9, 16, 26)), n.col(t, light, n.gain(navy, .95))
        rough = {S.FLOOR: .16, S.METAL: .28, S.DARK: .3}.get(cls, .55)
        b = n.node('BsdfPrincipled', {'Base Color': base, 'Roughness': rough, 'Metallic': 1. if cls == S.METAL else 0., 'Specular IOR Level': .0 if cls == S.OUTDOOR else .5, 'Emission Color': light, 'Emission Strength': 1.})
        n.end(b.outputs[0])
    return out

def actor_materials():
    out = []
    for cls in range(12):
        m, n = material('actor-%d' % cls); out.append(m)
        skin, hair, eye, metal, cloth = cls in (6, 8, 10), cls == 7, cls == 9, cls == 11, cls < 6
        C = n.attr('tint', 'Color'); glow = None; rough = .42 if skin else .5 if hair else .12 if eye else .25 if metal else .85
        if style == 'breakdown':
            t, ink, w = n.attr('line'), n.attr('ink'), None
            uv = n.node('SeparateXYZ', {0: n.attr('wire', 'Vector')}).outputs; gr = n.node('SeparateXYZ', {0: n.attr('cell', 'Vector')}).outputs
            for i in (0, 1):  # distance to the nearest whole number, in output pixels
                g = n.m('DIVIDE', n.m('PINGPONG', uv[i], .5), n.m('MAXIMUM', gr[i], 1e-5))
                g = n.m('MULTIPLY', n.ss(1.35, .35, g), n.ss(.53, .18, gr[i])); w = g if w is None else n.m('MAXIMUM', w, g)
            w = n.m('MULTIPLY', w, n.m('LESS_THAN', 1e-6, n.m('ADD', gr[0], gr[1])))
            clay = n.col(ink, rgb(190, 186, 179) if not hair else rgb(172, 168, 162), rgb(32, 47, 64) if cloth else rgb(84, 108, 132))
            C = n.col(t, C, clay); glow = n.m('MULTIPLY', n.m('MULTIPLY', t, ink), w)
        inp = {'Base Color': C, 'Roughness': rough, 'Metallic': 1. if metal else 0.}
        if cloth: inp.update({'Specular IOR Level': .25, 'Sheen Weight': .03, 'Sheen Roughness': .5})
        if skin: inp.update({'Subsurface Weight': .12, 'Subsurface Radius': (1., .35, .2), 'Subsurface Scale': .006})
        if glow is not None: inp.update({'Emission Color': n.node('VectorMath', {0: n.gain(rgb(184, 208, 224), glow), 1: n.gain(clay, n.m('MULTIPLY', t, n.knob('lift')))}, operation='ADD').outputs[0], 'Emission Strength': 1.})
        n.end(n.node('BsdfPrincipled', inp).outputs[0])
    return out

def lines_material(shot):
    m, n = material('edges'); n.t.nodes.clear()
    tint = rgb(29, 53, 74) if shot == 'descent' else rgb(168, 198, 218)
    n.end(n.mixs(n.attr('show'), n.node('BsdfTransparent').outputs[0], n.node('Emission', {0: tint}).outputs[0])); return m

# ---------- meshes ----------
def mesh(name, p, t, mats, cls=None, normals=None, **attrs):
    old = bpy.data.objects.get(name)
    if old: d = old.data; bpy.data.objects.remove(old); bpy.data.meshes.remove(d)
    me = bpy.data.meshes.new(name); n = len(t)
    if normals is not None:  # the C++ sheets have no common winding; make each face agree with its normals
        g = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); back = (g * normals[t].sum(1)).sum(1) < 0; t = t.copy(); t[back] = t[back][:, [0, 2, 1]]
    me.vertices.add(len(p)); me.vertices.foreach_set('co', np.asarray(p, 'f4').ravel())
    me.loops.add(3 * n); me.loops.foreach_set('vertex_index', np.asarray(t, 'i4').ravel())
    me.polygons.add(n); me.polygons.foreach_set('loop_start', np.arange(0, 3 * n, 3, 'i4'))
    for m in mats: me.materials.append(m)
    if cls is not None: me.polygons.foreach_set('material_index', np.asarray(cls, 'i4'))
    me.polygons.foreach_set('use_smooth', np.full(n, normals is not None))
    for k, v in attrs.items():
        v = np.asarray(v, 'f4')
        if k == 'uv': me.uv_layers.new(name='uv').data.foreach_set('uv', v[t].ravel()); continue
        kind, field = ('FLOAT', 'value') if v.ndim == 1 else ('FLOAT_VECTOR', 'vector') if v.shape[1] == 3 else ('FLOAT_COLOR', 'color')
        me.attributes.new(k, kind, 'POINT').data.foreach_set(field, v.ravel())
    me.update(calc_edges=True)
    if normals is not None: me.normals_split_custom_set_from_vertices(np.asarray(normals, 'f4'))
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def rgba(c): return np.concatenate([lin(c), np.ones((len(c), 1))], 1)

def creases(p, t, cls):
    """feature edges of a triangle set: folds over 25 degrees, borders, changes of material"""
    _, ids = np.unique(np.round(p / .0015).astype('i8'), axis=0, return_inverse=True); ids = ids.ravel(); q = ids[t]
    rep = np.zeros(ids.max() + 1, int); rep[ids] = np.arange(len(p))
    nrm = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); ln = np.linalg.norm(nrm, axis=1); ok = ln > 1e-9; q, nrm, cl = q[ok], nrm[ok] / ln[ok, None], cls[ok]
    e = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 0]]]), 1); own = np.tile(np.arange(len(q)), 3); good = e[:, 0] != e[:, 1]; e, own = e[good], own[good]
    key = e[:, 0] * (ids.max() + 1) + e[:, 1]; o = np.argsort(key, kind='stable'); key, e, own = key[o], e[o], own[o]
    u, first, cnt = np.unique(key, return_index=True, return_counts=True); a, b = own[first], own[first + np.minimum(cnt - 1, 1)]
    keep = (cnt == 1) | (np.abs((nrm[a] * nrm[b]).sum(1)) < .906) | (cl[a] != cl[b])
    return p[rep[e[first[keep]]]]

def ribbons(seg, f, px=1.7):
    """camera-facing strips, px output pixels wide, pulled 0.4 % towards the lens"""
    eye, B, fo, cx, cy = S.camera(f); L = np.linalg.norm(seg[:, 1] - seg[:, 0], axis=1); k = np.ceil(L / .2).astype(int).clip(1, 80)
    i = np.repeat(np.arange(len(seg)), k); j = np.arange(len(i)) - np.repeat(np.cumsum(k) - k, k); d = (seg[i, 1] - seg[i, 0]) / k[i, None]
    a = seg[i, 0] + d * j[:, None]; b = a + d; za, zb = (a - eye) @ B[2], (b - eye) @ B[2]; ok = (za > .1) & (zb > .1) & (za < 14); a, b, d, za, zb = a[ok], b[ok], d[ok], za[ok], zb[ok]
    s = np.cross(d, a - eye); s /= np.linalg.norm(s, axis=1, keepdims=True) + 1e-9; w = px * 1600 / 1920 / fo / 2
    p = np.concatenate([a - s * (w * za)[:, None], a + s * (w * za)[:, None], b + s * (w * zb)[:, None], b - s * (w * zb)[:, None]]); p = eye + (p - eye) * .996
    n = len(a); q = np.arange(n); return p, np.concatenate([np.stack([q, q + n, q + 2 * n], 1), np.stack([q, q + 2 * n, q + 3 * n], 1)])

def sweeps(name, f):
    if name == 'descent': return S.mix(-.25, 10.25, S.ss(169, 202, f)), S.mix(-.58, 10.9, S.ss(218, 250, f)), 169 < f < 250
    return S.mix(-.28, 1.56, S.ss(260, 289, f)), S.mix(-.33, 1.6, S.ss(315, 332, f)), 260 < f < 332

def look_of_actor(f, u, v, z, part):
    """(line, ink) of the breakdown film: formulas of MaterialEdit::light"""
    ss, mix = S.ss, S.mix
    if f < 107:
        k = u + .30 * (v - 420) + .37 * z; cut = np.minimum(mix(393., 1275., ss(13, 43, f)) - k, k - mix(372., 1286., ss(55, 85, f)))
        line = ss(-19, 19, cut); ink = .95 * ss(-12, 8, cut) * ss(137, 52, cut); ink = np.where((part >= 6) & (part <= 9), ink * .31, ink)
    elif f < 257:
        k = u - 810 - .28 * (v - 500) + .56 * z; line = ss(-29, 25, np.minimum(mix(-740., 615., ss(131, 151, f)) - k, k - mix(-840., 640., ss(156, 176, f))))
        ink = np.full(len(u), .97 * ss(135, 149, f) * ss(175, 159, f))
    elif f < 335:
        line = ss(-17, 25, np.minimum(v + .11 * (u - 800) + .22 * z - mix(1010., -118., ss(263, 284, f)), mix(1010., -132., ss(312, 331, f)) - v + .19 * z + .16 * (u - 800)))
        ink = np.full(len(u), .88 * ss(268, 283, f) * ss(320, 309, f))
    else:
        a = mix(-196., 1207., ss(384, 406, f)) - v - .41 * (u - 790) - .4 * z; b = v + .52 * (u - 770) - mix(-297., 1407., ss(430, 454, f)) + .38 * z
        line = ss(-23, 22, np.minimum(a, b)); ink = np.maximum(ss(406, 421, f) * ss(448, 436, f) * .975, .68 * ss(128, 16, a))
    return line, ink
EDIT = [(13, 86), (131, 177), (263, 332), (384, 455)]

def albedo(c, part):
    """takes 60 % of the painted light and shadow out of the C++ cloth colour; hue stays"""
    L = lin(c); y = L @ (.2126, .7152, .0722); out = L.copy()
    for k in range(1, 6):
        for warm in (False, True):
            i = (part == k) & ((c[:, 0].astype(int) > c[:, 2].astype(int) + 8) == warm)
            if i.any(): out[i] = L[i] * np.clip((np.median(y[i]) / np.maximum(y[i], 1e-4)) ** .6, .3, 3.5)[:, None]
    out *= np.where(part < 6, 1.25 if state['name'] in ('atrium', 'stage') else 1.6, 1.12 if state['name'] in ('atrium', 'stage') else 1.4)[:, None]
    return np.concatenate([out.clip(0, .9), np.ones((len(c), 1))], 1)

# ---------- frames ----------
state = {}
def enter(name, a, b):
    for o in list(sc.collection.objects):
        if o.type == 'MESH': bpy.data.objects.remove(o)
    state.clear(); state['name'] = name; k = LOOK[name]
    sky.inputs[0].default_value = (.86, .93, 1., 1); sky.inputs[1].default_value = k['sky']
    sun.data.energy = k['key'][0]; sun.data.angle = np.radians(k['key'][2]); sun.data.color = (1., .965, .91)
    from mathutils import Vector
    sun.rotation_mode = 'QUATERNION'; sun.rotation_quaternion = Vector(k['key'][1]).to_track_quat('-Z', 'Y')
    _, _, fo, cx, cy = S.camera(a); cam.data.lens = 36 * fo / 1600; cam.data.shift_x = (800 - cx) / 1600; cam.data.shift_y = (cy - 450) / 1600
    cam.animation_data_clear(); last = None
    for f in range(a, b):
        e, B, *_ = S.camera(f); m = Matrix(np.array([B[0], B[1], -B[2]]).T.tolist()); q = m.to_quaternion()
        if last: q.make_compatible(last)
        last = q; cam.location = e; cam.rotation_quaternion = q; cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_quaternion', frame=f)
    for layer in cam.animation_data.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    state['actor'] = actor_materials()
    if name in ('atrium', 'stage'):
        m, n = material('plate'); tex = n.node('TexImage', extension='EXTEND'); tex.name = 'plate'
        n.end(n.node('Emission', {0: tex.outputs[0]}).outputs[0]); state['plate'] = m; h = 60 * 800 / fo; v = h * 9 / 16
        # the picture stands 60 m behind the performer; a second copy behind the lens gives the front light of the same room
        uv = [(0, 0), (1, 0), (1, 1), (0, 1)]; T = np.array([[0, 1, 2], [0, 2, 3]])
        mesh('back', [(-h, -v, -60), (h, -v, -60), (h, v, -60), (-h, v, -60)], T, [m], uv=np.array(uv))
        o = mesh('front', [(-h, -v, 25), (h, -v, 25), (h, v, 25), (-h, v, 25)], T, [m], uv=np.array(uv)); o.visible_camera = False
        for q in ('back', 'front'): bpy.data.objects[q].visible_shadow = False
    else:
        img = bpy.data.images.load(os.path.join(S.SCENE, 'sets', name + '.png')); state['mats'] = set_materials(name, img); state['lines'] = lines_material(name)
        v, t, _ = S.read_set(name); state['set'] = (v, t); put_set('fixed', v, t)
def put_set(obj, v, t):
    o = mesh(obj, v['p'], t, state['mats'], v['c'][t[:, 0], 3], tint=rgba(v['c'][:, :3]), tex=(v['uv'][:, 0] >= 0).astype('f4'), uv=v['uv'])
    o.visible_shadow = False  # the key light stands outside the building: only the performer casts its shadow

def build(f):
    name, a, b = S.shot(f)
    if state.get('name') != name: enter(name, a, b)
    sc.frame_set(f)
    blue = float(S.ss(266, 284, f) * S.ss(328, 316, f)) if style == 'breakdown' else 0.
    seen.inputs[0].default_value = (*S.mix(np.array(LOOK[name].get('seen', (.6, .65, .7))), np.array([.006, .014, .03]), blue), 1)
    for m in state['actor']:
        if 'lift' in m.node_tree.nodes: m.node_tree.nodes['lift'].outputs[0].default_value = .45 * blue
    if name in ('atrium', 'stage'):
        tex = state['plate'].node_tree.nodes['plate']; old = tex.image; tex.image = bpy.data.images.load(os.path.join(S.SCENE, 'plates', '%03d.png' % f))
        if old: bpy.data.images.remove(old)
    else:
        v, t = state['set']
        if name != 'descent': v1, t1, _ = S.read_set('%03d' % f); put_set('moving', v1, t1)
        else:
            P, T, cls = [], [], []
            def quad(x0, x1, y0, y1, z, k): T.extend([[len(P) + i for i in q] for q in ((0, 1, 2), (0, 2, 3))]); P.extend([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]); cls.extend([k, k])
            for q, tq in S.handles(): k0 = len(P); P.extend(q.tolist()); T.extend((tq + k0).tolist()); cls.extend([S.METAL] * len(tq))
            metal = len(P)
            for i, (x0, x1, z, h) in enumerate(S.doors(f)):
                quad(x0, x1, 0, abs(h), z, S.GLASS); e = x1 if i == 0 else x0; quad(e - .012, e + .012, 0, abs(h), z + .003, S.DARK)
            mesh('doors', P, np.array(T), state['mats'], cls, tint=np.where(np.arange(len(P))[:, None] < metal, (.22, .22, .21, 1), (.03, .13, .145, 1)), tex=np.zeros(len(P)))
        if style == 'breakdown' and name in ('descent', 'crossing'):
            op, cl, live = sweeps(name, f)
            for m in state['mats']:
                for k, x in (('open', op), ('close', cl)):
                    if k in m.node_tree.nodes: m.node_tree.nodes[k].outputs[0].default_value = x if live else -9. if k == 'open' else 9.
            if bpy.data.objects.get('edges'): bpy.data.objects.remove(bpy.data.objects['edges'])
            if live:
                if name == 'crossing' or 'seg' not in state:
                    sets = [(v, t)] + ([(v1, t1)] if name == 'crossing' else [])
                    state['seg'] = np.concatenate([creases(q['p'], w, q['c'][w[:, 0], 3]) for q, w in sets])
                p, t2 = ribbons(state['seg'], f)
                if name == 'descent':
                    d = np.sqrt((p[:, 0] - .5) ** 2 + (p[:, 2] - .29) ** 2 + (p[:, 1] * .885) ** 2); show = S.ss(0, .12, np.minimum(op - d, d - cl)) * S.ss(11, 5, d)
                else:
                    eye, B, fo, cx, cy = S.camera(f); q = (p - eye) @ B.T; U = q[:, 0] / q[:, 2] * fo / 1600; V = .5 - q[:, 1] / q[:, 2] * fo / 900
                    show = S.ss(0, .06, np.minimum(op - V - .52 * abs(U - .022), 1 - V + .45 * abs(U - .08) - cl)) * .85
                o = mesh('edges', p, t2, [state['lines']], show=show); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    A = S.read_actor(f)
    if bpy.data.objects.get('actor'): o = bpy.data.objects['actor']; d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    if A:
        w, vel, nor = S.world(A, f); part = A['part'].astype(int); extra = {}
        if style == 'breakdown':
            line = ink = np.zeros(len(w))
            if any(x <= f < y for x, y in EDIT): line, ink = look_of_actor(f, *A['p'].T, part)
            # wire cells per output pixel, from each triangle, averaged to its corners
            t = A['t']; p, uv = A['p'][:, :2] * 1.2, A['uv']; e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]; det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]; det = np.where(abs(det) < 1e-4, 1e9, det); cell = np.zeros((len(p), 3)); cnt = np.bincount(t.ravel(), minlength=len(p)).clip(1)
            for i in (0, 1):
                d1, d2 = uv[t[:, 1], i] - uv[t[:, 0], i], uv[t[:, 2], i] - uv[t[:, 0], i]; g = np.hypot((d1 * e2[:, 1] - d2 * e1[:, 1]) / det, (d2 * e1[:, 0] - d1 * e2[:, 0]) / det)
                cell[:, i] = np.bincount(t.ravel(), np.repeat(g, 3), len(p)) / cnt
            extra = dict(line=line, ink=ink, wire=np.c_[np.abs(uv), np.zeros(len(p))], cell=cell)
        mesh('actor', w, A['t'], state['actor'], part[A['t'][:, 0]], normals=nor, tint=albedo(A['c'], part), velocity=vel * r.fps / r.fps_base, **extra)

for f in frames:
    path = os.path.join(outdir, '%03d.png' % f)
    if os.path.exists(path): continue
    t0 = time.time(); build(f); t1 = time.time(); r.filepath = path + '.part.png'; bpy.ops.render.render(write_still=True); os.replace(path + '.part.png', path)
    print('FRAME %d setup %.2f render %.2f' % (f, t1 - t0, time.time() - t1), flush=True)
