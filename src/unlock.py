from typing import Self, Union

import msgspec
import zmq.asyncio

from config import LISTEN_TOKEN, PROVISION_CONTROL_PORT


class BaseMessage(msgspec.Struct, tag=True):
    def serialize_message(self) -> bytes:
        return msgspec.msgpack.encode(self)

    @classmethod
    def deserialize_message(cls, message_data: bytes) -> Self:
        return msgspec.msgpack.decode(
            message_data,
            type=Union[tuple(cls.__subclasses__())],  # noqa: UP007
        )


class ControlRequest(BaseMessage):
    """sent by client and pi to control server"""


class UnlockBoard(ControlRequest):
    name: str


def unlock_board(board: str):
    print(f"Unlocking board {board}")
    context = zmq.asyncio.Context()
    control_sock = context.socket(zmq.DEALER)
    control_sock.setsockopt_string(zmq.PLAIN_USERNAME, "user")
    control_sock.setsockopt_string(zmq.PLAIN_PASSWORD, LISTEN_TOKEN)
    control_sock.setsockopt_string(zmq.IDENTITY, "log_server")
    control_sock.connect(f"tcp://provision_server:{PROVISION_CONTROL_PORT}")
    control_sock.send(UnlockBoard(name=board).serialize_message())
