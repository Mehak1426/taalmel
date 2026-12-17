"""Synthetic stick-figure poses for fixtures and tests.

These are ORIGINAL, computer-generated skeletons (no human recordings, no
copyrighted choreography). They exist so every teammate can run and test the
whole app on day one, before the team records its own consented clips.

They are clearly labelled ``"source": "synthetic-fixture"`` in every file and
must never be presented as a real dancer in the demo.

Model: a 2D front-facing figure. Each frame is described by a few joint
parameters (degrees):
    arm_abd   0 = arm hanging down, 90 = straight out to the side, 180 = up
    elbow     0 = straight arm, larger = more bent
    leg_abd   0 = leg straight down, larger = leg out to the side / lifted
    knee      0 = straight knee, larger = more bent
    turn      body rotation; shoulders/hips narrow as cos(turn)
plus a body shift (dx, dy) in torso units.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .constants import IDX, MIRROR_PAIRS, NUM_LANDMARKS, POSE_SCHEMA_VERSION

KEYS = ["l_arm", "r_arm", "l_elbow", "r_elbow", "l_leg", "r_leg", "l_knee", "r_knee", "turn", "dx", "dy"]
NEUTRAL = {"l_arm": 15, "r_arm": 15, "l_elbow": 10, "r_elbow": 10, "l_leg": 5, "r_leg": 5,
           "l_knee": 5, "r_knee": 5, "turn": 0, "dx": 0.0, "dy": 0.0}


def pose(**kw) -> dict:
    """A keyframe: NEUTRAL with some parameters overridden."""
    p = dict(NEUTRAL)
    for k, v in kw.items():
        if k not in p:
            raise KeyError(f"unknown pose parameter {k}")
        p[k] = v
    return p


def _rot(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


def figure_landmarks(p: dict, L: float = 1.0) -> np.ndarray:
    """Forward kinematics: parameters -> (33, 2) landmark positions.

    Coordinates are in torso units with the hip centre at (dx, dy); image y
    points DOWN. The person faces the camera, so their LEFT side is at +x.
    """
    out = np.zeros((NUM_LANDMARKS, 2))
    hip = np.array([p["dx"], p["dy"]])
    width = math.cos(math.radians(p["turn"]))
    sw, hw = 0.45 * L * width, 0.25 * L * width
    side = {"l": 1.0, "r": -1.0}
    for s, sg in side.items():
        name = "left" if s == "l" else "right"
        sh = hip + np.array([sg * sw, -L])
        hp = hip + np.array([sg * hw, 0.0])
        a = math.radians(p[f"{s}_arm"])
        u = np.array([sg * math.sin(a), math.cos(a)])
        el = sh + 0.55 * L * u
        w = _rot(u, -sg * p[f"{s}_elbow"])
        wr = el + 0.5 * L * w
        b = math.radians(p[f"{s}_leg"])
        v = np.array([sg * math.sin(b), math.cos(b)])
        kn = hp + 0.75 * L * v
        shin = _rot(v, sg * p[f"{s}_knee"])
        an = kn + 0.7 * L * shin
        out[IDX[f"{name}_shoulder"]] = sh
        out[IDX[f"{name}_hip"]] = hp
        out[IDX[f"{name}_elbow"]] = el
        out[IDX[f"{name}_wrist"]] = wr
        out[IDX[f"{name}_pinky"]] = wr + 0.08 * L * w + np.array([sg * 0.02, 0])
        out[IDX[f"{name}_index"]] = wr + 0.09 * L * w
        out[IDX[f"{name}_thumb"]] = wr + 0.05 * L * w - np.array([sg * 0.03, 0])
        out[IDX[f"{name}_knee"]] = kn
        out[IDX[f"{name}_ankle"]] = an
        out[IDX[f"{name}_heel"]] = an + np.array([0.0, 0.06 * L])
        out[IDX[f"{name}_foot_index"]] = an + np.array([sg * 0.16 * L, 0.1 * L])
    mid_sh = (out[IDX["left_shoulder"]] + out[IDX["right_shoulder"]]) / 2
    head = mid_sh + np.array([0.12 * L * math.sin(math.radians(p["turn"])), -0.38 * L])
    out[IDX["nose"]] = head
    for s, sg in side.items():
        name = "left" if s == "l" else "right"
        e = 0.06 * L * width
        out[IDX[f"{name}_eye_inner"]] = head + np.array([sg * e * 0.6, -0.06 * L])
        out[IDX[f"{name}_eye"]] = head + np.array([sg * e, -0.07 * L])
        out[IDX[f"{name}_eye_outer"]] = head + np.array([sg * e * 1.4, -0.06 * L])
        out[IDX[f"{name}_ear"]] = head + np.array([sg * 0.13 * L * width, -0.02 * L])
        out[IDX[f"mouth_{name}"]] = head + np.array([sg * 0.04 * L * width, 0.07 * L])
    return out


def _ease(x: float) -> float:
    """Cosine easing 0..1 -> 0..1 (smooth start and stop, like a real move)."""
    return 0.5 - 0.5 * math.cos(math.pi * x)


def interpolate_keyframes(key_times: list[float], keyframes: list[dict], t: float) -> dict:
    """Pose parameters at time t, eased between the surrounding keyframes."""
    if t <= key_times[0]:
        return dict(keyframes[0])
    if t >= key_times[-1]:
        return dict(keyframes[-1])
    i = int(np.searchsorted(key_times, t) - 1)
    t0, t1 = key_times[i], key_times[i + 1]
    w = _ease((t - t0) / (t1 - t0))
    a, b = keyframes[i], keyframes[i + 1]
    return {k: a[k] + w * (b[k] - a[k]) for k in KEYS}


@dataclass
class RenderSettings:
    """How a synthetic 'camera' films the figure."""

    width: int = 720
    height: int = 1280
    fps: float = 15.0
    scale: float = 0.16          # torso length as a fraction of image height
    center: tuple = (0.5, 0.58)  # hip position in normalised image coordinates
    noise: float = 0.0           # landmark jitter, normalised image units
    visibility: float = 0.97
    seed: int = 0
    low_visibility: list = field(default_factory=list)  # [(t0, t1, [landmark idx], vis)]


def render(key_times, keyframes, duration: float, settings: RenderSettings, time_shift: float = 0.0,
           source: str = "synthetic-fixture", meta: dict | None = None, mirror_image: bool = False) -> dict:
    """Render keyframes into a pose JSON dict (taalmel.pose.v1).

    time_shift delays every movement by that many seconds (used for the
    'half a beat late' fixture). mirror_image renders the figure as if the
    learner copied the reference like a mirror.
    """
    rng = np.random.default_rng(settings.seed)
    frames = []
    n = int(round(duration * settings.fps))
    sx = settings.scale * settings.height / settings.width
    sy = settings.scale
    for k in range(n + 1):
        t = k / settings.fps
        p = interpolate_keyframes(key_times, keyframes, t - time_shift)
        lm = figure_landmarks(p)
        if mirror_image:
            lm[:, 0] = -lm[:, 0]
            for a, b in MIRROR_PAIRS:
                lm[[a, b]] = lm[[b, a]]
        x = settings.center[0] + lm[:, 0] * sx
        y = settings.center[1] + lm[:, 1] * sy
        if settings.noise:
            x = x + rng.normal(0, settings.noise, x.shape)
            y = y + rng.normal(0, settings.noise, y.shape)
        vis = np.full(NUM_LANDMARKS, settings.visibility) - rng.uniform(0, 0.04, NUM_LANDMARKS)
        for (t0, t1, idxs, v) in settings.low_visibility:
            if t0 <= t < t1:
                vis[idxs] = v
        frames.append({
            "t": round(t, 4),
            "landmarks": [[round(float(x[i]), 4), round(float(y[i]), 4), 0.0, round(float(vis[i]), 3)]
                          for i in range(NUM_LANDMARKS)],
        })
    out = {
        "schema_version": POSE_SCHEMA_VERSION,
        "source": source,
        "video_key": None,
        "fps": settings.fps,
        "width": settings.width,
        "height": settings.height,
        "frames": frames,
    }
    if meta:
        out["meta"] = meta
    return out


# ---------------------------------------------------------------------------
# The sample choreography: 32 counts, 8 four-count phrases, 100 BPM.
# Phrase 5 (counts 17-20) is the deliberately hard one: a full turn with
# high knee footwork. That is the section the demo flags as difficult.
# ---------------------------------------------------------------------------
SAMPLE_BPM = 100.0
SAMPLE_FIRST_BEAT = 1.0
SAMPLE_COUNTS = 32


def sample_choreography(wrong_arm: bool = False) -> list[dict]:
    """33 keyframes, one at each beat boundary (index i = start of count i+1)."""
    k = []
    # P1 (counts 1-4): open arms, down, left up, right up
    k += [pose(), pose(l_arm=90, r_arm=90), pose(l_arm=25, r_arm=25), pose(l_arm=160, r_arm=30)]
    # P2 (5-8): side steps with arm swings
    k += [pose(r_arm=160, l_arm=30), pose(l_leg=25, l_arm=60, r_arm=30), pose(r_leg=25, r_arm=60, l_arm=30),
          pose(l_leg=25, l_arm=60, r_arm=30)]
    # P3 (9-12): left arm sweep high (the "wrong arm" fixture uses the right arm)
    p3 = [pose(r_leg=20, r_arm=60), pose(l_arm=170, l_elbow=20), pose(l_arm=150, l_elbow=40),
          pose(l_arm=40)]
    if wrong_arm:
        p3 = [pose(r_leg=20, r_arm=60), pose(r_arm=170, r_elbow=20), pose(r_arm=150, r_elbow=40),
              pose(r_arm=40)]
    k += p3
    # P4 (13-16): hands on hips, knee bounces
    k += [pose(l_arm=150, l_elbow=10), pose(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110, l_knee=40),
          pose(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110, r_knee=40),
          pose(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110, l_knee=40)]
    # P5 (17-20): HARD - full turn with high knees and swirling arms
    k += [pose(l_arm=40, r_arm=40, l_elbow=110, r_elbow=110),
          pose(turn=90, l_leg=35, l_knee=85, l_arm=130, r_arm=60, dy=-0.05),
          pose(turn=180, r_leg=35, r_knee=85, r_arm=130, l_arm=60, dy=-0.05),
          pose(turn=270, l_leg=35, l_knee=85, l_arm=130, r_arm=60, dy=-0.05)]
    # P6 (21-24): claps in front of the chest
    k += [pose(turn=360, r_leg=30, r_knee=60, r_arm=120, l_arm=120),
          pose(l_arm=80, r_arm=80, l_elbow=95, r_elbow=95), pose(l_arm=60, r_arm=60, l_elbow=40, r_elbow=40),
          pose(l_arm=80, r_arm=80, l_elbow=95, r_elbow=95)]
    # P7 (25-28): side kicks with arms out
    k += [pose(l_arm=60, r_arm=60, l_elbow=40, r_elbow=40), pose(l_leg=45, l_arm=100, r_arm=100),
          pose(r_leg=45, l_arm=100, r_arm=100), pose(l_leg=45, l_arm=100, r_arm=100)]
    # P8 (29-32): finale
    k += [pose(l_arm=100, r_arm=100), pose(l_arm=170, r_arm=170), pose(l_arm=120, r_arm=120, l_knee=30, r_knee=30),
          pose(l_arm=20, r_arm=20)]
    k += [pose(l_arm=170, r_arm=170, dy=-0.03)]
    assert len(k) == SAMPLE_COUNTS + 1
    # After the full turn the dancer faces front again (360 deg looks the same
    # as 0 deg). Keep 360 on later keyframes so the easing doesn't spin back.
    done = False
    for p in k:
        if p["turn"] >= 360:
            done = True
        elif done:
            p["turn"] = 360
    return k


def sample_key_times(bpm: float = SAMPLE_BPM, first_beat: float = SAMPLE_FIRST_BEAT) -> list[float]:
    period = 60.0 / bpm
    return [first_beat + i * period for i in range(SAMPLE_COUNTS + 1)]
