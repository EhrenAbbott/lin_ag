from __future__ import annotations

import os
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage
from langgraph.types import interrupt

from data.scrapin import ScrapInClient, LinkedInProfile
from agent.state import AgentState, ProcessedCandidate

# NLP/AI/ML relevance keywords
RELEVANCE_KEYWORDS = [
    "nlp", "natural language processing", "machine learning", "ml",
    "artificial intelligence", "ai", "deep learning", "llm",
    "large language model", "computer vision", "data science",
    "neural network", "transformer", "bert", "gpt",
]


def score_relevance(profile: LinkedInProfile, target_schools: list[str]) -> float:
    """
    Score a profile 0.0–1.0 based on NLP/AI/ML signals and school match.
    - Headline keywords: up to 0.5
    - Title keywords:    up to 0.3
    - School match:      0.2 (if target_schools specified)
    """
    score = 0.0
    text_headline = (profile.headline or "").lower()
    text_title = (profile.current_title or "").lower()

    keyword_hits_headline = sum(1 for k in RELEVANCE_KEYWORDS if k in text_headline)
    keyword_hits_title = sum(1 for k in RELEVANCE_KEYWORDS if k in text_title)

    score += min(keyword_hits_headline * 0.1, 0.5)
    score += min(keyword_hits_title * 0.1, 0.3)

    if target_schools:
        schools_attended = [
            (e.school or "").lower() for e in profile.education
        ]
        if any(
            target.lower() in attended
            for target in target_schools
            for attended in schools_attended
        ):
            score += 0.2

    return round(min(score, 1.0), 2)


async def search_filter(state: AgentState) -> dict:
    """
    Node 1: Search LinkedIn for candidates matching the criteria,
    fetch their full profiles, score relevance, and filter to the
    top candidates worth drafting for.
    """
    criteria = state["search_criteria"]
    client = ScrapInClient()

    summaries = await client.search_people(
        current_position_title=criteria.position_title,
        location_country=criteria.location_country,
        max_results=criteria.max_results,
    )

    profiles: list[LinkedInProfile] = []
    for summary in summaries:
        if not summary.linkedin_url:
            continue
        if state["daily_count"] >= 20:
            break
        profile = await client.get_profile(summary.linkedin_url)
        profiles.append(profile)

    scored = sorted(
        profiles,
        key=lambda p: score_relevance(p, criteria.target_schools),
        reverse=True,
    )

    top_candidates = [
        p for p in scored
        if score_relevance(p, criteria.target_schools) > 0.0
    ]

    if not top_candidates:
        return {"candidates": [], "current_candidate": None}

    return {
        "candidates": top_candidates[1:],
        "current_candidate": top_candidates[0],
        "daily_count": state["daily_count"] + len(profiles),
    }


async def message_drafter(state: AgentState) -> dict:
    """
    Node 2: Use Claude to draft a personalized connection request
    for the current candidate.
    """
    candidate = state["current_candidate"]
    if not candidate:
        return {"draft_message": None}

    llm = ChatAnthropic(
        model="claude-sonnet-4-20250514",
        api_key=os.getenv("ANTHROPIC_API_KEY"),
        max_tokens=300,
    )

    profile_summary = f"""
Name: {candidate.first_name} {candidate.last_name}
Headline: {candidate.headline}
Current role: {candidate.current_title} at {candidate.current_company}
Skills: {", ".join(candidate.skills[:10])}
Education: {", ".join(e.school for e in candidate.education if e.school)}
""".strip()

    prompt = f"""You are writing a LinkedIn connection request note (max 300 characters).
It should be warm, specific to this person's background, and not sound like a template.
Do NOT use phrases like "I came across your profile" or "I'd love to connect".
Reference something specific about their work or background.

Profile:
{profile_summary}

Write only the connection note, nothing else."""

    response = await llm.ainvoke([HumanMessage(content=prompt)])
    draft = response.content.strip()

    return {"draft_message": draft, "approval_status": "pending"}


async def human_approval(state: AgentState) -> dict:
    """
    Node 3: Pause the graph and wait for human approval via the dashboard.
    The interrupt payload is shown to the user; they respond with
    'approved' or 'rejected'.
    """
    candidate = state["current_candidate"]
    draft = state["draft_message"]

    decision = interrupt({
        "candidate": {
            "name": f"{candidate.first_name} {candidate.last_name}",
            "headline": candidate.headline,
            "url": candidate.profile_url,
        },
        "draft_message": draft,
        "instruction": "Respond with 'approved' or 'rejected'.",
    })

    status: str = decision if isinstance(decision, str) else "rejected"
    status = status.lower().strip()
    if status not in ("approved", "rejected"):
        status = "rejected"

    processed = list(state.get("processed", []))
    processed.append(
        ProcessedCandidate(
            profile=candidate,
            draft_message=draft,
            relevance_score=score_relevance(candidate, state["search_criteria"].target_schools),
            approval_status=status,
        )
    )

    remaining = list(state.get("candidates", []))
    next_candidate = remaining[0] if remaining else None

    return {
        "approval_status": status,
        "processed": processed,
        "candidates": remaining[1:] if remaining else [],
        "current_candidate": next_candidate,
        "draft_message": None,
    }
