# Troubleshooting

Each entry: **Symptom -> Likely cause -> Check -> Fix -> Verify.** All fixes are safe and reversible; none deletes files outside this project.

| # | Symptom | Likely cause | Check | Fix | Verify |
|---|---|---|---|---|---|
| 1 | `python` is not recognized | Python not installed or not on PATH | `where.exe python` | Install Python 3.11/3.12 with "Add python.exe to PATH" ticked; reopen VS Code. Or use `py -3.11` instead of `python` | `python --version` |
| 2 | `node`/`npm` not recognized | Node not installed / PATH | `where.exe node` | Install Node 22 LTS; reopen VS Code | `node --version` |
| 3 | `aws` not recognized | AWS CLI missing | `where.exe aws` | Install AWS CLI v2 (MSI); reopen terminal | `aws --version` |
| 4 | `sam` not recognized | SAM CLI missing | `where.exe sam` | Install SAM CLI (MSI); reopen terminal | `sam --version` |
| 5 | `Cannot connect to the Docker daemon` / `docker info` error | Docker Desktop not running | `docker info` | Start Docker Desktop and wait for "Engine running"; on Windows enable WSL 2 when asked | `docker info` shows Server |
| 6 | `running scripts is disabled on this system` | PowerShell execution policy | `Get-ExecutionPolicy -List` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | `.\.venv\Scripts\Activate.ps1` works |
| 7 | prompt has no `(.venv)` / packages "not found" | venv not activated in this terminal | `where.exe python` (should point into .venv) | `.\.venv\Scripts\Activate.ps1` | `python -c "import taalmel_analysis"` |
| 8 | pip fails building numba/llvmlite | Python 3.13 or 32-bit Python | `python -c "import sys,struct;print(sys.version, struct.calcsize('P')*8)"` | Use 64-bit Python 3.11 or 3.12; recreate `.venv` | `pip install -r backend\requirements-dev.txt` |
| 9 | `pip install mediapipe` fails | unsupported Python/OS or no space | `python --version` | Python 3.11/3.12 64-bit; free disk; it is optional, skip it unless you extract with Python | `python -c "import mediapipe"` |
| 10 | Native library error importing librosa/soundfile | missing libsndfile (Linux/old images) | `python -c "import soundfile"` | Windows/macOS wheels include it; on Linux `sudo apt install libsndfile1` | import works |
| 11 | `AudioUnavailable: FFmpeg was not found` | neither ffmpeg nor imageio-ffmpeg | `python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"` | `pip install imageio-ffmpeg==0.6.0` | path printed |
| 12 | `Model file not found` (Python extract) | model not downloaded | `dir models` | `scripts\download_models.ps1` | file ~6 MB exists |
| 13 | `npm ERR! ERESOLVE` | different npm/node or edited package.json | `node --version` | `npm ci` (uses the lockfile exactly); never `--force` blindly | `npm test` |
| 14 | Vite build fails | missing install or syntax error | read the first error line | `npm ci`, fix the file it names | `npm run build` |
| 15 | `Port 5173 is already in use` / `Address already in use` (8787) | another dev server running | `Get-NetTCPConnection -LocalPort 5173` | close the other terminal (Ctrl+C) or set `TAALMEL_LOCAL_PORT=8788` | server starts |
| 16 | "Could not reach the TaalMel server" | backend not running / wrong URL | open `<VITE_API_BASE_URL>/v1/health` | start backend; fix `frontend/.env.local`; restart `npm run dev` | health shows ok |
| 17 | CORS error in DevTools console | origin not allowed | DevTools > Network > failed request > response headers | local: `TAALMEL_ALLOWED_ORIGIN` in backend/.env; AWS: redeploy with `AllowedOrigins=...` incl. your Amplify URL (no trailing slash) | request succeeds |
| 18 | Upload fails with 403 from S3 | presigned POST expired (5 min) or wrong content type / too large | response XML `<Code>` | start again (new URL); check file is MP4/WebM/MOV under 50 MB | upload 204 |
| 19 | `AccessDenied` from AWS CLI/SAM | IAM permissions | `aws sts get-caller-identity --profile taalmel` | use the deployer user (PowerUser + IAMFullAccess), right profile | command works |
| 20 | `InvalidClientTokenId` / `SignatureDoesNotMatch` | wrong/rotated keys or clock skew | `aws configure list --profile taalmel` | re-run `aws configure --profile taalmel`; sync Windows clock | sts works |
| 21 | resources "not found" after deploy | region mismatch | `aws configure get region --profile taalmel` | use the same region everywhere (samconfig.toml, console) | resources visible |
| 22 | coaching shows `fallback_reason: bedrock_model_not_found` / `bedrock_invalid_request` | model not in region or wrong ID (inference profile needed) | `scripts\bedrock_smoke_test.py` | copy the exact (profile) ID from the console; redeploy with `BedrockModelId=` | `source=bedrock` |
| 23 | `bedrock_access_denied` | model access/use-case form not done, or IAM | Bedrock console > Model access | complete access request; role policy allows `bedrock:InvokeModel` (template does) | smoke test passes |
| 24 | `sam build` fails in `pip install` | network, Docker disk full | read the failing package | `docker system df`; free space in Docker Desktop settings (only TaalMel images if unsure) | build succeeds |
| 25 | Job ends `timeout` / Lambda `Task timed out` | long clip, cold start | CloudWatch worker logs | clips of 60 s or less; 15 fps; raise worker Timeout (max 900) in template | job completes |
| 26 | `Runtime exited with error: signal: killed` | memory | CloudWatch REPORT `Max Memory Used` | raise WorkerFunction MemorySize (e.g. 3008) and redeploy | completes |
| 27 | Job stuck in `queued` | worker invoke failed / not deployed | API logs (`dispatch_failed`?), worker logs | redeploy; check API role has LambdaInvokePolicy | status moves |
| 28 | Timing "Not measured" | no shared music, silent video, or no offset | result `warnings`, `audio_sync.reason` | keep the music audible in both videos, or enter BPM/first beat/offset | timing scores appear |
| 29 | "No person found" / extraction yields no landmarks | dark, partial body, multiple people | look at the video | one dancer, whole body, good light, camera fixed | landmarks appear |
| 30 | Many counts "Not visible" (low confidence) | body leaves frame / occlusion | timeline grey counts | re-film; it is intended behaviour, not a bug | fewer grey counts |
| 31 | `git push` asks for password / 403 | GitHub auth | `git remote -v` | sign in via the browser pop-up (Git Credential Manager), or use GitHub Desktop; check you accepted the invitation | push works |
| 32 | Merge conflict | two people edited the same lines | `git status` | see `docs/GIT_WORKFLOW.md` | tests pass after merge |
| 33 | Disk almost full | node_modules / Docker images / venv | `Get-PSDrive C` | delete only this project's `frontend\node_modules`, `.venv`, `.local-data`; Docker Desktop > Images > delete `taalmel*` images | free space back |
