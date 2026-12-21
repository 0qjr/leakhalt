import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from leakhalt.git import list_staged_files, read_objects

IGNORED_FOLDERS = {".git", "node_modules", ".venv", "venv"}
VIRTUAL_ENVIRONMENT_MARKER = "pyvenv.cfg"


@dataclass(frozen=True)
class Document:
    path: str
    content: bytes


@dataclass(frozen=True)
class UnreadableFile:
    path: str
    reason: str


def read_staged_documents(root: Path) -> Iterator[Document]:
    staged_files = [file for file in list_staged_files(root) if not is_in_ignored_folder(file.path)]
    contents = read_objects(root, [file.object_id for file in staged_files])
    for file, content in zip(staged_files, contents, strict=True):
        yield Document(file.path, content)


def is_in_ignored_folder(path: str) -> bool:
    return not IGNORED_FOLDERS.isdisjoint(PurePosixPath(path).parts[:-1])


def read_folder_documents(target: Path, root: Path) -> Iterator[Document | UnreadableFile]:
    for entry in list_files(target):
        if isinstance(entry, OSError):
            yield UnreadableFile(make_relative(Path(entry.filename), root), entry.strerror)
            continue
        path = make_relative(entry, root)
        try:
            yield Document(path, entry.read_bytes())
        except OSError as error:
            yield UnreadableFile(path, error.strerror)


def list_files(target: Path) -> Iterator[Path | OSError]:
    if target.is_file():
        yield target
        return
    errors: list[OSError] = []
    for folder, subfolders, names in os.walk(target, onerror=errors.append):
        subfolders[:] = sorted(
            name for name in subfolders if not is_ignored_folder(Path(folder, name))
        )
        for name in sorted(names):
            file = Path(folder, name)
            if file.is_file() and not file.is_symlink():
                yield file
    yield from errors


def is_ignored_folder(folder: Path) -> bool:
    return folder.name in IGNORED_FOLDERS or (folder / VIRTUAL_ENVIRONMENT_MARKER).exists()


def make_relative(file: Path, root: Path) -> str:
    return file.relative_to(root).as_posix()
