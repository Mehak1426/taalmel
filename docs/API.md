# API reference

The contract is `contracts/openapi.yaml` (OpenAPI 3.1, validated). Data shapes: `contracts/schemas/*.json`. Examples: `contracts/examples/`.

Quick reference (all `/v1`; session routes need `X-Session-Token`):
| Method | Path | Purpose |
|---|---|---|
| GET | /v1/health | mode, languages |
| POST | /v1/sessions | new private session (id + token) |
| POST | /v1/sessions/{id}/uploads | presigned POST for one file |
| POST | /v1/sessions/{id}/jobs | start analysis (202) |
| GET | /v1/sessions/{id}/jobs/{job} | status |
| GET | /v1/sessions/{id}/jobs/{job}/result | analysis result |
| POST | /v1/sessions/{id}/coach | coaching in en/hi |
| POST | /v1/sessions/{id}/adapt | propose simpler move |
| POST | /v1/sessions/{id}/adapt/{a}/decision | accept / keep_original |
| POST | /v1/sessions/{id}/practice | practice job against spliced reference (202) |

Units: `_sec` seconds, `_ms` milliseconds, `_deg` degrees. Counts are 1-based. Error codes are stable (`error.code`); messages may change.
Try every endpoint: `python scripts/smoke_test_api.py --base-url <url>`.
