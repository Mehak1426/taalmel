# contracts/ - the shared agreement between the three parts
- `openapi.yaml` - HTTP API (all three approve changes)
- `schemas/` - JSON Schemas: pose, analysis, adaptation, coaching, error (+ `library/schemas/move.schema.json`)
- `examples/` - real example payloads (validated in CI)
- `coaching/` - feedback templates (en, hi) and the Bedrock prompt (owner: Mehak)
Conventions: seconds `_sec`, milliseconds `_ms`, degrees `_deg`; counts are 1-based; times are on the reference timeline unless prefixed `rehearsal_`.
Change process: small PR, all three approve, then update code. `python -m pytest tests/integration -q` must pass.
