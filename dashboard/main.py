import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from data.scrapin import ScrapInClient

app = FastAPI()
templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "profile": None, "error": None, "url": ""})


@app.post("/profile", response_class=HTMLResponse)
async def fetch_profile(request: Request, linkedin_url: str = Form(...)):
    client = ScrapInClient()
    profile = None
    error = None
    try:
        profile = await client.get_profile(linkedin_url)
    except Exception as e:
        error = str(e)
    return templates.TemplateResponse(
        "index.html",
        {"request": request, "profile": profile, "error": error, "url": linkedin_url},
    )
