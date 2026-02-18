from contextlib import asynccontextmanager
from typing import Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sse_starlette import EventSourceResponse

from .config import AUTH_TOKEN
from .datatypes import (
    APIActionPageResponse,
    APIActionStreamResponse,
    APIAttackPageResponse,
    APIAttackStreamResponse,
)
from .db import (
    get_actions_after_id,
    get_attacks_after_id,
    get_paginated_actions,
    get_paginated_attacks,
)
from .listener import listen_zmq
from .sse import subscribe_action, subscribe_attack, subscribe_db
from .unlock import unlock_board

ip_log = open("log/ip.txt", "a")


@asynccontextmanager
async def lifespan(app: FastAPI):
    listen_zmq()
    yield
    # close db


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def verify_auth(request: Request, call_next):
    auth_token = request.cookies.get("auth")
    client_addr = (
        f"{request.client.host}:{request.client.port}" if request.client else "unknown"
    )

    if not auth_token:
        ip_log.write(f"{client_addr} - {request.method} {request.url} 401\n")
        ip_log.flush()
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    if auth_token != AUTH_TOKEN:
        ip_log.write(f"{client_addr} - {request.method} {request.url} 401\n")
        ip_log.flush()
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    response = await call_next(request)

    if "status_code" in response.__dict__:
        ip_log.write(
            f"{client_addr} - {request.method} {request.url} {response.status_code}\n"
        )
    else:
        ip_log.write(f"{client_addr} - {request.method} {request.url} 200\n")
    ip_log.flush()
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# api routes


@app.get("/api/unlock")
async def unlock(board: str):
    unlock_board(board)
    return JSONResponse(content={"status": "success"})


PAGE_SIZE = 10


@app.get("/api/actions/page")
async def get_actions_paginated(page: int = 1, query: str = "", id: str | None = None):
    [actions, page, totalPages] = await get_paginated_actions(
        page_size=PAGE_SIZE, page=page, filter=query, id=id
    )
    resp = APIActionPageResponse(
        data=actions,
        page=page,
        totalPages=totalPages,
    )
    return JSONResponse(content=resp.model_dump())


@app.get("/api/actions/stream")
async def get_actions_streamed(id: str):
    try:
        actions = await get_actions_after_id(id)
    except Exception:
        return JSONResponse(status_code=400, content={"error": f"No action {id} found"})
    resp = APIActionStreamResponse(data=actions)
    return JSONResponse(content=resp.model_dump())


@app.get("/api/attacks/page")
async def get_attacks_paginated(page: int = 1, query: str = "", id: str | None = None):
    [attacks, page, totalPages] = await get_paginated_attacks(
        page_size=PAGE_SIZE, page=page, filter=query, id=id
    )
    resp = APIAttackPageResponse(
        data=attacks,
        page=page,
        totalPages=totalPages,
    )
    return JSONResponse(content=resp.model_dump())


@app.get("/api/attacks/stream")
async def get_attacks_streamed(id: str):
    try:
        attacks = await get_attacks_after_id(id)
    except Exception:
        return JSONResponse(status_code=400, content={"error": f"No attack {id} found"})
    resp = APIAttackStreamResponse(data=attacks)
    return JSONResponse(content=resp.model_dump())


# sse routes


@app.get("/sse/updates")
def stream_db(request: Request):
    """
    /sse/db: stream database updates
    """
    return EventSourceResponse(subscribe_db(request))


@app.get("/sse/actions/{id}")
def stream_action_data(request: Request, id: str):
    """
    /sse/actions/data: stream log updates for a given action
    query parameters:
    - id: string
    """
    return EventSourceResponse(subscribe_action(request, id))


@app.get("/sse/attacks/{id}")
def stream_attack_data(request: Request, id: str):
    """
    /sse/attacks/data: stream log updates for a given attack
    query parameters:
    - id: string
    """
    return EventSourceResponse(subscribe_attack(request, id))
