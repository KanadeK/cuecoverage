import io
import json
import random
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from cuecoverage.cli import main
from cuecoverage.core import compare
from cuecoverage.parser import InputError, parse, read


class CoverageTests(unittest.TestCase):
    def test_split_merge_and_overlapping_cues_do_not_change_coverage(self):
        report = compare([(0, 5000), (1000, 4000)], [(0, 2000), (2000, 5000)], fail_on="any")
        self.assertTrue(report["ok"])
        self.assertEqual(report["raw_overlap_ms"], 5000)
        self.assertEqual(report["baseline"]["union_intervals"], 1)

    def test_missing_and_extra_spans(self):
        report = compare(
            [(1000, 5000), (8000, 10000)],
            [(1100, 4900), (8000, 9000), (12000, 13000)],
            fail_on="any",
        )
        self.assertEqual(report["missing"]["total_ms"], 1200)
        self.assertEqual(report["extra"]["total_ms"], 1000)
        self.assertEqual(report["raw_overlap_ms"], 4800)
        self.assertEqual(report["baseline_raw_coverage_percent"], 80.0)
        self.assertEqual(report["missing"]["spans"][2]["start"], "00:00:09.000")

    def test_tolerance_and_minimum_span_are_separate(self):
        base = [(1000, 5000), (8000, 10000)]
        target = [(1100, 4900), (8000, 9000), (12000, 13000)]
        report = compare(base, target, tolerance_ms=100, min_span_ms=1000, fail_on="any")
        self.assertEqual(report["missing"]["total_ms"], 900)
        self.assertEqual(report["missing"]["actionable_ms"], 0)
        self.assertEqual(report["missing"]["below_threshold_span_count"], 1)
        self.assertEqual(report["violations"], ["extra_candidate_coverage"])

    def test_detail_limit_never_hides_failure(self):
        report = compare([(0, 10), (20, 30), (40, 50)], [], max_spans=1)
        self.assertFalse(report["ok"])
        self.assertEqual(report["missing"]["span_count"], 3)
        self.assertTrue(report["missing"]["details_truncated"])
        self.assertEqual(report["warnings"], ["candidate_has_no_cues"])

    def test_exact_threshold_and_tolerance_boundary(self):
        self.assertFalse(compare([(0, 100)], [], min_span_ms=100)["ok"])
        self.assertTrue(compare([(0, 100)], [], min_span_ms=101)["ok"])
        report = compare([(0, 100)], [(10, 90)], tolerance_ms=10, max_spans=0)
        self.assertTrue(report["ok"])
        self.assertEqual(report["raw_overlap_ms"], 80)

    def test_empty_baseline_rejected_and_extra_policy_explicit(self):
        with self.assertRaises(InputError):
            compare([], [])
        self.assertTrue(compare([(0, 10)], [(0, 20)])["ok"])
        self.assertFalse(compare([(0, 10)], [(0, 20)], fail_on="any")["ok"])
        self.assertTrue(compare([(0, 10)], [], fail_on="none")["ok"])

    def test_randomized_millisecond_bitmap_oracle(self):
        rng = random.Random(1147)
        for _ in range(300):
            base = [
                (x, x + rng.randrange(1, 15))
                for x in [rng.randrange(60) for _ in range(rng.randrange(1, 10))]
            ]
            target = [
                (x, x + rng.randrange(1, 15))
                for x in [rng.randrange(60) for _ in range(rng.randrange(10))]
            ]
            tolerance = rng.randrange(4)
            bset = {i for start, end in base for i in range(start, end)}
            tset = {i for start, end in target for i in range(start, end)}
            bexpanded = {
                i for start, end in base for i in range(max(0, start - tolerance), end + tolerance)
            }
            texpanded = {
                i
                for start, end in target
                for i in range(max(0, start - tolerance), end + tolerance)
            }
            report = compare(base, target, tolerance_ms=tolerance, fail_on="any")
            self.assertEqual(report["missing"]["total_ms"], len(bset - texpanded))
            self.assertEqual(report["extra"]["total_ms"], len(tset - bexpanded))
            self.assertEqual(report["raw_overlap_ms"], len(bset & tset))
            self.assertEqual(report["baseline"]["coverage_ms"], len(bset))

    def test_invalid_options_and_intervals(self):
        for options in (
            {"tolerance_ms": -1},
            {"tolerance_ms": 60001},
            {"min_span_ms": 0},
            {"max_spans": -1},
            {"max_spans": 10001},
            {"fail_on": "all"},
            {"max_spans": True},
        ):
            with self.subTest(options=options), self.assertRaises(InputError):
                compare([(0, 1)], [], **options)
        for intervals in ([(-1, 1)], [(1, 1)], [(2, 1)], [(0, 1.5)], [(False, 2)], [(0, 1, 2)]):
            with self.subTest(intervals=intervals), self.assertRaises(InputError):
                compare(intervals, [])


