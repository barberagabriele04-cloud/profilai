"""Test del merge incrementale del ProfileRegistry."""

from datetime import UTC, datetime

from app.schemas.registry import (
    EvidenceItem,
    ExtractionResult,
    OpenObservations,
    ProfileRegistry,
)
from app.services.registry_merge import (
    advance_block_if_completed,
    apply_extraction,
    should_run_extraction,
)


def test_extraction_trigger_every_3_turns():
    assert should_run_extraction(0) is False
    assert should_run_extraction(1) is False
    assert should_run_extraction(2) is False
    assert should_run_extraction(3) is True
    assert should_run_extraction(6) is True
    assert should_run_extraction(9) is True
    assert should_run_extraction(10) is False


def test_extraction_force_overrides_modulo():
    assert should_run_extraction(1, force=True) is True
    assert should_run_extraction(4, force=True) is True


def test_higher_confidence_overwrites_existing_data():
    reg = ProfileRegistry(user_id="u1")
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0", data={"hours_per_week": 5}, confidence="bassa", section_completed=False
        ),
    )
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0", data={"hours_per_week": 18}, confidence="alta", section_completed=False
        ),
    )
    assert reg.sections["0"].data["hours_per_week"] == 18


def test_lower_confidence_does_not_overwrite():
    reg = ProfileRegistry(user_id="u1")
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0", data={"hours_per_week": 18}, confidence="alta", section_completed=False
        ),
    )
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0", data={"hours_per_week": 5}, confidence="bassa", section_completed=False
        ),
    )
    assert reg.sections["0"].data["hours_per_week"] == 18


def test_completed_is_irreversible():
    reg = ProfileRegistry(user_id="u1")
    apply_extraction(
        reg,
        ExtractionResult(section_id="0", data={}, confidence="alta", section_completed=True),
    )
    apply_extraction(
        reg,
        ExtractionResult(section_id="0", data={}, confidence="alta", section_completed=False),
    )
    assert reg.sections["0"].completed is True


def test_misconceptions_dedup_case_insensitive():
    reg = ProfileRegistry(user_id="u1")
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="1",
            data={},
            confidence="alta",
            detected_misconceptions=[
                {"topic": "Contratto vs negozio", "what_user_believes": "x", "likely_reality": "y", "confidence": "alta"},
            ],
            section_completed=False,
        ),
    )
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="1",
            data={},
            confidence="alta",
            detected_misconceptions=[
                {"topic": "contratto VS negozio", "what_user_believes": "diversa", "likely_reality": "y", "confidence": "alta"},
            ],
            section_completed=False,
        ),
    )
    assert len(reg.sections["1"].data["misconceptions"]) == 1


def test_evidence_log_is_append_only():
    reg = ProfileRegistry(user_id="u1")
    now = datetime.now(UTC)
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0",
            data={},
            confidence="alta",
            new_evidence=[
                EvidenceItem(section="0", quote="Studio diritto", timestamp=now, extracted_at_turn=1)
            ],
            section_completed=False,
        ),
    )
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0",
            data={},
            confidence="alta",
            new_evidence=[
                EvidenceItem(section="0", quote="Da 8 mesi", timestamp=now, extracted_at_turn=2)
            ],
            section_completed=False,
        ),
    )
    assert len(reg.evidence_log) == 2


def test_advance_block_requires_all_sections_complete():
    reg = ProfileRegistry(user_id="u1", current_block=1)
    # Solo sezione 0 completata
    apply_extraction(
        reg,
        ExtractionResult(section_id="0", data={}, confidence="alta", section_completed=True),
    )
    assert advance_block_if_completed(reg, 1) is False
    # Anche sezione 1
    apply_extraction(
        reg,
        ExtractionResult(section_id="1", data={}, confidence="alta", section_completed=True),
    )
    assert advance_block_if_completed(reg, 1) is True
    assert reg.current_block == 2
    assert reg.blocks_completed == 1


def test_observations_union_dedup():
    reg = ProfileRegistry(user_id="u1")
    obs1 = OpenObservations(to_deepen=["mindset", "vincoli"])
    obs2 = OpenObservations(to_deepen=["MINDSET", "rituali"])
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0",
            data={},
            confidence="alta",
            new_observations=obs1,
            section_completed=False,
        ),
    )
    apply_extraction(
        reg,
        ExtractionResult(
            section_id="0",
            data={},
            confidence="alta",
            new_observations=obs2,
            section_completed=False,
        ),
    )
    deepens = [d.lower() for d in reg.open_observations.to_deepen]
    assert deepens.count("mindset") == 1
    assert "vincoli" in deepens
    assert "rituali" in deepens
