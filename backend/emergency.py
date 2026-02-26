"""Emergency service escalation - API/webhook calls for high-risk threats."""
import httpx
from .config import get_settings


async def notify_emergency_services(
    description: str,
    threat_percent: float,
    risk: str,
    place: str,
) -> bool:
    """
    Send single high-risk threat to emergency services webhook.
    In production: integrate with police/fire API or dispatch system.
    """
    settings = get_settings()
    if not settings.EMERGENCY_SERVICE_WEBHOOK:
        print(f"[EMERGENCY] Mock: Would notify police for {place} - {description[:50]}...")
        return True

    payload = {
        "type": "threat_alert",
        "description": description,
        "threat_percent": threat_percent,
        "risk": risk,
        "location": place,
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                settings.EMERGENCY_SERVICE_WEBHOOK,
                json=payload,
                timeout=10,
            )
            return resp.status_code in (200, 201, 204)
    except Exception as e:
        print(f"[EMERGENCY] Webhook failed: {e}")
        return False


async def create_emergency_ticket(
    ticket_payload: dict,
) -> bool:
    """
    Create an aggregated emergency ticket for responders.
    This is used when multiple similar threats are detected in a short window.
    """
    settings = get_settings()
    if not settings.EMERGENCY_SERVICE_WEBHOOK:
        summary = ticket_payload.get("summary", "")
        print(f"[EMERGENCY-TICKET] Mock: Would create emergency ticket - {summary[:60]}...")
        return True

    payload = {
        "type": "emergency_ticket",
        **ticket_payload,
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                settings.EMERGENCY_SERVICE_WEBHOOK,
                json=payload,
                timeout=10,
            )
            return resp.status_code in (200, 201, 204)
    except Exception as e:
        print(f"[EMERGENCY-TICKET] Webhook failed: {e}")
        return False
