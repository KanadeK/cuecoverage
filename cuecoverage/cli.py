"""Read captions without writing them; output time-only coverage differences."""

import argparse
import json
import sys

from . import __version__
from .core import compare
from .parser import InputError, read


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare SRT/WebVTT temporal coverage without dialogue output."
    )
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--baseline-format", choices=("srt", "vtt"))
    parser.add_argument("--candidate-format", choices=("srt", "vtt"))
    parser.add_argument("--tolerance-ms", type=int, default=0)
    parser.add_argument("--min-span-ms", type=int, default=1)
    parser.add_argument(
        "--max-spans", type=int, default=100, help="per direction; counts remain complete"
    )
    parser.add_argument(
        "--max-bytes", type=int, default=16_777_216, help="per file, maximum 64 MiB"
    )
    parser.add_argument("--fail-on", choices=("missing", "any", "none"), default="missing")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    try:
        tracks = []
        for label, path, kind in (
            ("baseline", args.baseline, args.baseline_format),
            ("candidate", args.candidate, args.candidate_format),
        ):
            try:
                tracks.append(read(path, kind=kind, max_bytes=args.max_bytes))
            except InputError as exc:
                raise InputError(f"{label}: {exc}") from exc
        report = compare(
            *tracks,
            tolerance_ms=args.tolerance_ms,
            min_span_ms=args.min_span_ms,
            max_spans=args.max_spans,
            fail_on=args.fail_on,
        )
    except InputError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2
    except OSError:
        print(json.dumps({"ok": False, "error": "caption input I/O failed"}), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0 if report["ok"] else 1
