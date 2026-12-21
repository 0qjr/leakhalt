import os
import sys

import pytest

import fake_secrets
from leakhalt import cli, hook


@pytest.fixture
def commands_without_leakhalt(monkeypatch):
    folders = os.environ["PATH"].split(os.pathsep)
    names = ("leakhalt", "leakhalt.exe")
    kept = [
        folder
        for folder in folders
        if not any(os.path.exists(os.path.join(folder, name)) for name in names)
    ]
    monkeypatch.setenv("PATH", os.pathsep.join(kept))


def test_real_commit_is_blocked_then_accepted(repository):
    assert cli.main(["install"]) == 0
    repository.stage("app.py", f"TOKEN = '{fake_secrets.discord_bot_token()}'")

    blocked = repository.commit()
    assert blocked.returncode != 0
    assert "Discord bot token" in blocked.stdout + blocked.stderr
    assert repository.git("log", check=False).returncode != 0

    repository.stage("app.py", "TOKEN = None")
    assert repository.commit().returncode == 0
    assert "Change files" in repository.git("log").stdout


def test_hook_uses_the_recorded_python_without_the_command(repository, commands_without_leakhalt):
    cli.main(["install"])
    repository.stage("app.py", fake_secrets.github_token())

    assert "GitHub token" in repository.commit().stderr


def test_missing_tool_blocks_the_commit(
    repository, commands_without_leakhalt, monkeypatch, tmp_path
):
    monkeypatch.setattr(sys, "executable", str(tmp_path / "removed python"))
    cli.main(["install"])
    repository.stage("app.py", "clean")

    commit = repository.commit()
    assert commit.returncode != 0
    assert "leakhalt was not found" in commit.stderr


def test_uninstall_restores_normal_commits(repository):
    cli.main(["install"])
    assert cli.main(["uninstall"]) == 0
    assert cli.main(["uninstall"]) == 0
    repository.stage("app.py", fake_secrets.github_token())

    assert repository.commit().returncode == 0


def test_existing_hook_is_kept(repository, capsys):
    existing = repository.root / ".git" / "hooks" / "pre-commit"
    existing.parent.mkdir(exist_ok=True)
    existing.write_text("#!/bin/sh\necho mine\n")

    assert cli.main(["install"]) == 2
    assert hook.COMBINATION_LINE in capsys.readouterr().err
    assert cli.main(["uninstall"]) == 2
    assert existing.read_text() == "#!/bin/sh\necho mine\n"


def test_combined_hook_blocks_the_commit(repository):
    line = hook.COMBINATION_LINE.replace("leakhalt", "python -m leakhalt", 1)
    existing = repository.root / ".git" / "hooks" / "pre-commit"
    existing.parent.mkdir(exist_ok=True)
    existing.write_text(f"#!/bin/sh\n{line}\necho mine\n", newline="\n")
    existing.chmod(0o755)
    repository.stage("app.py", fake_secrets.github_token())

    assert repository.commit().returncode != 0


def test_configured_hooks_folder_is_used(repository, capsys):
    repository.git("config", "core.hooksPath", "tools/hooks")
    cli.main(["install"])

    assert (repository.root / "tools" / "hooks" / "pre-commit").exists()
    assert not (repository.root / ".git" / "hooks" / "pre-commit").exists()
    assert "every repository" not in capsys.readouterr().out

    repository.stage("app.py", fake_secrets.github_token())
    assert repository.commit().returncode != 0


def test_shared_hooks_folder_is_announced(repository, tmp_path, capsys):
    repository.git("config", "core.hooksPath", (tmp_path / "shared").as_posix())
    cli.main(["install"])

    assert "every repository" in capsys.readouterr().out


def test_install_from_a_subfolder(repository, monkeypatch):
    (repository.root / "src").mkdir()
    monkeypatch.chdir(repository.root / "src")
    cli.main(["install"])

    assert (repository.root / ".git" / "hooks" / "pre-commit").exists()
