/* What the hands ask of the cloud. A hand is read from its 21 landmarks alone; the
   state folds frames into smoothed controls. No DOM and no MediaPipe in here. */

import { HAND_POINTS } from "./types";
import type { Controls, Frame, HandPose, Vec3 } from "./types";

const TIPS = [8, 12, 16, 20];
const KNUCKLES = [5, 9, 13, 17];
const OPEN_LO = 0.9; // mean fingertip reach over hand size at which open reads 0; a fist sits near 0.8
const OPEN_HI = 1.6; // the same ratio at which open reads 1; a flat hand sits near 1.75
const POINT_OUT = 1.6; // index tip reach over its knuckle's reach, above which the finger is out
const POINT_IN = 1.3; // the same ratio for the other three, below which they are curled
const FINGER_OUT = 1.45; // tip reach over knuckle reach above which a finger counts as raised: between curled and straight
const SMOOTH_S = 0.12; // time constant of every smoothed value
const WIND_RISE_S = 0.2; // a pointing finger reaches full strength in this long
const DROPOUT_S = 0.25; // a hand gone for less than this is still counted
const FOCAL = 2.2; // camera focal length in half-heights (about 49 degrees tall); a guess, sets how fast depth grows
const REF_SIZE = 0.33; // hand size that reads depth 0: an adult hand about two feet from the camera
const DEPTH_MAX = 1.5; // how far, in mirror units, apparent size may place a hand in front of or behind depth 0

const SIDES = ["left", "right"] as const;

const clamp01 = (v: number) => Math.min(1, Math.max(0, v));
const turn = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const gap = (a: Vec3, b: Vec3) => Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
const at = (p: Float32Array, i: number): Vec3 => [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]];

/** MediaPipe's normalized landmarks (x right, y down, 0..1, z toward the camera negative, in
 *  units of image width) to mirror space as types.ts defines it. */
export function toMirror(landmarks: { x: number; y: number; z: number }[], aspect: number): Float32Array {
  const out = new Float32Array(landmarks.length * 3);
  landmarks.forEach((l, i) => {
    // the image is 2 * aspect wide in mirror units, so z takes the same factor as x
    out.set([(1 - 2 * l.x) * aspect, 1 - 2 * l.y, -2 * l.z * aspect], i * 3);
  });
  return out;
}

/** Moves a hand along z, in place, to the depth its apparent size implies. MediaPipe gives each
 *  hand's z from its own wrist, so without this two hands always sit at one depth. */
export function placeDepth(points: Float32Array): Float32Array {
  const size = gap(at(points, 0), at(points, 9));
  if (size <= 0) return points;
  // a hand read very small would otherwise be thrown far behind the scene
  const z = Math.max(-DEPTH_MAX, Math.min(DEPTH_MAX, FOCAL * (1 - REF_SIZE / size)));
  for (let i = 0; i < HAND_POINTS; i++) points[i * 3 + 2] += z;
  return points;
}

/** Build a HandPose from 21 mirror-space landmarks (x,y,z each). */
export function readHand(points: Float32Array, side: "left" | "right"): HandPose {
  const wrist = at(points, 0);
  const reach = (i: number) => gap(wrist, at(points, i));
  const size = reach(9);
  const spread = TIPS.reduce((sum, i) => sum + reach(i), 0) / (TIPS.length * (size || 1));
  const out = (k: number) => reach(TIPS[k]) / (reach(KNUCKLES[k]) || 1);
  const palm: Vec3 = [0, 0, 0];
  for (const i of [0, ...KNUCKLES]) for (let c = 0; c < 3; c++) palm[c] += points[i * 3 + c] / 5;
  // across the knuckles and up the palm: their cross product stands on the palm
  const a = at(points, 5), b = at(points, 17);
  const across: Vec3 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
  const up: Vec3 = [(a[0] + b[0]) / 2 - wrist[0], (a[1] + b[1]) / 2 - wrist[1], (a[2] + b[2]) / 2 - wrist[2]];
  const n: Vec3 = [across[1] * up[2] - across[2] * up[1], across[2] * up[0] - across[0] * up[2], across[0] * up[1] - across[1] * up[0]];
  const len = Math.hypot(n[0], n[1], n[2]) || 1;
  return {
    points,
    open: clamp01((spread - OPEN_LO) / (OPEN_HI - OPEN_LO)),
    pointing: out(0) > POINT_OUT && [1, 2, 3].every((k) => out(k) < POINT_IN),
    palm,
    size,
    side,
    pinch: gap(at(points, 4), at(points, 8)) / (size || 1),
    fingers: [out(0) > FINGER_OUT, out(1) > FINGER_OUT, out(2) > FINGER_OUT, out(3) > FINGER_OUT],
    normal: [n[0] / len, n[1] / len, n[2] / len],
  };
}

