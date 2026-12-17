# Cost estimate (assumptions stated; check the AWS pricing pages for your region)

**Budget alerts ($10/$25/$50) are notifications, not caps.** Check Billing daily at the 20:00 standup.

## Assumptions for the 4-day hackathon
- About 300 analysis jobs in total (testing + demo), clips of 60 s or less, pose JSON under 1 MB, videos under 50 MB.
- About 600 coaching/adaptation calls; Bedrock enabled with a small model, max 600 output tokens.

| Service | What drives cost | Rough expectation for the hackathon |
|---|---|---|
| Lambda | GB-seconds: worker ~2 GB x ~10-40 s per job; API ~1 GB x <1 s | Lambda has an always-free monthly allowance (1M requests, 400,000 GB-s). 300 jobs x 2 GB x 40 s = 24,000 GB-s, well inside it |
| API Gateway HTTP API | per million requests | a few thousand requests: cents at most |
| S3 | GB-month stored + requests | under 2 GB for 3 days, then deleted by the lifecycle rule: cents |
| DynamoDB on-demand | read/write requests | tens of thousands of small requests: cents (always-free tier may cover it) |
| ECR | image storage (~1.5-2 GB) | roughly $0.10 per GB-month: well under $1 |
| CloudWatch Logs | GB ingested (7-day retention) | small (we never log pose data) |
| Bedrock | input + output tokens of your model | small models cost fractions of a cent per call; 600 calls is likely well under $5. **Verify on the Bedrock pricing page for your model** |
| Amplify Hosting | build minutes + data served | small for a demo |

**Likely total: a few dollars, comfortably inside the new-account credits.** These are planning estimates, not measurements. Record the real numbers from Billing in the writeup.

## Things that would cost real money (we don't create them)
EC2/Lightsail left running, NAT gateways, SageMaker endpoints, OpenSearch, provisioned concurrency, GPUs.

## Safeguards built in
Per-session job limit (25), API throttling (10 req/s, burst 20), upload size limits enforced by S3, worker timeout 5 min, async retries 0, 3-day expiry, coaching cache, 7-day log retention.
