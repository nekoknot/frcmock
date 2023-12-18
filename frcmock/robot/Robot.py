#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time
import socket
import asyncio
import logging
from struct import pack, unpack_from, pack
#from ..TCP_Tags import Tag, TagVersionInfo
#from ..Common import DSControlByte, DSRequestByte, RobotStatusByte, RobotTraceByte, Mode, Battery
from ..common.connection import ConnectionState, PacketSelect
from ..common.basefrcprotocol import BaseFRCProtocol, TCPProtocol, UDPRecvProtocol, UDPSendProtocol

from frcprotocols.common.base import AllianceStation
from frcprotocols.rio_to_ds import RIOtoDS_UDP, RIOtoDS_TCP
from frcprotocols.ds_to_rio import DStoRIO_UDP, DStoRIO_TCP
import frcprotocols.ds_to_rio as ds_to_rio
import frcprotocols.rio_to_ds as rio_to_ds

_logger = logging.getLogger(__name__)

class Robot(BaseFRCProtocol):
    def __init__(self, host='0.0.0.0', /, udp_port=1110, tcp_port=1740, ds_udp_port=1150, timeout=5, logger=None):
        logger = logger if logger is not None else _logger
        super().__init__(timeout, logger)
        self.host = host
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.ds_udp_port = ds_udp_port

        self.abort = False
        self.timeout = timeout
        self.last_sent_seqnum = -1

        self.udp_status = rio_to_ds.Status(0)
        self.udp_trace = rio_to_ds.Trace(0)
        self.udp_request = rio_to_ds.Request(0)
        self.udp_battery = rio_to_ds.Battery(37.37)
        self.udp_state = ConnectionState.DISCONNECTED

        self.tcp_server = None

        self.have_requested_date = False
        self.code_started = 10
        self.sent_versions = False

    def start(self):
        self.logger.info(f'Starting Robot Server at TCP: {self.host}:{self.tcp_port} and UDP: {self.host}:{self.udp_port}')
        loop = asyncio.get_event_loop()

        async def _start_udp_server():
            loop = asyncio.get_running_loop()
            self.logger.info(f'Creating UDP in transport at {self.host}:{self.udp_port}')
            self.udp_in_transport, self.udp_in_protocol = await loop.create_datagram_endpoint(lambda: UDPRecvProtocol(self, DStoRIO_UDP, self.logger), local_addr=(self.host, self.udp_port), reuse_port=True)
        loop.create_task(_start_udp_server())


        async def _start_tcp_server():
            self.tcp_server = await loop.create_server(lambda: TCPProtocol(self, DStoRIO_TCP, self.logger), self.host, self.tcp_port, reuse_address=True, reuse_port=True)
        loop.create_task(_start_tcp_server())

        loop.create_task(self.loop())

    def _start_udp(self, peer):
        if peer and self.udp_state == ConnectionState.DISCONNECTED:
            loop = asyncio.get_event_loop()
            peer = (peer[0], self.ds_udp_port)
            async def _start_udp_in_handler():
                self.udp_out_transport, self.udp_out_protocol = await loop.create_datagram_endpoint(lambda: UDPSendProtocol(self, RIOtoDS_UDP, self.logger), local_addr=(self.host, self.udp_port), remote_addr=peer, reuse_port=True)
            self.task_udp_in = loop.create_task(_start_udp_in_handler())
            self.udp_state = ConnectionState.CONNECTED

    def udp_packet_received(self, pkt, peer=None):
        self._start_udp(peer)

