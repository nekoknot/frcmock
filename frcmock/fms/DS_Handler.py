#!/usr/bin/env python
# -*- coding: utf-8 -*-

from enum import Enum
import socket
import asyncio
from struct import pack, unpack_from
import time

import logging

from ..Common import TournamentLevel, AllianceStation
from ..TCP_Tags import Tag, TagStationInfo, TagChallengeQuestion

logger = logging.getLogger(__name__)

class DS_Handler():
    def __init__(self, fms, peer):
        self.peer = peer
        self.fms = fms
        self.logger = logger.getChild(f'DS_Handler({peer[0]}:{peer[1]})')

        self.logger.info('Initialized')

        self.alliance_station = AllianceStation.RED3
        self.station_sent = False

    async def tcp_send_tag(self, tag):
        d = bytes(tag)
        d = pack('>HB', len(d), tag.idnum) + d
        self.logger.info(f'TCP > {tag} | {d}')
        self.tcp_writer.write(d)
        await self.tcp_writer.drain()

    async def tcp_handler(self, reader, writer):
        self.tcp_reader = reader
        self.tcp_writer = writer
        while 1:
            data = await reader.readexactly(2)

            size = unpack_from('>H', data)[0]
            data = await reader.readexactly(size)

            tag = Tag.from_buffer(data)
            self.logger.info(f'TCP < {tag}')

            if not self.station_sent:
                d = TagStationInfo(self.alliance_station, 1)
                await self.tcp_send_tag(d)
                #await self.tcp_send_tag(TagChallengeQuestion(1500))
                self.station_sent = True

    async def udp_outgoing_handler(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.seqnum_outgoing = 0

        self.logger.info('UDP Outgoing Started')

        while True:
            self.seqnum_outgoing += 1
            d = pack('>HBBBBBHB', self.seqnum_outgoing, 0, 0, 0, self.alliance_station.value, self.fms.tournament_level.value, self.fms.match_num, self.fms.play_num)
            t = time.time()
            microseconds = int((t % 1) * 1000)
            ts = time.gmtime(t)
            d += pack('>IBBBBBB', microseconds, ts.tm_sec, ts.tm_min, ts.tm_hour, ts.tm_mday, ts.tm_mon - 1, ts.tm_year - 1900)
            d += pack('>H', self.fms.remaining_time)

            port = 1120 if self.fms.ask_first else 1121
            sock.sendto(d, (self.peer[0], port))

            await asyncio.sleep(0.5)

