"""Command-line tools for the analysis engine (no AWS needed).

Examples (from the repository root, with the analysis venv active):

    # Compare two pose files with a known BPM and offset
    python -m taalmel_analysis.cli analyze tests/fixtures/sample/reference.pose.json \
        tests/fixtures/sample/rehearsal_late.pose.json --bpm 100 --first-beat 1.0 --offset 0.4

    # Same, but measure beats/offset from the two videos' soundtracks
    python -m taalmel_analysis.cli analyze ref.pose.json reh.pose.json --ref-media ref.mp4 --reh-media reh.mp4

    # Propose a simpler move for counts 17-20
    python -m taalmel_analysis.cli adapt tests/fixtures/sample/reference.pose.json result.json --start 17 --end 20
"""
from __future__ import annotations

import argparse
import json
import sys

from .adapt import propose_adaptation
from .audio import AudioUnavailable, analyse_audio_pair
from .compare import analyze
from .library import load_library


def _load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def cmd_analyze(args) -> int:
    timing = {}
    if args.ref_media and args.reh_media:
        try:
            a = analyse_audio_pair(args.ref_media, args.reh_media)
            timing = {"beat_times_sec": list(a["beat_times"]), "bpm": a["bpm"], "method": "audio",
                      "rehearsal_offset_sec": a["rehearsal_offset_sec"], "offset_method": "audio"}
            print(f"audio: {a['bpm']:.1f} BPM, offset {a['rehearsal_offset_sec']:.3f}s "
                  f"(confidence {a['offset_confidence']:.2f})", file=sys.stderr)
        except AudioUnavailable as exc:
            print(f"audio unavailable: {exc}", file=sys.stderr)
    if not timing.get("beat_times_sec") and args.bpm:
        timing = {"bpm": args.bpm, "first_beat_sec": args.first_beat, "method": "manual"}
    if args.offset is not None:
        timing["rehearsal_offset_sec"] = args.offset
        timing.setdefault("offset_method", "manual")
    result = analyze(_load(args.reference), _load(args.rehearsal), timing)
    out = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(out)
        s = result["summary"]
        print(f"posture {s['posture_score']}  timing {s['timing_score']}  overall {s['overall_score']}  "
              f"mirror {result['mirror']['detected']}  -> {args.out}")
    else:
        print(out)
    return 0


def cmd_adapt(args) -> int:
    proposal = propose_adaptation(_load(args.reference), _load(args.analysis), args.start, args.end,
                                  load_library(args.library))
    print(json.dumps({k: v for k, v in proposal.items() if k != "preview"}, indent=2, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="taalmel_analysis.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="compare a rehearsal with a reference")
    a.add_argument("reference")
    a.add_argument("rehearsal")
    a.add_argument("--bpm", type=float)
    a.add_argument("--first-beat", type=float, default=0.0, help="seconds, reference timeline")
    a.add_argument("--offset", type=float, help="rehearsal music offset in seconds")
    a.add_argument("--ref-media")
    a.add_argument("--reh-media")
    a.add_argument("--out")
    a.set_defaults(func=cmd_analyze)
    d = sub.add_parser("adapt", help="propose a simpler move for a section")
    d.add_argument("reference")
    d.add_argument("analysis", help="analysis result JSON from the analyze command")
    d.add_argument("--start", type=int, required=True)
    d.add_argument("--end", type=int, required=True)
    d.add_argument("--library", default=None)
    d.set_defaults(func=cmd_adapt)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
