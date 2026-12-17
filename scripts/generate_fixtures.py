"""Generate the synthetic sample fixtures used by tests, the local backend's
sample mode and the frontend's mock mode.

    python scripts/generate_fixtures.py

Writes tests/fixtures/sample/*.pose.json and manifest.json, then runs the REAL
analysis engine on them and stores the outputs in tests/fixtures/sample/results/
(these are what the frontend shows in "sample data" mode).

Every file is labelled as synthetic. None of it is a recording of a person.
The "timing" block in the manifest plays the role of a user typing in the BPM,
first beat and music offset (the "manual" timing method).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis" / "src"))

from taalmel_analysis import synth as S  # noqa: E402
from taalmel_analysis.adapt import propose_adaptation, splice_reference  # noqa: E402
from taalmel_analysis.compare import analyze  # noqa: E402
from taalmel_analysis.library import load_library  # noqa: E402

OUT = ROOT / "tests" / "fixtures" / "sample"
REF_DURATION = 20.6          # 1.0 s lead-in + 32 counts at 100 BPM + tail
OFFSET = 0.4                 # the music starts 0.4 s later in every rehearsal video
HALF_BEAT = 0.3              # at 100 BPM
TIMING = {"bpm": S.SAMPLE_BPM, "first_beat_sec": S.SAMPLE_FIRST_BEAT, "rehearsal_offset_sec": OFFSET,
          "method": "manual", "offset_method": "manual"}


def rehearsal_settings(seed: int, **extra) -> S.RenderSettings:
    """A different 'camera': smaller, off-centre dancer with landmark noise."""
    st = S.RenderSettings(scale=0.13, center=(0.55, 0.6), noise=0.002, seed=seed)
    for k, v in extra.items():
        setattr(st, k, v)
    return st


def jittered_times(seed: int, sd: float = 0.02) -> list[float]:
    rng = np.random.default_rng(seed)
    kt = S.sample_key_times()
    return [t + OFFSET + float(rng.normal(0, sd)) for t in kt]


def transform_pose(pose: dict, time_shift: float, src_center, dst_center, k: float, noise: float, seed: int) -> dict:
    """Re-film an existing pose file: shift time, move/scale the dancer, add jitter."""
    rng = np.random.default_rng(seed)
    w, h = pose["width"], pose["height"]
    frames = []
    for fr in pose["frames"]:
        lms = None
        if fr["landmarks"]:
            lms = []
            for lm in fr["landmarks"]:
                if lm is None:
                    lms.append(None)
                    continue
                x = dst_center[0] + (lm[0] - src_center[0]) * k + float(rng.normal(0, noise))
                y = dst_center[1] + (lm[1] - src_center[1]) * k + float(rng.normal(0, noise))
                lms.append([round(x, 4), round(y, 4), 0.0, lm[3]])
        frames.append({"t": round(fr["t"] + time_shift, 4), "landmarks": lms})
    frames.insert(0, {"t": 0.0, "landmarks": frames[0]["landmarks"]})
    out = dict(pose)
    out.update(frames=frames, source="synthetic-fixture", width=w, height=h)
    out.pop("meta", None)
    return out


def write(name: str, data: dict) -> None:
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")


def write_mock_api_data(results: dict, practice_res: dict, adaptation: dict) -> None:
    """Coaching text + adaptation explanations for the frontend's mock mode,
    produced by the backend's own TEMPLATE code (no Bedrock involved)."""
    from types import SimpleNamespace

    sys.path.insert(0, str(ROOT / "backend" / "src"))
    from taalmel_backend.services.coach import CoachService, Templates, template_coaching

    templates = Templates(str(ROOT / "contracts" / "coaching"))
    settings = SimpleNamespace(languages=["en", "hi"], coach_provider="template")
    svc = CoachService(settings, None, templates)
    for lang in ("en", "hi"):
        t = templates.get(lang)
        for name, res in list(results.items()) + [("practice_alternative", practice_res)]:
            body = template_coaching(res, lang, t)
            write(f"mock_api/coaching_{name}.{lang}.json", {
                "schema_version": "taalmel.coaching.v1", "job_id": res["job_id"], "language": lang,
                "source": "template", "model_id": None, "fallback_reason": "sample_mode", "cached": False,
                "generated_at": res["created_at"], **body})
        explained = dict(adaptation, explanation=svc.explain_adaptation(adaptation, lang))
        explained["explanation"]["fallback_reason"] = "sample_mode"
        write(f"mock_api/adaptation_17_20.{lang}.json", explained)


