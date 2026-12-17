# Four-day plan, now that the codebase exists

The agreed checkpoints stay the same; the work shifts from *writing* to **verifying, calibrating, deploying and owning**. AI-generated code is not "done" until a human has run it, read it and can explain it.

Standups **08:00, 13:00, 20:00** - merges **13:00, 20:00** - meals and 8 hours of sleep - stuck 60-90 min: tell the team and take the fallback.

## Right after cloning (everyone, ~1 hour)
1. START_HERE Steps 6-20 on your laptop: tests pass, sample journey works.
2. Read your own guide and `docs/ARCHITECTURE.md`.
3. Skim your module's code top to bottom; write down anything you can't explain and ask at 13:00.

## Critical path
AWS account + Bedrock access (Diksha) -> `sam deploy` (Diksha, Bhavagna pairs) -> deployed smoke test -> Amplify URL + CORS (Mehak + Diksha) -> real clips through the deployed app (Bhavagna) -> video (all).
Everything else can happen in parallel on local mode.

| Day | Bhavagna | Diksha | Mehak | 20:00 checkpoint (deployed) |
|---|---|---|---|---|
| Thu 17 | record clips; Python extraction; first real-clip analysis | deploy stack by 12:00; smoke test; Bedrock smoke | repo, CODEOWNERS, browser extraction on own clip, Amplify deploy | upload + skeleton; one real AWS job; Bedrock answers; frontend live |
| Fri 18 | calibrate on real clips; validation table 1 | Bedrock on; real jobs; spending check | review/fix En+Hi wording (by 12:00); results UX with real data | comparison + En/Hi feedback on deployed site |
| Sat 19 | record library moves; adaptation on real section; practice clip | /adapt + /practice live; CORS; failure tests | adapt screen polish; phone; non-team user test | one real alternative, preview, accept/keep; 19-21 joint bug hunt |
| Sun 20 | fixes; film; technical writeup | AWS evidence; AWS writeup; secret scan | walkthrough; edit; README/writeup; upload | 12:00 freeze, 18:00 review, submit by 21:00 |

## Fallbacks (decide at the next standup, don't drift)
| Blocked on | Fallback |
|---|---|
| Docker/`sam build` on all laptops | build from GitHub Actions (AWS_DEPLOYMENT.md "Fallback"), or deploy from the one laptop where Docker works |
| Bedrock access | ship with templates (`source: template` is shown honestly); keep trying in parallel |
| Browser extraction on some phones' videos | Python extraction (Bhavagna) + say so in the demo |
| Audio sync on real recordings | manual BPM/first beat/offset (UI already supports it) |
| Repeat practice | cut (P1); keep accept/keep original |
| DTW | beat-aligned comparison (set `dtw_band_beats` near 0) |
