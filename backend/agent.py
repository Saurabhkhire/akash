"""
Autonomous Threat Detection Agent - runs continuously on Akash.
Processes threats, uses AkashML for analysis, sends notifications, manages state.
"""
import asyncio
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .database import AsyncSessionLocal, init_db
from .models import ThreatCase, AreaContact, AgentState, EmergencyTicket
from .akashml_client import analyze_threat, get_danger_zone_assessment
from .notifications import send_email, send_sms, build_threat_email_body
from .emergency import notify_emergency_services, create_emergency_ticket


async def save_agent_state(session: AsyncSession, key: str, value: str, json_value: dict = None):
    """Persist agent state for fault tolerance."""
    result = await session.execute(select(AgentState).where(AgentState.key == key))
    row = result.scalars().first()
    if row:
        row.value = value
        row.json_value = json_value
        row.updated_at = datetime.utcnow()
    else:
        session.add(AgentState(key=key, value=value, json_value=json_value))


async def get_or_create_contact(
    session: AsyncSession,
    name: str,
    email: str,
    phone: Optional[str],
    area: str,
    building: Optional[str] = None,
) -> AreaContact:
    """Get existing contact or create new one for area."""
    result = await session.execute(
        select(AreaContact).where(AreaContact.area == area).limit(1)
    )
    contact = result.scalars().first()
    if contact:
        return contact
    contact = AreaContact(
        name=name,
        email=email,
        phone=phone or "",
        area=area,
        building=building or "",
    )
    session.add(contact)
    await session.flush()
    return contact


async def get_similar_cases(session: AsyncSession, place: str, limit: int = 5) -> list:
    """Find similar past incidents at same or nearby area."""
    result = await session.execute(
        select(ThreatCase)
        .where(ThreatCase.place.ilike(f"%{place[:20]}%"))
        .order_by(ThreatCase.created_at.desc())
        .limit(limit)
    )
    cases = result.scalars().all()
    return [
        {"description": c.description, "risk": c.risk, "place": c.place}
        for c in cases
    ]


