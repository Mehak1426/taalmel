# Diksha's guide: backend, AWS infrastructure, Bedrock, cloud evidence

**You own:** `backend/`, `infra/`, the AWS account setup, Bedrock, the AWS section of the writeup. In the video you narrate 2:05-2:40 (real AWS processing).
**Branch:** `feature/backend-diksha`

## What already exists (AI-generated, now yours to verify and own)
| File | What it does |
|---|---|
| `backend/src/taalmel_backend/app.py` | routes (regex, no framework), request handling shared by Lambda and the local server, worker event guard |
| `.../api/handler.py`, `.../worker/handler.py` | Lambda entry points |
| `.../services/sessions.py` | anonymous sessions: random id + secret token (hashed, constant-time compare) |
| `.../services/uploads.py` | presigned POST (size + type enforced by S3), key ownership checks |
| `.../services/jobs.py` | async jobs: queued -> running via **conditional update**, timeout detection, per-session job limit |
| `.../services/runner.py` | worker: loads poses, tries audio sync, calls Bhavagna's `analyze` unchanged |
| `.../services/coach.py` | Bedrock Converse + validation + template fallback + cache |
| `.../services/adapt_service.py` | /adapt, decision, /practice (splices the accepted move) |
| `.../services/storage.py`, `table.py` | S3/DynamoDB vs local files, same interface |
| `.../local_server.py` | the whole backend on your laptop, no AWS |
| `backend/Dockerfile`, `infra/template.yaml` | Lambda image + SAM stack |

## Reading before coding (about 1 hour)
- What is SAM: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam.html
- Lambda container images: https://docs.aws.amazon.com/lambda/latest/dg/images-create.html
- Bedrock Converse API: https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html
- S3 presigned URLs: https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html
- AWS Budgets: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html

## Run your module alone (no AWS needed)
```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest backend\tests -q             # ~50 tests: local mode + moto (fake S3/DynamoDB) + fake Bedrock
cd backend\src; python -m taalmel_backend.local_server     # then in another terminal:
python scripts\smoke_test_api.py --base-url http://127.0.0.1:8787
```
- **Stub mode** (wiring tests before the real engine is ready): set `TAALMEL_ANALYSIS_IMPL=stub` in `backend/.env`. Results are marked `is_stub: true` and must never be demoed.
- **Sample mode:** `POST /jobs {"sample": "rehearsal_late"}` runs the REAL engine on synthetic poses. That is good for a Day-1 "real AWS job" check, but label it as sample data.
- moto tests prove the code paths, **not** that AWS works. Only the deployed smoke test does.

## Run the Lambda image locally (Thu 16-19, with Bhavagna)
```powershell
cd infra
sam build
sam local invoke WorkerFunction --event ..\backend\tests\events\worker_ignored.json
```
Expected: `{"status": "ignored"}`. That proves the image starts and imports numpy/scipy/librosa. A full local API needs S3/DynamoDB, so test the real flow after `sam deploy`.

## Day-by-day
**Wed 16 (done or do now):** AWS account, MFA, IAM users, budgets, region, Bedrock playground check (`docs/AWS_DEPLOYMENT.md` §1-5).
**Thu 17**
- 09-12 `sam build` + `sam deploy` (§6-7). **Checkpoint 12:00: `/v1/health` answers from AWS.** If not, Bhavagna pairs with you.
- 13-19 run `scripts\smoke_test_api.py` against AWS; check S3 private/lifecycle, DynamoDB items, logs (§8); run `scripts\bedrock_smoke_test.py`.
**Fri 18**
- 09-12 run real uploaded-pose jobs; 13-19 switch on Bedrock (§9) with Mehak's prompt (`contracts/coaching/prompt.md`); check `fallback_reason` in coaching responses; watch Billing.
**Sat 19**
- 09-12 /adapt against real results; 13-19 /practice; CORS for the Amplify URL (§11); permissions and spending check; 19-21 joint bug hunt.
**Sun 20**
- 09-12 failure tests (wrong token, other session's key, oversized upload, stuck job); freeze 12:00; 13-15 record AWS evidence (`docs/DEMO_SCRIPT.md`); draft the AWS section, costs and AI-tool disclosure by 16:00; scan the repo for secrets (`git grep -nE "AKIA|aws_secret|BEGIN PRIVATE KEY"` must find nothing).

## Things to know
- **Recursion guard:** only the API function may invoke the worker; the worker's IAM role has no `lambda:InvokeFunction`, and `RecursiveLoop: Terminate` is set. Don't add an invoke permission to the worker.
- **Duplicates:** async retries are 0, and the conditional `queued -> running` update makes a duplicate event a no-op (tested).
- **Logs:** never log request bodies, pose data, tokens or presigned URLs. The handler logs method, path prefix and status only.
- **Bedrock model id:** copy it from the console; `ValidationException` usually means the ID or region is wrong (`docs/TROUBLESHOOTING.md`).
- **Changing the API:** edit `contracts/openapi.yaml` + schemas in a PR that all three approve (CODEOWNERS).

## Done when
- [ ] Deployed smoke test ALL PASSED (with Bedrock on, or a documented reason it is off)
- [ ] Bucket private, lifecycle 3 days, CORS limited to localhost + Amplify
- [ ] Budget alerts active; spend checked at the 20:00 standup each day
- [ ] AWS evidence recorded for the video; AWS writeup section drafted
