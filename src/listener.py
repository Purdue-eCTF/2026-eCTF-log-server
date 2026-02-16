import asyncio

import zmq.asyncio
from msgspec import json

from .config import (
    BUILD_LOG_PORT,
    BUILD_STATUS_PORT,
    LISTEN_TOKEN,
    PROVISION_STATUS_PORT,
    TEST_LOG_PORT,
)
from .datatypes import BoardQueueStatus, BuildStatusUpdateReq
from .db import (
    append_action_logs,
    append_attack_logs,
    update_action_statuses,
    update_provision_status,
)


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
            # probably an attack log
            await append_attack_logs(id, message)
            continue
        await append_action_logs(id, message, type="TEST")


# TODO: add flag submission endpoint, listen for attacks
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

    asyncio.create_task(listen_build_status(build_status))
    asyncio.create_task(listen_build_log(build_log))
    asyncio.create_task(listen_test_log(test_log))
    asyncio.create_task(listen_provision_status(provision_status))
