#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio
import logging
import socket
from struct import unpack_from

logger = logging.getLogger(__name__)

class UDPProtocol(asyncio.BaseProtocol):
    def __init__(self, dashboard):
        self.dashboard = dashboard

    def connection_made(self, transport):
        self.dashboard.logger.info('UDP Incoming Started')
        self.transport = transport

    def datagram_received(self, data, addr):
        seqnum = unpack_from('<H', data)[0]
        data = data[2:]
        self.dashboard.logger.info(f'UDP < {seqnum} | {data}')


class Dashboard():
    def __init__(self, host='0.0.0.0', port=1166):
        self.logger = logger.getChild('Dashboard')
        self.host = host
        self.port = port

    def start(self):
        self.logger.info('Starting Dashboard')
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self.host, self.port))
        loop = asyncio.get_event_loop()
        loop.create_task(self.udp_status_handler())

    async def udp_status_handler(self):
        loop = asyncio.get_running_loop()
        transport, protocol = await loop.create_datagram_endpoint(lambda: UDPProtocol(self), local_addr=(self.host, self.port), reuse_port=True)


