"""Audio: decode the soundtrack, find the beats, and line up two recordings.

* Decoding uses FFmpeg. We look for it in this order: the TAALMEL_FFMPEG
  environment variable, ``ffmpeg`` on PATH, then the binary shipped inside the
  ``imageio-ffmpeg`` Python package (so Windows laptops and the Lambda image
  work without a separate FFmpeg install).
* Beat tracking uses librosa.
* The offset between the reference and the rehearsal is found by
  cross-correlating their log-mel spectrograms (how loud each pitch band is
  over time). Both videos must contain the same song.

Every function raises :class:`AudioUnavailable` with a human-readable reason
instead of guessing. The caller then falls back to manual BPM/offset or marks
timing as unavailable.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass

import numpy as np

SAMPLE_RATE = 22050
HOP_LENGTH = 512


class AudioUnavailable(RuntimeError):
    """The audio could not be used. ``str(exc)`` explains why."""


def find_ffmpeg() -> str:
    env = os.environ.get("TAALMEL_FFMPEG")
    if env and os.path.exists(env):
        return env
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:  # pragma: no cover - depends on the machine
        raise AudioUnavailable("FFmpeg was not found (install it or `pip install imageio-ffmpeg`)") from exc


def decode_audio(path: str, max_seconds: float = 120.0) -> np.ndarray:
    """Decode the first ``max_seconds`` of a media file to mono float32 PCM."""
    if not os.path.exists(path):
        raise AudioUnavailable(f"file not found: {os.path.basename(path)}")
    cmd = [
        find_ffmpeg(), "-v", "error", "-nostdin", "-i", path, "-t", str(max_seconds),
        "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "f32le", "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=90, check=False)
    except subprocess.TimeoutExpired as exc:
        raise AudioUnavailable("audio decoding timed out") from exc
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-1:] or ["unknown error"]
        raise AudioUnavailable(f"could not decode audio: {msg[0][:200]}")
    y = np.frombuffer(proc.stdout, dtype=np.float32)
    if y.size < SAMPLE_RATE * 2:
        raise AudioUnavailable("the video has no audio track, or less than 2 seconds of audio")
    if float(np.max(np.abs(y))) < 1e-4:
        raise AudioUnavailable("the audio track is silent")
    return y


@dataclass
class BeatEstimate:
    bpm: float
    beat_times: np.ndarray
    onset_env: np.ndarray


def estimate_beats(y: np.ndarray) -> BeatEstimate:
    """Run librosa's beat tracker. Needs at least 8 detected beats."""
    try:
        import librosa  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise AudioUnavailable("librosa is not installed") from exc
    onset_env = librosa.onset.onset_strength(y=y, sr=SAMPLE_RATE, hop_length=HOP_LENGTH)
    tempo, beats = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=SAMPLE_RATE, hop_length=HOP_LENGTH, units="time"
    )
    bpm = float(np.atleast_1d(tempo)[0])
    beats = np.asarray(beats, dtype=float)
    if beats.size < 8 or not np.isfinite(bpm) or bpm <= 0:
        raise AudioUnavailable("not enough clear beats were found in the music")
    return BeatEstimate(bpm=bpm, beat_times=beats, onset_env=onset_env)


def alignment_features(y: np.ndarray) -> np.ndarray:
    """Per-band standardised log-mel spectrogram, shape (32, frames).

    Using the whole spectrum (not just loudness) makes the alignment
    unambiguous for music that repeats every beat: the melody and
    instruments differ from beat to beat even when the rhythm doesn't.
    """
    try:
        import librosa  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise AudioUnavailable("librosa is not installed") from exc
    mel = librosa.feature.melspectrogram(y=y, sr=SAMPLE_RATE, hop_length=HOP_LENGTH, n_mels=32)
    logmel = librosa.power_to_db(mel + 1e-10)
    mu = logmel.mean(axis=1, keepdims=True)
    sd = logmel.std(axis=1, keepdims=True) + 1e-9
    return (logmel - mu) / sd


def estimate_offset(ref_feat: np.ndarray, reh_feat: np.ndarray, max_offset_sec: float = 20.0) -> tuple[float, float]:
    """Find how many seconds later the same music starts in the rehearsal.

    ref_feat / reh_feat: (bands, frames) or (frames,) feature arrays.
    Returns (offset_sec, confidence) where confidence is the mean correlation
    at the chosen lag (0..1). Raises AudioUnavailable if the match is weak.

    We maximise the SUM of products over the overlapping part (not the mean),
    so alignments where the two recordings overlap more are preferred. Songs
    repeat (bars, choruses); the true alignment of two recordings of the same
    song overlaps the most.
    """
    from scipy.signal import correlate

    a = np.atleast_2d(ref_feat).astype(float)
    b = np.atleast_2d(reh_feat).astype(float)
    if a.shape[0] != b.shape[0]:
        raise ValueError("feature arrays must have the same number of bands")
    a = (a - a.mean(axis=1, keepdims=True)) / (a.std(axis=1, keepdims=True) + 1e-9)
    b = (b - b.mean(axis=1, keepdims=True)) / (b.std(axis=1, keepdims=True) + 1e-9)
    la, lb = a.shape[1], b.shape[1]
    total = np.zeros(la + lb - 1)
    for band in range(a.shape[0]):
        total += correlate(b[band], a[band], mode="full", method="fft")
    lags = np.arange(la + lb - 1) - (la - 1)          # positive: rehearsal starts later
    overlap = np.where(lags >= 0, np.minimum(la, lb - lags), np.minimum(la + lags, lb))
    frame_sec = HOP_LENGTH / SAMPLE_RATE
    allowed = (np.abs(lags) * frame_sec <= max_offset_sec) & (overlap >= 100)
    if not allowed.any():
        raise AudioUnavailable("the recordings are too short to line up (need ~2.5 s of overlap)")
    score = np.where(allowed, total, -np.inf)
    k = int(np.argmax(score))
    confidence = float(np.clip(total[k] / (overlap[k] * a.shape[0]), 0.0, 1.0))
    if confidence < 0.3:
        raise AudioUnavailable("the two soundtracks do not match well enough (is it the same song?)")
    return float(lags[k] * frame_sec), confidence


def analyse_audio_pair(reference_media: str, rehearsal_media: str) -> dict:
    """Full audio step: beats on the reference, offset of the rehearsal.

    Returns {"bpm", "beat_times", "rehearsal_offset_sec", "offset_confidence"}.
    """
    ref = decode_audio(reference_media)
    reh = decode_audio(rehearsal_media)
    ref_beats = estimate_beats(ref)
    offset, conf = estimate_offset(alignment_features(ref), alignment_features(reh))
    return {
        "bpm": ref_beats.bpm,
        "beat_times": ref_beats.beat_times,
        "rehearsal_offset_sec": offset,
        "offset_confidence": conf,
    }
