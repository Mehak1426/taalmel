# Project status (as delivered on 17 Dec 2026, before human review)

## Feature status
| Priority | Feature | Status |
|---|---|---|
| P0 | Upload reference + rehearsal | Built and tested (UI + presigned POST) |
| P0 | Pose extraction + skeleton visualisation | Built. Skeleton drawing verified in Chrome. **Browser extraction on real video not run** (model download blocked in the build sandbox): verify on Day 1 |
| P0 | Movement comparison, separate posture/timing | Built and tested on synthetic fixtures |
| P0 | English + Hindi feedback by count | Built (templates); Hindi needs native review; Bedrock path tested with fakes only |
| P0 | One genuine adaptation + preview + accept/keep | Built and tested end to end (unit, API, UI, browser E2E) |
| P0 | Meaningful AWS integration + real evidence | Template + code built and linted; **deployment not run** (no AWS account or Docker registry access in the sandbox): Diksha deploys |
| P1 | Repeat practice | Built and tested |
| P1 | Automatic audio sync | Built; tested with generated click tracks; real phone recordings: verify |
| P1 | Tamil (after review) | Not built (flag exists, templates intentionally absent) |
| P2 | Voice, family dashboard, delete button | Not built (by plan) |

## Known limitations and risks
1. **Docker image build not run here.** Dependencies were checked against Lambda-compatible wheel tags, and the code runs on Python 3.12 (CI matrix). Expect to fix small issues on the first `sam build`.
2. **Real Bedrock call not run here.** Use `scripts/bedrock_smoke_test.py`; model IDs and region availability vary.
3. **Browser MediaPipe extraction not executed here.** API names are checked against tasks-vision 1.4.0, but test with a real clip on Day 1.
4. Thresholds are calibrated on synthetic data only. Calibrate on your own clips (`docs/VALIDATION_PROCEDURE.md`).
5. 2D angles from one camera; one dancer per clip.
6. Hindi UI and coaching text are AI-drafted: a native speaker must review them.

## Ready for submission when
- [ ] Deployed smoke test ALL PASSED (with Bedrock on, or templates with a stated reason)
- [ ] The Amplify site runs the full journey on the team's own consented clips
- [ ] Validation tables filled with measured numbers
- [ ] Hindi reviewed; AI_USAGE.md and THIRD_PARTY_NOTICES.md complete
- [ ] Demo video under 3:00 showing real AWS use; repo public; secret scan clean
