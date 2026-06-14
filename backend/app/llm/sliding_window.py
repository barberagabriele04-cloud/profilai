"""Gestione della finestra scorrevole della conversazione.

Politica:
- Buffer in chiaro degli ultimi BUFFER_KEEP turni utente+assistant (alternati).
- Quando il buffer raggiunge BUFFER_TRIGGER turni, fa una chiamata Haiku che
  comprime i primi COMPRESS_COUNT turni in 200-300 token di riassunto.
- I COMPRESS_COUNT turni vengono rimossi dal buffer; il riassunto viene
  appeso/sostituito in conversation_summary.

Scelta dei numeri: BUFFER_KEEP=8, BUFFER_TRIGGER=15, COMPRESS_COUNT=10. Significa
che dopo 15 turni si comprimono i 10 più vecchi, restano gli ultimi 5 (≈ 2 scambi
completi). Quando il buffer torna a 5+nuovi → si arriva a 15 → si comprime di
nuovo: il summary si accumula ma resta dominato dagli ultimi turni.
"""

from typing import Any

from app.llm.client import LLMClient, SystemBlock
from app.core.settings import settings

BUFFER_KEEP = 8
"""Numero di turni che vogliamo SEMPRE mantenere in chiaro come finestra recente."""

BUFFER_TRIGGER = 15
"""Quando il buffer arriva a questo numero di turni, scatta la compressione."""

COMPRESS_COUNT = 10
"""Quanti turni vecchi vengono compressi in una singola sintesi."""


def should_compress(conversation_log: list[dict[str, Any]]) -> bool:
    return len(conversation_log) >= BUFFER_TRIGGER


async def compress_oldest_turns(
    *,
    client: LLMClient,
    conversation_log: list[dict[str, Any]],
    existing_summary: str | None,
    domain: str | None,
    block_number: int,
    db_session: Any = None,
    user_id: str | None = None,
    session_id: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Comprime i primi COMPRESS_COUNT turni del log.

    Returns: (nuovo_log, nuovo_summary).
    """
    if len(conversation_log) < BUFFER_TRIGGER:
        return conversation_log, existing_summary or ""

    to_compress = conversation_log[:COMPRESS_COUNT]
    remaining = conversation_log[COMPRESS_COUNT:]

    transcript = "\n".join(
        f"[{t.get('role', 'user').upper()}] {t.get('content', '')}" for t in to_compress
    )

    system_text = (
        "Sintetizza il seguente estratto di colloquio in 200-300 token, in italiano, "
        "stile telegrafico. Includi: cosa l'utente ha dichiarato, esempi concreti citati, "
        "punti di vaghezza, contraddizioni. NON usare terminologia tecnica. Punto di vista "
        "dell'intervistatore. Nessuna introduzione o conclusione, solo i fatti."
    )
    if domain:
        system_text += f"\nDominio del colloquio: «{domain}»."
    if existing_summary:
        system_text += (
            "\n\nC'è già una sintesi precedente. Integra senza ripetere: aggiungi solo gli elementi nuovi."
        )

    user_content = (
        (f"SINTESI PRECEDENTE:\n{existing_summary}\n\n" if existing_summary else "")
        + f"NUOVI TURNI DA COMPRIMERE (blocco {block_number}):\n{transcript}\n\n"
        "Produci la sintesi aggiornata."
    )

    response = await client.complete(
        messages=[{"role": "user", "content": user_content}],
        system_blocks=[SystemBlock(text=system_text, cache=False)],
        model=settings.model_extraction,
        purpose="conversation_summary",
        max_tokens=400,
        temperature=0.2,
        db_session=db_session,
        user_id=user_id,
        session_id=session_id,
    )

    return remaining, response.text.strip()
