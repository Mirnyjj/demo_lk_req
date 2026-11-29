import io
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

EXTRACTOR = Path(__file__).resolve().parents[1] / "infra" / "extract-release.py"
REVISION = "1" * 40


class ReleaseArchiveTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.directory = Path(scratch.name)
        self.destination = self.directory / "release"
        self.destination.mkdir()

    def extract(self, *, revision=REVISION, extra=None):
        contents = {
            "REVISION": f"{revision}\n".encode(),
            "images.tar.gz": b"image bytes",
            "compose.yaml": b"compose",
            "compose.server.yaml": b"server compose",
            "infra/nginx.conf": b"nginx",
            "infra/render-server-nginx.py": b"renderer",
        }
        if extra:
            contents.update(extra)
        bundle = io.BytesIO()
        with tarfile.open(fileobj=bundle, mode="w") as archive:
            for name, data in contents.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        return subprocess.run(
            [sys.executable, EXTRACTOR, REVISION, self.destination],
            input=bundle.getvalue(),
            capture_output=True,
            check=False,
        )

    def test_accepts_requested_release_with_both_configuration_and_images(self):
        result = self.extract()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            (self.destination / "images.tar.gz").read_bytes(), b"image bytes"
        )
        self.assertEqual((self.destination / "infra/nginx.conf").read_bytes(), b"nginx")

    def test_refuses_archive_for_a_different_commit(self):
        result = self.extract(revision="2" * 40)
        self.assertNotEqual(result.returncode, 0)

    def test_does_not_write_outside_release_directory(self):
        result = self.extract(extra={"../overwritten": b"unexpected"})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.directory / "overwritten").exists())
