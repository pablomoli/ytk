import {
  BufferAttribute,
  CanvasTexture,
  DataTexture,
  FloatType,
  GLSL3,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  NearestFilter,
  NoColorSpace,
  PerspectiveCamera,
  Points,
  RawShaderMaterial,
  RGBAFormat,
  Scene,
  Texture,
  Vector3,
  VideoTexture,
  WebGLRenderer,
} from "three";
import { gsap, reducedMotion } from "../motion";
import { createControls } from "../orb/controls";
import type { Seats } from "./seats";

const TW = 64; // per-post data textures are TW wide, one texel a post
export const TILE = 0.052; // a cover's side on the unit sphere, as the square root of its area
const DUST = 0.12; // how far a loose point wanders from its post
const GRID: [number, number] = [20, 36]; // points across and down every post
const HERO: [number, number] = [150, 266]; // ... and the one being read
const HERO_SCALE = 4.2;
const HERO_LIFT = 0.14;
const FOV = 45;
// posts big on screen are redrawn from their real covers with more points
const SHARP_GRID: [number, number] = [56, 100];
const SHARP_SLOTS: [number, number] = [10, 6];
const SHARP_CELL: [number, number] = [204, 362];
const SHARP_FROM = 110; // a cover taller than this many device px is worth redrawing
// the nearest posts of the one being read stand beside it, a column per model
const KIN_ROWS = 5;
const KIN_PITCH: [number, number] = [0.05, 0.074];
const KIN_GAP = 0.05;
const BRUSH = 46; // the brush's reach in CSS px

const COMMON = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D tSeatA, tSeatB, tNormA, tNormB, tState;
uniform mat4 modelViewMatrix, projectionMatrix;
uniform vec3 cameraPosition;
uniform float uMix, uFormMix, uTime, uPx, uTile, uDust;

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }

ivec2 texel(float post) { return ivec2(int(mod(post, ${TW}.0)), int(floor(post / ${TW}.0))); }

// the seat a post holds right now: posts leave for a new form one after another
void seatOf(float post, out vec3 pos, out vec3 n) {
  ivec2 t = texel(post);
  float late = hash(vec2(post, 3.7));
  float m = smoothstep(0.0, 1.0, clamp(uMix * 1.6 - late * 0.6, 0.0, 1.0));
  vec3 a = texelFetch(tSeatA, t, 0).xyz, b = texelFetch(tSeatB, t, 0).xyz;
  vec3 mid = mix(a, b, m);
  // travel around the middle, not through it
  float len = mix(length(a), length(b), m);
  pos = length(mid) > 1e-4 ? normalize(mid) * mix(length(mid), len, 0.85) : mid;
  n = normalize(mix(texelFetch(tNormA, t, 0).xyz, texelFetch(tNormB, t, 0).xyz, m) + 1e-5);
}

