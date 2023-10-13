#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time
import asyncio
from enum import Enum
import socket
from struct import unpack_from, pack
from select import select

import logging

from .DS_Handler import DS_Handler

from frcprotocols.common.base import TournamentLevel
from frcmock.common import CallbackProtocol

logger = logging.getLogger(__name__)

class FMS():
    def __init__(self, host, tcp_port, udp_port):
        self.logger = logger.getChild('FMS')
        self.host='0.0.0.0'
        self.tcp_port=tcp_port
        self.udp_port=udp_port

        self.tournament_level = TournamentLevel.MATCH_TEST
        self.remaining_time = 120
        self.ask_first = False
        self.match_num = 99
        self.play_num = 0

        self.timeout = 5

        self.connections = []
        self.stations = {}

    def start(self):
        self.logger.info(f'Starting Server at {self.host}:{self.tcp_port}')
        loop = asyncio.get_event_loop()
        loop.create_task(asyncio.start_server(self.new_ds, self.host, self.tcp_port, reuse_address=True, reuse_port=True))
        loop.create_task(self._start_udp_in_handler())
        loop.create_task(self.watchdog())

    def add_station(self, ds):
        self.logger.info(f'Closing previous TCP connection')
        if ds.teamnum in self.stations:
            self.stations[ds.teamnum].close()
        self.stations[ds.teamnum] = ds

    async def watchdog(self):
        watchdog_logger = self.logger.getChild('Watchdog')
        watchdog_logger.info('Started')
        while True:
            for ds in self.connections:
                if time.time() - ds.udp_last_received > self.timeout:
                    watchdog_logger.info(f'DS Timed Out: {ds.peer}')
                    ds.close()
                    self.connections.remove(ds)
            await asyncio.sleep(0.5)

    async def new_ds(self, reader, writer):
        peer = writer.get_extra_info('peername')
        self.logger.info(f'New TCP connection at {peer}')
        ds = DS_Handler(self, peer)
        self.connections.append(ds)

        t1 = asyncio.create_task(ds.tcp_handler(reader, writer))
        ds.task_udp_out = asyncio.create_task(ds.udp_out_handler())

        await asyncio.gather(t1, ds.task_udp_out, return_exceptions=True)

    async def _start_udp_in_handler(self):
        loop = asyncio.get_running_loop()
        self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackProtocol(lambda x: None, self.udp_in_handler), local_addr=(self.host, self.udp_port), reuse_port=True)

    def udp_in_handler(self, data, addr):
        for ds in self.connections:
            print(addr, ds.peer)
            if addr[0] == ds.peer[0]:
                ds.udp_in_handler(data)



