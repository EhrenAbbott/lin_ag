# LinkedIn Networking Assistant

## Project overview
An agentic LinkedIn networking assistant that finds alumni with NLP/AI/ML 
backgrounds, drafts personalized connection request notes, and presents them 
for human approval via a web dashboard. Draft-only for now — no automated sending.

## Stack
- Python 3.11
- LangGraph + LangChain — agent orchestration
- MCP (Model Context Protocol) — tool definitions
- Claude API (claude-sonnet-4-20250514) — message drafting node
- Proxycurl — LinkedIn profile and search data
- FastAPI — dashboard backend
- SQLite (dev) / Postgres (prod) — draft and state persistence
- python-dotenv — credential management

## Architecture layers
1. Web dashboard (FastAPI + lightweight frontend) — approval UI
2. LangGraph agent — 3 nodes: search_filter → message_drafter → human_approval
3. MCP tools — search_alumni, get_profile, score_relevance, save_draft
4. Data layer — Proxycurl API, SQLite, .env credentials

## Agent state schema
```python
class AgentState(TypedDict):
    search_criteria: SearchCriteria
    candidates: list[LinkedInProfile]
    current_candidate: LinkedInProfile | None
    draft_message: str | None
    approval_status: Literal["pending", "approved", "rejected"]
    processed: list[ProcessedCandidate]
    daily_count: int
```

## MCP tool signatures (stubs to implement)
- search_alumni(school, skills, max_results) -> list[ProfileSummary]
- get_profile(linkedin_url) -> LinkedInProfile
- score_relevance(profile, my_background) -> float
- save_draft(candidate, message, status) -> DraftRecord

## Hard rules
- Never hardcode credentials — always use .env + python-dotenv
- Never send a connection request without explicit human approval
- Never exceed 20 Proxycurl API calls per run (cost control)
- Always add 2–5 second random delay between any LinkedIn data requests
- All agent state must be Pydantic-validated
- Async throughout (asyncio)

## Rate limiting & ToS awareness
Proxycurl is our read-only data source (compliant). The sending step is 
manual for now. Keep daily request volume low to avoid LinkedIn flag risk.

## File structure (target)
linkedin-assistant/
├── CLAUDE.md
├── .env
├── agent/
│   ├── graph.py        # LangGraph state machine
│   ├── nodes.py        # node implementations
│   └── state.py        # AgentState and Pydantic models
├── mcp/
│   └── tools.py        # MCP tool definitions
├── data/
│   └── proxycurl.py    # Proxycurl client wrapper
├── dashboard/
│   ├── main.py         # FastAPI app
│   └── templates/      # HTML templates
└── db/
    └── models.py       # SQLite schema
```

---

**Here's your first prompt:**
```
Read CLAUDE.md to understand the full project context.

I want to build this in phases. Today we are doing Phase 1 only.

Phase 1 goal: get a single Proxycurl profile lookup working end-to-end, 
completely separate from the agent.

Tasks:
1. Scaffold the full project folder structure from CLAUDE.md
2. Set up .env with placeholder keys (PROXYCURL_API_KEY, ANTHROPIC_API_KEY)
3. Build data/proxycurl.py — an async Proxycurl client with two methods:
   - get_profile(linkedin_url) -> LinkedInProfile (Pydantic model)
   - search_people(school, skills, max_results) -> list[ProfileSummary]
4. Write a simple test script test_proxycurl.py that calls get_profile 
   on a real LinkedIn URL I provide and pretty-prints the result

Do not touch the agent, MCP tools, or dashboard yet.
Use Plan mode — show me what you're going to create before writing any files.