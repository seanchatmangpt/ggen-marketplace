import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack_count import count_packs  # noqa: E402

SCRIPT = Path(__file__).resolve().parent / "pack_count.py"


def raw_dir_count(packs: Path) -> int:
    return sum(1 for d in packs.iterdir() if d.is_dir())


class PackCountTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.packs = Path(self._tmp.name) / "packs"
        self.packs.mkdir()
        for name in ("alpha", "beta", "gamma"):
            (self.packs / name).mkdir()
            (self.packs / name / "pack.toml").write_text('name = "x"\n')
        (self.packs / "no-source").mkdir()  # dir without pack.toml
        (self.packs / "only-ggen").mkdir()
        (self.packs / "only-ggen" / "ggen.toml").write_text("")
        (self.packs / "STRAY.md").write_text("stray\n")

    def test_counts_only_pack_toml(self):
        self.assertEqual(count_packs(self.packs), 3)

    def test_cli_prints_count(self):
        out = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.packs)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(out.stdout.strip(), "3")

    def test_missing_dir_refused(self):
        r = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.packs / "absent")],
            capture_output=True, text=True,
        )
        self.assertEqual(r.returncode, 2)

    def test_red_witness_raw_dir_count_differs(self):
        # Red Witness: counting raw dirs (5) is not the canonical count (3);
        # asserting they are equal must fail, proving the fixtures are non-vacuous.
        self.assertNotEqual(raw_dir_count(self.packs), count_packs(self.packs))


if __name__ == "__main__":
    unittest.main()
