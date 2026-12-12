import {
  BufferAttribute,
  BufferGeometry,
  DataTexture,
  DynamicDrawUsage,
  FloatType,
  GLSL3,
  HalfFloatType,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  LinearFilter,
  Matrix3,
  Matrix4,
  Mesh,
  NearestFilter,
  NoColorSpace,
  OrthographicCamera,
  PerspectiveCamera,
  PlaneGeometry,
  Points,
  RawShaderMaterial,
  RepeatWrapping,
  RGBAFormat,
  Scene,
  Texture,
  Vector3,
  Vector4,
  WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { gsap, reducedMotion } from "../motion";
import { createControls } from "../orb/controls";
import type { Atlas, Target } from "./assign";
import { matchColors, rng, seat, sourcePoints } from "./assign";
import { createCards } from "./cards";
import type { View } from "./reach";
import { createReach } from "./reach";
import type { Controls, Frame, HandPose, Mode } from "./types";
import { FACE_POINTS, HAND_POINTS } from "./types";

const TW = 64; // the seat texture is TW wide, one texel a post
const TILE = 0.052; // a cover's side on the unit sphere, as the square root of its area
const BACK: [number, number] = [10, 18]; // points across and down a post that is not part of the thing
const FOV = 45;
const REST = 2.9; // camera distance at the middle of the zoom
const THING = 1.5; // the thing's longer side, in sphere radii: it has to fit inside the shell
const BOW = 0.34; // how far a point swings out on its way, in sphere radii
const MARK_W = 512; // landmark texture: hands on row 0, the face on row 1
const WIND_REACH = 0.14; // a fingertip's reach across the view, in sphere radii
const HOLD: [number, number] = [0.4, 2.4]; // how small and how large two hands can make the thing
const PICK_PX = 12; // how near a tap must land to a point
const DEPTH = 0.3; // share of a landmark's depth the mirror keeps
const PANE_FORWARD = 0.55; // how far toward the eye the hand's pane stands from the hand
const FRONT = 1.1; // how far in front of the sphere's middle the mirrored hands and face stand
const GRAB: [number, number] = [0.25, 0.55]; // openness under which the left hand takes hold of the sphere, and over which it lets go
const GRAB_PX = 600; // pointer travel a hand's move across half the camera's height stands for
const GRAB_ZOOM = 1100; // wheel travel per doubling of the hand's size, by its natural log
const SHY = 5; // hand speed toward it, in sphere radii a second, that sends the creature off
const HELD: [number, number] = [0.45, 0.7]; // openness under which a hand near it holds it, and over which it lets go
const HOLD_REACH = 0.55; // how near the palm must be to take hold, in sphere radii
const FLEE_S = 1.4; // seconds it keeps away
const GAP = 0.3; // seconds a hand may go unread before what it holds is let go
const TAKE = 0.15; // a hand takes over the gather once its reading is this near where the gather stands
const STALE = 0.5; // seconds without a camera frame before the hands are taken as gone
export const ROOM = 400; // px the picked post's words take on the right; its picture centers in the rest
export const CARD = 0.65; // the picked picture's height as a share of the view's, when it is taller than wide

// a hand as the bones points hang on: the fingers, then the palm filled across
export const FINGERS = [0, 1, 1, 2, 2, 3, 3, 4, 5, 6, 6, 7, 7, 8, 9, 10, 10, 11, 11, 12, 13, 14, 14, 15, 15, 16, 17, 18, 18, 19, 19, 20];
const PALM = [0, 5, 5, 9, 9, 13, 13, 17, 0, 17, 0, 9, 0, 13, 1, 5, 5, 13, 9, 17, 5, 17];

const COMMON = /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D tSeat, tLift, uAtlas;
uniform mat4 modelViewMatrix, projectionMatrix;
uniform vec3 cameraPosition;
uniform vec2 uAtlasGrid;
uniform float uPx, uTile, uPaneOn;
uniform vec4 uLens, uPane; // lens: where on the sphere, and how strong; pane: its normal and its distance from the middle

float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
ivec2 texel(float post) { return ivec2(int(mod(post, ${TW}.0)), int(floor(post / ${TW}.0))); }
void basis(vec3 n, out vec3 e1, out vec3 e2) {
  vec3 ref = abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
  e1 = normalize(cross(ref, n));
  e2 = cross(n, e1);
}
// where a post's point sits on the shell, the color it carries, and how lit it is (under 0: its card is out)
vec3 homeOf(float post, vec2 at, out vec3 n, out vec2 size, out vec3 color, out float lit) {
  vec4 s = texelFetch(tSeat, texel(post), 0);
  n = normalize(s.xyz);
  vec3 e1, e2;
  basis(n, e1, e2);
  float ar = clamp(s.w, 0.5, 1.9);
  // under the hand covers swell and stand out; what a pane cuts stands large and the rest falls back
  float lens = uLens.w * exp(-(1.0 - dot(n, uLens.xyz)) / 0.006);
  float cut = 1.0 - smoothstep(0.05, 0.17, abs(dot(s.xyz, uPane.xyz) - uPane.w));
  float grow = (1.0 + 1.5 * lens) * mix(1.0, mix(0.4, 2.1, cut), uPaneOn);
  lit = texelFetch(tLift, texel(post), 0).x < 0.5 ? -1.0 : mix(1.0, mix(0.2, 1.0, cut), uPaneOn);
  size = vec2(uTile * sqrt(ar), uTile / sqrt(ar)) * grow;
  s.xyz *= 1.0 + 0.09 * lens + 0.07 * cut * uPaneOn;
  float col = mod(post, uAtlasGrid.x), row = floor(post / uAtlasGrid.x);
  color = textureLod(uAtlas, vec2((col + at.x) / uAtlasGrid.x, 1.0 - (row + 1.0 - at.y) / uAtlasGrid.y), 0.0).rgb;
  return s.xyz + e1 * (at.x - 0.5) * size.x + e2 * (at.y - 0.5) * size.y;
}
`;

// every post that is not part of the thing: a coarse picture on the shell, behind it
const BACK_VERT = /* glsl */ `${COMMON}
in vec3 position; // across 0..1, up 0..1, a random number
in float iPost;
uniform vec2 uGrid;
uniform float uQuiet, uOpen;
out vec3 vColor;
out float vRound;
void main() {
  vec3 n, color; vec2 size; float lit;
  vec3 p = homeOf(iPost, position.xy, n, size, color, lit);
  float facing = dot(n, normalize(cameraPosition - p));
  // the near side of the shell thins out so the thing inside can be seen
  if (hash(vec2(iPost * 0.731, position.z * 53.9)) < smoothstep(-0.35, 0.3, facing) * uOpen || lit < 0.0) p = vec3(1e6);
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float px = uPx / max(0.02, -mv.z);
  gl_PointSize = max(1.0, max(size.x / uGrid.x, size.y / uGrid.y) * px * 1.12);
  vColor = color * uQuiet * lit * mix(0.3, 1.0, smoothstep(-0.25, 0.3, facing));
  vRound = 0.0;
}`;

// the creature's skin, drawn once per frame into a picture of every direction: how far out the body
// stands that way, how deep the fold there is, and how hard it was to find
const FIELD_VERT = /* glsl */ `
in vec3 position;
out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
const FIELD_FRAG = /* glsl */ `precision highp float;
in vec2 vUv;
uniform float uPower, uPhase;
out vec4 outColor;
// distance to a Mandelbulb whose power and twist drift, so the body is never the same twice
float de(vec3 pos, out float trap) {
  vec3 z = pos;
  float dr = 1.0, r = 0.0;
  trap = 1e9;
  for (int i = 0; i < ${8}; i++) {
    r = length(z);
    if (r > 2.0) break;
    float th = acos(clamp(z.y / r, -1.0, 1.0)), ph = atan(z.z, z.x);
    dr = pow(r, uPower - 1.0) * uPower * dr + 1.0;
    float zr = pow(r, uPower);
    th = th * uPower + uPhase;
    ph = ph * uPower + uPhase * 0.6;
    z = zr * vec3(sin(th) * cos(ph), cos(th), sin(th) * sin(ph)) + pos;
    trap = min(trap, length(z));
  }
  return 0.5 * log(r) * r / dr;
}
void main() {
  float lon = (vUv.x - 0.5) * 6.2831853, lat = vUv.y * 3.14159265;
  vec3 d = vec3(sin(lat) * cos(lon), cos(lat), sin(lat) * sin(lon));
  // walk in from outside along this direction until the skin is met
  float t = 0.0, trap = 1.0, steps = 0.0;
  for (int i = 0; i < 72; i++) {
    float gap = de(d * (1.3 - t), trap);
    if (gap < 0.0012 || t > 1.22) break;
    t += gap * 0.7;
    steps += 1.0;
  }
  outColor = vec4(1.3 - min(t, 1.22), trap, steps / 72.0, 1.0);
}`;

// the points the thing is made of: each has a home on the shell and a place in the thing
const VERT = /* glsl */ `${COMMON}
in vec4 aHome; // post, across, up, a random number
in vec3 aPlace, aNext; // its place in the thing now, and in the one it is changing into
in vec4 aBind; // the bone it rides when mirrored: landmark, landmark, how far along, whose (0 none)
in vec3 aOff; // how far off that bone it sits, as a share of the limb's width
uniform sampler2D tMark;
uniform mat3 uHold;
uniform vec4 uWind[2];
uniform vec3 uSeen, uMarkSize, uBack, uCardAt, uCardX, uCardY;
uniform vec2 uGrid;
uniform float uGather, uSwap, uSpacing, uGrow, uPicked, uPick, uReach, uBow, uCreature, uSize;
uniform mat3 uTumble;
uniform vec3 uAt, uLight;
uniform sampler2D tField;
out vec3 vColor;
out float vRound;
vec3 toward(vec2 uv) {
  float lon = (uv.x - 0.5) * 6.2831853, lat = uv.y * 3.14159265;
  return vec3(sin(lat) * cos(lon), cos(lat), sin(lat) * sin(lon));
}
void main() {
  float post = aHome.x, late = aHome.w;
  vec3 n, color; vec2 size; float lit;
  vec3 home = homeOf(post, aHome.yz, n, size, color, lit);
  vec3 dir = normalize(vec3(hash(vec2(late, 1.3)), hash(vec2(late, 7.1)), hash(vec2(late, 3.9))) - 0.5);

  // points leave one after another, and swing out on the way
  float g = smoothstep(0.0, 1.0, clamp(uGather * 1.6 - late * 0.6, 0.0, 1.0));
  float sw = smoothstep(0.0, 1.0, clamp(uSwap * 1.5 - hash(vec2(late, 5.5)) * 0.5, 0.0, 1.0));
  vec3 raw = mix(aPlace, aNext, sw);
  float glow = 1.0; // how lit this part of the creature's skin is
  vec3 hide = vec3(1.0);
  if (uCreature > 0.001) {
    vec3 d = normalize(raw + 1e-5);
    vec2 uv = vec2(atan(d.z, d.x) / 6.2831853 + 0.5, acos(clamp(d.y, -1.0, 1.0)) / 3.14159265);
    vec3 f = textureLod(tField, uv, 0.0).xyz;
    // the skin's slope, from its neighbors a step along and a step down
    vec2 e = vec2(1.0 / 768.0, 0.0);
    vec3 here = d * f.x;
    vec3 along = toward(uv + e.xy) * textureLod(tField, uv + e.xy, 0.0).x - here;
    vec3 down = toward(uv + e.yx * 2.0) * textureLod(tField, uv + e.yx * 2.0, 0.0).x - here;
    vec3 nrm = normalize(cross(down, along) + d * 1e-4);
    if (dot(nrm, d) < 0.0) nrm = -nrm;
    nrm = normalize(uHold * (uTumble * nrm));
    // deep folds are shadowed; ridges catch a key light from above and a rim from behind
    float deep = smoothstep(0.25, 0.85, f.y) * (1.0 - 0.6 * f.z);
    float key = max(dot(nrm, uLight), 0.0), rim = pow(1.0 - max(dot(nrm, uBack), 0.0), 3.0);
    glow = (0.14 + 1.35 * key + 0.5 * rim) * mix(0.28, 1.0, deep);
    // sage in the folds, bone on the swells, and a flush of pink where the skin was hardest to find
    hide = mix(vec3(0.36, 0.62, 0.5), vec3(0.95, 0.9, 0.74), smoothstep(0.35, 0.85, f.y));
    hide = mix(hide, vec3(1.0, 0.42, 0.45), smoothstep(0.3, 0.7, f.z) * 0.8);
    raw = mix(raw, uTumble * (d * f.x * 0.5) * uSize * 0.8, uCreature);
  }
  vec3 place = uHold * raw + uAt * uCreature + dir * uBow * 0.5 * sin(3.14159 * sw);
  vec3 p = mix(home, place, g) + dir * uBow * sin(3.14159 * g);
  float cell = mix(max(size.x / uGrid.x, size.y / uGrid.y), uSpacing * uGrow * mix(1.0, uSize * 1.25, uCreature), g);
  float loose = sin(3.14159 * g);
  float shade = mix(max(lit, 0.0), mix(1.0, glow, uCreature), g);
  if (lit < 0.0 && g < 0.5) p = vec3(1e6);

  int who = int(aBind.w + 0.5);
  if (who > 0) {
    int row = who == 3 ? 1 : 0, from = who == 2 ? ${HAND_POINTS} : 0;
    vec3 a = texelFetch(tMark, ivec2(from + int(aBind.x + 0.5), row), 0).xyz;
    vec3 b = texelFetch(tMark, ivec2(from + int(aBind.y + 0.5), row), 0).xyz;
    float seen = who == 1 ? uSeen.x : who == 2 ? uSeen.y : uSeen.z;
    float wide = who == 1 ? uMarkSize.x : who == 2 ? uMarkSize.y : uMarkSize.z;
    float m = smoothstep(0.0, 1.0, clamp(seen * 1.5 - hash(vec2(late, 9.7)) * 0.5, 0.0, 1.0));
    p = mix(p, mix(a, b, aBind.z) + aOff * wide, m) + dir * uBow * 0.4 * sin(3.14159 * m);
    cell = mix(cell, wide * 0.14, m);
    loose = max(loose, m);
  }

  if (abs(post - uPicked) < 0.5) {
    float k = smoothstep(0.0, 1.0, clamp(uPick * 1.5 - late * 0.5, 0.0, 1.0));
    p = mix(p, uCardAt + uCardX * (aHome.y - 0.5) + uCardY * (aHome.z - 0.5), k);
    cell = mix(cell, length(uCardX) / uGrid.x, k);
    loose *= 1.0 - k;
  }

  // a fingertip pushes what is under it aside and drags it around, whatever its depth
  for (int i = 0; i < 2; i++) {
    vec3 d = p - uWind[i].xyz;
    d -= uBack * dot(d, uBack);
    float f = uWind[i].w * exp(-dot(d, d) / (2.0 * uReach * uReach));
    p += (normalize(d + dir * 1e-3) * 0.1 + cross(uBack, d) * 1.4 + dir * 0.06) * f;
    loose = max(loose, f);
  }

  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_Position = projectionMatrix * mv;
  float px = uPx / max(0.02, -mv.z);
  gl_PointSize = max(1.0, cell * px * mix(1.12, 0.7, loose));
  // the creature wears its own hide over the colors of the posts it is made of
  float lum = dot(color, vec3(0.3, 0.59, 0.11));
  vColor = mix(color, mix(color, hide, 0.75) * (0.7 + 0.5 * lum), uCreature * g) * shade;
  vRound = loose;
}`;

const FRAG = /* glsl */ `
precision highp float;
in vec3 vColor;
in float vRound;
out vec4 outColor;
void main() {
  // a point in flight is a round grain; one that has arrived fills its square
  vec2 q = gl_PointCoord - 0.5;
  if (vRound > 0.25 && dot(q, q) > 0.25) discard;
  outColor = vec4(vColor, 1.0);
}`;

export type CloudInput = {
  count: number;
  aspect: ArrayLike<number>;
  /** Each post's place on the unit sphere. */
  seats: ArrayLike<ArrayLike<number>>;
  image: HTMLImageElement;
  atlas: Atlas;
  atlasGrid: [number, number];
  /** Where a post's cover is served, depth beside it. */
  tile(post: number): string;
};

export type CloudHandle = {
  /** The posts the thing is made of, and how many points each gives. Returns the point count. */
  setTheme(posts: number[], grid: [number, number]): number;
  /** What the points gather into: exactly as many places as there are points. */
  setTarget(target: Target): void;
  /** 0 the cloud, 1 the thing; over `seconds` when given. */
  setGather(to: number, seconds?: number): void;
  /** What the hands ask for, each camera frame; null when the camera is off. */
  setHands(controls: Controls | null, frame: Frame | null): void;
  setMirror(on: boolean): void;
  /** Pairs of face landmarks points can hang between. */
  setFaceEdges(edges: Uint16Array): void;
  /** Bring one post's points forward as its own picture; null sends them back. */
  show(post: number | null): void;
  /** Undo what two hands did to the thing. */
  resetHold(): void;
  /** Whether the gathered thing is the creature: a body that folds, tumbles and comes to the right hand. */
  setCreature(on: boolean): void;
  /** What the hands mean. */
  setMode(mode: Mode): void;
  /** Each post's nearest posts, nearest first: the ones that follow it when it is pulled out. */
  setKin(kin: (post: number) => number[]): void;
  /** The camera whose picture stands behind the canvas: hands are placed to land on it. */
  setCamera(video: HTMLVideoElement | null): void;
  /** Stand one post's true picture in front, with a larger still and its video; null sends it home. */
  open(post: number | null, image?: string, video?: string): void;
  fps(): number;
  dispose(): void;
};

const floatTex = (data: Float32Array, w: number, h: number) => {
  const t = new DataTexture(data, w, h, RGBAFormat, FloatType);
  t.minFilter = t.magFilter = NearestFilter;
  t.needsUpdate = true;
  return t;
};

function grid([gw, gh]: [number, number]): BufferAttribute {
  const a = new Float32Array(gw * gh * 3);
  for (let k = 0; k < gw * gh; k++)
    a.set([((k % gw) + 0.5) / gw, (Math.floor(k / gw) + 0.5) / gh, (k * 0.61803398875) % 1], k * 3);
  return new BufferAttribute(a, 3);
}

export function mountCloud(
  canvas: HTMLCanvasElement,
  input: CloudInput,
  cb: {
    /** A tap landed on a point of this post; null when it landed on nothing. */
    onPick(post: number | null): void;
    /** Each frame: how gathered the points are, 0..1. Written to the page without React. */
    onGather?(v: number): void;
    /** A post on the sphere was asked to open, by a click or a pull; null asks to send it back. */
    onOpen(post: number | null): void;
    /** A fist took these posts, or let them go. */
    onScoop(posts: number[] | null): void;
  },
): CloudHandle {
  const n = input.count;
  const th = Math.ceil(n / TW);
  // see-through where nothing is drawn: the camera's picture stands behind the canvas
  const renderer = new WebGLRenderer({ canvas, antialias: false, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x0a0a0c, 0);
  const camera = new PerspectiveCamera(FOV, 1, 0.01, 30);
  const scene = new Scene();

  const seats = new Float32Array(TW * th * 4);
  for (let i = 0; i < n; i++) seats.set([input.seats[i][0], input.seats[i][1], input.seats[i][2], input.aspect[i]], i * 4);
  const seatTex = floatTex(seats, TW, th);
  const marks = new Float32Array(MARK_W * 2 * 4);
  const markTex = floatTex(marks, MARK_W, 2);
  const atlas = new Texture(input.image);
  atlas.colorSpace = NoColorSpace; // raw shader, no output encode: bytes pass through
  atlas.minFilter = atlas.magFilter = LinearFilter;
  atlas.generateMipmaps = false;
  atlas.needsUpdate = true;

  // per post: 1 on the sphere, 0 while its card is out
  const lift = new Float32Array(TW * th * 4).fill(1);
  const liftTex = floatTex(lift, TW, th);
  const shared = {
    tSeat: { value: seatTex }, tLift: { value: liftTex }, uAtlas: { value: atlas }, uAtlasGrid: { value: input.atlasGrid },
    uPx: { value: 1 }, uTile: { value: TILE },
    uLens: { value: new Vector4(0, 0, 1, 0) }, uPane: { value: new Vector4(1, 0, 0, 0) }, uPaneOn: { value: 0 },
  };
  const seatAt = (post: number) => new Vector3(seats[post * 4], seats[post * 4 + 1], seats[post * 4 + 2]);
  const cards = createCards(scene, seatAt, (post) => input.aspect[post], (post) => input.tile(post), (post, out) => {
    lift[post * 4] = out ? 0 : 1;
    liftTex.needsUpdate = true;
  });
  const reach = createReach(cards, seats, n, (post) => input.aspect[post], cb);
  let mode: Mode = "gather";
  let lastHands: HandPose[] = [];
  let lastHandsAt = 0;
  let grab: { size: number } | null = null; // the left hand's hold on the sphere
  let creature = false;
  const field = new WebGLRenderTarget(768, 384, { type: HalfFloatType, depthBuffer: false });
  field.texture.wrapS = RepeatWrapping; // the seam at the back of the body
  field.texture.minFilter = field.texture.magFilter = LinearFilter;
  field.texture.generateMipmaps = false;
  const fieldMat = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: FIELD_VERT, fragmentShader: FIELD_FRAG,
    uniforms: { uPower: { value: 8 }, uPhase: { value: 0 } },
  });
  const fieldScene = new Scene();
  const fieldQuad = new Mesh(new PlaneGeometry(2, 2), fieldMat);
  fieldQuad.frustumCulled = false;
  fieldScene.add(fieldQuad);
  const fieldCam = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  let fieldAt = -1; // when the skin was last drawn
  const being = { t: 0, turn: 0, fled: 0, size: 1, at: new Vector3(), to: new Vector3(), was: new Vector3(), had: false, held: false, gap: 9, press: 0 };
  const tumbleAxis = new Vector3(), tumble4 = new Matrix4();
  let camAspect = 4 / 3;

  const backPosts = new InstancedBufferAttribute(Float32Array.from({ length: n }, (_, i) => i), 1);
  backPosts.setUsage(DynamicDrawUsage);
  const backGeo = new InstancedBufferGeometry();
  backGeo.setAttribute("position", grid(BACK));
  backGeo.setAttribute("iPost", backPosts);
  backGeo.instanceCount = n;
  const backMat = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: BACK_VERT, fragmentShader: FRAG,
    uniforms: { ...shared, uGrid: { value: BACK }, uQuiet: { value: 0.42 }, uOpen: { value: 0 } },
  });
  const back = new Points(backGeo, backMat);
  back.frustumCulled = false; // three sees only the base grid's bounds, not the seats
  scene.add(back);

  const hold = new Matrix3().identity().multiplyScalar(THING);
  const material = new RawShaderMaterial({
    glslVersion: GLSL3, vertexShader: VERT, fragmentShader: FRAG,
    uniforms: {
      ...shared,
      tMark: { value: markTex }, uHold: { value: hold },
      uWind: { value: [new Vector4(), new Vector4()] },
      uSeen: { value: new Vector3() }, uMarkSize: { value: new Vector3(0.02, 0.02, 0.01) },
      uBack: { value: new Vector3(0, 0, 1) },
      uCardAt: { value: new Vector3() }, uCardX: { value: new Vector3() }, uCardY: { value: new Vector3() },
      uGrid: { value: [40, 72] },
      uGather: { value: 0 }, uSwap: { value: 0 }, uSpacing: { value: 0.004 }, uGrow: { value: 1 },
      uPicked: { value: -1 }, uPick: { value: 0 }, uReach: { value: WIND_REACH }, uBow: { value: BOW },
      uCreature: { value: 0 }, uSize: { value: 1 }, uTumble: { value: new Matrix3() }, uAt: { value: new Vector3() },
      uLight: { value: new Vector3(0, 1, 0) }, tField: { value: field.texture },
    },
  });
  let geo: BufferGeometry | null = null;
  let cloud: Points | null = null;

  const controls = createControls();
  const state = {
    want: 0, // where gather is headed
    ready: 0, // 0 until the points have places to go
    open: 0,
  };
  const seen = [0, 0, 0]; // each mirrored limb, fading in and out: left hand, right hand, face
  let count = 0; // points in the thing
  let colors: Uint8Array = new Uint8Array(0);
  let places = new Float32Array(0); // the places in use, for taps
  let faceEdges: Uint16Array = new Uint16Array(0);
  let hands: Controls | null = null;
  let frame: Frame | null = null;
  let mirrorOn = false;
  let picked = -1;
  let held: { from: Matrix3 } | null = null; // the thing as it was when two hands took hold
  const base = new Matrix3().identity(); // which way the thing faces, with every turn and stretch the hands have left
  let straighten = true; // face the eye again at the next frame
  let letGrip = false; // a grip still up when the thing was set straight: ignored until the hands part
  let engaged = false; // a hand has taken over the gather
  let handsAt = 0; // when the camera last spoke
  let pointer: [number, number] | null = null;
  let stirring = false;
  let spin = 0, idle = 0, rate = 60;
  let disposed = false;

  const tween = (target: object, vars: gsap.TweenVars) => {
    gsap.to(target, { overwrite: "auto", ...vars, ...(reducedMotion() ? { duration: 0 } : {}) });
  };

  const applyHold = (m: Matrix3) => { hold.copy(m).multiplyScalar(THING); };

  // which bone each point rides when a limb is mirrored: a fifth to each hand, a third to the face
  const bind = () => {
    if (!geo || !count) return;
    const b = new Float32Array(count * 4), off = new Float32Array(count * 3);
    const next = rng(count + 17);
    const bones = [...FINGERS, ...PALM];
    for (let i = 0; i < count; i++) {
      const r = next();
      const who = r < 0.2 ? 1 : r < 0.4 ? 2 : r < 0.75 && faceEdges.length ? 3 : 0;
      const palm = next() < 0.3; // the palm's share of a hand's points: more makes it a slab
      let a = 0, c = 0, wide = 1;
      if (who === 3) {
        const e = Math.floor(next() * (faceEdges.length / 2)) * 2;
        a = faceEdges[e]; c = faceEdges[e + 1];
      } else if (who) {
        const e = palm
          ? FINGERS.length + Math.floor(next() * (PALM.length / 2)) * 2
          : Math.floor(next() * (FINGERS.length / 2)) * 2;
        a = bones[e]; c = bones[e + 1];
        wide = e >= FINGERS.length ? 1.15 : 1; // the palm is a little thicker than a finger
      }
      b.set([a, c, next(), who], i * 4);
      // a point somewhere inside a ball around the bone
      const u = next() * 2 - 1, t = next() * 6.2831853, rad = Math.cbrt(next()) * wide, s = Math.sqrt(1 - u * u);
      off.set([s * Math.cos(t) * rad, s * Math.sin(t) * rad, u * rad], i * 3);
    }
    geo.setAttribute("aBind", new BufferAttribute(b, 4));
    geo.setAttribute("aOff", new BufferAttribute(off, 3));
  };

  const spacing = (pos: Float32Array) => {
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    for (let i = 0; i < pos.length; i += 3) {
      x0 = Math.min(x0, pos[i]); x1 = Math.max(x1, pos[i]);
      y0 = Math.min(y0, pos[i + 1]); y1 = Math.max(y1, pos[i + 1]);
    }
    // bright parts hold more points than their share of the area, so a point may be a little larger
    return Math.sqrt(((x1 - x0) * (y1 - y0)) / Math.max(1, pos.length / 3)) * THING * 1.25;
  };

  const right = new Vector3(), up = new Vector3(), backward = new Vector3(), center = new Vector3();
  let half = 1; // mirror space's half height in sphere radii, at the middle of the scene
  let near = 1; // how much smaller a thing FRONT nearer the eye must be to look the same size
  const toWorld = (x: number, y: number, z: number, out: Float32Array | number[], at: number) => {
    out[at] = center.x + (right.x * x + up.x * y + backward.x * z) * half;
    out[at + 1] = center.y + (right.y * x + up.y * y + backward.y * z) * half;
    out[at + 2] = center.z + (right.z * x + up.z * y + backward.z * z) * half;
  };

  // landmarks chase what the camera reads, so a dropped frame does not jerk the limb
  const world = new Float32Array(3);
  const follow = (src: Float32Array, points: number, row: number, from: number, k: number, fresh: boolean) => {
    for (let j = 0; j < points; j++) {
      // the mirror stands in front of the sphere, shrunk so it covers the same part of the view;
      // depth is damped: placed in full, a near hand swells past the size the mirror shows it at
      toWorld(src[j * 3] * near, src[j * 3 + 1] * near, src[j * 3 + 2] * DEPTH * near + FRONT / half, world, 0);
      const at = (row * MARK_W + from + j) * 4;
      for (let c = 0; c < 3; c++) marks[at + c] = fresh ? world[c] : marks[at + c] + (world[c] - marks[at + c]) * k;
    }
  };

  const slotOf = (h: HandPose[]): (HandPose | null)[] => {
    const out: (HandPose | null)[] = [null, null];
    for (const hand of h) {
      const want = hand.side === "left" ? 0 : 1;
      if (!out[want]) out[want] = hand;
      else if (!out[1 - want]) out[1 - want] = hand;
    }
    return out;
  };

  const mv = new Matrix4();
  const hit3 = new Vector3();
  const view: View = {
    right, up, backward, eye: camera.position, tan: 1, r: 1, aspect: 1, half: 1,
    card: material.uniforms.uCardAt.value as Vector3, tall: 1,
  };
  const pickAt = (): number | null => {
    if (!pointer || !count) return null;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    mv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const e = mv.elements;
    const project = (x: number, y: number, z: number): [number, number, number] | null => {
      const cw = e[3] * x + e[7] * y + e[11] * z + e[15];
      if (cw <= 0) return null;
      return [(e[0] * x + e[4] * y + e[8] * z + e[12]) / cw, (e[1] * x + e[5] * y + e[9] * z + e[13]) / cw, cw];
    };
    const near = (sx: number, sy: number, reach: number) =>
      Math.abs(((sx - pointer![0]) * w) / 2) < reach && Math.abs(((sy - pointer![1]) * h) / 2) < reach;
    let best: number | null = null, depth = Infinity;
    if (material.uniforms.uGather.value > 0.85 && state.ready > 0.9) {
      const m = hold.elements;
      const home = geo!.getAttribute("aHome").array;
      for (let i = 0; i < count; i++) {
        const [x, y, z] = [places[i * 3], places[i * 3 + 1], places[i * 3 + 2]];
        const s = project(m[0] * x + m[3] * y + m[6] * z, m[1] * x + m[4] * y + m[7] * z, m[2] * x + m[5] * y + m[8] * z);
        if (s && s[2] < depth && near(s[0], s[1], PICK_PX)) { best = home[i * 4]; depth = s[2]; }
      }
    }
    return best;
  };

  const ndc = (e: PointerEvent): [number, number] => {
    const r = canvas.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1)];
  };
  const onDown = (e: PointerEvent) => {
    canvas.setPointerCapture(e.pointerId);
    pointer = ndc(e);
    idle = 0;
    stirring = e.shiftKey;
    if (!stirring) controls.down(e.clientX, e.clientY);
  };
  const onMove = (e: PointerEvent) => {
    pointer = ndc(e);
    if (!stirring) controls.move(e.clientX, e.clientY);
  };
  const onUp = (e: PointerEvent) => {
    canvas.releasePointerCapture(e.pointerId);
    if (stirring) { stirring = false; return; }
    // with a post forward, a tap anywhere sends it back: the points behind its picture are not for picking
    if (!controls.up().tap) return;
    if (picked >= 0) cb.onPick(null);
    else if (!reach.tap()) cb.onPick(pickAt());
  };
  const onLeave = () => { pointer = null; stirring = false; };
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

  const turn = new Matrix4(), spin4 = new Matrix4(), turned = new Matrix3(), axis = new Vector3();
  let raf = 0;
  let last = performance.now();
  const loop = (now: number) => {
    raf = requestAnimationFrame(loop);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    rate += (1 / Math.max(dt, 1e-3) - rate) * 0.05;
    idle += dt;
    const u = material.uniforms;
    const busy = hands?.present || picked >= 0 || reach.opened >= 0 || pointer !== null || u.uGather.value > 0.05;
    // left alone, the cloud turns slowly; it holds still once something is made of it
    if (!busy && !controls.dragging && idle > 2.5 && !reducedMotion()) spin += dt * 0.035;
    // the right hand acts on the posts; the left, closed, takes hold of the sphere: moved it turns it, nearer brings it nearer
    if (hands && now / 1000 - handsAt > STALE) { hands = null; frame = null; }
    const seenHands = hands?.present && now / 1000 - lastHandsAt < GAP ? lastHands : [];
    const left = seenHands.find((hd) => hd.side === "left") ?? null;
    const closed = !!left && left.open < (grab ? GRAB[1] : GRAB[0]) && !left.fingers.some(Boolean);
    if (left && closed) {
      const x = left.palm[0] * GRAB_PX, y = -left.palm[1] * GRAB_PX;
      if (!grab) { grab = { size: left.size }; controls.down(x, y); }
      controls.move(x, y);
      controls.wheel(-Math.log(left.size / grab.size) * GRAB_ZOOM);
      grab.size = left.size;
      idle = 0;
    } else if (grab && (!left || left.open > GRAB[1])) {
      grab = null;
      controls.up();
    }
    const { yaw, pitch, zoom } = controls.step(dt);
    const a = yaw + spin, cosP = Math.cos(pitch), r = REST * (0.5 + zoom);
    camera.position.set(Math.sin(a) * cosP * r, Math.sin(pitch) * r, Math.cos(a) * cosP * r);
    camera.lookAt(center);
    camera.updateMatrixWorld();
    const m = camera.matrixWorld.elements;
    right.set(m[0], m[1], m[2]);
    up.set(m[4], m[5], m[6]);
    backward.set(m[8], m[9], m[10]);
    u.uBack.value.copy(backward);
    const w = canvas.clientWidth, h = Math.max(1, canvas.clientHeight);
    const tan = Math.tan((FOV * Math.PI) / 360);
    shared.uPx.value = (h * renderer.getPixelRatio()) / (2 * tan);
    // the camera's picture covers the view, as the one behind the canvas does, so a hand lands on itself
    half = tan * r * Math.max(1, w / h / camAspect);
    near = (r - FRONT) / r;

    // a hand drives the gather directly; without one it rests where it was last put
    // the fist, the pointing finger and the two-hand hold mean these things only in the gather mode
    const ctl = mode === "gather" && !creature && hands?.present ? hands : null;
    const asked = ctl ? ctl.gather : null;
    // an open hand coming into view must not undo a gather: it takes over only from where the gather stands
    if (asked === null) engaged = false;
    else if (engaged || Math.abs(asked - state.want) < TAKE) {
      engaged = true;
      gsap.killTweensOf(state, "want");
      state.want = asked;
    }
    const chase = 1 - Math.exp(-dt * 10);
    u.uGather.value += (state.want * state.ready - u.uGather.value) * chase;
    cb.onGather?.(u.uGather.value);

    let grip = ctl ? ctl.hold : null;
    if (!grip) letGrip = false;
    else if (letGrip) grip = null;
    // in the cloud the thing keeps facing the eye, so it gathers face on wherever the sphere has turned
    if (straighten || (!grip && u.uGather.value < 0.02)) {
      base.set(right.x, up.x, backward.x, right.y, up.y, backward.y, right.z, up.z, backward.z);
      straighten = false;
    }
    if (grip) {
      held ??= { from: base.clone() };
      // both angles arrive right-handed, about the line of sight and about the view's vertical
      turn.makeRotationAxis(axis.copy(backward), grip.roll).multiply(spin4.makeRotationAxis(up, grip.yaw));
      turned.setFromMatrix4(turn).multiply(held.from);
      const size = Math.cbrt(Math.abs(held.from.determinant()));
      base.copy(turned).multiplyScalar(Math.min(HOLD[1], Math.max(HOLD[0], size * grip.scale)) / size);
    } else held = null;
    applyHold(base);
    u.uGrow.value = Math.cbrt(Math.abs(base.determinant()));

    const marked = slotOf(frame?.hands ?? []);
    const k = 1 - Math.exp(-dt * 28);
    marked.forEach((hand, slot) => {
      const show = mirrorOn && mode === "gather" && !creature && hand ? 1 : 0;
      if (hand) {
        follow(hand.points, HAND_POINTS, 0, slot * HAND_POINTS, k, seen[slot] < 0.02);
        u.uMarkSize.value.setComponent(slot, hand.size * half * near * 0.13);
      }
      seen[slot] += (show - seen[slot]) * (1 - Math.exp(-dt * 6));
    });
    const face = frame?.face ?? null;
    if (face) {
      follow(face, FACE_POINTS, 1, 0, k, seen[2] < 0.02);
      // across the eyes, outer corner to outer corner: the face's own ruler
      u.uMarkSize.value.z = Math.hypot(face[33 * 3] - face[263 * 3], face[33 * 3 + 1] - face[263 * 3 + 1]) * half * near * 0.05;
    }
    seen[2] += ((mirrorOn && mode === "gather" && !creature && face ? 1 : 0) - seen[2]) * (1 - Math.exp(-dt * 6));
    if (frame) markTex.needsUpdate = true;
    u.uSeen.value.set(seen[0], seen[1], seen[2]);

    // fingertips first, then the pointer while shift is held
    const winds: [number, number, number, number][] = [];
    for (const wd of ctl ? ctl.wind : []) {
      const at = [0, 0, 0];
      toWorld(wd.at[0], wd.at[1], 0, at, 0);
      winds.push([at[0], at[1], at[2], wd.strength]);
    }
    if (stirring && pointer && winds.length < 2) {
      const reach = tan * r;
      winds.push([
        right.x * pointer[0] * reach * (w / h) + up.x * pointer[1] * reach,
        right.y * pointer[0] * reach * (w / h) + up.y * pointer[1] * reach,
        right.z * pointer[0] * reach * (w / h) + up.z * pointer[1] * reach,
        1,
      ]);
    }
    (u.uWind.value as Vector4[]).forEach((v, i) => {
      const t = winds[i];
      if (t) v.set(t[0], t[1], t[2], v.w + (t[3] - v.w) * (1 - Math.exp(-dt * 12)));
      else v.w *= Math.exp(-dt * 5);
    });

    // the picked post's picture stands between the eye and the thing, in the middle of the free part
    const ar = picked >= 0 ? Math.min(1.9, Math.max(0.5, input.aspect[picked])) : 0.5625;
    const d = r * 0.55, tall = (tan * d * 2 * CARD) / Math.max(1, ar);
    u.uCardAt.value.copy(camera.position).addScaledVector(backward, -d).addScaledVector(right, (-tan * d * ROOM) / h);

    const first = seenHands.find((hd) => hd.side === "right") ?? null;

    // the creature: it wanders and tumbles on its own, comes to the right hand, sits small on an open palm,
    // and backs off across the room when the hand comes at it fast
    const alive = creature && mode === "gather" ? u.uGather.value : 0;
    u.uCreature.value += (alive - u.uCreature.value) * (1 - Math.exp(-dt * 3));
    being.t += dt;
    being.fled = Math.max(0, being.fled - dt);
    let size = 1;
    if (first && mode === "gather") {
      const at = [0, 0, 0];
      toWorld(first.palm[0], first.palm[1], 0, at, 0);
      hit3.set(at[0], at[1], at[2]);
      const speed = being.had ? hit3.distanceTo(being.was) / Math.max(dt, 1e-3) : 0;
      being.was.copy(hit3);
      being.had = true;
      // a hand closing around it holds it; held, it goes where the hand goes and is not startled
      const near = hit3.distanceTo(being.at) < HOLD_REACH;
      if (first.open < HELD[0] && near) being.held = true;
      else if (first.open > HELD[1]) being.held = false;
      // only a hand rushing toward it startles it, not one moving away or across
      const closing = hit3.distanceTo(being.at) < being.gap - speed * dt * 0.5;
      being.gap = hit3.distanceTo(being.at);
      if (!being.held && closing && speed > SHY && being.fled <= 0) being.fled = FLEE_S;
      if (being.fled > 0) being.to.copy(hit3).multiplyScalar(-0.7);
      else {
        // in the palm: small while held, a little larger resting on an open hand
        size = being.held ? 0.34 : 0.5;
        being.to.copy(hit3).addScaledVector(up, being.held ? 0 : 0.12);
      }
    } else {
      being.had = false;
      being.held = false;
      being.to.set(0, 0, 0).addScaledVector(right, Math.sin(being.t * 0.23) * 0.7).addScaledVector(up, Math.sin(being.t * 0.31) * 0.25);
    }
    being.at.lerp(being.to, 1 - Math.exp(-dt * (being.held ? 22 : being.fled > 0 ? 5 : 4)));
    being.size += (size - being.size) * (1 - Math.exp(-dt * 3));
    being.turn += dt * (being.fled > 0 ? 3.2 : 0.55);
    tumbleAxis.set(Math.sin(being.t * 0.17), 1, Math.cos(being.t * 0.13)).normalize();
    (u.uTumble.value as Matrix3).setFromMatrix4(tumble4.makeRotationAxis(tumbleAxis, being.turn));
    (u.uLight.value as Vector3).set(0, 0, 0).addScaledVector(right, -0.45).addScaledVector(up, 0.75).addScaledVector(backward, 0.5).normalize();
    // the skin is redrawn 30 times a second while the creature is out: the body morphs slowly
    if (u.uCreature.value > 0.01 && being.t - fieldAt > 1 / 30) {
      fieldAt = being.t;
      // a closing hand presses it into a tighter, spikier body; startled, it bristles
      being.press += ((first && mode === "gather" ? 1 - first.open : 0) - being.press) * 0.15;
      fieldMat.uniforms.uPower.value = 6.5 + 1.5 * Math.sin(being.t * 0.11) + 3 * being.press + (being.fled > 0 ? 1.5 : 0);
      fieldMat.uniforms.uPhase.value = being.t * 0.35;
      renderer.setRenderTarget(field);
      renderer.render(fieldScene, fieldCam);
      renderer.setRenderTarget(null);
    }
    u.uSize.value = being.size;
    (u.uAt.value as Vector3).copy(being.at).addScaledVector(up, Math.sin(being.t * 1.7) * 0.03);
    view.tan = tan; view.r = r; view.aspect = w / h; view.half = half; view.tall = tan * d * 2 * CARD;
    const calm = u.uGather.value < 0.15 && picked < 0 && mode !== "slice";
    const spot = reach.step(
      view,
      mode === "reach" ? first : null,
      hands?.present || controls.dragging || stirring ? null : pointer,
      calm,
    );
    const lens = shared.uLens.value;
    if (spot) lens.set(spot.x, spot.y, spot.z, lens.w + (1 - lens.w) * (1 - Math.exp(-dt * 10)));
    else lens.w *= Math.exp(-dt * 8);
    cards.step(dt, camera);

    // a flat hand is a pane through the sphere; without a hand the pointer slides one across
    let pane: [number, number, number, number] | null = null;
    if (mode === "slice" && first) {
      const [nx, ny, nz] = first.normal;
      axis.set(0, 0, 0).addScaledVector(right, nx).addScaledVector(up, ny).addScaledVector(backward, nz).normalize();
      // a hand at rest sits level with the middle of the sphere, where a pane facing the eye would cut only the rim
      const at = [0, 0, 0];
      toWorld(first.palm[0], first.palm[1], first.palm[2], at, 0);
      const w0 = at[0] * axis.x + at[1] * axis.y + at[2] * axis.z + PANE_FORWARD * backward.dot(axis);
      pane = [axis.x, axis.y, axis.z, Math.max(-0.95, Math.min(0.95, w0))];
    } else if (mode === "slice" && pointer && !hands?.present) {
      pane = [right.x, right.y, right.z, Math.max(-1, Math.min(1, pointer[0] * tan * r * (w / h)))];
    }
    // the hand is read some 20 times a second: follow fast, and only smooth across the gap between two reads
    const pv = shared.uPane.value, pk = 1 - Math.exp(-dt * 40);
    if (pane) {
      // the same pane with its normal turned over: follow it without passing through no pane at all
      if (pane[0] * pv.x + pane[1] * pv.y + pane[2] * pv.z < 0) pane = [-pane[0], -pane[1], -pane[2], -pane[3]];
      if (shared.uPaneOn.value < 0.02) pv.set(...pane);
      else pv.set(pv.x + (pane[0] - pv.x) * pk, pv.y + (pane[1] - pv.y) * pk, pv.z + (pane[2] - pv.z) * pk, pv.w + (pane[3] - pv.w) * pk);
    }
    shared.uPaneOn.value += ((pane ? 1 : 0) - shared.uPaneOn.value) * (1 - Math.exp(-dt * 12));

    u.uCardX.value.copy(right).multiplyScalar(tall * ar);
    u.uCardY.value.copy(up).multiplyScalar(tall);

    const open = Math.max(u.uGather.value, u.uPick.value, seen[0], seen[1], seen[2]);
    state.open += (open - state.open) * (1 - Math.exp(-dt * 6));
    backMat.uniforms.uOpen.value = state.open;
    // the creature stands in the room, not in front of the sphere it came from
    backMat.uniforms.uQuiet.value = (0.42 - 0.14 * state.open) * (1 - u.uCreature.value);
    back.visible = u.uCreature.value < 0.97;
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

  const drop = () => {
    if (cloud) scene.remove(cloud);
    geo?.dispose();
    geo = null;
    cloud = null;
  };

  return {
    setTheme(posts, g) {
      drop();
      gsap.killTweensOf(material.uniforms.uSwap);
      gsap.killTweensOf(material.uniforms.uSpacing);
      gsap.killTweensOf(state, "ready");
      // new points have no place yet: gathered, they would all stand at the middle
      material.uniforms.uGather.value = 0;
      const src = sourcePoints(posts, g, input.atlas);
      count = posts.length * g[0] * g[1];
      colors = src.color;
      places = new Float32Array(count * 3);
      state.ready = 0;
      material.uniforms.uSwap.value = 0;
      material.uniforms.uGrid.value = g;
      // every other post stays on the shell as a coarse picture
      const inTheme = new Set(posts);
      let nb = 0;
      for (let i = 0; i < n; i++) if (!inTheme.has(i)) backPosts.array[nb++] = i;
      backPosts.needsUpdate = true;
      backGeo.instanceCount = nb;
      if (picked >= 0 && !inTheme.has(picked)) { picked = -1; material.uniforms.uPicked.value = -1; }
      if (!count) return 0;
      geo = new BufferGeometry();
      geo.setAttribute("aHome", new BufferAttribute(src.home, 4));
      geo.setAttribute("aPlace", new BufferAttribute(places, 3));
      geo.setAttribute("aNext", new BufferAttribute(new Float32Array(count * 3), 3));
      // three draws as many points as its position attribute holds
      geo.setAttribute("position", new BufferAttribute(new Float32Array(count * 3), 3));
      bind();
      cloud = new Points(geo, material);
      cloud.frustumCulled = false;
      scene.add(cloud);
      return count;
    },
    setTarget(target) {
      if (!geo || target.pos.length !== count * 3) return;
      const next = seat(target, matchColors(colors, target.color));
      const u = material.uniforms;
      const land = (attr: string, from: ArrayLike<number> = next) => {
        const a = geo!.getAttribute(attr) as BufferAttribute;
        (a.array as Float32Array).set(from);
        a.needsUpdate = true;
      };
      if (state.ready < 0.5) {
        // the first place these points have: they go straight to it
        land("aPlace");
        land("aNext");
        places.set(next);
        u.uSpacing.value = spacing(next);
        tween(state, { ready: 1, duration: 0.4 });
        return;
      }
      gsap.killTweensOf(u.uSwap);
      // a change cut short: the points start again from where it was taking them
      if (u.uSwap.value > 0) { land("aPlace", geo.getAttribute("aNext").array); u.uSwap.value = 0; }
      land("aNext");
      const g = geo;
      tween(u.uSpacing, { value: spacing(next), duration: 1.8 });
      tween(u.uSwap, {
        value: 1, duration: 1.8, ease: "power2.inOut",
        onComplete: () => {
          if (disposed || g !== geo) return;
          land("aPlace");
          places.set(next);
          u.uSwap.value = 0;
        },
      });
      places.set(next); // taps answer for where the points are headed
    },
    setGather(to, seconds = 0) {
      idle = 0;
      gsap.killTweensOf(state, "want");
      if (seconds > 0) tween(state, { want: to, duration: seconds, ease: "power2.inOut" });
      else state.want = to;
    },
    setHands(c, f) {
      hands = c;
      frame = f;
      handsAt = performance.now() / 1000;
      if (f?.hands.length) { lastHands = f.hands; lastHandsAt = handsAt; }
      if (c?.present) idle = 0;
    },
    setMirror(on) { mirrorOn = on; },
    setFaceEdges(edges) {
      faceEdges = edges;
      bind();
    },
    show(post) {
      const u = material.uniforms;
      gsap.killTweensOf(u.uPick);
      if (post === null) {
        tween(u.uPick, { value: 0, duration: 0.7, ease: "power2.inOut", onComplete: () => { picked = -1; u.uPicked.value = -1; } });
        return;
      }
      picked = post;
      u.uPicked.value = post;
      u.uPick.value = 0;
      tween(u.uPick, { value: 1, duration: 1.1, ease: "power2.out" });
    },
    setMode(next) {
      if (next === mode) return;
      mode = next;
      reach.reset();
    },
    setKin(kin) { reach.setKin(kin); },
    setCreature(on) { creature = on; },
    setCamera(video) {
      camAspect = video ? video.videoWidth / Math.max(1, video.videoHeight) || 4 / 3 : 4 / 3;
    },
    open(post, image, video) {
      reach.open(post);
      if (post !== null) cards.sharpen(post, image, video);
    },
    resetHold() {
      held = null;
      straighten = true;
      letGrip = true;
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
      for (const t of [state, material.uniforms.uSwap, material.uniforms.uPick, material.uniforms.uSpacing]) gsap.killTweensOf(t);
      field.dispose();
      fieldMat.dispose();
      fieldQuad.geometry.dispose();
      reach.dispose();
      cards.dispose();
      liftTex.dispose();
      drop();
      backGeo.dispose();
      backMat.dispose();
      material.dispose();
      seatTex.dispose();
      markTex.dispose();
      atlas.dispose();
      renderer.dispose();
    },
  };
}
