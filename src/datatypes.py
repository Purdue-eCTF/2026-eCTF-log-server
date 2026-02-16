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
    start: int  # in seconds, set when action is created
    end: Optional[int]  # in seconds, set when action is in FAILED or SUCCESS state
    statusStart: int  # start time of the latest status, in seconds
    statusDurations: dict[ActionStatus, int]  # map from status to duration in seconds


class AttackResult(BaseModel):
    team_id: str
    start_time: int
    end_time: Optional[int]
    log: str


# class for received data
class ActionUpdate(BaseModel):
    runId: str
    status: ActionStatus
    commit: Commit
    start: int  # in seconds, set when action is created


class AttackUpdate(BaseModel):
    team_id: str


class LogData(BaseModel):
    buildLog: Optional[str]
    testLog: Optional[str]


class BuildStatusUpdateReq(BaseModel):
    active: List[ActionUpdate] = Field(default_factory=list)
    queue: List[ActionUpdate] = Field(default_factory=list)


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
    totalActions: int
    totalAttacks: int
    autoSolveMap: dict[str, SolveMethod]


# api routes


class APIPageResponse(BaseModel):
    actions: List[ActionResult]
    page: int
    totalPages: int


class APIActionStreamResponse(BaseModel):
    actions: List[ActionResult]


# sse routes

# /sse/db


class DBState(BaseModel):
    actions: List[ActionResult]
    boards: BoardQueueStatus
    stats: DBStats


class SSEInitialStateResponse(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: DBState


class SSEActionUpdateResponse(BaseModel):
    type: Literal["ACTION_UPDATE"] = "ACTION_UPDATE"
    data: List[ActionResult]


class SSEBoardUpdateResponse(BaseModel):
    type: Literal["BOARD_UPDATE"] = "BOARD_UPDATE"
    data: BoardQueueStatus


class SSEStatsUpdateResponse(BaseModel):
    type: Literal["STATS_UPDATE"] = "STATS_UPDATE"
    data: DBStats


type SSEDBResponse = (
    SSEInitialStateResponse
    | SSEActionUpdateResponse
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
