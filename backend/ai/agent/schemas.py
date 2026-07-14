"""Structured output schemas for the incident agent."""

from typing import Literal

from pydantic import BaseModel, Field


class IncidentAnalysisOutput(BaseModel):
    """Gemini structured incident report."""

    summary: str
    root_cause: str
    severity: Literal["low", "medium", "high", "critical"]
    confidence: float = Field(ge=0.0, le=1.0)
    recommendations: list[str] = Field(min_length=2, max_length=3)
