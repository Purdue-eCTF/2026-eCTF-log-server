import asyncio

import zmq.asyncio
from msgspec import json

from .config import (
    ATTACK_LOG_PORT,
    ATTACK_PUSH_PORT,
    BUILD_LOG_PORT,
    BUILD_STATUS_PORT,
    FLAG_SUBMIT_PORT,
    LISTEN_TOKEN,
    PROVISION_STATUS_PORT,
    SUS_PORT,
    TEST_LOG_PORT,
)
from .datatypes import (
    AttackUpdate,
    BoardQueueStatus,
    BuildStatusUpdateReq,
    SolveResult,
    SUSDesignFuzzLog,
    SUSDesignReady,
    SUSDesignUpdate,
)
from .db import (
    append_action_logs,
    append_attack_logs,
    insert_sus_stacktrace,
    push_attack,
    update_action_statuses,
    update_provision_status,
    update_solve,
    update_sus,
    update_sus_design_ready,
)


async def listen_attack_push(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"ATTACK-PUSH: Listening on {ATTACK_PUSH_PORT}")
    while True:
        message = await socket.recv()
        try:
            attack: AttackUpdate = AttackUpdate.model_validate(decoder.decode(message))
            print(f"ATTACK-PUSH: {attack}")
            await push_attack(attack)
        except Exception as e:
            print(f"Error processing attack push update: {e}")


async def listen_flag_submit(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"FLAG-SUBMIT: Listening on {FLAG_SUBMIT_PORT}")
    while True:
        message = await socket.recv()
        try:
            solve: SolveResult = SolveResult.model_validate(decoder.decode(message))
            print(f"FLAG-SUBMIT: {solve}")
            await update_solve(solve)
        except Exception as e:
            print(f"Error processing flag submit update: {e}")


async def listen_provision_status(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"PROVISION-STATUS: Listening on {PROVISION_STATUS_PORT}")
    while True:
        message = await socket.recv()
        try:
            status: BoardQueueStatus = BoardQueueStatus.model_validate(
                decoder.decode(message)
            )
            print(f"PROVISION-STATUS: {status}")
            update_provision_status(status)
        except Exception as e:
            print(f"Error processing provision status update: {e}")


async def listen_build_status(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"BUILD-STATUS: Listening on {BUILD_STATUS_PORT}")
    while True:
        message = await socket.recv()
        try:
            status: BuildStatusUpdateReq = BuildStatusUpdateReq.model_validate(
                decoder.decode(message)
            )
            print(f"BUILD-STATUS: {status}")
            await update_action_statuses(status.active + status.queue)
        except Exception as e:
            print(f"Error processing build status update: {e}")


async def listen_build_log(socket: zmq.asyncio.Socket):
    print(f"BUILD-LOG: Listening on {BUILD_LOG_PORT}")
    while True:
        [id, message] = await socket.recv_multipart()
        id = id.decode()
        if id.endswith("-build"):
            id = id[:-6]
        else:
            print(f"BUILD-LOG: Unknown action id: {id}")
            continue
        print(f"BUILD-LOG: {id}: {message.decode(errors='replace')}")
        await append_action_logs(id, message, type="BUILD")


async def listen_test_log(socket: zmq.asyncio.Socket):
    print(f"TEST-LOG: Listening on {TEST_LOG_PORT}")
    while True:
        [id, message] = await socket.recv_multipart()
        id = id.decode()
        if id.endswith("-test"):
            id = id[:-5]
        else:
            print(f"TEST-LOG: Unknown action id: {id}")
            continue
        print(f"TEST-LOG: {id}: {message.decode(errors='replace')}")
        try:
            _ = int(id)
        except ValueError:
            print(f"TEST-LOG: Invalid action id: {id}")
            continue
        await append_action_logs(id, message, type="TEST")


async def listen_attack_log(socket: zmq.asyncio.Socket):
    print(f"ATTACK-LOG: Listening on {ATTACK_LOG_PORT}")
    while True:
        [id, message] = await socket.recv_multipart()
        id = id.decode()
        log_type = None
        if id.endswith("-workflow"):
            log_type = "WORKFLOW"
            id = id[:-9]
        elif id.endswith("-remote"):
            log_type = "REMOTE"
            id = id[:-7]
        else:
            print(f"ATTACK-LOG: Unknown team name: {id}")
            continue
        print(f"ATTACK-LOG: {id}: {message.decode(errors='replace')}")
        await append_attack_logs(id, message, log_type)


async def listen_sus(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"SUS: Listening on {SUS_PORT}")
    while True:
        [msg_type, message] = await socket.recv_multipart()
        msg_type = msg_type.decode()
        try:
            data = decoder.decode(message)
            print(f"SUS: {data}")
            match msg_type:
                case "design.ready":
                    await update_sus_design_ready(SUSDesignReady.model_validate(data))
                    break
                case "design.update":
                    await update_sus(SUSDesignUpdate.model_validate(data))
                    break
                case "design.fuzzlog":
                    await insert_sus_stacktrace(SUSDesignFuzzLog.model_validate(data))
                    break
                case _:
                    print(f"Unknown SUS message type: {msg_type}")
        except Exception as e:
            print(f"Error processing SUS update: {e}")


def listen_zmq():
    ctx = zmq.asyncio.Context()

    def create_socket(port, ip, auth=True):
        sock = ctx.socket(zmq.SUB)
        sock.setsockopt_string(zmq.SUBSCRIBE, "")  # listen for all
        if auth:
            sock.setsockopt_string(zmq.PLAIN_USERNAME, "user")
            sock.setsockopt_string(zmq.PLAIN_PASSWORD, LISTEN_TOKEN)
        sock.connect(f"tcp://{ip}:{port}")
        return sock

    build_status = create_socket(BUILD_STATUS_PORT, ip="build_server")
    build_log = create_socket(BUILD_LOG_PORT, ip="build_server")
    test_log = create_socket(TEST_LOG_PORT, ip="provision_server")
    provision_status = create_socket(PROVISION_STATUS_PORT, ip="provision_server")
    # attack_log = create_socket(ATTACK_LOG_PORT, ip="attack_server", auth=False)
    # sus_status = create_socket(SUS_PORT, ip="sus_server", auth=False)
    # attack_status = create_socket(ATTACK_PUSH_PORT, ip="scrape_bot", auth=False)

    flag_status = create_socket(FLAG_SUBMIT_PORT, ip="scrape_bot", auth=False)

    # test endpoints for now
    attack_log = create_socket(ATTACK_LOG_PORT, ip="test_src", auth=False)
    sus_status = create_socket(SUS_PORT, ip="test_src", auth=False)
    attack_status = create_socket(ATTACK_PUSH_PORT, ip="test_src", auth=False)

    asyncio.create_task(listen_build_status(build_status))
    asyncio.create_task(listen_build_log(build_log))
    asyncio.create_task(listen_test_log(test_log))
    asyncio.create_task(listen_provision_status(provision_status))
    asyncio.create_task(listen_attack_log(attack_log))
    asyncio.create_task(listen_sus(sus_status))
    asyncio.create_task(listen_attack_push(attack_status))
    asyncio.create_task(listen_flag_submit(flag_status))
