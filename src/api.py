from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyCookie

from .config import AUTH_TOKEN
from .types import *

app = FastAPI()

cookie_scheme = APIKeyCookie(name="auth")

# api routes


@app.middleware("http")
async def verify_auth(request: Request, call_next):
    auth_token = request.cookies.get("auth")
    if not auth_token:
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    if auth_token != AUTH_TOKEN:
        return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    response = await call_next(request)
    return response


@app.get("/api/jobs/page")
def get_jobs_page(page: int = 1, query: str = "") -> APIPageResponse:
    """
    /api/jobs/page: fetch a page of jobs
    query parameters:
    - page: number (defaults to 1) or id: string (get job by id, returns the page containing the job)
    - query: string (search query)
    """
    ...


@app.get("/api/jobs/stream")
def get_stream(id: str) -> APIJobStreamResponse:
    """
    /api/jobs/stream: fetch more jobs after a given id
    query parameters:
    - id: string
    """
    ...


# sse routes, check https://github.com/sysid/sse-starlette


@app.get("/sse/db")
def stream_db():
    """
    /sse/db: stream database updates
    view possible messages in types.py
    """
    ...


@app.get("/sse/logs")
def stream_logs(id: str):
    """
    /sse/logs: stream log updates for a given job
    query parameters:
    - id: string
    view possible messages in types.py
    """
    ...
