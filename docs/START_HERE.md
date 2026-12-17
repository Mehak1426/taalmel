# START HERE: from ZIP file to a working TaalMel on your laptop

This guide assumes **Windows 10/11 + VS Code + PowerShell**. macOS/Linux commands are given where they differ.
Every step says **who** runs it, **where** (folder), the **command**, what **success** looks like, and what to do if it **fails**.

> Total time for the first person (Bhavagna, who received the ZIP): about 30-45 minutes.
> The other two: about 20 minutes each after the GitHub repository exists.

**Golden rule:** after Step 21 the GitHub repository is the ONLY copy you work on. Never edit three separate ZIP copies and try to merge them by hand. Git does the merging for you and keeps an honest history, which the hackathon rules require.

---

## Part A - One laptop: get it running (Bhavagna)

### Step 1. Download the ZIP
Download `TaalMel_WinterHacks2026.zip` from the Claude chat. It goes to your **Downloads** folder.

### Step 2. Choose a project folder
Use a short path **without spaces** (long paths and spaces cause tool errors on Windows), for example `C:\dev`.
Open PowerShell (Start menu, type *PowerShell*, Enter):
```powershell
mkdir C:\dev -Force
```
Success: no error (a folder listing may print).

### Step 3. Extract the ZIP
In File Explorer, right-click the ZIP, choose **Extract All...**, and set the destination to `C:\dev`. You should get `C:\dev\TaalMel\README.md`.
If you see `C:\dev\TaalMel_WinterHacks2026\TaalMel\...`, move the inner `TaalMel` folder up to `C:\dev\TaalMel`.

### Step 4. Open VS Code
Start Visual Studio Code.

### Step 5. Open the project folder
**File > Open Folder...**, select `C:\dev\TaalMel`, click **Select Folder**. If asked "Do you trust the authors?", click **Yes**.

