/* Posts lifted off the sphere as true pictures: each chases a place it is given, facing the eye,
   and goes home when let go. The scene hides a lifted post's points while its card is out. */

import type { Camera, Scene } from "three";
import { LinearFilter, Mesh, MeshBasicMaterial, PlaneGeometry, SRGBColorSpace, Texture, Vector3, VideoTexture } from "three";

const POOL = 28; // cards that can be out at once: one in the hand, a strand, a handful
const KEEP = 96; // pictures kept ready; past this the oldest is let go
const CHASE = 9; // 1/s a card closes on its place
const HOME = 0.02; // sphere radii from its seat at which a returning card is put back

export type Card = {
  post: number;
  /** Where it is headed, and how large: its picture's area is `size` squared, in sphere radii. */
  to: Vector3;
  size: number;
  /** Where it is now. */
  readonly at: Vector3;
};

type Live = Card & { mesh: Mesh; at: Vector3; scale: number; aspect: number; leaving: boolean; sharp: string; fine: Texture | null };

export type Cards = {
  /** Take a post off the sphere; returns its card, or the one already out for it. Null when all are out. */
  lift(post: number): Card | null;
  /** Send a post's card home; it is put back when it arrives. */
  drop(post: number): void;
  has(post: number): boolean;
  /** Give a card a larger still, then its video if it has one. */
  sharpen(post: number, image: string | undefined, video: string | undefined): void;
  step(dt: number, camera: Camera): void;
  dispose(): void;
};

