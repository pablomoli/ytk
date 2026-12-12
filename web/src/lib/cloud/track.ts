/* The camera and MediaPipe: one Frame per frame read, hands always, the face on request.
   Everything loads from the app's own server; the reading itself runs in a worker. */

import { FaceLandmarker } from "@mediapipe/tasks-vision";
import { placeDepth, readHand } from "./gestures";
import type { Frame } from "./types";

const MP = "/api/cloud/mp";
const MISSING = "are not on this machine yet: run scripts/fetch_mediapipe.py";

export type Ask =
  | { kind: "start" }
  | { kind: "frame"; bitmap: ImageBitmap; t: number; wantFace: boolean };
export type Reply =
  | { kind: "ready" }
  | { kind: "error"; message: string }
  | {
      kind: "result";
      t: number;
      aspect: number;
      hands: { points: Float32Array; side: "left" | "right" }[];
      face: Float32Array | null;
    };

export type Tracker = {
  /** Asks for the camera and loads the models; rejects with an Error whose message a person can read. */
  start(): Promise<void>;
  stop(): void;
  /** Whether faces are read too (costs time; off by default). */
  setFace(on: boolean): void;
  readonly running: boolean;
  /** The camera's picture while it runs, for drawing from. */
  readonly video: HTMLVideoElement | null;
};

const CONTOUR_WEIGHT = 12; // times the eyes, brows, lips and outline are listed, so they draw denser than the skin

/** Pairs of face landmarks points can hang between: the surface, then its features several times over. */
export function faceEdges(): Uint16Array {
  const pairs = (c: { start: number; end: number }[]) => c.flatMap((e) => [e.start, e.end]);
  const lines = pairs(FaceLandmarker.FACE_LANDMARKS_CONTOURS);
  return Uint16Array.from([
    ...pairs(FaceLandmarker.FACE_LANDMARKS_TESSELATION),
    ...Array.from({ length: CONTOUR_WEIGHT }, () => lines).flat(),
  ]);
}

async function need(file: string, what: string): Promise<void> {
  const ok = await fetch(`${MP}/${file}`, { method: "HEAD" }).then((r) => r.ok, () => false);
  if (!ok) throw new Error(`the ${what} ${MISSING}`);
}

async function openCamera(): Promise<MediaStream> {
  // mediaDevices only exists on localhost and https
  if (!navigator.mediaDevices?.getUserMedia) throw new Error("the camera needs the page opened at localhost");
  try {
    return await navigator.mediaDevices.getUserMedia({
      video: { width: 640, height: 480, facingMode: "user" },
      audio: false,
    });
  } catch (e) {
    const name = e instanceof DOMException ? e.name : "";
    if (name === "NotAllowedError" || name === "SecurityError") throw new Error("the camera was not allowed");
    throw new Error(`the camera could not be opened: ${e instanceof Error ? e.message : String(e)}`);
  }
}

export function createTracker(onFrame: (f: Frame) => void): Tracker {
  let run = 0; // bumped by every start and stop; an await that finds it changed gives up
  let running = false;
  let stream: MediaStream | null = null;
  let video: HTMLVideoElement | null = null;
  let worker: Worker | null = null;
  let faceOn = false;
  let raf = 0;
  let seen = -1; // video.currentTime of the last frame sent
  let busy = false; // one frame at a time: the next is sent when this one is answered

  const release = () => {
    run++;
    running = false;
    cancelAnimationFrame(raf);
    stream?.getTracks().forEach((t) => t.stop());
    if (video) video.srcObject = null;
    worker?.terminate();
    stream = video = worker = null;
    seen = -1;
    busy = false;
  };

  const tick = () => {
    raf = requestAnimationFrame(tick);
    if (busy || !video || !worker || video.readyState < 2 || video.currentTime === seen) return;
    seen = video.currentTime;
    busy = true;
    const mine = run, to = worker;
    createImageBitmap(video).then(
      (bitmap) => {
        if (mine !== run) return bitmap.close();
        to.postMessage({ kind: "frame", bitmap, t: performance.now(), wantFace: faceOn } satisfies Ask, [bitmap]);
      },
      () => { busy = false; },
    );
  };

  return {
    get running() { return running; },
    get video() { return running ? video : null; },
    async start() {
      if (running) return;
      release();
      const mine = run;
      try {
        await need("hand_landmarker.task", "hand models");
        const cam = await openCamera();
        if (mine !== run) return cam.getTracks().forEach((t) => t.stop());
        stream = cam;
        video = document.createElement("video");
        video.muted = true;
        video.playsInline = true;
        video.srcObject = cam;
        await video.play();
        if (mine !== run) return;
        const made = new Worker(new URL("./track.worker.ts", import.meta.url), { type: "module" });
        worker = made;
        await new Promise<void>((ready, fail) => {
          made.onerror = (e) => fail(new Error(e.message || "the hand reader could not start"));
          made.onmessage = ({ data }: MessageEvent<Reply>) => {
            if (data.kind === "ready") ready();
            else if (data.kind === "error") fail(new Error(data.message));
            else {
              busy = false;
              const hands = data.hands.map((h) => readHand(placeDepth(h.points), h.side));
              onFrame({ t: data.t / 1000, aspect: data.aspect, hands, face: faceOn ? data.face : null });
            }
          };
          made.postMessage({ kind: "start" } satisfies Ask);
        });
        if (mine !== run) return;
        running = true;
        raf = requestAnimationFrame(tick);
      } catch (e) {
        if (mine === run) release();
        throw e;
      }
    },
    stop: release,
    setFace(on) {
      if (!on) { faceOn = false; return; }
      const mine = run;
      // setFace has no way to reject; hands keep running without the face
      need("face_landmarker.task", "face model").then(
        () => { if (mine === run) faceOn = true; },
        (e: unknown) => console.warn(e instanceof Error ? e.message : e),
      );
    },
  };
}
