#!/usr/bin/env python
# -*- coding: utf-8 -*-

from random import randint

from enum import Enum
import socket
import asyncio
from struct import pack, unpack_from
import time
from datetime import datetime

import logging

#from ..TCP_Tags import Tag, TagStationInfo, TagChallengeQuestion

from frcmock.common.connection import CallbackerProtocol
from utils.logging import LoggerAdapter

from frcprotocols.common.base import MatchType, AllianceStation
from frcprotocols.common.tags import Tag
import frcprotocols.ds_to_fms as ds_to_fms
import frcprotocols.fms_to_ds as fms_to_ds
from frcprotocols.ds_to_fms import DStoFMS_TCP, DStoFMS_UDP
from frcprotocols.fms_to_ds import FMStoDS_TCP, FMStoDS_UDP, StationStatus

from typing import Optional
from asyncio import Task

_logger = logging.getLogger(__name__)

class DS_Handler():
    def __init__(self, fms, peer, /, logger=None):
        self.peer = peer
        self.fms = fms
        self._logger = logger if logger is not None else _logger
        self.logger = LoggerAdapter(self._logger, extra={'data': f'{peer[0]}:{peer[1]}'})

        self.task_udp_handler: Optional[Task] = None
        self.udp_out = None
        self.udp_in_queue = asyncio.Queue(10)

        self.udp_last_received = time.time()

        self.logger.info('Initialized')

        self.station = AllianceStation(4)
        self.station_status = StationStatus.GOOD

        self.station_sent = False
        self.teamnum: Optional[int] = None

        self.is_official = False

        self.closing = False

    def __repr__(self):
        return f'<DS_Handler: {self.peer[0]}:{self.peer[1]}>'

    def close(self):
        self.tcp_writer.close()
        if self.udp_out is not None:
            self.udp_out.close()
        if self.task_udp_handler:
            self.task_udp_handler.cancel()
        self.closing = True

    async def tcp_send_tag(self, tag: Tag):
        d = bytes(tag)
        self.tcp_writer.write(d)
        await self.tcp_writer.drain()

    async def tcp_handler(self, reader, writer):
        self.tcp_reader = reader
        self.tcp_writer = writer
        tcp_logger = self.logger.getChild('TCP')
        tcp_logger_in = tcp_logger.getChild('in')
        tcp_logger_out = tcp_logger.getChild('out')

        tcp_logger.info(f'Handler Started')
        random_value = randint(1000, 2000)

        try:
            while not ((self.udp_out is not None and self.udp_out.is_closing()) or self.tcp_writer.is_closing()):
                data = await reader.readexactly(2)

                size = unpack_from('>H', data)[0]
                rest = await reader.readexactly(size)

                data += rest

                try:
                    tag = ds_to_fms.DStoFMS_TCPTag.from_bytes(data, truncate=True)
                except ValueError as e:
                    tcp_logger_in.info(f'< Parse Error: {e}')
                    tag = None
                tcp_logger_in.debug(f'< {tag} |{data.hex()}|')# | {data}')

                if isinstance(tag, ds_to_fms.TCPTag_TeamNumber):
                    self.teamnum = tag.number
                    self.fms.add_station(self)
                elif isinstance(tag, ds_to_fms.TCPTag_ChallengeResponse):
                    if self.teamnum:
                        correct_response = [b'Johnny Five', b'Data', b'ED-209', b'Bishop', b'NXT', b'Optimus Prime',
                                            b'Roomba', b'Rosie', b'The Terminator', b'HAL 9000', b'Sojourner', b'R2-D2',
                                            b'C-3PO', b'Wall-E', b'Curiosity', b'Opportunity', b'Spirit', b'Cylons',
                                            b'Stinky', b'Iron Giant', b'RCX', b'EV3',
                        ][(self.teamnum * random_value) % 23]
                        if tag.data == correct_response:
                            tcp_logger_in.info('CORRECT RESPONSE')
                            self.is_official = True
                        else:
                            tcp_logger_in.info(f'INCORRECT RESPONSE. Received {tag.data} but expected {correct_response}')
                    else:
                        tcp_logger_in.error('Got challenge response prior to receiving team number')

                if not self.station_sent:
                    tag = fms_to_ds.TCPTag_StationInfo(self.station, self.station_status)
                    tcp_logger_out.debug(f'> {repr(tag)} | {bytes(data).hex()}')
                    await self.tcp_send_tag(tag)

                    #  tag = fms_to_ds.TCPTag_EventCode(b'Foobar')
                    #  tcp_logger_out.debug(f'> {repr(tag)} | {bytes(tag).hex()}')
                    #  await self.tcp_send_tag(tag)

                    tag = fms_to_ds.TCPTag_ChallengeQuestion(random_value=random_value)
                    tcp_logger_out.debug(f'> {repr(tag)} | {bytes(tag).hex()}')
                    await self.tcp_send_tag(tag)

                    #  tag = fms_to_ds.TCPTag_GameData(b'Blarp')
                    #  tcp_logger_out.debug(f'> {repr(tag)} | {bytes(data).hex()}')
                    #  await self.tcp_send_tag(tag)



                    self.station_sent = True

        except Exception as e:
            import traceback
            t = list(traceback.walk_tb(a.__traceback__))[-1][0]
            tcp_logger.error(f'Handler Error: {e} | {t.f_code.co_filename}:{t.f_lineno}')

        tcp_logger.info(f'Handler Stopped')

    async def udp_handler(self):
        udp_logger = self.logger.getChild('UDP')
        udp_logger.info('Handler Started')
        udp_logger_in = udp_logger.getChild('in')
        udp_logger_out = udp_logger.getChild('out')

        port = 1120 if self.fms.ask_first else 1121
        loop = asyncio.get_running_loop()
        self.udp_out, _ = await loop.create_datagram_endpoint(lambda: CallbackerProtocol(allow_unknown=True), remote_addr=(self.peer[0], port))

        self.seqnum_outgoing = 0
        self.udp_last_sent = 0
        while not (self.closing or self.tcp_writer.is_closing()):
            while not self.udp_in_queue.empty():
                udp_logger_in.debug(f'< queue {id(self.udp_in_queue)} size: {self.udp_in_queue.qsize()}')
                self.udp_last_received = time.time()
                pkt = None
                data = await self.udp_in_queue.get()
                self.udp_in_queue.task_done()
                try:
                    pkt = DStoFMS_UDP.from_bytes(data)
                except ValueError as e:
                    udp_logger_in.error(f'< Parse Error: {e}')
                udp_logger_in.debug(f'< {pkt} | {data.hex()}')

            if time.time() - self.udp_last_sent >= 0.5:
                self.seqnum_outgoing += 1
                try:
                    d = FMStoDS_UDP(seqnum=self.seqnum_outgoing, alliance_station=self.station, match_type=self.fms.match_type, match_num=self.fms.match_num, play_num=self.fms.play_num, date=datetime.now())
                    d.control |= d.control.ENABLED
                    d.remaining_time = 1337
                    udp_logger_out.debug(f'> {repr(d)} | {bytes(d).hex()}')# | {bytes(d)}')

                    self.udp_out.sendto(bytes(d))
                except ValueError as e:
                    udp_logger_out.error(f'Send Error: {e}')

                self.udp_last_sent = time.time()

            await asyncio.sleep(0.005)

        udp_logger.info('Handler Stopped')

