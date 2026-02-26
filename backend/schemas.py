"""Pydantic schemas for API."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel


class ThreatInput(BaseModel):
    description: str
    threat_percent: float = 0.0
    risk: str  # low, medium, high
    place: str
    contact_name: str
    contact_email: str
    contact_phone: Optional[str] = None
    building: Optional[str] = None
    send_email: bool = True
    send_sms: bool = True


class AreaContactOut(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str]
    area: str
    building: Optional[str]

    class Config:
        from_attributes = True


class ThreatCaseOut(BaseModel):
    id: int
    description: str
    threat_percent: float
    risk: str
    place: str
    status: str
    ai_suggestions: Optional[str]
    is_danger_zone: bool
    emergency_notified: bool
    email_sent: bool
    sms_sent: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ThreatCaseDetail(ThreatCaseOut):
    ai_analysis: Optional[dict]
