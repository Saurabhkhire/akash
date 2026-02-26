"""Database models for Threat Detection System."""
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Boolean,
    Text,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class AreaContact(Base):
    """Person owning/managing an area."""

    __tablename__ = "area_contacts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False)
    phone = Column(String(50))
    area = Column(String(255), nullable=False)  # Room 411, Common Area, etc.
    building = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ThreatCase(Base):
    """A threat incident."""

    __tablename__ = "threat_cases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    description = Column(Text, nullable=False)
    threat_percent = Column(Float, default=0)
    risk = Column(String(20), nullable=False)  # low, medium, high
    place = Column(String(255), nullable=False)
    area_contact_id = Column(Integer, ForeignKey("area_contacts.id"))
    status = Column(String(20), default="open")  # open, acknowledged, resolved
    ai_suggestions = Column(Text)
    ai_analysis = Column(JSON)  # Full LLM analysis
    is_danger_zone = Column(Boolean, default=False)  # Area marked dangerous
    emergency_notified = Column(Boolean, default=False)
    email_sent = Column(Boolean, default=False)
    sms_sent = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    resolved_at = Column(DateTime)

    area_contact = relationship("AreaContact", backref="threat_cases")


class EmergencyTicket(Base):
    """Aggregated emergency ticket for responders when repeated / severe threats occur."""

    __tablename__ = "emergency_tickets"

    id = Column(Integer, primary_key=True, autoincrement=True)
    threat_case_id = Column(Integer, ForeignKey("threat_cases.id"), nullable=False)
    status = Column(String(20), default="open")  # open, acknowledged, closed
    severity = Column(String(20), default="high")  # inferred from AI analysis / rules
    summary = Column(Text)  # short human-readable summary
    recommended_actions = Column(Text)  # from LLM suggestions
    dispatched_units = Column(JSON)  # e.g. ["police", "medical"]
    external_reference = Column(String(100))  # id from external ticketing system, if any
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    threat_case = relationship("ThreatCase", backref="emergency_tickets")


class AgentState(Base):
    """Persistent state for fault tolerance across restarts."""

    __tablename__ = "agent_state"

    id = Column(Integer, primary_key=True, autoincrement=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text)
    json_value = Column(JSON)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
