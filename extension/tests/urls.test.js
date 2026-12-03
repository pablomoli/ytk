import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeVideoUrl } from "../src/urls.js";

const rows = [
  ["https://www.tiktok.com/@deltatrendtrading/video/7391234567890?is_from_webapp=1&sender_device=pc", "https://www.tiktok.com/@deltatrendtrading/video/7391234567890"],
  ["https://m.tiktok.com/@a/video/1/", "https://www.tiktok.com/@a/video/1"],
  ["https://tiktok.com/@a/video/1#x", "https://www.tiktok.com/@a/video/1"],
  ["https://www.tiktok.com/foryou", null],
  ["https://www.tiktok.com/@deltatrendtrading", null],
  ["https://www.tiktok.com/following", null],
  ["https://www.tiktok.com/t/ZTfTENRCm/?x=1", "https://www.tiktok.com/t/ZTfTENRCm"],
  ["https://vm.tiktok.com/ZMabc/?x=1", "https://vm.tiktok.com/ZMabc"],
  ["https://www.instagram.com/reels/C9abc/?igsh=xyz", "https://www.instagram.com/reel/C9abc"],
  ["https://www.instagram.com/reel/C9abc/", "https://www.instagram.com/reel/C9abc"],
  ["https://www.instagram.com/p/C9abc/?igsh=1#x", "https://www.instagram.com/p/C9abc"],
  ["https://www.instagram.com/", null],
  ["https://www.instagram.com/someuser/", null],
  ["https://youtu.be/dQw4w9WgXcQ?t=42", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"],
  ["https://www.youtube.com/shorts/abc123DEF45", "https://www.youtube.com/watch?v=abc123DEF45"],
  ["https://www.youtube.com/watch?v=abc&list=PL1&t=9", "https://www.youtube.com/watch?v=abc"],
  ["https://m.youtube.com/watch?v=abc", "https://www.youtube.com/watch?v=abc"],
  ["https://www.youtube.com/feed/subscriptions", null],
  ["https://www.youtube.com/watch", null],
  ["https://example.com/post#section", "https://example.com/post"],
  ["not a url", null],
];

for (const [input, expected] of rows) {
  test(`${input} -> ${expected}`, () => {
    assert.equal(normalizeVideoUrl(input), expected);
  });
}
