from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

Ratio = Literal["9:16","16:9","1:1","4:5"]
Quality = Literal["1080p","2k"]
Mode = Literal["auto_reframe","dual_screen","reaction_split","fit","fill"]
Preset = Literal["mozi","beasty","karaoke","pod_p","think_media","simple","popline","none"]


class Settings(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    sourceUrl: str = Field(max_length=8192)
    platform: str = "upload"
    uploadId: str | None = None
    title: str | None = None
    aiModel: str = "clip_anything"
    prompt: str = Field("", max_length=4096)
    clipLength: Literal["auto","under_30","30_60","60_90","90_180"] = "auto"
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
    targetClipCount: int = Field(12, ge=10, le=15)


class Edit(BaseModel):
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    title: str | None = Field(None,max_length=300)
    sourceStartSec: float | None = Field(None,ge=0)
    sourceEndSec: float | None = Field(None,gt=0)
    transcript: list[dict] | None = None
    captionStyle: dict | None = None
    layout: dict | None = None
    bRoll: list[dict] | None = None
    overlays: list[dict] | None = None
    audio: dict | None = None
    feedback: Literal["up","down"] | None = None
    hookText: str | None = None
    exportQuality: Quality | None = None


class Export(Edit):
    quality: Quality = "1080p"
    aspectRatio: Ratio = "9:16"
    format: Literal["mp4","xml"] = "mp4"
    watermark: Literal[False] = False


def edited(clip, patch, duration):
    from .render import subtitles, number
    change=patch.model_dump(exclude_unset=True,include=set(Edit.model_fields))
    result={**clip,**change}
    for key in ("audio","layout","captionStyle"):
        result[key]={**clip[key],**(change.get(key) or {})}
    a,b=result["sourceStartSec"],result["sourceEndSec"]
    if not 0 <= a < b <= duration+.001:
        raise ValueError("Trim must lie within the source.")
    result["durationSec"]=b-a
    if "transcript" not in change and (a!=clip["sourceStartSec"] or b!=clip["sourceEndSec"]):
        delta=clip["sourceStartSec"]-a
        result["transcript"]=[{**w,"startSec":w["startSec"]+delta,"endSec":w["endSec"]+delta}
                              for w in clip["transcript"] if w["startSec"]+delta>=0 and w["endSec"]+delta<=b-a+.001]
    for word in result["transcript"]:
        if not isinstance(word["text"],str) or not 0<=word["startSec"]<word["endSec"]<=b-a+.002:
            raise ValueError("Word timings must be relative to the selected clip.")
    if result["layout"]["mode"] not in Mode.__args__ or result["layout"]["aspectRatio"] not in Ratio.__args__:
        raise ValueError("Unknown layout or aspect ratio.")
    number(result["audio"]["voiceVolumePercent"],0,200)
    subtitles(result,360,640)
    return result

