from pydantic import BaseModel, Field
from typing_extensions import List, Literal, Optional

ActionStatus = Literal[
    "SUCCESS",
    "BUILDING",
    "TESTING",
    "BUILD_PENDING",
    "TEST_PENDING",
    "BUILD_FAILED",
    "TEST_FAILED",
]

BoardType = Literal["DEV", "ATTACK"]

SolveMethod = Literal["TESTS", "SUS"]


class Commit(BaseModel):  # pydantic enforcement
    hash: str
    name: str
    author: str
    runId: str


class ActionResult(BaseModel):
    id: str
    status: ActionStatus
    commit: Commit
    start: int  # in seconds, set when job is created
    end: Optional[int]  # in seconds, set when job is in FAILED or SUCCESS state
    statusStart: int  # start time of the latest status, in seconds
    statusDurations: dict[ActionStatus, int]  # map from status to duration in seconds


# class for received data
class ActionResultRecv(BaseModel):
    runId: str
    status: ActionStatus
    commit: Commit
    start: int  # in seconds, set when job is created


class DevAction(ActionResult):
    type: Literal["DEV"]
    commit: Commit


class AttackAction(ActionResult):
    type: Literal["ATTACK"]
    autoSolveMap: dict[str, SolveMethod]  # map from challenge ids to solve method


type Action = DevAction | AttackAction


class LogData(BaseModel):
    buildLog: Optional[str]
    testLog: Optional[str]


class BuildStatusUpdateReq(BaseModel):
    active: List[ActionResultRecv] = Field(default_factory=list)
    queue: List[ActionResultRecv] = Field(default_factory=list)


class BoardStatus(BaseModel):
    name: str
    type: BoardType
    user: Optional[str]
    online: bool


class BoardQueue(BaseModel):
    name: str
    start: int  # start queue time in seconds


class BoardQueueStatus(BaseModel):
    boards: List[BoardStatus] = Field(default_factory=list)
    queue: List[BoardQueue] = Field(default_factory=list)


class DBStats(BaseModel):
    totalJobs: int
    autoSolveMap: dict[str, SolveMethod]


# api routes


class APIPageResponse(BaseModel):
    jobs: List[ActionResult]
    page: int
    totalPages: int


class APIJobStreamResponse(BaseModel):
    jobs: List[ActionResult]


# sse routes

# /sse/db


class DBState(BaseModel):
    jobs: List[ActionResult]
    boards: BoardQueueStatus
    stats: DBStats


class SSEInitialStateResponse(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: DBState


class SSEJobUpdateResponse(BaseModel):
    type: Literal["JOB_UPDATE"] = "JOB_UPDATE"
    data: List[ActionResult]


class SSEBoardUpdateResponse(BaseModel):
    type: Literal["BOARD_UPDATE"] = "BOARD_UPDATE"
    data: BoardQueueStatus


class SSEStatsUpdateResponse(BaseModel):
    type: Literal["STATS_UPDATE"] = "STATS_UPDATE"
    data: DBStats


type SSEDBReponse = (
    SSEInitialStateResponse
    | SSEJobUpdateResponse
    | SSEBoardUpdateResponse
    | SSEStatsUpdateResponse
)

# /sse/logs


class SSELogInitialStateResponse(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: LogData


class SSELogUpdateData(BaseModel):
    type: Literal["BUILD", "TEST"]
    data: bytes


class SSELogUpdateResponse(BaseModel):
    type: Literal["UPDATE"] = "UPDATE"
    data: SSELogUpdateData


type SSELogsResponse = SSELogInitialStateResponse | SSELogUpdateResponse
