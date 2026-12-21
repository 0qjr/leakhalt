import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from leakhalt.errors import LeakhaltError

SUBMODULE_MODE = "160000"


@dataclass(frozen=True)
class StagedFile:
    path: str
    object_id: str


def run_git(folder: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(["git", *arguments], cwd=folder, capture_output=True, check=False)
    except FileNotFoundError as error:
        raise LeakhaltError("error_git_missing") from error


def read_git(folder: Path, *arguments: str) -> bytes:
    result = run_git(folder, *arguments)
    if result.returncode != 0:
        details = result.stderr.decode(errors="replace").strip()
        raise LeakhaltError("error_git_failed", details=details)
    return result.stdout


def decode_path(raw_path: bytes) -> str:
    return raw_path.decode("utf-8", errors="surrogateescape")


def get_repository_root(folder: Path) -> Path:
    output = read_git(folder, "rev-parse", "--show-toplevel")
    return Path(decode_path(output.removesuffix(b"\n"))).resolve()


def find_repository_root(folder: Path) -> Path | None:
    if not any((parent / ".git").exists() for parent in (folder, *folder.parents)):
        return None
    return get_repository_root(folder)


def get_hooks_folder(folder: Path) -> Path:
    output = read_git(folder, "rev-parse", "--git-path", "hooks")
    return (folder / decode_path(output.removesuffix(b"\n"))).resolve()


def list_staged_files(root: Path) -> list[StagedFile]:
    output = read_git(
        root,
        "diff",
        "--cached",
        "--raw",
        "-z",
        "--no-abbrev",
        "--no-renames",
        "--no-relative",
        "--no-ext-diff",
        "--ignore-submodules=none",
        "--diff-filter=ACMT",
    )
    fields = output.split(b"\0")[:-1]
    entries = zip(fields[::2], fields[1::2], strict=True)
    return [
        StagedFile(decode_path(raw_path), new_id)
        for (_, new_mode, _, new_id, _), raw_path in (
            (details.decode().split(), raw_path) for details, raw_path in entries
        )
        if new_mode != SUBMODULE_MODE
    ]


def read_objects(root: Path, object_ids: list[str]) -> Iterator[bytes]:
    with subprocess.Popen(
        ["git", "cat-file", "--batch"], cwd=root, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as process:
        for object_id in object_ids:
            process.stdin.write(f"{object_id}\n".encode())
            process.stdin.flush()
            header = process.stdout.readline().split()
            if len(header) != 3:
                raise LeakhaltError("error_git_failed", details=f"cat-file {object_id}")
            yield process.stdout.read(int(header[2]))
            process.stdout.read(1)


def read_last_committed_version(root: Path, path: str) -> bytes | None:
    result = run_git(root, "cat-file", "blob", f"HEAD:{path}")
    return result.stdout if result.returncode == 0 else None
