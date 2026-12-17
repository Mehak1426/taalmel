# backend/ - API + worker (owner: Diksha)
Same code runs as two Lambda functions (API + async worker) and as a local server.
```powershell
pip install -r requirements-dev.txt; pip install -e ../analysis -e .
python -m pytest tests -q
cd src; python -m taalmel_backend.local_server      # http://127.0.0.1:8787/v1/health
```
Config: environment variables (`.env.example`). Deploy: `docs/AWS_DEPLOYMENT.md`. Guide: `docs/DIKSHA_GUIDE.md`.
