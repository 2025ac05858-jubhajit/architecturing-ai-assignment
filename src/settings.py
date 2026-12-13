"""Paths, versions, and runtime constants for the L&D pipeline."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

CONFIG_DIR = ROOT / "configs"
SAMPLE_DIR = ROOT / "data" / "sample"
OUTPUTS_DIR = ROOT / "outputs"
BRONZE_DIR = OUTPUTS_DIR / "bronze"
SILVER_DIR = OUTPUTS_DIR / "silver"
LOGS_DIR = OUTPUTS_DIR / "logs"
VERSIONS_DIR = OUTPUTS_DIR / "versions"
PLANS_DIR = OUTPUTS_DIR / "plans"

SQLITE_PATH = OUTPUTS_DIR / "ld_platform.sqlite"
DUCKDB_PATH = OUTPUTS_DIR / "ld_warehouse.duckdb"
VECTOR_DIR = OUTPUTS_DIR / "vector"

FEATURE_DEF_VERSION = "feat-v1.2.0"
RULE_PROMPT_VERSION = "rules-v1.1.0"
PIPELINE_VERSION = "pipeline-v1.0.0"
CATALOGUE_VERSION = "catalogue-2025.4"
CURRENT_JD_MAX_AGE_DAYS = 365
CURRENT_RUBRIC_VERSION = "2025.4"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "").strip().lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")

LEAKAGE_EXCLUDED_FIELDS = frozenset(
    {
        "post_training_score",
        "promotion_outcome",
        "poc_success",
        "probation_result",
        "final_rating_after_cycle",
        "committee_decision",
    }
)

ROLES = ("employee", "manager", "ld_partner", "sme_assessor")


def ensure_output_dirs() -> None:
    for path in (
        OUTPUTS_DIR,
        BRONZE_DIR,
        SILVER_DIR,
        LOGS_DIR,
        VERSIONS_DIR,
        PLANS_DIR,
        VECTOR_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)
