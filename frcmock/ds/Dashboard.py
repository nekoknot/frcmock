#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio
import logging
import socket
from struct import unpack_from

from utils.logging import LoggerAdapter
from frcmock.common.connection import CallbackerProtocol

_logger = logging.getLogger(__name__)

class Dashboard():
    def __init__(self, host='0.0.0.0', control_port=1164, status_port=1166, tcp_port=1741, *, logger=None):
        self._logger = logger if logger is not None else _logger
        self.logger = LoggerAdapter(self._logger, extra={'data': f'{host}:({control_port}|{status_port})'})
        self.host = host
        self.control_port = control_port
        self.status_port = status_port
        self.tcp_port = tcp_port

        self.udp_in_transport = None

    def start(self):
        self.logger.info(f'Starting Dashboard Server at UDP: {self.host}:({self.control_port}|{self.status_port}), TCP: {self.host}:{self.tcp_port}')
        loop = asyncio.get_event_loop()

        async def _start_udp_in_handler(host, port, handler):
            loop = asyncio.get_running_loop()
            self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackerProtocol(datagram_received=handler),
                                                                           local_addr=(host, port), reuse_port=True)

        self.task_udp_in = loop.create_task(_start_udp_in_handler(self.host, self.control_port, self.udp_new_control_data))
        self.task_udp_in = loop.create_task(_start_udp_in_handler(self.host, self.status_port, self.udp_new_status_data))
        self.task_tcp = loop.create_task(asyncio.start_server(self.tcp_handler, self.host, self.tcp_port, reuse_address=True, reuse_port=True))

    async def tcp_handler(self, reader, writer):
        tcp_logger = self.logger.getChild('TCP')
        tcp_logger_in = tcp_logger.getChild('in')
        tcp_logger_out = tcp_logger.getChild('out')

        self.tcp_writer = writer

        tcp_logger.info(f'New TCP connection from {writer.get_extra_info("peername")}')
        loop = asyncio.get_running_loop()
        incoming_data = None

        while not writer.is_closing():
            if incoming_data is None:
                incoming_data = loop.create_task(reader.readexactly(2))
            if incoming_data.done():
                data = incoming_data.result()
                size = unpack_from('>H', data)[0]
                data += await reader.readexactly(size)
                tcp_logger_in.debug(f'> {data.hex()}')

            await asyncio.sleep(0.1)

    def udp_new_control_data(self, data, addr):

        udp_logger = self.logger.getChild('UDP')
        _udp_logger_in = udp_logger.getChild('control')
        udp_logger_in = LoggerAdapter(_udp_logger_in, extra={'data': f'{addr[0]}:{addr[1]}'})
        udp_logger_in.debug(f'> {data.hex()}')

    def udp_new_status_data(self, data, addr):

        udp_logger = self.logger.getChild('UDP')
        _udp_logger_in = udp_logger.getChild('status')
        udp_logger_in = LoggerAdapter(_udp_logger_in, extra={'data': f'{addr[0]}:{addr[1]}'})
        udp_logger_in.debug(f'> {data.hex()}')