export function createCards(
  scene: Scene,
  seat: (post: number) => Vector3,
  aspect: (post: number) => number,
  tile: (post: number) => string,
  /** Called when a post leaves the sphere and when it is back. */
  onOut: (post: number, out: boolean) => void,
): Cards {
  const geo = new PlaneGeometry(1, 1);
  const free: Mesh[] = [];
  for (let i = 0; i < POOL; i++) {
    const m = new Mesh(geo, new MeshBasicMaterial({ transparent: true, opacity: 0, depthTest: false }));
    m.visible = false;
    m.renderOrder = 10; // over the points, whatever their depth
    scene.add(m);
    free.push(m);
  }
  const live = new Map<number, Live>();
  const stills = new Map<number, Texture>();
  let playing: { post: number; el: HTMLVideoElement; tex: VideoTexture } | null = null;
  let disposed = false;

  // a stopped video keeps its last frame until its card is home: emptied sooner, the card would go blank in flight
  const parked: { post: number; el: HTMLVideoElement; tex: VideoTexture }[] = [];
  const stopVideo = () => {
    if (!playing) return;
    playing.el.pause();
    parked.push(playing);
    playing = null;
  };
  const empty = (all: boolean) => {
    for (let k = parked.length - 1; k >= 0; k--) {
      const v = parked[k];
      if (!all && live.has(v.post)) continue;
      v.el.removeAttribute("src");
      v.el.load();
      v.tex.dispose();
      parked.splice(k, 1);
    }
  };

  const show = (c: Live, tex: Texture) => {
    const mat = c.mesh.material as MeshBasicMaterial;
    mat.map = tex;
    mat.needsUpdate = true;
  };

  const picture = async (url: string, half: boolean): Promise<Texture> => {
    const blob = await fetch(url).then((r) => (r.ok ? r.blob() : Promise.reject(new Error("no picture"))));
    const whole = await createImageBitmap(blob);
    // a tile carries the cover on its left half and the depth on its right
    const bmp = await createImageBitmap(whole, 0, 0, half ? whole.width / 2 : whole.width, whole.height, { imageOrientation: "flipY" });
    whole.close();
    const tex = new Texture(bmp);
    tex.colorSpace = SRGBColorSpace;
    tex.minFilter = tex.magFilter = LinearFilter;
    tex.generateMipmaps = false;
    tex.needsUpdate = true;
    return tex;
  };

  const still = (c: Live) => {
    const have = stills.get(c.post);
    if (have) return show(c, have);
    void picture(tile(c.post), true).then((tex) => {
      if (disposed) return tex.dispose();
      stills.set(c.post, tex);
      if (stills.size > KEEP) {
        const [old] = stills.keys();
        if (!live.has(old)) { stills.get(old)?.dispose(); stills.delete(old); }
      }
      // a larger picture already showing is kept; the tile fills in when there is none
      if (live.get(c.post) === c && !(c.mesh.material as MeshBasicMaterial).map) show(c, tex);
    }, () => undefined);
  };

  return {
    lift(post) {
      const have = live.get(post);
      if (have) { have.leaving = false; return have; }
      const mesh = free.pop();
      if (!mesh) return null;
      const home = seat(post);
      const ar = Math.min(1.9, Math.max(0.5, aspect(post)));
      const c: Live = {
        post, mesh, to: home.clone(), size: 0.06, at: home.clone(), scale: 0.05, aspect: ar, leaving: false, sharp: "", fine: null,
      };
      (mesh.material as MeshBasicMaterial).map = null;
      (mesh.material as MeshBasicMaterial).opacity = 0;
      mesh.visible = true;
      live.set(post, c);
      still(c);
      onOut(post, true);
      return c;
    },
    drop(post) {
      const c = live.get(post);
      if (!c) return;
      c.leaving = true;
      c.to.copy(seat(post));
      c.size = 0.05;
      if (playing?.post === post) stopVideo();
      // the larger picture is let go at once when the tile can stand in for it
      c.sharp = "";
      const have = stills.get(post);
      if (have && c.fine) { show(c, have); c.fine.dispose(); c.fine = null; }
    },
    has: (post) => live.has(post) && !live.get(post)!.leaving,
    sharpen(post, image, video) {
      const c = live.get(post);
      const asked = `${image} ${video}`;
      if (!c || c.sharp === asked) return;
      c.sharp = asked;
      const mat = c.mesh.material as MeshBasicMaterial;
      if (image) {
        void picture(image, false).then((tex) => {
          // too late when the card has left, was asked for something else, or its video already shows
          if (disposed || live.get(post) !== c || c.sharp !== asked || (playing?.post === post && mat.map === playing.tex)) return tex.dispose();
          c.fine?.dispose();
          c.fine = tex;
          show(c, tex);
        }, () => undefined);
      }
      if (!video || playing?.post === post) return;
      stopVideo();
      const el = document.createElement("video");
      el.muted = true;
      el.loop = true;
      el.playsInline = true;
      el.src = video;
      const tex = new VideoTexture(el);
      tex.colorSpace = SRGBColorSpace;
      playing = { post, el, tex };
      el.addEventListener("playing", () => { if (playing?.el === el && live.get(post) === c) show(c, tex); }, { once: true });
      void el.play().catch(() => undefined);
    },
    step(dt, camera) {
      empty(false);
      const k = 1 - Math.exp(-dt * CHASE);
      for (const c of live.values()) {
        c.at.lerp(c.to, k);
        c.scale += (c.size - c.scale) * k;
        const mat = c.mesh.material as MeshBasicMaterial;
        // no picture yet: stay unseen, so a blank card never shows
        mat.opacity += ((mat.map ? 1 : 0) - mat.opacity) * Math.min(1, dt * 8);
        c.mesh.position.copy(c.at);
        c.mesh.quaternion.copy(camera.quaternion);
        c.mesh.scale.set(c.scale * Math.sqrt(c.aspect), c.scale / Math.sqrt(c.aspect), 1);
        if (c.leaving && c.at.distanceTo(c.to) < HOME) {
          c.mesh.visible = false;
          c.fine?.dispose();
          free.push(c.mesh);
          live.delete(c.post);
          onOut(c.post, false);
        }
      }
    },
    dispose() {
      disposed = true;
      stopVideo();
      empty(true);
      for (const t of stills.values()) t.dispose();
      for (const c of live.values()) { c.fine?.dispose(); free.push(c.mesh); }
      for (const m of free) { scene.remove(m); (m.material as MeshBasicMaterial).dispose(); }
      geo.dispose();
    },
  };
}
