"""Validate both distributions from clean installed environments, outside the checkout."""

import json
import os
import subprocess
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def checked(command, **kwargs):
    result = subprocess.run(command, capture_output=True, text=True, **kwargs)
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result


def main():
    with tempfile.TemporaryDirectory(prefix="cuecoverage-smoke-") as directory:
        scratch = Path(directory)
        for suffix in ("*.whl", "*.tar.gz"):
            (artifact,) = (ROOT / "dist").glob(suffix)
            environment = scratch / ("wheel" if suffix == "*.whl" else "sdist")
            venv.EnvBuilder(with_pip=True).create(environment)
            binaries = environment / ("Scripts" if os.name == "nt" else "bin")
            python = binaries / ("python.exe" if os.name == "nt" else "python")
            executable = binaries / ("cuecoverage.exe" if os.name == "nt" else "cuecoverage")
            checked(
                [str(python), "-m", "pip", "install", "--disable-pip-version-check", str(artifact)],
                cwd=scratch,
            )
            checked([str(executable), "--version"], cwd=scratch)
            command = [str(executable), str(ROOT / "examples/baseline.srt")]
            aligned = checked(
                [*command, str(ROOT / "examples/aligned.vtt"), "--fail-on", "any"], cwd=scratch
            )
            assert json.loads(aligned.stdout)["raw_overlap_ms"] == 6000
            failed = subprocess.run(
                [*command, str(ROOT / "examples/missing.vtt")],
                capture_output=True,
                text=True,
                cwd=scratch,
            )
            assert failed.returncode == 1, failed.stderr
            report = json.loads(failed.stdout)
            assert report["missing"]["total_ms"] == 1200 and report["extra"]["total_ms"] == 1000
            checked([str(python), "-m", "pip", "uninstall", "-y", "cuecoverage"], cwd=scratch)
            print(f"PASS {artifact.name}: isolated install, subtitle examples, uninstall")


if __name__ == "__main__":
    main()
