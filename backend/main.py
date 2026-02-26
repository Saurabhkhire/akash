"""FastAPI application and API routes for Threat Detection System."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, Query, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .database import init_db, AsyncSessionLocal, get_db
from .models import ThreatCase, AreaContact, AgentState, EmergencyTicket
from .schemas import ThreatInput, ThreatCaseOut, ThreatCaseDetail, AreaContactOut
from .agent import process_threat, agent_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: init DB, start agent loop."""
    await init_db()
    task = asyncio.create_task(agent_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Threat Detection System",
    description="AI-powered threat detection with AkashML, notifications, and danger zone tracking",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes registered first so they are never shadowed by static/dashboard


@app.post("/threats", response_model=ThreatCaseOut)
async def report_threat(
    payload: ThreatInput,
    db: AsyncSession = Depends(get_db),
):
    """
    Report a new threat. Agent processes it: AkashML analysis, notifications, emergency escalation.
    """
    try:
        case = await process_threat(
            db,
            description=payload.description,
            threat_percent=payload.threat_percent,
            risk=payload.risk,
            place=payload.place,
            contact_name=payload.contact_name,
            contact_email=payload.contact_email,
            contact_phone=payload.contact_phone,
            building=payload.building,
            send_email_notify=payload.send_email,
            send_sms_notify=payload.send_sms,
        )
        return case
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/threats", response_model=List[ThreatCaseOut])
async def list_threats(
    status: Optional[str] = None,
    place: Optional[str] = None,
    risk: Optional[str] = None,
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List threat cases with filters."""
    q = select(ThreatCase).order_by(ThreatCase.created_at.desc()).limit(limit)
    if status:
        q = q.where(ThreatCase.status == status)
    if place:
        q = q.where(ThreatCase.place.ilike(f"%{place}%"))
    if risk:
        q = q.where(ThreatCase.risk == risk)
    result = await db.execute(q)
    return result.scalars().all()


@app.get("/threats/{case_id}", response_model=ThreatCaseDetail)
async def get_threat(
    case_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get single threat case details."""
    result = await db.execute(select(ThreatCase).where(ThreatCase.id == case_id))
    case = result.scalars().first()
    if not case:
        raise HTTPException(404, "Case not found")
    return case


@app.patch("/threats/{case_id}")
async def update_threat_status(
    case_id: int,
    payload: dict = Body(..., embed=True),
    db: AsyncSession = Depends(get_db),
):
    """Update threat status (open, acknowledged, resolved)."""
    status = payload.get("status", "open")
    result = await db.execute(select(ThreatCase).where(ThreatCase.id == case_id))
    case = result.scalars().first()
    if not case:
        raise HTTPException(404, "Case not found")
    case.status = status
    if status == "resolved":
        from datetime import datetime
        case.resolved_at = datetime.utcnow()
    await db.commit()
    return {"ok": True, "status": status}


@app.get("/danger-zones")
async def list_danger_zones(db: AsyncSession = Depends(get_db)):
    """List areas marked as dangerous (recurring incidents)."""
    result = await db.execute(
        select(ThreatCase.place, ThreatCase.is_danger_zone)
        .where(ThreatCase.is_danger_zone == True)
        .distinct()
    )
    rows = result.all()
    return [{"place": r[0], "dangerous": r[1]} for r in rows]


@app.get("/contacts", response_model=List[AreaContactOut])
async def list_contacts(db: AsyncSession = Depends(get_db)):
    """List area contacts."""
    result = await db.execute(select(AreaContact).order_by(AreaContact.area))
    return result.scalars().all()


@app.post("/reset")
async def reset_all_data(db: AsyncSession = Depends(get_db)):
    """
    Delete all data for a fresh test: cases, contacts, tickets, agent state.
    Tables are left in place; only rows are removed.
    """
    from .database import engine
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM emergency_tickets"))
        await conn.execute(text("DELETE FROM threat_cases"))
        await conn.execute(text("DELETE FROM area_contacts"))
        await conn.execute(text("DELETE FROM agent_state"))
    return {"ok": True, "message": "All data deleted. Case history, danger zones, tickets, and agent state are empty."}


@app.get("/health")
async def health():
    """Health check for Akash deployment."""
    return {"status": "ok", "service": "threat-detection"}


@app.get("/agent/state")
async def agent_state(db: AsyncSession = Depends(get_db)):
    """Agent state (persistent, fault-tolerant)."""
    result = await db.execute(select(AgentState).where(AgentState.key == "last_heartbeat"))
    row = result.scalars().first()
    return row.json_value if row and row.json_value else {"status": "running"}


@app.get("/emergency-tickets")
async def list_emergency_tickets(db: AsyncSession = Depends(get_db)):
    """
    List emergency tickets generated for responders.
    Useful for Akash Hackathon judges to verify autonomous escalation behavior.
    """
    result = await db.execute(
        select(EmergencyTicket)
        .order_by(EmergencyTicket.created_at.desc())
        .limit(50)
    )
    tickets = result.scalars().all()
    return [
        {
            "id": t.id,
            "threat_case_id": t.threat_case_id,
            "status": t.status,
            "severity": t.severity,
            "summary": t.summary,
            "recommended_actions": t.recommended_actions,
            "dispatched_units": t.dispatched_units,
            "created_at": t.created_at,
        }
        for t in tickets
    ]


@app.get("/stats/hotspots")
async def hotspots(db: AsyncSession = Depends(get_db)):
    """
    Simple hotspot stats: counts by place and hour of day.
    Useful to demonstrate historical pattern analysis on Akash.
    """
    result = await db.execute(
        select(
            ThreatCase.place,
            func.strftime("%H", ThreatCase.created_at).label("hour"),
            func.count(ThreatCase.id),
        )
        .group_by(ThreatCase.place, "hour")
    )
    rows = result.all()
    return [
        {"place": r[0], "hour": r[1], "count": r[2]}
        for r in rows
    ]


@app.post("/simulate-scenario")
async def simulate_scenario(
    scenario: str = Body("choking"),
    place: str = Body("Room 411"),
    db: AsyncSession = Depends(get_db),
):
    """
    Simulation endpoint for demos.
    Generates a small sequence of threats for a given scenario and place
    to exercise the autonomous pipeline (dedup, escalation, tickets).
    """
    base_events = {
        "choking": [
            "Camera detects person clutching their throat and collapsing.",
            "Nearby person attempts Heimlich maneuver.",
            "Victim is unresponsive, crowd gathering.",
        ],
        "weapon": [
            "Person seen with a sharp object in hand.",
            "Person moving aggressively toward another individual.",
            "Struggle detected between two people, object still in hand.",
        ],
        "fire": [
            "Smoke detected in corridor near stairwell.",
            "Small flames visible near trash can.",
            "Smoke thickening, people moving away from area.",
        ],
    }
    descriptions = base_events.get(scenario, base_events["choking"])

    created_ids = []
    for idx, desc in enumerate(descriptions):
        case = await process_threat(
            db,
            description=desc,
            threat_percent=60 + idx * 10,
            risk="high" if idx >= 1 else "medium",
            place=place,
            contact_name="Simulated Manager",
            contact_email="sim@example.com",
            contact_phone="+10000000000",
            building="Simulation Building",
            send_email_notify=False,
            send_sms_notify=False,
        )
        created_ids.append(case.id)

    return {"scenario": scenario, "place": place, "created_case_ids": created_ids}


# Serve dashboard at / when dashboard/dist exists (after all API routes)
_dashboard = Path(__file__).resolve().parent.parent / "dashboard" / "dist"
if _dashboard.exists():
    assets_dir = _dashboard / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
    @app.get("/", include_in_schema=False)
    async def _serve_dashboard():
        from starlette.responses import FileResponse
        return FileResponse(_dashboard / "index.html")

