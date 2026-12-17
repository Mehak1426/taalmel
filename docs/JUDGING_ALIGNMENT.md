# Judging criteria -> what we built -> evidence to show

| Criterion (official) | TaalMel feature | Evidence in video / repo |
|---|---|---|
| **Idea and impact**: who it's for, why this season | Families rehearsing sangeet/wedding dances in winter wedding season; beginners who struggle with hard steps | 0:00-0:20 story; writeup "Problem/Target users". Don't claim no similar product exists: say what is different (adaptation, mirror handling, Hindi coaching). |
| **Built on AWS** (mandatory to win a prize; must be visible in the video) | S3 (private uploads, lifecycle), API Gateway HTTP API, Lambda container images (API + async worker), DynamoDB (jobs, sessions, cache), Bedrock (coaching), CloudWatch, SAM, Amplify Hosting | 2:05-2:40 console walk-through; `infra/template.yaml`; deployed smoke test output. Each service has a job; none is decorative. |
| **Design and usability**: can a stranger use it? | 4 clear screens, colour-coded count timeline with legend, sample mode, Hindi UI, mobile layout, keyboard access | 0:20-2:05 walkthrough; ask a non-team friend to try it on Saturday and fix what confuses them |
| **Execution**: does it work? | Core flow end to end; 150+ automated tests; real browser E2E; deployed smoke test | `TEST_REPORT.md`; live demo footage, no mock mode in the video |
| **Demo video** (3 min, no live demo) | Script in `docs/DEMO_SCRIPT.md` | Under 3:00, captions, link tested signed out |

The memorable innovation is **"the dance adapts to you"**: a deterministic, explainable choice from a curated library, time-fitted to the same beats, previewed side by side, accepted or rejected by the learner, then practised against the updated reference.
