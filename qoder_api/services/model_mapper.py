"""Map Anthropic model names to qodercli tier identifiers."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# qodercli native tier names — passed through unchanged
_NATIVE_TIERS = frozenset({
    "auto", "ultimate", "performance", "efficient", "lite",
    "qmodel", "q35model", "gmodel", "kmodel", "mmodel",
})

# Explicit alias map (Anthropic model name → qoder tier)
_ALIAS: dict[str, str] = {
    # Opus → ultimate
    "claude-opus-4-5": "ultimate",
    "claude-opus-4-20250514": "ultimate",
    "claude-3-opus-20240229": "ultimate",
    # Sonnet 4.x → performance
    "claude-sonnet-4-5": "performance",
    "claude-sonnet-4-20250514": "performance",
    "claude-3-7-sonnet-20250219": "performance",
    # Sonnet 3.x → auto
    "claude-3-5-sonnet-20241022": "auto",
    "claude-3-5-sonnet-20240620": "auto",
    "claude-3-sonnet-20240229": "auto",
    # Haiku → efficient
    "claude-3-5-haiku-20241022": "efficient",
    "claude-3-haiku-20240307": "efficient",
}


def map_model(model: str) -> str:
    """Return the qodercli tier for a given Anthropic model name."""
    if not model:
        from qoder_api.config import settings
        return settings.default_model_tier

    # 1. Native tier — pass through
    if model in _NATIVE_TIERS:
        return model

    # 2. Exact alias
    if model in _ALIAS:
        return _ALIAS[model]

    # 3. Heuristic prefix matching
    low = model.lower()
    if "opus" in low:
        return "ultimate"
    if "sonnet" in low:
        # sonnet-4.x → performance, older → auto
        if any(x in low for x in ("sonnet-4", "claude-4")):
            return "performance"
        return "auto"
    if "haiku" in low:
        return "efficient"

    # 4. Fallback
    from qoder_api.config import settings
    logger.warning("Unknown model '%s', falling back to '%s'", model, settings.default_model_tier)
    return settings.default_model_tier
