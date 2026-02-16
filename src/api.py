from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sse_starlette import EventSourceResponse

from .config import AUTH_TOKEN
from .datatypes import APIActionStreamResponse, APIPageResponse
from .db import get_actions_after_id, get_paginated_actions, init_db
from .listener import listen_zmq
from .sse import subscribe_db, subscribe_logs


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init db
    await init_db()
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


@app.get("/api/actions/page")
async def get_actions_paginated(page: int = 1, query: str = ""):
    """
    /api/actions/page: fetch a page of actions, returns APIPageResponse
    query parameters:
    - page: number (defaults to 1) or id: string (get action by id, returns the page containing the action)
    - query: string (search query)
    """
    [actions, page, totalPages] = await get_paginated_actions(
        page_size=PAGE_SIZE, page=page, filter=query
    )
    resp = APIPageResponse(
        actions=actions,
        page=page,
        totalPages=totalPages,
    )
    return JSONResponse(content=resp.model_dump())


@app.get("/api/actions/stream")
async def get_actions_streamed(id: str):
    """
    /api/actions/stream: fetch more actions after a given id, returns APIActionStreamResponse
    query parameters:
    - id: string
    """
    try:
        actions = await get_actions_after_id(id)
    except Exception:
        return JSONResponse(status_code=400, content={"error": f"No action {id} found"})
    resp = APIActionStreamResponse(actions=actions)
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
    /sse/logs: stream log updates for a given action
    query parameters:
    - id: string
    """
    return EventSourceResponse(subscribe_logs(request, id))