### Step 6. Open the integrated terminal
**Terminal > New Terminal** (or press Ctrl+`). A panel opens at the bottom.

### Step 7. Check the terminal type
The dropdown at the top right of the terminal panel must say **powershell**. If it says *cmd* or *bash*, click the arrow next to **+** and choose **PowerShell**.
All commands in this guide are PowerShell unless marked macOS/Linux.

### Step 8. Check where you are
```powershell
pwd
```
Success: `C:\dev\TaalMel`. If not: `cd C:\dev\TaalMel`.

### Step 9. Run the prerequisite check (required)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\preflight.ps1
```
Success: a table with **OK** for Git, Node.js, npm, Python and pip, then "Required tools are ready."
- **MISSING** lines show where to download the tool. Install it, **close and reopen VS Code** (so PATH updates), and run the check again.
- Python must be **3.11 or 3.12** (3.13 is not supported by librosa's dependencies yet). You have 3.11.9, which is fine.
- Node.js must be **20.19+ or 22.12+**. Your 24.16 is fine.
- Docker, AWS CLI and SAM CLI are **optional** for now. Only Diksha needs them, in Part D.

macOS/Linux: `bash scripts/preflight.sh`

### Step 10. Install the analysis engine and backend (Python)
**Who:** everyone who runs the backend or analysis (Bhavagna and Diksha; Mehak only if she wants the local backend).
**Where:** `C:\dev\TaalMel`
```powershell
python -m venv .venv
```
Success: no output; a `.venv` folder appears. This is a private Python environment, so nothing is installed globally.

### Step 11. Create the virtual environment: done in Step 10. Next, activate it
```powershell
.\.venv\Scripts\Activate.ps1
```
Success: your prompt starts with `(.venv)`.
- **Error "running scripts is disabled on this system":** run this once, then activate again:
  `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` (answer **Y**). This only affects your user account.
- macOS/Linux: `source .venv/bin/activate`

**Every time you open a new terminal, activate again** (look for `(.venv)`).

### Step 12. Install the Python packages
```powershell
python -m pip install --upgrade pip
pip install -r backend\requirements-dev.txt
pip install -e analysis -e backend
```
Success: ends with `Successfully installed ...`. It downloads about 250 MB (numpy, scipy, librosa, numba, boto3, moto).
If it fails: see `docs/TROUBLESHOOTING.md` -> "pip install fails".

### Step 13. Configure environment files
```powershell
Copy-Item backend\.env.example backend\.env
Copy-Item frontend\.env.example frontend\.env.local
```
Leave the defaults for now: the backend runs in **local** mode (no AWS) and the frontend in **mock** mode (sample data only). You will change one line in Step 18.

### Step 14. Models
Nothing to download for the basic setup: the website loads Google's MediaPipe pose model in the browser.
Only if you will extract poses with **Python** (Bhavagna's Day-1 task), run:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\download_models.ps1
pip install -r analysis\requirements-extract.txt
```
This adds about 6 MB for the model and about 150 MB for MediaPipe and OpenCV.

### Step 15. Run the tests once (proves your install works)
```powershell
python -m pytest analysis\tests backend\tests tests\integration -q
```
Success: `... passed` and no failures (about 150 tests, under 30 seconds).

### Step 16. Start the local backend
Open a **second terminal** (click **+** in the terminal panel), activate the venv (Step 11), then:
```powershell
cd backend\src
python -m taalmel_backend.local_server
```
Success:
```
TaalMel local backend on http://127.0.0.1:8787  (data: C:\dev\TaalMel\.local-data)
```
Leave this terminal running. Check http://127.0.0.1:8787/v1/health in a browser: it should show `"status": "ok"`.

### Step 17. Start the frontend
Open a **third terminal** (no venv needed):
```powershell
cd frontend
npm install
npm run dev
```
`npm install` downloads about 120 MB into `frontend\node_modules` (git-ignored).
Success: `Local: http://localhost:5173/`.

### Step 18. Open the app
Open http://localhost:5173. You should see the TaalMel upload page in **mock mode** (sample data only).
To use the **local backend** instead, edit `frontend\.env.local`:
```
VITE_API_MODE=api
VITE_API_BASE_URL=http://localhost:8787
```
Then stop the frontend (Ctrl+C in that terminal) and start it again with `npm run dev`.

### Step 19. First smoke test (every endpoint)
In the venv terminal, from `C:\dev\TaalMel`:
```powershell
python scripts\smoke_test_api.py --base-url http://127.0.0.1:8787
```
Success: every line says `[PASS]` and the last line says `RESULT: ALL PASSED`.

### Step 20. The complete sample journey in the browser
1. Under "No videos yet? Try a sample", choose **Wrong arm on counts 9-12** and click **Try sample**.
2. Results: the scores, the two skeletons, red counts 9-11, and the coaching tips.
3. Switch the language to **हिन्दी**: the tips change to Hindi.
4. Click **Flag a hard section**, click count **17**, then **Find a simpler move (17-20)**.
5. You see the original turn and the simpler "Side step with clap" side by side. Click **Use the simpler move**, then **Practise again**, then **Use the sample practice clip**.
6. A before/after table appears.

**Step 20 done = the project works on this laptop.**

> If you use your **own videos** in API mode, the browser downloads the MediaPipe model (~6 MB) from Google on first use. Keep each clip to 60 seconds or less, film the whole body, use one person and good light.

---

## Part B - Shared GitHub repository (Bhavagna, then everyone)

### Step 21. Create the repository and the first genuine commit
1. On github.com: **+ > New repository**. Name: `taalmel`. Visibility: **Private** for now (make it **Public** before submitting). Do **NOT** tick "Add a README" (we already have one). Click **Create repository**.
2. In VS Code (any terminal), from `C:\dev\TaalMel`:
```powershell
git init
git branch -M main
git config user.name "Mallipeddi Bhavagna Sai"
git config user.email "YOUR_GITHUB_EMAIL"
git add .
git status
```
**Check `git status` carefully:** it must NOT list `.env`, `.venv`, `node_modules`, `.local-data` or any `.mp4` (the `.gitignore` blocks them). If it does, stop and ask the team.
```powershell
git commit -m "Initial TaalMel codebase (AI-assisted, see AI_USAGE.md)"
git remote add origin https://github.com/MBS-V/taalmel.git
git push -u origin main
```
A browser window may ask you to sign in to GitHub: approve it. Success: `branch 'main' set up to track 'origin/main'`.

This commit happens **after 08:00 IST on 17 Dec**, inside the build window. Never change commit dates.

### Step 22. Invite the other two
On GitHub, open the repository, then **Settings > Collaborators > Add people**. Add Diksha's and Mehak's GitHub usernames with the **Write** role.
Then edit `.github/CODEOWNERS`: replace the three placeholders with your real usernames, commit and push:
```powershell
git add .github/CODEOWNERS
git commit -m "Set code owners"
git push
```

### Step 23. Diksha and Mehak: accept and clone
Accept the email invitation (or go to github.com/notifications). Then, on your own laptop:
```powershell
mkdir C:\dev -Force
cd C:\dev
git clone https://github.com/MBS-V/taalmel.git TaalMel
cd TaalMel
code .
```
Then repeat **Steps 6-20** (skip 21-22). Mehak can skip the Python steps if she only works in mock mode, but running the local backend is recommended.

### Step 24. Everyone: create your own branch
```powershell
git checkout -b feature/analysis-bhavagna     # Bhavagna
git checkout -b feature/backend-diksha        # Diksha
git checkout -b feature/frontend-mehak        # Mehak
git push -u origin HEAD
```

### Step 25. Run and change your module
See your own guide: `docs/BHAVAGNA_GUIDE.md`, `docs/DIKSHA_GUIDE.md`, `docs/MEHAK_GUIDE.md`.

### Step 26. Test your change before committing
| Who | Command (from the repo root, venv active) | Expected |
|---|---|---|
| Bhavagna | `python -m pytest analysis\tests tests\integration -q` | all passed |
| Diksha | `python -m pytest backend\tests tests\integration -q` then `cfn-lint infra\template.yaml` | all passed, no lint output |
| Mehak | `cd frontend` then `npm test` then `npm run build` | all tests passed, build succeeds |

### Step 27. Commit and open a pull request (PR)
```powershell
git add -A
git status                       # check nothing secret or huge is included
git commit -m "Short description of what changed"
git push
```
On GitHub, click **Compare & pull request**, pick one teammate as reviewer, then **Create pull request**.

### Step 28. Integrate (13:00 and 20:00 every day)
The reviewer reads the PR, clicks **Approve**, then **Squash and merge**. Everyone then updates their branch:
```powershell
git checkout main
git pull
git checkout feature/your-branch
git merge main
```
Merge conflicts: see `docs/GIT_WORKFLOW.md`.

---

## Part C - Clean-clone check (once a day, anyone)
```powershell
cd C:\temp
git clone https://github.com/MBS-V/taalmel.git taalmel-check
cd taalmel-check
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r backend\requirements-dev.txt; pip install -e analysis -e backend
python -m pytest analysis\tests backend\tests tests\integration -q
cd frontend; npm ci; npm test; npm run build
```
If this passes, nobody's laptop is hiding a missing file. Delete `C:\temp\taalmel-check` afterwards.

---

## Part D - Deploy to AWS (Diksha, with Bhavagna pairing if needed)

### Step 29. Deploy the backend
Follow `docs/AWS_DEPLOYMENT.md` sections 1-8 (AWS account, IAM user, CLI profile, budgets, Bedrock check, Docker, `sam build`, `sam deploy`). Copy the **ApiUrl** output.

### Step 30. Deploy the frontend on Amplify
`docs/AWS_DEPLOYMENT.md` section 10: connect the GitHub repo, app root `frontend`, environment variables `VITE_API_MODE=api` and `VITE_API_BASE_URL=<ApiUrl>`.

### Step 31. Connect frontend and backend (CORS)
Add the Amplify URL to the backend's allowed origins and redeploy (`docs/AWS_DEPLOYMENT.md` section 11).

### Step 32. Verify the deployed workflow
```powershell
python scripts\smoke_test_api.py --base-url https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com
```
Then open the Amplify URL and run the Step 20 journey. Show the S3 objects, the DynamoDB job and the CloudWatch logs (see `docs/DEMO_SCRIPT.md`). **This is the real AWS evidence. Mock mode never counts as AWS usage.**
