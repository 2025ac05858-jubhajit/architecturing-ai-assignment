"""Shared skill normaliser — used offline and online to prevent tokenizer skew."""

from __future__ import annotations

import re

SKILL_ALIASES = {
    "postgres": "postgresql",
    "psql": "postgresql",
    "node": "nodejs",
    "js": "javascript",
    "ts": "typescript",
    "react.js": "react",
    "reactjs": "react",
    "aws lambda": "aws-lambda",
    "lambda": "aws-lambda",
    "amazon bedrock": "bedrock",
    "gen-ai": "genai",
    "gen ai": "genai",
    "ci/cd": "ci-cd",
    "cicd": "ci-cd",
    "distributed tracing": "distributed-tracing",
    "jaeger": "distributed-tracing",
    "on call": "on-call",
    "oncall": "on-call",
    "system design": "system-design",
    "people leadership": "people-leadership",
    "stakeholder management": "stakeholder-management",
    "delivery ownership": "delivery-ownership",
    "api gateway": "api-gateway",
    "prompt design": "prompt-design",
    "schema change": "schema-change-protocol",
    "treasury": "treasury-ops",
}

LEXICON = {
    "python", "django", "flask", "postgresql", "sql", "rest", "dsa", "git",
    "kafka", "observability", "debugging", "distributed-tracing", "logs",
    "on-call", "runbooks", "incident-response", "ci-cd", "jenkins", "groovy",
    "payctl", "treasury-ops", "schema-change-protocol", "payments", "event-driven",
    "indexing", "stakeholder-management", "communication", "influence",
    "mentoring", "people-leadership", "feedback", "system-design", "architecture",
    "capacity-planning", "delivery-ownership", "risk", "planning",
    "competency-evidence", "writing", "aws-lambda", "serverless", "iam",
    "bedrock", "genai", "prompt-design", "guardrails", "api-gateway", "react",
    "typescript", "css", "jest", "accessibility", "demo", "documentation", "kt",
    "privacy", "dpdp", "data-handling", "nodejs", "javascript", "java",
}


def normalise_skill(raw: str) -> str:
    text = raw.strip().lower().replace("_", "-")
    text = SKILL_ALIASES.get(text, text)
    text = SKILL_ALIASES.get(text.replace("-", " "), text)
    return text


def extract_skills(text: str) -> set[str]:
    lowered = text.lower()
    found: set[str] = set()
    for skill in sorted(LEXICON, key=len, reverse=True):
        pattern = r"(?<![a-z0-9])" + re.escape(skill.replace("-", "[-\\s]?")) + r"(?![a-z0-9])"
        if re.search(pattern, lowered):
            found.add(skill)
    for alias, canonical in SKILL_ALIASES.items():
        if alias in lowered:
            found.add(canonical)
    return found
