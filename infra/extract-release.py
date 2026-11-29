import re
import shutil
import sys
import tarfile
from pathlib import Path

IMAGE_FILE = "images.tar.gz"
RELEASE_FILES = {
    "REVISION",
    IMAGE_FILE,
    "compose.yaml",
    "compose.server.yaml",
    "infra/nginx.conf",
    "infra/render-server-nginx.py",
}


def extract(revision: str, directory: Path) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Invalid release revision")
    remaining = set(RELEASE_FILES)
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as bundle:
        for entry in bundle:
            maximum = 512 * 1024**2 if entry.name == IMAGE_FILE else 1024**2
            if (
                entry.name not in remaining
                or not entry.isfile()
                or not 0 < entry.size <= maximum
            ):
                raise ValueError("Unexpected release archive member")
            destination = directory / entry.name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with bundle.extractfile(entry) as source, destination.open("xb") as target:
                shutil.copyfileobj(source, target)
            remaining.remove(entry.name)
    if remaining or (directory / "REVISION").read_text().strip() != revision:
        raise ValueError("Incomplete archive or revision mismatch")


if __name__ == "__main__":
    try:
        extract(sys.argv[1], Path(sys.argv[2]))
    except (ValueError, OSError, tarfile.TarError) as error:
        sys.exit(f"Cannot unpack release: {error}")
