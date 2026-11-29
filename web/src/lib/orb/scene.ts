import {
  AdditiveBlending,
  CatmullRomCurve3,
  ShaderMaterial,
  TubeGeometry,
  BufferGeometry,
  Camera,
  ClampToEdgeWrapping,
  DataTexture,
  BufferAttribute,
  CanvasTexture,
  Group,
  LineBasicMaterial,
  LineLoop,
  Sprite,
  SpriteMaterial,
  LineSegments,
  DoubleSide,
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
  MeshBasicMaterial,
  SRGBColorSpace,
  PerspectiveCamera,
  PlaneGeometry,
  Points,
  PointsMaterial,
  RawShaderMaterial,
  RGBAFormat,
  RepeatWrapping,
  Scene,
  SphereGeometry,
  Texture,
  Vector2,
  Vector3,
  WebGLRenderer,
  WebGLRenderTarget,
} from "three";
import { DUR, FLIGHT_EASE, gsap, reducedMotion } from "../motion";
import type { LayoutName, OrbData } from "../../api/orb";
import { PLANET_COAST_AMP, PLANET_FRAG, PLANET_VERT, loadRamp } from "../galaxy/scene";
import { buildAtlas, COLS, slotUv } from "./atlas";
import { coastLevels, coastRadius } from "./coast";
import { PLANT_FOOT, plant } from "./flower";
import { LAVA_RIDE, LAVA_SHARED } from "./lava";
import { createControls } from "./controls";
import { pickTile, tileScreenRect } from "./pick";
import { GRAIN, NO_COVER, ORBIT_OUT, SELECT, createRing, ringOpen, ringPhase, type RingData, type RingHandle, type RingItem } from "./ring";
import { DISPLAY } from "./face";

export const TILE_HALF = 0.055; // ~4.5deg cell radius, sized for the content-set scale (~500 tiles)
// search gather: three rows of four span GATHER_FILL of the view height, and the
// widest cover takes GATHER_TILE of its slot. The grid is a flat sheet facing the
// camera, held just inside the shell or floated well clear of it from outside.
const MATCH_MAX = 28, GATHER_COLS = 4, GATHER_ROWS = 3, GATHER_FILL = 0.62, GATHER_TILE = 0.93;
// library sheet: four rows of as many columns as the free width holds; a full page is MATCH_MAX tiles
export const SHELF_ROWS = 4, SHELF_FILL = 0.8, SHELF_COLS_MAX = 7;
export type SheetShape = { cols: number; rows: number; fill: number };
// a landed sheet tile on screen, css px from the canvas corner
export type SheetTile = { i: number; cx: number; top: number; bottom: number; w: number };
// inside, no corner of the sheet may pass this radius, or the shell's tiles cover it
const SHEET_REACH = 0.94;
const GATHER_LIFT_IN = 0.1, GATHER_LIFT_OUT = 0.4, GATHER_HOP = 0.1;
const GATHER_DUR = 0.6, GATHER_STAGGER = 0.02;
// a lens change: each tile's own trip is MORPH_DUR / (1 + MORPH_WAVE), and the far side starts that much later
const MORPH_DUR = 0.9, MORPH_WAVE = 0.4;
// how far a path's control point leans to the left of travel, per radian of trip
const BOW = 0.35;
// tiles the unit sphere is sized for; past it the radius grows with the count, so tiles keep their spacing
const UNIT_COUNT = 656;
// the sphere's size before its first tile has arrived, as a share of its full radius
const BIRTH_R = 0.62;
const SEARCH_DIM = 0.16;
// reading: the selected tile fills this share of the sky beside the reader, or of
// the height when the tile is tall; the camera's stand-off follows from it
const READ_FILL_W = 0.64, READ_FILL_H = 0.7;
const READ_MIN = 0.06, READ_MAX = 0.6; // stand-off bounds, in sphere radii
const READ_LONG = 1280; // long side of the read tile's own texture; most thumbnails are this large
const DIM_FILTER = 0.15;

export const GLOBE_R_CLOSE = 1.30; // wheel zoom=0: globe orbit radius (camera 1.30, tiles at 1.0, near 0.01 — no clip)
export const GLOBE_R_FAR = 4.0; // wheel zoom=1: globe orbit radius
export const restGlobeR = (z: number) => GLOBE_R_CLOSE + z * (GLOBE_R_FAR - GLOBE_R_CLOSE);

// inside mode: wheel zoom drives a forward dolly instead of fov (fov is fixed
// at the camera's constructed 60). Bound: tiles at radius 1, TILE_HALF 0.055,
// near plane 0.01 -> at zoom=1 (offset=MAX_FWD) distance to the tile plane is
// 1 - 0.72 = 0.28, comfortably above the 0.2 invariant and the near plane.
export const MAX_FWD = 0.72;
// sphere radius range; below 0.45 the far globe orbit leaves the far plane
export const RADIUS_MIN = 0.45;
export const RADIUS_MAX = 2.5;
// the sphere's size around the dial, against its size at rest: it swells from the ring through the orbits to the
// thread, then draws in to the dust and comes back out to the ring. Log-spaced on every arc.
export const turnRadius = (c: number) => {
  const t = c - Math.floor(c);
  if (t <= 0.5) return Math.pow(RADIUS_MAX, t * 2);
  if (t >= 0.75) return Math.pow(RADIUS_MIN, (1 - t) * 4);
  return Math.pow(RADIUS_MAX, 3 - t * 4) * Math.pow(RADIUS_MIN, t * 4 - 2);
};
// the turn equal to c that lies nearest from, so the dial is followed the short way around
export const nearTurn = (from: number, c: number) => {
  const d = c - from - Math.floor(c - from);
  return from + (d > 0.5 ? d - 1 : d);
};
const ATOM_MARGIN = 1.04; // room around the outermost orbit when the camera backs off to hold it
const ATOM_GRAIN = 0.7; // share of the size lost to the explode that orbiting grains get back
// pure so it's unit-testable without a camera/canvas: offset for the inside
// dolly at a given wheel-zoom value.
export function wheelDollyOffset(zoom: number): number {
  return zoom * MAX_FWD;
}

// Firefox/Gecko reports WheelEvent.deltaMode 1 (DOM_DELTA_LINE, ~3/tick)
// where Chromium reports 0 (DOM_DELTA_PIXEL, ~100/tick); mode 2 is
// DOM_DELTA_PAGE. Normalizing here (not in controls.wheel) keeps the pixel
// accumulator in controls.ts engine-agnostic.
export function normalizeWheelDelta(deltaY: number, deltaMode: number, clientHeight: number): number {
  if (deltaMode === 1) return deltaY * 33;
  if (deltaMode === 2) return deltaY * clientHeight;
  return deltaY;
}

const VERT = /* glsl */ `
precision highp float;
in vec3 position;
in vec2 uv;
in vec3 iPos;   // tile center on the unit sphere
in vec4 iUv;    // atlas u, v, span u, span v
in float iAspect; // width/height; the quad keeps its area, so sqrt scales each axis
in float iScale;  // density scale: tiles shrink where a layout bunches them
in float iIdx;
in float iBorn; // 0..1, the tile's place in the order of arrival
in float iTheme; // per-instance theme id
in float iFlat;  // 0 on the sphere, 1 on the search sheet
in vec3 iFlowerPos, iFlowerN, iFlowerUp; // the tile's seat on the flower: center, face, toward the tip
in vec2 iFlowerS; // its scale there, and 0..1 how late it leaves the sphere
uniform mat4 modelViewMatrix, projectionMatrix;
uniform vec3 uFlatR, uFlatU; // the sheet's right and up
uniform float uHovered, uHoverScale, uFocused;
uniform float uSize; // tile size against the unit sphere: falls as the sphere radius grows
uniform float uFacing; // 1 inside (tiles face the origin), -1 globe (tiles face outward)
uniform float uNeigh[8];
uniform float uNeighScale; // 1 at rest; the hovered tile's neighbors swell to it
uniform float uBirth; // pop-in: runs 0..1, tiles appear in the order they were added
uniform float uLavaHide; // 1 = not drawn: under lava a change of arrangement swaps places unseen
uniform float uFlower; // 0 the sphere, 1 the flower
out vec2 vUv;
out float vIdx;
out float vTheme;
out float vFlat;
out vec2 vQuad;   // 0..1 across the tile itself
out float vAspect;
out float vFk;   // 0 on the sphere, 1 seated on the plant
out float vFres; // 0 seen face on, 1 edge on
${LAVA_RIDE}
void main() {
  vFlat = iFlat;
  vQuad = uv;
  vAspect = iAspect;
  vec3 n = normalize(-iPos) * uFacing;
  vec3 ref = abs(n.y) > 0.9 ? vec3(1.0, 0.0, 0.0) : vec3(0.0, 1.0, 0.0);
  vec3 e1 = normalize(cross(ref, n));
  vec3 e2 = cross(n, e1);
  if (iFlat > 0.0) { e1 = normalize(mix(e1, uFlatR, iFlat)); e2 = normalize(mix(e2, uFlatU, iFlat)); }
  // the flower opens from the heart outward: each tile leaves the sphere in its turn
  // the stems rise first; a blossom opens once its stem has reached it, whorl by whorl
  float fk = clamp((uFlower - 0.3 - 0.45 * iFlowerS.y) / 0.25, 0.0, 1.0);
  fk = fk * fk * (3.0 - 2.0 * fk) * (1.0 - iFlat);
  vFk = fk;
  if (fk > 0.0) {
    n = normalize(mix(n, iFlowerN, fk));
    vec3 tip = mix(e2, iFlowerUp, fk);
    e2 = normalize(tip - n * dot(tip, n));
    e1 = cross(e2, n);
  }
  float s = (abs(iIdx - uHovered) < 0.5 || abs(iIdx - uFocused) < 0.5) ? uHoverScale : 1.0;
  for (int k = 0; k < 8; k++) if (abs(iIdx - uNeigh[k]) < 0.5) s *= uNeighScale;
  float born = smoothstep(0.0, 1.0, (uBirth * 1.35 - iBorn) / 0.35);
  s *= born * mix(iScale, iFlowerS.x, fk) * uSize * (1.0 - uLavaHide);
  float sx = sqrt(iAspect);
  vec3 at = iPos;
  if (uLavaPull > 0.0 && iFlat < 1.0 && abs(iIdx - uFocused) >= 0.5) {
    vec2 ride;
    vec3 from = normalize(iPos);
    vec3 to = lavaCarry(from, 1.0 - iFlat, 0.3, ride);
    at = to * length(iPos) * (1.0 + ride.x);
    // the tile keeps its own basis, turned along with it: recomputing one at the new place would roll it
    e1 = lavaTurn(e1, from, to);
    e2 = lavaTurn(e2, from, to);
    s *= ride.y;
  }
  // out past the sphere and back in, so tiles do not cut through its middle
  if (fk > 0.0) at = mix(at, iFlowerPos, fk) + normalize(iPos) * 0.35 * sin(3.14159 * fk);
  vec3 world = at + (e1 * position.x * sx + e2 * position.y / sx) * s;
  vUv = vec2(iUv.x + uv.x * iUv.z, iUv.y + uv.y * iUv.w);
  vIdx = iIdx;
  vTheme = iTheme; // constant across the quad; interpolation is a no-op
  vec4 mv = modelViewMatrix * vec4(world, 1.0);
  vFres = 1.0 - abs(dot(normalize((modelViewMatrix * vec4(n, 0.0)).xyz), normalize(mv.xyz)));
  // the tile being read wins depth over a neighbor that overlaps it; scaled along the eye ray, so no pixel moves
  if (abs(iIdx - uFocused) < 0.5) mv.xyz *= 0.85;
  gl_Position = projectionMatrix * mv;
}`;

const FRAG = /* glsl */ `
precision highp float;
uniform sampler2D uAtlas;
uniform float uFocused, uDim;      // focus dimming: everyone but uFocused
uniform float uTheme, uThemeDim;   // theme filter dim factor
uniform float uHovered;
uniform float uNeigh[8];           // hovered tile's embedding neighbors (-1 = none)
uniform float uNeighDim;           // 1 = off; below 1 dims everyone outside hovered + neighbors
uniform float uMatch[28];          // tiles on the sheet (-1 = none); the size is MATCH_MAX
uniform float uSearchDim;          // 1 = off; below 1 dims every tile the search did not match
in vec2 vUv;
uniform float uCull;               // 1 = tiles seen from behind are not drawn
in float vIdx;
in float vTheme;
in float vFlat;
in vec2 vQuad;
in float vAspect;
in float vFk;
in float vFres;
uniform float uFlora;     // 0 covers, 1 flora
uniform float uFloraLook; // an index into FLORA_LOOKS
uniform float uThemes;    // how many themes share the hue wheel
out vec4 outColor;
// h in turns
vec3 hsl(float h, float s, float l) {
  vec3 k = mod(vec3(0.0, 8.0, 4.0) + h * 12.0, 12.0);
  return l - s * min(l, 1.0 - l) * clamp(min(k - 3.0, 9.0 - k), -1.0, 1.0);
}
void main() {
  if (uCull > 0.5 && vFlat < 0.5 && !gl_FrontFacing) discard;
  vec3 c = texture(uAtlas, vUv).rgb;
  float alpha = 1.0;
  // a tile being read, or gathered on the search sheet, is its picture again
  float flora = abs(vIdx - uFocused) < 0.5 ? 0.0 : uFlora * (1.0 - vFlat);
  if (flora > 0.0) {
    // the same wheel themeColor paints the atlas with before a cover lands
    float hue = (vTheme < 0.0 ? uThemes : vTheme) / (uThemes + 1.0);
    float j = fract(sin(vIdx * 12.9898 + 3.1) * 43758.5453);
    vec2 p = vQuad * 2.0 - 1.0;
    vec3 fc;
    float cut = -1.0; // above 0 is outside the shape
    if (uFloraLook < 0.5) {
      fc = hsl(hue, 0.35, 0.22);
    } else if (uFloraLook < 1.5) {
      float r = length(p), a = atan(p.y, p.x);
      float petals = 5.0 + floor(j * 3.0);
      float edge = 0.55 + 0.45 * abs(cos(a * petals * 0.5 + j * 6.2832));
      cut = r - edge;
      fc = mix(hsl(hue, 0.45, mix(0.38, 0.17, r / edge)), hsl(hue + 0.08, 0.5, 0.62), smoothstep(0.24, 0.12, r));
    } else {
      fc = hsl(hue, 0.38, 0.05 + 0.33 * dot(c, vec3(0.299, 0.587, 0.114)));
    }
    // the shape closes in as flora arrives; at 0 the whole quad is inside it
    cut -= (1.0 - flora) * 1.5;
    alpha = 1.0 - smoothstep(0.0, max(1e-4, fwidth(cut) * 1.5), cut);
    if (alpha <= 0.0) discard;
    c = mix(c, fc, flora);
  }
  if (vFk > 0.0) {
    // on the plant a tile is a petal: round at the tip, drawn in toward the heart, its long side the length
    vec2 p = vQuad * 2.0 - 1.0;
    float l = vAspect >= 1.0 ? p.x : p.y, sh = vAspect >= 1.0 ? p.y : p.x;
    float w = sqrt(max(0.0, 1.0 - l * l)) * (0.42 + 0.58 * smoothstep(-1.0, 0.25, l));
    float edge = abs(sh) - w + (1.0 - vFk) * 1.5;
    float a2 = 1.0 - smoothstep(0.0, max(1e-4, fwidth(edge) * 1.5), edge);
    if (a2 <= 0.0) discard;
    alpha = min(alpha, a2);
    // an oil film over the picture: thin in the middle, the whole color at the rim and down the midrib
    vec3 film = 0.5 + 0.5 * cos(6.2832 * (vFres * 1.3 + l * 0.22 + vTheme * 0.137 + vec3(0.0, 0.33, 0.67)));
    float rim = smoothstep(0.2, 0.02, -edge);
    float rib = smoothstep(0.035, 0.0, abs(sh)) * smoothstep(0.75, 0.55, abs(l - 0.05));
    c = mix(c, film * (0.75 + 0.6 * vFres), vFk * clamp(0.16 + 0.3 * vFres + 0.85 * rim + 0.7 * rib, 0.0, 1.0));
  }
  float dim = 1.0;
  if (uFocused >= 0.0 && abs(vIdx - uFocused) >= 0.5) dim *= uDim;
  if (uTheme >= 0.0 && abs(vTheme - uTheme) >= 0.5) dim *= uThemeDim;
  if (uNeighDim < 1.0) {
    bool keep = abs(vIdx - uHovered) < 0.5 || abs(vIdx - uFocused) < 0.5;
    for (int k = 0; k < 8; k++) if (abs(vIdx - uNeigh[k]) < 0.5) keep = true;
    if (!keep) dim *= uNeighDim;
  }
  if (uSearchDim < 1.0) {
    bool hit = abs(vIdx - uFocused) < 0.5 || abs(vIdx - uHovered) < 0.5;
    for (int k = 0; k < 28; k++) if (abs(vIdx - uMatch[k]) < 0.5) hit = true;
    if (!hit) dim *= uSearchDim;
  }
  outColor = vec4(c * dim, alpha);
}`;

