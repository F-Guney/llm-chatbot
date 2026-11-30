from typing import NamedTuple


class Price(NamedTuple):
    input: float
    output: float
    cache_read: float
    cache_write: float


PRICES = {
    "gpt-4o-mini": Price(0.15, 0.60, 0.075, 0.15),
    "claude-haiku-5-5": Price(0.10, 0.50, 0.01, 0.125),
    "gemini-3.5-flash-lite": Price(0.30, 2.50, 0.03, 0.083),
}


def cost(model: str, a) -> tuple[float, float]:
    """
    Return (actual_cost, cost_without_cache) in USD
    """
    # "openai/gpt-4o-mini" -> "gpt-4o-mini"
    p = PRICES.get(model.split("/")[-1])

    if p is None:
        c = a.cost or 0.0
        return c, c

    uncached = a.prompt_tokens - a.cached_tokens - a.cache_write_tokens
    output = a.completion_tokens * p.output

    actual = (
        uncached * p.input
        + a.cached_tokens * p.cache_read
        + a.cache_write_tokens * p.cache_write
        + output
    ) / 1_000_000

    without_cache = (a.prompt_tokens * p.input + output) / 1_000_000

    return actual, without_cache
