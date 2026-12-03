/**
 * Canonical link for a single video or article, or null when the page is not one.
 * Mirrors canonical_url in ytk/reels.py so the hub's queue dedupe matches.
 * @param {string} url
 * @returns {string | null}
 */
export function normalizeVideoUrl(url) {
  let u;
  try {
    u = new URL(url);
  } catch {
    return null;
  }
  if (u.protocol !== "http:" && u.protocol !== "https:") return null;
  const host = u.hostname.toLowerCase().replace(/^(www|m)\./, "");
  const parts = u.pathname.split("/").filter(Boolean);

  if (host === "tiktok.com" || host === "vm.tiktok.com") {
    // Short links are kept as-is (host included): the hub resolves them.
    if (host === "vm.tiktok.com") {
      return parts[0] ? `https://vm.tiktok.com/${parts[0]}` : null;
    }
    if (parts[0] === "t" && parts[1]) return `https://${u.hostname}/t/${parts[1]}`;
    if (parts[0]?.startsWith("@") && parts[0].length > 1 && parts[1] === "video" && parts[2]) {
      return `https://www.tiktok.com/${parts[0]}/video/${parts[2]}`;
    }
    return null;
  }

  if (host === "instagram.com") {
    const kind = parts[0] === "reels" ? "reel" : parts[0];
    if ((kind === "reel" || kind === "p") && parts[1]) {
      return `https://www.instagram.com/${kind}/${parts[1]}`;
    }
    return null;
  }

  if (host === "youtu.be") {
    return parts[0] ? watchUrl(parts[0]) : null;
  }
  if (host === "youtube.com" || host === "music.youtube.com") {
    if (parts[0] === "watch") {
      const v = u.searchParams.get("v");
      return v ? watchUrl(v) : null;
    }
    if (parts[0] === "shorts" && parts[1]) return watchUrl(parts[1]);
    return null;
  }

  u.hash = "";
  return u.href;
}

/** @param {string} id */
function watchUrl(id) {
  return `https://www.youtube.com/watch?v=${id}`;
}
