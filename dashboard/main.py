import sys
import os
import asyncio

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from data.scrapin import ScrapInClient
from agent.state import SearchCriteria, AgentState
from agent.graph import graph

app = FastAPI()
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

# In-memory store: thread_id -> latest interrupt payload
# Keyed by a simple session id so multiple runs can coexist
_pending_approvals: dict[str, dict] = {}
_processed_log: list[dict] = []
_active_thread_id: str | None = None


# ---------------------------------------------------------------------------
# Profile lookup (Phase 1)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "profile": None,
        "error": None,
        "url": "",
        "page": "lookup",
    })


@app.post("/profile", response_class=HTMLResponse)
async def fetch_profile(request: Request, linkedin_url: str = Form(...)):
    client = ScrapInClient()
    profile = None
    error = None
    try:
        profile = await client.get_profile(linkedin_url)
    except Exception as e:
        error = str(e)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "profile": profile,
        "error": error,
        "url": linkedin_url,
        "page": "lookup",
    })


# ---------------------------------------------------------------------------
# Agent — search form
# ---------------------------------------------------------------------------

@app.get("/agent", response_class=HTMLResponse)
async def agent_home(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "page": "agent_search",
        "error": None,
    })


@app.post("/agent/run", response_class=HTMLResponse)
async def agent_run(
    request: Request,
    position_title: str = Form(...),
    location_country: str = Form("United States"),
    target_schools: str = Form(""),
    max_results: int = Form(5),
):
    global _active_thread_id, _pending_approvals, _processed_log

    schools = [s.strip() for s in target_schools.split(",") if s.strip()]
    criteria = SearchCriteria(
        position_title=position_title,
        location_country=location_country,
        target_schools=schools,
        max_results=max_results,
    )

    thread_id = f"run-{position_title.replace(' ', '-')}-{max_results}"
    _active_thread_id = thread_id
    _pending_approvals = {}
    _processed_log = []

    initial_state: AgentState = {
        "search_criteria": criteria,
        "candidates": [],
        "current_candidate": None,
        "draft_message": None,
        "approval_status": "pending",
        "processed": [],
        "daily_count": 0,
    }

    config = {"configurable": {"thread_id": thread_id}}

    # Run the graph in the background until it hits an interrupt
    asyncio.create_task(_run_until_interrupt(initial_state, config, thread_id))

    return templates.TemplateResponse("index.html", {
        "request": request,
        "page": "agent_running",
        "thread_id": thread_id,
        "position_title": position_title,
    })


async def _run_until_interrupt(initial_state: AgentState, config: dict, thread_id: str):
    """Run the graph and capture any interrupt payload."""
    try:
        async for chunk in graph.astream(initial_state, config=config):
            # Check for interrupt events
            if "__interrupt__" in chunk:
                interrupt_data = chunk["__interrupt__"][0].value
                _pending_approvals[thread_id] = interrupt_data
                break
    except Exception as e:
        _pending_approvals[thread_id] = {"error": str(e)}


# ---------------------------------------------------------------------------
# Agent — approval queue
# ---------------------------------------------------------------------------

@app.get("/agent/approval", response_class=HTMLResponse)
async def approval_queue(request: Request):
    thread_id = _active_thread_id
    pending = _pending_approvals.get(thread_id) if thread_id else None
    return templates.TemplateResponse("index.html", {
        "request": request,
        "page": "agent_approval",
        "thread_id": thread_id,
        "pending": pending,
        "processed": _processed_log,
    })


@app.post("/agent/decide", response_class=HTMLResponse)
async def agent_decide(
    request: Request,
    thread_id: str = Form(...),
    decision: str = Form(...),
):
    config = {"configurable": {"thread_id": thread_id}}

    # Record the decision in the log before resuming
    pending = _pending_approvals.pop(thread_id, {})
    if pending and "error" not in pending:
        _processed_log.append({
            "name": (pending.get("candidate") or {}).get("name", "Unknown"),
            "headline": (pending.get("candidate") or {}).get("headline", ""),
            "url": (pending.get("candidate") or {}).get("url", ""),
            "draft": pending.get("draft_message", ""),
            "decision": decision,
        })

    # Resume the graph with the user's decision
    asyncio.create_task(_resume_until_interrupt(config, thread_id, decision))

    return RedirectResponse(url="/agent/approval", status_code=303)


async def _resume_until_interrupt(config: dict, thread_id: str, decision: str):
    """Resume a paused graph and capture the next interrupt if any."""
    try:
        async for chunk in graph.astream(
            {"decision": decision},
            config=config,
        ):
            if "__interrupt__" in chunk:
                interrupt_data = chunk["__interrupt__"][0].value
                _pending_approvals[thread_id] = interrupt_data
                break
    except Exception as e:
        _pending_approvals[thread_id] = {"error": str(e)}