export const FLORA_LOOKS = ["glass", "bloom", "pressed"] as const;
export type FloraLook = (typeof FLORA_LOOKS)[number];

export type OrbViewMode = "inside" | "globe";

// pure so it's unit-testable: the coast sphere shows only once the bake has
// loaded (404 or in-flight leaves it hidden), only while orbiting the globe,
// and only while the terrain toggle is on.
export function coastVisible(mode: OrbViewMode, loaded: boolean, terrain: boolean): boolean {
  return mode === "globe" && loaded && terrain;
}

export type OrbHandle = {
  setLayout(name: LayoutName): void;
  setThemeFilter(th: number | null): void;
  setView(mode: OrbViewMode): void;
  setTerrain(on: boolean): void;
  setLava(on: boolean): void;
  // tiles wear their theme's color in one of the flora looks; null gives the covers back
  setFlora(look: FloraLook | null): void;
  // the tiles leave the sphere and grow as a plant: a blossom to a theme, a petal to a note; seen from outside only
  setFlower(on: boolean): void;
  aimAt(dir: [number, number, number]): void;
  centerOf(i: number): [number, number, number];
  focus(i: number): void;
  blur(): void;
  setDock(px: number): void;
  // the dial's position, in turns from the ring: a quarter the orbits, a half the thread, three quarters the dust
  setTurn(c: number): void;
  // tile indices, best first: they gather in front of the camera. null sends them home.
  // inset: css px the page's panels cover on the left; the sheet centers in what is left
  // shape: the sheet's grid; left out, it is the search's three rows of four
  setSearch(hits: number[] | null, inset?: number, shape?: Partial<SheetShape>): void;
  // a pending item, by its place in the ring's list: the camera turns to its grain, which holds lit
  // while it is read. null lets it go.
  readPending(k: number | null): void;
  // the read grain flies to a bearing on the sphere and hovers over it, waiting; onRingSettled follows
  keepPending(seat: [number, number, number]): void;
  dropPending(): void;
  // a kept item the hub has handed on: its picture lies down as one more tile
  seatPending(k: number): void;
  // a kept item the hub could not take: its picture goes, its grain is back in the ring
  returnPending(k: number): void;
  // items that have already left the queue: their grains are not drawn
  hidePending(ks: number[]): void;
  dispose(): void;
};

