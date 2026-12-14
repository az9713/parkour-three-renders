// Draws one frame of the shared scene with WebGPURenderer.
// The website and the film use the same code. The film adds many sub-frames, the website draws one.
import * as THREE from 'three/webgpu';
import * as T from 'three/tsl';

const { Fn, attribute, uniform, vec2, vec3, vec4, float, texture, screenUV, positionWorld, cameraPosition, varying, mix, smoothstep, select, normalize, cross, dot, fwidth, dFdx, dFdy, abs, max, min, fract, step, length, Discard, uv } = T;

export const W = 1920, H = 1080;
export const SHOTS = [['Atrium', 0, 107], ['Descent', 107, 257], ['Crossing', 257, 335], ['Return', 335, 465], ['Stage', 465, 554]];
export const shotOf = f => SHOTS.findIndex(s => f >= s[1] && f < s[2]);
const CLASS = { STONE: 0, FLOOR: 1, METAL: 2, GLASS: 3, OUTDOOR: 4, DARK: 5, MIRROR: 6 };

// the same light set-up as LOOK in render_blender.py; "fill" stands in for the light that bounces between surfaces
const LOOK = [
  { sky: .55, fill: .28, key: [1.5, .35, -.35, -.87, .50], seen: [.6, .65, .7] },
  { sky: .20, fill: .22, key: [1.5, -.45, -.75, -.45, .22], paint: .60, glass: .20, fresnel: .8, plane: [0, 0, 1, 2.3706], seen: [.6, .65, .7] },
  { sky: .20, fill: .30, key: [1.4, .75, -.60, -.25, .22], paint: .60, glass: .03, fresnel: .4, plane: [1, 0, 0, -.316], seen: [.62, .60, .63] },
  { sky: .22, fill: .30, key: [1.4, .35, -.85, .35, .22], paint: .60, glass: .40, fresnel: .8, plane: [0, 0, 1, 1.74], seen: [.50, .56, .57] },
  { sky: .55, fill: .28, key: [1.5, .30, -.35, -.89, .50], seen: [.6, .65, .7] },
];

