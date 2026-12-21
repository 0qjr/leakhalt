import argparse
import sys
from collections.abc import Sequence
from io import TextIOWrapper
from pathlib import Path

from leakhalt import __version__
from leakhalt.errors import LeakhaltError
from leakhalt.git import find_repository_root, get_repository_root
from leakhalt.hook import install_hook, uninstall_hook
from leakhalt.ignores import IGNORE_FILE_NAME, add_ignored_fingerprint, load_ignored_fingerprints
from leakhalt.report import format_json, format_text, format_unreadable
from leakhalt.scanner import Finding, scan_documents
from leakhalt.sources import UnreadableFile, read_folder_documents, read_staged_documents
from leakhalt.translation import LANGUAGES, detect_system_language, translate

NOTHING_FOUND = 0
SECRET_FOUND = 1
EXECUTION_ERROR = 2


def select_language(arguments: Sequence[str]) -> str:
    parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument("--lang")
    known, _ = parser.parse_known_args(arguments)
    return known.lang if known.lang in LANGUAGES else detect_system_language()


def build_parser(language: str) -> argparse.ArgumentParser:
    language_option = argparse.ArgumentParser(add_help=False)
    language_option.add_argument(
        "--lang", choices=LANGUAGES, help=translate(language, "help_language")
    )
    parser = argparse.ArgumentParser(
        prog="leakhalt",
        description=translate(language, "help_description"),
        parents=[language_option],
    )
    parser.add_argument("--version", action="version", version=f"leakhalt {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    def add_command(name: str) -> argparse.ArgumentParser:
        help_text = translate(language, f"help_{name}")
        return commands.add_parser(
            name, help=help_text, description=help_text, parents=[language_option]
        )

    add_command("install")
    add_command("uninstall")
    scan = add_command("scan")
    target = scan.add_mutually_exclusive_group()
    target.add_argument("path", nargs="?", help=translate(language, "help_path"))
    target.add_argument("--staged", action="store_true", help=translate(language, "help_staged"))
    scan.add_argument("--json", action="store_true", help=translate(language, "help_json"))
    ignore = add_command("ignore")
    ignore.add_argument("fingerprint", help=translate(language, "help_fingerprint"))
    return parser


def install(language: str) -> int:
    folder = Path.cwd()
    hook = install_hook(folder, language)
    print(translate(language, "hook_installed", path=hook))
    if not hook.is_relative_to(get_repository_root(folder)):
        print(translate(language, "hook_outside_repository"))
    return NOTHING_FOUND


def uninstall(language: str) -> int:
    hook = uninstall_hook(Path.cwd())
    message_key = "hook_removed" if hook else "hook_absent"
    print(translate(language, message_key, path=hook))
    return NOTHING_FOUND


def ignore(language: str, fingerprint: str) -> int:
    folder = Path.cwd().resolve()
    root = find_repository_root(folder) or folder
    is_new = add_ignored_fingerprint(root, fingerprint)
    message_key = "fingerprint_added" if is_new else "fingerprint_known"
    print(translate(language, message_key, file=root / IGNORE_FILE_NAME))
    return NOTHING_FOUND


def scan(language: str, path: str | None, staged: bool, as_json: bool) -> int:
    findings, unreadable = scan_staged() if staged else scan_path(Path(path or "."))
    for file in unreadable:
        print(format_unreadable(language, file), file=sys.stderr)
    if as_json:
        print(format_json(language, findings, unreadable))
    elif findings or not unreadable:
        print(format_text(language, findings))
    if findings:
        return SECRET_FOUND
    return EXECUTION_ERROR if unreadable else NOTHING_FOUND


def scan_staged() -> tuple[list[Finding], list[UnreadableFile]]:
    root = get_repository_root(Path.cwd())
    ignored = load_ignored_fingerprints(root)
    documents = read_staged_documents(root)
    return list(scan_documents(documents, ignored, root, blocks_env_files=True)), []


def scan_path(target: Path) -> tuple[list[Finding], list[UnreadableFile]]:
    if not target.exists():
        raise LeakhaltError("error_path_missing", path=target)
    target = target.resolve()
    folder = target if target.is_dir() else target.parent
    repository_root = find_repository_root(folder)
    root = repository_root or folder
    unreadable: list[UnreadableFile] = []

    def keep_readable_documents():
        for entry in read_folder_documents(target, root):
            if isinstance(entry, UnreadableFile):
                unreadable.append(entry)
            else:
                yield entry

    findings = scan_documents(
        keep_readable_documents(),
        load_ignored_fingerprints(root),
        repository_root,
        blocks_env_files=False,
    )
    return list(findings), unreadable


def prepare_output(stream: TextIOWrapper) -> None:
    encoding = stream.encoding if stream.isatty() else "utf-8"
    stream.reconfigure(encoding=encoding, errors="backslashreplace")


def run_command(language: str, options: argparse.Namespace) -> int:
    match options.command:
        case "install":
            return install(language)
        case "uninstall":
            return uninstall(language)
        case "ignore":
            return ignore(language, options.fingerprint)
        case _:
            return scan(language, options.path, options.staged, options.json)


def main(arguments: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        prepare_output(stream)
    given = sys.argv[1:] if arguments is None else arguments
    language = select_language(given)
    options = build_parser(language).parse_args(given)
    try:
        return run_command(language, options)
    except LeakhaltError as error:
        print(translate(language, error.message_key, **error.values), file=sys.stderr)
    except OSError as error:
        print(translate(language, "error_system", details=error), file=sys.stderr)
    return EXECUTION_ERROR
