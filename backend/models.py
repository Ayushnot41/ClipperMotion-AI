"""Pydantic request/edit/export schemas matching frontend types."""
from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Ratio = Literal["9:16", "16:9", "1:1", "4:5"]
Quality = Literal["1080p", "2k"]
Mode = Literal["auto_reframe", "dual_screen", "reaction_split", "fit", "fill"]
Preset = Literal[
    "mozi", "beasty", "karaoke", "pod_p", "think_media", "simple", "popline", "none"
]


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    sourceUrl: str = Field("", max_length=8192)
    platform: str = "upload"
    uploadId: str | None = None
    title: str | None = None
    aiModel: str = "clip_anything"
    prompt: str = Field("", max_length=4096)
    clipLength: Literal["auto", "under_30", "30_60", "60_90", "90_180"] = "auto"
    aspectRatio: Ratio = "9:16"
    layoutMode: Mode = "auto_reframe"
    exportQuality: Quality = "1080p"
    language: str = "auto"
    captionPresetId: Preset = "mozi"
    timeframeStartSec: float = Field(0, ge=0)
    timeframeEndSec: float = Field(0, ge=0)
    removeSilence: bool = False
    autoCensorProfanity: bool = False
    autoBRoll: bool = False
    autoHook: bool = False
    targetClipCount: int = 12
    markers: list[dict[str, Any]] = Field(default_factory=list)

    @field_validator("targetClipCount", mode="before")
    @classmethod
    def clamp_clip_count(cls, value: Any) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = 12
        return min(15, max(10, parsed))


class Edit(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    title: str | None = Field(None, max_length=300)
    sourceStartSec: float | None = Field(None, ge=0)
    sourceEndSec: float | None = Field(None, gt=0)
    transcript: list[dict[str, Any]] | None = None
    captionStyle: dict[str, Any] | None = None
    layout: dict[str, Any] | None = None
    bRoll: list[dict[str, Any]] | None = None
    overlays: list[dict[str, Any]] | None = None
    audio: dict[str, Any] | None = None
    feedback: Literal["up", "down"] | None = None
    hookText: str | None = None
    description: str | None = None
    hashtags: list[str] | None = None
    exportQuality: Quality | None = None


class Export(Edit):
    quality: Quality = "1080p"
    aspectRatio: Ratio = "9:16"
    format: Literal["mp4", "xml"] = "mp4"
    watermark: Literal[False] = False


class MarkerInput(BaseModel):
    timestampSec: float = Field(..., ge=0)
    label: str = Field("Creator highlight", max_length=160)


class RerankInput(BaseModel):
    prompt: str = Field("", max_length=4096)
    speechWeight: float = Field(0.35, ge=0, le=1)
    audioWeight: float = Field(0.25, ge=0, le=1)
    motionWeight: float = Field(0.25, ge=0, le=1)
    keywordWeight: float = Field(0.15, ge=0, le=1)


class CalendarPatch(BaseModel):
    model_config = ConfigDict(extra="ignore")
    clipTitle: str | None = None
    platform: Literal["youtube_shorts", "instagram_reels", "tiktok"] | None = None
    scheduledDate: str | None = None
    scheduledTime: str | None = None
    status: Literal["scheduled", "published", "draft"] | None = None
    caption: str | None = None
    hashtags: list[str] | None = None


def edited(clip: dict[str, Any], patch: Edit, duration: float) -> dict[str, Any]:
    from .render import number, subtitles

    change = patch.model_dump(exclude_unset=True, include=set(Edit.model_fields))
    result = {**clip, **change}
    for key in ("audio", "layout", "captionStyle"):
        if key in clip:
            result[key] = {**clip[key], **(change.get(key) or {})}
    a, b = float(result["sourceStartSec"]), float(result["sourceEndSec"])
    if not 0 <= a < b <= duration + 0.05:
        raise ValueError("Trim must lie within the source duration.")
    result["sourceStartSec"] = round(a, 3)
    result["sourceEndSec"] = round(b, 3)
    result["durationSec"] = round(b - a, 3)
    if "transcript" not in change and (
        a != clip["sourceStartSec"] or b != clip["sourceEndSec"]
    ):
        delta = float(clip["sourceStartSec"]) - a
        result["transcript"] = [
            {
                **w,
                "startSec": round(max(0.0, float(w["startSec"]) + delta), 3),
                "endSec": round(min(b - a, float(w["endSec"]) + delta), 3),
            }
            for w in clip.get("transcript", [])
            if float(w["endSec"]) + delta > 0 and float(w["startSec"]) + delta < b - a
        ]
    for word in result.get("transcript", []):
        if (
            not isinstance(word.get("text"), str)
            or not 0 <= float(word["startSec"]) < float(word["endSec"]) <= b - a + 0.05
        ):
            raise ValueError("Word timings must be relative to the selected clip.")
    if (
        result["layout"]["mode"] not in Mode.__args__
        or result["layout"]["aspectRatio"] not in Ratio.__args__
    ):
        raise ValueError("Unknown layout or aspect ratio.")
    number(result["audio"]["voiceVolumePercent"], 0, 200)
    subtitles(result, 360, 640)
    result["watermark"] = False
    return result