const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;
const ssN = (a, b, x) => { const t = x.sub(a).div(float(b).sub(a)).clamp(0, 1); return t.mul(t).mul(float(3).sub(t.mul(2))); };
const lin = c => { const v = c.map(x => x / 255).map(x => x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return vec3(...v); };
const toLin = c => select(c.lessThanEqual(.04045), c.div(12.92), c.add(.055).div(1.055).pow(2.4));
const toSrgb = c => select(c.lessThanEqual(.0031308), c.mul(12.92), c.max(1e-6).pow(1 / 2.4).mul(1.055).sub(.055));

export async function createEngine(canvas) {
  if (!navigator.gpu) throw new Error('This browser has no WebGPU. Use a current version of Chrome or Edge.');
  const renderer = new THREE.WebGPURenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  await renderer.init();
  if (!renderer.backend.isWebGPUBackend) throw new Error('Three.js fell back to WebGL. This page needs WebGPU.');
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.toneMapping = THREE.NoToneMapping;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  const info = renderer.backend.device.adapterInfo || {};
  const meta = await (await fetch('data/frames.json')).json();

  // ---------- uniforms ----------
  const U = {
    eye: uniform(new THREE.Vector3()), right: uniform(new THREE.Vector3()), up: uniform(new THREE.Vector3()), ahead: uniform(new THREE.Vector3()),
    lens: uniform(new THREE.Vector4()), dt: uniform(0), lo: uniform(new THREE.Vector3()), st: uniform(new THREE.Vector3()),
    paint: uniform(.5), open: uniform(-9), close: uniform(9), seen: uniform(new THREE.Vector3()), lift: uniform(0), breakdown: uniform(0), shot: uniform(0),
    viewEye: uniform(new THREE.Vector3()), clip: uniform(new THREE.Vector4()), mirror: uniform(0), glass: uniform(.1), fresnel: uniform(.8), plateOn: uniform(0), px: uniform(1.7 / 1920), fill: uniform(.3), wire: uniform(0), edit: uniform(0),
    filmV: uniform(new THREE.Vector2(1, 1)),
  };
  const blank = new THREE.DataTexture(new Uint8Array([160, 170, 175, 255]), 1, 1); blank.needsUpdate = true;
  const plate = texture(blank), atlas = texture(blank);
  const scene = new THREE.Scene(); scene.backgroundNode = select(U.plateOn.greaterThan(.5), toLin(plate.sample(screenUV).rgb), U.seen);
  const key = new THREE.DirectionalLight(0xfff6e8, 1), sky = new THREE.DirectionalLight(0xe6f1ff, 0), hemi = new THREE.HemisphereLight(0xe6f1ff, 0xd9d4ca, 1);
  for (const l of [key, sky]) {
    l.castShadow = true; l.shadow.mapSize.set(2048, 2048); l.shadow.bias = -.0012; l.shadow.normalBias = .004; l.shadow.radius = 2;
    scene.add(l, l.target);
  }
  scene.add(hemi);
  const geometryRoot = new THREE.Group(); scene.add(geometryRoot);

  // ---------- materials ----------
  const cutBehindMirror = () => Discard(U.mirror.greaterThan(.5).and(dot(positionWorld, U.clip.xyz).sub(U.clip.w).lessThan(.004)));
  const raw = attribute('tint', 'vec4'), cls = varying(raw.w.mul(255)).round().toVar('cls');
  const is = k => abs(cls.sub(k)).lessThan(.5);
  const uvSet = attribute('uv', 'vec2');
  const base = Fn(() => toLin(select(uvSet.x.greaterThanEqual(0), atlas.sample(vec2(uvSet.x, float(1).sub(uvSet.y))).rgb, raw.rgb)))().toVar('baseColour');
  const faceNormal = normalize(cross(dFdx(positionWorld), dFdy(positionWorld)));
  const ruled = (pitch, offs, w) => {
    const p = positionWorld.sub(vec3(...offs)), f = fwidth(p).max(1e-5), g = abs(fract(p.div(pitch).sub(.5)).sub(.5)).mul(pitch);
    const l = ssN(1, 0, g.sub(w).div(f.mul(.9)).clamp(0, 1)).mul(ssN(.8, .5, abs(faceNormal))).mul(smoothstep(.3, .06, f.div(pitch)));
    return max(l.x, max(l.y, l.z));
  };
  // x = reflects light, w = how far the drawing covers this point; result: [base, light]
  const sweep = Fn(() => {
    const p = positionWorld, q = p.sub(U.eye), z = dot(q, U.ahead).max(.01);
    const u = dot(q, U.right).div(z).mul(U.lens.x).div(1600), v = float(.5).sub(dot(q, U.up).div(z).mul(U.lens.x).div(900));
    const d1 = length(vec3(p.x.sub(.5), p.y.mul(.885), p.z.sub(.29))), e1 = min(U.open.sub(d1), d1.sub(U.close));
    const e2 = min(U.open.sub(v).sub(abs(u.sub(.022)).mul(.52)), float(1).sub(v).add(abs(u.sub(.08)).mul(.45)).sub(U.close));
    return vec2(select(U.shot.equal(1), e1, e2), d1);
  })().toVar('sweep');
  const drawn = Fn(() => {
    const e = sweep.x, lip1 = ssN(.067, .005, abs(e.sub(.013))), lip2 = ssN(.06, 0, abs(e));
    const white = mix(mix(lin([206, 204, 200]), lin([29, 53, 74]), ruled(.72, [.038, .067, .29], .0016).mul(.55)), lin([38, 72, 98]), lip1.mul(.85));
    const g = dot(base, vec3(.2126, .7152, .0722)).mul(1.15).clamp(0, 1), navy = mix(mix(mix(lin([9, 19, 33]), lin([78, 112, 144]), g.mul(g)), lin([110, 150, 182]), ruled(.52, [.019, .031, 0], .0014).mul(.28)), lin([150, 190, 215]), lip2.mul(.4));
    return vec4(select(U.shot.equal(1), white, navy), select(U.shot.equal(1), ssN(-.067, .119, e), ssN(-.052, .051, e)).mul(U.breakdown));
  })().toVar('drawn');
  const setMaterial = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, flatShading: true });
  setMaterial.colorNode = Fn(() => {
    cutBehindMirror();
    const own = base.mul(select(is(CLASS.OUTDOOR), 0, .8)), d = select(U.shot.equal(1), drawn.rgb, lin([9, 16, 26]));
    return vec4(mix(own, d, drawn.w), 1);
  })();
  setMaterial.roughnessNode = select(is(CLASS.METAL), .6, .95);
  setMaterial.metalnessNode = float(0);
  setMaterial.emissiveNode = Fn(() => {
    const glow = select(is(CLASS.OUTDOOR), .96, select(is(CLASS.METAL), .35, select(is(CLASS.DARK), .6, U.paint)));
    const own = base.mul(glow.add(select(is(CLASS.OUTDOOR), 0, U.fill.mul(.8)))), d = drawn.rgb.mul(select(U.shot.equal(1), float(.34).add(U.fill), .95));
    return mix(own, d, drawn.w);
  })();
  const mirrorMaterial = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide });
  mirrorMaterial.colorNode = Fn(() => { Discard(U.mirror.lessThan(.5)); return vec4(base.mul(1.15), 1); })();

  const half = { type: THREE.HalfFloatType, depthBuffer: true, samples: 1 };
  const reflectRT = new THREE.RenderTarget(W / 2, H / 2, half);
  const glassMaterial = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false });
  const facing = abs(dot(normalize(U.viewEye.sub(positionWorld)), U.clip.xyz));
  const schlick = float(.04).add(float(.96).mul(float(1).sub(facing).pow(5)));
  const farGuard = U.shot.equal(2).and(positionWorld.x.lessThan(-1));
  glassMaterial.colorNode = texture(reflectRT.texture, vec2(float(1).sub(screenUV.x), screenUV.y)).rgb;
  glassMaterial.opacityNode = select(farGuard, .04, U.glass.add(schlick.mul(U.fresnel)).clamp(0, .85));

  const edgeMaterial = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, transparent: true, depthWrite: false });
  {
    const a = attribute('position', 'vec3'), b = attribute('far', 'vec3'), k = attribute('corner', 'vec2');
    const p = mix(a, b, k.y), q = p.sub(U.viewEye), s = normalize(cross(b.sub(a), q).add(1e-9)), z = abs(dot(q, U.ahead)).max(.02);
    edgeMaterial.positionNode = U.viewEye.add(q.add(s.mul(k.x).mul(z).mul(U.px.mul(1600).div(U.lens.x).mul(.5))).mul(.996));
    edgeMaterial.colorNode = select(U.shot.equal(1), lin([29, 53, 74]), lin([168, 198, 218]));
    edgeMaterial.opacityNode = select(U.shot.equal(1), ssN(0, .12, sweep.x).mul(ssN(11, 5, sweep.y)), ssN(0, .06, sweep.x).mul(.85)).mul(U.breakdown);
  }

  const actorMaterial = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, metalness: 0 });
  {
    const p0 = attribute('position', 'vec4').xyz.mul(65535).mul(U.st).add(U.lo), mo = attribute('motion', 'vec4').xyz.mul(32767 / 64);
    const p = p0.add(mo.mul(U.dt)), z = U.lens.w.mul(p.z.div(U.lens.x).add(1));
    const world = U.eye.add(U.right.mul(p.x.sub(U.lens.y).div(U.lens.x).mul(z))).sub(U.up.mul(p.y.sub(U.lens.z).div(U.lens.x).mul(z))).add(U.ahead.mul(z));
    const n0 = attribute('normal', 'vec4').xyz, n = varying(U.right.mul(n0.x).sub(U.up.mul(n0.y)).add(U.ahead.mul(n0.z)));
    actorMaterial.positionNode = world;
    const eyeNow = select(U.mirror.greaterThan(.5), cameraPosition, U.viewEye), nw = normalize(n), side = select(dot(nw, eyeNow.sub(positionWorld)).lessThan(0), -1, 1);
    actorMaterial.normalNode = T.cameraViewMatrix.mul(vec4(nw.mul(side), 0)).xyz.normalize();
    const tint = attribute('tint', 'vec4'), part = varying(tint.w.mul(255)).round(), look = attribute('look', 'vec4').mul(U.edit), cell = attribute('uv', 'vec2');
    const cloth = part.lessThan(5.5), hair = abs(part.sub(7)).lessThan(.5), skin = part.greaterThan(5.5).and(hair.not()).and(part.lessThan(8.5).or(abs(part.sub(10)).lessThan(.5)));
    const body = Fn(() => {
      cutBehindMirror();
      const g = length(vec4(dFdx(cell), dFdy(cell)).xz).toVar(), gv = length(vec4(dFdx(cell), dFdy(cell)).yw).toVar(), gr = vec2(g, gv).max(1e-5);
      const d = abs(fract(cell.sub(.5)).sub(.5)).div(gr), l = ssN(1.35, .35, d).mul(ssN(.53, .18, gr)).mul(step(1e-4, gr.x.add(gr.y)));
      const line = max(look.x, U.wire), ink = max(look.y, U.wire);
      const clay = mix(select(hair, lin([172, 168, 162]), lin([190, 186, 179])), select(cloth, lin([32, 47, 64]), lin([84, 108, 132])), ink);
      return vec4(mix(toLin(tint.rgb), clay, line), max(l.x, l.y).mul(line).mul(ink));
    })().toVar('actorBody');
    actorMaterial.colorNode = vec4(body.rgb, 1);
    actorMaterial.roughnessNode = select(cloth, .85, select(skin, .45, select(hair, .5, .25)));
    actorMaterial.emissiveNode = body.rgb.mul(U.fill.mul(select(cloth, 1, 1.15))).add(lin([184, 208, 224]).mul(body.w)).add(body.rgb.mul(max(look.x, 0)).mul(U.lift));
  }
  const black = new THREE.MeshStandardNodeMaterial({ color: 0x0a2e33, emissive: 0x082c31, roughness: .3, side: THREE.DoubleSide });

  // ---------- geometry ----------
  const actor = new THREE.Mesh(new THREE.BufferGeometry(), actorMaterial); actor.castShadow = actor.receiveShadow = true; actor.frustumCulled = false; actor.visible = false; scene.add(actor);
  function readSet(buf) {
    const [n, t, e] = new Uint32Array(buf, 0, 3); let o = 12;
    const pos = new Float32Array(buf, o, n * 3); o += n * 12; const uvs = new Float32Array(buf, o, n * 2); o += n * 8; const col = new Uint8Array(buf, o, n * 4); o += n * 4;
    const idx = new Uint32Array(buf, o, t * 3); o += t * 12; const seg = new Float32Array(buf, o, e * 6);
    const group = new THREE.Group(), attrs = { position: new THREE.BufferAttribute(pos, 3), uv: new THREE.BufferAttribute(uvs, 2), tint: new THREE.BufferAttribute(col, 4, true) };
    for (const [test, mat] of [[c => c !== CLASS.GLASS && c !== CLASS.MIRROR, setMaterial], [c => c === CLASS.GLASS, glassMaterial], [c => c === CLASS.MIRROR, mirrorMaterial]]) {
      let k = 0; const list = new Uint32Array(idx.length);
      for (let i = 0; i < idx.length; i += 3) if (test(col[idx[i] * 4 + 3])) { list[k++] = idx[i]; list[k++] = idx[i + 1]; list[k++] = idx[i + 2]; }
      if (!k) continue;
      const g = new THREE.BufferGeometry(); for (const a in attrs) g.setAttribute(a, attrs[a]); g.setIndex(new THREE.BufferAttribute(list.slice(0, k), 1));
      const m = new THREE.Mesh(g, mat); m.receiveShadow = mat === setMaterial; m.frustumCulled = false; m.userData.glass = mat === glassMaterial; group.add(m);
    }
    if (e) {
      const a = new Float32Array(e * 12), b = new Float32Array(e * 12), k = new Float32Array(e * 8), ix = new Uint32Array(e * 6);
      for (let i = 0; i < e; i++) {
        for (let j = 0; j < 4; j++) { a.set(seg.subarray(i * 6, i * 6 + 3), (i * 4 + j) * 3); b.set(seg.subarray(i * 6 + 3, i * 6 + 6), (i * 4 + j) * 3); }
        k.set([-1, 0, 1, 0, 1, 1, -1, 1], i * 8); ix.set([0, 1, 2, 0, 2, 3].map(x => x + i * 4), i * 6);
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(a, 3)); g.setAttribute('far', new THREE.BufferAttribute(b, 3)); g.setAttribute('corner', new THREE.BufferAttribute(k, 2)); g.setIndex(new THREE.BufferAttribute(ix, 1));
      const m = new THREE.Mesh(g, edgeMaterial); m.frustumCulled = false; m.renderOrder = -1; m.userData.edges = true; group.add(m);
    }
    return group;
  }
  function readActor(buf, f) {
    const [n, t] = new Uint32Array(buf, 0, 2); if (!n) return null;
    const box = new Float32Array(buf, 8, 6); let o = 32;
    const pos = new Uint16Array(buf, o, n * 4); o += n * 8; const nor = new Int8Array(buf, o, n * 4); o += n * 4; const col = new Uint8Array(buf, o, n * 4); o += n * 4;
    const uvs = new Float32Array(buf, o, n * 2); o += n * 8; const mov = new Int16Array(buf, o, n * 4); o += n * 8; const idx = new Uint32Array(buf, o, t * 3);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 4, true)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 4, true)); g.setAttribute('tint', new THREE.BufferAttribute(col, 4, true));
    g.setAttribute('uv', new THREE.BufferAttribute(uvs, 2)); g.setAttribute('motion', new THREE.BufferAttribute(mov, 4, true)); g.setAttribute('look', new THREE.BufferAttribute(lookOf(f, n, pos, col, box), 4, true)); g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.userData = { box: Array.from(box), tris: t }; return g;
  }
  // the clay and wire sweeps of the breakdown film: MaterialEdit::light in Gostev's reveal/direction.hpp
  function lookOf(f, n, pos, col, box) {
    const out = new Uint8Array(n * 4), s = shotOf(f); if (![[13, 86], [131, 177], [263, 332], [384, 455]].some(r => f >= r[0] && f < r[1])) return out;
    const c = [[lerp(393, 1275, ss(13, 43, f)), lerp(372, 1286, ss(55, 85, f))], [lerp(-740, 615, ss(131, 151, f)), lerp(-840, 640, ss(156, 176, f)), .97 * ss(135, 149, f) * ss(175, 159, f)],
      [lerp(1010, -118, ss(263, 284, f)), lerp(1010, -132, ss(312, 331, f)), .88 * ss(268, 283, f) * ss(320, 309, f)], [lerp(-196, 1207, ss(384, 406, f)), lerp(-297, 1407, ss(430, 454, f)), ss(406, 421, f) * ss(448, 436, f) * .975]][s];
    for (let i = 0; i < n; i++) {
      const u = pos[i * 4] * box[3] + box[0], v = pos[i * 4 + 1] * box[4] + box[1], z = pos[i * 4 + 2] * box[5] + box[2], part = col[i * 4 + 3]; let line, ink;
      if (s === 0) { const k = u + .3 * (v - 420) + .37 * z, cut = Math.min(c[0] - k, k - c[1]); line = ss(-19, 19, cut); ink = .95 * ss(-12, 8, cut) * ss(137, 52, cut); if (part >= 6 && part <= 9) ink *= .31; }
      else if (s === 1) { const k = u - 810 - .28 * (v - 500) + .56 * z; line = ss(-29, 25, Math.min(c[0] - k, k - c[1])); ink = c[2]; }
      else if (s === 2) { line = ss(-17, 25, Math.min(v + .11 * (u - 800) + .22 * z - c[0], c[1] - v + .19 * z + .16 * (u - 800))); ink = c[2]; }
      else { const a = c[0] - v - .41 * (u - 790) - .4 * z, b = v + .52 * (u - 770) - c[1] + .38 * z; line = ss(-23, 22, Math.min(a, b)); ink = Math.max(c[2], .68 * ss(128, 16, a)); }
      out[i * 4] = line * 255; out[i * 4 + 1] = ink * 255;
    }
    return out;
  }
  const leaf = new THREE.Group(), panes = [0, 1].map(() => new THREE.Mesh(new THREE.PlaneGeometry(1, 1), glassMaterial)), stiles = [0, 1].map(() => new THREE.Mesh(new THREE.BoxGeometry(.024, 3.0556, .012), black));
  for (const p of panes) p.userData.glass = true; leaf.add(...panes, ...stiles); leaf.visible = false; scene.add(leaf);

  // ---------- cameras ----------
  const makeCamera = () => { const c = new THREE.PerspectiveCamera(); c.coordinateSystem = THREE.WebGPUCoordinateSystem; c.updateProjectionMatrix = () => { }; c.matrixAutoUpdate = false; return c; };
  const cam = makeCamera(), mirrorCam = makeCamera(), near = .02, far = 300;
  const setCamera = (c, eye, r, u, a, fo, cx, cy) => {
    c.matrix.makeBasis(r, u, a.clone().negate()).setPosition(eye); c.matrixWorld.copy(c.matrix); c.matrixWorldInverse.copy(c.matrix).invert(); c.matrixWorldAutoUpdate = false;
    c.projectionMatrix.makePerspective(-cx / fo * near, (1600 - cx) / fo * near, cy / fo * near, -(900 - cy) / fo * near, near, far, THREE.WebGPUCoordinateSystem); c.projectionMatrixInverse.copy(c.projectionMatrix).invert();
  };
  function rig(f) { // camera row at a fractional frame, inside its own shot
    const s = SHOTS[shotOf(Math.min(553, Math.max(0, Math.round(f))))], x = Math.min(s[2] - 1, Math.max(s[1], f)), i = Math.floor(x), t = x - i, a = meta.frames[i], b = t ? meta.frames[i + 1] : a;
    return a.map((v, k) => k === 15 && (!v || !b[k]) ? v || b[k] : v + (b[k] - v) * t);
  }
  const V = (r, i) => new THREE.Vector3(r[i], r[i + 1], r[i + 2]);

  // ---------- targets ----------
  const shade = new THREE.RenderTarget(W, H, { ...half, samples: 4 }), sum = new THREE.RenderTarget(W, H, { type: THREE.HalfFloatType, depthBuffer: false }), final = new THREE.RenderTarget(W, H, { depthBuffer: false });
  const share = uniform(1), addMat = new THREE.NodeMaterial(); addMat.fragmentNode = vec4(texture(shade.texture).rgb.mul(share), share); addMat.blending = THREE.CustomBlending; addMat.blendSrc = addMat.blendDst = THREE.OneFactor; addMat.blendSrcAlpha = addMat.blendDstAlpha = THREE.OneFactor; addMat.transparent = true; addMat.depthTest = addMat.depthWrite = false;
  const outMat = new THREE.NodeMaterial(); outMat.fragmentNode = vec4(toSrgb(texture(sum.texture).rgb.clamp(0, 1)), 1); outMat.depthTest = outMat.depthWrite = false;
  const liveMat = new THREE.NodeMaterial(); liveMat.fragmentNode = vec4(toSrgb(texture(shade.texture).rgb.clamp(0, 1)), 1); liveMat.depthTest = liveMat.depthWrite = false;
  const addQuad = new THREE.QuadMesh(addMat), outQuad = new THREE.QuadMesh(outMat), liveQuad = new THREE.QuadMesh(liveMat);

  // ---------- one frame ----------
  let now = null;
  function setFrame(f, data, style, opt = {}) {
    const s = shotOf(f), k = LOOK[s], r = rig(f); now = { f, s, k, style, opt };
    U.shot.value = s; U.breakdown.value = 0; U.edit.value = style === 'breakdown' ? 1 : 0; U.paint.value = k.paint ?? .5; U.glass.value = k.glass ?? 0; U.fresnel.value = k.fresnel ?? 0; U.fill.value = k.fill;
    U.plateOn.value = s === 0 || s === 4 ? 1 : 0; plate.value = data.plate || blank; atlas.value = data.atlas || blank;
    if (k.plane) U.clip.value.set(...k.plane);
    const blue = style === 'breakdown' ? ss(266, 284, f) * ss(328, 316, f) : 0; U.lift.value = .30 * blue; U.seen.value.set(...k.seen).lerp(new THREE.Vector3(.006, .014, .03), blue);
    if (style === 'breakdown' && f > 169 && f < 250) { U.breakdown.value = 1; U.open.value = lerp(-.25, 10.25, ss(169, 202, f)); U.close.value = lerp(-.58, 10.9, ss(218, 250, f)); }
    if (style === 'breakdown' && f > 260 && f < 332) { U.breakdown.value = 1; U.open.value = lerp(-.28, 1.56, ss(260, 289, f)); U.close.value = lerp(-.33, 1.6, ss(315, 332, f)); }
    geometryRoot.clear(); for (const g of data.sets || []) geometryRoot.add(g);
    for (const g of data.sets || []) for (const m of g.children) if (m.userData.edges) m.visible = U.breakdown.value > 0;
    leaf.visible = s === 1; if (s === 1) { const [l, q] = [r[16], r[17]]; panes[0].scale.set(l + .719, 3.0556, 1); panes[0].position.set((l - .719) / 2, 1.5278, 2.3706); panes[1].scale.set(4.3151 - q, 3.0556, 1); panes[1].position.set((4.3151 + q) / 2, 1.5278, 2.3706); stiles[0].position.set(l, 1.5278, 2.3736); stiles[1].position.set(q, 1.5278, 2.3736); }
    actor.visible = !!data.actor; if (data.actor) { actor.geometry = data.actor; const b = data.actor.userData.box; U.lo.value.set(b[0], b[1], b[2]); U.st.value.set(b[3], b[4], b[5]); }
    actor.material.normalNode.needsUpdate = false;
    // light frames around the performer
    if (data.actor) {
      const b = data.actor.userData.box, d = r[15], fo = r[12], cx = (b[0] + b[3] * 32767 - r[13]) / fo * d, cy = -(b[1] + b[4] * 32767 - r[14]) / fo * d;
      now.centre = V(r, 0).addScaledVector(V(r, 3), cx).addScaledVector(V(r, 6), cy).addScaledVector(V(r, 9), d); now.radius = Math.max(b[3], b[4], b[5]) * 65535 / fo * d * .62 + .25;
    } else { now.centre = V(r, 0).addScaledVector(V(r, 9), 3); now.radius = 1; }
  }
  function aim(light, dir, size) {
    light.target.position.copy(now.centre); light.position.copy(now.centre).addScaledVector(dir, -now.radius * 3); light.updateMatrixWorld(); light.target.updateMatrixWorld();
    if (light.shadow.mapSize.x !== size) { light.shadow.mapSize.set(size, size); light.shadow.map?.dispose(); light.shadow.map = null; }
    const c = light.shadow.camera, q = now.radius * 1.9; c.left = c.bottom = -now.radius; c.right = c.top = now.radius; if (dir.y < -.2) { c.left = -q; c.right = q; c.bottom = -q; c.top = q; } c.near = .01; c.far = now.radius * 9; c.updateProjectionMatrix();
  }
  const halton = (i, b) => { let f = 1, r = 0; while (i) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
  function draw(i, n, view) { // sub-frame i of n: shutter time, pixel offset and light direction all vary
    const { f, k } = now, still = n === 1, dt = still ? 0 : ((i + .5) / n - .5) * .45, r = rig(f + dt);
    U.dt.value = dt; U.eye.value.copy(V(r, 0)); U.right.value.copy(V(r, 3)); U.up.value.copy(V(r, 6)); U.ahead.value.copy(V(r, 9)); U.lens.value.set(r[12], r[13], r[14], r[15]);
    const jx = still ? 0 : halton(i + 1, 2) - .5, jy = still ? 0 : halton(i + 1, 3) - .5, q = 1600 / W;
    let eye = V(r, 0), R = V(r, 3), Up = V(r, 6), A = V(r, 9), fo = r[12], cx = r[13], cy = r[14];
    if (view) { eye = view.position.clone(); const m = view.matrixWorld.elements; R = new THREE.Vector3(m[0], m[1], m[2]); Up = new THREE.Vector3(m[4], m[5], m[6]); A = new THREE.Vector3(-m[8], -m[9], -m[10]); cx = 800; cy = 450; }
    setCamera(cam, eye, R, Up, A, fo, cx + jx * q * 1.3, cy + jy * q * 1.3); U.viewEye.value.copy(eye);
    // lights
    const [E, x, y, z, spread] = k.key, d = new THREE.Vector3(x, y, z).normalize(), a = new THREE.Vector3(0, 1, .01).cross(d).normalize(), b = d.clone().cross(a), rr = still ? 0 : spread * Math.sqrt(halton(i + 1, 5)), th = 6.2832 * halton(i + 1, 7);
    d.addScaledVector(a, rr * Math.cos(th)).addScaledVector(b, rr * Math.sin(th)).normalize(); key.intensity = E; aim(key, d, 2048);
    if (still) { sky.intensity = 0; sky.visible = false; hemi.intensity = k.sky * Math.PI; }
    else { // even sky, taken from a spiral of directions with shadows: this gives the soft contact shade
      const c = 1 - 2 * (i + .5) / n, sn = Math.sqrt(1 - c * c), p = 2.39996 * i, s = new THREE.Vector3(sn * Math.cos(p), -Math.abs(c) * .8 - .2 * c, sn * Math.sin(p)).normalize();
      sky.visible = true; sky.intensity = k.sky * Math.PI * 2.0; hemi.intensity = k.sky * Math.PI * .35; aim(sky, s, 1024);
    }
    const glassy = []; scene.traverse(m => { if (m.userData.glass) glassy.push(m); });
    if (k.plane && glassy.length) {
      const nrm = new THREE.Vector3(...k.plane), w = k.plane[3], side = nrm.dot(eye) - w; if (side < 0) { U.clip.value.set(-nrm.x, -nrm.y, -nrm.z, -w); }
      else U.clip.value.set(nrm.x, nrm.y, nrm.z, w);
      const mir = v => v.clone().addScaledVector(nrm, -2 * v.dot(nrm));
      setCamera(mirrorCam, eye.clone().addScaledVector(nrm, -2 * side), mir(R).negate(), mir(Up), mir(A), fo, 1600 - (cx + jx * q), cy + jy * q);
      U.mirror.value = 1; for (const m of glassy) m.visible = false; renderer.setRenderTarget(reflectRT); renderer.render(scene, mirrorCam); for (const m of glassy) m.visible = true; U.mirror.value = 0;
    }
    renderer.setRenderTarget(shade); renderer.render(scene, cam);
  }
  function accumulate(i, n, view) {
    draw(i, n, view); share.value = 1 / n; const was = renderer.autoClear; renderer.setRenderTarget(sum);
    if (i === 0) { renderer.setClearColor(0, 0); renderer.clear(); } renderer.autoClear = false; addQuad.render(renderer); renderer.autoClear = was;
  }
  return {
    renderer, info, meta, U, readSet, readActor, setFrame, rig,
    live(view) { draw(0, 1, view); renderer.setRenderTarget(null); liveQuad.render(renderer); },
    accumulate, show(total, done) { outMat.userData.s ??= 1; renderer.setRenderTarget(null); outQuad.render(renderer); },
    async read() { renderer.setRenderTarget(final); outQuad.render(renderer); const b = await renderer.readRenderTargetPixelsAsync(final, 0, 0, W, H); renderer.setRenderTarget(null); return b; },
  };
}
export { THREE };