void basis(vec3 n, out vec3 e1, out vec3 e2) {
  vec3 ref = abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
  e1 = normalize(cross(ref, n));
  e2 = cross(n, e1);
}
`;

// one post's points; `sharp` is the tier fed by real covers, drawn in place of the coarse one
const vert = (sharp: boolean) => /* glsl */ `${COMMON}
in vec3 position; // across 0..1, up 0..1, a random number
in float iPost;
uniform sampler2D uAtlas;
uniform vec2 uGrid, uAtlasGrid;
uniform float uHover, uHidden, uQuiet;
out vec3 vColor;
out float vForm;
void main() {
  vec3 seat, n, e1, e2;
  seatOf(iPost, seat, n);
  basis(n, e1, e2);
  vec4 st = texelFetch(tState, texel(iPost), 0); // form before, form now, lean, aspect + 4 * flags
  float flags = floor(st.w / 4.0 + 1e-3);
  bool called = mod(flags, 2.0) > 0.5; // standing beside the post being read
  bool redrawn = mod(floor(flags / 2.0), 2.0) > 0.5; // the sharp tier has this one
  bool held = flags > 3.5; // gathered under the brush
  bool hover = abs(iPost - uHover) < 0.5;
  float f = hover || called || held ? 1.0 : mix(st.x, st.y, uFormMix);
  float h1 = hash(vec2(iPost, position.z * 91.7));
  float h2 = hash(vec2(position.z * 57.3, iPost + 11.0));
  float h3 = hash(vec2(iPost * 0.37 + 5.0, position.z * 13.1));
  // points come home one by one, so a half-sure post is half a picture
  float fk = smoothstep(0.0, 1.0, clamp(f * 1.7 - h1 * 0.7, 0.0, 1.0));

  float ar = clamp(st.w - 4.0 * flags, 0.5, 1.9);
  float scale = hover ? (called ? 1.12 : 1.45) : 1.0;
  vec2 size = vec2(uTile * sqrt(ar), uTile / sqrt(ar)) * scale;
  seat += n * (0.028 * st.z * step(0.5, f) * (called ? 0.0 : 1.0) + (held ? 0.03 : 0.0) + (hover ? (called ? 0.012 : 0.05) : 0.0));
  vec3 home = seat + e1 * (position.x - 0.5) * size.x + e2 * (position.y - 0.5) * size.y;

  float turn = 6.2831 * h2 + uTime * (0.04 + 0.22 * h3) * (h1 > 0.5 ? 1.0 : -1.0);
  float reach = uDust * sqrt(h3);
  vec3 loose = seat + (cos(turn) * e1 + sin(turn) * e2) * reach + n * (h2 - 1.0) * uDust * 0.7; // behind the seats, never over a picture
  vec3 p = mix(loose, home, fk);
  if (abs(iPost - uHidden) < 0.5 || iPost < 0.0 || ${sharp ? "false" : "redrawn"}) p = vec3(1e6);

  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float px = uPx / max(0.02, -mv.z);
  float cell = max(size.x / uGrid.x, size.y / uGrid.y);
  gl_PointSize = mix(clamp(cell * px * 0.55, 1.0, 2.0), max(1.0, cell * px * 1.12), fk);

  float slot = ${sharp ? "float(gl_InstanceID)" : "iPost"};
  float col = mod(slot, uAtlasGrid.x), row = floor(slot / uAtlasGrid.x);
  vec2 uv = vec2((col + position.x) / uAtlasGrid.x, 1.0 - (row + 1.0 - position.y) / uAtlasGrid.y);
  // the far side of a form reads as depth, not as a second picture
  float facing = dot(n, normalize(cameraPosition - seat));
  vColor = texture(uAtlas, uv).rgb * mix(0.5, 1.0, fk) * (called || held ? 1.0 : uQuiet) * mix(0.3, 1.0, smoothstep(-0.25, 0.3, facing));
  vForm = fk;
}`;

const FRAG = /* glsl */ `
precision highp float;
in vec3 vColor;
in float vForm;
out vec4 outColor;
void main() {
  vec2 q = gl_PointCoord - 0.5;
  if (vForm < 0.6 && dot(q, q) > 0.25) discard;
  outColor = vec4(vColor, 1.0);
}`;

// the post being read: a dense cloud of its own cover or video, pushed forward by its light
const HERO_VERT = /* glsl */ `${COMMON}
in vec3 position;
uniform sampler2D uCover;
uniform vec2 uGrid;
uniform float uPost, uIn, uAspect, uRelief;
out vec3 vColor;
out float vForm;
void main() {
  vec3 seat, n, e1, e2;
  seatOf(uPost, seat, n);
  basis(n, e1, e2);
  float h1 = hash(vec2(position.z * 91.7, 1.0)), h2 = hash(vec2(position.z * 57.3, 2.0));
  float fk = smoothstep(0.0, 1.0, clamp(uIn * 1.7 - h1 * 0.7, 0.0, 1.0));
  float ar = clamp(uAspect, 0.5, 1.9);
  vec2 size = vec2(uTile * sqrt(ar), uTile / sqrt(ar)) * mix(1.0, ${HERO_SCALE.toFixed(1)}, uIn);
  vec3 c = texture(uCover, position.xy).rgb;
  float light = dot(c, vec3(0.299, 0.587, 0.114));
  vec3 center = seat + n * ${HERO_LIFT} * uIn;
  vec3 home = center + e1 * (position.x - 0.5) * size.x + e2 * (position.y - 0.5) * size.y
            + n * (light - 0.4) * uRelief * size.y * fk;
  float turn = 6.2831 * h2 + uTime * 0.3;
  vec3 loose = center + (cos(turn) * e1 + sin(turn) * e2) * uDust * 2.2 * sqrt(h1) + n * (h2 - 0.5) * uDust;
  vec4 mv = modelViewMatrix * vec4(mix(loose, home, fk), 1.0);
  gl_Position = projectionMatrix * mv;
  float px = uPx / max(0.02, -mv.z);
  gl_PointSize = max(1.0, max(size.x / uGrid.x, size.y / uGrid.y) * px * mix(0.5, 0.86, fk));
  vColor = c * mix(0.4, 1.0, fk);
  vForm = 0.0; // round points: the gaps are what makes it read as a cloud
}`;

export type FieldInput = {
  count: number;
  aspect: ArrayLike<number>;
  atlas: HTMLImageElement;
  atlasGrid: [number, number];
  /** Where a post's full cover can be fetched, once that is known. */
  cover(i: number): string | undefined;
};

/** How a form is first seen: turned slowly from outside, or held flat to the eye. */
export type Home = "orbit" | "tall" | "front";
const REST: Record<Home, number> = { orbit: 2.9, tall: 4.4, front: 4.6 };

export type Hero = { i: number; image?: string | undefined; video?: string | undefined };

export type FieldHandle = {
  setSeats(s: Seats, home: Home): void;
  setForms(form: Float32Array, lift: Float32Array): void;
  select(hero: Hero | null): void;
  /** Stand these posts beside the one being read, a column per group; null sends them home. */
  call(groups: number[][] | null): void;
  /** Let every gathered post go. */
  release(): void;
  /** Room taken on the right, in CSS px: the subject centers in what is left. */
  setRoom(px: number): void;
  setSound(on: boolean): void;
  fps(): number;
  dispose(): void;
};

const floatTex = (data: Float32Array, h: number) => {
  const t = new DataTexture(data, TW, h, RGBAFormat, FloatType);
  t.minFilter = t.magFilter = NearestFilter;
  t.needsUpdate = true;
  return t;
};

function grid([gw, gh]: [number, number]): BufferAttribute {
  const a = new Float32Array(gw * gh * 3);
  for (let y = 0; y < gh; y++)
    for (let x = 0; x < gw; x++) {
      const k = y * gw + x;
      a.set([(x + 0.5) / gw, (y + 0.5) / gh, (k * 0.61803398875) % 1], k * 3);
    }
  return new BufferAttribute(a, 3);
}

export function mountField(
  canvas: HTMLCanvasElement,
  input: FieldInput,
  cb: {
    onHover(i: number | null): void;
    onPick(i: number | null): void;
    /** Each frame while posts are called: the top of each column, in CSS px (x, y pairs). */
    onColumns?(xy: Float32Array | null): void;
    /** A shift-drag ended: every post now gathered under the brush. */
    onGather?(posts: number[]): void;
  },
): FieldHandle {
  const n = input.count;
  const th = Math.ceil(n / TW);
  const renderer = new WebGLRenderer({ canvas, antialias: false, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x0a0a0c, 1);
  const camera = new PerspectiveCamera(FOV, 1, 0.01, 30);
  const scene = new Scene();

  // seats and states live in textures: a new form is a new picture, not new plumbing
  const pad = () => new Float32Array(TW * th * 4);
  const data = { seatA: pad(), seatB: pad(), normA: pad(), normB: pad(), state: pad() };
  for (let i = 0; i < n; i++) data.state.set([1, 1, 0, input.aspect[i]], i * 4);
  const tex = {
    seatA: floatTex(data.seatA, th), seatB: floatTex(data.seatB, th),
    normA: floatTex(data.normA, th), normB: floatTex(data.normB, th),
    state: floatTex(data.state, th),
  };
  const atlas = new Texture(input.atlas);
  atlas.colorSpace = NoColorSpace; // raw shader, no output encode: bytes pass through
  atlas.minFilter = atlas.magFilter = LinearFilter;
  atlas.generateMipmaps = false;
  atlas.needsUpdate = true;

  const shared = {
    tSeatA: { value: tex.seatA }, tSeatB: { value: tex.seatB },
    tNormA: { value: tex.normA }, tNormB: { value: tex.normB },
    tState: { value: tex.state },
    uMix: { value: 1 }, uFormMix: { value: 1 }, uTime: { value: 0 },
    uPx: { value: 1 }, uTile: { value: TILE }, uDust: { value: DUST },
  };

  const geo = new InstancedBufferGeometry();
  geo.setAttribute("position", grid(GRID));
  geo.setAttribute("iPost", new InstancedBufferAttribute(Float32Array.from({ length: n }, (_, i) => i), 1));
  geo.instanceCount = n;
  const material = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: vert(false), fragmentShader: FRAG,
    uniforms: {
      ...shared,
      uAtlas: { value: atlas }, uGrid: { value: GRID }, uAtlasGrid: { value: input.atlasGrid },
      uHover: { value: -1 }, uHidden: { value: -1 }, uQuiet: { value: 1 },
    },
  });
  const cloud = new Points(geo, material);
  cloud.frustumCulled = false; // three sees only the base grid's bounds, not the seats
  scene.add(cloud);

  const slots = SHARP_SLOTS[0] * SHARP_SLOTS[1];
  const sheet = document.createElement("canvas");
  sheet.width = SHARP_SLOTS[0] * SHARP_CELL[0];
  sheet.height = SHARP_SLOTS[1] * SHARP_CELL[1];
  const pen = sheet.getContext("2d")!;
  const sharpTex = new CanvasTexture(sheet);
  sharpTex.colorSpace = NoColorSpace;
  sharpTex.minFilter = sharpTex.magFilter = LinearFilter;
  sharpTex.generateMipmaps = false;
  const sharpPost = new InstancedBufferAttribute(new Float32Array(slots).fill(-1), 1);
  const sharpGeo = new InstancedBufferGeometry();
  sharpGeo.setAttribute("position", grid(SHARP_GRID));
  sharpGeo.setAttribute("iPost", sharpPost);
  sharpGeo.instanceCount = slots;
  const sharpMat = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: vert(true), fragmentShader: FRAG,
    uniforms: {
      ...shared,
      uAtlas: { value: sharpTex }, uGrid: { value: SHARP_GRID }, uAtlasGrid: { value: SHARP_SLOTS },
      uHover: material.uniforms.uHover, uHidden: material.uniforms.uHidden, uQuiet: material.uniforms.uQuiet,
    },
  });
  const sharp = new Points(sharpGeo, sharpMat);
  sharp.frustumCulled = false;
  scene.add(sharp);

  const heroGeo = new InstancedBufferGeometry();
  heroGeo.setAttribute("position", grid(HERO));
  heroGeo.instanceCount = 1;
  const blank = new DataTexture(new Uint8Array([20, 20, 22, 255]), 1, 1);
  blank.needsUpdate = true;
  const heroMat = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: HERO_VERT, fragmentShader: FRAG,
    uniforms: {
      ...shared,
      uCover: { value: blank }, uGrid: { value: HERO },
      uPost: { value: 0 }, uIn: { value: 0 }, uAspect: { value: 0.5625 }, uRelief: { value: 0.16 },
    },
  });
  const hero = new Points(heroGeo, heroMat);
  hero.frustumCulled = false;
  hero.visible = false;
  scene.add(hero);

  const controls = createControls();
  let base: Seats | null = null; // the form's own seats
  let seats: Seats | null = null; // ... with the called posts standing where they were called
  const called = new Map<number, number[]>(); // post -> x, y, z, then the way it faces
  let columns: number[][] = []; // the top of each column of called posts
  const columnsXY = new Float32Array(8);
  let home: Home = "orbit";
  let selected = -1;
  let hovered: number | null = null;
  let pointer: [number, number] | null = null;
  let spin = 0;
  let idle = 0;
  let lastYaw = 0;
  let room = 0;
  let lastZoom = 0.5, zoomAtPick = 0.5;
  let sound = false;
  const center = new Vector3();
  const view = { r: 2.9, shift: 0 };
  let video: HTMLVideoElement | null = null;
  let cover: Texture | null = null;
  let disposed = false;

  const dropCover = () => {
    // a paused video still holds its download's connection: empty it
    if (video) { video.pause(); video.removeAttribute("src"); video.load(); video = null; }
    cover?.dispose();
    cover = null;
    heroMat.uniforms.uCover.value = blank;
  };

  const aim = (i: number) => {
    if (!seats) return;
    const [x, y, z] = [seats.nrm[i * 3], seats.nrm[i * 3 + 1], seats.nrm[i * 3 + 2]];
    const want = Math.atan2(x, z) - spin;
    const turn = Math.atan2(Math.sin(want - lastYaw), Math.cos(want - lastYaw));
    controls.setTarget(lastYaw + turn, Math.asin(Math.max(-1, Math.min(1, y))));
  };

  const tween = (target: object, vars: gsap.TweenVars) => {
    gsap.to(target, reducedMotion() ? { ...vars, duration: 0 } : vars);
  };

  const flag = (i: number, bit: 1 | 2 | 4, on: boolean) => {
    const w = data.state[i * 4 + 3];
    const flags = Math.floor(w / 4 + 1e-3);
    const has = Math.floor(flags / bit) % 2 === 1;
    if (has !== on) { data.state[i * 4 + 3] = w + (on ? 4 : -4) * bit; tex.state.needsUpdate = true; }
  };

  // every post leaves for where it now belongs; what was the target becomes the start
  const move = (first: boolean, duration: number) => {
    if (!base) return;
    const next: Seats = { pos: base.pos.slice(), nrm: base.nrm.slice() };
    for (const [i, at] of called) { next.pos.set(at.slice(0, 3), i * 3); next.nrm.set(at.slice(3), i * 3); }
    const m = shared.uMix.value;
    for (let i = 0; i < n; i++)
      for (let c = 0; c < 3; c++) {
        data.seatA[i * 4 + c] += (data.seatB[i * 4 + c] - data.seatA[i * 4 + c]) * m;
        data.normA[i * 4 + c] += (data.normB[i * 4 + c] - data.normA[i * 4 + c]) * m;
        data.seatB[i * 4 + c] = next.pos[i * 3 + c];
        data.normB[i * 4 + c] = next.nrm[i * 3 + c];
      }
    if (first) { data.seatA.set(data.seatB); data.normA.set(data.normB); }
    for (const t of [tex.seatA, tex.seatB, tex.normA, tex.normB]) t.needsUpdate = true;
    seats = next;
    gsap.killTweensOf(shared.uMix);
    shared.uMix.value = first ? 1 : 0;
    if (!first) tween(shared.uMix, { value: 1, duration, ease: "power2.inOut" });
  };

  const sendHome = () => {
    for (const i of called.keys()) flag(i, 1, false);
    called.clear();
    columns = [];
    cb.onColumns?.(null);
  };

  // the sharp tier: which posts hold a slot, and the covers still on their way
  const slotOf = new Map<number, number>();
  const held: (number | null)[] = Array.from({ length: slots }, () => null);
  const loading = new Set<number>();
  let sheetDirty = false;
  const release = (i: number) => {
    const k = slotOf.get(i);
    if (k === undefined) return;
    slotOf.delete(i);
    held[k] = null;
    sharpPost.setX(k, -1);
    sharpPost.needsUpdate = true;
    flag(i, 2, false);
  };
  const sharpen = (i: number) => {
    const src = input.cover(i);
    if (!src || loading.has(i) || loading.size >= 6) return;
    loading.add(i);
    const img = new Image();
    const done = () => { loading.delete(i); };
    img.onerror = done;
    img.onload = () => {
      done();
      const k = held.indexOf(null);
      if (disposed || !wanted.has(i) || slotOf.has(i) || k < 0) return;
      const [cw, ch] = SHARP_CELL;
      pen.drawImage(img, (k % SHARP_SLOTS[0]) * cw, Math.floor(k / SHARP_SLOTS[0]) * ch, cw, ch);
      sheetDirty = true;
      held[k] = i;
      slotOf.set(i, k);
      pending.push([i, k]);
    };
    img.src = src;
  };
  // a slot goes live only once its pixels are on the card, or it would flash the last cover
  const pending: [number, number][] = [];
  let wanted = new Set<number>();
  const choose = () => {
    if (!seats) return;
    const w = canvas.clientWidth, h = canvas.clientHeight, cam = camera.position;
    const px = shared.uPx.value, p = new Vector3();
    const want: [number, number][] = [];
    for (let i = 0; i < n; i++) {
      if (i === selected) continue;
      const isCalled = called.has(i);
      if (!isCalled && i !== hovered && data.state[i * 4 + 1] < 0.5) continue;
      const [x, y, z] = [seats.pos[i * 3], seats.pos[i * 3 + 1], seats.pos[i * 3 + 2]];
      const facing =
        seats.nrm[i * 3] * (cam.x - x) + seats.nrm[i * 3 + 1] * (cam.y - y) + seats.nrm[i * 3 + 2] * (cam.z - z);
      if (facing <= 0) continue;
      const depth = Math.hypot(cam.x - x, cam.y - y, cam.z - z);
      if (!isCalled && (TILE * 1.33 * px) / depth < SHARP_FROM) continue;
      p.set(x, y, z).project(camera);
      if (p.z > 1 || Math.abs(p.x) > 1.1 || Math.abs(p.y) > 1.1) continue;
      // called posts first, then whatever is nearest the middle of the picture
      want.push([i, isCalled ? -1 : Math.hypot((p.x * w) / h, p.y)]);
    }
    want.sort((a, b) => a[1] - b[1]);
    wanted = new Set(want.slice(0, slots).map(([i]) => i));
    for (const i of [...slotOf.keys()]) if (!wanted.has(i)) release(i);
    for (const i of wanted) if (!slotOf.has(i)) sharpen(i);
  };
  let chooseIn = 0, sheetIn = 0;

  const pick = (): number | null => {
    if (!seats || !pointer) return null;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    const p = new Vector3(), cam = camera.position;
    const pxPerUnit = h / (2 * Math.tan((FOV * Math.PI) / 360));
    let best: number | null = null, bestDepth = Infinity;
    for (let i = 0; i < n; i++) {
      const [x, y, z] = [seats.pos[i * 3], seats.pos[i * 3 + 1], seats.pos[i * 3 + 2]];
      const facing =
        seats.nrm[i * 3] * (cam.x - x) + seats.nrm[i * 3 + 1] * (cam.y - y) + seats.nrm[i * 3 + 2] * (cam.z - z);
      if (facing <= 0) continue;
      const depth = Math.hypot(cam.x - x, cam.y - y, cam.z - z);
      if (depth >= bestDepth) continue;
      p.set(x, y, z).project(camera);
      if (p.z > 1) continue;
      const dx = ((p.x - pointer[0]) * w) / 2, dy = ((p.y - pointer[1]) * h) / 2;
      const reach = (TILE * 0.62 * pxPerUnit) / depth;
      if (Math.abs(dx) < reach && Math.abs(dy) < reach * 1.25) { best = i; bestDepth = depth; }
    }
    return best;
  };

  const ndc = (e: PointerEvent): [number, number] => {
    const r = canvas.getBoundingClientRect();
    // the picture is drawn shifted left by half the room on the right
    const x = e.clientX - r.left + view.shift;
    return [(x / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1)];
  };
  // shift-drag is a brush: formed posts it passes over are gathered
  const gathered = new Set<number>();
  let brushing = false;
  const brush = () => {
    if (!seats || !pointer) return;
    const w = canvas.clientWidth, h = canvas.clientHeight, cam = camera.position, p = new Vector3();
    for (let i = 0; i < n; i++) {
      if (gathered.has(i) || data.state[i * 4 + 1] < 0.5) continue;
      const [x, y, z] = [seats.pos[i * 3], seats.pos[i * 3 + 1], seats.pos[i * 3 + 2]];
      const facing =
        seats.nrm[i * 3] * (cam.x - x) + seats.nrm[i * 3 + 1] * (cam.y - y) + seats.nrm[i * 3 + 2] * (cam.z - z);
      if (facing <= 0) continue;
      p.set(x, y, z).project(camera);
      if (p.z > 1 || Math.hypot(((p.x - pointer[0]) * w) / 2, ((p.y - pointer[1]) * h) / 2) > BRUSH) continue;
      gathered.add(i);
      flag(i, 4, true);
    }
    if (gathered.size && selected < 0) tween(material.uniforms.uQuiet, { value: 0.45, duration: 0.4 });
  };
  const onDown = (e: PointerEvent) => {
    canvas.setPointerCapture(e.pointerId);
    pointer = ndc(e);
    idle = 0;
    brushing = e.shiftKey && selected < 0;
    if (brushing) brush();
    else controls.down(e.clientX, e.clientY);
  };
  const onMove = (e: PointerEvent) => {
    pointer = ndc(e);
    if (brushing) { idle = 0; brush(); } else controls.move(e.clientX, e.clientY);
  };
  const onUp = (e: PointerEvent) => {
    canvas.releasePointerCapture(e.pointerId);
    if (brushing) { brushing = false; cb.onGather?.([...gathered]); return; }
    const { tap } = controls.up();
    if (tap) cb.onPick(pick());
  };
  const onLeave = () => { pointer = null; };
  const onWheel = (e: WheelEvent) => {
    e.preventDefault();
    idle = 0;
    controls.wheel(e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY);
  };
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.addEventListener("wheel", onWheel, { passive: false });

  let raf = 0;
  let last = performance.now();
  let rate = 60;
  const loop = (now: number) => {
    raf = requestAnimationFrame(loop);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    rate += (1 / Math.max(dt, 1e-3) - rate) * 0.05;
    shared.uTime.value += dt;
    idle += dt;
    // left alone, an orbiting form turns slowly; it holds still while something is read
    if (home !== "front" && selected < 0 && !controls.dragging && idle > 2.5 && !reducedMotion()) spin += dt * 0.035;
    const { yaw, pitch, zoom } = controls.step(dt);
    lastYaw = yaw;
    const a = yaw + spin, cosP = Math.cos(pitch);
    lastZoom = zoom;
    // a post is first read at the distance that fits it, however far in the field was
    const r = selected >= 0 ? (view.r * (0.7 + zoom * 0.6)) / (0.7 + zoomAtPick * 0.6) : view.r * (0.5 + zoom);
    camera.position.set(
      center.x + Math.sin(a) * cosP * r, center.y + Math.sin(pitch) * r, center.z + Math.cos(a) * cosP * r,
    );
    camera.lookAt(center);
    const w = canvas.clientWidth, h = Math.max(1, canvas.clientHeight);
    if (view.shift > 0.5) camera.setViewOffset(w, h, view.shift, 0, w, h);
    else camera.clearViewOffset();
    camera.updateMatrixWorld();
    shared.uPx.value = (h * renderer.getPixelRatio()) / (2 * Math.tan((FOV * Math.PI) / 360));
    if (!controls.dragging) {
      const hit = pick();
      const shown = hit === selected ? null : hit;
      if (shown !== hovered) { hovered = shown; material.uniforms.uHover.value = shown ?? -1; cb.onHover(shown); }
    }
    if (video && cover && video.readyState >= 2) cover.needsUpdate = true;
    if ((chooseIn -= dt) <= 0) { chooseIn = 0.25; choose(); }
    if ((sheetIn -= dt) <= 0 && sheetDirty) {
      sheetIn = 0.12;
      sheetDirty = false;
      sharpTex.needsUpdate = true;
      for (const [i, k] of pending.splice(0)) {
        if (slotOf.get(i) !== k) continue;
        sharpPost.setX(k, i);
        sharpPost.needsUpdate = true;
        flag(i, 2, true);
      }
    }
    if (columns.length && cb.onColumns) {
      const v = new Vector3();
      columns.forEach((c, k) => {
        v.set(c[0], c[1], c[2]).project(camera);
        columnsXY[k * 2] = ((v.x + 1) / 2) * w;
        columnsXY[k * 2 + 1] = ((1 - v.y) / 2) * h;
      });
      cb.onColumns(columnsXY);
    }
    renderer.render(scene, camera);
  };
  raf = requestAnimationFrame(loop);

  const resize = new ResizeObserver(() => {
    const w = canvas.clientWidth, h = Math.max(1, canvas.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  });
  resize.observe(canvas);

  const rest = () => {
    tween(center, { x: 0, y: 0, z: 0, duration: 0.9, ease: "power3.inOut" });
    tween(view, { r: REST[home], shift: 0, duration: 0.9, ease: "power3.inOut" });
  };

  return {
    setSeats(s, where) {
      const first = base === null;
      base = s;
      // a called post keeps its place beside the one being read while the rest re-form
      move(first, 2.2);
      if (where !== home) {
        home = where;
        if (where === "front") { spin = 0; controls.setTarget(lastYaw - Math.atan2(Math.sin(lastYaw), Math.cos(lastYaw)), 0); }
      }
      if (selected >= 0) {
        aim(selected);
        const [i, l] = [selected * 3, HERO_LIFT];
        center.set(s.pos[i] + s.nrm[i] * l, s.pos[i + 1] + s.nrm[i + 1] * l, s.pos[i + 2] + s.nrm[i + 2] * l);
      } else rest();
    },
    setForms(form, lift) {
      const m = shared.uFormMix.value;
      for (let i = 0; i < n; i++) {
        data.state[i * 4] += (data.state[i * 4 + 1] - data.state[i * 4]) * m;
        data.state[i * 4 + 1] = form[i];
        data.state[i * 4 + 2] = lift[i];
      }
      tex.state.needsUpdate = true;
      gsap.killTweensOf(shared.uFormMix);
      shared.uFormMix.value = 0;
      tween(shared.uFormMix, { value: 1, duration: 1.3, ease: "power2.out" });
    },
    select(next) {
      dropCover();
      gsap.killTweensOf(heroMat.uniforms.uIn);
      if (called.size) { sendHome(); move(false, 1.1); }
      if (!next || !seats) {
        selected = -1;
        hero.visible = false;
        material.uniforms.uHidden.value = -1;
        heroMat.uniforms.uIn.value = 0;
        tween(material.uniforms.uQuiet, { value: gathered.size ? 0.45 : 1, duration: 0.6 });
        rest();
        return;
      }
      if (selected < 0) zoomAtPick = lastZoom;
      const i = (selected = next.i);
      // the field steps back while one post is read
      tween(material.uniforms.uQuiet, { value: 0.32, duration: 0.6 });
      idle = 0;
      hero.visible = true;
      material.uniforms.uHidden.value = i;
      heroMat.uniforms.uPost.value = i;
      heroMat.uniforms.uAspect.value = input.aspect[i];
      heroMat.uniforms.uIn.value = 0;
      tween(heroMat.uniforms.uIn, { value: 1, duration: 1.1, ease: "power2.out" });
      const wear = (t: Texture) => {
        if (disposed || selected !== i) { t.dispose(); return; }
        t.colorSpace = NoColorSpace;
        t.minFilter = t.magFilter = LinearFilter;
        t.generateMipmaps = false;
        cover = t;
        heroMat.uniforms.uCover.value = t;
      };
      if (next.video) {
        const v = document.createElement("video");
        v.muted = !sound; v.loop = true; v.playsInline = true; v.src = next.video;
        video = v;
        wear(new VideoTexture(v));
        void v.play().catch(() => undefined);
      } else if (next.image) {
        const img = new Image();
        img.onload = () => { const t = new Texture(img); t.needsUpdate = true; wear(t); };
        img.src = next.image;
      }
      aim(i);
      const [x, y, z] = [seats.pos[i * 3], seats.pos[i * 3 + 1], seats.pos[i * 3 + 2]];
      const [nx, ny, nz] = [seats.nrm[i * 3], seats.nrm[i * 3 + 1], seats.nrm[i * 3 + 2]];
      tween(center, {
        x: x + nx * HERO_LIFT, y: y + ny * HERO_LIFT, z: z + nz * HERO_LIFT, duration: 0.9, ease: "power3.inOut",
      });
      // far enough that the cloud fills about two thirds of the height
      const tall = (TILE / Math.sqrt(Math.min(1.9, Math.max(0.5, input.aspect[i])))) * HERO_SCALE;
      const dist = tall / (0.66 * 2 * Math.tan((FOV * Math.PI) / 360));
      tween(view, { r: dist, shift: room / 2, duration: 0.9, ease: "power3.inOut" });
    },
    call(groups) {
      if (!base || selected < 0) return;
      sendHome();
      if (groups) {
        const i = selected * 3;
        const n0 = new Vector3(base.nrm[i], base.nrm[i + 1], base.nrm[i + 2]);
        // the same frame the shader builds, so a column stands square to the post it flanks
        const e1 = new Vector3().crossVectors(Math.abs(n0.y) > 0.9 ? new Vector3(1, 0, 0) : new Vector3(0, 1, 0), n0).normalize();
        const e2 = new Vector3().crossVectors(n0, e1);
        const mid = new Vector3(base.pos[i], base.pos[i + 1], base.pos[i + 2]).addScaledVector(n0, HERO_LIFT);
        const ar = Math.min(1.9, Math.max(0.5, input.aspect[selected]));
        const half = (TILE * Math.sqrt(ar) * HERO_SCALE) / 2;
        const tall = (TILE / Math.sqrt(ar)) * HERO_SCALE;
        const at = (x: number, y: number) => mid.clone().addScaledVector(e1, x).addScaledVector(e2, y);
        const sides = Math.ceil(groups.length / 2);
        groups.forEach((g, k) => {
          // the first half of the groups stand left of the post, nearest group innermost
          const left = k < sides;
          const out = left ? sides - 1 - k : k - sides;
          const x = (left ? -1 : 1) * (half + KIN_GAP + out * KIN_PITCH[0]);
          const top = ((KIN_ROWS - 1) / 2) * KIN_PITCH[1];
          g.slice(0, KIN_ROWS).forEach((post, r) => {
            const p = at(x, top - r * KIN_PITCH[1]);
            called.set(post, [p.x, p.y, p.z, n0.x, n0.y, n0.z]);
            flag(post, 1, true);
          });
          columns.push(at(x, top + KIN_PITCH[1] * 0.56).toArray());
        });
        // step back until the columns fit beside and above the post
        const t = Math.tan((FOV * Math.PI) / 360);
        const free = Math.max(0.5, (canvas.clientWidth - room) / Math.max(1, canvas.clientHeight));
        const wide = half + KIN_GAP + (sides - 1) * KIN_PITCH[0] + TILE;
        const high = (KIN_ROWS - 1) * KIN_PITCH[1] + TILE * 1.4 + 0.035; // and the label above
        const dist = Math.max(tall / (0.66 * 2 * t), high / (0.9 * 2 * t), wide / (0.94 * t * free));
        tween(view, { r: dist, duration: 0.9, ease: "power3.inOut" });
      } else {
        const tall = (TILE / Math.sqrt(Math.min(1.9, Math.max(0.5, input.aspect[selected])))) * HERO_SCALE;
        tween(view, { r: tall / (0.66 * 2 * Math.tan((FOV * Math.PI) / 360)), duration: 0.9, ease: "power3.inOut" });
      }
      move(false, 1.3);
    },
    release() {
      for (const i of gathered) flag(i, 4, false);
      gathered.clear();
      if (selected < 0) tween(material.uniforms.uQuiet, { value: 1, duration: 0.5 });
    },
    setRoom(px) {
      room = px;
      if (selected >= 0) tween(view, { shift: px / 2, duration: 0.5 });
    },
    setSound(on) {
      sound = on;
      if (video) video.muted = !on;
    },
    fps: () => rate,
    dispose() {
      disposed = true;
      cancelAnimationFrame(raf);
      resize.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("wheel", onWheel);
      for (const t of [shared.uMix, shared.uFormMix, heroMat.uniforms.uIn, material.uniforms.uQuiet, center, view]) gsap.killTweensOf(t);
      dropCover();
      for (const t of Object.values(tex)) t.dispose();
      sharpTex.dispose();
      sharpGeo.dispose();
      sharpMat.dispose();
      atlas.dispose();
      blank.dispose();
      geo.dispose();
      heroGeo.dispose();
      material.dispose();
      heroMat.dispose();
      renderer.dispose();
    },
  };
}
