import json
import locale
import os
from collections.abc import Mapping
from functools import lru_cache
from importlib.resources import files

LANGUAGES = ("en", "fr")
LOCALE_VARIABLES = ("LC_ALL", "LC_MESSAGES", "LANG")
NEUTRAL_LOCALES = ("C", "POSIX")


@lru_cache
def load_messages(language: str) -> dict[str, str]:
    source = files("leakhalt") / "locales" / f"{language}.json"
    return json.loads(source.read_text(encoding="utf-8"))


def translate(language: str, key: str, **values: object) -> str:
    return load_messages(language)[key].format(**values)


def translate_count(language: str, key: str, count: int) -> str:
    singular = count < 2 if language == "fr" else count == 1
    return translate(language, f"{key}_{'one' if singular else 'other'}", count=count)


def detect_system_language(environ: Mapping[str, str] = os.environ) -> str:
    configured = (environ.get(name, "") for name in LOCALE_VARIABLES)
    chosen = next((value for value in configured if is_specific_locale(value)), None)
    system_locale = chosen or locale.getlocale()[0] or ""
    return "fr" if system_locale.lower().startswith("fr") else "en"


def is_specific_locale(value: str) -> bool:
    return bool(value) and value.split(".")[0] not in NEUTRAL_LOCALES
