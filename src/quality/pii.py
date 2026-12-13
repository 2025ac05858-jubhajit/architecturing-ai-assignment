"""PII detection and masking aligned with DPDP purpose limitation."""

from __future__ import annotations

import re
from functools import lru_cache

from src.settings import CONFIG_DIR
from src.utils import load_yaml

MASKS = {
    "aadhaar": "[AADHAAR-MASKED]",
    "pan": "[PAN-MASKED]",
    "phone": "[PHONE-MASKED]",
    "email": "[EMAIL-MASKED]",
}


@lru_cache(maxsize=1)
def _patterns() -> dict[str, re.Pattern]:
    cfg = load_yaml(CONFIG_DIR / "quality_gates.yaml")
    return {name: re.compile(expr) for name, expr in cfg["pii_patterns"].items()}


def detect_pii(text: str) -> list[dict]:
    hits = []
    for name, pattern in _patterns().items():
        for match in pattern.finditer(text):
            hits.append({"type": name, "span": match.group(0)})
    return hits


def mask_text(text: str) -> tuple[str, list[dict]]:
    hits = detect_pii(text)
    masked = text
    for name, pattern in _patterns().items():
        masked = pattern.sub(MASKS[name], masked)
    return masked, hits


def mask_payload(payload: object) -> tuple[object, list[dict]]:
    """Recursively mask strings; collect hits for the audit log."""
    all_hits: list[dict] = []

    def walk(node):
        if isinstance(node, str):
            masked, hits = mask_text(node)
            all_hits.extend(hits)
            return masked
        if isinstance(node, list):
            return [walk(x) for x in node]
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()}
        return node

    return walk(payload), all_hits
