# Security and privacy

## What we protect and how
| Risk | Control | Where |
|---|---|---|
| Someone reads another person's videos/results | Random 128-bit session id + 256-bit secret token; only a SHA-256 hash is stored; constant-time compare; every object key must start with `sessions/<your id>/` and is checked before use; the same "not found" answer whether a file is missing or belongs to someone else | `services/sessions.py`, `services/uploads.py` |
| Public exposure of uploads | S3 Block Public Access (all 4), bucket-owner-enforced, TLS-only bucket policy, SSE-S3 encryption; uploads only via 5-minute presigned POST | `infra/template.yaml` |
| Oversized/wrong files and cost abuse | Size + content type enforced by S3 in the presigned POST policy; checked again (head) before a job; 25 jobs/session; API throttling; 5-min worker timeout | `uploads.py`, `jobs.py`, template |
| Duplicate or looping processing | Conditional `queued -> running`; async retries 0; worker has no Lambda-invoke permission; `RecursiveLoop: Terminate` | `jobs.py`, template |
| Prompt injection through data | Only structured numbers/enums go to Bedrock; the prompt says data is data; output is schema-validated (counts must exist, language checked), otherwise templates are used | `services/coach.py`, `contracts/coaching/prompt.md` |
| Secrets in Git | `.gitignore` (.env, samconfig.toml, models, videos); `.env.example` placeholders only; secret scan before submission | root |
| Sensitive logs | Logs never contain bodies, pose data, tokens or presigned URLs | `api/handler.py`, `local_server.py` |
| Data retention | S3 lifecycle deletes `sessions/` after 3 days; DynamoDB TTL `expires_at` (3 days); the browser keeps the token in memory only | template, `sessions.py` |
| CORS | Only listed origins (localhost + your Amplify URL) for the API and S3 POST | template parameter `AllowedOrigins` |

## Third-party processing the user should know about
- **MediaPipe Tasks (browser):** according to its bundled NOTICE (`frontend/node_modules/@mediapipe/tasks-vision/NOTICE`), input images and video are processed **on the device** and are not sent to Google, but the library **sends API performance and usage metrics to Google**. The app footer says this. The NOTICE makes the app developer responsible for informed consent where the law requires it.
- **Model file:** by default the browser downloads the pose model from Google's storage. Host it yourself to avoid that (`docs/MEHAK_GUIDE.md`).
- **Amazon Bedrock:** receives only structured findings (counts, joint names, directions, lag in ms), never video or pose coordinates.

## Consent and dignity
- The upload screen asks the user to confirm that everyone in the videos agreed to be recorded and analysed.
- Feedback describes **movements**, never bodies; no body-shape scores; adaptations are optional; no medical or safety claims.
- Private team recordings stay in `tests/fixtures/private/` (git-ignored) and out of the public repo. Show people in the demo video only with their permission.

## Not included (deliberately, for a 4-day prototype)
User accounts/login, a manual "delete my data now" button (P2), WAF. The 3-day automatic deletion covers retention.
