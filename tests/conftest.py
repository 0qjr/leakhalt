import os
import subprocess

import pytest

GIT_SETTINGS = "[user]\nname = Test\nemail = test@example.test\n[core]\nautocrlf = false\n"


@pytest.fixture(autouse=True)
def isolated_git(monkeypatch, tmp_path_factory):
    settings = tmp_path_factory.mktemp("settings") / "gitconfig"
    settings.write_text(
        "[user]\nname = Test\nemail = test@example.test\n[core]\nautocrlf = false\n"
    )
    for name in [name for name in os.environ if name.startswith("GIT_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("LANG", "en_US.UTF-8")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.delenv("LC_MESSAGES", raising=False)


class Repository:
    def __init__(self, root):
        self.root = root

    def git(self, *arguments, check=True):
        return subprocess.run(
            ["git", *arguments],
            cwd=self.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=check,
        )

    def write(self, path, content):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content if isinstance(content, bytes) else content.encode())

    def stage(self, path, content):
        self.write(path, content)
        self.git("add", "--force", path)

    def commit(self):
        return self.git("commit", "-m", "Change files", check=False)


@pytest.fixture
def repository(tmp_path, monkeypatch):
    root = (tmp_path / "my project").resolve()
    root.mkdir()
    monkeypatch.chdir(root)
    created = Repository(root)
    created.git("init", "-q")
    return created
