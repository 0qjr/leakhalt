import hashlib
import re
from pathlib import Path

from leakhalt.errors import LeakhaltError

IGNORE_FILE_NAME = ".leakhaltignore"
FINGERPRINT_LENGTH = 24
FINGERPRINT = re.compile(rf"[0-9a-f]{{{FINGERPRINT_LENGTH}}}")


def compute_fingerprint(rule_id: str, path: str, value: str) -> str:
    identity = "\0".join([rule_id, path, value])
    digest = hashlib.sha256(identity.encode("utf-8", errors="surrogateescape"))
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def load_ignored_fingerprints(root: Path) -> set[str]:
    ignore_file = root / IGNORE_FILE_NAME
    if not ignore_file.exists():
        return set()
    return set(FINGERPRINT.findall(ignore_file.read_text(encoding="utf-8")))


def add_ignored_fingerprint(root: Path, fingerprint: str) -> bool:
    if not FINGERPRINT.fullmatch(fingerprint):
        raise LeakhaltError("error_fingerprint", length=FINGERPRINT_LENGTH)
    fingerprints = load_ignored_fingerprints(root)
    if fingerprint in fingerprints:
        return False
    content = "\n".join(sorted([*fingerprints, fingerprint])) + "\n"
    (root / IGNORE_FILE_NAME).write_text(content, encoding="utf-8", newline="\n")
    return True
