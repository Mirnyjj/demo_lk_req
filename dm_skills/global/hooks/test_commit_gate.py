import importlib
import sys
import tempfile
import unittest
from pathlib import Path

gate = importlib.import_module("commit-gate")


class CommitGateTests(unittest.TestCase):
    def test_rejects_repository_without_check_runner(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotEqual(gate.run_checks(Path(folder)), 0)

    def test_runs_real_repository_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            (root / "tools" / "quality.py").write_text(
                "from pathlib import Path\nPath('checked').write_text('ok')\n",
                encoding="utf-8",
            )
            self.assertEqual(gate.run_checks(root), 0)
            self.assertTrue((root / "checked").exists())

    def test_propagates_failed_check_exit_status(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            (root / "tools" / "quality.py").write_text(
                "raise SystemExit(7)\n", encoding="utf-8"
            )
            self.assertEqual(gate.run_checks(root), 7)

    def test_does_not_execute_relative_to_callers_directory(self):
        with tempfile.TemporaryDirectory(prefix="codex gate ") as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            (root / "tools" / "quality.py").write_text(
                "import sys\nfrom pathlib import Path\n"
                "assert Path.cwd().name.startswith('codex gate ')\n"
                "assert sys.argv[1:] == ['check']\n",
                encoding="utf-8",
            )
            self.assertEqual(gate.run_checks(root), 0)


if __name__ == "__main__":
    sys.exit(not unittest.main(exit=False).result.wasSuccessful())
