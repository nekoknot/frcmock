#!/usr/bin/env python
# -*- coding: utf-8 -*-

from enum import Enum
import socket
import asyncio
from struct import pack, unpack_from
import time
from datetime import datetime

import logging

#from ..TCP_Tags import Tag, TagStationInfo, TagChallengeQuestion

#from .common import CallbackProtocol
from frcprotocols.common.base import TournamentLevel, AllianceStation
from frcprotocols.common.tags import Tag
import frcprotocols.ds_to_fms as ds_to_fms
import frcprotocols.fms_to_ds as fms_to_ds
from frcprotocols.ds_to_fms import DStoFMS_TCP, DStoFMS_UDP
from frcprotocols.fms_to_ds import FMStoDS_TCP, FMStoDS_UDP, StationStatus

from typing import Optional
from asyncio import Task

logger = logging.getLogger(__name__)

class DS_Handler():
    def __init__(self, fms, peer):
        self.peer = peer
        self.fms = fms
        self.logger = logger.getChild(f'DS_Handler({peer[0]}:{peer[1]})')

        self.task_udp_out: Optional[Task] = None
        self.udp_last_received = time.time()

        self.logger.info('Initialized')

        self.station = AllianceStation(3)
        self.station_status = StationStatus.GOOD

        self.station_sent = False
        self.teamnum: Optional[int] = None

        self.closing = False

    def close(self):
        self.tcp_writer.close()
        self.closing = True

    async def tcp_send_tag(self, tag: Tag):
        d = bytes(tag)
        self.logger.info(f'TCP > {repr(tag)} | {d}')
        self.tcp_writer.write(d)
        await self.tcp_writer.drain()

    async def tcp_handler(self, reader, writer):
        self.tcp_reader = reader
        self.tcp_writer = writer
        tcp_logger = self.logger.getChild('TCP')
        tcp_logger.info(f'Handler Started')

        try:
            while not (self.closing or self.tcp_writer.is_closing()):
                data = await reader.readexactly(2)

                size = unpack_from('>H', data)[0]
                rest = await reader.readexactly(size)

                data += rest

                try:
                    tag = ds_to_fms.DStoFMS_TCPTag.from_bytes(data, truncate=True)
                except ValueError as e:
                    tcp_logger.info(f'< Parse Error: {e}')
                    tag = None
                tcp_logger.info(f'TCP < {tag} |{data.hex()}|')# | {data}')

                if isinstance(tag, ds_to_fms.TCPTag_TeamNumber):
                    self.teamnum = tag.number
                    self.fms.add_station(self)

                if not self.station_sent:
                    d = fms_to_ds.TCPTag_StationInfo(self.station, self.station_status)
                    await self.tcp_send_tag(d)
                    self.station_sent = True
        except Exception as e:
            tcp_logger.info(f'TCP Handler Error: {e}')

        tcp_logger.info(f'TCP Handler Stopped')

    def udp_in_handler(self, data):
        if not data:
            return
        self.udp_last_received = time.time()
        udp_logger = self.logger.getChild('UDP')
        pkt = None
        try:
            pkt = DStoFMS_UDP.from_bytes(data)
        except ValueError as e:
            udp_logger.info(f'< Parse Error: {e}')
        udp_logger.info(f'< {pkt} | {data.hex()}')

    async def udp_out_handler(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.seqnum_outgoing = 0

        udp_logger = self.logger.getChild('UDP')
        udp_logger.info('Outgoing Started')

        while not (self.closing or self.tcp_writer.is_closing()):
            self.seqnum_outgoing += 1

            try:
                d = FMStoDS_UDP(seqnum = self.seqnum_outgoing, alliance_station=self.station, tournament_level=self.fms.tournament_level, play_num=self.fms.play_num, date=datetime.now())
                udp_logger.info(f'> {repr(d)} | {bytes(d).hex()}')# | {bytes(d)}')

                port = 1120 if self.fms.ask_first else 1121
                sock.sendto(bytes(d), (self.peer[0], port))
            except ValueError as e:
                udp_logger.info(f'UDP Handler Error: {e}')

            await asyncio.sleep(0.5)

        udp_logger.info('Outgoing Stopped')

