import type { PlatformId } from "@/types/clipper";

export interface PlatformDetection {
  platform: PlatformId;
  label: string;
  badgeColor: string;
  isStream: boolean;
  videoId: string | null;
  normalizedUrl: string;
  valid: boolean;
}

export const SUPPORTED_PLATFORMS: Array<{
  id: PlatformId;
  name: string;
  shortName: string;
  supportsStreams?: boolean;
}> = [
  { id: "youtube", name: "YouTube", shortName: "YouTube", supportsStreams: true },
  { id: "youtube_live", name: "YouTube Live", shortName: "YT Live", supportsStreams: true },
  { id: "twitch", name: "Twitch VOD & Clips", shortName: "Twitch", supportsStreams: true },
  { id: "kick", name: "Kick Streams", shortName: "Kick", supportsStreams: true },
  { id: "drive", name: "Google Drive", shortName: "Drive" },
  { id: "vimeo", name: "Vimeo", shortName: "Vimeo" },
  { id: "zoom", name: "Zoom Cloud", shortName: "Zoom" },
  { id: "rumble", name: "Rumble", shortName: "Rumble", supportsStreams: true },
  { id: "facebook", name: "Facebook Video", shortName: "Facebook" },
  { id: "linkedin", name: "LinkedIn", shortName: "LinkedIn" },
  { id: "twitter", name: "X / Twitter", shortName: "X" },
  { id: "loom", name: "Loom", shortName: "Loom" },
  { id: "riverside", name: "Riverside", shortName: "Riverside" },
  { id: "streamyard", name: "StreamYard", shortName: "StreamYard" },
];

export function extractYouTubeVideoId(rawUrl: string): string | null {
  try {
    const url = new URL(rawUrl);
    const host = url.hostname.toLowerCase();
    if (host.includes("youtu.be")) {
      const id = url.pathname.replace(/^\//, "").split("/")[0];
      return id || null;
    }
    if (host.includes("youtube.com")) {
      const vParam = url.searchParams.get("v");
      if (vParam) return vParam;
      const match = url.pathname.match(/\/(?:live|shorts|embed|v)\/([A-Za-z0-9_-]{6,})/);
      if (match) return match[1];
    }
    return null;
  } catch {
    return null;
  }
}

export function detectPlatformFromUrl(input: string): PlatformDetection {
  const trimmed = input.trim();
  if (!trimmed) {
    return {
      platform: "unknown",
      label: "Paste any video or stream link",
      badgeColor: "#71717a",
      isStream: false,
      videoId: null,
      normalizedUrl: "",
      valid: false,
    };
  }

  let candidate = trimmed;
  if (!/^https?:\/\//i.test(candidate)) {
    candidate = `https://${candidate}`;
  }

  try {
    const url = new URL(candidate);
    const host = url.hostname.toLowerCase();
    const path = url.pathname.toLowerCase();

    if (host.includes("youtube.com") || host.includes("youtu.be")) {
      const videoId = extractYouTubeVideoId(candidate);
      const isLive = path.includes("/live") || url.searchParams.has("live");
      return {
        platform: isLive ? "youtube_live" : "youtube",
        label: isLive ? "YouTube Live Stream" : "YouTube Video / VOD",
        badgeColor: "#EF4444",
        isStream: isLive,
        videoId,
        normalizedUrl: url.toString(),
        valid: Boolean(videoId) || path.includes("/@") || path.includes("/channel/"),
      };
    }

    if (host.includes("twitch.tv")) {
      const isVod = path.includes("/videos/") || path.includes("/clip/");
      return {
        platform: "twitch",
        label: isVod ? "Twitch VOD / Clip" : "Twitch Stream",
        badgeColor: "#9146FF",
        isStream: true,
        videoId: path.split("/").filter(Boolean).pop() ?? null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("kick.com")) {
      return {
        platform: "kick",
        label: "Kick Stream / VOD",
        badgeColor: "#53FC18",
        isStream: true,
        videoId: path.split("/").filter(Boolean).pop() ?? null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("drive.google.com")) {
      return {
        platform: "drive",
        label: "Google Drive Video",
        badgeColor: "#3B82F6",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("vimeo.com")) {
      return {
        platform: "vimeo",
        label: "Vimeo Video",
        badgeColor: "#06B6D4",
        isStream: false,
        videoId: path.split("/").filter(Boolean)[0] ?? null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("zoom.us")) {
      return {
        platform: "zoom",
        label: "Zoom Cloud Recording",
        badgeColor: "#2563EB",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("rumble.com")) {
      return {
        platform: "rumble",
        label: "Rumble Video / Stream",
        badgeColor: "#85C742",
        isStream: true,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("loom.com")) {
      return {
        platform: "loom",
        label: "Loom Recording",
        badgeColor: "#625DF5",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("riverside.fm")) {
      return {
        platform: "riverside",
        label: "Riverside Studio",
        badgeColor: "#A855F7",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("streamyard.com")) {
      return {
        platform: "streamyard",
        label: "StreamYard Broadcast",
        badgeColor: "#38BDF8",
        isStream: true,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("twitter.com") || host.includes("x.com")) {
      return {
        platform: "twitter",
        label: "X / Twitter Video",
        badgeColor: "#E4E4E7",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("facebook.com") || host.includes("fb.watch")) {
      return {
        platform: "facebook",
        label: "Facebook Video / Live",
        badgeColor: "#1877F2",
        isStream: true,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("linkedin.com")) {
      return {
        platform: "linkedin",
        label: "LinkedIn Video",
        badgeColor: "#0A66C2",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("tiktok.com")) {
      return {
        platform: "tiktok",
        label: "TikTok Video",
        badgeColor: "#EC4899",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    if (host.includes("instagram.com")) {
      return {
        platform: "instagram",
        label: "Instagram Reel / Video",
        badgeColor: "#F43F5E",
        isStream: false,
        videoId: null,
        normalizedUrl: url.toString(),
        valid: true,
      };
    }

    return {
      platform: "unknown",
      label: host.replace(/^www\./, ""),
      badgeColor: "#A1A1AA",
      isStream: false,
      videoId: null,
      normalizedUrl: url.toString(),
      valid: host.includes("."),
    };
  } catch {
    return {
      platform: "unknown",
      label: "Invalid URL",
      badgeColor: "#71717a",
      isStream: false,
      videoId: null,
      normalizedUrl: trimmed,
      valid: false,
    };
  }
}

export function formatDuration(totalSec: number): string {
  const safe = Math.max(0, Math.floor(totalSec));
  const h = Math.floor(safe / 3600);
  const m = Math.floor((safe % 3600) / 60);
  const s = safe % 60;
  if (h > 0) {
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }
  return `${m}:${String(s).padStart(2, "0")}`;
}
