from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sse_starlette import EventSourceResponse

from .config import AUTH_TOKEN
from .datatypes import APIJobStreamResponse, APIPageResponse
from .db import get_jobs_after_id, get_paginated_jobs, init_db, list_db
from .listener import listen_zmq
from .sse import subscribe_db, subscribe_logs


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init db
    await init_db()
    await list_db()
    listen_zmq()
    yield
    # close db


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def verify_auth(request: Request, call_next):
    auth_token = request.cookies.get("auth")
    if not auth_token:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    if auth_token != AUTH_TOKEN:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    response = await call_next(request)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# api routes

PAGE_SIZE = 10


# TODO
@app.get("/api/jobs/page")
async def get_jobs_page(page: int = 1, query: str = ""):
    """
    /api/jobs/page: fetch a page of jobs, returns APIPageResponse
    query parameters:
    - page: number (defaults to 1) or id: string (get job by id, returns the page containing the job)
    - query: string (search query)
    """
    [jobs, page, totalPages] = await get_paginated_jobs(limit=PAGE_SIZE, filter=query)
    resp = APIPageResponse(
        jobs=jobs,
        page=page,
        totalPages=totalPages,
    )
    # fetch jobs from db with search query
    return JSONResponse(content=resp.model_dump())


# TODO
@app.get("/api/jobs/stream")
async def get_stream(id: str):
    """
    /api/jobs/stream: fetch more jobs after a given id, returns APIJobStreamResponse
    query parameters:
    - id: string
    """
    try:
        jobs = await get_jobs_after_id(id)
    except Exception:
        return JSONResponse(status_code=400, content={"error": f"No job {id} found"})
    resp = APIJobStreamResponse(jobs=jobs)
    # fetch jobs from db after given id sorted by start time
    return JSONResponse(content=resp.model_dump())


# sse routes


@app.get("/sse/db")
def stream_db(request: Request):
    """
    /sse/db: stream database updates
    """
    return EventSourceResponse(subscribe_db(request))


@app.get("/sse/logs")
def stream_logs(request: Request, id: str):
    """
    /sse/logs: stream log updates for a given job
    query parameters:
    - id: string
    """
    return EventSourceResponse(subscribe_logs(request, id))
