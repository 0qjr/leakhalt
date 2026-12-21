import re
from string import Formatter

import pytest

from leakhalt.rules import RULE_IDS
from leakhalt.translation import detect_system_language, load_messages


def placeholders(text):
    return {name for _, name, _, _ in Formatter().parse(text) if name}


def test_both_languages_have_the_same_messages():
    english = load_messages("en")
    french = load_messages("fr")

    assert english.keys() == french.keys()
    for key, text in english.items():
        assert placeholders(text) == placeholders(french[key]), key


@pytest.mark.parametrize("language", ["en", "fr"])
def test_messages_do_not_use_dashes_as_punctuation(language):
    for text in load_messages(language).values():
        assert not re.search(r"[\u2013\u2014]|\s-\s", text)


def test_every_rule_has_a_title():
    assert all(f"rule_{rule_id}" in load_messages("en") for rule_id in RULE_IDS)


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ({"LANG": "fr_FR.UTF-8"}, "fr"),
        ({"LANG": "de_DE"}, "en"),
        ({"LC_ALL": "C.UTF-8", "LANG": "fr_FR"}, "fr"),
    ],
)
def test_system_language_detection(environment, expected):
    assert detect_system_language(environment) == expected
