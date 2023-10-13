#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio


class CallbackProtocol(asyncio.BaseProtocol):
    def __init__(self, connection_cb, received_cb):
        self.connection_cb = connection_cb
        self.received_cb = received_cb

    def connection_made(self, transport):
        self.connection_cb(transport)

    def datagram_received(self, data, addr):
        self.received_cb(data, addr)

