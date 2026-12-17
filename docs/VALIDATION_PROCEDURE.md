# Validation procedure (fill in with REAL measurements only)

Synthetic fixtures check that the code finds planted differences. They are a **smoke test, not proof of real-world accuracy.** Report what you actually measure on your own clips, including misses.

## Clips to record (consenting people only; keep them in `tests/fixtures/private/`, never commit)
| File | Content |
|---|---|
| reference.mp4 | 32-count reference |
| rehearsal_correct.mp4 | same dance, done well |
| rehearsal_late.mp4 | deliberately about half a beat late throughout |
| rehearsal_wrong_arm.mp4 | wrong arm on 4 known counts (write down which) |
| rehearsal_mirrored.mp4 | copied like a mirror |
| development vs unseen | record 2 extra rehearsals by a different person and DON'T look at them while tuning |

## Hand-marked beats
Open reference.mp4 in VLC and note the time of 8 beats you can hear clearly. Compare with `timing_basis.beat_times_sec` from the analysis. Record the median absolute difference.

## Commands
```powershell
python -m taalmel_analysis.cli analyze ref.pose.json reh.pose.json --ref-media reference.mp4 --reh-media rehearsal_late.mp4 --out late.json
```

## Table 1 - planted differences (development clips)
| Clip | What was planted | Expected | What TaalMel reported (counts, lag, mirror) | Found? |
|---|---|---|---|---|
| rehearsal_correct | nothing | few/no issues | _fill in_ | |
| rehearsal_late | ~half-beat late | most counts "late", lag ~half a beat | _fill in_ | |
| rehearsal_wrong_arm | wrong arm, counts _ _ _ _ | shoulder/elbow issues on those counts | _fill in_ | |
| rehearsal_mirrored | mirror copy | mirror detected | _fill in_ | |

## Table 2 - unseen clips (after tuning is frozen)
| Clip | Ground truth (by a human) | TaalMel | Agree? |
|---|---|---|---|
| | | | |

## Table 3 - performance (deployed)
| Measurement | Value | How measured |
|---|---|---|
| Browser extraction time for a 20 s clip | _fill in_ | stopwatch / DevTools |
| Worker duration (warm) | _fill in_ | CloudWatch REPORT line |
| Worker duration (cold) | _fill in_ | CloudWatch REPORT line |
| Bedrock coaching latency | _fill in_ | browser DevTools Network |

Write only measured numbers. If a measurement was not taken, write "not measured".
