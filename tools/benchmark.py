"""Synthetic nonoverlapping timeline with one dropped cue; not a real-media claim."""

import json
import time

from cuecoverage.core import compare

baseline = [(index * 2000, index * 2000 + 1000) for index in range(100000)]
candidate = baseline[:50000] + baseline[50001:]
start = time.perf_counter()
report = compare(baseline, candidate)
elapsed = time.perf_counter() - start
assert report["missing"]["total_ms"] == 1000
assert report["missing"]["span_count"] == 1
assert report["extra"]["total_ms"] == 0
print(
    json.dumps(
        {
            "baseline_cues": len(baseline),
            "candidate_cues": len(candidate),
            "elapsed_seconds": round(elapsed, 3),
            "missing_ms": 1000,
        }
    )
)
