# Bhavagna's guide: analysis engine, movement library, technical evidence

**You own:** `analysis/` and `library/` (pose maths, timing, mirror, confidence, adaptation, the move library) and the technical writeup section. In the video you narrate 0:00-2:05 and you dance.
**Branch:** `feature/analysis-bhavagna`

## What already exists (AI-generated, now yours to verify and own)
| File | What it does | Your job |
|---|---|---|
| `analysis/src/taalmel_analysis/geometry.py` | hip-centre + torso normalisation, 10 joint angles, mirroring, NaN-safe resampling | read it, check it against your real clips |
| `.../compare.py` | **main entry point** `analyze(reference, rehearsal, timing)`: timing basis, mirror decision, DTW posture, per-count scores and issues | tune thresholds on real clips |
| `.../dtw.py` | banded DTW (posture only, +/- half a beat) | explain it in the writeup |
| `.../timing.py` | speed-profile alignment of wrists/ankles around each count -> lag | test on your "half-beat late" clip |
| `.../audio.py` | FFmpeg decode, librosa beats, spectral cross-correlation offset | test on real phone recordings |
| `.../adapt.py` | segment features, retrieval/ranking, time-warp fit, continuity, splice | add your recorded moves |
| `.../library.py` | loads/validates `library/moves/*.json` | |
| `.../extract.py` | Python MediaPipe extraction of your videos -> pose JSON | Day 1 |
| `.../synth.py` | synthetic stick-figure generator used for fixtures/tests | don't present it as real data |
| `.../stub.py` | fake results for backend wiring (labelled STUB) | |
| `.../constants.py` | **all thresholds in one place**, each a starting default | calibrate and document changes |

The method is explained in `docs/ANALYSIS_METHOD.md`. You must be able to explain every step without Claude: read that file first.

## Reading before coding (about 1 hour)
- MediaPipe Pose Landmarker (Python): https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python (what the 33 points are, and VIDEO mode)
- DTW intuition: https://tslearn.readthedocs.io/en/stable/user_guide/dtw.html (the Sakoe-Chiba band is our "half a beat" limit)
- librosa beat tracking: https://librosa.org/doc/main/generated/librosa.beat.beat_track.html
- numpy interp (used for time-stretching moves): https://numpy.org/doc/stable/reference/generated/numpy.interp.html

## Run your module alone (no AWS, no frontend, no internet)
```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest analysis\tests -q                        # ~65 tests, < 10 s
python -m taalmel_analysis.cli analyze tests\fixtures\sample\reference.pose.json tests\fixtures\sample\rehearsal_late.pose.json --bpm 100 --first-beat 1.0 --offset 0.4 --out late.json
python -m taalmel_analysis.cli adapt tests\fixtures\sample\reference.pose.json late.json --start 17 --end 20
```
Expected: `posture 95.6 timing 0.5 ...`. The adapt command prints a proposal whose `selected.move_id` is `side_step_clap`.

## Day-by-day (17-20 Dec)
**Thu 17**
- 09-12 Record (people who agreed to be filmed, licensed or royalty-free music, tripod, whole body, good light):
  1. reference, 32 counts; 2. one correct rehearsal; 3. one rehearsal half a beat late; 4. one with the wrong arm on 4 counts; 5. one mirrored (facing the reference like a mirror); 6. five or six simple 4-count moves at a steady tempo.
  Save them in `tests/fixtures/private/` (git-ignored, **never commit**). Name them like `reference.mp4`, `rehearsal_late.mp4`, `move_side_step.mp4`.
- 13-16 Extract poses: `python -m taalmel_analysis.extract --video tests\fixtures\private\reference.mp4 --model models\pose_landmarker_lite.task --out tests\fixtures\private\reference.pose.json`. **Send the pose JSON of one clip to the team by 16:00** (pose JSON has no faces, but still ask the person filmed before sharing it outside the team).
- 16-19 Test the module inside the Lambda base image with Diksha (`docs/DIKSHA_GUIDE.md`, "Run the image locally"). The stub (`stub.py`) already exists. Tell Diksha it is ready by 19:00. If Diksha's container is not up by 12:00, pair with her first.
**Fri 18**
- Run `analyze` on your real clips with `--ref-media`/`--reh-media` (automatic audio sync). Fill in `docs/VALIDATION_PROCEDURE.md` table 1. Tune `constants.py` **only on development clips**. Hand the final module over by 16:00 (it is already wired into the backend, so "handover" means a merged PR).
**Sat 19**
- Add your recorded moves to the library (below). Check `propose_adaptation` picks something sensible for your hard section, and that the continuity check passes. Test "practise again" with a clip of you doing the new move. 19-21: joint bug hunt (test Diksha's and Mehak's parts).
**Sun 20**
- 09-12 regression and fixes, then freeze at 12:00. 13-15 film. 15-18 technical writeup section (draft by 16:00) and check every algorithm claim against real results.

## Add a real recorded move to the library
1. Record 4 counts at a known BPM, with one second of stillness before and after.
2. `python -m taalmel_analysis.extract --video tests\fixtures\private\move_x.mp4 --model models\pose_landmarker_lite.task --out move_x.pose.json`
3. Find the beat times (seconds) of the 5 count boundaries, either by ear (VLC shows time) or with `librosa.beat.beat_track`.
4. Copy one file in `library/moves/` as a template. Change: `id`, `name`/`description`/`coaching` (en + hi, one coaching line per count), `difficulty`, `focus`, `has_turn`, `bpm_recorded`, `beat_times_sec`, `pose` (paste the JSON from step 2) and `provenance` = `{"kind": "team-recording", "human_recording": true, "license": "MIT, recorded by the TaalMel team", "consent_reference": "<who agreed, when>"}`.
5. Recompute the entry/exit angles: in Python, `from taalmel_analysis.library import parse_move, angles_dict`, then set `data["entry_pose_angles_deg"] = angles_dict(parse_move(data).entry_angles)` (and the same for exit).
6. `python -m pytest analysis\tests\test_library_and_adapt.py tests\integration -q` must pass.
The synthetic moves may stay. Mark which moves the demo uses.

## Common errors
| Error | Fix |
|---|---|
| `PoseFormatError: schema_version` | the file is not a TaalMel pose file; re-extract |
| everything `low_confidence` | body out of frame or dark video; re-record |
| `AudioUnavailable: no audio track` | phone recorded without sound; use `--bpm/--first-beat/--offset` |
| offset looks wrong by about one beat | the songs differ (different version or cut); trim both to the same song |
| `numba` / `llvmlite` install error | you are on Python 3.13: use 3.11 or 3.12 |

## Done when
- [ ] Your real clips: planted mistakes found or misses recorded honestly in VALIDATION_PROCEDURE.md
- [ ] At least one recorded move in the library, used in the demo adaptation
- [ ] Technical writeup section matches what the code really does
- [ ] You can explain normalisation, DTW band, timing lag, mirror check, confidence rule and retrieval ranking without notes
