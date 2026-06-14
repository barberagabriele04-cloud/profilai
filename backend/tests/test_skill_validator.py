"""Test del validatore SKILL.md."""

from pathlib import Path

from app.llm.skill_validator import validate_skill_md


def _example() -> str:
    candidates = [
        Path(__file__).parent.parent.parent / "SKILL.md.example",
        Path(__file__).parent.parent.parent / "SKILL.md.example",
    ]
    for c in candidates:
        if c.is_file():
            return c.read_text(encoding="utf-8")
    raise FileNotFoundError("SKILL.md.example not found")


def test_marco_example_passes_validation():
    report = validate_skill_md(_example())
    assert report.ok, f"Marco example must pass; got: {[i.code for i in report.issues]}"
    assert 200 <= report.line_count <= 500


def test_template_with_placeholders_fails():
    text = "---\nname: x\ndescription: y\n---\n# Body\n{{summary_paragraph}}\n" + ("blah\n" * 250)
    report = validate_skill_md(text)
    assert not report.ok
    codes = [i.code for i in report.issues]
    assert "placeholders_residual" in codes


def test_invalid_yaml_frontmatter_fails():
    text = "---\nname [broken yaml\n---\n# Body\n" + ("ok\n" * 250)
    report = validate_skill_md(text)
    codes = [i.code for i in report.issues]
    assert any(c.startswith("frontmatter") for c in codes)


def test_banned_phrase_detected():
    text = """---
name: x
description: y
---
# Profilo
Sei un visivo, quindi preferisci immagini.
""" + ("contenuto\n" * 250) + """
```json
{"learning_profile": {}}
```"""
    report = validate_skill_md(text)
    codes = [i.code for i in report.issues]
    assert "banned_phrase" in codes


def test_too_short_detected():
    text = """---
name: x
description: y
---
# Body
poco contenuto
```json
{"learning_profile":{}}
```"""
    report = validate_skill_md(text)
    codes = [i.code for i in report.issues]
    assert "too_short" in codes


def test_fix_prompt_includes_issue_codes():
    text = "---\nname: x\ndescription: y\n---\n{{unfilled}}\n"
    report = validate_skill_md(text)
    assert not report.ok
    msg = report.fix_prompt()
    assert "placeholders_residual" in msg or "too_short" in msg
