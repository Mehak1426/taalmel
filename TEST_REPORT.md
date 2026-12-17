# Test report

**Run by:** Claude (AI assistant) in its Linux sandbox on **17 Dec 2026**, while generating this codebase.
**Environment:** Ubuntu Linux x86_64; Python 3.11 and 3.12 (fresh virtual environments, installed from the repo's requirement files); Node.js 22.23.5 / npm 10.9.9; Google Chrome via Playwright for browser tests.
**Not available in the sandbox:** an AWS account, AWS/ECR/Google network access, Windows/PowerShell.

> Every PASS below was actually executed. Every NOT RUN is something **you** must run (commands given). Re-run everything on your own laptops: a pass here does not prove your setup works.

| # | Test | Command | Expected | Actual | Status |
|---|---|---|---|---|---|
| 1 | Analysis unit + behaviour tests | `python -m pytest analysis/tests -q` | all pass | 65 passed | PASS |
| 2 | Backend tests (local mode, moto S3/DynamoDB, fake Bedrock) | `python -m pytest backend/tests -q` | all pass | 52 passed | PASS |
| 3 | Contract tests (fixtures, library, examples vs JSON schemas) | `python -m pytest tests/integration -q` | all pass | 33 passed | PASS |
| 4 | All Python suites together, fresh **Python 3.11** venv | `pip install -r backend/requirements-dev.txt && pip install -e analysis -e backend && python -m pytest analysis/tests backend/tests tests/integration -q` | all pass | 150 passed | PASS |
| 5 | Same on fresh **Python 3.12** venv (the Lambda image's Python) | same | all pass | 150 passed | PASS |
| 6 | Frontend unit + UI-flow tests from a clean `npm ci` | `cd frontend && npm ci && npm test` | all pass | 17 passed, 0 vulnerabilities reported by npm | PASS |
| 7 | Frontend production build | `npm run build` | build succeeds | built | PASS |
| 8 | Browser E2E, **mock mode** (Chrome) | build + `vite preview` + `pytest tests/e2e` | journey, Hindi, phone width, keyboard; no console errors | 3 passed | PASS |
| 9 | Browser E2E, **API mode against the real local backend** | backend `local_server` + `VITE_API_MODE=api` build + `pytest tests/e2e` | same, through real HTTP | 3 passed; backend log had no errors | PASS |
| 10 | API smoke test over real HTTP (local backend) | `python scripts/smoke_test_api.py --base-url http://127.0.0.1:8787` | 17 checks incl. multipart uploads, wrong-token 401, cross-session 400 | ALL PASSED | PASS |
| 11 | SAM template lint | `cfn-lint infra/template.yaml` | no findings | no findings (one real issue, `PackageType` in Globals, was found and fixed) | PASS |
| 12 | OpenAPI spec validation | `openapi-spec-validator` (Python) | valid | valid | PASS |
| 13 | Python byte-compile of all sources | `python -m compileall analysis/src backend/src scripts library/tools tests` | no errors | OK | PASS |
| 14 | Lambda dependency compatibility | `pip download --platform manylinux... --python-version 3.11` | wheels exist | found that `soundfile` has no bundled libsndfile for the python:3.11 (AL2) image, so **switched to python:3.12** (glibc 2.34) | PASS (analysis) |
| 15 | Fixture generation with the real engine | `python scripts/generate_fixtures.py` | planted differences found | correct: posture 96.4 / timing 98.0; late: timing 0.5, 31/32 counts late (~300 ms); wrong arm: counts 9-11 flagged; mirrored: detected; low visibility: counts 25-28 low confidence; practice vs spliced: 96.7 | PASS (synthetic only) |
| 16 | Secret / private-media scan of the repo | `grep` for AWS keys, private keys, tokens; find `.env`, videos, models | none | none found | PASS |
| 17 | Doc path references | script: every `docs/...`, `scripts/...` path mentioned exists | all exist | all exist | PASS |
| 18 | Bash preflight | `bash scripts/preflight.sh` | runs, reports tools | runs; warns on Python 3.13 as intended | PASS |
| 19 | **Docker image build** (`sam build`) | `cd infra && sam build` | Build Succeeded | Docker daemon started, but pulling `public.ecr.aws/lambda/python:3.12` was blocked by the sandbox network | **NOT RUN** |
| 20 | **AWS deployment** + deployed smoke test | `sam deploy` then `python scripts/smoke_test_api.py --base-url <ApiUrl>` | ALL PASSED | no AWS account in the sandbox | **NOT RUN** |
| 21 | **Real Amazon Bedrock call** | `python scripts/bedrock_smoke_test.py --region .. --model-id .. --profile ..` | SUCCESS + Hindi sentence | no AWS credentials | **NOT RUN** |
| 22 | **Browser MediaPipe extraction on a real video** | Upload screen in API mode with your own clip | progress reaches 100%, skeleton matches the dancer | model host (storage.googleapis.com) blocked in the sandbox; API names were checked against `@mediapipe/tasks-vision` 1.4.0 type definitions | **NOT RUN** |
| 23 | **Python MediaPipe extraction** | `python -m taalmel_analysis.extract --video ... --model models/pose_landmarker_lite.task --out ...` | pose JSON written | mediapipe 1.4.0 installed and its Tasks API names verified; model download blocked | **NOT RUN** |
| 24 | **Audio sync on real phone recordings** | `python -m taalmel_analysis.cli analyze ... --ref-media ... --reh-media ...` | sensible BPM/offset | tested only on generated click tracks (test 1 includes it) | **NOT RUN** (real audio) |
| 25 | Amplify Hosting | `docs/AWS_DEPLOYMENT.md` §10 | site live | no AWS | **NOT RUN** |
| 26 | Windows PowerShell scripts | `scripts\preflight.ps1`, `scripts\download_models.ps1` | run cleanly | no Windows in the sandbox | **NOT RUN** |
| 27 | Hindi wording quality | native speaker review | natural, correct | AI-drafted | **NOT RUN** (human task) |

## Bugs found and fixed while testing (for transparency)
1. Audio offset was off by a whole beat on repetitive music. Switched from onset-envelope correlation to log-mel spectrogram correlation weighted by overlap.
2. Mirror detection was too strict for mostly symmetric dances (needed more than 5 degrees of difference). Changed to a ratio of 0.8 plus at least 2 degrees.
3. The local server could not import the analysis package when it wasn't pip-installed. Added packaging files plus a path fallback.
4. `PackageType` in SAM `Globals` is not allowed (cfn-lint). Moved it into each function.
5. Test helpers imported from `conftest` collided when all suites ran together. Moved them into uniquely named helper modules.
6. Coaching sentences after the first started in lowercase. Capitalised the templates.

## How to verify locally (summary)
See `docs/TESTING.md`. Paste your own results (especially tests 19-27) into this file before submitting.
