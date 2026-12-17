# Architecture

## Components and data flow
```mermaid
flowchart LR
  subgraph Browser["Browser (React + Vite, Amplify Hosting)"]
    UI[Upload / Results / Adapt / Practice]
    MP[MediaPipe Pose Landmarker<br/>~15 fps, in the browser]
  end
  subgraph AWS
    APIGW[API Gateway HTTP API<br/>CORS + throttling]
    API[ApiFunction<br/>Lambda container]
    W[WorkerFunction<br/>Lambda container, async only]
    S3[(S3 private bucket<br/>3-day expiry)]
    DDB[(DynamoDB<br/>sessions, jobs, cache)]
    BR[Amazon Bedrock<br/>Converse API]
  end
  UI --> MP --> UI
  UI -- JSON + X-Session-Token --> APIGW --> API
  UI -- presigned POST: videos + pose JSON --> S3
  API -- conditional put / get --> DDB
  API -- InvokeFunction (Event) --> W
  W -- read poses/videos, write result --> S3
  W -- queued to running to completed --> DDB
  API -- structured findings only --> BR
```

## Sequence: one analysis
```mermaid
sequenceDiagram
  participant B as Browser
  participant A as ApiFunction
  participant S as S3
  participant D as DynamoDB
  participant W as WorkerFunction
  B->>B: extract poses (MediaPipe, 15 fps)
  B->>A: POST /v1/sessions
  A->>D: put SESSION#id (token hash)
  B->>A: POST /uploads (kind, type, size)
  A-->>B: presigned POST (size + type enforced)
  B->>S: upload pose JSON (+ videos for music sync)
  B->>A: POST /jobs
  A->>D: put JOB#id status=queued
  A->>W: invoke async {job_id}
  A-->>B: 202 {job_id}
  W->>D: update queued -> running (conditional)
  W->>S: read poses/videos; FFmpeg+librosa; analyze()
  W->>S: write result JSON
  W->>D: running -> completed
  loop every 2 s
    B->>A: GET /jobs/{id}
  end
  B->>A: GET /jobs/{id}/result, POST /coach, POST /adapt ...
```

## Which pose source is authoritative?
| Workflow | Pose source | Why |
|---|---|---|
| Normal use (API mode, own videos) | **browser MediaPipe JS** | no video processing cost in AWS; the video stays on the laptop for this step |
| Bhavagna's test clips, library moves, fallback | Python MediaPipe (`taalmel_analysis.extract`) | same 33-landmark model, same JSON contract |
| Sample / tests | synthetic fixtures | deterministic, no personal data |
The Lambda worker never runs MediaPipe: it receives pose JSON. Videos are uploaded only (optionally) for **music sync**.

## Module boundaries (who may import what)
- `analysis/` imports nothing from the backend or the frontend. No AWS SDK, no network.
- `backend/` imports `taalmel_analysis` (unchanged) and `boto3`.
- `frontend/` talks to the backend only over HTTP (`contracts/openapi.yaml`).
- Shared data formats: `contracts/schemas/*.json` + `library/schemas/move.schema.json`, validated in CI.

## Repository layout
```
analysis/   engine (Bhavagna)          backend/  API + worker (Diksha)
library/    move library (Bhavagna)    infra/    SAM template (Diksha)
frontend/   React app (Mehak)          contracts/ schemas, OpenAPI, coaching wording
tests/      fixtures, integration, e2e scripts/   setup, smoke tests, generators
docs/       everything else
```
