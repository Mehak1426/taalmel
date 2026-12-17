# frontend/ - TaalMel web app (owner: Mehak)
React 19 + Vite 7. MediaPipe pose extraction runs in the browser.
```powershell
npm install
npm run dev      # http://localhost:5173 (mock mode by default; see .env.example)
npm test
npm run build
```
Modes: `VITE_API_MODE=mock` (sample data, no backend) or `api` (`VITE_API_BASE_URL`). Guide: `docs/MEHAK_GUIDE.md`.
