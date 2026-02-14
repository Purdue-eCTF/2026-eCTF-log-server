import asyncio

import zmq.asyncio
from msgspec import json

from .config import (
    BUILD_LOG_PORT,
    BUILD_STATUS_PORT,
    LISTEN_IP,
    LISTEN_TOKEN,
    PROVISION_STATUS_PORT,
    TEST_LOG_PORT,
)
from .datatypes import BoardQueueStatus, BuildStatusUpdateReq


async def listen_provision_status(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"PROVISION-STATUS: Listening on {PROVISION_STATUS_PORT}")
    while True:
        message = await socket.recv()
        # currently this type is wrong until we fix it on provision server
        status: BoardQueueStatus = decoder.decode(message)
        print(f"PROVISION-STATUS: {status}")


async def listen_build_status(socket: zmq.asyncio.Socket):
    decoder = json.Decoder()
    print(f"BUILD-STATUS: Listening on {BUILD_STATUS_PORT}")
    while True:
        message = await socket.recv()
        status: BuildStatusUpdateReq = decoder.decode(message)
        print(f"BUILD-STATUS: {status}")


async def listen_build_log(socket: zmq.asyncio.Socket):
    print(f"BUILD-LOG: Listening on {BUILD_LOG_PORT}")
    while True:
        [id, message] = await socket.recv_multipart()
        id = id.decode()
        if id.endswith("-build"):
            id = id[:-6]
        else:
            print(f"BUILD-LOG: Unknown job id: {id}")
            continue
        # add to db, append newline
        print(f"BUILD-LOG: {id}: {message.decode(errors='replace')}")


async def listen_test_log(socket: zmq.asyncio.Socket):
    print(f"TEST-LOG: Listening on {TEST_LOG_PORT}")
    while True:
        [id, message] = await socket.recv_multipart()
        id = id.decode()
        if id.endswith("-test"):
            id = id[:-5]
        else:
            print(f"TEST-LOG: Unknown job id: {id}")
            continue
        # add to db, append newline
        print(f"TEST-LOG: {id}: {message.decode(errors='replace')}")


def listen_zmq():
    ctx = zmq.asyncio.Context()

    def create_socket(port, ip=LISTEN_IP, auth=True):
        sock = ctx.socket(zmq.SUB)
        sock.setsockopt_string(zmq.SUBSCRIBE, "")  # listen for all
        if auth:
            sock.setsockopt_string(zmq.PLAIN_USERNAME, "user")
            sock.setsockopt_string(zmq.PLAIN_PASSWORD, LISTEN_TOKEN)
        sock.connect(f"tcp://{ip}:{port}")
        return sock

    build_status = create_socket(BUILD_STATUS_PORT, ip="build_server")
    build_log = create_socket(BUILD_LOG_PORT)
    test_log = create_socket(TEST_LOG_PORT)
    provision_status = create_socket(PROVISION_STATUS_PORT, ip="provision_server")

    asyncio.create_task(listen_build_status(build_status))
    asyncio.create_task(listen_build_log(build_log))
    asyncio.create_task(listen_test_log(test_log))
    asyncio.create_task(listen_provision_status(provision_status))
