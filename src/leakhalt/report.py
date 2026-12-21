import json

from leakhalt.scanner import Finding
from leakhalt.sources import UnreadableFile
from leakhalt.translation import translate, translate_count


def format_json(language: str, findings: list[Finding], unreadable: list[UnreadableFile]) -> str:
    report = {
        "findings": [
            {
                "file": finding.path,
                "line": finding.line,
                "type": finding.rule_id,
                "preview": finding.preview,
                "fingerprint": finding.fingerprint,
                "already_committed": finding.is_committed,
                "advice": build_advice(language, finding),
            }
            for finding in findings
        ],
        "unreadable_files": [{"file": file.path, "reason": file.reason} for file in unreadable],
    }
    return json.dumps(report, indent=2)


def format_text(language: str, findings: list[Finding]) -> str:
    if not findings:
        return translate(language, "nothing_found")
    blocks = [format_finding(language, finding) for finding in findings]
    summary = translate_count(language, "secrets_found", len(findings))
    return "\n\n".join([*blocks, summary])


def format_finding(language: str, finding: Finding) -> str:
    title = translate(language, f"rule_{finding.rule_id}")
    lines = [f"{escape_control_characters(finding.path)}:{finding.line}  {title}"]
    if finding.preview:
        lines.append(translate(language, "label_value", value=finding.preview))
    lines.append(translate(language, "label_advice", advice=build_advice(language, finding)))
    lines.append(translate(language, "label_ignore", fingerprint=finding.fingerprint))
    return "\n  ".join(lines)


def build_advice(language: str, finding: Finding) -> str:
    is_file = finding.rule_id == "env_file"
    fix = translate(language, "advice_env_file" if is_file else "advice_secret")
    exposure = translate(language, "advice_committed" if finding.is_committed else "advice_shared")
    return f"{fix} {exposure}"


def format_unreadable(language: str, file: UnreadableFile) -> str:
    path = escape_control_characters(file.path)
    return translate(language, "file_unreadable", path=path, reason=file.reason)


def escape_control_characters(text: str) -> str:
    return "".join(
        character if character.isprintable() else ascii(character)[1:-1] for character in text
    )
