import os
import subprocess
import sys

import pytest

from leakhalt import __version__, cli


def test_version(capsys):
    with pytest.raises(SystemExit) as stop:
        cli.main(["--version"])

    assert stop.value.code == 0
    assert capsys.readouterr().out.strip() == f"leakhalt {__version__}"


@pytest.mark.parametrize("arguments", [["--lang", "fr", "--help"], ["scan", "--lang", "fr", "-h"]])
def test_help_follows_the_language_option(arguments, capsys):
    with pytest.raises(SystemExit):
        cli.main(arguments)

    assert "langue des messages" in capsys.readouterr().out


@pytest.mark.parametrize(
    "arguments", [[], ["unknown"], ["scan", ".", "--staged"], ["scan", "--lang", "de"]]
)
def test_invalid_usage_returns_two(arguments):
    with pytest.raises(SystemExit) as stop:
        cli.main(arguments)

    assert stop.value.code == 2


def test_redirected_output_is_utf8(tmp_path):
    result = subprocess.run(
        [sys.executable, "-m", "leakhalt", "uninstall", "--lang", "fr"],
        cwd=tmp_path,
        env={**os.environ, "GIT_DIR": str(tmp_path / "missing")},
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert result.stderr.decode("utf-8").startswith("git a renvoy\u00e9 une erreur")
