"""Test della stabilità del system prompt builder per garantire cache hit."""

from app.llm.prompt_builder import build_interview_system_blocks


def test_cacheable_1_stable_across_first_and_resume():
    """cacheable_1 (rules + closing) deve essere identico in tutti i casi."""
    b_first = build_interview_system_blocks(
        current_block=1, domain=None, previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=True,
    )
    b_resume = build_interview_system_blocks(
        current_block=1, domain="x", previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=False,
    )
    b_block5 = build_interview_system_blocks(
        current_block=5, domain="y", previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=False,
    )
    assert b_first[0].text == b_resume[0].text
    assert b_resume[0].text == b_block5[0].text
    assert b_first[0].cache is True


def test_cacheable_2_changes_per_block():
    b1 = build_interview_system_blocks(
        current_block=1, domain="x", previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=False,
    )
    b2 = build_interview_system_blocks(
        current_block=2, domain="x", previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=False,
    )
    assert b1[1].text != b2[1].text
    assert b1[1].cache is True


def test_non_cacheable_blocks_added_only_when_needed():
    b_clean = build_interview_system_blocks(
        current_block=1, domain=None, previous_summaries=[],
        conversation_summary=None, is_first_turn_ever=True,
    )
    assert len(b_clean) == 2  # only the 2 cacheable

    from app.schemas.registry import BlockSummary
    from datetime import UTC, datetime

    b_with_summary = build_interview_system_blocks(
        current_block=2, domain="x",
        previous_summaries=[BlockSummary(block=1, summary_text="bla", completed_at=datetime.now(UTC))],
        conversation_summary="riassunto turni vecchi",
        is_first_turn_ever=False,
    )
    assert len(b_with_summary) == 4
    assert b_with_summary[2].cache is False
    assert b_with_summary[3].cache is False


def test_system_prompt_size_under_target():
    """Target da prompt-backend.md: system prompt ≤ 2500 token (≈ 7500 chars italiano)."""
    for block in (1, 2, 3, 4, 5):
        blocks = build_interview_system_blocks(
            current_block=block, domain="diritto privato (esame universitario)",
            previous_summaries=[], conversation_summary=None, is_first_turn_ever=False,
        )
        total_chars = sum(len(b.text) for b in blocks)
        # Stima conservativa: 3 chars/token italiano
        estimated_tokens = total_chars // 3
        assert estimated_tokens <= 2500, (
            f"Block {block} system prompt is {estimated_tokens} tokens (target ≤ 2500)"
        )
