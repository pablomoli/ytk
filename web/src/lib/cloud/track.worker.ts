/* MediaPipe off the page's thread: a read takes long enough on a slow machine to stall drawing. */

import { FaceLandmarker, FilesetResolver, HandLandmarker } from "@mediapipe/tasks-vision";
import { toMirror } from "./gestures";
import type { Ask, Reply } from "./track";

const MP = "/api/cloud/mp"; // serves vision_wasm_internal.js and .wasm beside the models
const FACE_EVERY = 2; // the face is read on every second frame; the frames between repeat it

type Scope = {
  postMessage(m: Reply, transfer?: Transferable[]): void;
  onmessage: ((e: MessageEvent<Ask>) => void) | null;
  importScripts: (...urls: string[]) => void;
};
const scope = self as unknown as Scope;

// MediaPipe loads its wasm glue with importScripts, which a module worker refuses;
// the glue declares a global, so it has to run in the global scope
scope.importScripts = (...urls) => {
  for (const url of urls) {
    const req = new XMLHttpRequest();
    req.open("GET", url, false);
    req.send();
    if (req.status !== 200) throw new Error("the hand models are not on this machine yet: run scripts/fetch_mediapipe.py");
    // oxlint-disable-next-line no-eval
    (0, eval)(req.responseText);
  }
};

type Fileset = Awaited<ReturnType<typeof FilesetResolver.forVisionTasks>>;
let fileset: Fileset | null = null;
let hand: HandLandmarker | null = null;
let face: FaceLandmarker | null = null;
let faceLoading = false;
let facePoints: Float32Array | null = null;
let count = 0;

const say = (e: unknown) => (e instanceof Error ? e.message : String(e));

async function start() {
  fileset = await FilesetResolver.forVisionTasks(MP);
  hand = await HandLandmarker.createFromOptions(fileset, {
    baseOptions: { modelAssetPath: `${MP}/hand_landmarker.task`, delegate: "GPU" },
    runningMode: "VIDEO",
    numHands: 2,
  });
  scope.postMessage({ kind: "ready" });
}

async function loadFace() {
  if (face || faceLoading || !fileset) return;
  faceLoading = true;
  try {
    face = await FaceLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: `${MP}/face_landmarker.task`, delegate: "GPU" },
      runningMode: "VIDEO",
      numFaces: 1,
      outputFaceBlendshapes: false,
    });
  } catch (e) {
    console.warn(say(e));
  } finally {
    faceLoading = false;
  }
}

scope.onmessage = ({ data }) => {
  if (data.kind === "start") {
    start().catch((e: unknown) => scope.postMessage({ kind: "error", message: say(e) }));
    return;
  }
  const { bitmap, t, wantFace } = data;
  const aspect = bitmap.width / bitmap.height;
  let hands: Extract<Reply, { kind: "result" }>["hands"] = [];
  try {
    if (hand) {
      const res = hand.detectForVideo(bitmap, t);
      // the label is passed on as given; nothing downstream depends on which hand is which
      hands = res.landmarks.map((lm, i) => ({
        points: toMirror(lm, aspect),
        side: res.handedness[i]?.[0]?.categoryName === "Left" ? "left" : "right",
      }));
    }
    if (!wantFace) facePoints = null;
    else if (!face) void loadFace();
    else if (count++ % FACE_EVERY === 0) {
      const lm = face.detectForVideo(bitmap, t).faceLandmarks[0];
      facePoints = lm ? toMirror(lm, aspect) : null;
    }
  } finally {
    bitmap.close();
    // every frame is answered, or the page would wait on this one forever
    scope.postMessage({ kind: "result", t, aspect, hands, face: facePoints });
  }
};
