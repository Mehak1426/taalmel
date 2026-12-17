# TaalMel - the dance coach that adapts the dance to you

**Winter Hacks 2026 (WeMakeDevs x AWS Builder Center)** - a multilingual, adaptive dance coach for families rehearsing sangeet and wedding dances this winter.

Upload the reference dance and your rehearsal. TaalMel finds the dancer in both (in the browser), lines them up using the music, and shows **posture** and **timing** differences count by count, in **English or Hindi**. When a step is too hard, **flag the section**: TaalMel proposes a simpler move that fits the same counts, previews it side by side, and lets you accept it or keep the original, then practise against the new version.

```mermaid
flowchart LR
  B[Browser: React + MediaPipe] -- presigned POST --> S3[(S3, private, 3-day expiry)]
  B -- HTTPS + session token --> G[API Gateway] --> A[Lambda API]
  A -- async --> W[Lambda worker: Python engine]
  A <--> D[(DynamoDB)]
  W <--> S3
  W --> D
  A -- findings only --> R[Amazon Bedrock]
```

## Quick start (local, no AWS)
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt; pip install -e analysis -e backend
python -m pytest analysis\tests backend\tests tests\integration -q
cd backend\src; python -m taalmel_backend.local_server        # terminal 2
cd frontend; npm install; npm run dev                          # terminal 3 -> http://localhost:5173
```
**New here? Read [`docs/START_HERE.md`](docs/START_HERE.md)** (every step, for Windows + VS Code).

## Repository
| Folder | What | Owner |
|---|---|---|
| `analysis/` | pose comparison, timing, mirror, confidence, adaptation (pure Python) | Bhavagna |
| `library/` | curated simpler moves (+ schema) | Bhavagna |
| `backend/` | API + async worker (Lambda) + local server | Diksha |
| `infra/` | AWS SAM template | Diksha |
| `frontend/` | React app, browser MediaPipe, Amplify | Mehak |
| `contracts/` | OpenAPI, JSON schemas, examples, coaching wording | all |
| `tests/` | shared fixtures, contract tests, browser E2E | all |
| `scripts/` | preflight, smoke tests, fixture generators | all |
| `docs/` | guides, deployment, testing, compliance, demo | all |

## Key documents
[START_HERE](docs/START_HERE.md) - [Architecture](docs/ARCHITECTURE.md) - [Analysis method](docs/ANALYSIS_METHOD.md) - [API](docs/API.md) - [AWS deployment](docs/AWS_DEPLOYMENT.md) - [Testing](docs/TESTING.md) - [Troubleshooting](docs/TROUBLESHOOTING.md) - [Security & privacy](docs/SECURITY_PRIVACY.md) - [Costs](docs/COST_ESTIMATE.md) - [Demo script](docs/DEMO_SCRIPT.md) - [Judging alignment](docs/JUDGING_ALIGNMENT.md) - [Hackathon compliance](docs/HACKATHON_COMPLIANCE.md) - [Decisions](docs/DECISIONS.md) - [Traceability](docs/REQUIREMENTS_TRACEABILITY.md) - [Status](PROJECT_STATUS.md) - [Test report](TEST_REPORT.md) - [AI usage](AI_USAGE.md) - [Third-party notices](THIRD_PARTY_NOTICES.md)
Teammate guides: [Bhavagna](docs/BHAVAGNA_GUIDE.md) - [Diksha](docs/DIKSHA_GUIDE.md) - [Mehak](docs/MEHAK_GUIDE.md)

## Honesty notes
- Sample data in this repo is **synthetic stick figures**, labelled as such everywhere.
- The initial codebase was generated with an AI tool during the event; see `AI_USAGE.md`.
- Scores use engineering defaults, not a validated accuracy figure; see `docs/VALIDATION_PROCEDURE.md` for the team's measured results.

MIT licence. Built by Bhavagna, Diksha and Mehak.
