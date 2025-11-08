#!/usr/bin/env python

import asyncio
from enum import Enum


class Callbacker:
    def __init__(self, /, allow_unknown: bool = False, **kwargs: dict[str, object]) -> None:
        self._allow_unknown = allow_unknown
        self._callbacks = kwargs

    def __getattr__(self, name: str) -> object:
        if name in self._callbacks:
            return self._callbacks[name]
        elif self._allow_unknown and not name.startswith('_'):
            return lambda *args, **kwargs: None
        return super().__getattribute__(name)


class CallbackerProtocol(Callbacker, asyncio.BaseProtocol):
    pass


class ConnectionState(Enum):
    DISCONNECTED = 0
    CONNECTING = 1
    CONNECTED = 2


class PacketSelect(Enum):
    TCP_SENT = 0
    TCP_RECV = 1
    UDP_SENT = 2
    UDP_RECV = 3
