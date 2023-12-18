#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time
import asyncio
from enum import Enum
import socket
from struct import unpack_from, pack
from select import select

import logging

from ..common.connection import PacketSelect, ConnectionState
from ..common.basefrcprotocol import BaseFRCProtocol, TCPProtocol, UDPRecvProtocol, UDPSendProtocol

from utils.logging import LoggerAdapter

import frcprotocols.ds_to_rio as ds_to_rio
import frcprotocols.rio_to_ds as rio_to_ds
from frcprotocols.ds_to_rio import DStoRIO_TCP, DStoRIO_UDP
from frcprotocols.rio_to_ds import RIOtoDS_TCP, RIOtoDS_UDP

_logger = logging.getLogger(__name__)

class DS(BaseFRCProtocol):
    def __init__(self, teamnum=9999, /, host='0.0.0.0', udp_port=1150, robot_ip=None, robot_tcp_port=1740, robot_udp_port=1110, timeout=5, logger=None):
        self.logger = logger if logger is not None else _logger
        super().__init__(timeout, logger)
        self.host = host
        self.robot_tcp_port = robot_tcp_port
        self.udp_port = udp_port
        self.robot_ip = robot_ip if robot_ip is not None else f'10.{str(teamnum)[:-2]}.{str(teamnum)[-2:]}.2'
        self.robot_udp_port = robot_udp_port

        self.udp_control = ds_to_rio.Control(0)
        self.udp_request = ds_to_rio.Request(0)
        self.seqnum = 0
        self.alliance_station = ds_to_rio.AllianceStation(0)

        self.tcp_transport = None
        self.tcp_state = ConnectionState.DISCONNECTED


    def start(self):
        self.logger.info(f'Starting DS Server')
        loop = asyncio.get_event_loop()
        loop.create_task(self.watchdog())

        async def _start_udp_connections():
            loop = asyncio.get_running_loop()
            self.logger.info(f'Creating UDP out transport to {self.robot_ip}:{self.robot_udp_port}')
            self.udp_out_transport, self.udp_out_protocol = await loop.create_datagram_endpoint(lambda: UDPSendProtocol(self, DStoRIO_UDP, logger=self.logger), remote_addr=(self.robot_ip, self.robot_udp_port))
            self.logger.info(f'Creating UDP in transport at {self.host}:{self.udp_port}')
            self.udp_in_transport, self.udp_in_protocol = await loop.create_datagram_endpoint(lambda: UDPRecvProtocol(self, RIOtoDS_UDP, logger=self.logger), local_addr=(self.host, self.udp_port), reuse_port=True)

        loop.create_task(_start_udp_connections())
        loop.create_task(self.loop())

    def process(self):
        udp_pkt = None
        if self.udp_out_protocol.last_timestamp is None or time.time() - self.udp_out_protocol.last_timestamp > 0.02:
            self.seqnum = (self.seqnum + 1) & 0xffff
            udp_pkt = DStoRIO_UDP(seqnum=self.seqnum, control=self.udp_control, request=self.udp_request, alliance_station=self.alliance_station)

        return (udp_pkt, None)

    def _tcp_connect(self):
        if self.tcp_state == ConnectionState.DISCONNECTED:
            async def _start_tcp_new_data():
                loop = asyncio.get_running_loop()
                self.logger.info(f'Creating TCP transport to {self.robot_ip}:{self.robot_tcp_port}')
                self.tcp_transport, self.tcp_protocol = await loop.create_connection(lambda: TCPProtocol(self, RIOtoDS_TCP, logger=self.logger), self.robot_ip, self.robot_tcp_port)

            self.tcp_state = ConnectionState.CONNECTING
            loop = asyncio.get_event_loop()
            loop.create_task(_start_tcp_new_data())

    def udp_packet_received(self, pkt, peer=None):
        self._tcp_connect()

