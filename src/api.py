import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sse_starlette import EventSourceResponse

from .config import AUTH_TOKEN
from .datatypes import *
from .listener import listen_zmq
from .sse import push_db_message, subscribe_db, subscribe_logs


# todo: remove
async def test_stream():
    while True:
        push_db_message(
            SSEInitialStateResponse(
                data=DBState(
                    jobs=[],
                    boards=BoardQueueStatus(
                        queue=[],
                        boards=[],
                    ),
                    stats=DBStats(totalJobs=0, autoSolveMap={}),
                )
            )
        )
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # init db
    listen_zmq()
    yield
    # close db


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def verify_auth(request: Request, call_next):
    auth_token = request.cookies.get("auth")
    if not auth_token:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    if auth_token != AUTH_TOKEN:
        return JSONResponse(status_code=401, content={"error": "Unauthorized"})
    response = await call_next(request)
    return response


# api routes


@app.get("/api/jobs/page")
def get_jobs_page(page: int = 1, query: str = ""):
    """
    /api/jobs/page: fetch a page of jobs, returns APIPageResponse
    query parameters:
    - page: number (defaults to 1) or id: string (get job by id, returns the page containing the job)
    - query: string (search query)
    """
    ...


@app.get("/api/jobs/stream")
def get_stream(id: str):
    """
    /api/jobs/stream: fetch more jobs after a given id, returns APIJobStreamResponse
    query parameters:
    - id: string
    """
    ...


# sse routes, check https://github.com/sysid/sse-starlette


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
