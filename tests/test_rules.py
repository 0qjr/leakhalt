import pytest

import fake_secrets
from leakhalt.rules import RULE_IDS, find_matches, is_env_file

DETECTED = {
    "discord_bot_token": [fake_secrets.discord_bot_token()],
    "discord_webhook": [
        fake_secrets.discord_webhook(),
        fake_secrets.discord_webhook().replace("discord.com/api", "canary.discordapp.com/api/v10"),
    ],
    "stripe_live_key": [fake_secrets.stripe_key("live")],
    "stripe_test_key": [fake_secrets.stripe_key("test")],
    "github_token": [fake_secrets.github_token(), fake_secrets.github_fine_grained_token()],
    "aws_access_key": [fake_secrets.aws_access_key()],
    "google_api_key": [fake_secrets.google_api_key()],
    "private_key": [
        fake_secrets.private_key(),
        fake_secrets.private_key(kind="OPENSSH "),
        fake_secrets.private_key(kind=""),
        fake_secrets.private_key().replace("\n", "\\n"),
        fake_secrets.private_key().rsplit("\n", 1)[0],
    ],
}

NOT_DETECTED = {
    "discord_bot_token": [
        ".".join(["M" * 24, "abcdef", "a" * 38]),
        fake_secrets.discord_bot_token()[:40],
    ],
    "discord_webhook": ["https://discord.com/api/webhooks/{id}/{token}"],
    "stripe_live_key": ["pk" + fake_secrets.stripe_key("live")[2:], "sk_live_short"],
    "stripe_test_key": ["pk" + fake_secrets.stripe_key("test")[2:]],
    "github_token": ["ghp_short", "github_pat_name"],
    "aws_access_key": ["AK" + "IAIOSFODNN7EXAMPLE", fake_secrets.aws_access_key() + "X"],
    "google_api_key": [fake_secrets.google_api_key()[:-1]],
    "private_key": [
        "-----BEGIN PRIVATE KEY-----",
        fake_secrets.private_key().replace("PRIVATE", "PUBLIC"),
    ],
}


def rules_found(text, path="app.py"):
    return [match.rule_id for match in find_matches(path, text)]


@pytest.mark.parametrize(
    ("rule_id", "value"), [(rule, value) for rule, values in DETECTED.items() for value in values]
)
def test_known_formats_are_detected(rule_id, value):
    matches = find_matches("notes.txt", f"before {value} after")

    assert [match.rule_id for match in matches] == [rule_id]
    assert value.startswith(matches[0].value)


@pytest.mark.parametrize(
    ("rule_id", "value"),
    [(rule, value) for rule, values in NOT_DETECTED.items() for value in values],
)
def test_similar_texts_are_accepted(rule_id, value):
    assert rule_id not in rules_found(f"before {value} after")


def test_every_rule_has_a_positive_and_a_negative_case():
    tested_below = {"aws_secret_key", "assigned_secret", "env_file"}

    assert DETECTED.keys() == NOT_DETECTED.keys() == set(RULE_IDS) - tested_below


def test_aws_secret_key_needs_its_name():
    value = fake_secrets.aws_secret_key()

    assert rules_found(f'aws_secret_access_key = "{value}"') == ["aws_secret_key"]
    assert rules_found(f"AWS_SECRET_ACCESS_KEY={value}", ".env") == ["aws_secret_key"]
    assert rules_found(f'checksum = "{value}"') == []


def test_specific_rule_replaces_the_generic_one():
    assert rules_found(f'token = "{fake_secrets.github_token()}"') == ["github_token"]


@pytest.mark.parametrize(
    "template",
    [
        'password = "{}"',
        "DB_PASSWORD='{}'",
        '"api_key": "{}",',
        "apiKey: `{}`",
        'secret: str = "{}"',
        'settings["token"] = "{}"',
        "$token = '{}';",
        "clientSecret => '{}'",
    ],
)
def test_random_values_assigned_to_sensitive_names(template):
    value = fake_secrets.password()
    matches = find_matches("app.py", template.format(value))

    assert [(match.rule_id, match.value) for match in matches] == [("assigned_secret", value)]


@pytest.mark.parametrize("path", [".env", ".env.local", "config/app.yml", "Dockerfile", "a.sh"])
def test_unquoted_values_are_read_in_configuration_files(path):
    line = f"DB_PASSWORD={fake_secrets.password()}"

    assert rules_found(line, path) == ["assigned_secret"]
    assert rules_found(line, "app.py") == []


@pytest.mark.parametrize(
    "line",
    [
        'password = "short1"',
        'password = "changeme12345"',
        'password = "correct horse battery 1"',
        'password = "aaaaaaaaaaaa1111"',
        'password = "onlylettersinthisvalue"',
        'password = "${DB_PASSWORD_2}"',
        'token = f"{token1}"',
        'token = "{{ vault_token_1 }}"',
        'api_key = os.environ["API_KEY_2"]',
        'token_url = "auth2.service.test/v1/login"',
        'token = "https://auth2.service.test/v1"',
        'secret = "/run/secrets/database1"',
        'if password == "a7Hq82kLmZ90xPwQ":',
        'tokenizer = "bert2base4uncased8model"',
        'commit = "a7Hq82kLmZ90xPwQ"',
    ],
)
def test_ordinary_assignments_are_accepted(line):
    assert rules_found(line) == []


@pytest.mark.parametrize("path", [".env", "api/.env", ".env.local", ".env.production", ".ENV"])
def test_env_files_are_recognized(path):
    assert is_env_file(path)


@pytest.mark.parametrize("path", [".env.example", "api/.env.example", ".envrc", "env.py", "a.env"])
def test_other_files_are_not_env_files(path):
    assert not is_env_file(path)


def test_long_lines_are_scanned_quickly():
    text = "token" * 200_000 + "=" + "-" * 1000

    assert rules_found(text) == []
