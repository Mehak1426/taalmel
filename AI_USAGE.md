# AI usage disclosure

The Winter Hacks rules allow AI coding tools and require the team to **list the ones used in the writeup**. This file is the honest record. Keep it up to date; do not remove entries.

## A. AI tools used to BUILD TaalMel (development)
| Tool | Who used it | When | What it did | Parts substantially AI-generated |
|---|---|---|---|---|
| Claude (Anthropic), in the claude.ai app (Claude Opus 5.5) | Bhavagna (prompted on behalf of the team) | 17 Dec 2026, after the 08:00 IST start | Generated the **initial codebase** from the team's own planning documents (concept brief, final workload PDF) and the official rules: analysis engine, synthetic fixtures and move library, backend, SAM template, Dockerfile, React frontend, tests, scripts and all documentation. It ran the tests it could in its sandbox (see TEST_REPORT.md) | Essentially all files in the initial commit |
| Claude (Anthropic) | Bhavagna | 13-16 Dec 2026 (before the event) | Idea brainstorming, planning documents and workload distribution (planning only, no project code) | none in the repo |
| [[add any other tool, e.g. ChatGPT, GitHub Copilot, Cursor]] | [[who]] | [[when]] | [[what]] | [[files]] |

**Human responsibility:** each teammate has reviewed, run, tested and modified the code in their area, and can explain it:
- [ ] Bhavagna - `analysis/`, `library/`
- [ ] Diksha - `backend/`, `infra/`
- [ ] Mehak - `frontend/`, `contracts/coaching/`
Record significant human changes in the git history (commit messages) and summarise them in the writeup.

## B. AI services INSIDE the product (runtime)
| Service | Role | Data it receives |
|---|---|---|
| Amazon Bedrock ([[model id]]) | turns measured differences into coaching text; rephrases the adaptation summary | structured findings only (count numbers, joint names, directions, lag in ms). No video, images or pose coordinates |
| MediaPipe Pose Landmarker (Google, open-source model) | finds 33 body landmarks in each video frame, in the browser | the video frames, on the user's device |

Bedrock output is validated and labelled in the UI ("Written by Amazon Bedrock..." vs "Standard tips..."). Template text is never presented as AI-generated, and AI text is never presented as human-written.
