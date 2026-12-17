# TaalMel - writeup draft
> DRAFT. Replace every `[[...]]` with verified facts. Delete any sentence that is not true of the final build.

## Problem
Winter is wedding season. Families learn sangeet choreography from videos, with no one to say which arm is wrong, who is half a beat late, or what to do when a step is simply too hard.

## Who it's for
Families and friends rehearsing a wedding or sangeet dance, especially beginners and older relatives.

## What TaalMel does
Upload the reference dance and your rehearsal. TaalMel finds the dancer in both (in the browser), lines them up using the music, and shows posture and timing differences **count by count**, in English or Hindi. It handles learners who copy the video like a mirror, and it says "not visible" instead of inventing a score.
**The dance adapts to you:** flag a hard section and TaalMel suggests a simpler move from a curated library. The move fits the same counts and joins smoothly to the steps around it. You preview both side by side, accept or keep the original, and practise against the new version.

## How it's built
- Browser: React + Vite, MediaPipe Pose Landmarker (33 landmarks, ~15 fps).
- Analysis (Python): hip/torso normalisation, joint angles, mirror check, banded DTW for posture, separate speed-profile timing on original timestamps, confidence rule, deterministic adaptation with time-warp fitting. See `docs/ANALYSIS_METHOD.md`.
- Validation: [[summarise docs/VALIDATION_PROCEDURE.md tables with your measured results, including misses]].

## Where AWS fits
| Service | Role |
|---|---|
| Amazon S3 | private uploads via presigned POST, results; auto-delete after 3 days |
| Amazon API Gateway (HTTP API) | HTTPS API with CORS and throttling |
| AWS Lambda (container images) | API + asynchronous analysis worker running our Python engine |
| Amazon DynamoDB | sessions, job status, coaching cache |
| Amazon Bedrock | turns measured differences into coaching ([[model id]]); sees numbers only, never video |
| AWS SAM | infrastructure as code (`infra/template.yaml`) |
| AWS Amplify Hosting | frontend hosting with CI from GitHub |
| Amazon CloudWatch | logs (7-day retention) |
Cost during the hackathon: [[from Billing]].

## Limitations (honest)
2D angles from one camera; one dancer per clip; thresholds are defaults calibrated on our own clips, not a validated accuracy figure; Tamil and other languages are not yet reviewed; the movement library is small ([[N]] moves, [[M]] recorded by us).

## Future work
More recorded moves (with consent), more reviewed languages, group rehearsals, voice coaching.

## Team
Bhavagna (analysis, adaptation, library, technical evidence) - Diksha (AWS, backend, Bedrock) - Mehak (frontend, wording, UX, video).

## AI tools used
[[Copy from AI_USAGE.md: e.g. "Claude (Anthropic) generated the initial codebase and documentation on 17 Dec 2026; [[other tools]] ..."]]. TaalMel itself uses Amazon Bedrock at runtime for coaching text.
