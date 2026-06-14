"""Merge incrementale dei risultati di F3 nel ProfileRegistry.

Politica di merge:
- `sections[section_id].data` viene **fuso** (shallow merge): le chiavi nuove vengono
  aggiunte, quelle esistenti vengono sovrascritte SOLO se la nuova confidence è >=
  della esistente. Questo evita che un'estrazione successiva con confidence bassa
  cancelli dati raccolti con confidence alta.
- evidence_log: append-only.
- detected_misconceptions: append, con deduplica su `topic` (case-insensitive).
- observations: merge per liste (union ordinato, no duplicati).
- section_completed: una volta True, resta True (irreversibile).
"""

from datetime import UTC, datetime

from app.schemas.enums import Block
from app.schemas.registry import (
    EvidenceItem,
    ExtractionResult,
    OpenObservations,
    ProfileRegistry,
    SectionSnapshot,
)

_CONFIDENCE_RANK = {"bassa": 1, "media": 2, "alta": 3}


def _conf_geq(new: str | None, existing: str | None) -> bool:
    return _CONFIDENCE_RANK.get(new or "", 0) >= _CONFIDENCE_RANK.get(existing or "", 0)


def _merge_lists_dedup(*lists: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for lst in lists:
        for item in lst or []:
            key = item.strip().lower()
            if key and key not in seen:
                seen.add(key)
                out.append(item)
    return out


def apply_extraction(registry: ProfileRegistry, result: ExtractionResult) -> ProfileRegistry:
    """Applica un ExtractionResult al registry. Restituisce il registry modificato in place."""

    section = registry.sections.get(result.section_id) or SectionSnapshot(
        section_id=result.section_id,
        data={},
        confidence=None,
        completed=False,
    )

    if _conf_geq(result.confidence, section.confidence):
        section.data = {**section.data, **result.data}
        section.confidence = result.confidence
    else:
        # Aggiungi solo chiavi mancanti
        for k, v in result.data.items():
            section.data.setdefault(k, v)

    section.completed = section.completed or result.section_completed
    section.last_updated_at = datetime.now(UTC)
    registry.sections[result.section_id] = section

    registry.evidence_log.extend(result.new_evidence)

    if result.detected_misconceptions:
        existing_topics = {
            m.get("topic", "").strip().lower()
            for m in registry.sections.get("1", SectionSnapshot(section_id="1")).data.get(
                "misconceptions", []
            )
        }
        s1 = registry.sections.get("1") or SectionSnapshot(section_id="1", data={})
        merged = list(s1.data.get("misconceptions", []))
        for m in result.detected_misconceptions:
            topic = m.get("topic", "").strip().lower()
            if topic and topic not in existing_topics:
                merged.append(m)
                existing_topics.add(topic)
        s1.data["misconceptions"] = merged
        s1.last_updated_at = datetime.now(UTC)
        registry.sections["1"] = s1

    if result.new_observations:
        existing = registry.open_observations
        registry.open_observations = OpenObservations(
            to_deepen=_merge_lists_dedup(existing.to_deepen, result.new_observations.to_deepen),
            contradictions=_merge_lists_dedup(
                existing.contradictions, result.new_observations.contradictions
            ),
            unverified_data_markers=_merge_lists_dedup(
                existing.unverified_data_markers,
                result.new_observations.unverified_data_markers,
            ),
        )

    # Promozione del dominio: se la Sezione 0 ha estratto un 'domain' e il registry
    # non lo ha ancora, lo promuoviamo a campo top-level (fonte autorevole per F5
    # e per il system prompt dei blocchi successivi).
    if result.section_id == "0" and not registry.domain:
        domain_value = result.data.get("domain")
        if domain_value:
            registry.domain = str(domain_value)
            registry.declared_at = datetime.now(UTC)

    registry.last_active_at = datetime.now(UTC)
    return registry


def should_run_extraction(turn_number: int, force: bool = False) -> bool:
    """Trigger F3: ogni 3 turni utente, oppure forzato (fine sezione/blocco)."""
    if force:
        return True
    return turn_number > 0 and turn_number % 3 == 0


def advance_block_if_completed(
    registry: ProfileRegistry, current_block: Block
) -> bool:
    """Se tutte le sezioni del blocco corrente hanno completed=True, avanza il registry.

    Returns: True se il blocco è stato chiuso (e di conseguenza blocks_completed/
    current_block sono stati aggiornati). False altrimenti.
    """
    from app.protocol.blocks import BLOCK_SECTIONS

    section_ids = BLOCK_SECTIONS[current_block]
    all_done = all(
        registry.sections.get(sid) is not None and registry.sections[sid].completed
        for sid in section_ids
    )
    if not all_done:
        return False

    registry.blocks_completed = max(registry.blocks_completed, current_block)
    if current_block < 5:
        registry.current_block = current_block + 1  # type: ignore[assignment]
        registry.current_section = None
    else:
        registry.completed_at = datetime.now(UTC)
    return True
