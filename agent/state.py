from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

from data.scrapin import LinkedInProfile


class SearchCriteria(BaseModel):
    position_title: str
    location_country: str = "United States"
    headline_keywords: list[str] = Field(default_factory=list)
    target_schools: list[str] = Field(default_factory=list)
    max_results: int = 10


class ProcessedCandidate(BaseModel):
    profile: LinkedInProfile
    draft_message: Optional[str] = None
    relevance_score: float = 0.0
    approval_status: Literal["pending", "approved", "rejected"] = "pending"
    sent_at: Optional[str] = None
    outcome: Optional[Literal["accepted", "ignored", "declined"]] = None


class AgentState(TypedDict):
    search_criteria: SearchCriteria
    candidates: list[LinkedInProfile]
    current_candidate: Optional[LinkedInProfile]
    draft_message: Optional[str]
    approval_status: Literal["pending", "approved", "rejected"]
    processed: list[ProcessedCandidate]
    daily_count: int
