"""Validatore del file SKILL.md generato.

Checklist da README.md root:
  [x] Frontmatter YAML parsabile
  [x] Tutti i placeholder {{...}} sostituiti
  [x] Blocco JSON learning_profile parsabile e Pydantic-valido
  [x] Nessuna delle frasi vietate (banlist contenuto)
  [x] Lunghezza 200-500 righe
  [x] UTF-8 (validato implicitamente da read_text)

Se una validazione fallisce, il caller può fare una chiamata di "correzione mirata"
passando l'elenco delle violazioni al modello e chiedendo un fix.
"""

import json
import re
from dataclasses import dataclass

import yaml

from app.schemas.profile import LearningProfileEnvelope

PLACEHOLDER_PATTERN = re.compile(r"\{\{[^}]+\}\}")
FRONTMATTER_PATTERN = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
JSON_BLOCK_PATTERN = re.compile(r"```json\s*\n(.+?)\n```", re.DOTALL)

# Frasi vietate (etichette/diagnosi/giudizi). Case-insensitive con confini di parola.
CONTENT_BANLIST = [
    r"\bsei un visivo\b",
    r"\bsei un uditivo\b",
    r"\bsei un cinestetico\b",
    r"\bsei una visiva\b",
    r"\bsei una uditiva\b",
    r"\bsei una cinestetica\b",
    r"\bè un visivo\b",
    r"\bè un uditivo\b",
    r"\bè un cinestetico\b",
    r"\bstile di apprendimento\b",
    r"\bstili di apprendimento\b",
    r"\bintelligenze multiple\b",
    r"\bGardner\b",
    r"\bè pigro\b",
    r"\bnon si applica\b",
    r"\bmanca di disciplina\b",
    r"\bdovrebbe imparare\b",
]

MIN_LINES = 200
MAX_LINES = 500


@dataclass
class ValidationIssue:
    code: str
    message: str
    hint: str | None = None
    """Suggerimento al modello su come correggere (usato in chiamata di fix)."""


@dataclass
class ValidationReport:
    ok: bool
    issues: list[ValidationIssue]
    line_count: int

    def fix_prompt(self) -> str:
        if not self.issues:
            return ""
        lines = [
            "Il SKILL.md generato non passa la validazione. Correggi SOLO i problemi elencati, mantenendo intatto il resto:"
        ]
        for i in self.issues:
            lines.append(f"- [{i.code}] {i.message}" + (f"  Suggerimento: {i.hint}" if i.hint else ""))
        lines.append("\nRestituisci il file SKILL.md corretto, completo, senza preamboli.")
        return "\n".join(lines)


def validate_skill_md(text: str) -> ValidationReport:
    issues: list[ValidationIssue] = []
    line_count = len(text.splitlines())

    # 1. Frontmatter YAML
    m = FRONTMATTER_PATTERN.match(text)
    if not m:
        issues.append(
            ValidationIssue(
                code="frontmatter_missing",
                message="Il file non inizia con un frontmatter YAML delimitato da '---'.",
                hint="Inizia il file con '---\\nname: ...\\ndescription: ...\\n---' su righe separate.",
            )
        )
    else:
        try:
            fm = yaml.safe_load(m.group(1))
            if not isinstance(fm, dict):
                issues.append(
                    ValidationIssue(
                        code="frontmatter_not_dict",
                        message="Il frontmatter YAML non è un mapping (dict).",
                    )
                )
            else:
                for key in ("name", "description"):
                    if key not in fm or not str(fm[key]).strip():
                        issues.append(
                            ValidationIssue(
                                code=f"frontmatter_missing_{key}",
                                message=f"Frontmatter manca la chiave obbligatoria '{key}'.",
                            )
                        )
        except yaml.YAMLError as e:
            issues.append(
                ValidationIssue(
                    code="frontmatter_yaml_invalid",
                    message=f"Frontmatter YAML non parsabile: {e}",
                )
            )

    # 2. Placeholder residui
    placeholders = PLACEHOLDER_PATTERN.findall(text)
    if placeholders:
        unique = sorted(set(placeholders))
        issues.append(
            ValidationIssue(
                code="placeholders_residual",
                message=f"Placeholder non sostituiti ({len(unique)} unici): {', '.join(unique[:10])}{'...' if len(unique) > 10 else ''}",
                hint="Sostituisci ciascun {{...}} con il contenuto sostanziale appropriato.",
            )
        )

    # 3. Blocco JSON parsabile + Pydantic valido
    json_matches = JSON_BLOCK_PATTERN.findall(text)
    if not json_matches:
        issues.append(
            ValidationIssue(
                code="json_block_missing",
                message="Manca il blocco ```json ... ``` con il learning_profile.",
            )
        )
    else:
        json_text = json_matches[-1]  # ultimo blocco json del file
        try:
            data = json.loads(json_text)
            try:
                LearningProfileEnvelope.model_validate(data)
            except Exception as e:
                issues.append(
                    ValidationIssue(
                        code="profile_schema_invalid",
                        message=f"JSON learning_profile non conforme allo schema: {str(e)[:300]}",
                        hint="Verifica che tutti i campi obbligatori siano presenti con i tipi corretti.",
                    )
                )
        except json.JSONDecodeError as e:
            issues.append(
                ValidationIssue(
                    code="json_block_invalid",
                    message=f"Blocco JSON non parsabile: {e}",
                )
            )

    # 4. Banlist di contenuto
    for pattern in CONTENT_BANLIST:
        if re.search(pattern, text, re.IGNORECASE):
            issues.append(
                ValidationIssue(
                    code="banned_phrase",
                    message=f"Frase vietata rilevata: pattern «{pattern}».",
                    hint="Riformula come osservazione contestuale o comportamentale, mai come identità o giudizio.",
                )
            )

    # 5. Lunghezza
    if line_count < MIN_LINES:
        issues.append(
            ValidationIssue(
                code="too_short",
                message=f"File troppo corto ({line_count} righe, minimo {MIN_LINES}).",
                hint="Arricchisci le sezioni narrative con esempi concreti tratti dal profilo.",
            )
        )
    elif line_count > MAX_LINES:
        issues.append(
            ValidationIssue(
                code="too_long",
                message=f"File troppo lungo ({line_count} righe, massimo {MAX_LINES}).",
                hint="Comprimi le sezioni più verbose, mantenendo i fatti essenziali.",
            )
        )

    return ValidationReport(ok=not issues, issues=issues, line_count=line_count)
