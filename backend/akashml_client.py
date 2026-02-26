"""AkashML API client - uses hosted LLMs on Akash Network."""
import json
from typing import Optional
from openai import AsyncOpenAI

from .config import get_settings


def get_akash_client() -> AsyncOpenAI:
    settings = get_settings()
    return AsyncOpenAI(
        api_key=settings.AKASHML_API_KEY,
        base_url=settings.AKASHML_BASE_URL,
    )


async def analyze_threat(
    description: str,
    threat_percent: float,
    risk: str,
    place: str,
    similar_cases: Optional[list] = None,
) -> dict:
    """
    Use AkashML LLM to analyze threat and generate suggestions and dispatch plan.

    Expected JSON keys:
    - suggestions: human-readable guidance for area manager
    - should_escalate_emergency: bool
    - escalation_reason: str
    - scenario_summary: short description of what is likely happening
    - recommended_dispatch: list of responders/resources, e.g. ["police", "medical"]
    - priority: one of ["low", "medium", "high", "critical"]
    """
    client = get_akash_client()
    settings = get_settings()

    context = ""
    if similar_cases:
        context = f"\n\nSimilar past incidents in this or nearby areas:\n" + "\n".join(
            f"- {c.get('description', '')} (risk: {c.get('risk', '')}, place: {c.get('place', '')})"
            for c in similar_cases[:5]
        )

    prompt = f"""You are a security threat analysis assistant. Analyze this threat report and provide actionable advice and dispatch recommendations.

THREAT REPORT:
- Description: {description}
- Threat level: {threat_percent}%
- Risk category: {risk}
- Location: {place}
{context}

Respond in JSON format only, no other text:
{{
  "suggestions": "3-5 bullet point suggestions for the area manager (immediate actions, evacuation steps, medical help, etc.)",
  "should_escalate_emergency": true/false,
  "escalation_reason": "brief reason if should_escalate_emergency is true",
  "scenario_summary": "1-2 sentence summary of what is likely happening and potential consequences",
  "recommended_dispatch": ["police" | "medical" | "security" | "fire" | "none", "..."],
  "priority": "low" | "medium" | "high" | "critical"
}}"""

    try:
        if not settings.AKASHML_API_KEY:
            base = {
                "suggestions": "1. Ensure everyone is safe. 2. Call local emergency services if needed. 3. Secure the area.",
                "should_escalate_emergency": risk == "high" or threat_percent >= 70,
                "escalation_reason": "High risk - mock mode (set AKASHML_API_KEY for LLM analysis)",
                "scenario_summary": "Potential violent or medical emergency requiring immediate attention.",
                "recommended_dispatch": ["police"] if risk == "high" or threat_percent >= 70 else ["security"],
                "priority": "high" if risk == "high" or threat_percent >= 70 else "medium",
            }
            return base
        response = await client.chat.completions.create(
            model=settings.AKASHML_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        text = response.choices[0].message.content.strip()
        # Extract JSON from response (handle markdown code blocks)
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()
        data = json.loads(text)
        # Ensure some default fields exist even if the model omits them
        data.setdefault(
            "scenario_summary",
            "Potential security incident requiring attention.",
        )
        data.setdefault(
            "recommended_dispatch",
            ["police"] if risk == "high" or threat_percent >= 70 else ["security"],
        )
        data.setdefault(
            "priority",
            "high" if risk == "high" or threat_percent >= 70 else "medium",
        )
        return data
    except Exception as e:
        return {
            "suggestions": "1. Ensure everyone is safe. 2. Call local emergency services if needed. 3. Secure the area.",
            "should_escalate_emergency": risk == "high" or threat_percent >= 70,
            "escalation_reason": str(e) if str(e) else "Default escalation for high risk",
            "scenario_summary": "Potential security incident requiring attention.",
            "recommended_dispatch": ["police"] if risk == "high" or threat_percent >= 70 else ["security"],
            "priority": "high" if risk == "high" or threat_percent >= 70 else "medium",
        }


async def get_danger_zone_assessment(place: str, incident_count: int) -> str:
    """Use AkashML to assess if an area should be marked as dangerous."""
    client = get_akash_client()
    settings = get_settings()

    prompt = f"""This area "{place}" has had {incident_count} threat incidents. Should it be marked as a DANGEROUS ZONE?

Reply with only one word: YES or NO"""

    try:
        if not settings.AKASHML_API_KEY:
            return "YES" if incident_count >= 2 else "NO"
        response = await client.chat.completions.create(
            model=settings.AKASHML_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return response.choices[0].message.content.strip().upper()
    except Exception:
        return "YES" if incident_count >= 2 else "NO"
