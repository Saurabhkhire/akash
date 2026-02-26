"""Email and SMS notification services."""
from .config import get_settings


async def send_email(to: str, subject: str, body: str) -> bool:
    """Send email via Resend."""
    settings = get_settings()
    if not settings.RESEND_API_KEY:
        print(f"[NOTIFICATION] Email (mock): {to} - {subject}")
        return True

    try:
        import resend
        resend.api_key = settings.RESEND_API_KEY
        resend.Emails.send({
            "from": "Threat Alert <alerts@resend.dev>",  # Change to your domain
            "to": [to],
            "subject": subject,
            "html": body.replace("\n", "<br>"),
        })
        return True
    except Exception as e:
        print(f"[NOTIFICATION] Email failed: {e}")
        return False


async def send_sms(to: str, message: str) -> bool:
    """Send SMS via Twilio."""
    settings = get_settings()
    if not settings.TWILIO_ACCOUNT_SID or not settings.TWILIO_AUTH_TOKEN:
        print(f"[NOTIFICATION] SMS (mock): {to} - {message[:50]}...")
        return True

    try:
        from twilio.rest import Client
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=message,
            from_=settings.TWILIO_PHONE_NUMBER,
            to=to,
        )
        return True
    except Exception as e:
        print(f"[NOTIFICATION] SMS failed: {e}")
        return False


def build_threat_email_body(
    description: str,
    threat_percent: float,
    risk: str,
    place: str,
    suggestions: str,
    is_danger_zone: bool = False,
) -> str:
    """Build HTML email body for threat alert."""
    danger_badge = '<span style="background:#dc2626;color:white;padding:2px 8px;border-radius:4px;">DANGEROUS ZONE</span>' if is_danger_zone else ""
    bullets = [f"<li>{s.strip()}</li>" for s in suggestions.split(".") if s.strip()]
    if not bullets:
        bullets = [f"<li>{suggestions}</li>"]
    return f"""
    <h2>Security Threat Alert</h2>
    {danger_badge}
    <p><strong>Location:</strong> {place}</p>
    <p><strong>Description:</strong> {description}</p>
    <p><strong>Threat Level:</strong> {threat_percent}% | <strong>Risk:</strong> {risk.upper()}</p>
    <h3>Recommended Actions:</h3>
    <ul>{"".join(bullets)}</ul>
    <p><small>This is an automated alert from the Threat Detection System.</small></p>
    """
