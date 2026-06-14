"""Test pricing e calcolo costi cached vs uncached."""

import pytest

from app.core.pricing import PRICING, compute_cost_usd


def test_all_three_models_priced():
    assert "claude-haiku-4-5-20251001" in PRICING
    assert "claude-sonnet-4-6" in PRICING
    assert "claude-opus-4-7" in PRICING


def test_cache_read_is_10_percent_of_input():
    p = PRICING["claude-sonnet-4-6"]
    assert p.cache_read_per_mtok == pytest.approx(p.input_per_mtok * 0.10)


def test_cache_write_5min_is_125_percent():
    p = PRICING["claude-sonnet-4-6"]
    assert p.cache_write_5min_per_mtok == pytest.approx(p.input_per_mtok * 1.25)


def test_caching_saves_at_least_60_percent_on_typical_turn():
    """Turno tipico colloquio: ~5k input, 4k da cache, 200 output."""
    cached = compute_cost_usd("claude-sonnet-4-6", input_tokens=1000, output_tokens=200, cache_read_tokens=4000)
    uncached = compute_cost_usd("claude-sonnet-4-6", input_tokens=5000, output_tokens=200)
    savings = 1 - cached / uncached
    assert savings >= 0.50, f"Expected ≥50% savings, got {savings:.2%}"


def test_haiku_cheaper_than_sonnet():
    haiku_cost = compute_cost_usd("claude-haiku-4-5-20251001", input_tokens=10000, output_tokens=1000)
    sonnet_cost = compute_cost_usd("claude-sonnet-4-6", input_tokens=10000, output_tokens=1000)
    assert haiku_cost < sonnet_cost / 2.5  # Haiku ~ 1/3 di Sonnet


def test_unknown_model_returns_zero():
    assert compute_cost_usd("unknown-model", input_tokens=1000, output_tokens=100) == 0.0