// ---------- data ----------
// full = the film: complete performer mesh, lossless plates, the set of every frame. Otherwise the smaller website data.
export function createLoader(engine, full = false, keep = 24) {
  const id = f => String(f).padStart(3, '0'), memo = new Map(), statics = new Map();
  const get = async u => { // the public site has compressed data: scripts/build-site.py sets meta.gz
    const z = engine.meta.gz && u.endsWith('.bin'), r = await fetch(z ? u + '.gz' : u); if (!r.ok) throw new Error(`${u}: ${r.status}`);
    return z ? new Response(r.body.pipeThrough(new DecompressionStream('gzip'))) : r;
  };
  const picture = async u => {
    const t = new THREE.Texture(await createImageBitmap(await (await get(u)).blob(), { colorSpaceConversion: 'none' }));
    t.flipY = false; t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; t.needsUpdate = true; return t;
  };
  const once = (k, make) => { if (!statics.has(k)) statics.set(k, make()); return statics.get(k); };
  const build = async f => {
    const s = shotOf(f), name = SHOTS[s][0].toLowerCase(), out = { sets: [] };
    const jobs = [get(full ? `/full/${id(f)}` : `data/actor/${id(f)}.bin`).then(r => r.arrayBuffer()).then(b => { out.actor = engine.readActor(b, f); })];
    if (s === 0 || s === 4) jobs.push(picture(full ? `/plate/${id(f)}` : `data/plates/${id(f)}.webp`).then(t => { out.plate = t; }));
    else {
      jobs.push(once(name + '.set', async () => engine.readSet(await (await get(`data/sets/${name}.bin`)).arrayBuffer())).then(g => { out.sets.unshift(g); }));
      jobs.push(once(name + '.tex', () => picture(`data/sets/${name}.webp`)).then(t => { out.atlas = t; }));
      if (s !== 1) { const k = s === 3 && !full ? 335 + Math.floor((f - 335) / 5) * 5 : f; jobs.push(get(full ? `/set/${k}` : `data/sets/${k}.bin`).then(r => r.arrayBuffer()).then(b => { out.own = engine.readSet(b); })); }
    }
    await Promise.all(jobs); if (out.own) out.sets.push(out.own); return out;
  };
  const drop = p => p.then(d => { d.actor?.dispose(); d.plate?.image.close?.(); d.plate?.dispose(); d.own?.children.forEach(m => m.geometry.dispose()); }, () => { });
  return {
    ready: f => memo.get(f)?.done,
    load(f) {
      let p = memo.get(f); if (p) { memo.delete(f); memo.set(f, p); return p; }
      p = build(f); p.then(d => { p.done = d; }, () => memo.delete(f)); memo.set(f, p);
      while (memo.size > keep) { const [k, old] = memo.entries().next().value; memo.delete(k); drop(old); }
      return p;
    },
  };
}