async def process_threat(
    session: AsyncSession,
    description: str,
    threat_percent: float,
    risk: str,
    place: str,
    contact_name: str,
    contact_email: str,
    contact_phone: Optional[str] = None,
    building: Optional[str] = None,
    send_email_notify: bool = True,
    send_sms_notify: bool = True,
) -> ThreatCase:
    """Process a single threat: analyze, notify, escalate.

    Also implements a short cooldown window to avoid spamming duplicate
    notifications when the same threat is reported repeatedly (e.g. every
    minute by an automated pipeline).
    """
    settings = get_settings()

    # Dedup: if an identical threat was recorded very recently, avoid
    # sending notifications again. We still record the case for history.
    recent_window = datetime.utcnow() - timedelta(seconds=60)
    existing = await session.execute(
        select(ThreatCase)
        .where(
            ThreatCase.place == place,
            ThreatCase.description == description,
            ThreatCase.created_at >= recent_window,
        )
        .order_by(ThreatCase.created_at.desc())
    )
    recent_case = existing.scalars().first()
    suppress_notifications = recent_case is not None

    # Get/create contact
    contact = await get_or_create_contact(
        session, contact_name, contact_email, contact_phone, place, building
    )

    # Similar cases for context
    similar = await get_similar_cases(session, place)

    # AkashML analysis
    analysis = await analyze_threat(description, threat_percent, risk, place, similar)
    suggestions = analysis.get("suggestions", "Ensure safety and contact authorities if needed.")
    should_escalate = analysis.get("should_escalate_emergency", risk == "high" or threat_percent >= 70)
    priority = analysis.get("priority", "high" if risk == "high" or threat_percent >= 70 else "medium")
    recommended_dispatch = analysis.get("recommended_dispatch", [])
    scenario_summary = analysis.get(
        "scenario_summary",
        f"Incident reported in {place} with risk {risk} and threat {threat_percent}%.",
    )

    # Danger zone check
    incident_count = await session.scalar(
        select(func.count(ThreatCase.id)).where(ThreatCase.place.ilike(f"%{place[:30]}%"))
    )
    is_danger_zone = False
    if incident_count >= settings.DANGER_ZONE_THRESHOLD:
        assessment = await get_danger_zone_assessment(place, incident_count)
        is_danger_zone = assessment == "YES"

    # Create case
    case = ThreatCase(
        description=description,
        threat_percent=threat_percent,
        risk=risk,
        place=place,
        area_contact_id=contact.id,
        ai_suggestions=suggestions,
        ai_analysis=analysis,
        is_danger_zone=is_danger_zone,
    )
    session.add(case)
    await session.flush()

    # Notify area manager
    subject = f"[Threat Alert] {risk.upper()} - {place}"
    body = build_threat_email_body(
        description, threat_percent, risk, place, suggestions, is_danger_zone
    )
    sms_text = f"Threat Alert at {place}: {description[:80]}... Risk: {risk}. Check email for details."

    if send_email_notify and not suppress_notifications:
        ok = await send_email(contact.email, subject, body)
        case.email_sent = ok
    if send_sms_notify and contact.phone and not suppress_notifications:
        ok = await send_sms(contact.phone, sms_text)
        case.sms_sent = ok

    # Escalate to emergency for high risk
    if should_escalate:
        ok = await notify_emergency_services(description, threat_percent, risk, place)
        case.emergency_notified = ok

    # Ticket logic (separate from case creation): only when multiple high-priority
    # threats occur in the same area in a short time window, create/update a ticket.
    cluster_window = datetime.utcnow() - timedelta(minutes=5)
    high_priority = priority in {"high", "critical"} or risk == "high" or threat_percent >= 80
    if high_priority:
        cluster_q = await session.execute(
            select(func.count(ThreatCase.id)).where(
                ThreatCase.place == place,
                ThreatCase.created_at >= cluster_window,
                ThreatCase.risk.in_(["high", "medium"]),
            )
        )
        cluster_count = cluster_q.scalar() or 0

        # Only create or update a ticket when there is a genuine cluster.
        if cluster_count >= 3:
            existing_ticket_q = await session.execute(
                select(EmergencyTicket)
                .join(ThreatCase)
                .where(
                    EmergencyTicket.status == "open",
                    ThreatCase.place == place,
                    EmergencyTicket.created_at >= cluster_window,
                )
                .order_by(EmergencyTicket.created_at.desc())
            )
            existing_ticket = existing_ticket_q.scalars().first()

            if not existing_ticket:
                ticket = EmergencyTicket(
                    threat_case_id=case.id,
                    severity="critical" if priority == "critical" else "high",
                    summary=scenario_summary,
                    recommended_actions=suggestions,
                    dispatched_units=recommended_dispatch,
                )
                session.add(ticket)
                # Mark this case as acknowledged once ticket exists
                case.status = "acknowledged"
                # Fire-and-forget external ticket for emergency services
                await create_emergency_ticket(
                    {
                        "threat_case_id": case.id,
                        "place": place,
                        "summary": scenario_summary,
                        "priority": priority,
                        "recommended_dispatch": recommended_dispatch,
                        "recent_incident_count": cluster_count,
                    }
                )
            else:
                # Update existing ticket summary/actions/units with new AI analysis
                # Append new summary and actions to keep a running log
                if scenario_summary:
                    existing_ticket.summary = (existing_ticket.summary or "") + f"\n\nUpdate: {scenario_summary}"
                if suggestions:
                    existing_ticket.recommended_actions = (existing_ticket.recommended_actions or "") + f"\n\nUpdate actions:\n{suggestions}"
                # Merge dispatch units
                units = set(existing_ticket.dispatched_units or [])
                units.update(recommended_dispatch or [])
                existing_ticket.dispatched_units = sorted(units)
                # Mark latest case as acknowledged as it is now part of an active ticket
                case.status = "acknowledged"
                await create_emergency_ticket(
                    {
                        "threat_case_id": case.id,
                        "ticket_id": existing_ticket.id,
                        "place": place,
                        "summary": scenario_summary,
                        "priority": priority,
                        "recommended_dispatch": recommended_dispatch,
                        "recent_incident_count": cluster_count,
                        "update": True,
                    }
                )

    await session.flush()
    return case


async def agent_loop():
    """Main agent loop - continuously processes queued threats (stateful, fault-tolerant)."""
    settings = get_settings()
    if not settings.AKASHML_API_KEY:
        print("[AGENT] AKASHML_API_KEY not set - agent will run in limited mode (mock LLM)")

    await init_db()

    print("[AGENT] Threat Detection Agent started. Listening for threats...")

    while True:
        try:
            async with AsyncSessionLocal() as session:
                await save_agent_state(
                    session,
                    "last_heartbeat",
                    datetime.utcnow().isoformat(),
                    {"status": "running"},
                )
                await session.commit()

            await asyncio.sleep(settings.AGENT_POLL_INTERVAL)
        except asyncio.CancelledError:
            print("[AGENT] Shutting down...")
            break
        except Exception as e:
            print(f"[AGENT] Error: {e}")
            await asyncio.sleep(5)


def run_agent():
    """Entry point for agent (used by scheduler/background)."""
    asyncio.run(agent_loop())
