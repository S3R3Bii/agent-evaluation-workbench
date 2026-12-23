"""Check packaged bytes against SHA256SUMS. This is not signature verification."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re

ROOT = Path(__file__).resolve().parents[1]


def check(root):
    seen = set()
    for line in (root / "SHA256SUMS").read_text("utf8").splitlines():
        digest, name = line.split("  ", 1)
        parts = PurePosixPath(name)
        if (not re.fullmatch("[0-9a-f]{64}", digest) or not parts.parts or
                parts.is_absolute() or ".." in parts.parts or "\\" in name or ":" in name or name in seen):
            raise ValueError("Invalid manifest entry")
        file = root / name
        if (file.is_symlink() or not file.resolve().is_relative_to(root.resolve()) or
                sha256(file.read_bytes()).hexdigest() != digest):
            raise ValueError(f"Mismatch in {name}")
        seen.add(name)
    if "README.md" not in seen or "dashboard/index.html" not in seen:
        raise ValueError("Incomplete manifest")
    return len(seen)


if __name__ == "__main__":
    print(f"Verified {check(ROOT)} listed files")
