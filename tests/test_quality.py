import tempfile
import unittest
from pathlib import Path

from tools.quality import find_long_files


class FileLengthTests(unittest.TestCase):
    def test_allows_exact_limit(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "tools").mkdir()
            (root / "tools" / "a.py").write_text("pass\n" * 150)
            self.assertEqual(find_long_files(root), [])

    def test_rejects_over_limit_in_application(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "frontend" / "src").mkdir(parents=True)
            file = root / "frontend" / "src" / "view.vue"
            file.write_text("line\n" * 151)
            self.assertEqual(find_long_files(root), [(file, 151)])

    def test_ignores_generated_migrations_and_dependencies(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for directory in (
                "backend/catalog/migrations",
                "backend/.venv/pkg",
                "backend/.uv-cache/pkg",
            ):
                path = root / directory
                path.mkdir(parents=True)
                (path / "generated.py").write_text("line\n" * 500)
            self.assertEqual(find_long_files(root), [])


if __name__ == "__main__":
    unittest.main()
