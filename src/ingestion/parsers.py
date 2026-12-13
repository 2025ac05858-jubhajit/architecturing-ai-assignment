"""Parse unstructured Week-1 notes, PoC briefs, KT docs, and transcripts."""

from __future__ import annotations

import re
from pathlib import Path

from src.features.skills import extract_skills, normalise_skill

FRONT_KEYS = re.compile(r"^(employee_id|event_ts|author|source|poc_id|deadline|demo_date|target_stack|window_weeks|urgency|title):\s*(.+)$", re.I)


def parse_markdown_doc(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    for line in text.splitlines()[:25]:
        match = FRONT_KEYS.match(line.strip())
        if match:
            meta[match.group(1).lower()] = match.group(2).strip()
    skills = extract_skills(text)
    if "target_stack" in meta:
        skills |= {normalise_skill(s) for s in re.split(r"[,\s]+", meta["target_stack"]) if s}
    return {
        "source_uri": str(path).replace("\\", "/"),
        "title": path.stem,
        "text": text,
        "metadata": meta,
        "skills": sorted(s for s in skills if s),
        "event_ts": meta.get("event_ts"),
        "employee_id": meta.get("employee_id"),
    }


def reconcile_unsaid_vs_jd(unsaid_skills: list[str], jd_skills: list[str]) -> dict:
    unsaid = {normalise_skill(s) for s in unsaid_skills}
    formal = {normalise_skill(s) for s in jd_skills}
    extra = sorted(unsaid - formal)
    covered = sorted(unsaid & formal)
    missing_formal = sorted(formal - unsaid)
    denom = max(1, len(unsaid | formal))
    return {
        "unsaid_only": extra,
        "overlap": covered,
        "formal_only": missing_formal,
        "delta_ratio": round(len(extra) / denom, 4),
        "provenance": "week1_or_poc_unstructured vs formal JD",
    }
