import { useEffect, useRef, useState } from "react";
import type { ThemePost } from "../api/themes";
import { mediaUrl } from "../api/themes";

export function poster(key: string, post: ThemePost): string | undefined {
  if (post.frames) return mediaUrl(key, "f-0.jpg");
  if (post.slides) return mediaUrl(key, "slide-1.webp");
  return undefined;
}

/** One post: a still at rest, a muted loop on hover; `live` plays it with sound and controls. */
export function PostMedia({
  id,
  post,
  live = false,
  className = "",
}: {
  id: string;
  post: ThemePost;
  live?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const [broken, setBroken] = useState(false);
  const [slide, setSlide] = useState(1);
  const [hover, setHover] = useState(false);
  // Carousels with videos in them keep gaps in their slide numbers; frames cover those.
  const [gaps, setGaps] = useState(false);
  const slides = gaps ? 0 : post.slides;
  const still = poster(id, post);

  // The video exists only while it plays. A paused one keeps its download's connection
  // open, and a browser has six per site: a few hovered tiles would starve every request.
  const playing = Boolean(post.video) && !broken && (hover || live);
  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    void v.play().catch(() => undefined);
    return () => {
      v.pause();
      v.removeAttribute("src");
      v.load();
    };
  }, [playing]);
  useEffect(() => {
    if (ref.current) ref.current.muted = !live;
  }, [live, playing]);

  // Photo posts, and videos the browser cannot decode, step through their stills instead.
  const steps = post.video && !broken ? 0 : slides || post.frames;
  useEffect(() => {
    if (!(hover || live) || steps < 2) return;
    const t = window.setInterval(() => setSlide((s) => (s % steps) + 1), 900);
    return () => window.clearInterval(t);
  }, [hover, live, steps]);

  const box = `block h-full w-full bg-bg2 object-cover ${className}`;
  const src = slides
    ? mediaUrl(id, `slide-${slide}.webp`)
    : post.frames
      ? mediaUrl(id, `f-${(slide - 1) % post.frames}.jpg`)
      : undefined;
  return (
    <span
      className="block h-full w-full"
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
    >
      {playing && post.video ? (
        <video
          ref={ref}
          className={box}
          src={mediaUrl(id, post.video)}
          poster={still}
          muted
          loop
          playsInline
          controls={live}
          onError={() => setBroken(true)}
        />
      ) : src ? (
        <img
          className={box}
          src={src}
          alt=""
          loading="lazy"
          onError={() => slides && post.frames && setGaps(true)}
        />
      ) : (
        <div className={`${box} grid place-items-center text-xs text-mute`}>no media</div>
      )}
    </span>
  );
}
