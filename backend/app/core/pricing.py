"""Pricing dei modelli Claude (USD per milione di token).

Aggiornare quando Anthropic cambia listino. Valori a maggio 2026.
Cache read = 10% input. Cache write 5min = 125% input. Cache write 1h = 200% input.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPricing:
    input_per_mtok: float
    output_per_mtok: float

    @property
    def cache_read_per_mtok(self) -> float:
        return self.input_per_mtok * 0.10

    @property
    def cache_write_5min_per_mtok(self) -> float:
        return self.input_per_mtok * 1.25

    @property
    def cache_write_1h_per_mtok(self) -> float:
        return self.input_per_mtok * 2.0


PRICING: dict[str, ModelPricing] = {
    "claude-haiku-4-5-20251001": ModelPricing(input_per_mtok=1.0, output_per_mtok=5.0),
    "claude-sonnet-4-6": ModelPricing(input_per_mtok=3.0, output_per_mtok=15.0),
    "claude-opus-4-7": ModelPricing(input_per_mtok=5.0, output_per_mtok=25.0),
}


def compute_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
    cache_ttl: str = "5min",
) -> float:
    """Calcola il costo in USD per una singola chiamata.

    input_tokens NON include cache_read/cache_write — sono contati separatamente
    secondo la semantica della response.usage di Anthropic.
    """
    if model not in PRICING:
        return 0.0
    p = PRICING[model]
    cache_write_rate = (
        p.cache_write_1h_per_mtok if cache_ttl == "1h" else p.cache_write_5min_per_mtok
    )
    cost = (
        input_tokens * p.input_per_mtok
        + output_tokens * p.output_per_mtok
        + cache_read_tokens * p.cache_read_per_mtok
        + cache_write_tokens * cache_write_rate
    ) / 1_000_000
    return round(cost, 6)
