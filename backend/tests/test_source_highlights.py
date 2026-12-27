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
