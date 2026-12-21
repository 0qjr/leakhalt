import codecs
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path

from leakhalt.git import read_last_committed_version
from leakhalt.ignores import compute_fingerprint
from leakhalt.rules import find_matches, is_env_file
from leakhalt.sources import Document

BINARY_SAMPLE_BYTES = 8000
VISIBLE_CHARACTERS = 4
MASK = "********"
UTF16_MARKS = (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule_id: str
    preview: str
    fingerprint: str
    is_committed: bool


def scan_documents(
    documents: Iterable[Document],
    ignored_fingerprints: set[str],
    repository_root: Path | None,
    blocks_env_files: bool,
) -> Iterator[Finding]:
    for document in documents:
        findings = [
            (line, rule_id, value)
            for line, rule_id, value in find_secrets(document, blocks_env_files)
            if compute_fingerprint(rule_id, document.path, value) not in ignored_fingerprints
        ]
        committed_text = read_committed_text(repository_root, document.path) if findings else None
        for line, rule_id, value in findings:
            yield Finding(
                path=document.path,
                line=line,
                rule_id=rule_id,
                preview=mask(value),
                fingerprint=compute_fingerprint(rule_id, document.path, value),
                is_committed=committed_text is not None and value in committed_text,
            )


def find_secrets(document: Document, blocks_env_files: bool) -> Iterator[tuple[int, str, str]]:
    if blocks_env_files and is_env_file(document.path):
        yield 1, "env_file", ""
    text = decode_text(document.content)
    for match in find_matches(document.path, text):
        yield text.count("\n", 0, match.start) + 1, match.rule_id, match.value


def decode_text(content: bytes) -> str:
    if content.startswith(UTF16_MARKS):
        return content.decode("utf-16", errors="replace")
    if b"\0" in content[:BINARY_SAMPLE_BYTES]:
        return ""
    return content.decode("utf-8", errors="replace")


def read_committed_text(repository_root: Path | None, path: str) -> str | None:
    if repository_root is None:
        return None
    content = read_last_committed_version(repository_root, path)
    return None if content is None else decode_text(content)


def mask(value: str) -> str:
    return value[:VISIBLE_CHARACTERS] + MASK if value else ""
