# Mehak's guide: frontend, wording, UX, Amplify, video and writeup

**You own:** `frontend/`, the feedback wording in `contracts/coaching/` (templates + Bedrock prompt), Amplify Hosting, the demo video edit, README and writeup assembly. In the video you record the walkthrough and do the 2:40-2:55 close.
**Branch:** `feature/frontend-mehak`

## What already exists (AI-generated, now yours to verify and own)
| File | What it does |
|---|---|
| `frontend/src/App.jsx` | screens and flow: upload -> processing -> results -> adapt -> practice |
| `src/components/UploadScreen.jsx` | file checks, consent, music-sync option, manual timing, sample picker |
| `src/components/ResultsScreen.jsx`, `DualPlayer.jsx`, `SkeletonCanvas.jsx` | side-by-side players, skeleton overlays, sync by music offset |
| `src/components/CountTimeline.jsx` | colour-coded counts, flagging a section |
| `src/components/AdaptScreen.jsx`, `LoopingPreview.jsx` | original vs simpler move, steps, accept/keep |
| `src/components/PracticeScreen.jsx` | before/after scores for the adapted section |
| `src/lib/extractPoses.js` | MediaPipe pose extraction **in the browser** (~15 fps, real timestamps) |
| `src/api/client.js` / `mock.js` | real API (presigned POST uploads, polling every 2 s with timeout and cancel) / sample-data mock |
| `src/i18n.js` | English + Hindi UI text (**Hindi needs a native-speaker check**) |
| `contracts/coaching/templates.en.json`, `templates.hi.json`, `prompt.md` | coaching wording and the Bedrock prompt (yours) |

## Reading before coding (about 1 hour)
- MediaPipe Pose Landmarker for web: https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/web_js
- Vite: https://vite.dev/guide/
- Canvas tutorial (MDN): https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API/Tutorial
- Amplify Hosting getting started: https://docs.aws.amazon.com/amplify/latest/userguide/getting-started.html

## Run the frontend alone (no backend at all)
```powershell
cd frontend
npm install
npm run dev          # http://localhost:5173, mock mode by default (frontend/.env.local)
npm test             # ~17 tests (Vitest + Testing Library)
npm run build        # production build into frontend/dist
```
**Mock mode** shows only the sample data, computed earlier by the real engine on synthetic stick figures. A yellow banner says so. It is for development only and is never evidence of AWS processing.
**API mode** (`VITE_API_MODE=api` in `.env.local`): point `VITE_API_BASE_URL` at the local backend (`http://localhost:8787`) or the AWS ApiUrl. Restart `npm run dev` after editing `.env.local`.

Browser end-to-end test (optional, needs Python Playwright):
```powershell
pip install pytest playwright; python -m playwright install chromium
npm run build; npx vite preview --port 4173      # keep running
python -m pytest ..\tests\e2e -q                 # from frontend\, or tests\e2e from the root
```

## Day-by-day
**Thu 17**
- 08-12 Create the GitHub repo if Bhavagna hasn't (START_HERE Part B). Run mock mode and look at every screen on desktop and phone (DevTools > device toolbar).
- 13-19 Test browser extraction with a short clip of yourself in API mode against the local backend: Upload -> processing shows "Finding the dancer..." with a percentage. **Deploy on Amplify today** (`docs/AWS_DEPLOYMENT.md` §10) once Diksha has an ApiUrl. Until then, deploy in mock mode to check hosting works.
**Fri 18**
- 09-10:30 **First:** review `templates.en.json`, `templates.hi.json` and `prompt.md` and hand them to Diksha (PR) by 12:00. Fix Hindi with a native speaker; change `review_status` to `reviewed-by-<name>-<date>`.
- Then the result screens with real API results; low-confidence and error states.
**Sat 19**
- Adapt screen with real data; phone layout; write a small API check (or use `scripts/smoke_test_api.py`); Tamil only after a fluent speaker checks a `templates.ta.json` (copy `templates.hi.json` and translate; then set `TAALMEL_ENABLE_TAMIL=true` and add Tamil to `src/i18n.js`). 19-21 joint bug hunt.
**Sun 20**
- 09-12 fresh-browser tests, contrast, captions; freeze at 12:00. 13-15 record the walkthrough (`docs/DEMO_SCRIPT.md`). 15-18 edit the video (under 2:55) and assemble the README and writeup from the 16:00 drafts. 18-21 upload to YouTube, test the link signed out, coordinate submission.

## Wording rules
- Describe **movements** ("lift your left arm a little higher"), never bodies.
- One short sentence per tip; at most two tips per count (the engine already limits this).
- Every template placeholder in `{braces}` must stay. Run `python -m pytest backend\tests\test_coach.py -q` after editing templates.
- Label Bedrock vs template honestly (the UI already does, from `coaching.source`).

## Common errors
| Problem | Fix |
|---|---|
| "Could not reach the TaalMel server" | backend not running, or wrong `VITE_API_BASE_URL`; restart `npm run dev` after editing `.env.local` |
| CORS error in DevTools | add your origin to the backend allowed origins (local: `TAALMEL_ALLOWED_ORIGIN` in `backend/.env`; AWS: `AllowedOrigins` parameter) |
| Pose extraction stuck at 0% | first load downloads the ~6 MB model from Google; check DevTools > Network, or host it yourself (`scripts/download_models.ps1`, then `VITE_POSE_MODEL_URL=/models/pose_landmarker_lite.task` and copy the file into `frontend/public/models/`) |
| `MediaPipe is not installed` on `npm run dev` | run `npm install` in `frontend/` |

## Done when
- [ ] Amplify URL works in API mode with the real AWS backend
- [ ] Hindi reviewed by a native speaker; Tamil only if reviewed
- [ ] Phone layout checked; keyboard can operate the timeline
- [ ] Video under 2:55, link works signed out; README and writeup assembled
