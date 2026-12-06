#!/usr/bin/env python3
"""Negative controls: gates refuse a zero-subject / missing-tool input with typed exits."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent


def run(script: str, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True, text=True, timeout=120, env=env,
    )


class GateZeroSubjectTests(unittest.TestCase):
    def test_gate_witness_courts_zero_configured(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            r = run("check_gate_witness_courts.py", "--packs", d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("SUBJECT_MISSING:GATE_WITNESS_COURT", r.stderr)

    def test_doc_links_zero_files(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            r = run("check_doc_links.py", "--root", d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("SUBJECT_MISSING", r.stderr)

    def test_doc_links_positive_control_one_valid_readme(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "README.md").write_text("# Title\n\nNo links here.\n", encoding="utf-8")
            r = run("check_doc_links.py", "--root", d)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_git_trust_court_zero_shas(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            wg = Path(d) / "a" / "b" / "c" / "WORKGRAPH.ttl"
            wg.parent.mkdir(parents=True)
            wg.write_text("# no citations\n", encoding="utf-8")
            r = run("git_trust_court.py", "--file", str(wg))
        self.assertEqual(r.returncode, 2)
        self.assertIn("SUBJECT_MISSING", r.stderr)

    def test_source_correspondence_empty_subject(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = root / "src"
            (src / "src/nouns").mkdir(parents=True)
            git = ["git", "-C", str(src)]
            subprocess.run([*git, "init", "-q"], check=True)
            subprocess.run([*git, "-c", "user.name=t", "-c", "user.email=t@t", "commit",
                            "--allow-empty", "-q", "-m", "x"], check=True)
            sha = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True,
                                 text=True, check=True).stdout.strip()
            (root / "ontology.ttl").write_text("# empty\n", encoding="utf-8")
            (root / "contract.toml").write_text(
                f'[source]\nsha = "{sha}"\n[projection]\nontology = "ontology.ttl"\n'
                'type = "cnv:Command"\nnoun_predicate = "cnv:noun"\nverb_predicate = "cnv:verb"\n'
                '[audit]\nkind = "clap-noun-verb"\n',
                encoding="utf-8",
            )
            r = run("check_source_correspondence.py", str(root / "contract.toml"),
                    "--marketplace-root", str(root), "--source-root", str(src))
        self.assertEqual(r.returncode, 2)
        self.assertIn("SUBJECT_MISSING", r.stderr)

    def test_self_pack_scaffolding_tool_missing(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            r = run("check_self_pack_scaffolding.py", env={"PATH": d})
        self.assertEqual(r.returncode, 3)
        self.assertIn("TOOL_MISSING:ggen", r.stderr)


if __name__ == "__main__":
    unittest.main()
