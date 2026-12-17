# Requirements traceability

Status: **Done** = implemented + automated test passing in this environment; **Partial** = implemented, some part only manually verifiable; **Not run** = code exists but could not be executed here; **Open** = team task.

| ID | Requirement (source) | Implementation | Test / evidence | Status |
|---|---|---|---|---|
| R1 | Upload reference + rehearsal video (P0) | `frontend/src/components/UploadScreen.jsx`, `services/uploads.py` (presigned POST) | `frontend/tests/lib.test.js` (validation), `backend/tests/test_api.py::test_upload_validation`, `test_s3_presigned_post_enforces_size_and_type`, smoke test | Done |
| R2 | 33 landmarks, real timestamps, visibility, ~15 fps (workload) | `frontend/src/lib/extractPoses.js`, `analysis/src/taalmel_analysis/extract.py` | API names checked against mediapipe 1.4.0 + tasks-vision 1.4.0; **own-video run not possible here (model host blocked)** | Not run |
| R3 | Normalisation (hip centre, torso), joint angles | `geometry.py` | `test_geometry_and_io.py` | Done |
| R4 | Mirror handling, learner's own side | `geometry.mirror`, `compare.py` | `test_mirrored_copy_is_detected...`, `test_mirrored_issue_uses_learners_own_side` | Done |
| R5 | Separate posture and timing; DTW posture only, ±half beat; timing on original timestamps (workload) | `compare.py`, `dtw.py`, `timing.py` | `test_half_beat_late_is_a_timing_error_not_a_posture_error`, `test_dtw_band_limits...` | Done |
| R6 | <60% visible -> low confidence, no score | `compare.py` | `test_low_visibility_gives_low_confidence_not_a_score`, `test_completely_hidden_rehearsal` | Done |
| R7 | Beat grid + offset from audio; manual BPM/offset fallback; unavailable otherwise; never invent | `audio.py`, `beats.py`, `compare.resolve_timing`, `runner.py` | `test_audio_beats_and_offset` (real FFmpeg+librosa), `test_invalid_bpm...`, `test_missing_offset...`, `test_no_beat_information...` | Done (synthetic audio); real recordings: Open |
| R8 | Different frame rates/resolutions | `geometry.resample`, pixel conversion | `test_different_frame_rates[10,30]`, normalisation tests | Done |
| R9 | Count-level feedback En + Hi (P0) | `services/coach.py`, `contracts/coaching/templates.*.json` | `test_coach.py::test_template_coaching[en/hi]`; Hindi needs native review | Partial |
| R10 | Bedrock: structured input only, validated output, cache, all failure paths, honest source | `services/coach.py` | `test_coach.py` (success, malformed, invented count, wrong language, AccessDenied, Throttling, NotFound, timeout); **real Bedrock call not run here** | Partial (real call: Open) |
| R11 | Flag section -> simpler move, same counts, entry/exit ranking, interpolation, continuity, explanation (P0) | `adapt.py`, `services/adapt_service.py`, `AdaptScreen.jsx` | `test_library_and_adapt.py`, `test_api.py::test_adapt_decide_and_practice`, frontend App test, browser E2E | Done |
| R12 | Accept / keep original (P0) | `adapt_service.decide`, `AdaptScreen.jsx` | `test_keep_original_and_bad_decision`, App tests | Done |
| R13 | Repeat practice against spliced reference (P1) | `adapt.splice_reference`, `/practice` | `test_practice_against_spliced_reference`, API test, E2E | Done |
| R14 | Async jobs: queued/running/completed/failed, conditional transition, duplicates, recursion guard, timeout, polling 2 s with timeout + cancel | `jobs.py`, `app.handle_worker_event`, template (no invoke perm, retries 0), `poll.js` | `test_duplicate_worker_event_is_skipped`, `test_worker_ignores_unexpected_events`, `test_job_stuck_running...`, `lib.test.js` pollUntil | Done |
| R15 | Session authorisation, ownership, limits | `sessions.py`, `uploads.check_owned_key`, `jobs` limit | auth/ownership/limit tests; smoke test negative checks | Done |
| R16 | Private S3, lifecycle 3 days, restricted CORS, 7-day logs, TLS-only | `infra/template.yaml` | cfn-lint clean; **deployment not run here** | Not run (deploy: Open) |
| R17 | Lambda container with FFmpeg + native deps | `backend/Dockerfile` (python:3.12, imageio-ffmpeg) | wheel compatibility checked; **docker build not run (base image registry blocked)** | Not run |
| R18 | Local / mock / AWS modes | `local_server.py`, `api/mock.js`, `config.py` | local HTTP smoke test ALL PASSED; mock + API-mode browser E2E passed | Done |
| R19 | Amplify Hosting | `amplify.yml` | **not run** | Open |
| R20 | UI: 4 screens, Hindi, responsive, keyboard, contrast | `frontend/src` | App tests; E2E phone width + keyboard + Hindi | Done (contrast reviewed by eye only) |
| R21 | No secrets/private data in repo/ZIP | `.gitignore`, `.dockerignore` | secret scan in TEST_REPORT | Done |
| R22 | OpenAPI + schemas + examples | `contracts/` | `openapi-spec-validator`, `tests/integration/test_contracts.py` | Done |
| R23 | Movement library 5-6 four-count moves with provenance | `library/moves/*.json` (6 synthetic) | `test_library_and_adapt.py`, schema test | Done (team recordings: Open) |
| R24 | AI usage disclosure | `AI_USAGE.md` | | Partial (team must complete) |
| R25 | Demo video with real AWS evidence | `docs/DEMO_SCRIPT.md` | | Open |
| R26 | Voice, family dashboard, delete button (P2) | - | - | Not built (by plan) |
| R27 | Tamil after fluent review (P1) | config flag `TAALMEL_ENABLE_TAMIL` | `test_unsupported_language` | Not built (by plan) |
