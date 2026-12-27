"""Regression coverage for source-backed highlight selection."""
from backend import analysis


def rank(words=(), motion=None, seconds=120):
    return analysis.rank(list(words), motion or [0.0] * seconds, [0.0] * seconds,
                         0, seconds, {"targetClipCount": 12})


def speech(text, start):
    return [
        {"text": word, "startSec": start + i * 0.4, "endSec": start + (i + 1) * 0.4}
        for i, word in enumerate(text.split())
    ]


def test_static_screen_yields_no_highlights():
    assert rank() == []


def test_silent_action_survives_without_static_filler():
    motion = [0.0] * 120
    motion[85:90] = [0.18] * 5
    picks = rank(motion=motion)
    assert picks
    assert all(a < 90 and b > 85 for _, a, b, *_ in picks)
    assert len(picks) < 10


def test_sponsor_read_excluded_but_quiet_spoken_payoff_kept():
    ad = speech("This stream is sponsored by our partner.", 3)
    reaction = speech("Wait I actually landed that jump!", 70)
    picks = rank(ad + reaction)
    assert picks
    assert all(a >= 70 for _, a, *_ in picks)
    assert any(b >= reaction[-1]["endSec"] for _, _, b, *_ in picks)


def test_replay_capture_covers_full_source_or_exact_requested_window(tmp_path, monkeypatch):
    from backend import media

    source = tmp_path / "source.mp4"
    source.write_bytes(b"download fixture")
    calls = []
    def capture(args, timeout):
        calls.append(args)
        return str(source).encode()

    monkeypatch.setattr(media, "downloader", lambda: ["yt-dlp"])
    monkeypatch.setattr(media, "command", capture)
    url = "https://www.youtube.com/watch?v=dummy"
    meta = {"durationSec": 7200, "liveStatus": "was_live"}
    assert media.download(url, tmp_path, meta) == source
    assert "--download-sections" not in calls[-1]

    meta.update(requestedStartSec=2400, requestedEndSec=3000)
    assert media.download(url, tmp_path, meta) == source
    section = calls[-1].index("--download-sections")
    assert calls[-1][section + 1] == "*2400.000-3000.000"
    assert meta["sourceOffsetSec"] == 2400
