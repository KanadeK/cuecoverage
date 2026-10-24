# Verification — 0.1.0

Local environment: Windows, Python 3.13.16, observed 2026-10-24.

- Seeded random interval comparisons (300 cases) are checked against an
  independent set of occupied integer milliseconds. Missing/extra durations,
  raw overlap and baseline union durations agree, including tolerance expansion.
- Split/merged, nested, touching, unordered and overlapping cues; missing tails,
  extra spans, thresholds, bounded details and empty candidate behavior checked.
- UTF-8/BOM/CRLF, SRT numbering, WebVTT metadata/NOTE/STYLE/REGION/settings,
  invalid timestamp ranges, unsupported HLS maps, missing block separators,
  invalid encoding and file/cue budgets checked.
- CLI tests check pass/failure/input-error/interruption behavior, source bytes
  remaining unchanged and synthetic dialogue/filenames absent from reports.
- An input modified while reading is rejected; a non-regular input is rejected.
  These checks do not provide transactional snapshot isolation.
- Synthetic interval benchmark: 100,000 baseline cues versus 99,999 candidate
  cues with one missing interval. Correct 1,000 ms loss and no extra coverage;
  observed 0.131 seconds. This exercises the interval API, not media decoding or
  parser throughput, and is not a universal performance claim.

- Final suite: 19 tests passed, including the 300 random oracle cases. Coverage.py
  measured 98% statement coverage in the parent process; separate subprocess
  tests also execute the module entry point.
- Ruff lint and formatting checks passed. Both wheel and source archive were
  built and installed in separate fresh venvs outside the checkout. Documented
  matching/incomplete subtitle examples and uninstall passed for both artifacts.
- Manual 100 ms tolerance example reports 900 ms missing, 1,000 ms extra and 80%
  unchanged raw coverage, consistent with the documented directional expansion.

CI targets Linux, macOS and
Windows on Python 3.11, 3.13 and 3.14; inspect Actions for executed platform results.

Review focused on preventing silent parser recovery, rejecting HLS timeline
maps, counting interval unions instead of cue counts and retaining full totals
when details/short spans are filtered. No input text is rendered, evaluated or
included in error messages. No runtime dependencies or network calls were added.
No competitor code or third-party transcript/test suite was copied. A passing
temporal policy is not a translation, speech-completeness or accessibility audit.
