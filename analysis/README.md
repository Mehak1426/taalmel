# analysis/ - TaalMel engine (owner: Bhavagna)
Pure Python (NumPy, SciPy, librosa). No AWS, no network, no frontend. The backend imports it unchanged.
```powershell
pip install -r requirements-dev.txt; pip install -e .
python -m pytest tests -q
python -m taalmel_analysis.cli --help
```
Entry points: `taalmel_analysis.analyze(reference, rehearsal, timing)`, `propose_adaptation(...)`, `splice_reference(...)`.
Method: `docs/ANALYSIS_METHOD.md`. Thresholds: `src/taalmel_analysis/constants.py`. Guide: `docs/BHAVAGNA_GUIDE.md`.
Optional Python pose extraction: `pip install -r requirements-extract.txt`, then `python -m taalmel_analysis.extract --help`.
