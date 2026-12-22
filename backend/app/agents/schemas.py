from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class AgentFinding(BaseModel):
    agent_id: str
    agent_name: str
    status: str = "completed"
    entity_id: str
    score: int = Field(ge=0, le=100)
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainty: str
    summary: str
    evidence_refs: list[str] = Field(default_factory=list)
    structured_data: dict[str, Any] = Field(default_factory=dict)
    timestamp: str