type Grab = {
  a: Vec3; // last palms, in the order the grab started with
  b: Vec3;
  span: number; // palm distance when the second hand appeared
  flip: 1 | -1; // -1 once the line has swung past edge-on to the camera
  rollAt: number; // last angles of the line, to measure each frame's turn from
  yawAt: number;
  roll: number; // unwrapped turn since the grab began, before smoothing
  yaw: number;
  hold: { scale: number; roll: number; yaw: number };
};

export type GestureState = {
  hands: HandPose[]; // the last hands counted, kept through a dropout
  missing: number; // seconds the camera has shown fewer hands than that
  gather: number | null; // null until a hand has set it once
  wind: { left: number; right: number };
  grab: Grab | null;
};

export function createGestures(): GestureState {
  return { hands: [], missing: 0, gather: null, wind: { left: 0, right: 0 }, grab: null };
}

/** The line's angle in the image, and its lean out of it (right-handed about +z and +y). */
function angles(a: Vec3, b: Vec3, flip: number): [number, number] {
  const [dx, dy, dz] = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
  return [Math.atan2(flip * dy, flip * dx), Math.atan2(-dz, flip * Math.hypot(dx, dy))];
}

function stepGrab(g: Grab | null, p: Vec3, q: Vec3, k: number): Grab {
  if (!g) {
    const [a, b] = p[0] <= q[0] ? [p, q] : [q, p];
    const [rollAt, yawAt] = angles(a, b, 1);
    return { a, b, span: gap(a, b), flip: 1, rollAt, yawAt, roll: 0, yaw: 0, hold: { scale: 1, roll: 0, yaw: 0 } };
  }
  // hands arrive in no fixed order: keep each palm paired with the one it was nearest
  const [a, b] = gap(p, g.a) + gap(q, g.b) <= gap(q, g.a) + gap(p, g.b) ? [p, q] : [q, p];
  // a half-turn jump in the image is the line passing edge-on, which is yaw: without the flip
  // a yaw past 90 degrees would read as a sudden roll of 180
  if (Math.abs(turn(angles(a, b, g.flip)[0] - g.rollAt)) > Math.PI / 2) g.flip = g.flip === 1 ? -1 : 1;
  const [rollAt, yawAt] = angles(a, b, g.flip);
  g.roll += turn(rollAt - g.rollAt);
  g.yaw += turn(yawAt - g.yawAt);
  [g.a, g.b, g.rollAt, g.yawAt] = [a, b, rollAt, yawAt];
  const scale = g.span > 0 ? gap(a, b) / g.span : 1;
  g.hold.scale += (scale - g.hold.scale) * k;
  g.hold.roll += (g.roll - g.hold.roll) * k;
  g.hold.yaw += (g.yaw - g.hold.yaw) * k;
  return g;
}

/** Fold one frame into the state and return what the hands ask for. dt in seconds. */
export function stepGestures(s: GestureState, f: Frame, dt: number): Controls {
  const fewer = f.hands.length < s.hands.length;
  s.missing = fewer ? s.missing + dt : 0;
  if (!fewer || s.missing >= DROPOUT_S) {
    s.hands = f.hands.slice(0, 2);
    s.missing = 0;
  }
  const hands = s.hands;
  const k = 1 - Math.exp(-dt / SMOOTH_S);

  for (const side of SIDES) {
    const out = hands.some((h) => h.side === side && h.pointing);
    s.wind[side] = out ? Math.min(1, s.wind[side] + dt / WIND_RISE_S) : 0;
  }
  const wind = hands.filter((h) => h.pointing).map((h) => ({ at: at(h.points, 8), strength: s.wind[h.side] }));

  s.grab = hands.length === 2 ? stepGrab(s.grab, hands[0].palm, hands[1].palm, k) : null;

  let gather: number | null = null;
  if (hands.length === 1 && !hands[0].pointing) {
    const want = 1 - hands[0].open;
    s.gather = s.gather === null ? want : s.gather + (want - s.gather) * k;
    gather = s.gather;
  }
  return { present: hands.length > 0, gather, wind, hold: s.grab ? { ...s.grab.hold } : null };
}