export function mountOrb(
  canvas: HTMLCanvasElement,
  data: OrbData,
  cb: {
    onHover(i: number | null): void;
    onOpen(i: number, rect: DOMRect): void;
    onBlur(): void;
    onRingHover?(item: RingItem | null): void; onSheet?(tiles: SheetTile[]): void;
    onRingReady?(items: RingItem[]): void;
    // a grain was clicked, or the scene let the read one go (null)
    onRingOpen?(k: number | null): void;
    onRingSettled?(k: number, kept: boolean): void;
  },
): OrbHandle {
  const cap = COLS * COLS; // atlas has exactly this many slots; beyond it uvRect wraps
  const n = Math.min(data.points.length, cap);
  if (n < data.points.length) {
    console.warn(`orb: dropping ${data.points.length - n} points beyond atlas capacity (${cap})`);
  }
  const points = data.points.slice(0, n);
  const renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  const camera = new PerspectiveCamera(60, canvas.clientWidth / Math.max(1, canvas.clientHeight), 0.01, 16);
  const scene = new Scene();
  // the scene stays a unit sphere: a radius R is drawn by shrinking tiles and camera distances instead
  const baseR = Math.max(1, Math.sqrt(n / UNIT_COUNT));
  const radius = { v: baseR * BIRTH_R };
  // where the dial sits. It runs on past a whole turn, so the way it came around is never lost.
  const turn = { v: 0, target: 0 };
  // tiles give back a little of the shrink, so an exploded sphere is not a field of specks
  const sizeK = () => Math.pow(radius.v, -0.75);
  const half = () => TILE_HALF * sizeK();
  // the camera backs off slower than the sphere grows, so it swells in frame, and never ends up inside it
  // how far the pending ring has left its plane to circle the sphere: 0 as ring and dust
  const atomOpen = () => ringOpen(ringPhase(turn.v));
  // the camera distance that holds the outermost orbit in the frame's height, at the resting wheel zoom
  const atomFit = (ORBIT_OUT * ATOM_MARGIN) / Math.sin((camera.fov * Math.PI) / 360);
  const globeR = (z: number) => {
    const r = Math.max(restGlobeR(z) * Math.pow(Math.max(1, radius.v), 0.6), radius.v + 0.3) / radius.v;
    // exploded the sphere alone would overfill the frame and the orbits around it would be cut off
    return r + (Math.max(r, (atomFit * restGlobeR(z)) / restGlobeR(0.5)) - r) * atomOpen() * ringIn.v;
  };
  // stand-off from the selected tile at unit radius; focusTile sets it per tile
  const reach = { d: 0.24 };
  const apexR = () => 1 + reach.d * sizeK();
  const dollyK = () => 1 - reach.d * sizeK();

  const centers = new Float32Array(n * 3);
  const scales = new Float32Array(n).fill(1);
  // where a layout bunches tiles, each shrinks to its nearest neighbor's distance so none overlap
  // only: the tiles on show (the rest go to nothing); cap: how far a tile may grow into empty room
  const densityScales = (pos: Float32Array, asp: Float32Array, out: Float32Array, only?: Uint8Array, cap = 1) => {
    for (let i = 0; i < n; i++) {
      if (only && !only[i]) { out[i] = 0; continue; }
      let best = -1;
      const ax = pos[i * 3], ay = pos[i * 3 + 1], az = pos[i * 3 + 2];
      for (let j = 0; j < n; j++) {
        if (j === i || (only && !only[j])) continue;
        const d = ax * pos[j * 3] + ay * pos[j * 3 + 1] + az * pos[j * 3 + 2];
        if (d > best) best = d;
      }
      const dist = Math.acos(Math.min(1, best)); // radians to the nearest tile center
      const sx = Math.sqrt(asp[i]);
      const long = TILE_HALF * Math.max(sx, 1 / sx) * 2 * 1.1;
      out[i] = Math.min(cap, Math.max(0.4, dist / long));
    }
  };
  // time lens: latitude by date rank (equal-area bands, newest at the north pole,
  // undated at the south), longitude from the neighbors layout so a theme stays
  // in its band of the sky while its members spread along it by age
  let timeLayout: number[][] | null = null;
  // ring per boundary: every month of the newest year, every year before it. Rank
  // latitude means a busy month is a fat band and a quiet year a thin one.
  const timeBounds: { lat: number; label: string }[] = [];
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const timeArray = (): number[][] => {
    if (timeLayout) return timeLayout;
    const radial = data.sphere.radial;
    const order = points.map((_, i) => i).sort((a, b) => {
      const da = points[a].d ?? "", db = points[b].d ?? "";
      return da < db ? -1 : da > db ? 1 : a - b; // oldest first; undated ("") sort first = south pole
    });
    const out: number[][] = new Array(n);
    const latOf = (rank: number) => Math.asin((2 * rank) / n - 1); // -pi/2 oldest .. +pi/2 newest
    const newestYear = (points[order[n - 1]].d ?? "").slice(0, 4);
    let prevKey = "";
    order.forEach((i, rank) => {
      const lat = latOf(rank + 0.5);
      const lon = Math.atan2(radial[i][0], radial[i][2]);
      out[i] = [Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)];
      const d = points[i].d ?? "";
      if (!d) return;
      const key = d.slice(0, 4) === newestYear ? d.slice(0, 7) : d.slice(0, 4);
      if (key !== prevKey) {
        const label = key.length === 7 ? `${MONTHS[Number(key.slice(5, 7)) - 1]} ${key.slice(0, 4)}` : key;
        timeBounds.push({ lat: latOf(rank), label });
        prevKey = key;
      }
    });
    timeLayout = out;
    return out;
  };
  // the rings and their labels live in one group, shown only on the time lens
  const rings = new Group();
  rings.visible = false;
  scene.add(rings);
  const ringMat = new LineBasicMaterial({ color: 0xb7b5aa, transparent: true, opacity: 0, depthWrite: false });
  const ringLabels: { sprite: Sprite; lat: number }[] = [];
  let ringsBuilt = false;
  const ringLabelLevel = { v: 0 };
  const buildRings = () => {
    if (ringsBuilt) return;
    ringsBuilt = true;
    timeArray();
    for (const b of timeBounds) {
      const pts = new Float32Array(129 * 3);
      for (let k = 0; k <= 128; k++) {
        const a = (k / 128) * Math.PI * 2;
        pts.set([Math.cos(b.lat) * Math.sin(a), Math.sin(b.lat), Math.cos(b.lat) * Math.cos(a)], k * 3);
      }
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(pts, 3));
      rings.add(new LineLoop(g, ringMat));
      const c = document.createElement("canvas");
      c.width = 256; c.height = 64;
      const ctx = c.getContext("2d")!;
      ctx.font = `500 30px ${DISPLAY}`;
      ctx.fillStyle = "#f0eee7";
      ctx.textBaseline = "middle";
      ctx.fillText(b.label, 8, 32);
      const tex = new CanvasTexture(c);
      tex.colorSpace = SRGBColorSpace;
      const sprite = new Sprite(new SpriteMaterial({ map: tex, transparent: true, opacity: 0, depthWrite: false, depthTest: false }));
      sprite.scale.set(0.22, 0.055, 1);
      sprite.center.set(0, 0.5); // anchored at the ring, text runs to the right
      rings.add(sprite);
      ringLabels.push({ sprite, lat: b.lat });
    }
  };
  let lens: LayoutName = data.sphere.chosen;
  const _rc = new Vector3();
  const updateRings = () => {
    if (!rings.visible) return;
    const f = facing();
    const r = 1 + f * 0.035; // behind the shell, like the arcs
    rings.scale.setScalar(r);
    // labels sit at the longitude that faces the camera, a little past the ring's front edge
    if (mode === "globe") _rc.copy(camera.position); else camera.getWorldDirection(_rc);
    const lon = Math.atan2(_rc.x, _rc.z) + (mode === "globe" ? 0.22 : -0.22);
    for (const { sprite, lat } of ringLabels) {
      sprite.position.set(Math.cos(lat) * Math.sin(lon), Math.sin(lat) + 0.012, Math.cos(lat) * Math.cos(lon));
      sprite.material.opacity = ringLabelLevel.v * (1 - selFade.v);
    }
  };
  const showRings = (on: boolean) => {
    gsap.killTweensOf([ringMat, ringLabelLevel]);
    if (on) {
      buildRings();
      rings.visible = true;
      gsap.to(ringMat, { opacity: 0.28, duration: 0.9, delay: 0.3 });
      gsap.to(ringLabelLevel, { v: 0.85, duration: 0.9, delay: 0.3 });
    } else {
      gsap.to(ringMat, { opacity: 0, duration: 0.4 });
      gsap.to(ringLabelLevel, { v: 0, duration: 0.4, onComplete: () => { rings.visible = false; } });
    }
  };
  const layoutArray = (name: LayoutName): number[][] | null => {
    if (name === "time") return timeArray();
    const arr = data.sphere[name] ?? data.sphere[data.sphere.chosen];
    if (!arr || arr.length < n) {
      console.warn(`orb: layout "${name}" missing or short (${arr?.length ?? 0} < ${n}); keeping current centers`);
      return null;
    }
    return arr;
  };
  {
    const arr = layoutArray(data.sphere.chosen)!;
    for (let i = 0; i < n; i++) centers.set(arr[i], i * 3);
  }
  const morph = { t: 1 };
  const morphFrom = new Float32Array(n * 3), morphTo = new Float32Array(n * 3);
  morphTo.set(centers); // the terrain reads where tiles are headed, before any lens change too
  const scaleFrom = new Float32Array(n), scaleTo = new Float32Array(n);
  const morphCtrl = new Float32Array(n * 3), wave = new Float32Array(n);
  const _ma = new Vector3(), _mb = new Vector3(), _mc = new Vector3(), _mv = new Vector3();
  const _b0 = new Vector3(), _b1 = new Vector3(), _bm = new Vector3();
  const slerpDir = (a: Vector3, b: Vector3, t: number, out: Vector3) => {
    const om = Math.acos(Math.max(-1, Math.min(1, a.dot(b))));
    const so = Math.sin(om);
    if (so < 1e-4) return out.copy(t < 0.5 ? a : b); // same point, or exact opposites with no single path
    return out.copy(a).multiplyScalar(Math.sin((1 - t) * om) / so).addScaledVector(b, Math.sin(t * om) / so).normalize();
  };
  // a quadratic Bezier drawn on the sphere: the same blend of blends, with arcs in place of chords
  const bezDir = (a: Vector3, c: Vector3, b: Vector3, t: number, out: Vector3) => {
    slerpDir(a, c, t, _b0);
    slerpDir(c, b, t, _b1);
    return slerpDir(_b0, _b1, t, out);
  };
  // its control point: the trip's midpoint leaned to the left of travel, so paths
  // bow, a crowd of them swirls one way, and the way back is not the way out
  const bowDir = (a: Vector3, b: Vector3, out: Vector3) => {
    const om = Math.acos(Math.max(-1, Math.min(1, a.dot(b))));
    _bm.copy(a).add(b);
    if (_bm.lengthSq() < 1e-6) _bm.copy(sheet.up); // exact opposites: any way round
    return out.crossVectors(a, b).normalize().multiplyScalar(BOW * om).add(_bm.normalize()).normalize();
  };
  let morphing = false;

  const plane = new PlaneGeometry(TILE_HALF * 2, TILE_HALF * 2);
  const geo = new InstancedBufferGeometry();
  geo.index = plane.index;
  geo.setAttribute("position", plane.getAttribute("position"));
  geo.setAttribute("uv", plane.getAttribute("uv"));
  const iPos = new InstancedBufferAttribute(centers, 3);
  geo.setAttribute("iPos", iPos);
  const atlas = buildAtlas(points, data.themes.length, () => {});
  // tiles are seen at a slant from inside; without anisotropy every oblique tile smears
  atlas.texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  const uvs = new Float32Array(n * 4);
  const aspects = new Float32Array(n);
  atlas.slots.forEach((sl, i) => {
    const r = slotUv(sl);
    uvs.set([r.u, r.v, r.su, r.sv], i * 4);
    aspects[i] = sl.w / sl.h;
  });
  geo.setAttribute("iUv", new InstancedBufferAttribute(uvs, 4));
  geo.setAttribute("iAspect", new InstancedBufferAttribute(aspects, 1));
  densityScales(centers, aspects, scales);
  const iScale = new InstancedBufferAttribute(scales, 1);
  const flat = new Float32Array(n);
  const iFlat = new InstancedBufferAttribute(flat, 1);
  const sheet = { amt: flat, right: new Vector3(1, 0, 0), up: new Vector3(0, 1, 0) };
  geo.setAttribute("iScale", iScale);
  // home is where the lens puts each tile; centers and scales are what is drawn.
  // They differ only for tiles a search has in flight or gathered.
  const home = centers.slice(), homeScales = scales.slice();
  // a theme shown alone: its tiles are the only ones drawn, spread over the sphere
  let alone: number | null = null;
  const onShow = new Uint8Array(n).fill(1);
  const ALONE_CAP = 3;
  // an even spread of as many seats as members; each member takes the free seat nearest where it stands
  const spreadOver = (members: number[], pos: Float32Array) => {
    const m = members.length, seats = new Float32Array(m * 3), taken = new Uint8Array(m);
    for (let k = 0; k < m; k++) {
      const z = 1 - (2 * k + 1) / m, r = Math.sqrt(1 - z * z), a = k * 2.399963229728653;
      seats.set([r * Math.cos(a), r * Math.sin(a), z], k * 3);
    }
    for (const i of members) {
      let best = -2, at = 0;
      for (let k = 0; k < m; k++) {
        if (taken[k]) continue;
        const d = pos[i * 3] * seats[k * 3] + pos[i * 3 + 1] * seats[k * 3 + 1] + pos[i * 3 + 2] * seats[k * 3 + 2];
        if (d > best) { best = d; at = k; }
      }
      taken[at] = 1;
      pos.set(seats.subarray(at * 3, at * 3 + 3), i * 3);
    }
  };
  // tiles slide along the sphere from one layout to the next instead of jumping
  const writeLayout = (name: LayoutName) => {
    const arr = layoutArray(name);
    if (!arr) return;
    lens = name;
    showRings(name === "time");
    morphFrom.set(home);
    scaleFrom.set(homeScales);
    for (let i = 0; i < n; i++) morphTo.set(arr[i], i * 3);
    if (alone === null) {
      onShow.fill(1);
      densityScales(morphTo, aspects, scaleTo);
    } else {
      const members: number[] = [];
      for (let i = 0; i < n; i++) { onShow[i] = points[i].th === alone ? 1 : 0; if (onShow[i]) members.push(i); }
      // time keeps its places, a date is a place there; elsewhere the theme takes the whole sphere
      if (name !== "time") spreadOver(members, morphTo);
      densityScales(morphTo, aspects, scaleTo, onShow, ALONE_CAP);
    }
    // what the camera looks at moves first, and the far side follows
    camera.getWorldDirection(_mv).multiplyScalar(facing());
    for (let i = 0; i < n; i++) {
      _ma.fromArray(morphFrom, i * 3);
      bowDir(_ma, _mb.fromArray(morphTo, i * 3), _mc).toArray(morphCtrl, i * 3);
      wave[i] = Math.acos(Math.max(-1, Math.min(1, _ma.dot(_mv)))) / Math.PI;
    }
    if (reducedMotion()) {
      home.set(morphTo); homeScales.set(scaleTo);
      compose(0);
      return;
    }
    gsap.killTweensOf(morph);
    morph.t = 0; morphing = true;
    gsap.to(morph, { t: 1, duration: MORPH_DUR, ease: "none", onComplete: () => { stepMorph(); compose(0); morphing = false; } });
  };
  const stepMorph = () => {
    const t = morph.t * (1 + MORPH_WAVE);
    for (let i = 0; i < n; i++) {
      const e = FLIGHT_EASE(Math.max(0, Math.min(1, t - MORPH_WAVE * wave[i])));
      _ma.fromArray(morphFrom, i * 3); _mb.fromArray(morphTo, i * 3); _mc.fromArray(morphCtrl, i * 3);
      bezDir(_ma, _mc, _mb, e, _mv).toArray(home, i * 3);
      homeScales[i] = scaleFrom[i] + (scaleTo[i] - scaleFrom[i]) * e;
    }
  };

  // search gather: matched tiles leave their place on the sphere for a grid in
  // front of the camera, best match first in reading order, and fly home on release
  type Flight = {
    from: Vector3; to: Vector3 | null; cur: Vector3; // unit directions; to = null means home
    r0: number; r1: number; r: number; // distance from the center: at launch, at rest, now
    m0: number; m1: number; m: number; // how gathered: 0 at home, 1 in the grid
    size: number; hop: number; t: number; delay: number;
  };
  const flights = new Map<number, Flight>();
  let searchHits: number[] = [];
  let matchSet = new Set<number>();
  let gatherCall: ReturnType<typeof gsap.delayedCall> | undefined;
  const _fh = new Vector3(), _fb = new Vector3(), _gc = new Vector3(), _gp = new Vector3();
  // 1 with no search, 0 once the matches are gathered
  const searchOff = () => ((material.uniforms.uSearchDim.value as number) - SEARCH_DIM) / (1 - SEARCH_DIM);
  const homeDir = (i: number, out: Vector3) => out.set(home[i * 3], home[i * 3 + 1], home[i * 3 + 2]);
  const launch = (i: number, to: Vector3 | null, r1: number, m1: number, size: number, delay: number) => {
    const old = flights.get(i);
    const from = old ? old.cur.clone() : homeDir(i, new Vector3());
    const m0 = old ? old.m : 0, r0 = old ? old.r : 1;
    const om = Math.acos(Math.max(-1, Math.min(1, from.dot(to ?? homeDir(i, _fh)))));
    // a long trip arcs off the shell toward the camera so it passes over the tiles between, not through them
    const hop = GATHER_HOP * Math.min(1, om / 0.8);
    // a trip home keeps the size it left the grid with, and m carries it back to the tile's own
    const keep = old && !to;
    flights.set(i, { from, to, cur: from.clone(), r0, r1, r: r0, m0, m1, m: m0, size: keep ? old.size : size, hop, t: 0, delay });
  };
  const stepFlights = (dt: number) => {
    const f = facing();
    for (const [i, fl] of flights) {
      fl.t += dt;
      const raw = reducedMotion() ? 1 : Math.max(0, Math.min(1, (fl.t - fl.delay) / GATHER_DUR));
      const e = FLIGHT_EASE(raw), k = 1 - e;
      const to = fl.to ?? homeDir(i, _fh);
      bezDir(fl.from, bowDir(fl.from, to, _fb), to, e, fl.cur);
      fl.m = fl.m0 + (fl.m1 - fl.m0) * e;
      // the distance from the center is a Bezier too; its middle control pulls the path a hop toward the camera
      fl.r = k * k * fl.r0 + 2 * k * e * ((fl.r0 + fl.r1) / 2 - 2 * f * fl.hop) + e * e * fl.r1;
      centers[i * 3] = fl.cur.x * fl.r; centers[i * 3 + 1] = fl.cur.y * fl.r; centers[i * 3 + 2] = fl.cur.z * fl.r;
      scales[i] = homeScales[i] + (fl.size - homeScales[i]) * fl.m;
      flat[i] = fl.m;
      if (raw >= 1 && fl.to === null) flights.delete(i);
    }
  };
  // the drawn buffers: every tile at home, then the flights on top
  const compose = (dt: number) => {
    centers.set(home);
    scales.set(homeScales);
    flat.fill(0);
    stepFlights(dt);
    iPos.needsUpdate = true; iScale.needsUpdate = true; iFlat.needsUpdate = true;
  };
  const dimSearch = (on: boolean) => {
    const u = material.uniforms.uSearchDim;
    gsap.killTweensOf(u);
    gsap.to(u, { value: on ? SEARCH_DIM : 1, duration: reducedMotion() ? 0 : DUR.morph });
  };
  const release = () => {
    gatherCall?.kill();
    gatherCall = undefined;
    gatherDue = false;
    for (const i of [...flights.keys()]) launch(i, null, 1, 0, 1, 0);
  };
  // anchored once per call: a flat sheet square to the camera as it looks now; it does not follow a drag
  const gather = () => {
    showNeighbors(null); // a tile just read leaves its arcs up, and their dim would fall on the sheet
    const e = camera.matrixWorld.elements;
    sheet.right.set(e[0], e[1], e[2]);
    sheet.up.set(e[4], e[5], e[6]);
    camera.getWorldDirection(_gc);
    const camR = camera.position.length();
    const { cols: COLS_N, rows: ROWS_N, fill } = sheetShape;
    const p5 = camera.projectionMatrix.elements[5];
    // one slot and half the covered strip, both per unit of the sheet's distance
    const stepK = (2 * fill) / (p5 * ROWS_N);
    const insetK = searchInset / (p5 * Math.max(1, canvas.clientHeight));
    let dist: number;
    if (mode === "globe") {
      // from outside the sheet never passes the midpoint between shell and camera, however far in the zoom is
      dist = camR - (1 + Math.min(GATHER_LIFT_OUT, (camR - 1) * 0.45));
    } else {
      // a wide sheet stands nearer the camera, so its far corner stays inside the shell
      const c = camera.position.dot(_gc);
      const l2 = ((COLS_N / 2) * stepK + insetK) ** 2 + ((ROWS_N / 2) * stepK) ** 2;
      const depth = (l2 * c + Math.sqrt(Math.max(0, SHEET_REACH * SHEET_REACH * (1 + l2) - l2 * c * c))) / (1 + l2);
      dist = Math.min(1 - GATHER_LIFT_IN, depth) - c;
    }
    _gp.copy(camera.position).addScaledVector(_gc, dist);
    _gp.addScaledVector(sheet.right, insetK * dist);
    // sized on screen, not on the sphere: the same grid whatever the zoom, the view or the slider
    const step = stepK * dist;
    let widest = 1, tallest = 1;
    for (const i of searchHits) { const sx = Math.sqrt(aspects[i]); widest = Math.max(widest, sx); tallest = Math.max(tallest, 1 / sx); }
    // one size for every cover: the widest fits its slot across, the tallest fits it down
    const size = (GATHER_TILE * step) / (Math.max(widest, tallest) * 2 * TILE_HALF * sizeK());
    const count = searchHits.length, rows = Math.ceil(count / COLS_N);
    // a full page lands in the time twelve matches take
    const stagger = Math.min(GATHER_STAGGER, (GATHER_STAGGER * 12) / Math.max(1, count));
    for (const i of [...flights.keys()]) if (!matchSet.has(i)) launch(i, null, 1, 0, 1, 0);
    searchHits.forEach((i, rank) => {
      const row = Math.floor(rank / COLS_N);
      const cols = Math.min(COLS_N, count - row * COLS_N); // a short last row centers itself
      const to = new Vector3().copy(_gp)
        .addScaledVector(sheet.right, ((rank % COLS_N) - (cols - 1) / 2) * step)
        .addScaledVector(sheet.up, ((rows - 1) / 2 - row) * step);
      const r1 = to.length(); // each slot's own distance from the center keeps the sheet flat
      launch(i, to.normalize(), r1, 1, size, rank * stagger);
    });
    dimSearch(true);
  };
  // the sheet is measured from the camera, so the loop lays it out right after
  // placing the camera with nothing selected; a timer here would read a stale standpoint
  let gatherDue = false, searchInset = 0;
  const SHEET: SheetShape = { cols: GATHER_COLS, rows: GATHER_ROWS, fill: GATHER_FILL };
  let sheetShape = SHEET;
  // the page draws the sheet's titles, so it is told where each landed cover is, and only when one moved
  let sheetKey = "";
  const _sp = new Vector3();
  const reportSheet = () => {
    if (!cb.onSheet) return;
    const out: SheetTile[] = [];
    const vw = canvas.clientWidth, vh = canvas.clientHeight, h0 = TILE_HALF * sizeK();
    if (focused < 0) for (const i of searchHits) {
      const fl = flights.get(i);
      if (!fl || !fl.to || fl.m < 0.99) continue;
      if (_sp.fromArray(centers, i * 3).applyMatrix4(camera.matrixWorldInverse).z > -1e-3) continue; // behind the camera
      const sx = Math.sqrt(aspects[i]), h = h0 * fl.size;
      _sp.fromArray(centers, i * 3).project(camera);
      const cx = ((_sp.x + 1) / 2) * vw, cy = ((1 - _sp.y) / 2) * vh;
      _sp.fromArray(centers, i * 3).addScaledVector(sheet.right, h * sx).project(camera);
      const hw = Math.abs(((_sp.x + 1) / 2) * vw - cx);
      _sp.fromArray(centers, i * 3).addScaledVector(sheet.up, h / sx).project(camera);
      const hh = Math.abs(((1 - _sp.y) / 2) * vh - cy);
      out.push({ i, cx, top: cy - hh, bottom: cy + hh, w: 2 * hw });
    }
    const key = out.map((o) => `${o.i}:${Math.round(o.cx * 2)}:${Math.round(o.bottom * 2)}:${Math.round(o.w)}`).join(" ");
    if (key !== sheetKey) { sheetKey = key; cb.onSheet(out); }
  };
  const gatherSoon = (delay: number) => {
    gatherCall?.kill();
    gatherCall = undefined;
    if (delay <= 0 || reducedMotion()) gatherDue = true;
    else gatherCall = gsap.delayedCall(delay, () => { gatherDue = true; });
  };
  geo.setAttribute("iIdx", new InstancedBufferAttribute(Float32Array.from({ length: n }, (_, i) => i), 1));
  // the order notes were added in; without dates it is the map's own order
  const arrival = new Float32Array(n);
  points.map((p, i) => [p.a ?? "", i] as const)
    .sort((x, y) => x[0].localeCompare(y[0]) || x[1] - y[1])
    .forEach(([, i], k) => { arrival[i] = k / n; });
  geo.setAttribute("iBorn", new InstancedBufferAttribute(arrival, 1));
  const themes = new Float32Array(n);
  points.forEach((p, i) => { themes[i] = p.th; });
  geo.setAttribute("iTheme", new InstancedBufferAttribute(themes, 1));
  geo.setAttribute("iFlat", iFlat);
  // sized for the sphere at rest: the dial's swelling scales the flower's tiles as it does the sphere's
  const seats = plant(themes, arrival, aspects, TILE_HALF * 2 * Math.pow(baseR, -0.75));
  geo.setAttribute("iFlowerPos", new InstancedBufferAttribute(seats.pos, 3));
  geo.setAttribute("iFlowerN", new InstancedBufferAttribute(seats.nrm, 3));
  geo.setAttribute("iFlowerUp", new InstancedBufferAttribute(seats.up, 3));
  geo.setAttribute("iFlowerS", new InstancedBufferAttribute(seats.size, 2));
  geo.instanceCount = n;

  const material = new RawShaderMaterial({
    glslVersion: GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    side: DoubleSide,
    // the flora shapes are cut by alpha: coverage keeps their edges as smooth as the quads' own
    alphaToCoverage: true,
    uniforms: {
      uAtlas: { value: atlas.texture },
      uFlora: { value: 0 }, uFloraLook: { value: 0 }, uThemes: { value: data.themes.length },
      uFlower: { value: 0 },
      uHovered: { value: -1 }, uHoverScale: { value: 1.06 }, uSize: { value: 1 },
      uFocused: { value: -1 }, uDim: { value: 1 },
      uTheme: { value: -1 }, uThemeDim: { value: DIM_FILTER },
      uFacing: { value: 1 },
      uCull: { value: 0 },
      uLavaPull: { value: 0 },
      uLavaStep: { value: 0 },
      uLavaHide: { value: 0 },
      uNeigh: { value: new Float32Array(8).fill(-1) }, uNeighDim: { value: 1 }, uNeighScale: { value: 1 },
      uBirth: { value: 0 },
      uMatch: { value: new Float32Array(MATCH_MAX).fill(-1) }, uSearchDim: { value: 1 },
      uFlatR: { value: sheet.right }, uFlatU: { value: sheet.up },
    },
  });
  const mesh = new Mesh(geo, material);
  // the plant's own parts: stems of oil-film chrome that are drawn only as far as they have grown,
  // and a spray of filaments in every blossom
  const plantGrow = { value: 0 };
  const stemMat = new ShaderMaterial({
    uniforms: { uGrow: plantGrow },
    vertexShader: /* glsl */ `
varying float vAlong; varying float vEdge; varying float vY;
void main() {
  vAlong = uv.x; vY = position.y;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  vEdge = 1.0 - abs(dot(normalize(normalMatrix * normal), normalize(mv.xyz)));
  gl_Position = projectionMatrix * mv;
}`,
    fragmentShader: /* glsl */ `
uniform float uGrow;
varying float vAlong; varying float vEdge; varying float vY;
void main() {
  if (vAlong > uGrow) discard;
  vec3 film = 0.5 + 0.5 * cos(6.2832 * (vEdge * 0.9 + vY * 0.4 + vec3(0.0, 0.33, 0.67)));
  gl_FragColor = vec4(film * (0.12 + 1.1 * vEdge * vEdge), 1.0);
}`,
  });
  const plantGroup = new Group();
  plantGroup.visible = false;
  for (const pts of seats.stems) {
    const path: Vector3[] = [];
    for (let k = 0; k < pts.length; k += 3) path.push(new Vector3(pts[k], pts[k + 1], pts[k + 2]));
    const tube = new Mesh(new TubeGeometry(new CatmullRomCurve3(path, false, "catmullrom", 0.12), 72, 0.011, 8), stemMat);
    tube.frustumCulled = false;
    plantGroup.add(tube);
  }
  const filGeo = new BufferGeometry();
  filGeo.setAttribute("position", new BufferAttribute(seats.stamens, 3));
  const filMat = new LineBasicMaterial({ color: 0xcfe9d2, transparent: true, opacity: 0, depthWrite: false });
  plantGroup.add(new LineSegments(filGeo, filMat));
  // an anther on each filament's tip: every second point of the pairs
  const tips = new Float32Array(seats.stamens.length / 2);
  for (let k = 0; k < tips.length / 3; k++) tips.set(seats.stamens.subarray(k * 6 + 3, k * 6 + 6), k * 3);
  const tipGeo = new BufferGeometry();
  tipGeo.setAttribute("position", new BufferAttribute(tips, 3));
  const tipMat = new PointsMaterial({ color: 0xfff1b8, size: 0.022, sizeAttenuation: true, transparent: true, opacity: 0, depthWrite: false });
  plantGroup.add(new Points(tipGeo, tipMat));
  scene.add(plantGroup);
  // geo's bounding sphere is computed from the base plane's local vertices
  // only (three has no notion of the iPos instance attribute's extent), so
  // auto frustum-culling sees a near-zero-radius sphere at the origin instead
  // of the true unit-sphere spread of instances; disable it rather than hand-
  // roll a correct bound for a single always-small draw call.
  mesh.frustumCulled = false;
  scene.add(mesh);

  // superplanet coastline, under the tiles: hidden until globe mode AND the
  // bake has loaded (Task 12). Same shader as galaxy's planets, uSpin pinned.
  let disposed = false;
  let terrain = false; // spike: the coast sphere ships off; the /orb toggle turns it on
  // the field is drawn from the tiles of the lens in force, so the land always sits under them.
  // The graphics card draws it into four images: the one shown, the one being left, a spare for the
  // next, and one to hold a fade frozen mid-flight.
  const FIELD_W = 1024, FIELD_H = 512;
  const fieldTarget = () => {
    // half floats: bytes turn a gentle slope into terraces, and the coast line traces their edges
    const rt = new WebGLRenderTarget(FIELD_W, FIELD_H, { type: HalfFloatType, depthBuffer: false, minFilter: LinearFilter, magFilter: LinearFilter });
    rt.texture.wrapS = RepeatWrapping; // the seam meridian samples across the edge
    rt.texture.wrapT = ClampToEdgeWrapping;
    return rt;
  };
  let fieldNow = fieldTarget(), fieldPrev = fieldTarget(), fieldSpare = fieldTarget(), fieldHold = fieldTarget();
  const FIELD_VERT = /* glsl */ `
precision highp float;
in vec3 position;
out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
  // the same arithmetic as coast.ts coastField, one pixel at a time
  const fieldMat = new RawShaderMaterial({
    glslVersion: GLSL3,
    depthTest: false,
    depthWrite: false,
    vertexShader: FIELD_VERT,
    fragmentShader: /* glsl */ `
