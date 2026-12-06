import { useEffect, useRef, useState } from "react";
import type { ThemePost } from "../api/themes";
import { mediaUrl } from "../api/themes";

export function poster(key: string, post: ThemePost): string | undefined {
  if (post.frames) return mediaUrl(key, "f-0.jpg");
  if (post.slides) return mediaUrl(key, "slide-1.webp");
  return undefined;
}

/** One post: muted loop on hover; `live` plays it with sound and controls. */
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
  const still = poster(id, post);

  useEffect(() => {
    const v = ref.current;
    if (!v) return;
    v.muted = !live;
    if (live || hover) void v.play().catch(() => undefined);
    else v.pause();
  }, [live, hover]);

  // Photo posts, and videos the browser cannot decode, step through their stills instead.
  const steps = post.video && !broken ? 0 : post.slides || post.frames;
  useEffect(() => {
    if (!(hover || live) || steps < 2) return;
    const t = window.setInterval(() => setSlide((s) => (s % steps) + 1), 900);
    return () => window.clearInterval(t);
  }, [hover, live, steps]);

  const box = `block h-full w-full bg-bg2 object-cover ${className}`;
  const events = { onMouseEnter: () => setHover(true), onMouseLeave: () => setHover(false) };
  if (post.video && !broken) {
    return (
      <video
        ref={ref}
        className={box}
        src={mediaUrl(id, post.video)}
        poster={still}
        muted
        loop
        playsInline
        preload="none"
        controls={live}
        onError={() => setBroken(true)}
        {...events}
      />
    );
  }
  const src = post.slides
    ? mediaUrl(id, `slide-${slide}.webp`)
    : post.frames
      ? mediaUrl(id, `f-${(slide - 1) % post.frames}.jpg`)
      : undefined;
  return src ? (
    <img className={box} src={src} alt="" loading="lazy" {...events} />
  ) : (
    <div className={`${box} grid place-items-center text-xs text-mute`} {...events}>
      no media
    </div>
  );
}
