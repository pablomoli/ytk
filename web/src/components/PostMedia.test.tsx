import { fireEvent, render } from "@testing-library/react";
import { expect, test } from "vitest";
import type { ThemePost } from "../api/themes";
import { PostMedia } from "./PostMedia";

const post: ThemePost = { label: "a", source: "tiktok", url: "", video: "video.mp4", slides: 0, frames: 3 };

test("a video post is a still until hovered, and gives its download back on leave", () => {
  const { container } = render(<PostMedia id="0011de72fea6" post={post} />);
  const tile = container.firstElementChild as HTMLElement;
  expect(container.querySelector("video")).toBeNull();
  expect(container.querySelector("img")?.getAttribute("src")).toContain("f-0.jpg");

  fireEvent.mouseEnter(tile);
  const video = container.querySelector("video") as HTMLVideoElement;
  expect(video.getAttribute("src")).toContain("video.mp4");

  fireEvent.mouseLeave(tile);
  expect(container.querySelector("video")).toBeNull();
  expect(video.hasAttribute("src")).toBe(false);
});

test("live keeps the video with controls when the pointer is elsewhere", () => {
  const { container } = render(<PostMedia id="0011de72fea6" post={post} live />);
  expect(container.querySelector("video")?.controls).toBe(true);
});

test("a carousel whose slide is missing shows its frames instead", () => {
  const carousel: ThemePost = { ...post, video: null, slides: 7, frames: 6 };
  const { container } = render(<PostMedia id="0011de72fea6" post={carousel} />);
  const img = container.querySelector("img") as HTMLImageElement;
  expect(img.getAttribute("src")).toContain("slide-1.webp");
  fireEvent.error(img);
  expect(container.querySelector("img")?.getAttribute("src")).toContain("f-0.jpg");
});
