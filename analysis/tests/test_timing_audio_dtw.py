import os

import numpy as np
import pytest
from scipy.io import wavfile

from taalmel_analysis.audio import AudioUnavailable, analyse_audio_pair, decode_audio
from taalmel_analysis.beats import TimingInputError, count_windows, grid_from_bpm
from taalmel_analysis.dtw import banded_dtw, frame_cost_matrix
from taalmel_analysis.timing import classify_lag, count_lags


# ---------------- beats ----------------
def test_grid_from_bpm():
    g = grid_from_bpm(100, 1.0, 4.0)
    assert np.allclose(g, [1.0, 1.6, 2.2, 2.8, 3.4, 4.0])
    assert count_windows(g)[0] == (1, 1.0, 1.6)


@pytest.mark.parametrize("bpm", [0, 30, 500, float("nan"), "fast"])
def test_invalid_bpm_raises(bpm):
    with pytest.raises(TimingInputError):
        grid_from_bpm(bpm, 0.0, 10.0)


def test_negative_first_beat_raises():
    with pytest.raises(TimingInputError):
        grid_from_bpm(100, -1.0, 10.0)


# ---------------- timing classification ----------------
@pytest.mark.parametrize("lag,status", [(0.0, "on_time"), (0.08, "on_time"), (0.2, "late"), (-0.2, "early"),
                                        (None, "unavailable")])
def test_classify_lag(lag, status):
    st, score = classify_lag(lag, 0.6, 0.15)
    assert st == status
    if lag is None:
        assert score is None
    else:
        assert 0 <= score <= 100


def test_half_beat_lag_scores_zero():
    _, score = classify_lag(0.3, 0.6, 0.15)
    assert score == pytest.approx(0.0, abs=1e-9)


def test_identical_repeating_moves_are_reported_as_ambiguous():
    """If every beat looks the same, a half-beat shift is genuinely ambiguous.
    The engine must say 'unavailable' rather than guess."""
    grid = np.arange(0, 12, 1 / 15)
    period = 0.6
    ref = 1 + np.cos(2 * np.pi * grid / (period / 2) * 0.5)  # identical bump every half... repeating
    def reh(shift):
        return 1 + np.cos(2 * np.pi * (grid + shift - 0.3) / (period / 2) * 0.5)
    windows = [(i + 1, 1 + i * period, 1 + (i + 1) * period) for i in range(10)]
    out = count_lags(ref, reh, grid, windows, period, 0.75, 2.0, 0.5)
    assert all(o["lag_sec"] is None or abs(abs(o["lag_sec"]) - 0.3) < 0.07 for o in out)
    assert any(o["ambiguous"] for o in out)


# ---------------- DTW ----------------
def test_dtw_identical_sequences_zero_cost_and_band():
    rng = np.random.default_rng(0)
    a = rng.uniform(0, 180, (40, 10))
    ok = np.ones_like(a, dtype=bool)
    cost = frame_cost_matrix(a, a, ok, ok, np.ones(10), band=3)
    path, mean_cost = banded_dtw(cost)
    assert mean_cost == pytest.approx(0.0)
    assert all(abs(i - j) <= 3 for i, j in path)


def test_dtw_band_limits_how_far_it_can_shift():
    t = np.linspace(0, 4 * np.pi, 60)
    a = np.stack([90 + 60 * np.sin(t)] * 10, axis=1)
    b = np.roll(a, 10, axis=0)  # shifted by 10 frames
    ok = np.ones_like(a, dtype=bool)
    small = banded_dtw(frame_cost_matrix(a, b, ok, ok, np.ones(10), band=2))[1]
    large = banded_dtw(frame_cost_matrix(a, b, ok, ok, np.ones(10), band=12))[1]
    assert small > large, "a narrow band must not be able to hide a large shift"


# ---------------- audio (real FFmpeg + librosa) ----------------
def _click_track(path, bpm=100.0, first=0.5, seconds=14.0, sr=22050):
    t = np.arange(int(sr * seconds)) / sr
    y = np.zeros_like(t)
    click = np.sin(2 * np.pi * 1000 * t[:400]) * np.exp(-np.arange(400) / 60.0)
    accent = np.sin(2 * np.pi * 600 * t[:800]) * np.exp(-np.arange(800) / 150.0)
    for k, b in enumerate(np.arange(first, seconds, 60.0 / bpm)):
        i = int(b * sr)
        seg = accent if k % 4 == 0 else click
        y[i:i + len(seg)] += seg[: len(y) - i]
    # A little bass line so the two tracks are not perfectly periodic.
    y += 0.05 * np.sin(2 * np.pi * 110 * t) * (np.sin(2 * np.pi * t / 7.3) > 0)
    wavfile.write(path, sr, (y / np.max(np.abs(y)) * 0.8).astype(np.float32))


def test_audio_beats_and_offset(tmp_path):
    ref = tmp_path / "ref.wav"
    reh = tmp_path / "reh.wav"
    _click_track(ref, first=0.5)
    # Same song, starting 0.75 s later in the rehearsal recording.
    sr = 22050
    _click_track(tmp_path / "tmp.wav", first=0.5)
    _, y = wavfile.read(tmp_path / "tmp.wav")
    wavfile.write(reh, sr, np.concatenate([np.zeros(int(0.75 * sr), dtype=np.float32), y]))
    out = analyse_audio_pair(str(ref), str(reh))
    assert out["bpm"] == pytest.approx(100, abs=4)
    assert out["rehearsal_offset_sec"] == pytest.approx(0.75, abs=0.05)
    # librosa may skip the first beat or two; check every detected beat sits
    # on the true 0.6 s grid that starts at 0.5 s.
    phase = (np.asarray(out["beat_times"]) - 0.5) % 0.6
    phase = np.minimum(phase, 0.6 - phase)
    assert np.median(phase) < 0.05


def test_silent_audio_is_unavailable(tmp_path):
    p = tmp_path / "silent.wav"
    wavfile.write(p, 22050, np.zeros(22050 * 4, dtype=np.float32))
    with pytest.raises(AudioUnavailable, match="silent"):
        decode_audio(str(p))


def test_missing_media_file_is_unavailable(tmp_path):
    with pytest.raises(AudioUnavailable, match="not found"):
        decode_audio(str(tmp_path / "nope.mp4"))


def test_non_media_file_is_unavailable(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("this is not a video")
    with pytest.raises(AudioUnavailable):
        decode_audio(str(p))