precision highp float;
precision highp sampler2D;
uniform sampler2D uTiles; // one tile per texel: direction xyz, cohesion w
uniform int uCount;
uniform float uCoast, uThemed, uShore, uSpan;
in vec2 vUv;
out vec4 outColor;
void main() {
  float lon = (vUv.x - 0.5) * 6.28318530718, lat = (vUv.y - 0.5) * 3.14159265359;
  float cl = cos(lat);
  vec3 p = vec3(cl * cos(lon), cl * sin(lon), sin(lat));
  float beta = 3.0 / uCoast, near = cos(min(3.14159265359, 4.0 * uCoast));
  float sum = 0.0, best = -1.0, alike = 0.0;
  for (int k = 0; k < ${4096}; k++) {
    if (k >= uCount) break;
    vec4 t = texelFetch(uTiles, ivec2(k, 0), 0);
    float d = dot(p, t.xyz);
    best = max(best, d);
    if (d > near) {
      float w = exp(-beta * acos(min(1.0, d)));
      sum += w;
      alike += w * t.w;
    }
  }
  float dist = sum > 0.0 ? -log(sum) / beta : acos(clamp(best, -1.0, 1.0));
  float v = 0.5 - (dist - uCoast) / (5.0 * uCoast);
  if (uThemed > 0.5) v = min(v, 0.5 + 0.5 * ((sum > 0.0 ? alike / sum : 0.0) - uShore) / uSpan);
  outColor = vec4(clamp(v, 0.0, 1.0), 0.0, 0.0, 1.0);
}`,
    uniforms: { uTiles: { value: null }, uCount: { value: 0 }, uCoast: { value: 1 }, uThemed: { value: 0 }, uShore: { value: 0 }, uSpan: { value: 1 } },
  });
  // freezes a fade in flight into one image, so a change made mid-fade starts from what is on screen
  const fieldMixMat = new RawShaderMaterial({
    glslVersion: GLSL3,
    depthTest: false,
    depthWrite: false,
    vertexShader: FIELD_VERT,
    fragmentShader: /* glsl */ `
precision highp float;
uniform sampler2D uA, uB;
uniform float uBack;
in vec2 vUv;
out vec4 outColor;
void main() { outColor = vec4(mix(texture(uA, vUv).r, texture(uB, vUv).r, uBack), 0.0, 0.0, 1.0); }`,
    uniforms: { uA: { value: null }, uB: { value: null }, uBack: { value: 0 } },
  });
  const fieldQuad = new Mesh(new PlaneGeometry(2, 2), fieldMat);
  fieldQuad.frustumCulled = false;
  const fieldCam = new Camera();
  const TILE_CAP = 4096; // the shader's loop bound, and under every card's texture width
  const tileData = new Float32Array(TILE_CAP * 4);
  const tileTex = new DataTexture(tileData, TILE_CAP, 1, RGBAFormat, FloatType);
  tileTex.minFilter = NearestFilter;
  tileTex.magFilter = NearestFilter;
  fieldMat.uniforms.uTiles.value = tileTex;
  const drawField = (mat: RawShaderMaterial, into: WebGLRenderTarget) => {
    fieldQuad.material = mat;
    const was = renderer.getRenderTarget();
    renderer.setRenderTarget(into);
    renderer.render(fieldQuad, fieldCam);
    renderer.setRenderTarget(was);
  };
  let coastLens: string | null = null; // the lens and theme the field was drawn for
  const coastBack = { t: 0 }; // how much of the field being left still shows
  const coastRamp = loadRamp();
  const coastGeo = new SphereGeometry(0.985, 64, 32);
  const coastMat = new RawShaderMaterial({
    glslVersion: GLSL3,
    vertexShader: PLANET_VERT,
    fragmentShader: PLANET_FRAG,
    uniforms: {
      uField: { value: fieldNow.texture },
      uFieldPrev: { value: fieldPrev.texture },
      uFieldBack: { value: 0 },
      uRamp: { value: null },
      uSpin: { value: 0 },
      uSeed: { value: 0 },
      uCoastAmp: { value: PLANET_COAST_AMP },
      // 0 = z-lat, the frame the tile directions are in; the y-up swizzle would move the land off the tiles
      uYUp: { value: 0 },
      uHueRot: { value: new Matrix3() },
      uLava: { value: 0 }, uLavaTime: { value: 0 }, uLavaCut: { value: 1 },
      uLavaA: { value: new Vector3() }, uLavaB: { value: new Vector3() },
      uLavaShapeA: { value: new Vector2(0.5, 2) }, uLavaShapeB: { value: new Vector2(0.5, 2) },
    },
  });
  coastRamp.bind(coastMat.uniforms.uRamp);
  const coast = new Mesh(coastGeo, coastMat);
  coast.visible = false;
  scene.add(coast);
  // fades from whatever is on screen to the field just drawn into the spare; a span of 0 lands at once
  const coastGo = (span: number) => {
    gsap.killTweensOf(coastBack);
    const u = coastMat.uniforms;
    const wasNow = fieldNow, wasPrev = fieldPrev;
    if (coastBack.t > 0) {
      // caught mid-fade: what is on screen is a mix, so freeze that mix and leave from it
      fieldMixMat.uniforms.uA.value = wasNow.texture;
      fieldMixMat.uniforms.uB.value = wasPrev.texture;
      fieldMixMat.uniforms.uBack.value = coastBack.t;
      drawField(fieldMixMat, fieldHold);
      fieldPrev = fieldHold; fieldNow = fieldSpare; fieldSpare = wasNow; fieldHold = wasPrev;
    } else {
      fieldPrev = wasNow; fieldNow = fieldSpare; fieldSpare = wasPrev;
    }
    u.uField.value = fieldNow.texture;
    u.uFieldPrev.value = fieldPrev.texture;
    const set = () => { u.uFieldBack.value = coastBack.t; };
    if (span <= 0) { coastBack.t = 0; set(); return; }
    coastBack.t = 1; set();
    gsap.to(coastBack, { t: 0, duration: span, ease: "none", onUpdate: set });
  };
  // lava: the shader swaps the baked field for moving noise. A state is a place in the noise plus a
  // sea level and a grain; the loop crossfades to a fresh state, back to back, for as long as it is on.
  let lava = false;
  let flora = false;
  let flower = false;
  const LAVA_HOLD = 12; // seconds per crossfade
  const LAVA_FLOW = 0.1; // noise units per second: a coast visibly crawls, nothing darts
  const LAVA_SURGE = 5; // flow multiplier at the start of a change of arrangement, falling back to 1
  const lavaMix = { t: 0 }, lavaCut = { t: 1 }, lavaRate = { v: 1 };
  const lavaU = coastMat.uniforms;
  const lavaState = (off: Vector3, shape: Vector2) => {
    off.set(Math.random() * 100, Math.random() * 100, Math.random() * 100);
    // two in five are island states: a high sea and a fine grain leave scattered small land
    if (Math.random() < 0.4) shape.set(0.56 + Math.random() * 0.05, 3 + Math.random() * 2);
    else shape.set(0.46 + Math.random() * 0.07, 1.5 + Math.random() * 1.2);
  };
  lavaState(lavaU.uLavaB.value, lavaU.uLavaShapeB.value);
  // the tiles read the same lava as the land: one set of uniform objects, two shaders
  for (const name of LAVA_SHARED) if (name !== "uLavaPull" && name !== "uLavaStep") material.uniforms[name] = lavaU[name];
  const lavaPull = { t: 0 };
  // the tiles ride the lava only where it shows: lava on, terrain on, seen from outside
  // lava showing is a thing to watch: nothing under the pointer answers
  const lavaShow = () => lava && terrain && mode === "globe";
  const pullTiles = () => {
    const to = lavaShow() ? 1 : 0;
    if (!to) gsap.to(material.uniforms.uLavaHide, { value: 0, duration: 0.3, overwrite: true });
    if (to) {
      if (focused >= 0) { doBlur(); cb.onBlur(); }
      if (ringSel !== null && !carried) { readGrain(null); cb.onRingOpen?.(null); }
      setRingHover(null);
      if (hovered !== null) {
        hovered = null;
        material.uniforms.uHovered.value = -1;
        showNeighbors(null);
        cb.onHover(null);
      }
    }
    const set = () => { material.uniforms.uLavaPull.value = lavaPull.t; };
    gsap.to(lavaPull, { t: to, duration: reducedMotion() ? 0 : to ? 1.8 : 0.9, ease: to ? "none" : "power2.in", overwrite: true, onUpdate: set, onComplete: set });
  };
  const lavaLoop = () => {
    gsap.killTweensOf(lavaCut);
    if (!lava || !terrain || reducedMotion()) return;
    lavaU.uLavaA.value.copy(lavaU.uLavaB.value);
    lavaU.uLavaShapeA.value.copy(lavaU.uLavaShapeB.value);
    lavaState(lavaU.uLavaB.value, lavaU.uLavaShapeB.value);
    lavaCut.t = lavaU.uLavaCut.value = 0;
    gsap.to(lavaCut, { t: 1, duration: LAVA_HOLD, ease: "none", onUpdate: () => { lavaU.uLavaCut.value = lavaCut.t; }, onComplete: lavaLoop });
  };
  // only while terrain is on: the bake is tens of milliseconds and nobody sees it otherwise
  const bakeCoast = (force = false) => {
    const key = `${lens}:${alone}`;
    if (!terrain || (coastLens === key && !force)) return;
    const first = coastLens === null;
    coastLens = key;
    // the land follows the tiles across, over the same span as their flight
    const span = first || reducedMotion() ? 0 : MORPH_DUR * (1 + MORPH_WAVE);
    // under lava a change of arrangement or theme makes the land churn while the tiles fly
    if (lava && span > 0) gsap.fromTo(lavaRate, { v: LAVA_SURGE }, { v: 1, duration: span, ease: "none", overwrite: true });
    // and the tiles do not fly to their new places in view: they shrink away, change places unseen, and grow back
    if (lavaShow() && span > 0) {
      const hide = material.uniforms.uLavaHide;
      gsap.killTweensOf(hide);
      gsap.timeline().to(hide, { value: 1, duration: 0.25, ease: "power2.in" }).to(hide, { value: 0, duration: 0.6, ease: "power2.out" }, Math.max(0.25, span - 0.4));
    }
    let m = 0;
    for (let i = 0; i < n && m < TILE_CAP; i++) {
      if (!onShow[i]) continue;
      tileData.set(morphTo.subarray(i * 3, i * 3 + 3), m * 4);
      m++;
    }
    const u = fieldMat.uniforms;
    u.uCount.value = m;
    u.uCoast.value = coastRadius(m);
    // under time a theme is scattered by date, so only the gaps make sea there
    u.uThemed.value = lens === "time" || alone !== null ? 0 : 1;
    if (u.uThemed.value) {
      const dirs = new Float32Array(m * 3), themes = new Int16Array(m);
      for (let i = 0, k = 0; i < n && k < m; i++) {
        if (!onShow[i]) continue;
        dirs.set(morphTo.subarray(i * 3, i * 3 + 3), k * 3);
        themes[k++] = points[i].th ?? -1;
      }
      const lv = coastLevels(dirs, themes);
      for (let k = 0; k < m; k++) tileData[k * 4 + 3] = lv.kin[k];
      u.uShore.value = lv.shore;
      u.uSpan.value = lv.span;
    }
    tileTex.needsUpdate = true;
    drawField(fieldMat, fieldSpare);
    coastGo(span);
  };

  // spike: neighbor arcs. One LineSegments, rebuilt on hover, faded with gsap.
  const K_MAX = 12, SEG = 48;
  const arcPos = new Float32Array(K_MAX * SEG * 2 * 3);
  const arcT = new Float32Array(K_MAX * SEG * 2); // 0 at the hovered tile, 1 at the neighbor
  const arcK = new Float32Array(K_MAX * SEG * 2); // which neighbor
  const arcL = new Float32Array(K_MAX * SEG * 2); // the arc's length in radians: pulses move in world units
  const arcGeo = new BufferGeometry();
  // BufferAttribute wraps the arrays; Float32BufferAttribute would copy them and swallow every later write
  const arcAttr = new BufferAttribute(arcPos, 3);
  const arcTAttr = new BufferAttribute(arcT, 1);
  const arcKAttr = new BufferAttribute(arcK, 1);
  const arcLAttr = new BufferAttribute(arcL, 1);
  arcGeo.setAttribute("position", arcAttr);
  arcGeo.setAttribute("aT", arcTAttr);
  arcGeo.setAttribute("aK", arcKAttr);
  arcGeo.setAttribute("aL", arcLAttr);
  arcGeo.setDrawRange(0, 0);
  const arcMat = new RawShaderMaterial({
    glslVersion: GLSL3,
    vertexShader: /* glsl */ `
