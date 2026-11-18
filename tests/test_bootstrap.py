import tempfile
import unittest
from pathlib import Path

from tools.bootstrap import write_environment


class BootstrapTests(unittest.TestCase):
    def test_creates_nonempty_distinct_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertTrue(write_environment(root))
            values = dict(
                line.split("=", 1)
                for line in (root / ".env").read_text(encoding="utf-8").splitlines()
            )
            secrets = [
                values[name]
                for name in (
                    "POSTGRES_PASSWORD",
                    "DJANGO_SECRET_KEY",
                    "DEMO_DISPATCHER1_PASSWORD",
                    "DEMO_DISPATCHER2_PASSWORD",
                )
            ]
            self.assertTrue(all(len(value) >= 24 for value in secrets))
            self.assertEqual(len(set(secrets)), 4)
            self.assertIn(values["POSTGRES_PASSWORD"], values["DATABASE_URL"])

    def test_never_overwrites_existing_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            existing = b"CUSTOM=value\n"
            (root / ".env").write_bytes(existing)
            self.assertFalse(write_environment(root))
            self.assertEqual((root / ".env").read_bytes(), existing)


if __name__ == "__main__":
    unittest.main()
