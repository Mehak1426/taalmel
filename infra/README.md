# infra/ - AWS SAM template (owner: Diksha)

`template.yaml` creates, when you run `sam deploy` (never automatically):

| Resource | Why | Cost model |
|---|---|---|
| HTTP API (API Gateway v2) | public HTTPS entry point, CORS, throttling (10 req/s, burst 20) | per request |
| ApiFunction (Lambda, container image, 1 GB, 29 s) | sessions, uploads, jobs, coach, adapt, practice | per request + duration |
| WorkerFunction (Lambda, same image, 2 GB, 5 min, async retries 0) | runs the analysis; has **no** permission to invoke Lambda (loop-proof) | per duration |
| S3 bucket (private, encrypted, TLS-only, CORS POST only, 3-day expiry on `sessions/`) | videos, pose files, results | per GB stored, tiny here |
| DynamoDB table (on-demand, TTL `expires_at`) | sessions, jobs, coaching cache, adaptations | per request |
| Log groups (7-day retention) | debugging | per GB ingested |

No EC2, NAT gateway, SageMaker endpoint or anything else that runs all the time.

Lint: `cfn-lint template.yaml` (run in CI too). Deploy: see `docs/AWS_DEPLOYMENT.md`.
