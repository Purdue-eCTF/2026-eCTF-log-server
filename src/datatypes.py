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

SUSStatus = Literal["idle", "started", "running", "completed", "failed", "timeout"]

BoardType = Literal["DEV", "ATTACK"]

SolveMethod = Literal["TESTS", "SUS"]


class Commit(BaseModel):
    hash: str
    name: str
    author: str
    runId: str


class SUSDesignReady(BaseModel):
    team_id: str
    design_path: str


class SUSUpdateFields(BaseModel):
    name: str
    status: SUSStatus
    started_at: Optional[int] = None
    completed_at: Optional[int] = None
    bugs_found: Optional[int] = None


class SUSDesignUpdate(BaseModel):
    team_id: str
    timestamp: int
    fields: list[SUSUpdateFields]


class SUSDesignFuzzLog(BaseModel):
    team_id: str
    hostBytes: str
    peerBytes: str
    stacktrace: str


class ActionResult(BaseModel):
    id: str
    status: ActionStatus
    commit: Commit
    start: int  # in seconds, set when action is created
    end: Optional[int]  # in seconds, set when action is in FAILED or SUCCESS state
    statusStart: int  # start time of the latest status, in seconds
    statusDurations: dict[ActionStatus, int]  # map from status to duration in seconds


class AutoAttackLog(BaseModel):
    log: str
    last_update: int


class SusStacktrace(BaseModel):
    hostBytes: str
    peerBytes: str
    stacktrace: str


class SusResult(BaseModel):
    lastUpdate: int
    designPath: str
    crashes: list[SusStacktrace]


class AttackResult(BaseModel):
    team: str
    start: int  # in seconds, set when attack is created
    lastUpdate: int
    susState: list[SUSUpdateFields]


class AttackData(BaseModel):
    workflow: Optional[AutoAttackLog]
    remote: Optional[AutoAttackLog]
    sus: Optional[SusResult]


# class for received data
class ActionUpdate(BaseModel):
    status: ActionStatus
    commit: Commit
    start: int  # in seconds, set when action is created


class AttackUpdate(BaseModel):
    team: str


class SolveResult(BaseModel):
    team: str
    challengeId: int
    method: SolveMethod
    flag: str


class ActionData(BaseModel):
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


# api routes


class APIActionPageResponse(BaseModel):
    data: List[ActionResult]
    page: int
    totalPages: int


class APIActionStreamResponse(BaseModel):
    data: List[ActionResult]


class APIAttackPageResponse(BaseModel):
    data: List[AttackResult]
    page: int
    totalPages: int


class APIAttackStreamResponse(BaseModel):
    data: List[AttackResult]


# sse routes

# /sse/db


class DBState(BaseModel):
    actions: List[ActionResult]
    attacks: List[AttackResult]
    boards: BoardQueueStatus
    solves: List[SolveResult]
    stats: DBStats


class SSEInitialStateResponse(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: DBState


class SSEAttackUpdateResponse(BaseModel):
    type: Literal["ATTACK_UPDATE"] = "ATTACK_UPDATE"
    data: List[AttackResult]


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
    | SSEAttackUpdateResponse
    | SSEActionUpdateResponse
    | SSEBoardUpdateResponse
    | SSEStatsUpdateResponse
)

# /sse/actions/data


class SSEActionInitialState(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: ActionData


class SSEActionLogData(BaseModel):
    type: Literal["BUILD", "TEST"]
    data: bytes


class SSEActionUpdateLogs(BaseModel):
    type: Literal["UPDATE"] = "UPDATE"
    data: SSEActionLogData


type SSEActionResponse = SSEActionInitialState | SSEActionUpdateLogs

# /sse/attacks/data


class SSEAttackInitialState(BaseModel):
    type: Literal["INITIAL_STATE"] = "INITIAL_STATE"
    data: AttackData


class SSEAttackUpdateWorkflowLog(BaseModel):
    type: Literal["WORKFLOW_LOG"] = "WORKFLOW_LOG"
    data: bytes


class SSEAttackUpdateRemoteLog(BaseModel):
    type: Literal["REMOTE_LOG"] = "REMOTE_LOG"
    data: bytes


class SSEAttackSUSReady(BaseModel):
    type: Literal["SUS_READY"] = "SUS_READY"
    data: SusResult


class SusUpdateResult(BaseModel):
    lastUpdate: int
    state: list[SUSUpdateFields]


class SSEAttackSUSUpdate(BaseModel):
    type: Literal["SUS_UPDATE"] = "SUS_UPDATE"
    data: SusUpdateResult


class SSEAttackSUSCrashlog(BaseModel):
    type: Literal["SUS_CRASHLOG"] = "SUS_CRASHLOG"
    data: SusStacktrace


type SSEAttackResponse = (
    SSEAttackInitialState
    | SSEAttackUpdateWorkflowLog
    | SSEAttackUpdateRemoteLog
    | SSEAttackSUSReady
    | SSEAttackSUSUpdate
    | SSEAttackSUSCrashlog
)
