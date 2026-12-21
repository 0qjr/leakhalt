import shlex
import sys
from pathlib import Path

from leakhalt.errors import LeakhaltError
from leakhalt.git import get_hooks_folder
from leakhalt.translation import translate

HOOK_NAME = "pre-commit"
HOOK_MARKER = "leakhalt_hook=1"
HOOK_MODE = 0o755
COMBINATION_LINE = "leakhalt scan --staged || exit $?"
HOOK_TEMPLATE = """#!/bin/sh
{marker}
if command -v leakhalt >/dev/null 2>&1; then
  exec leakhalt scan --staged
fi
if {python} -c 'import leakhalt' >/dev/null 2>&1; then
  exec {python} -m leakhalt scan --staged
fi
printf '%s\\n' {missing_message} >&2
exit 2
"""


def build_hook(language: str) -> str:
    return HOOK_TEMPLATE.format(
        marker=HOOK_MARKER,
        python=shlex.quote(Path(sys.executable).as_posix()),
        missing_message=shlex.quote(translate(language, "hook_command_missing")),
    )


def install_hook(folder: Path, language: str) -> Path:
    hook = get_hooks_folder(folder) / HOOK_NAME
    if is_occupied(hook) and not is_own_hook(hook):
        raise LeakhaltError("error_hook_exists", path=hook, line=COMBINATION_LINE)
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(build_hook(language), encoding="utf-8", newline="\n")
    hook.chmod(HOOK_MODE)
    return hook


def uninstall_hook(folder: Path) -> Path | None:
    hook = get_hooks_folder(folder) / HOOK_NAME
    if not is_occupied(hook):
        return None
    if not is_own_hook(hook):
        raise LeakhaltError("error_hook_foreign", path=hook)
    hook.unlink()
    return hook


def is_occupied(hook: Path) -> bool:
    return hook.exists() or hook.is_symlink()


def is_own_hook(hook: Path) -> bool:
    if hook.is_symlink() or not hook.is_file():
        return False
    return HOOK_MARKER in hook.read_text(encoding="utf-8", errors="replace").splitlines()
