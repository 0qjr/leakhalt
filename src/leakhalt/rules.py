import base64
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import PurePosixPath

from leakhalt.entropy import looks_random

DOCUMENTATION_MARKER = "EXAMPLE"
UNQUOTED_VALUE_SUFFIXES = {
    ".bash",
    ".cfg",
    ".conf",
    ".env",
    ".ini",
    ".properties",
    ".sh",
    ".yaml",
    ".yml",
    ".zsh",
}
UNQUOTED_VALUE_NAMES = ("Dockerfile", ".env", ".npmrc", ".pypirc")
HARMLESS_NAME_ENDINGS = re.compile(
    r"(?:url|uri|path|file|name|id|type|env|field|header|endpoint|length|ttl|expiry|prefix)$",
    re.IGNORECASE,
)
PRIVATE_KEY_HEADER = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")
PRIVATE_KEY_FOOTER = "-----END"
PRIVATE_KEY_CONTENT = re.compile(r"[A-Za-z0-9+/]{40,}={0,2}")
MAXIMUM_PRIVATE_KEY_LENGTH = 20_000
ASSIGNMENT_NAME = (
    r"(?i:password|passwd|passphrase|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)"
    r"(?P<suffix>s?(?:[_.-][\w.-]{0,40}|[A-Z0-9]\w{0,40})?)"
)
ASSIGNMENT_OPERATOR = (
    r"[\"'\]]{0,2}[ \t]{0,20}"
    r"(?::[ \t]?[\w\[\]|. ]{1,40}=|:=|=>|=(?!=)|:)[ \t]{0,20}"
)
QUOTED_ASSIGNMENT = re.compile(
    ASSIGNMENT_NAME
    + ASSIGNMENT_OPERATOR
    + r"[bru]?(?P<quote>[\"'`])(?P<value>[^\s\"'`]{8,500})(?P=quote)"
)
UNQUOTED_ASSIGNMENT = re.compile(
    ASSIGNMENT_NAME + ASSIGNMENT_OPERATOR + r"(?P<value>[^\s\"'`#;,]{8,500})"
)


@dataclass(frozen=True)
class Match:
    rule_id: str
    start: int
    value: str

    @property
    def end(self) -> int:
        return self.start + len(self.value)


@dataclass(frozen=True)
class PatternRule:
    rule_id: str
    pattern: re.Pattern[str]
    is_plausible: Callable[[str], bool] = lambda value: True


def starts_with_encoded_user_id(token: str) -> bool:
    encoded_id = token.split(".")[0]
    padding = "=" * (-len(encoded_id) % 4)
    try:
        return base64.urlsafe_b64decode(encoded_id + padding).isdigit()
    except ValueError:
        return False


PATTERN_RULES = (
    PatternRule(
        "discord_bot_token",
        re.compile(
            r"(?<![\w-])(?P<value>[MNO][\w-]{23,27}\.[\w-]{6}\.[\w-]{27,45})(?![\w-])", re.ASCII
        ),
        starts_with_encoded_user_id,
    ),
    PatternRule(
        "discord_webhook",
        re.compile(
            r"(?P<value>https://(?:(?:ptb|canary)\.)?discord(?:app)?\.com/api/(?:v\d{1,2}/)?"
            r"webhooks/\d{17,20}/[\w-]{60,100})",
            re.ASCII,
        ),
    ),
    PatternRule(
        "stripe_live_key",
        re.compile(r"(?<![A-Za-z0-9])(?P<value>[sr]k_live_[A-Za-z0-9]{16,250})"),
    ),
    PatternRule(
        "stripe_test_key",
        re.compile(r"(?<![A-Za-z0-9])(?P<value>[sr]k_test_[A-Za-z0-9]{16,250})"),
    ),
    PatternRule(
        "github_token",
        re.compile(
            r"(?<![A-Za-z0-9])(?P<value>gh[pousr]_[A-Za-z0-9_]{36,255}"
            r"|github_pat_[A-Za-z0-9]{22}_[A-Za-z0-9]{59})"
        ),
    ),
    PatternRule(
        "aws_access_key",
        re.compile(r"(?<![A-Za-z0-9])(?P<value>(?:AKIA|ASIA)[A-Z2-7]{16})(?![A-Za-z0-9])"),
    ),
    PatternRule(
        "aws_secret_key",
        re.compile(
            r"(?i:aws[\w.-]{0,20}secret[\w.-]{0,20})[\"']?\s{0,5}(?:=>|:=|[:=])\s{0,5}[\"']?"
            r"(?P<value>[A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])"
        ),
        looks_random,
    ),
    PatternRule(
        "google_api_key",
        re.compile(r"(?<![\w-])(?P<value>AIza[\w-]{35})(?![\w-])", re.ASCII),
    ),
)
RULE_IDS = (
    *(rule.rule_id for rule in PATTERN_RULES),
    "private_key",
    "assigned_secret",
    "env_file",
)


def find_matches(path: str, text: str) -> list[Match]:
    precise = [*find_known_formats(text), *find_private_keys(text)]
    generic = [
        match
        for match in find_assigned_secrets(path, text)
        if not any(overlaps(match, other) for other in precise)
    ]
    return sorted([*precise, *generic], key=lambda match: match.start)


def overlaps(first: Match, second: Match) -> bool:
    return first.start < second.end and second.start < first.end


def find_known_formats(text: str) -> Iterator[Match]:
    for rule in PATTERN_RULES:
        for found in rule.pattern.finditer(text):
            value = found["value"]
            if DOCUMENTATION_MARKER not in value and rule.is_plausible(value):
                yield Match(rule.rule_id, found.start("value"), value)


def find_private_keys(text: str) -> Iterator[Match]:
    for header in PRIVATE_KEY_HEADER.finditer(text):
        limit = header.end() + MAXIMUM_PRIVATE_KEY_LENGTH
        footer = text.find(PRIVATE_KEY_FOOTER, header.end(), limit)
        content_end = footer if footer >= 0 else limit
        blocks = list(PRIVATE_KEY_CONTENT.finditer(text, header.end(), content_end))
        if blocks:
            yield Match("private_key", header.start(), text[header.start() : blocks[-1].end()])


def find_assigned_secrets(path: str, text: str) -> Iterator[Match]:
    patterns = [QUOTED_ASSIGNMENT]
    if accepts_unquoted_values(path):
        patterns.append(UNQUOTED_ASSIGNMENT)
    for pattern in patterns:
        for found in pattern.finditer(text):
            has_harmless_name = HARMLESS_NAME_ENDINGS.search(found["suffix"])
            if not has_harmless_name and looks_random(found["value"]):
                yield Match("assigned_secret", found.start("value"), found["value"])


def accepts_unquoted_values(path: str) -> bool:
    file = PurePosixPath(path)
    return file.suffix in UNQUOTED_VALUE_SUFFIXES or file.name.startswith(UNQUOTED_VALUE_NAMES)


def is_env_file(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    return name != ".env.example" and (name == ".env" or name.startswith(".env."))
