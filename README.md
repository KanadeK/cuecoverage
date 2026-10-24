# cuecoverage

Find **time spans missing from a subtitle handoff**. Compare SRT and WebVTT tracks
by the union of their occupied intervals, independent of wording, cue numbering,
splits and merges. Get missing/extra spans and a CI exit code without printing
dialogue, cue identifiers or filenames. Inputs are never rewritten.

For editors and localization reviewers comparing tracks for the **same media cut
and timeline**. Python 3.11+, standard library only. [中文说明](README.zh-CN.md).

## Install and try

Install from this repository; no PyPI release is claimed:

```console
git clone https://github.com/KanadeK/cuecoverage.git
cd cuecoverage
python -m venv .venv
```

Activate with `.venv\Scripts\activate` on Windows or `source .venv/bin/activate`
on macOS/Linux, then:

```console
python -m pip install .
cuecoverage examples/baseline.srt examples/aligned.vtt --fail-on any
```

Returns **0**: two baseline cues and three candidate cues cover the same six
seconds. Then inspect the deliberately incomplete synthetic track:

```console
python -m cuecoverage examples/baseline.srt examples/missing.vtt
```

Returns **1**. The report shows **1,200 ms missing**, **1,000 ms extra**,
**4,800 ms raw overlap**, and **80% baseline raw coverage**. Missing intervals
are 01.000–01.100, 04.900–05.000, 09.000–10.000; extra coverage is 12.000–13.000.
These are temporal differences, not measured translation omissions.

```console
cuecoverage baseline.srt translated.vtt --tolerance-ms 100 --max-spans 20
cuecoverage baseline.srt translated.srt --min-span-ms 250 --fail-on any
cuecoverage source.txt candidate.txt --baseline-format srt --candidate-format vtt
```

JSON goes to stdout; input errors go to stderr. Exit **0** = selected policy
passed, **1** = completed comparison failed policy, **2** = invalid input/options
or I/O error, **130** = interrupted. Do not redirect stdout over either input.

## What is measured

Intervals are integer milliseconds, **[start, end)**. Overlapping and touching
cues are merged before comparison; they never double-count time. Missing spans
are baseline coverage minus candidate coverage; extra spans are the reverse.
Arbitrary cue order and nonsequential SRT numbers are accepted. Cue count is
reported for context but never used as a coverage proxy.

`--tolerance-ms N` expands the **other** track's intervals by N on each side
before each directional subtraction (clipped at zero). This accepts small timing
jitter and can bridge small gaps; it is not an alignment algorithm. The raw
overlap and raw coverage percentage remain unadjusted. In the synthetic missing
example, 100 ms tolerance leaves 900 ms missing and 1,000 ms extra.

`--min-span-ms N` controls which remaining difference spans are actionable.
Shorter spans remain in `total_ms`, `span_count` and `below_threshold_span_count`;
they do not fail policy or appear in the actionable details. Exactly N ms counts.
Default is 1 ms. Review these settings: a large tolerance or threshold can accept
real losses. Counts are exact integers; percentage is rounded to three decimals.

`--fail-on missing` (default) fails on actionable missing spans. `any` also fails
on extra spans; `none` produces an observational report. `--max-spans` bounds
details **per direction** (default 100, 0–10,000); total counts and policy results
remain complete and `details_truncated` identifies omitted details.

## Supported files and limits

- UTF-8 with optional BOM; CRLF/CR/LF line endings. Per-file default byte limit
  16 MiB, configurable with `--max-bytes` up to 64 MiB. At most 200,000 cues per
  file. The implementation stores cue times and sorts them; this is not a hard
  process-memory cap. File errors fail without a partial success report.
- SRT: numeric index, `HH:MM:SS,mmm --> HH:MM:SS,mmm`, nonempty payload, blank
  separators. Coordinates/settings suffixes are rejected.
- WebVTT: `WEBVTT` header, optional header metadata/identifiers, dot timestamps
  with optional hours, NOTE comments and pre-cue STYLE/REGION blocks. Recognized
  layout-setting token names are accepted; their values and payload markup are
  not validated or rendered. Cue timestamps, not inline word timestamps, define
  occupied coverage. This is a documented subset, not a full conformance checker.
- Hours have 2–4 digits; minutes/seconds are 00–59; milliseconds exactly 3 digits.
  End must follow start. Malformed/unknown blocks, invalid UTF-8, NULs, likely
  missing cue separators and unsupported formats fail rather than being dropped.
- HLS `X-TIMESTAMP-MAP` is rejected because it changes timeline interpretation.
  Normalize tracks to the same media timeline before comparing. No ASS/TTML,
  frame-rate conversion, shift detection, speech/audio analysis or automatic fix.
- An empty baseline is an error. An empty candidate is compared as zero coverage,
  with an explicit warning and missing spans; this catches completely lost tracks.

**Time coverage cannot establish translation accuracy, missing words, sound-effect
captions, speaker identity, speech completeness or accessibility compliance.**
Different text can cover identical times. Forced subtitles, different media cuts
and intentionally omitted cues need human context. This tool does not inspect
audio/video or certify caption quality.

Runtime has no network calls, temporary files or transcript persistence. Reports
still reveal timing/count information and may be sensitive. Source metadata is
checked while reading, but stable exports are required; there is no transactional
snapshot or isolation from hostile concurrent writers.

## Alternatives and development

[Subtitle Edit](https://github.com/SubtitleEdit/subtitleedit) and
[subtimer](https://github.com/soplinger/subtimer) provide editing, retiming and
linting; choose those for repair. [Subfit](https://github.com/lacherogwu/subfit-stremio-addon)
compares timeline compatibility in a media-server workflow. cuecoverage's narrow
purpose is an offline two-track temporal difference report that tolerates changed
cue segmentation and keeps dialogue out of logs. No upstream code or fixtures
were copied.

```console
python -m pip install -e . -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests -v
python -m build
python tools/smoke.py
python tools/benchmark.py
```

See [executed verification](docs/VERIFICATION.md), [contributing](CONTRIBUTING.md),
[security](SECURITY.md) and [third-party notes](THIRD_PARTY.md). Version **0.1.0**,
[MIT license](LICENSE). Uninstall with `python -m pip uninstall cuecoverage`;
remove your dedicated venv, checkout, `build/`, `dist/` and saved reports if no
longer needed. No system configuration, background task or media cache is created.
