"""ProfileRegistry: la knowledge base incrementale costruita durante il colloquio.

Differisce da LearningProfile (output finale) per:
- tutti i campi sono opzionali (i dati si accumulano nei 5 blocchi)
- include un'evidence_log con citazioni concrete dell'utente per ogni claim
- tracking dello stato del colloquio (sezione/blocco completati)
- nessun vincolo sui valori controllati a livello di registry — la normalizzazione
  agli enum avviene nel passo 1 di F5

Il registry è l'oggetto JSON salvato in interview_sessions.profile_registry e
letto da F5 per produrre il LearningProfile normalizzato.
"""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.enums import Block


class RegistryModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EvidenceItem(RegistryModel):
    """Esempio concreto citato dall'utente, ancorato a una domanda del protocollo."""

    section: str
    """Sezione del questionario, es. '3' (strategie di studio) o '7' (approccio)."""

    question_id: str | None = None
    """ID della domanda principale, es. '3.2'. None se l'esempio è emerso da follow-up."""

    quote: str
    """Citazione testuale o parafrasi stretta della risposta utente."""

    timestamp: datetime
    """Quando l'utente ha detto questa cosa nel colloquio."""

    extracted_at_turn: int
    """Numero del turno conversazionale a cui questa evidenza è stata estratta."""


class SectionSnapshot(RegistryModel):
    """Stato corrente dei dati estratti per una sezione del questionario.

    I campi sono volutamente flessibili: l'estrattore Haiku scrive qui dati strutturati
    pertinenti alla sezione, e F5-step1 li normalizza nello schema rigido di LearningProfile.
    """

    section_id: str
    """'0', '1', ..., '12'."""

    data: dict[str, Any] = Field(default_factory=dict)
    """Dati strutturati estratti. Schema varia per sezione."""

    confidence: str | None = None
    """'alta' | 'media' | 'bassa' — quanto Haiku è confidente nei dati estratti."""

    completed: bool = False
    """True quando l'LLM conduttore ha esaurito le domande della sezione."""

    last_updated_at: datetime | None = None


class OpenObservations(RegistryModel):
    """Tracciamento meta del colloquio per il riassunto di stato cross-sessione."""

    to_deepen: list[str] = Field(default_factory=list)
    """Punti che l'LLM vuole approfondire nei blocchi successivi."""

    contradictions: list[str] = Field(default_factory=list)
    """Possibili contraddizioni emerse — da rilevare in F5."""

    unverified_data_markers: list[str] = Field(default_factory=list)
    """Punti dove il rilancio ha fallito 2 volte (max 2 rilanci consecutivi
    sulla stessa domanda → si prosegue, marcando 'dato non verificato')."""


class BlockSummary(RegistryModel):
    """Mini-riassunto di fine blocco (visibile all'utente)."""

    block: Block
    summary_text: str
    """6-8 righe in linguaggio piano."""

    emerged_clearly: list[str] = Field(default_factory=list)
    to_deepen: list[str] = Field(default_factory=list)
    completed_at: datetime


class ProfileRegistry(RegistryModel):
    """Knowledge base utente in costruzione."""

    user_id: str
    domain: str | None = None
    declared_at: datetime | None = None
    """Quando l'utente ha dichiarato il dominio (Sezione 0)."""

    current_block: Block = 1
    current_section: str | None = None
    blocks_completed: int = 0

    sections: dict[str, SectionSnapshot] = Field(default_factory=dict)
    """Chiave = section_id ('0', '1', ..., '12')."""

    block_summaries: list[BlockSummary] = Field(default_factory=list)
    """Riassunti prodotti a fine di ogni blocco 1-4 (non si fa al 5: vedi protocollo)."""

    evidence_log: list[EvidenceItem] = Field(default_factory=list)
    """Tutti gli esempi concreti citati dall'utente, in ordine cronologico."""

    open_observations: OpenObservations = Field(default_factory=OpenObservations)

    spread_across_sessions: bool = False
    """True se il colloquio si è esteso su più sessioni."""

    started_at: datetime | None = None
    last_active_at: datetime | None = None
    completed_at: datetime | None = None
    """Compilato quando il blocco 5 termina."""


class ExtractionResult(RegistryModel):
    """Output di una singola chiamata F3 (Haiku).

    L'estrattore riceve gli ultimi N turni di conversazione + la sezione corrente,
    e restituisce un patch da applicare al registry.
    """

    section_id: str
    data: dict[str, Any]
    confidence: str
    new_evidence: list[EvidenceItem] = Field(default_factory=list)
    detected_misconceptions: list[dict[str, Any]] = Field(default_factory=list)
    new_observations: OpenObservations | None = None
    section_completed: bool = False
