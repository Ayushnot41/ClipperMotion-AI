import { describe, expect, it, vi } from "vitest";
import { createClippingProject } from "@/lib/clip-api";
import {
  detectPlatformFromUrl,
  extractYouTubeVideoId,
  formatDuration,
} from "@/lib/platforms";
import { CAPTION_PRESETS, INITIAL_PROJECTS, INITIAL_TEMPLATES } from "@/lib/presets";

describe("platform URL detection", () => {
  it("detects YouTube standard and live stream links", () => {
    const yt = detectPlatformFromUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ");
    expect(yt.platform).toBe("youtube");
    expect(yt.valid).toBe(true);
    expect(yt.videoId).toBe("dQw4w9WgXcQ");

    const live = detectPlatformFromUrl("https://www.youtube.com/live/abc123456");
    expect(live.platform).toBe("youtube_live");
    expect(live.isStream).toBe(true);
    expect(live.videoId).toBe("abc123456");
  });

  it("extracts youtu.be short links", () => {
    expect(extractYouTubeVideoId("https://youtu.be/9bZkp7q19f0")).toBe(
      "9bZkp7q19f0"
    );
  });

  it("detects Twitch, Kick, Drive, Zoom, and Rumble", () => {
    expect(detectPlatformFromUrl("https://twitch.tv/videos/22910412").platform).toBe(
      "twitch"
    );
    expect(detectPlatformFromUrl("https://kick.com/xqc").platform).toBe("kick");
    expect(
      detectPlatformFromUrl("https://drive.google.com/file/d/123/view").platform
    ).toBe("drive");
    expect(detectPlatformFromUrl("https://zoom.us/rec/share/123").platform).toBe(
      "zoom"
    );
    expect(detectPlatformFromUrl("https://rumble.com/v1234-test").platform).toBe(
      "rumble"
    );
  });

  it("formats seconds into H:MM:SS or M:SS", () => {
    expect(formatDuration(45)).toBe("0:45");
    expect(formatDuration(3665)).toBe("1:01:05");
  });
});

describe("free & zero-watermark invariants", () => {
  it("enforces watermark=false across all initial clips and brand templates", () => {
    for (const p of INITIAL_PROJECTS) {
      for (const c of p.clips) {
        expect(c.watermark).toBe(false);
        expect(["1080p", "2k"]).toContain(c.exportQuality);
      }
    }
    for (const t of INITIAL_TEMPLATES) {
      expect(t.watermarkEnabled).toBe(false);
    }
  });

  it("includes core OpusClip caption presets", () => {
    const ids = CAPTION_PRESETS.map((p) => p.id);
    expect(ids).toContain("mozi");
    expect(ids).toContain("beasty");
    expect(ids).toContain("karaoke");
    expect(ids).toContain("pod_p");
    expect(ids).toContain("think_media");
  });

  it("generates 10 to 15 unique viral reels (12 default) from YouTube or livestream links", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockRejectedValue(new Error("Offline unit test isolation"));
    try {
      const basePayload = {
        sourceUrl: "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        platform: "youtube" as const,
        aiModel: "clip_anything" as const,
        prompt: "",
        clipLength: "30_60" as const,
        aspectRatio: "9:16" as const,
        layoutMode: "dual_screen" as const,
        exportQuality: "2k" as const,
        language: "English",
        captionPresetId: "mozi" as const,
        timeframeStartSec: 0,
        timeframeEndSec: 3600,
        removeSilence: true,
        autoCensorProfanity: false,
        autoBRoll: true,
        autoHook: true,
      };

      const { project: defaultProj } = await createClippingProject(basePayload);
      expect(defaultProj.clips.length).toBeGreaterThanOrEqual(10);
      expect(defaultProj.clips.length).toBeLessThanOrEqual(15);
      expect(defaultProj.clips.length).toBe(12);
      expect(new Set(defaultProj.clips.map((c) => c.title)).size).toBe(12);
      expect(defaultProj.clips.every((c) => c.watermark === false)).toBe(true);

      const { project: fifteenProj } = await createClippingProject({
        ...basePayload,
        targetClipCount: 15,
      });
      expect(fifteenProj.clips.length).toBe(15);
      expect(new Set(fifteenProj.clips.map((c) => c.title)).size).toBe(15);
    } finally {
      fetchSpy.mockRestore();
    }
  });
});
