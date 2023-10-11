#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio
from enum import Enum
import socket
from struct import unpack_from, pack
from select import select

import logging

from .DS_Handler import DS_Handler
from ..Common import TournamentLevel

logger = logging.getLogger(__name__)

class FMS():
    def __init__(self, host, port):
        self.logger = logger.getChild('FMS')
        self.host='0.0.0.0'
        self.port=41750

        self.tournament_level = TournamentLevel.MATCH_TEST
        self.remaining_time = 120
        self.ask_first = False
        self.match_num = 99
        self.play_num = 0

    def start(self):
        self.logger.info(f'Starting Server at {self.host}:{self.port}')
        loop = asyncio.get_event_loop()
        loop.create_task(asyncio.start_server(self.new_ds, self.host, self.port, reuse_address=True, reuse_port=True))

    async def new_ds(self, reader, writer):
        peer = writer.get_extra_info('peername')
        self.logger.info(f'New TCP connection at {peer}')
        ds = DS_Handler(self, peer)

        t1 = asyncio.create_task(ds.tcp_handler(reader, writer))
        t2 = asyncio.create_task(ds.udp_outgoing_handler())

        await asyncio.gather(t1, t2)


