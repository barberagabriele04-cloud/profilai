"""Builder del system prompt per il colloquio.

Ordine dei blocchi (critico per il caching, vedi prompt-backend.md sezione A):

  [CACHEABLE-1] Regole non-negoziabili + banlist + rilancio + closing instructions
                (sempre identico → cache hit dal 2° turno in poi di OGNI blocco)

  [CACHEABLE-2] Pacchetto domande del blocco corrente
                (identico per la durata del blocco, ~15-20 min)

  [NON-CACHEABLE-1] Riassunto blocchi precedenti (cambia tra blocchi/sessioni)

  [NON-CACHEABLE-2] Riassunto Haiku della conversazione (cambia ogni 10 turni)

I messages.messages contengono solo gli ultimi N turni in chiaro (sliding window).

NOTA: l'API Anthropic supporta cache_control su singoli content block del system
prompt. Mettere il cache marker sui due blocchi cacheable garantisce che la cache
sia composta dalla concatenazione cacheable-1 + cacheable-2, e il resto sia trattato
come prefisso variabile.
"""

from app.llm.client import SystemBlock
from app.protocol.blocks import BLOCK_TITLES, BLOCKS
from app.protocol.rules import (
    CLOSING_INSTRUCTIONS,
    OPENING_GREETING_FIRST_TIME,
    RESUME_GREETING,
    RULES_BLOCK,
)
from app.schemas.enums import Block
from app.schemas.registry import BlockSummary


def build_interview_system_blocks(
    *,
    current_block: Block,
    domain: str | None,
    previous_summaries: list[BlockSummary],
    conversation_summary: str | None,
    is_first_turn_ever: bool,
) -> list[SystemBlock]:
    """Costruisce la lista di SystemBlock per la chiamata Sonnet di colloquio.

    Args:
        current_block: 1-5.
        domain: dichiarato dall'utente in Sezione 0 (None solo al primissimo turno del Blocco 1).
        previous_summaries: mini-riassunti di blocchi 1..current_block-1.
        conversation_summary: riassunto Haiku dei turni più vecchi (sliding window).
            None se non ancora generato (colloquio breve).
        is_first_turn_ever: True solo al primissimo turno del Blocco 1 della prima sessione.

    Returns: 4 blocchi (2 cacheable + 2 non cacheable). Quando una porzione non-cacheable
    è vuota, viene comunque inviata come stringa vuota per mantenere l'ordine e la cache
    stabile.
    """
    # cacheable_1 = regole/closing puri, identici per tutta la vita della sessione →
    # cache permanente attraverso tutti i blocchi e tutti i turni.
    cacheable_1 = "\n\n".join([RULES_BLOCK, CLOSING_INSTRUCTIONS])

    greeting = OPENING_GREETING_FIRST_TIME if is_first_turn_ever else RESUME_GREETING

    block_title = BLOCK_TITLES[current_block]
    domain_line = (
        f"\n\nDOMINIO DICHIARATO DALL'UTENTE: «{domain}». Tienilo presente per gli esempi che chiedi e per il follow-up."
        if domain
        else ""
    )

    # cacheable_2 = greeting + dominio + pacchetto domande del blocco. Stabile per la
    # durata di un blocco (~15-20 min). Cambia al passaggio tra blocchi e al primissimo turno.
    cacheable_2 = f"{greeting}\n\nBLOCCO CORRENTE: {current_block}/5 — {block_title}{domain_line}\n\n{BLOCKS[current_block]}"

    if previous_summaries:
        sums = [f"--- Blocco {s.block} ---\n{s.summary_text}" for s in previous_summaries]
        non_cacheable_1 = "RIASSUNTI DEI BLOCCHI PRECEDENTI (per continuità, non rievocarli all'utente come 'dal tuo profilo'):\n\n" + "\n\n".join(sums)
    else:
        non_cacheable_1 = ""

    non_cacheable_2 = (
        f"SINTESI DEI TURNI PIÙ VECCHI DI QUESTO BLOCCO (per contesto, non sono nella history):\n\n{conversation_summary}"
        if conversation_summary
        else ""
    )

    blocks = [SystemBlock(text=cacheable_1, cache=True), SystemBlock(text=cacheable_2, cache=True)]
    if non_cacheable_1:
        blocks.append(SystemBlock(text=non_cacheable_1, cache=False))
    if non_cacheable_2:
        blocks.append(SystemBlock(text=non_cacheable_2, cache=False))
    return blocks
