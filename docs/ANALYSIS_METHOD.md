# How the analysis works (for the writeup and for interviews)

All thresholds live in `analysis/src/taalmel_analysis/constants.py`. They are **engineering defaults**, not validated accuracy figures. Calibrate them on your own clips (`VALIDATION_PROCEDURE.md`).

1. **Pose input.** 33 MediaPipe landmarks per frame with real timestamps and visibility. Missing landmarks stay missing (NaN), never zero.
2. **Normalisation.** Coordinates are converted to pixels (so the aspect ratio doesn't distort angles). The hip centre moves to (0,0) and everything is divided by the clip's median torso length. A tall and a short dancer, near or far from the camera, become comparable. **Body size and shape are never compared.**
3. **Joint angles.** 10 angles in the image plane: shoulders (hip-shoulder-elbow), elbows, hips, knees, ankles. An angle's visibility is the minimum of its three landmarks.
4. **Timing basis.** Beats come from the reference soundtrack (librosa), or from the user (BPM + first beat), or are unavailable (then counts are 1-second segments and timing is not reported). The rehearsal offset comes from cross-correlating the two soundtracks' log-mel spectrograms, or from the user. If no offset is known, posture is lined up by movement only and **timing is marked unavailable** (a movement-based offset could hide a real timing error).
5. **Mirror check.** The rehearsal is compared as-is and mirrored (x flipped + left/right swapped). Mirrored is chosen only if it is clearly better (ratio 0.8 and at least 2 degrees). Feedback then names the learner's **own** side (`learner_joint`).
6. **Posture (DTW).** Both angle sequences are resampled to 15 fps on the reference timeline (rehearsal shifted by the music offset). Banded DTW (+/- half a beat) pairs similar frames. Per count: weighted mean absolute angle error (ankles weight 0.5). **Posture score = 100 x max(0, 1 - error / 60 deg).** A joint with mean error of 25 degrees or more (ankles 35) becomes an issue, with direction (raise/lower arm, straighten/bend...). There are at most 2 posture tips per count.
7. **Timing (no DTW).** Speed of wrists and ankles (torso units/s) on the ORIGINAL timestamps. For each count, a window of the count plus 2 beats either side is matched against the rehearsal shifted by -0.75 to +0.75 beat; the best normalised correlation gives the lag (positive = late). Weak (< 0.5) or ambiguous matches mean "unavailable" instead of a guess. **Timing score = 100 x max(0, 1 - |lag| / half a beat).** On time = |lag| of 0.15 beat or less.
8. **Confidence.** If fewer than 60% of required joint observations in a count are visible (visibility 0.5 or more), the count is **low confidence**: no posture or timing score.
9. **Overall.** 0.7 x posture + 0.3 x timing when both exist; otherwise whichever exists; otherwise none.

## Adaptive choreography
1. **Section:** counts start..end on the reference beat grid.
2. **Features:** arm and leg speed, turn (shoulder width under 55% of usual), focus (upper vs full body) give a difficulty estimate from 1 to 3 with reasons.
3. **Filter:** same number of counts, difficulty at most (estimate - 1) (or 1), and no turns.
4. **Rank:** entry-pose distance + exit-pose distance (mean angle difference to the dance around the section) + 8 x difficulty - 5 if same focus. Deterministic.
5. **Fit:** the move is time-warped piecewise-linearly so its own beats land exactly on the section's beats.
6. **Continuity:** entry and exit pose distance must each be 45 degrees or less, otherwise the next candidate is tried, otherwise "no suitable alternative".
7. **Splice (practise again):** a copy of the reference with the fitted move placed at the dancer's hip position and scale, cross-faded for 0.12 s; the original is never modified.
Bedrock may only rephrase the "why" summary; steps come from the curated library and coordinates are never model-generated.

## Known limits (say these in the writeup)
- 2D image-plane angles: movements towards/away from the camera are under-measured.
- One dancer per clip; occlusion reduces confidence.
- Thresholds are defaults tuned on synthetic data plus your own clips, not a validated accuracy figure.
- Audio sync needs the same song in both videos; heavy background noise can break it (then use manual timing).
