/** Mirror space: what the camera sees, as a mirror shows it. x runs left to right over
 *  -aspect..aspect (aspect = video width / height), y runs bottom to top over -1..1, and z
 *  grows toward the viewer in the same unit as x. */
export type Vec3 = [number, number, number];

export const HAND_POINTS = 21;
export const FACE_POINTS = 478;

export type HandPose = {
  /** 21 landmarks, x y z each, in mirror space. */
  points: Float32Array;
  /** 0 is a closed fist, 1 a flat open hand. */
  open: number;
  /** The index finger is out and the other three are curled. */
  pointing: boolean;
  /** The middle of the palm, in mirror space. */
  palm: Vec3;
  /** Wrist to the base of the middle finger, in mirror space units. */
  size: number;
  /** Which of the person's hands this is. */
  side: "left" | "right";
  /** Thumb tip to index tip, over the hand's size: near 0 when they touch. */
  pinch: number;
  /** Which of index, middle, ring and little finger are out. */
  fingers: [boolean, boolean, boolean, boolean];
  /** The way the palm faces, a unit vector in mirror space; its sign depends on which hand it is. */
  normal: Vec3;
};

/** What a hand does to the cloud: each mode gives the same few gestures a different meaning. */
export type Mode = "gather" | "reach" | "fingers" | "slice" | "mirror";

export type Frame = {
  /** Seconds, from performance.now(). */
  t: number;
  /** Camera width over height. */
  aspect: number;
  /** At most two, in no fixed order. */
  hands: HandPose[];
  /** 478 landmarks in mirror space, when a face is read and in view. */
  face: Float32Array | null;
};

/** What the hands ask of the scene, after smoothing. */
export type Controls = {
  /** Whether any hand is in view. */
  present: boolean;
  /** 0 leaves the points in the cloud, 1 gathers them into the thing; null leaves it as it is. */
  gather: number | null;
  /** Fingertips that stir the points: mirror-space place and a strength 0..1. At most two. */
  wind: { at: Vec3; strength: number }[];
  /** Two hands hold the thing: its size against when they took hold, and its turn in radians
   *  about the line of sight and about the vertical. Null with fewer than two hands. */
  hold: { scale: number; roll: number; yaw: number } | null;
};
