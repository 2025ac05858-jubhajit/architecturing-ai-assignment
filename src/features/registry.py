"""Feature metadata registry loader."""

from __future__ import annotations

from functools import lru_cache

from src.settings import CONFIG_DIR
from src.utils import load_yaml


@lru_cache(maxsize=1)
def feature_registry() -> dict:
    return load_yaml(CONFIG_DIR / "feature_registry.yaml")


def feature_docs() -> list[dict]:
    return feature_registry()["features"]
