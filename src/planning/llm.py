"""Optional LLM narrative rewrite. Scores, dates, and approvals stay deterministic."""

from __future__ import annotations

from src.settings import (
    CONFIG_DIR,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LLM_PROVIDER,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)


def maybe_rewrite(draft: str) -> tuple[str, str]:
    """Return (text, backend). Never raises — falls back to the template draft."""
    prompt_path = CONFIG_DIR / "prompts" / "plan_narrative.txt"
    template = prompt_path.read_text(encoding="utf-8").replace("{{draft}}", draft)
    provider = LLM_PROVIDER
    try:
        if provider == "openai" and OPENAI_API_KEY:
            from openai import OpenAI

            client = OpenAI(api_key=OPENAI_API_KEY)
            resp = client.chat.completions.create(
                model=OPENAI_MODEL,
                messages=[{"role": "user", "content": template}],
                temperature=0.2,
            )
            return resp.choices[0].message.content.strip(), "openai"
        if provider == "gemini" and GEMINI_API_KEY:
            import google.generativeai as genai

            genai.configure(api_key=GEMINI_API_KEY)
            model = genai.GenerativeModel(GEMINI_MODEL)
            resp = model.generate_content(template)
            return resp.text.strip(), "gemini"
    except Exception as exc:  # noqa: BLE001 — assignment must stay offline-safe
        return draft + f"\n\n[LLM rewrite skipped: {exc}]", "fallback_error"
    return draft, "template_offline"
