# Engineering decisions and document conflicts

Precedence used: 1) official hackathon rules, 2) final workload document, 3) original concept document, 4) engineering judgement.

| # | Topic | Conflict / choice | Resolution | Why |
|---|---|---|---|---|
| 1 | Lambda Python version | Team laptops have Python 3.11; the Lambda **python:3.11** image is Amazon Linux 2 (glibc 2.26), where soundfile (needed by librosa) ships no bundled libsndfile | Lambda image uses **python:3.12** (Amazon Linux 2023); laptops may use 3.11 or 3.12; CI tests both | avoids a native-library failure at import time; checked against PyPI wheel tags |
| 2 | Where MediaPipe runs | Concept says "MediaPipe Pose extracts landmarks"; workload says browser at 15 fps | Browser is authoritative for user videos; Python extraction for team clips/fallback; Lambda never runs MediaPipe | smaller image, no per-video compute cost, video doesn't need to be uploaded for pose |
| 3 | Video upload | Needed only for audio sync | Optional checkbox "Line up timing using the music" (default on). Off = no videos leave the laptop; manual timing then | privacy + cost |
| 4 | Tamil | Concept: test En/Hi/Ta first; workload: Tamil only after review (P1) | Workload wins: Tamil disabled (`TAALMEL_ENABLE_TAMIL=false`) and no Tamil templates shipped | never claim unvalidated language support |
| 5 | Concept lists 8 languages | Same | Only en + hi implemented; architecture is per-language template files + prompt `{language_name}` | extensible, honest |
| 6 | Compute choice "Lambda or EC2" (concept) | Workload: Lambda | Lambda only | no idle cost |
| 7 | Endpoint names | Workload names /coach, /adapt, /practice | Kept as `/v1/sessions/{id}/coach|adapt|practice`, plus `/adapt/{id}/decision` | versioned, session-scoped |
| 8 | Session auth | Workload: "random session IDs"; master prompt: session authorisation | Random id + secret token (hashed), ownership checks on every key | prevents id-guessing |
| 9 | Delete button | Workload P2 | Not built; 3-day lifecycle + DynamoDB TTL | scope |
| 10 | Timing method | "speed peaks compared against the reference near each beat" | Windowed correlation of wrist/ankle speed profiles around each count (peaks are what dominate the signal); ambiguous => unavailable | robust to repeated moves; never guesses |
| 11 | Audio offset | Onset-envelope correlation was off by one beat on repetitive music (a test caught it) | Log-mel spectrogram correlation weighted by overlap | uses melody/instrument differences |
| 12 | Coaching source | Bedrock may fail | Templates owned by Mehak; `source` field always truthful | rules forbid misleading claims |
| 13 | Async jobs | Prompt: idempotency, retries | Conditional state transition + retries 0 + job timeout reporting; no SQS/Step Functions | enough for 4 days |
| 14 | Library | Workload: team records 5-6 moves Day 1 | Ships 6 **synthetic, original** moves so adaptation works immediately; replace/extend with team recordings | unblocks everyone; clearly labelled |
| 15 | Demo music/video | Rules: licences | Repo ships no media at all | copyright + size |
