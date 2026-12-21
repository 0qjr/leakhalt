import json
import shutil

import pytest

import fake_secrets
from leakhalt import cli
from leakhalt.ignores import IGNORE_FILE_NAME
from leakhalt.sources import Document, UnreadableFile


def scan(capsys, *arguments):
    code = cli.main(["scan", "--json", *arguments])
    report = json.loads(capsys.readouterr().out)
    return code, [(item["file"], item["line"], item["type"]) for item in report["findings"]]


def test_folder_scan_reports_file_and_line(tmp_path, capsys):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text(f"\n\nkey = '{fake_secrets.github_token()}'\n")

    assert scan(capsys, str(tmp_path)) == (1, [("src/app.py", 3, "github_token")])


def test_single_file_can_be_scanned(tmp_path, capsys):
    file = tmp_path / "notes.txt"
    file.write_text(fake_secrets.google_api_key())

    assert scan(capsys, str(file)) == (1, [("notes.txt", 1, "google_api_key")])


def test_clean_folder(tmp_path, capsys):
    (tmp_path / "app.py").write_text("print('hello')")

    assert scan(capsys, str(tmp_path)) == (0, [])


def test_dependencies_git_and_binary_files_are_skipped(tmp_path, capsys):
    token = fake_secrets.github_token()
    for path in (".git/a", "node_modules/b/c.js", "venv/d.py", ".venv/e.py", "custom/f.py"):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(token)
    shutil.rmtree(tmp_path / ".git")
    (tmp_path / "custom" / "pyvenv.cfg").write_text("")
    (tmp_path / "image.png").write_bytes(b"\x89PNG\0" + token.encode())

    assert scan(capsys, str(tmp_path)) == (0, [])


def test_utf16_files_are_read(tmp_path, capsys):
    (tmp_path / "out.txt").write_text("a\n" + fake_secrets.github_token(), encoding="utf-16")

    assert scan(capsys, str(tmp_path)) == (1, [("out.txt", 2, "github_token")])


def test_unreadable_file_is_an_error_unless_a_secret_is_found(tmp_path, capsys, monkeypatch):
    unreadable = UnreadableFile("locked.txt", "Permission denied")
    monkeypatch.setattr(cli, "read_folder_documents", lambda target, root: [unreadable])
    assert cli.main(["scan", str(tmp_path)]) == 2
    assert "locked.txt" in capsys.readouterr().err

    found = Document("a.txt", fake_secrets.github_token().encode())
    monkeypatch.setattr(cli, "read_folder_documents", lambda target, root: [unreadable, found])
    assert cli.main(["scan", str(tmp_path)]) == 1


def test_staged_scan_reads_the_index_and_not_the_disk(repository, capsys):
    repository.stage("app.py", f"key = '{fake_secrets.github_token()}'")
    repository.write("app.py", "key = None")
    assert scan(capsys, "--staged") == (1, [("app.py", 1, "github_token")])
    assert scan(capsys, ".") == (0, [])

    repository.git("add", "app.py")
    repository.write("app.py", f"key = '{fake_secrets.github_token()}'")
    assert scan(capsys, "--staged") == (0, [])


def test_staged_scan_handles_unusual_paths_from_a_subfolder(repository, capsys, monkeypatch):
    token = fake_secrets.github_token()
    repository.stage("caf\u00e9 menu/a b.txt", token)
    repository.stage("other/empty.txt", "")
    repository.stage("other/last.txt", token)
    monkeypatch.chdir(repository.root / "other")

    assert scan(capsys, "--staged") == (
        1,
        [("caf\u00e9 menu/a b.txt", 1, "github_token"), ("other/last.txt", 1, "github_token")],
    )


def test_env_files_are_refused_in_a_commit(repository, capsys):
    repository.stage(".env", "DEBUG=1")
    repository.stage("api/.env.local", "DEBUG=1")
    repository.stage(".env.example", "DEBUG=")

    assert scan(capsys, "--staged") == (
        1,
        [(".env", 1, "env_file"), ("api/.env.local", 1, "env_file")],
    )


def test_deleting_a_file_with_a_secret_is_allowed(repository, capsys):
    repository.stage(".env", fake_secrets.github_token())
    repository.commit()
    repository.git("rm", "-q", "--cached", ".env")

    assert scan(capsys, "--staged") == (0, [])


def test_committed_secret_advises_to_revoke(repository, capsys):
    token = fake_secrets.github_token()
    repository.stage("app.py", token)
    cli.main(["scan", "--staged"])
    assert "already in a commit" not in capsys.readouterr().out

    repository.commit()
    cli.main(["scan"])
    assert "already in a commit: revoke" in capsys.readouterr().out


def test_secret_is_never_printed_in_full(repository, capsys):
    secrets = [
        fake_secrets.github_token(),
        fake_secrets.stripe_key("live"),
        fake_secrets.private_key(),
        fake_secrets.discord_webhook(),
    ]
    repository.stage("app.txt", "\n".join(secrets))

    for options in ([], ["--json"]):
        cli.main(["scan", "--staged", *options])
        output = capsys.readouterr().out
        for secret in secrets:
            assert secret[:4] + "********" in output
            assert secret[:12] not in output


def test_ignored_fingerprint_accepts_only_that_secret(repository, capsys):
    first = fake_secrets.github_token()
    repository.stage("app.py", first)
    cli.main(["scan", "--json"])
    fingerprint = json.loads(capsys.readouterr().out)["findings"][0]["fingerprint"]

    assert cli.main(["ignore", fingerprint]) == 0
    assert cli.main(["ignore", fingerprint]) == 0
    capsys.readouterr()
    stored = (repository.root / IGNORE_FILE_NAME).read_text()
    assert stored == f"{fingerprint}\n"
    assert first not in stored

    repository.stage("app.py", f"\n\n{first}")
    assert scan(capsys, "--staged") == (0, [])
    repository.stage("app.py", f"{first}\n{fake_secrets.github_token()}")
    assert scan(capsys, "--staged") == (1, [("app.py", 2, "github_token")])


@pytest.mark.parametrize(
    "arguments", [["scan", "missing"], ["scan", "--staged"], ["install"], ["ignore", "abc"]]
)
def test_errors_return_two(tmp_path, monkeypatch, capsys, arguments):
    monkeypatch.chdir(tmp_path)

    assert cli.main(arguments) == 2
    assert capsys.readouterr().err


def test_control_characters_in_paths_are_escaped(monkeypatch, tmp_path, capsys):
    document = Document("a\x1b[31m.txt", fake_secrets.github_token().encode())
    monkeypatch.setattr(cli, "read_folder_documents", lambda target, root: [document])

    cli.main(["scan", str(tmp_path)])

    assert "\x1b" not in capsys.readouterr().out
