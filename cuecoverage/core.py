"""Half-open millisecond interval operations and bounded coverage reports."""

from __future__ import annotations

from .parser import MAX_CUES, InputError


def union(intervals) -> list[tuple[int, int]]:
    result = []
    for start, end in sorted(intervals):
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def subtract(left, right) -> list[tuple[int, int]]:
    """Subtract sorted disjoint right intervals from sorted disjoint left ones."""
    result = []
    cursor = 0
    for start, end in left:
        while cursor < len(right) and right[cursor][1] <= start:
            cursor += 1
        index = cursor
        current = start
        while index < len(right) and right[index][0] < end:
            mask_start, mask_end = right[index]
            if mask_start > current:
                result.append((current, min(mask_start, end)))
            current = max(current, mask_end)
            if current >= end:
                break
            index += 1
        if current < end:
            result.append((current, end))
        cursor = index
    return result


def _duration(intervals) -> int:
    return sum(end - start for start, end in intervals)


def _time(value: int) -> str:
    seconds, millis = divmod(value, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def _summary(spans, threshold, maximum):
    actionable = [(start, end) for start, end in spans if end - start >= threshold]
    return {
        "total_ms": _duration(spans),
        "span_count": len(spans),
        "actionable_ms": _duration(actionable),
        "actionable_span_count": len(actionable),
        "below_threshold_span_count": len(spans) - len(actionable),
        "spans": [
            {"start_ms": start, "end_ms": end, "start": _time(start), "end": _time(end)}
            for start, end in actionable[:maximum]
        ],
        "details_truncated": len(actionable) > maximum,
    }


def compare(
    baseline: list[tuple[int, int]],
    candidate: list[tuple[int, int]],
    *,
    tolerance_ms: int = 0,
    min_span_ms: int = 1,
    max_spans: int = 100,
    fail_on: str = "missing",
) -> dict:
    """Compare occupied timeline, independent of wording and cue segmentation."""
    if any(type(value) is not int for value in (tolerance_ms, min_span_ms, max_spans)) or (
        not 0 <= tolerance_ms <= 60_000
        or not 1 <= min_span_ms <= 60_000
        or not 0 <= max_spans <= 10_000
    ):
        raise InputError("invalid tolerance, threshold or detail limit")
    if fail_on not in ("missing", "any", "none"):
        raise InputError("unknown failure policy")
    if not baseline:
        raise InputError("baseline must contain at least one cue")
    for intervals in (baseline, candidate):
        if len(intervals) > MAX_CUES:
            raise InputError("cue limit exceeded")
        if any(
            len(pair) != 2
            or any(type(value) is not int for value in pair)
            or pair[0] < 0
            or pair[1] <= pair[0]
            for pair in intervals
        ):
            raise InputError("intervals must have integer milliseconds with 0 <= start < end")
    base = union(baseline)
    target = union(candidate)
    tolerant_base = union((max(0, start - tolerance_ms), end + tolerance_ms) for start, end in base)
    tolerant_target = union(
        (max(0, start - tolerance_ms), end + tolerance_ms) for start, end in target
    )
    missing = _summary(subtract(base, tolerant_target), min_span_ms, max_spans)
    extra = _summary(subtract(target, tolerant_base), min_span_ms, max_spans)
    overlap = _duration(base) - _duration(subtract(base, target))
    violations = []
    if missing["actionable_span_count"] and fail_on in ("missing", "any"):
        violations.append("missing_baseline_coverage")
    if extra["actionable_span_count"] and fail_on == "any":
        violations.append("extra_candidate_coverage")
    return {
        "schema_version": 1,
        "ok": not violations,
        "baseline": {
            "cue_count": len(baseline),
            "coverage_ms": _duration(base),
            "union_intervals": len(base),
        },
        "candidate": {
            "cue_count": len(candidate),
            "coverage_ms": _duration(target),
            "union_intervals": len(target),
        },
        "raw_overlap_ms": overlap,
        "baseline_raw_coverage_percent": round(100 * overlap / _duration(base), 3),
        "missing": missing,
        "extra": extra,
        "policy": {"tolerance_ms": tolerance_ms, "min_span_ms": min_span_ms, "fail_on": fail_on},
        "violations": violations,
        "warnings": [] if candidate else ["candidate_has_no_cues"],
    }
