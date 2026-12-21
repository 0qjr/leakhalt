# leakhalt

[Français](README.fr.md)

leakhalt blocks a git commit that contains an API key, a token or a `.env` file, and explains how to fix it.

![Terminal showing a commit blocked by leakhalt](docs/commit.png)

## Installation

Python 3.11 or later, git and [pipx](https://pipx.pypa.io) are required.

```
pipx install git+https://github.com/0qjr/leakhalt
```

Then, in each repository to protect:

```
leakhalt install
```

## Usage

### Blocked commit

```
$ git commit -m "Add payment"
.env:1  .env file added to the commit
  Fix: Run git rm --cached on this file, then add it to .gitignore. If it was ever shared, revoke the secret at its provider.
  False positive: leakhalt ignore fdb7ed5bee566e72bdf499a3

payment.py:1  Stripe secret key, live mode
  Value: sk_l********
  Fix: Move the value to an environment variable, then stage the file again. If it was ever shared, revoke the secret at its provider.
  False positive: leakhalt ignore 71e06e896cfc29739599bac9

2 secrets found.
```

Only the first 4 characters of a secret are shown. If the secret is already in the last commit, the message tells you to revoke it, because removing it from the code does not remove it from the history.

### Commands

| Command | Effect |
|---|---|
| `leakhalt install` | Add the `pre-commit` hook to the current repository |
| `leakhalt uninstall` | Remove it |
| `leakhalt scan [path]` | Scan a folder or a file, the current folder by default |
| `leakhalt scan --staged` | Scan what is about to be committed |
| `leakhalt ignore <fingerprint>` | Accept one precise false positive |

`scan` accepts `--json`:

```
$ leakhalt scan --json
{
  "findings": [
    {
      "file": "payment.py",
      "line": 1,
      "type": "stripe_live_key",
      "preview": "sk_l********",
      "fingerprint": "71e06e896cfc29739599bac9",
      "already_committed": false,
      "advice": "Move the value to an environment variable, then stage the file again. If it was ever shared, revoke the secret at its provider."
    }
  ],
  "unreadable_files": []
}
```

| Exit code | Meaning |
|---|---|
| 0 | Nothing found |
| 1 | Secret found |
| 2 | Execution error |

### What is detected

* Discord bot tokens and webhook addresses
* Stripe secret keys, live or test
* GitHub tokens
* AWS access keys
* Google API keys
* PEM private keys
* `.env` and `.env.*` files added to a commit, except `.env.example`
* Random values assigned to names such as `password`, `secret`, `token` or `api_key`

`--staged` reads the content stored in the git index, not the file on the disk. A secret that was staged and then removed only from the disk is therefore found.

### Existing hook

leakhalt never changes a `pre-commit` hook created by something else. It prints the line to add to that hook:

```
leakhalt scan --staged || exit $?
```

The `core.hooksPath` setting of git is respected. If it points outside the repository, `install` tells you that the hook applies to every repository that uses that folder.

## Configuration

False positives are stored in `.leakhaltignore`, at the root of the repository, as fingerprints. Commit this file to share them. A fingerprint covers one value in one file: it stays valid when the line moves, not when the file is renamed.

Messages follow the language of the system. `--lang en` or `--lang fr` changes it for one command.

leakhalt sends nothing over the network.

## Known limits

* The number of rules is small on purpose. [Gitleaks](https://github.com/gitleaks/gitleaks) is a more complete alternative: it knows many more formats and scans the whole git history.
* The history is not scanned. Only the last commit is read, to know whether a secret found is already in it.
* `git commit --no-verify` skips the hook, and git does not run it for an automatic merge.
* A password without digits, shorter than 12 characters or made of several words is not detected.
* Values without quotes are only read in configuration files such as `.env`, `.yml`, `.ini`, `.sh` or `Dockerfile`.
* Binary files, `.git`, `node_modules` and virtual environments are skipped.
* `leakhalt scan` also reads files excluded by `.gitignore`, so it can report the content of your local `.env`.
* A fingerprint does not contain the secret, but someone could use it to check a guess. Do not ignore a real, weak password.

## Development

```
python -m venv .venv
```

Activate the environment, then:

```
pip install -e ".[dev]"
ruff check .
pytest
```

The fake secrets used by the tests are put together while the tests run. None is written in full in a file.

## License

[MIT](LICENSE)