def main() -> None:
    kt = S.sample_key_times()
    kf = S.sample_choreography()
    meta = {"synthetic": True, "bpm": S.SAMPLE_BPM, "first_beat_sec": S.SAMPLE_FIRST_BEAT}
    reference = S.render(kt, kf, REF_DURATION, S.RenderSettings(seed=1), meta=meta)

    dur = REF_DURATION + OFFSET
    fixtures = {
        "rehearsal_correct": (S.render(jittered_times(11), kf, dur, rehearsal_settings(2)),
                              "Correct performance, different camera distance and position, small natural timing jitter.",
                              "High posture and timing scores; no or very few issues."),
        "rehearsal_late": (S.render([t + OFFSET for t in kt], kf, dur, rehearsal_settings(3), time_shift=HALF_BEAT),
                           "Every move is performed half a beat (0.3 s) late.",
                           "Posture stays high (DTW lines up the shapes) but timing is LATE on almost every count."),
        "rehearsal_wrong_arm": (S.render([t + OFFSET for t in kt], S.sample_choreography(wrong_arm=True), dur,
                                         rehearsal_settings(4)),
                                "Counts 9-12 use the right arm instead of the left.",
                                "Shoulder/arm issues on counts 9-11; the rest is fine."),
        "rehearsal_mirrored": (S.render([t + OFFSET for t in kt], kf, dur, rehearsal_settings(5), mirror_image=True),
                               "The whole dance is copied like a mirror image (learner facing the screen).",
                               "Mirror detected; scores stay high because mirrored copying is not penalised."),
        "rehearsal_low_visibility": (
            S.render([t + OFFSET for t in kt], kf, dur, rehearsal_settings(
                6, low_visibility=[(1.0 + 0.6 * 24 + OFFSET, 1.0 + 0.6 * 28 + OFFSET, [13, 15, 23, 24, 25, 26, 27, 28], 0.1)])),
            "Left arm and legs are hidden (visibility 0.1) during counts 25-28.",
            "Counts 25-28 are LOW CONFIDENCE with no score instead of a misleading number."),
    }

    write("reference.pose.json", reference)
    manifest = {
        "description": "Synthetic stick-figure fixtures generated by scripts/generate_fixtures.py. "
                       "Not recordings of real people. Safe to commit and share.",
        "reference": "reference.pose.json",
        "timing": TIMING,
        "fixtures": {},
    }
    for name, (data, desc, expect) in fixtures.items():
        write(f"{name}.pose.json", data)
        manifest["fixtures"][name] = {"file": f"{name}.pose.json", "description": desc, "expected": expect}

    # --- run the real engine and store the outputs (used by frontend mock mode) ---
    lib = load_library(ROOT / "library" / "moves")
    results = {}
    for name in fixtures:
        with open(OUT / f"{name}.pose.json", encoding="utf-8") as fh:
            reh = json.load(fh)
        res = analyze(reference, reh, TIMING, job_id=f"sample-{name}", session_id="sample-session",
                      is_sample_data=True)
        results[name] = res
        write(f"results/{name}.analysis.json", res)

    adaptation = propose_adaptation(reference, results["rehearsal_correct"], 17, 20, lib,
                                    session_id="sample-session", adaptation_id="sample-adaptation-17-20")
    write("results/adaptation_17_20.json", adaptation)
    spliced = splice_reference(reference, adaptation, lib)
    write("spliced_reference_17_20.pose.json", spliced)

    # A rehearsal that performs the ACCEPTED alternative (for "practise again").
    practice = transform_pose(spliced, OFFSET, (0.5, 0.58), (0.55, 0.6), 0.13 / 0.16, 0.002, seed=9)
    write("rehearsal_practice_alternative.pose.json", practice)
    manifest["fixtures"]["rehearsal_practice_alternative"] = {
        "file": "rehearsal_practice_alternative.pose.json",
        "description": f"Performs the accepted alternative ({adaptation['selected']['move_id']}) in counts 17-20.",
        "expected": "Compared with the spliced reference, counts 17-20 score high.",
    }
    practice_res = analyze(spliced, practice, TIMING, job_id="sample-practice", session_id="sample-session",
                           kind="practice", is_sample_data=True)
    write("results/practice_alternative.analysis.json", practice_res)
    manifest["adaptation_example"] = {"start_count": 17, "end_count": 20,
                                      "selected_move": adaptation["selected"]["move_id"]}
    write("manifest.json", manifest)
    write_mock_api_data(results, practice_res, adaptation)

    print("\nSummary (real engine output on synthetic data):")
    for name, res in list(results.items()) + [("practice_alternative", practice_res)]:
        s = res["summary"]
        print(f"  {name:28s} posture={s['posture_score']} timing={s['timing_score']} "
              f"mirror={res['mirror']['detected']} low_conf={s['counts_low_confidence']} "
              f"timing={s['timing_status_counts']}")


if __name__ == "__main__":
    main()
