/* Reaching into the sphere: the post under the hand or the pointer stands out; a pinch pulls it
   out with its nearest posts on a string; a fist scoops a handful to toss to one side or the other. */

import { Vector3 } from "three";
import type { Card, Cards } from "./cards";
import type { HandPose } from "./types";

const NEAR = Math.cos((7 * Math.PI) / 180); // a post counts as under the hand within this angle
const SCOOP = Math.cos((24 * Math.PI) / 180); // a fist takes posts within this angle
const HANDFUL = 16; // posts a fist takes at most
const STRAND = 8; // nearest posts that follow a pulled one
const PINCH: [number, number] = [0.3, 0.5]; // thumb-to-index gap, over hand size, that starts and ends a pinch
const FIST = 0.2; // openness under which a hand with no finger out is a fist
const LET = 0.55; // openness over which a fist has let go
const SIDE = 0.4; // how far to one side, as a share of the camera's half width, a toss counts
const PULL = 2.2; // how much of a pull a hand's growth in the camera gives: 1.45x its size is a full pull
const OPEN_AT = 0.5; // a pull past this opens the post when the pinch lets go
const FLIGHT = 450; // ms a tossed handful flies before it goes home

export type View = {
  right: Vector3;
  up: Vector3;
  backward: Vector3;
  eye: Vector3;
  /** Tangent of half the view's height, the eye's distance, the view's width over height. */
  tan: number;
  r: number;
  aspect: number;
  /** Mirror space's half height in sphere radii. */
  half: number;
  /** Where an opened picture stands, and how tall. */
  card: Vector3;
  tall: number;
};

export type Verdict = "yes" | "no";

export type Reach = {
  /** Returns where on the sphere the lens is, or null. */
  step(view: View, hand: HandPose | null, other: HandPose | null, pointer: [number, number] | null, calm: boolean, camAspect: number): Vector3 | null;
  /** A click: opens the post under the pointer or sends the opened one back. True when it did either. */
  tap(): boolean;
  open(post: number | null): void;
  setKin(kin: (post: number) => number[]): void;
  /** Send everything home. */
  reset(): void;
  dispose(): void;
  readonly opened: number;
};