precision highp float;
in vec3 position; in float aT; in float aK; in float aL;
uniform mat4 modelViewMatrix, projectionMatrix;
out float vT; out float vK; out float vL;
void main() { vT = aT; vK = aK; vL = aL; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
precision highp float;
uniform float uProgress; // how far along each arc has grown, 0..1
uniform float uOpacity;
uniform float uTime;
uniform float uSpeed;   // radians per second along the shell, the same on every arc
uniform float uSpacing; // radians between pulses, so long arcs carry more of them
in float vT; in float vK; in float vL;
out vec4 outColor;
void main() {
  if (vT > uProgress) discard;
  // a continuous stream: pulses leave the hovered tile and travel outward at one speed,
  // each a slow swell (65% of the period rising) and a quicker fall
  float s = vT * vL;
  float ph = fract((s - uTime * uSpeed) / uSpacing);
  float swell = smoothstep(0.0, 0.65, ph) * (1.0 - smoothstep(0.65, 1.0, ph));
  float glow = 0.22 + 0.7 * swell;
  vec3 brass = vec3(0.886, 0.690, 0.290);
  outColor = vec4(mix(brass, vec3(1.0, 0.95, 0.8), swell * 0.6) * glow, glow * uOpacity);
}`,
    uniforms: {
      uProgress: { value: 0 }, uOpacity: { value: 0 }, uTime: { value: 0 },
      uSpeed: { value: 0.35 }, uSpacing: { value: 0.45 },
    },
    transparent: true, depthWrite: false, depthTest: true, blending: AdditiveBlending,
  });
  const arcs = new LineSegments(arcGeo, arcMat);
  arcs.frustumCulled = false;
  scene.add(arcs);
  const knn = data.sphere.knn ?? null;
  const _a = new Vector3(), _b = new Vector3(), _m = new Vector3();
  function buildArcs(i: number): number {
    const nb = knn?.[i] ?? [];
    // behind the shell: outside it when seen from the origin, inside it when orbiting; tiles occlude the arcs
    const out = mode === "globe" ? -1 : 1;
    const r = 1 + out * 0.04;
    _a.set(centers[i * 3], centers[i * 3 + 1], centers[i * 3 + 2]);
    let w = 0, v = 0;
    for (let k = 0; k < Math.min(K_MAX, nb.length); k++) {
      const j = nb[k];
      _b.set(centers[j * 3], centers[j * 3 + 1], centers[j * 3 + 2]);
      const omega = Math.acos(Math.max(-1, Math.min(1, _a.dot(_b))));
      const so = Math.sin(omega) || 1e-6;
      for (let t = 0; t < SEG; t++) {
        for (const f of [t / SEG, (t + 1) / SEG]) {
          const wa = Math.sin((1 - f) * omega) / so, wb = Math.sin(f * omega) / so;
          _m.set(0, 0, 0).addScaledVector(_a, wa).addScaledVector(_b, wb).normalize();
          // lift the arc's middle a little so long arcs read as cords, not as paint on the shell
          const lift = 1 + out * 0.18 * Math.sin(f * Math.PI) * (omega / Math.PI);
          _m.multiplyScalar(r * lift);
          arcPos[w++] = _m.x; arcPos[w++] = _m.y; arcPos[w++] = _m.z;
          arcT[v] = f; arcK[v] = k; arcL[v] = omega; v++;
        }
      }
    }
    arcAttr.needsUpdate = true;
    arcTAttr.needsUpdate = true;
    arcKAttr.needsUpdate = true;
    arcLAttr.needsUpdate = true;
    arcGeo.setDrawRange(0, w / 3);
    return nb.length;
  }
  const neigh = material.uniforms.uNeigh.value as Float32Array;
  function showNeighbors(i: number | null) {
    const u = arcMat.uniforms;
    gsap.killTweensOf([u.uOpacity, u.uProgress, material.uniforms.uNeighDim, material.uniforms.uNeighScale]);
    if (i === null || !knn || knn[i].length === 0) {
      gsap.to(u.uOpacity, { value: 0, duration: DUR.morph });
      gsap.to(material.uniforms.uNeighDim, { value: 1, duration: DUR.morph });
      gsap.to(material.uniforms.uNeighScale, { value: 1, duration: DUR.morph, onComplete: () => neigh.fill(-1) });
      return;
    }
    const nb = knn[i];
    for (let k = 0; k < 8; k++) neigh[k] = k < nb.length ? nb[k] : -1;
    buildArcs(i);
    // arcs grow out from the tile, then the neighbors swell as the arcs arrive
    u.uProgress.value = 0;
    gsap.to(u.uOpacity, { value: 1, duration: DUR.base });
    gsap.to(u.uProgress, { value: 1, duration: DUR.reveal * 0.75, ease: "power2.out" });
    gsap.to(material.uniforms.uNeighDim, { value: 0.3, duration: DUR.morph });
    gsap.to(material.uniforms.uNeighScale, { value: 1.14, duration: DUR.morph, delay: DUR.reveal * 0.4 });
  }

  // near field: the NEAR tiles closest to the view center get a 512px texture of
  // their own, drawn as a quad a hair in front of the atlas tile. Everything
  // else stays on the 192px atlas. Textures are cached and the cache is capped.
  const NEAR = 28, NEAR_LONG = 512, NEAR_CACHE = 72;
  const nearCache = new Map<string, Texture | null>(); // null = loading
  const nearInUse = new Set<string>();
  const nearGeo = new PlaneGeometry(1, 1);
  const nearPool = Array.from({ length: NEAR }, () => {
    const mat = new MeshBasicMaterial({ color: 0xffffff });
    // the sharp quad rides the lava exactly as the atlas tile under it does, about the tile's own center
    const ride = { value: 0 }, center = { value: new Vector3() };
    mat.onBeforeCompile = (sh) => {
      for (const name of LAVA_SHARED) sh.uniforms[name] = material.uniforms[name];
      sh.uniforms.uRide = ride;
      sh.uniforms.uCenter = center;
      sh.vertexShader = sh.vertexShader
        .replace("#include <common>", `#include <common>\nuniform float uRide;\nuniform vec3 uCenter;\n${LAVA_RIDE}`)
        .replace("#include <project_vertex>", `vec4 lavaWorld = modelMatrix * vec4(transformed, 1.0);
if (uLavaPull > 0.0 && uRide > 0.0) {
  vec2 ride;
  vec3 from = normalize(uCenter);
  vec3 to = lavaCarry(from, uRide, 0.3, ride);
  lavaWorld.xyz = to * length(uCenter) * (1.0 + ride.x) + lavaTurn(lavaWorld.xyz - uCenter, from, to) * ride.y;
}
vec4 mvPosition = viewMatrix * lavaWorld;
gl_Position = projectionMatrix * mvPosition;`);
    };
    const m = new Mesh(nearGeo, mat);
    m.userData.ride = ride;
    m.userData.center = center;
    m.matrixAutoUpdate = false;
    m.visible = false;
    m.frustumCulled = false;
    scene.add(m);
    return m;
  });
  // trim: the share of the height cut from the top and again from the bottom
  const thumbTexture = (img: HTMLImageElement, long: number, trim = 0) => {
    const sy = img.naturalHeight * trim, sh = img.naturalHeight - 2 * sy;
    const k = long / Math.max(img.naturalWidth, sh);
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(img.naturalWidth * k));
    c.height = Math.max(1, Math.round(sh * k));
    c.getContext("2d")!.drawImage(img, 0, sy, img.naturalWidth, sh, 0, 0, c.width, c.height);
    const tex = new Texture(c);
    tex.colorSpace = SRGBColorSpace; // decoded then re-encoded: lands on the same bytes as the raw atlas tiles
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    tex.needsUpdate = true;
    return tex;
  };
  // Decoded off the frame, then handed over one per frame: a page of the sheet asks for two
  // dozen at once, and decoding them where they landed held that frame for 90 ms.
  const nearReady: [string, ImageBitmap][] = [];
  const loadNear = (i: number): Texture | null => {
    const path = points[i].thumb;
    if (!path) return null;
    if (nearCache.has(path)) return nearCache.get(path) ?? null;
    nearCache.set(path, null);
    fetch(`/vault-media/${path}`)
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(String(r.status)))))
      .then((blob) => createImageBitmap(blob, {
        ...(aspects[i] >= 1 ? { resizeWidth: NEAR_LONG } : { resizeHeight: NEAR_LONG }),
        resizeQuality: "high", imageOrientation: "flipY", premultiplyAlpha: "none",
      }))
      .then((bmp) => { if (disposed) bmp.close(); else nearReady.push([path, bmp]); })
      .catch(() => {}); // the atlas tile stays
    return null;
  };
  const takeNear = () => {
    const next = nearReady.shift();
    if (!next) return;
    const tex = new Texture(next[1]);
    tex.flipY = false; // uploads ignore the flag for bitmaps, so the bitmap is made flipped
    tex.colorSpace = SRGBColorSpace;
    tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
    tex.needsUpdate = true;
    renderer.initTexture(tex);
    nearCache.set(next[0], tex);
    if (nearCache.size > NEAR_CACHE) {
      for (const [k2, t2] of nearCache) {
        if (nearCache.size <= NEAR_CACHE) break;
        if (t2 && !nearInUse.has(k2)) { t2.dispose(); (t2.image as ImageBitmap).close(); nearCache.delete(k2); }
      }
    }
  };
  // the tile being read is drawn several times the size of its neighbors: one sharper texture, one slot
  let read: { path: string; tex: Texture | null } | null = null;
  const loadRead = (i: number): Texture | null => {
    const path = points[i].thumb;
    if (!path) return null;
    if (read?.path === path) return read.tex;
    if (read?.tex) {
      // a quad still holding the old texture would upload it again after the dispose
      for (const m of nearPool) {
        const mat = m.material as MeshBasicMaterial;
        if (mat.map === read.tex) { mat.map = null; m.visible = false; }
      }
      read.tex.dispose();
    }
    const slot: { path: string; tex: Texture | null } = { path, tex: null };
    read = slot;
    const img = new Image();
    img.onload = () => {
      if (disposed || read !== slot) return;
      slot.tex = thumbTexture(img, Math.min(READ_LONG, Math.max(img.naturalWidth, img.naturalHeight)));
    };
    img.src = `/vault-media/${path}`;
    return null;
  };
  const _nn = new Vector3(), _ne1 = new Vector3(), _ne2 = new Vector3(), _nc = new Vector3(), _nref = new Vector3();
  // mirrors the vertex shader: tile i's basis from _nc, turned toward the sheet by its flat amount
  const dirBasis = (d: Vector3, f: number) => {
    _nn.copy(d).negate().normalize().multiplyScalar(f);
    _nref.set(Math.abs(_nn.y) > 0.9 ? 1 : 0, Math.abs(_nn.y) > 0.9 ? 0 : 1, 0);
    _ne1.crossVectors(_nref, _nn).normalize();
    _ne2.crossVectors(_nn, _ne1);
  };
  const tileBasis = (i: number, f: number) => {
    dirBasis(_nc, f);
    if (flat[i] > 0) {
      _ne1.lerp(sheet.right, flat[i]).normalize();
      _ne2.lerp(sheet.up, flat[i]).normalize();
      _nn.crossVectors(_ne1, _ne2).normalize();
    }
  };
  const _m4 = new Matrix4();
  const nearScore = new Float32Array(n);
  const nearIdx = Array.from({ length: n }, (_, i) => i);
  let nearTick = 0;
  const updateNear = () => {
    takeNear();
    const f = facing();
    const u = material.uniforms;
    // rank every 4th frame; place every frame (cheap)
    if (nearTick++ % 4 === 0) {
      if (mode === "globe") _nc.copy(camera.position).normalize();
      else camera.getWorldDirection(_nc);
      for (let i = 0; i < n; i++) {
        // tiles on the sheet claim the sharp quads first: the shell behind them is dimmed
        nearScore[i] = points[i].thumb
          ? _nc.x * centers[i * 3] + _nc.y * centers[i * 3 + 1] + _nc.z * centers[i * 3 + 2] + (matchSet.has(i) ? 4 : 0)
          : -2;
      }
      nearIdx.sort((a, b) => nearScore[b] - nearScore[a]);
      nearInUse.clear();
      for (let k = 0; k < NEAR; k++) {
        const i = nearIdx[k];
        const near = nearScore[i] > -2 ? loadNear(i) : null;
        const tex = (near && i === focused ? loadRead(i) : null) ?? near;
        const mesh = nearPool[k];
        mesh.userData.i = i;
        // under flora only the tile being read keeps a sharp picture over it
        if (tex && !flower && (!flora || i === focused)) {
          nearInUse.add(points[i].thumb!);
          const mat = mesh.material as MeshBasicMaterial;
          if (mat.map !== tex) { mat.map = tex; mat.needsUpdate = true; }
          mesh.visible = true;
        } else mesh.visible = false;
      }
    }
    const birth = u.uBirth.value as number;
    for (let k = 0; k < NEAR; k++) {
      const mesh = nearPool[k];
      if (!mesh.visible) continue;
      const i = mesh.userData.i as number;
      _nc.set(centers[i * 3], centers[i * 3 + 1], centers[i * 3 + 2]);
      tileBasis(i, f);
      // mirror the vertex shader's scale chain exactly
      let sc = scales[i] * (i === hovered || i === focused ? (u.uHoverScale.value as number) : 1);
      if (neigh.includes(i)) sc *= u.uNeighScale.value as number;
      const bornT = (birth * 1.35 - arrival[i]) / 0.35;
      const born = bornT <= 0 ? 0 : bornT >= 1 ? 1 : bornT * bornT * (3 - 2 * bornT);
      sc *= born * (1 - (u.uLavaHide.value as number));
      const sx = Math.sqrt(aspects[i]);
      _ne1.multiplyScalar(half() * 2 * sx * sc);
      _ne2.multiplyScalar(((half() * 2) / sx) * sc);
      _m4.makeBasis(_ne1, _ne2, _nn);
      _nc.multiplyScalar(1 - f * 0.0015); // a hair toward the camera, in front of the atlas tile
      _m4.setPosition(_nc);
      mesh.matrix.copy(_m4);
      (mesh.userData.center as { value: Vector3 }).value.copy(_nc);
      (mesh.userData.ride as { value: number }).value = i === focused ? 0 : 1 - flat[i];
      // the tile being read draws last and untested, over a neighbor that overlaps it
      const top = i === focused;
      mesh.renderOrder = top ? 1 : 0;
      (mesh.material as MeshBasicMaterial).depthTest = !top;
      // mirror the fragment shader's dimming chain
      let dim = 1;
      const th = u.uTheme.value as number;
      if (th >= 0 && points[i].th !== th) dim *= u.uThemeDim.value as number;
      const nd = u.uNeighDim.value as number;
      if (nd < 1 && i !== hovered && i !== focused && !neigh.includes(i)) dim *= nd;
      const sd = u.uSearchDim.value as number;
      if (sd < 1 && i !== hovered && i !== focused && !matchSet.has(i)) dim *= sd;
      (mesh.material as MeshBasicMaterial).color.setScalar(dim);
    }
  };

  const controls = createControls();
  const focusDolly = { dolly: 0 }; // inside mode: 0 at rest, 1 at apex
  const orbitR = { r: restGlobeR(0.5) }; // globe mode: current camera radius, rest -> apex
  let mode: OrbViewMode = "inside";
  let focused = -1;
  let hovered: number | null = null;
  let pointerNdc: [number, number] | null = null;
  let liveZoom = 0.5; // controls' wheel-zoom channel, latched each frame for focusTile/doBlur to read outside the loop
  let focusRaf1 = 0, focusRaf2 = 0; // reduced-motion focus's double-rAF; cancelled on dispose
  let focusCall: ReturnType<typeof gsap.delayedCall> | undefined; // pending onOpen handoff
  // reading pane width in css px; while a tile is selected the picture shifts
  // left by half of it (lens shift, no rotation) so the tile centers in the sky that remains
  let dockPx = 0;
  const dock = { px: 0 };
  const dir = new Vector3();
  const facing = (): 1 | -1 => (mode === "globe" ? -1 : 1);

  // yaw/pitch that place the camera on a unit direction's radial line, per the
  // current mode's orbit mapping (inside: forward = D; globe: camera = R*D).
  const anglesForDir = (x: number, y: number, z: number): { yaw: number; pitch: number } => {
    // globe branch negated to match the flipped orbit-position signs below
    // (user-felt trackball semantics, set empirically 2026-08-01)
    return mode === "globe"
      ? { yaw: -Math.atan2(x, z), pitch: -Math.asin(-y) }
      : { yaw: Math.atan2(x, -z), pitch: Math.asin(y) };
  };

  const anglesFor = (i: number): { yaw: number; pitch: number } =>
    anglesForDir(home[i * 3], home[i * 3 + 1], home[i * 3 + 2]);

  const ndcOf = (e: PointerEvent): [number, number] => {
    const r = canvas.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1)];
  };
  // from outside the camera circles the sphere, so the same yaw carries the surface the other way: mirror the drag
  const dragX = (e: PointerEvent) => (mode === "globe" ? -e.clientX : e.clientX);
  const onDown = (e: PointerEvent) => {
    canvas.setPointerCapture(e.pointerId);
    pointerNdc = ndcOf(e); // seed so a tap-without-move still has a pick target
    controls.down(dragX(e), e.clientY);
  };
  const onMove = (e: PointerEvent) => {
    pointerNdc = ndcOf(e);
    controls.move(dragX(e), e.clientY);
  };
  const onUp = (e: PointerEvent) => {
    const { tap } = controls.up();
    if (lavaShow()) {
      // a tap picks nothing while the lava shows
    } else if (tap && pointerNdc && carried) {
      // a grain in the air finishes its trip first
    } else if (tap && pointerNdc && ringHover !== null) {
      if (ringHover !== ringSel) {
        if (focused >= 0) { doBlur(); cb.onBlur(); }
        readGrain(ringHover, true);
        cb.onRingOpen?.(ringHover);
      }
    } else if (tap && pointerNdc) {
      const hit = pickTile(pointerNdc[0], pointerNdc[1], camera, centers, half(), facing(), aspects, scales, sheet);
      if (hit !== null) { if (hit !== focused) focusTile(hit); }
      else if (focused >= 0) { doBlur(); cb.onBlur(); }
      else if (ringSel !== null) { readGrain(null); cb.onRingOpen?.(null); }
    }
    canvas.releasePointerCapture(e.pointerId);
  };
  const onLeave = () => {
    pointerNdc = null;
    setRingHover(null);
    if (hovered === null) return;
    hovered = null;
    material.uniforms.uHovered.value = -1;
    if (focused < 0) showNeighbors(null);
    cb.onHover(null);
  };
  const onWheel = (e: WheelEvent) =>
    controls.wheel(normalizeWheelDelta(e.deltaY, e.deltaMode, canvas.clientHeight));
  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointerleave", onLeave);
  canvas.addEventListener("wheel", onWheel, { passive: true });

  const apexRect = (i: number) => {
    dir.set(home[i * 3], home[i * 3 + 1], home[i * 3 + 2]);
    return tileScreenRect(camera, dir.clone(), half(), canvas.clientWidth, canvas.clientHeight, facing());
  };

  // selection glow: a brass radial falloff drawn additively just behind the
  // tile, 2.4 tile widths across; the opaque tile hides the core and the
  // halo shows around its edge. Breathes slowly so the selection reads as alive.
  const glowTex = (() => {
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    grad.addColorStop(0, "rgba(240,238,231,0.5)");
    grad.addColorStop(0.45, "rgba(240,238,231,0.32)");
    grad.addColorStop(0.7, "rgba(240,238,231,0.09)");
    grad.addColorStop(1, "rgba(240,238,231,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 256);
    const t = new CanvasTexture(c);
    t.colorSpace = SRGBColorSpace;
    return t;
  })();
  const glowMat = new MeshBasicMaterial({ map: glowTex, transparent: true, opacity: 0, depthWrite: false, blending: AdditiveBlending });
  const glow = new Mesh(new PlaneGeometry(1, 1), glowMat);
  glow.matrixAutoUpdate = false;
  glow.renderOrder = 5;
  glow.visible = false;
  scene.add(glow);
  const glowLevel = { v: 0 }; // tweened 0..1; the breath rides on top
  // 1 while a tile is selected: the camera is close to the shell then, and
  // captions riding the shell would land huge over the selected tile
  const selFade = { v: 0 };
  const GLOW_SPAN = 1.7;
  let glowTime = 0;
  const placeGlow = (dt: number) => {
    glowTime += dt;
    if (glowLevel.v <= 0.001 || focused < 0) { glow.visible = false; return; }
    glow.visible = true;
    const i = focused, f = facing();
    const u = material.uniforms;
    _nc.set(centers[i * 3], centers[i * 3 + 1], centers[i * 3 + 2]);
    tileBasis(i, f);
    const sc = scales[i] * (u.uHoverScale.value as number);
    const sx = Math.sqrt(aspects[i]);
    // square halo sized to the tile's longer side so a portrait reel gets the same margin as a landscape thumb
    const side = half() * 2 * sc * Math.max(sx, 1 / sx) * GLOW_SPAN;
    _ne1.multiplyScalar(side);
    _ne2.multiplyScalar(side);
    _m4.makeBasis(_ne1, _ne2, _nn);
    _nc.multiplyScalar(1 + f * 0.004); // behind the tile, in front of the arcs
    _m4.setPosition(_nc);
    glow.matrix.copy(_m4);
    const breath = reducedMotion() ? 1 : 0.85 + 0.15 * Math.sin(glowTime * 1.6);
    glowMat.opacity = glowLevel.v * breath;
  };

  // returns the camera depth and the lens shift to rest, for whichever mode is
  // current; setView calls this before flipping facing so a mode switch
  // mid-selection can't strand uFocused or leave the wrong depth tweening.
  function doBlur() {
    focusCall?.kill();
    focusCall = undefined;
    // back from a result: the matches gather again where the camera now looks
    if (focused >= 0 && searchHits.length) gatherSoon(DUR.reveal);
    const done = () => { focused = -1; material.uniforms.uFocused.value = -1; };
    gsap.killTweensOf([focusDolly, orbitR, dock, glowLevel]);
    if (reducedMotion()) {
      if (mode === "globe") orbitR.r = globeR(liveZoom); else focusDolly.dolly = 0;
      dock.px = 0;
      glowLevel.v = 0;
      selFade.v = 0;
      done();
      return;
    }
    gsap.to(glowLevel, { v: 0, duration: DUR.morph });
    gsap.to(selFade, { v: 0, duration: DUR.reveal, delay: DUR.morph });
    // blur resumes at the live wheel-zoom radius, not a frozen constant, since
    // the user may have scrolled while selected
    if (mode === "globe") gsap.to(orbitR, { r: globeR(liveZoom), duration: DUR.reveal, onComplete: done });
    else gsap.to(focusDolly, { dolly: 0, duration: DUR.reveal, onComplete: done });
    gsap.to(dock, { px: 0, duration: DUR.reveal });
  }

  // how far from tile i the camera stops, at unit radius, for the tile to fill the sky the reader leaves
  const standoff = (i: number) => {
    const sx = Math.sqrt(aspects[i]);
    const side = TILE_HALF * 2 * homeScales[i] * (material.uniforms.uHoverScale.value as number);
    const h = Math.max(1, canvas.clientHeight);
    const px = (h * camera.projectionMatrix.elements[5]) / 2; // screen px per unit, one unit away
    const w = Math.max(1, canvas.clientWidth - dockPx);
    const d = Math.max((side * sx * px) / (READ_FILL_W * w), ((side / sx) * px) / (READ_FILL_H * h));
    return Math.min(READ_MAX, Math.max(READ_MIN, d));
  };

  // select a tile: the camera flies to it, its arcs and neighbors stay lit,
  // and the picture shifts to make room for the reading pane. Selecting
  // another tile while one is selected is a walk: step back, then approach.
  function focusTile(i: number) {
    const walking = focused >= 0;
    // one thing is read at a time; the dock stays out for the tile
    if (ringSel !== null && !carried) { readGrain(null, false, true); cb.onRingOpen?.(null); }
    // the tile is read in its real place: the gather lets go and everyone flies home
    release();
    dimSearch(false);
    focused = i;
    material.uniforms.uFocused.value = i;
    if (hovered !== i) { hovered = i; material.uniforms.uHovered.value = i; cb.onHover(i); }
    showNeighbors(i);
    const { yaw, pitch } = anglesFor(i);
    controls.setTarget(yaw, pitch);
    const d = standoff(i);
    gsap.killTweensOf(reach);
    // inside, a walk changes the stand-off under a camera parked on it, so it eases with the step back
    if (walking && mode !== "globe" && !reducedMotion()) gsap.to(reach, { d, duration: DUR.reveal * 0.5 });
    else reach.d = d;
    cb.onOpen(i, apexRect(i));
    gsap.killTweensOf([focusDolly, orbitR, dock, glowLevel]);
    if (reducedMotion()) {
      if (mode === "globe") orbitR.r = apexR(); else focusDolly.dolly = 1;
      dock.px = dockPx;
      glowLevel.v = 0.8;
      selFade.v = 1;
      return;
    }
    // the glow lands as the camera arrives, not before
    gsap.fromTo(glowLevel, { v: walking ? glowLevel.v * 0.3 : 0 }, { v: 0.8, duration: DUR.reveal, delay: walking ? DUR.reveal * 0.5 : DUR.reveal * 0.4 });
    gsap.to(dock, { px: dockPx, duration: DUR.reveal });
    gsap.to(selFade, { v: 1, duration: DUR.morph });
    if (mode === "globe") {
      if (!walking) orbitR.r = globeR(liveZoom); // seed at the live wheel-zoom radius, not a stale one
      else gsap.to(orbitR, { r: apexR() + 0.5, duration: DUR.reveal * 0.5, ease: "power2.out" });
      gsap.to(orbitR, { r: apexR(), duration: walking ? DUR.reveal * 0.7 : DUR.reveal, delay: walking ? DUR.reveal * 0.5 : 0 });
    } else if (walking) {
      // a straight swap would snap the camera between two points inside the
      // sphere; stepping back to the center first reads as one movement
      gsap.to(focusDolly, { dolly: 0.15, duration: DUR.reveal * 0.5, ease: "power2.out" });
      gsap.to(focusDolly, { dolly: 1, duration: DUR.reveal * 0.7, delay: DUR.reveal * 0.5 });
    } else {
      gsap.to(focusDolly, { dolly: 1, duration: DUR.reveal });
    }
  }

  // the pending ring: absent when the hub has no ring route, so the orb works without it
  let ring: RingHandle | null = null;
  let ringItems: RingItem[] = [];
  let ringHover: number | null = null;
  const ringIn = { v: 0 };
  const _rv = new Vector3();
  const setRingHover = (k: number | null) => {
    if (k === ringHover) return;
    ringHover = k;
    ring?.setHover(k);
    cb.onRingHover?.(k === null ? null : ringItems[k]);
  };
  fetch("/api/orb-ring")
    .then((r) => (r.ok ? (r.json() as Promise<RingData>) : null))
    .then((d) => {
      if (!d || disposed) return;
      ring = createRing(d, "/api/orb-ring.jpg", renderer.capabilities.getMaxAnisotropy(), Object.fromEntries(LAVA_SHARED.map((name) => [name, material.uniforms[name]])));
      ringItems = d.items;
      cb.onRingReady?.(d.items);
      scene.add(ring.group);
      gsap.to(ringIn, { v: 1, duration: reducedMotion() ? 0 : 1.4 });
    })
    .catch(() => {});
  // the grains' size factor: as orbits they keep most of their size, since at the tiles' exploded size a ribbon thins to dust
  const grainK = () => sizeK() + (Math.pow(baseR, -0.75) - sizeK()) * ATOM_GRAIN * atomOpen();

  // reading a pending item: its grain grows into its own picture, held facing the camera in a small eclipse, a dark
  // disc and a corona of fine rays. Keeping flies it to a bearing on the sphere, where the same picture lies down as
  // a tile; dropping lets it fall. The scene only moves them: the page asks the hub.
  const KEEP_DUR = 1.3, DROP_DUR = 0.9, DROP_FALL = 0.6, LINGER = 0.9;
  const LAND_LIFT = 0.014, LAND_SCALE = 0.9, COVER_LONG = 512;
  // a kept picture waiting on the hub: how far off the sphere it hovers, how much larger, and its light
  const WAIT_LIFT = 0.1, WAIT_GROW = 0.35, WAIT_SPAN = 4.6, WAIT_GLOW = 0.8, SEAT_DUR = 1.1;
  // the read item's short side in tile sizes; a coverless one stays a mote, in grain sizes
  const READ_SCALE = 1.7, MOTE_SELECT = 3;
  const HALO = 0.6, HALO_SPAN = 2.6, MOTE_SPAN = 1.5, RAY_SPAN = 5;
  const SHADE = 0.88, SHADE_SPAN = 5.4, CORONA = 0.62, CORONA_SPAN = 6.6, CORONA_TURN = 0.035;
  const TRAIL = 40, TRAIL_LAG = 0.34, TRAIL_LIGHT = 0.16;
  // a, c, b: the trip's bearings, start, control and seat. A dropped grain has no seat: b is the way it falls.
  type Carry = { k: number; keep: boolean; t: number; e: number; s0: number; from: Vector3; a: Vector3; c: Vector3; b: Vector3; r0: number; rc: number; r1: number; land: Cover | null };
  // an item's own picture: held facing the camera while read, laid on its bearing once kept
  // wait: 1 hovering until the hub has handed it on, 0 seated. seat: handed on while still in the air
  type Cover = { k: number; dir: Vector3 | null; mesh: Mesh | null; aspect: number; level: { v: number }; down: boolean; dead: boolean; wait: { v: number }; glow: Mesh | null; seat: boolean };
  let ringSel: number | null = null;
  let carried: Carry | null = null;
  let wake: Carry | null = null; // the trip the tail is still drawn along, a moment past the landing
  let settleCall: gsap.core.Tween | null = null;
  let held: Cover | null = null;
  const landed: Cover[] = [];
  const selScale = { v: SELECT }, haloLevel = { v: 0 }, eclipse = { v: 0 }, burst = { t: 1 };
  const haloAt = new Vector3(), burstAt = new Vector3(), _pp = new Vector3(), _pv = new Vector3();
  const _cr = new Vector3(), _cu = new Vector3(), _cn = new Vector3();
  let haloSide = 0;
  // the eclipse draws over whatever is in front of it: seen from inside, the ring lies behind the shell
  const shadeTex = (() => {
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const g = c.getContext("2d")!;
    const grad = g.createRadialGradient(128, 128, 0, 128, 128, 128);
    grad.addColorStop(0, "rgba(0,0,0,1)");
    grad.addColorStop(0.42, "rgba(0,0,0,0.92)");
    grad.addColorStop(0.72, "rgba(0,0,0,0.4)");
    grad.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 256, 256);
    return new CanvasTexture(c);
  })();
  const shadeMat = new MeshBasicMaterial({ map: shadeTex, transparent: true, opacity: 0, depthWrite: false, depthTest: false });
  const shade = new Mesh(nearGeo, shadeMat);
  shade.renderOrder = 4.4;
  shade.visible = false;
  scene.add(shade);
  const haloMat = new MeshBasicMaterial({ map: glowTex, transparent: true, opacity: 0, depthWrite: false, depthTest: false, blending: AdditiveBlending });
  const halo = new Mesh(nearGeo, haloMat);
  halo.renderOrder = 5;
  halo.visible = false;
  scene.add(halo);
  // the landing: fine rays out of the seat, there for a breath
  const rayTex = (() => {
    const S = 512, N = 84, c = document.createElement("canvas");
    c.width = c.height = S;
    const g = c.getContext("2d")!;
    g.translate(S / 2, S / 2);
    const rnd = (i: number) => Math.abs((Math.sin(i * 12.9898) * 43758.5453) % 1);
    for (let i = 0; i < N; i++) {
      const a = ((i + rnd(i + 0.5) * 0.6) / N) * Math.PI * 2;
      const len = (S / 2) * (i % 7 === 0 ? 1 : 0.4 + 0.45 * rnd(i));
      const x = Math.cos(a), y = Math.sin(a);
      const grad = g.createLinearGradient(x * S * 0.05, y * S * 0.05, x * len, y * len);
      grad.addColorStop(0, "rgba(240,238,231,0)");
      grad.addColorStop(0.2, `rgba(240,238,231,${i % 7 === 0 ? 0.7 : 0.4})`);
      grad.addColorStop(1, "rgba(240,238,231,0)");
      g.strokeStyle = grad;
      g.lineWidth = i % 7 === 0 ? 1.4 : 0.8;
      g.beginPath();
      g.moveTo(x * S * 0.05, y * S * 0.05);
      g.lineTo(x * len, y * len);
      g.stroke();
    }
    const t = new CanvasTexture(c);
    t.colorSpace = SRGBColorSpace;
    return t;
  })();
  const rayMat = new MeshBasicMaterial({ map: rayTex, transparent: true, opacity: 0, depthWrite: false, depthTest: false, blending: AdditiveBlending });
  const rays = new Mesh(nearGeo, rayMat);
  rays.renderOrder = 6;
  rays.visible = false;
  scene.add(rays);
  const coronaMat = rayMat.clone();
  const corona = new Mesh(nearGeo, coronaMat);
  corona.renderOrder = 5.2;
  corona.visible = false;
  scene.add(corona);
  // the tail: the trip's own curve a moment earlier, so it reads the same at any frame rate
  const trailPos = new Float32Array(TRAIL * 3), trailCol = new Float32Array(TRAIL * 3);
  for (let j = 0; j < TRAIL; j++) trailCol.fill(TRAIL_LIGHT * (j / (TRAIL - 1)) ** 2, j * 3, j * 3 + 3);
  const trailGeo = new BufferGeometry();
  trailGeo.setAttribute("position", new BufferAttribute(trailPos, 3));
  trailGeo.setAttribute("color", new BufferAttribute(trailCol, 3));
  const trailMat = new PointsMaterial({ map: glowTex, size: 0.09, vertexColors: true, transparent: true, depthWrite: false, blending: AdditiveBlending });
  const trail = new Points(trailGeo, trailMat);
  trail.frustumCulled = false;
  trail.renderOrder = 4.5;
  trail.visible = false;
  scene.add(trail);

  const aimDir = (v: Vector3) => {
    const l = v.length();
    if (l < 1e-9) return;
    const { yaw, pitch } = anglesForDir(v.x / l, v.y / l, v.z / l);
    controls.setTarget(yaw, pitch);
  };
  // a tile's side in grain sizes: what the read picture and the landed one are measured in
  const tileIn = () => (TILE_HALF * 2 * sizeK()) / (GRAIN * grainK());
  const readScale = (k: number) => (ringItems[k].k >= 0 ? tileIn() * READ_SCALE : MOTE_SELECT);
  const landScale = (k: number) => (ringItems[k].k >= 0 ? tileIn() * LAND_SCALE : 1.4);
  // a video's still often arrives with black bands baked in above and below; the share of the height one band takes
  const bandOf = (img: HTMLImageElement) => {
    const c = document.createElement("canvas");
    c.width = 16;
    c.height = 48;
    const g = c.getContext("2d", { willReadFrequently: true })!;
    g.drawImage(img, 0, 0, 16, 48);
    const px = g.getImageData(0, 0, 16, 48).data;
    const dark = (y: number) => { for (let i = y * 64; i < y * 64 + 64; i += 4) if (px[i] > 22 || px[i + 1] > 22 || px[i + 2] > 22) return false; return true; };
    let n = 0;
    while (n < 12 && dark(n) && dark(47 - n)) n++;
    return n / 48;
  };
  const loadCover = (k: number) => {
    const l: Cover = { k, dir: null, mesh: null, aspect: 1, level: { v: 0 }, down: false, dead: false, wait: { v: 0 }, glow: null, seat: false };
    const img = new Image();
    img.onload = () => {
      if (disposed || l.dead) return;
      const trim = bandOf(img);
      l.aspect = Math.min(2, Math.max(0.5, img.naturalWidth / Math.max(1, img.naturalHeight * (1 - 2 * trim))));
      const m = new Mesh(nearGeo, new MeshBasicMaterial({ map: thumbTexture(img, COVER_LONG, trim), transparent: true, opacity: 0, side: DoubleSide }));
      m.matrixAutoUpdate = false;
      m.frustumCulled = false;
      m.visible = false;
      scene.add(m);
      l.mesh = m;
      // landed before its picture arrived: the grain waited at the seat
      gsap.to(l.level, { v: 1, duration: reducedMotion() ? 0 : DUR.morph, onComplete: () => { if (l.down) ring?.hide(k); } });
    };
    img.src = `/api/cover?u=${encodeURIComponent(ringItems[k].u)}`;
    return l;
  };
  const freeCover = (l: Cover) => {
    l.dead = true;
    gsap.killTweensOf([l.level, l.wait]);
    if (l.glow) {
      scene.remove(l.glow);
      (l.glow.material as MeshBasicMaterial).dispose();
      l.glow = null;
    }
    if (!l.mesh) return;
    scene.remove(l.mesh);
    const m = l.mesh.material as MeshBasicMaterial;
    m.map?.dispose();
    m.dispose();
    l.mesh = null;
  };
  const readGrain = (k: number | null, aim = false, keepDock = false) => {
    if (!ring || carried) return;
    if (held && held.k !== k) { freeCover(held); held = null; }
    ringSel = k;
    gsap.killTweensOf([haloLevel, eclipse, selScale]);
    if (!keepDock) gsap.killTweensOf(dock);
    const quick = reducedMotion(), d = quick ? 0 : DUR.morph;
    selScale.v = SELECT;
    ring.select(k, SELECT);
    if (k !== null) {
      // only cached covers: asking for an uncached one makes the hub download it
      if (!held && ringItems[k].k >= 0) held = loadCover(k);
      gsap.to(selScale, { v: readScale(k), duration: d });
    }
    gsap.to(haloLevel, { v: k === null ? 0 : HALO, duration: d });
    gsap.to(eclipse, { v: k === null ? 0 : 1, duration: quick ? 0 : DUR.wipe });
    if (!keepDock) gsap.to(dock, { px: k === null ? 0 : dockPx, duration: quick ? 0 : DUR.reveal });
    if (k !== null && aim) aimDir(ring.worldOf(k, _pv));
  };
  const pathAt = (c: Carry, e: number, out: Vector3) =>
    bezDir(c.a, c.c, c.b, e, out).multiplyScalar((1 - e) * (1 - e) * c.r0 + 2 * e * (1 - e) * c.rc + e * e * c.r1);
  const keepGrain = (seat: [number, number, number]) => {
    if (ringSel === null || carried || !ring) return;
    const k = ringSel;
    gsap.killTweensOf(selScale);
    const from = ring.worldOf(k, new Vector3());
    const a = from.clone().normalize(), b = new Vector3(seat[0], seat[1], seat[2]).normalize();
    const f = facing(), r0 = from.length();
    // an item with no picture waits all the same: its record carries the light and the bearing
    const l: Cover = held ?? { k, dir: null, mesh: null, aspect: 1, level: { v: 1 }, down: false, dead: false, wait: { v: 0 }, glow: null, seat: false };
    // from inside the ring lies behind the shell, so the grain comes in through it early and crosses the room; from outside it arcs over
    const c: Carry = { k, keep: true, t: 0, e: 0, s0: selScale.v, from, a, c: bowDir(a, b, new Vector3()), b, r0, rc: f > 0 ? 0.55 : Math.max(1.4, r0), r1: 1 - f * (LAND_LIFT - 0.004), land: l };
    l.dir = b;
    l.wait.v = 1;
    l.glow = new Mesh(nearGeo, new MeshBasicMaterial({ map: glowTex, transparent: true, opacity: 0, depthWrite: false, depthTest: false, blending: AdditiveBlending }));
    l.glow.renderOrder = 3.9; // under its own picture, over the tiles around it
    l.glow.visible = false;
    scene.add(l.glow);
    landed.push(l);
    held = null;
    carried = c;
    wake = reducedMotion() ? null : c;
    if (reducedMotion()) { c.t = KEEP_DUR; aimDir(b); }
  };
  const dropGrain = () => {
    if (ringSel === null || carried || !ring) return;
    const k = ringSel;
    gsap.killTweensOf(selScale);
    const from = ring.worldOf(k, new Vector3());
    // down the frame and away from the sphere
    const fall = new Vector3(0, -1, 0).applyQuaternion(camera.quaternion).addScaledVector(_pv.copy(from).normalize(), 0.5).normalize();
    carried = { k, keep: false, t: reducedMotion() ? DROP_DUR : 0, e: 0, s0: selScale.v, from, a: fall, c: fall, b: fall, r0: 0, rc: 0, r1: 0, land: held };
    held = null;
  };
  const settle = (c: Carry) => {
    carried = null;
    ringSel = null;
    ring?.select(null);
    gsap.killTweensOf([haloLevel, eclipse]);
    eclipse.v = 0;
    const quick = reducedMotion();
    if (c.keep) {
      const l = c.land;
      if (l) {
        l.down = true;
        if (l.mesh || ringItems[c.k].k < 0) ring?.hide(c.k);
        if (l.seat) seatCover(l);
      } else ring?.show(c.k); // the hub could not take it while it was still in the air
      gsap.to(haloLevel, { v: 0, duration: quick ? 0 : 1.2 });
    } else {
      ring?.hide(c.k);
      if (c.land) freeCover(c.land);
      haloLevel.v = 0;
    }
    settleCall = gsap.delayedCall(c.keep && !quick ? LINGER : 0, () => cb.onRingSettled?.(c.k, c.keep));
  };
  const flare = (dir: Vector3) => {
    burstAt.copy(dir).multiplyScalar(1 - facing() * LAND_LIFT * 1.5);
    if (!reducedMotion()) gsap.fromTo(burst, { t: 0 }, { t: 1, duration: 1.5, ease: "none" });
  };
  const seatCover = (l: Cover) => {
    gsap.to(l.wait, { v: 0, duration: reducedMotion() ? 0 : SEAT_DUR, ease: "power2.inOut" });
    if (l.dir) flare(l.dir);
  };
  const seatGrain = (k: number) => {
    const l = landed.find((x) => x.k === k && !x.dead);
    if (!l) return;
    if (l.down) seatCover(l);
    else l.seat = true;
  };
  const returnGrain = (k: number) => {
    const at = landed.findIndex((x) => x.k === k);
    if (at >= 0) {
      const l = landed.splice(at, 1)[0];
      if (carried?.land === l) carried.land = null;
      if (l.mesh && !reducedMotion()) gsap.to(l.level, { v: 0, duration: DUR.morph, onComplete: () => freeCover(l) });
      else freeCover(l);
    }
    // one still in the air finishes its trip first
    if (carried?.k !== k) ring?.show(k);
  };
  const stepPending = (dt: number) => {
    const c = carried;
    if (c && ring) {
      c.t += dt;
      const raw = Math.min(1, c.t / (c.keep ? KEEP_DUR : DROP_DUR));
      if (c.keep) {
        const e = FLIGHT_EASE(raw);
        c.e = e;
        ring.carry(c.k, pathAt(c, e, _pp));
        // the camera follows the picture, so it holds the middle while the sphere turns its seat up under it
        aimDir(_pp);
        // it keeps its read size through the turn and gives it up on the way down
        const d = Math.min(1, Math.max(0, (e - 0.3) / 0.7));
        selScale.v = c.s0 + (landScale(c.k) - c.s0) * d * d * (3 - 2 * d);
        // the eclipse belongs to the reading: it thins out along the trip and is gone at the seat
        eclipse.v = 1 - e;
      } else {
        ring.carry(c.k, _pp.copy(c.from).addScaledVector(c.b, raw * raw * DROP_FALL));
        selScale.v = c.s0 * (1 - raw * raw);
        haloLevel.v = HALO * (1 - raw);
        eclipse.v = 1 - raw;
      }
      ring.select(c.k, selScale.v);
      if (raw >= 1) settle(c);
    } else if (ringSel !== null && ring) ring.select(ringSel, selScale.v);
    const w = wake;
    if (!w) return;
    if (w !== carried) w.t += dt;
    const head = FLIGHT_EASE(Math.min(1, w.t / KEEP_DUR));
    const tail = FLIGHT_EASE(Math.min(1, Math.max(0, (w.t - TRAIL_LAG) / KEEP_DUR)));
    for (let j = 0; j < TRAIL; j++) {
      pathAt(w, tail + (head - tail) * (j / (TRAIL - 1)), _pp);
      trailPos[j * 3] = _pp.x;
      trailPos[j * 3 + 1] = _pp.y;
      trailPos[j * 3 + 2] = _pp.z;
    }
    trailGeo.attributes.position.needsUpdate = true;
    // a short tail is the same lights bunched up: dim it as it closes, or the seat flares
    trailMat.opacity = Math.min(1, (head - tail) / 0.2);
    trail.visible = head - tail > 1e-4;
    if (w.t > KEEP_DUR + TRAIL_LAG) { wake = null; trail.visible = false; }
  };
  // w: 0 held facing the camera with its short side given, 1 laid on its bearing at a tile's area
  const placeCover = (l: Cover, at: Vector3, side: number, w: number) => {
    const m = l.mesh;
    if (!m) return;
    const mat = m.material as MeshBasicMaterial;
    m.visible = l.level.v > 0.001;
    mat.opacity = l.level.v;
    // held, it draws over the eclipse and everything else; laid down, it is one more tile
    mat.depthTest = l.down;
    m.renderOrder = l.down ? 4 : 7;
    _cr.set(1, 0, 0).applyQuaternion(camera.quaternion);
    _cu.set(0, 1, 0).applyQuaternion(camera.quaternion);
    if (w > 0 && l.dir) {
      dirBasis(l.dir, facing());
      _cr.lerp(_ne1, w).normalize();
      _cu.lerp(_ne2, w).normalize();
    }
    _cn.crossVectors(_cr, _cu).normalize();
    const a = l.aspect, sx = Math.sqrt(a);
    const wide = side * (Math.max(a, 1) * (1 - w) + sx * w), tall = side * (Math.max(1 / a, 1) * (1 - w) + w / sx);
    _m4.makeBasis(_cr.multiplyScalar(wide), _cu.multiplyScalar(tall), _cn);
    _m4.setPosition(at);
    m.matrix.copy(_m4);
  };
  // after the ring has placed its grains: the eclipse and the picture ride the read one, the kept ones sit on their bearings
  const placePending = () => {
    const f = facing();
    const breath = reducedMotion() ? 1 : 0.85 + 0.15 * Math.sin(glowTime * 1.6);
    _pv.copy(camera.position).normalize();
    for (const l of landed) {
      if (!l.down || !l.dir) continue;
      // waiting on the hub it hovers off the sphere, a little large, on a slow breath; handed on, it lies down
      const w = l.wait.v, bob = reducedMotion() ? 0.5 : 0.5 + 0.5 * Math.sin(glowTime * 1.1 + l.k);
      const lift = LAND_LIFT + WAIT_LIFT * w * (0.7 + 0.3 * bob), side = half() * 2 * LAND_SCALE;
      placeCover(l, _pp.copy(l.dir).multiplyScalar(1 - f * lift), side * (1 + WAIT_GROW * w), 1);
      // from outside, the far side of the sphere is not drawn
      const far = f < 0 && l.dir.dot(_pv) < 0.2;
      if (l.mesh && far) l.mesh.visible = false;
      const g = l.glow;
      if (!g) continue;
      g.visible = w > 0.001 && !far && l.level.v > 0.001;
      if (!g.visible) continue;
      g.position.copy(l.dir).multiplyScalar(1 - f * lift * 0.6);
      g.quaternion.copy(camera.quaternion);
      g.scale.setScalar(side * WAIT_SPAN * (ringItems[l.k].k >= 0 ? 1 : 0.6));
      (g.material as MeshBasicMaterial).opacity = WAIT_GLOW * w * l.level.v * (0.55 + 0.45 * bob);
    }
    const k = carried?.k ?? ringSel;
    let mote = false;
    if (k !== null && ring) {
      ring.worldOf(k, haloAt);
      const side = GRAIN * grainK() * selScale.v;
      mote = ringItems[k].k < 0;
      haloSide = mote ? Math.max(side * NO_COVER, half() * 1.6) : side;
      const l = carried ? carried.land : held;
      // the picture turns from the camera to its bearing over the last stretch of the trip
      const lay = carried?.keep ? Math.min(1, Math.max(0, (carried.e - 0.5) / 0.5)) : 0;
      if (l && !l.down) placeCover(l, haloAt, side, lay * lay * (3 - 2 * lay));
    }
    halo.visible = haloLevel.v > 0.001;
    if (halo.visible) {
      halo.position.copy(haloAt);
      halo.quaternion.copy(camera.quaternion);
      // with no picture to show, the light is the subject: a tight bright core where the picture would be
      halo.scale.setScalar(haloSide * (mote ? MOTE_SPAN : HALO_SPAN));
      haloMat.opacity = Math.min(1, haloLevel.v * (mote ? 1.7 : 1)) * breath;
    }
    shade.visible = corona.visible = eclipse.v > 0.001;
    if (shade.visible) {
      shade.position.copy(haloAt);
      shade.quaternion.copy(camera.quaternion);
      shade.scale.setScalar(haloSide * SHADE_SPAN);
      shadeMat.opacity = eclipse.v * SHADE;
      corona.position.copy(haloAt);
      corona.quaternion.copy(camera.quaternion);
      if (!reducedMotion()) corona.rotateZ(glowTime * CORONA_TURN);
      corona.scale.setScalar(haloSide * CORONA_SPAN);
      coronaMat.opacity = eclipse.v * CORONA * breath;
    }
    rays.visible = burst.t < 1;
    if (rays.visible) {
      const t = burst.t;
      rays.position.copy(burstAt);
      rays.quaternion.copy(camera.quaternion);
      rays.scale.setScalar(half() * 2 * RAY_SPAN * (0.55 + 0.75 * (1 - (1 - t) ** 3)));
      rayMat.opacity = Math.min(1, t / 0.08) * (1 - t) ** 2 * 0.9;
    }
  };

  let raf = 0;
  let last = performance.now();
  let idle = 0; // seconds since the last drag, hover or focus; past IDLE_AFTER the sphere drifts
  const IDLE_AFTER = 2.5, DRIFT = 0.03; // rad/s once fully drifting
  const loop = (now: number) => {
    raf = requestAnimationFrame(loop);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    arcMat.uniforms.uTime.value += dt;
    if (lava && terrain && !reducedMotion()) lavaU.uLavaTime.value += dt * LAVA_FLOW * lavaRate.v;
    material.uniforms.uLavaStep.value = 0.1 * LAVA_FLOW * lavaRate.v;
    const busy = controls.dragging || hovered !== null || focused >= 0 || ringHover !== null || ringSel !== null || carried !== null || searchHits.length > 0;
    idle = busy ? 0 : idle + dt;
    if (idle > IDLE_AFTER && !reducedMotion()) controls.nudge(DRIFT * dt * Math.min(1, (idle - IDLE_AFTER) / 2));
    const { yaw, pitch, zoom } = controls.step(dt);
    liveZoom = zoom;
    // while tiles arrive the sphere swells with them
    turn.v = reducedMotion() ? turn.target : turn.v + (turn.target - turn.v) * (1 - Math.exp(-dt * 9));
    const goalR = baseR * turnRadius(turn.v) * (BIRTH_R + (1 - BIRTH_R) * Math.sqrt(material.uniforms.uBirth.value as number));
    radius.v = reducedMotion() ? goalR : radius.v + (goalR - radius.v) * (1 - Math.exp(-dt * 9));
    material.uniforms.uSize.value = sizeK();
    if (mode === "globe") {
      // orbit-from-outside: camera circles the sphere at radius orbitR.r while
      // focused, otherwise at the live wheel-zoom radius; always looking at
      // the center. Signs flipped vs. inside mode: user-felt trackball
      // semantics, set empirically 2026-08-01.
      const gyaw = -yaw, gpitch = -pitch;
      const cosP = Math.cos(gpitch);
      const r = focused >= 0 ? orbitR.r : globeR(zoom);
      camera.position.set(Math.sin(gyaw) * cosP * r, -Math.sin(gpitch) * r, Math.cos(gyaw) * cosP * r);
      camera.lookAt(0, 0, 0);
    } else {
      // orbit-from-origin: camera rotates in place, dollies toward the focused tile
      camera.position.set(0, 0, 0);
      if (focused >= 0 && focusDolly.dolly > 0) {
        dir.set(home[focused * 3], home[focused * 3 + 1], home[focused * 3 + 2]);
        camera.position.addScaledVector(dir, focusDolly.dolly * dollyK());
      }
      camera.rotation.set(0, 0, 0);
      camera.rotateY(-yaw);
      camera.rotateX(pitch);
      // wheel dolly: forward along the look direction, after orientation so it
      // moves along where the camera is actually pointed. Focus flight owns the
      // camera while focused; on blur this resumes from wherever zoom already is.
      if (focused < 0) {
        camera.getWorldDirection(dir);
        camera.position.addScaledVector(dir, wheelDollyOffset(zoom));
      }
    }
    // lens shift: three scales filmOffset by near/filmWidth against a frustum
    // 2*tan(fov/2)*aspect wide, so a fraction f of the viewport is f times that
    const frac = dock.px / (2 * Math.max(1, canvas.clientWidth));
    const shift = frac * camera.getFilmWidth() * 2 * Math.tan((camera.fov * Math.PI) / 360) * camera.aspect;
    if (shift !== camera.filmOffset) { camera.filmOffset = shift; camera.updateProjectionMatrix(); }
    camera.updateMatrixWorld();
    if (gatherDue && focused < 0) { gatherDue = false; gather(); }
    if (morphing) stepMorph();
    if (morphing || flights.size) { compose(dt); if (hovered !== null) buildArcs(hovered); }
    updateNear();
    reportSheet();
    updateRings();
    placeGlow(dt);
    stepPending(dt);
    ring?.update(dt, {
      level: ringIn.v * (1 - selFade.v) * (0.35 + 0.65 * searchOff()),
      size: grainK(),
      inside: mode !== "globe",
      paused: ringHover !== null || ringSel !== null || carried !== null,
      still: reducedMotion(),
      phase: ringPhase(turn.v),
    });
    placePending();
    if (!controls.dragging && pointerNdc && !lavaShow()) {
      // on the plant no tile is where the sphere's picking looks for it
      let hit = flower ? null : pickTile(pointerNdc[0], pointerNdc[1], camera, centers, half(), facing(), aspects, scales, sheet);
      // moved down to the plant's foot, the ring is not where its own picking looks either
      const grain = flower ? null : ring?.pick(pointerNdc[0], pointerNdc[1], camera) ?? null;
      let over: number | null = null;
      if (grain) {
        // a grain wins only when it is nearer than the tile under the pointer
        if (hit === null) over = grain.k;
        else {
          _rv.set(centers[hit * 3], centers[hit * 3 + 1], centers[hit * 3 + 2]).applyMatrix4(camera.matrixWorldInverse);
          if (grain.depth < -_rv.z) over = grain.k;
        }
        if (over !== null) hit = null;
      }
      setRingHover(over);
      if (hit !== hovered) {
        hovered = hit;
        material.uniforms.uHovered.value = hit ?? -1;
        // while selected the arcs belong to the selection; while a search is gathered they would tie the grid to the shell
        if (focused < 0) showNeighbors(searchHits.length ? null : hit);
        cb.onHover(hit);
      }
    }
    renderer.render(scene, camera);
  };
  raf = requestAnimationFrame(loop);
  if (reducedMotion()) material.uniforms.uBirth.value = 1;
  else gsap.to(material.uniforms.uBirth, { value: 1, duration: 2.6, ease: "power1.out" });

  const resize = new ResizeObserver(() => {
    const w = canvas.clientWidth, h = Math.max(1, canvas.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  });
  resize.observe(canvas);

  return {
    setLayout(name) {
      writeLayout(name);
      bakeCoast();
      if (hovered !== null) buildArcs(hovered);
    },
    centerOf(i) {
      return [home[i * 3], home[i * 3 + 1], home[i * 3 + 2]];
    },
    setThemeFilter(th) {
      material.uniforms.uTheme.value = th ?? -1;
      if (th === alone) return;
      alone = th;
      // a theme alone leaves the far side in plain view, mirrored: from outside, only tiles facing out are drawn
      material.uniforms.uCull.value = mode === "globe" && alone !== null ? 1 : 0;
      writeLayout(lens);
      bakeCoast();
      if (hovered !== null) buildArcs(hovered);
    },
    setView(next) {
      if (next === mode) return;
      if (focused >= 0) { doBlur(); cb.onBlur(); } // mode switches mid-selection must not strand uFocused
      mode = next;
      material.uniforms.uFacing.value = mode === "globe" ? -1 : 1;
      material.uniforms.uCull.value = mode === "globe" && alone !== null ? 1 : 0;
      coast.visible = !flower && coastVisible(mode, coastLens !== null, terrain);
      pullTiles();
      // the grid was anchored for the other view; the camera takes a frame to move
      if (searchHits.length && focused < 0) gatherSoon(0.1);
    },
    setTerrain(on) {
      terrain = on;
      // off stops the loop mid-shape, so coming back on always redraws
      if (on) bakeCoast(true);
      lavaLoop();
      pullTiles();
      coast.visible = !flower && coastVisible(mode, coastLens !== null, terrain);
    },
    setLava(on) {
      if (on === lava) return;
      lava = on;
      gsap.to(lavaMix, { t: on ? 1 : 0, duration: reducedMotion() ? 0 : 1.6, ease: "none", overwrite: true, onUpdate: () => { lavaU.uLava.value = lavaMix.t; } });
      lavaLoop();
      pullTiles();
    },
    setFlora(look) {
      flora = look !== null;
      if (look) material.uniforms.uFloraLook.value = FLORA_LOOKS.indexOf(look);
      gsap.to(material.uniforms.uFlora, { value: flora ? 1 : 0, duration: reducedMotion() ? 0 : DUR.morph, overwrite: true });
    },
    setFlower(on) {
      if (on === flower) return;
      if (on && focused >= 0) { doBlur(); cb.onBlur(); }
      flower = on;
      coast.visible = !flower && coastVisible(mode, coastLens !== null, terrain);
      plantGroup.visible = true;
      const u = material.uniforms.uFlower;
      gsap.to(u, {
        value: on ? 1 : 0, duration: reducedMotion() ? 0 : 4.2, ease: "power1.inOut", overwrite: true,
        onUpdate: () => {
          const t = u.value as number;
          plantGrow.value = Math.min(1, t / 0.45);
          filMat.opacity = tipMat.opacity = Math.max(0, (t - 0.8) / 0.2);
        },
        onComplete: () => { plantGroup.visible = flower; },
      });
      // the pending ring comes down to be the rings the plant stands in
      if (ring) {
        const d = reducedMotion() ? 0 : 3;
        gsap.to(ring.group.position, { y: on ? PLANT_FOOT : 0, duration: d, ease: "power2.inOut", overwrite: true });
        gsap.to(ring.group.scale, { x: on ? 0.42 : 1, y: on ? 0.42 : 1, z: on ? 0.42 : 1, duration: d, ease: "power2.inOut", overwrite: true });
      }
    },
    aimAt(dir) {
      const l = Math.hypot(dir[0], dir[1], dir[2]);
      if (l < 1e-9) return; // a degenerate centroid keeps the default pose
      const { yaw, pitch } = anglesForDir(dir[0] / l, dir[1] / l, dir[2] / l);
      controls.setTarget(yaw, pitch);
    },
    focus: focusTile,
    blur: doBlur,
    setTurn(c) { turn.target = nearTurn(turn.target, c); },
    setSearch(hits, inset = 0, shape) {
      searchInset = inset;
      sheetShape = { ...SHEET, ...shape };
      searchHits = (hits ?? []).filter((i) => i >= 0 && i < n).slice(0, Math.min(MATCH_MAX, sheetShape.cols * sheetShape.rows));
      matchSet = new Set(searchHits);
      const match = material.uniforms.uMatch.value as Float32Array;
      match.fill(-1);
      searchHits.forEach((i, k) => { match[k] = i; });
      if (!searchHits.length) { release(); dimSearch(false); return; }
      if (focused >= 0) return; // gathers when the reader closes
      showNeighbors(null);
      gatherSoon(0);
    },
    setDock(px) { dockPx = px; if (focused >= 0 || ringSel !== null) gsap.to(dock, { px, duration: DUR.morph }); },
    readPending(k) {
      if (k !== null && focused >= 0) { doBlur(); cb.onBlur(); }
      // letting go under a tile being read leaves the dock to the tile
      readGrain(k, true, k === null && focused >= 0);
    },
    keepPending: keepGrain,
    dropPending: dropGrain,
    seatPending: seatGrain,
    returnPending: returnGrain,
    hidePending(ks) { for (const k of ks) if (k !== ringSel && k !== carried?.k) ring?.hide(k); },
    dispose() {
      for (const o of plantGroup.children) (o as Mesh).geometry.dispose();
      stemMat.dispose(); filMat.dispose(); tipMat.dispose();
      disposed = true;
      cancelAnimationFrame(raf);
      cancelAnimationFrame(focusRaf1);
      cancelAnimationFrame(focusRaf2);
      focusCall?.kill();
      gatherCall?.kill();
      resize.disconnect();
      canvas.removeEventListener("pointerdown", onDown);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerup", onUp);
      canvas.removeEventListener("pointerleave", onLeave);
      canvas.removeEventListener("wheel", onWheel);
      gsap.killTweensOf(focusDolly);
      gsap.killTweensOf(orbitR);
      gsap.killTweensOf([focusDolly, orbitR, dock, glowLevel]);
      glowTex.dispose();
      settleCall?.kill();
      gsap.killTweensOf([haloLevel, eclipse, selScale, burst]);
      for (const l of held ? [...landed, held] : landed) freeCover(l);
      shadeTex.dispose();
      shadeMat.dispose();
      coronaMat.dispose();
      haloMat.dispose();
      rayTex.dispose();
      rayMat.dispose();
      trailGeo.dispose();
      trailMat.dispose();
      ring?.dispose();
      gsap.killTweensOf([material.uniforms.uNeighDim, material.uniforms.uNeighScale, material.uniforms.uBirth]);
      gsap.killTweensOf([arcMat.uniforms.uOpacity, arcMat.uniforms.uProgress]);
      gsap.killTweensOf(morph);
      gsap.killTweensOf([ringMat, ...ringLabels.map((l) => l.sprite.material)]);
      for (const l of ringLabels) { l.sprite.material.map?.dispose(); l.sprite.material.dispose(); }
      for (const o of rings.children) if (o instanceof LineLoop) o.geometry.dispose();
      ringMat.dispose();
      void lens;
      for (const m of nearPool) (m.material as MeshBasicMaterial).dispose();
      nearGeo.dispose();
      for (const t of nearCache.values()) if (t) { t.dispose(); (t.image as ImageBitmap).close(); }
      for (const [, bmp] of nearReady) bmp.close();
      read?.tex?.dispose();
      nearCache.clear();
      arcGeo.dispose();
      arcMat.dispose();
      plane.dispose();
      geo.dispose();
      material.dispose();
      atlas.dispose();
      coastGeo.dispose();
      coastMat.dispose();
      coastRamp.dispose();
      gsap.killTweensOf(coastBack);
      gsap.killTweensOf(lavaMix);
      gsap.killTweensOf(lavaPull);
      gsap.killTweensOf(lavaCut);
      gsap.killTweensOf(lavaRate);
      fieldNow.dispose(); fieldPrev.dispose(); fieldSpare.dispose(); fieldHold.dispose();
      tileTex.dispose(); fieldMat.dispose(); fieldMixMat.dispose(); fieldQuad.geometry.dispose();
      renderer.dispose();
    },
  };
}
