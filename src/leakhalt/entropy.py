import math
import re
from collections import Counter

MINIMUM_LENGTH = 12
MINIMUM_BITS_PER_CHARACTER = 3.0
PLACEHOLDER = re.compile(
    r"example|placeholder|change[_-]?me|replace[_-]?me|your[_-]|dummy|xxxx|\*{3}|\.{3}|"
    r"\$\{|\$\(|\{\{|\{\w+\}|%\(\w+\)|^\$\w+$|^%\w+%$|^<.*>$",
    re.IGNORECASE,
)
ADDRESS_OR_PATH = re.compile(r"\w+://|~?/|\.{1,2}/|[A-Za-z]:\\")


def looks_random(value: str) -> bool:
    return (
        len(value) >= MINIMUM_LENGTH
        and has_letters_and_digits(value)
        and not is_reference(value)
        and measure_entropy(value) >= MINIMUM_BITS_PER_CHARACTER
    )


def has_letters_and_digits(value: str) -> bool:
    return any(character.isalpha() for character in value) and any(
        character.isdigit() for character in value
    )


def is_reference(value: str) -> bool:
    return bool(PLACEHOLDER.search(value) or ADDRESS_OR_PATH.match(value))


def measure_entropy(value: str) -> float:
    total = len(value)
    return -sum(count / total * math.log2(count / total) for count in Counter(value).values())