class ParserTests(unittest.TestCase):
    def test_srt_bom_crlf_multiline_and_nonsequential_numbers(self):
        text = (
            "\ufeff7\r\n00:00:01,000 --> 00:00:03,000\r\n"
            "<i>synthetic</i>\r\nsecond line\r\n\r\n12\r\n"
            "00:00:04,000 --> 00:00:05,000\r\nother\r\n"
        )
        self.assertEqual(parse(text, "srt"), [(1000, 3000), (4000, 5000)])

    def test_vtt_metadata_note_style_region_and_layout(self):
        text = """WEBVTT synthetic
Language: en

NOTE a comment
not a cue

STYLE
::cue { color: red; }

REGION
id:top

identifier
00:01.000 --> 00:03.000 align:start line:10%
<v Speaker>synthetic

00:04.000 --> 00:05.000
other
"""
        self.assertEqual(parse(text, "vtt"), [(1000, 3000), (4000, 5000)])

    def test_hour_format_and_arbitrary_cue_order(self):
        text = (
            "WEBVTT\n\n01:01:00.000 --> 01:02:00.001\nlater\n\n00:00.000 --> 00:01.000\nearlier\n"
        )
        self.assertEqual(parse(text, "vtt"), [(3660000, 3720001), (0, 1000)])

    def test_empty_candidate_formats(self):
        self.assertEqual(parse("", "srt"), [])
        self.assertEqual(parse("WEBVTT\n", "vtt"), [])

    def test_invalid_srt_structures(self):
        for text in (
            "garbage",
            "1\n00:00:01,000 --> 00:00:02,000",
            "1\n00:00:01.000 --> 00:00:02.000\npayload",
            "1\n00:60:00,000 --> 01:01:00,000\npayload",
            "1\n00:00:02,000 --> 00:00:01,000\npayload",
            "1\n00:00:01,000 --> 00:00:01,000\npayload",
            "1\n00:00:01,000 --> 00:00:02,000 X1:1\npayload",
            "1\n00:00:01,000 --> 00:00:02,000\ntext\n2\n00:00:03,000 --> 00:00:04,000\ntext",
            "1\n00:00:01,000 --> 00:00:02,000\n\x00private",
        ):
            with self.subTest(text=text), self.assertRaises(InputError):
                parse(text, "srt")

    def test_invalid_vtt_structures_not_silently_skipped(self):
        for text in (
            "not WEBVTT",
            "WEBVTT\n00:00.000 --> 00:01.000\ntext",
            "WEBVTT\nX-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:900000\n",
            "WEBVTT\n\nunknown block",
            "WEBVTT\n\nid\n00:01.000 --> 00:02.000",
            "WEBVTT\n\n00:00.000 --> 00:01.000align:start\ntext",
            "WEBVTT\n\n00:00.000 --> 00:01.000 unknown:x\ntext",
            "WEBVTT\n\n00:00.000 --> 00:01.000\ntext\n\nSTYLE\na {}",
        ):
            with self.subTest(text=text), self.assertRaises(InputError):
                parse(text, "vtt")
        with self.assertRaises(InputError):
            parse("", "ass")

    def test_cue_limit(self):
        with patch("cuecoverage.parser.MAX_CUES", 1):
            with self.assertRaisesRegex(InputError, "limit"):
                parse(
                    "1\n00:00:01,000 --> 00:00:02,000\nx\n\n2\n00:00:02,000 --> 00:00:03,000\nx",
                    "srt",
                )


class FileAndCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.base = self.root / "private-title.srt"
        self.target = self.root / "private-title.vtt"
        self.base.write_text(
            "1\n00:00:01,000 --> 00:00:05,000\nSECRET-DIALOGUE\n", encoding="utf-8"
        )
        self.target.write_text("WEBVTT\n\n00:01.000 --> 00:03.000\nprivate\n", encoding="utf-8")

    def test_file_decode_limits_and_format_override(self):
        self.assertEqual(read(self.base), [(1000, 5000)])
        alias = self.root / "track.txt"
        alias.write_bytes(self.base.read_bytes())
        self.assertEqual(read(alias, kind="srt"), [(1000, 5000)])
        with self.assertRaises(InputError):
            read(alias)
        for limit in (0, 2, 67_108_865):
            with self.assertRaises(InputError):
                read(self.base, max_bytes=limit)
        self.base.write_bytes(b"\xff")
        with self.assertRaisesRegex(InputError, "UTF-8"):
            read(self.base)

    def test_regular_file_requirement_and_source_change(self):
        with self.assertRaisesRegex(InputError, "regular file"):
            read(self.root, kind="srt")
        original_open = Path.open
        path = self.base
        with original_open(path, "rb") as source:

            class ChangingStream:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def fileno(self):
                    return source.fileno()

                def read(self, limit):
                    data = source.read(limit)
                    with original_open(path, "ab") as writer:
                        writer.write(b"\nchanged")
                    return data

            with patch.object(Path, "open", return_value=ChangingStream()):
                with self.assertRaisesRegex(InputError, "changed"):
                    read(path)

    def test_cli_end_to_end_no_dialogue_or_paths_and_source_unchanged(self):
        before = self.base.read_bytes(), self.target.read_bytes()
        command = [sys.executable, "-m", "cuecoverage", str(self.base), str(self.target)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["missing"]["total_ms"], 2000)
        for value in ("SECRET-DIALOGUE", "private", str(self.root)):
            self.assertNotIn(value, result.stdout)
        self.assertEqual(before, (self.base.read_bytes(), self.target.read_bytes()))
        passed = subprocess.run(
            [*command, "--tolerance-ms", "2000"], capture_output=True, text=True
        )
        self.assertEqual(passed.returncode, 0, passed.stderr)

    def test_cli_invalid_input_and_private_error_redaction(self):
        args = [str(self.base), str(self.target)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(args), 1)
        self.assertFalse(json.loads(out.getvalue())["ok"])
        self.target.write_text("SECRET-DIALOGUE\n", encoding="utf-8")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(args), 2)
        self.assertNotIn("SECRET-DIALOGUE", err.getvalue())
        self.target.unlink()
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(main(args), 2)
        self.assertNotIn(str(self.root), err.getvalue())
        with patch("cuecoverage.cli.read", side_effect=KeyboardInterrupt):
            self.assertEqual(main(args), 130)


if __name__ == "__main__":
    unittest.main()
