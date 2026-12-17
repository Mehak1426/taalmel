# Testing guide

| Suite | Command (repo root, venv active) | What it proves | What it does NOT prove |
|---|---|---|---|
| Analysis unit/behaviour | `python -m pytest analysis\tests -q` | maths, mirror, DTW band, timing, confidence, audio (real FFmpeg + librosa on generated click tracks), adaptation, splice | real-world accuracy on human videos |
| Backend | `python -m pytest backend\tests -q` | routes, auth, ownership, uploads, async jobs, duplicates, timeouts, limits, Bedrock success + every failure path (fake client), adapt/practice; moto S3/DynamoDB | that real AWS is configured correctly |
| Contracts | `python -m pytest tests\integration -q` | every fixture/library file/example matches the JSON schemas | |
| Frontend | `cd frontend; npm test` | validation, polling, API client, full UI flow with a fake client, error states | real browser rendering, real MediaPipe |
| Frontend build | `cd frontend; npm run build` | the app compiles for production | |
| API smoke (local) | `python scripts\smoke_test_api.py --base-url http://127.0.0.1:8787` | every endpoint over real HTTP incl. multipart uploads | AWS |
| API smoke (AWS) | `python scripts\smoke_test_api.py --base-url <ApiUrl>` | **the deployed stack really works** | |
| Bedrock | `python scripts\bedrock_smoke_test.py --region .. --model-id .. --profile ..` | your account can call your model | |
| Browser E2E | see `tests/e2e/test_ui_flow.py` docstring | whole journey in real Chrome, Hindi, phone width, keyboard | own-video extraction |
| SAM lint | `cfn-lint infra\template.yaml` | template structure | deployability in your account |

Manual checks the automated suites cannot do: own-video extraction in the browser, audio sync on real phone recordings, the Hindi wording (native speaker), and the deployed Amplify + AWS flow.