export function createReach(
  cards: Cards,
  seats: Float32Array,
  n: number,
  aspect: (post: number) => number,
  cb: {
    onOpen(post: number | null): void;
    onScoop(posts: number[] | null): void;
    onZone(zone: Verdict | null): void;
    onToss(posts: number[], verdict: Verdict): void;
  },
): Reach {
  let kin: (post: number) => number[] = () => [];
  let hover = -1; // the post standing out under the hand
  let grabbed = -1;
  let grabSize = 1; // the hand's size when it took hold
  let pull = 0;
  let strand: number[] = [];
  let scooped: number[] = [];
  let zone: Verdict | null = null;
  let opened = -1;
  let pinching = false;
  let armed = true; // the hand has been open since its last fist
  let disposed = false;
  let hx = 0, hy = 0; // the hand's place in the mirror
  const sphere = new Vector3(), hit = new Vector3(), dir = new Vector3(), to = new Vector3(), step = new Vector3();

  // where a ray from the eye through a place on the screen first meets the sphere
  const onSphere = (v: View, nx: number, ny: number): Vector3 | null => {
    dir.copy(v.backward).multiplyScalar(-1).addScaledVector(v.right, nx * v.tan * v.aspect).addScaledVector(v.up, ny * v.tan).normalize();
    const b = v.eye.dot(dir), c = v.eye.lengthSq() - 1, disc = b * b - c;
    if (disc < 0) return null;
    return sphere.copy(v.eye).addScaledVector(dir, -b - Math.sqrt(disc));
  };

  const nearest = (p: Vector3, count: number, within: number): number[] => {
    const found: [number, number][] = [];
    for (let i = 0; i < n; i++) {
      const d = seats[i * 4] * p.x + seats[i * 4 + 1] * p.y + seats[i * 4 + 2] * p.z;
      if (d > within) found.push([d, i]);
    }
    return found.sort((a, b) => b[0] - a[0]).slice(0, count).map((f) => f[1]);
  };

  // a hand's place, brought `near` toward the eye along its line of sight so it stays under the hand on screen
  const world = (v: View, x: number, y: number, near: number, out: Vector3) => {
    // never nearer than a short way in front of the eye, however far the view has come in
    near = Math.min(near, v.r - 0.4);
    const k = ((v.r - near) / v.r) * v.half;
    return out.set(0, 0, 0).addScaledVector(v.right, x * k).addScaledVector(v.up, y * k).addScaledVector(v.backward, near);
  };

  const letHover = () => {
    if (hover >= 0 && hover !== grabbed && hover !== opened) cards.drop(hover);
    hover = -1;
  };

  const close = () => {
    if (opened < 0) return;
    cards.drop(opened);
    opened = -1;
  };

  const release = () => {
    for (const p of strand) cards.drop(p);
    strand = [];
    if (grabbed >= 0 && grabbed !== opened) cards.drop(grabbed);
    grabbed = -1;
    pull = 0;
  };

  const spill = (verdict: Verdict | null, v: View | null) => {
    const posts = scooped;
    scooped = [];
    if (zone !== null) { zone = null; cb.onZone(null); }
    cb.onScoop(null);
    if (!verdict || !v) return posts.forEach((p) => cards.drop(p));
    cb.onToss(posts, verdict);
    for (const p of posts) {
      const c = cards.lift(p);
      if (c) c.to.addScaledVector(v.right, (verdict === "yes" ? 1 : -1) * 3.2);
    }
    // a post taken up again while it flew is no longer this toss's to send home
    const mine = (p: number) => p !== opened && p !== hover && p !== grabbed && !scooped.includes(p) && !strand.includes(p);
    window.setTimeout(() => { if (!disposed) posts.filter(mine).forEach((p) => cards.drop(p)); }, FLIGHT);
  };

  const place = (c: Card | null, where: Vector3, size: number) => {
    if (!c) return;
    c.to.copy(where);
    c.size = size;
  };

  return {
    get opened() { return opened; },
    setKin(k) { kin = k; },
    open(post) {
      if (post === opened) return;
      close();
      if (post === null || !cards.lift(post)) return;
      opened = post;
    },
    tap() {
      if (opened >= 0) { cb.onOpen(null); return true; }
      if (hover < 0) return false;
      cb.onOpen(hover);
      return true;
    },
    dispose() { disposed = true; },
    reset() {
      letHover();
      release();
      if (scooped.length) spill(null, null);
      if (opened >= 0) cb.onOpen(null);
      close();
      pinching = false;
      armed = true;
    },
    step(v, hand, other, pointer, calm, camAspect) {
      if (opened >= 0) {
        // height is size over the root of the aspect: solve for the size that stands `tall`
        const ar = Math.min(1.9, Math.max(0.5, aspect(opened)));
        place(cards.lift(opened), v.card, (v.tall / Math.max(1, ar)) * Math.sqrt(ar));
      }
      if (!hand) {
        // a hand lost mid-hold lets go of what it held
        if (grabbed >= 0) release();
        if (scooped.length) spill(null, v);
        pinching = false;
        armed = true;
      }

      // the thumb and index meet while the other fingers stay out; a fist is not a pinch
      const out = hand ? hand.fingers.filter(Boolean).length : 0;
      const spare = hand ? hand.fingers.slice(1).filter(Boolean).length : 0;
      const was = pinching;
      pinching = !!hand && spare >= 2 && hand.pinch < (was ? PINCH[1] : PINCH[0]);
      const fist = !!hand && out === 0 && hand.open < FIST;
      if (hand && hand.open > LET) armed = true;

      // the pinch point leads a pinching hand, the palm any other; the pointer stands in when there is no hand
      let cur: [number, number] | null = null;
      if (hand) {
        const p = hand.points;
        const [x, y] = scooped.length || fist ? hand.palm : [(p[12] + p[24]) / 2, (p[13] + p[25]) / 2];
        cur = [(x * v.half) / (v.tan * v.r * v.aspect), (y * v.half) / (v.tan * v.r)];
        hx = x;
        hy = y;
      } else if (pointer) cur = pointer;
      const spot = cur && calm && opened < 0 ? onSphere(v, cur[0], cur[1]) : null;

      if (grabbed >= 0 && hand) {
        if (!pinching) {
          const post = grabbed, far = pull > OPEN_AT;
          release();
          if (far) cb.onOpen(post);
        } else {
          pull = Math.min(1, Math.max(0, (hand.size / grabSize - 1) * PULL));
          world(v, hx, hy, 1.05 + 0.7 * pull, to);
          place(cards.lift(grabbed), to, 0.32 + 0.45 * pull);
          let prev: Card | null = cards.lift(grabbed);
          if (other) world(v, other.palm[0], other.palm[1], 1.05, step);
          strand.forEach((post, k) => {
            const c = cards.lift(post);
            if (!c || !prev) return;
            if (other) {
              // a second hand lays the strand out between the two
              place(c, hit.copy(to).lerp(step, (k + 1) / strand.length), 0.26);
            } else {
              // each bead hangs off the one before it, back toward where the first came from
              dir.set(seats[grabbed * 4], seats[grabbed * 4 + 1], seats[grabbed * 4 + 2]).sub(to).normalize();
              place(c, hit.copy(prev.at).addScaledVector(dir, 0.19), 0.19 - k * 0.008);
            }
            prev = c;
          });
        }
      } else if (scooped.length && hand) {
        const side = hand.palm[0] / camAspect;
        const now: Verdict | null = side > SIDE ? "yes" : side < -SIDE ? "no" : null;
        if (now !== zone) { zone = now; cb.onZone(zone); }
        if (hand.open > LET) spill(zone, v);
        else {
          world(v, hx, hy, 1.1, to);
          scooped.forEach((post, k) => {
            const a = k * 2.39996, rad = 0.075 * Math.sqrt(k);
            place(cards.lift(post), hit.copy(to).addScaledVector(v.right, Math.cos(a) * rad).addScaledVector(v.up, Math.sin(a) * rad), 0.15);
          });
        }
      } else if (hand && pinching && !was) {
        if (opened >= 0) cb.onOpen(null);
        else if (hover >= 0) {
          grabbed = hover;
          grabSize = hand.size;
          strand = kin(grabbed).filter((p) => p !== grabbed && !cards.has(p)).slice(0, STRAND);
        }
      } else if (hand && fist && armed && spot) {
        armed = false;
        letHover();
        scooped = nearest(spot, HANDFUL, SCOOP).filter((p) => cards.lift(p));
        cb.onScoop(scooped.length ? scooped : null);
      } else if (grabbed < 0 && !scooped.length) {
        // nothing held: the post under the hand stands out as its true picture
        const under = spot ? (nearest(spot, 1, NEAR)[0] ?? -1) : -1;
        if (under !== hover) {
          letHover();
          hover = under;
        }
        if (hover >= 0) {
          to.set(seats[hover * 4], seats[hover * 4 + 1], seats[hover * 4 + 2]).multiplyScalar(1.17);
          place(cards.lift(hover), to, 0.19);
        }
      }
      if (hover >= 0 && !spot && grabbed !== hover) letHover();
      return spot ? step.copy(spot) : null;
    },
  };
}
