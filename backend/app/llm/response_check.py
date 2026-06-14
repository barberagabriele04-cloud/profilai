"""Post-processing delle risposte conversazionali del modello di colloquio.

Controlli hard-coded sulle risposte dell'LLM PRIMA di inoltrarle all'utente:

1. **Una sola domanda per turno**: conta i `?`. Se >1, fallisce (eccezione: domanda di
   check a fine blocco, identificata dal pattern 'a) ... b) ... c) ...').
2. **Banlist tecnica**: nessuno dei termini protocollati può apparire (case-insensitive
   con confini di parola).
3. **Banlist identitaria VARK**: niente "sei un visivo/uditivo/cinestetico/tipo X".
4. **Lunghezza**: i turni conversazionali devono stare entro ~150 parole (i mini-riassunti
   di fine blocco sono esenti, identificati dalla presenza di '📋 RIASSUNTO BLOCCO').

Se un controllo fallisce, il caller deve fare una chiamata di rigenerazione passando
il feedback specifico al modello.
"""

import re
from dataclasses import dataclass


BANLIST_TECHNICAL = [
    "metacognizione",
    "metacognitivo",
    "metacognitiva",
    "autoregolazione",
    "autoregolato",
    "retrieval practice",
    "carico cognitivo",
    "motivazione intrinseca",
    "motivazione estrinseca",
    "mindset",
    "coscienziosità",
    "padronanza-evitamento",
    "padronanza-approccio",
    "performance-approccio",
    "performance-evitamento",
    "Big Five",
    "SDT",
    "evidence-based",
    "Dunlosky",
    "Sweller",
    "Zimmerman",
    "Ryan & Deci",
    "Hattie",
    "Mammadov",
    "Simonsmeier",
]

BANLIST_VARK = [
    "stile di apprendimento",
    "stili di apprendimento",
    "stile visivo",
    "stile uditivo",
    "stile cinestetico",
    "sei un visivo",
    "sei un uditivo",
    "sei un cinestetico",
    "sei una visiva",
    "sei una uditiva",
    "sei una cinestetica",
    "tipo visivo",
    "tipo uditivo",
    "tipo cinestetico",
    "intelligenze multiple",
    "Gardner",
]

# Pattern usato per identificare la domanda di check di fine blocco
END_OF_BLOCK_CHECK_PATTERN = re.compile(
    r"\ba\).*\bb\).*\bc\)", re.IGNORECASE | re.DOTALL
)

# Marker dei mini-riassunti
MINI_SUMMARY_MARKER = re.compile(r"📋\s*riassunto blocco", re.IGNORECASE)


@dataclass
class CheckResult:
    ok: bool
    violations: list[str]
    """Lista descrittiva delle violazioni, da usare come feedback per regenerate."""

    def feedback_message(self) -> str:
        return (
            "La risposta precedente violava il protocollo. Correggi rispettando:\n- "
            + "\n- ".join(self.violations)
            + "\nRiscrivi rispettando le regole, senza ripetere la spiegazione."
        )


def _count_questions(text: str) -> int:
    """Conta le frasi che terminano con '?'.

    Considera punti interrogativi solo se preceduti da almeno 3 caratteri non-spazio
    (evita falsi positivi su 'a)?' o frammenti). Strip degli enumeratori 'a) b) c)'
    della domanda di check di fine blocco è gestito a monte (skip per quel caso).
    """
    return len(re.findall(r"[^\s][^?\n]{2,}\?", text))


def check_response(text: str) -> CheckResult:
    violations: list[str] = []
    lowered = text.lower()

    is_end_of_block_check = bool(END_OF_BLOCK_CHECK_PATTERN.search(text))
    is_mini_summary = bool(MINI_SUMMARY_MARKER.search(text))

    if not is_end_of_block_check:
        q_count = _count_questions(text)
        if q_count > 1:
            violations.append(
                f"Più di una domanda nello stesso turno ({q_count} '?' rilevati). Poni UNA sola domanda."
            )

    for term in BANLIST_TECHNICAL:
        pattern = r"\b" + re.escape(term.lower()) + r"\b"
        if re.search(pattern, lowered):
            violations.append(
                f"Termine tecnico vietato all'utente: «{term}». Riformula in linguaggio piano."
            )

    for term in BANLIST_VARK:
        pattern = r"\b" + re.escape(term.lower()) + r"\b"
        if re.search(pattern, lowered):
            violations.append(
                f"Etichetta identitaria vietata: «{term}». Le preferenze sono contestuali, non identità."
            )

    if not is_mini_summary and not is_end_of_block_check:
        word_count = len(text.split())
        if word_count > 180:
            violations.append(
                f"Turno troppo lungo ({word_count} parole). Tieniti a 1-3 frasi: riconoscimento + domanda."
            )

    return CheckResult(ok=not violations, violations=violations)
