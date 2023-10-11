#!/usr/bin/env python
# -*- coding: utf-8 -*-

import socket
import asyncio
import logging
from struct import pack, unpack_from, pack
from ..TCP_Tags import Tag, TagVersionInfo
from ..Common import AllianceStation, DSControlByte, DSRequestByte, RobotStatusByte, RobotTraceByte, Mode, Battery

logger = logging.getLogger(__name__)

class CallbackProtocol(asyncio.BaseProtocol):
    def __init__(self, connection_cb, received_cb):
        self.connection_cb = connection_cb
        self.received_cb = received_cb

    def connection_made(self, transport):
        self.connection_cb(transport)

    def datagram_received(self, data, addr):
        self.received_cb(data, addr)


class Robot():
    def __init__(self, host='0.0.0.0', udp_port=1110, tcp_port=1740):
        self.logger = logger.getChild('Robot')
        self.host = host
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.udp_out_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        self.have_requested_date = False
        self.code_started = False
        self.sent_versions = False

    def start(self):
        self.logger.info(f'Starting Robot Server at TCP: {self.host}:{self.tcp_port} and UDP: {self.host}:{self.udp_port}')
        loop = asyncio.get_event_loop()
        loop.create_task(asyncio.start_server(self.tcp_handler, self.host, self.tcp_port, reuse_address=True, reuse_port=True))
        loop.create_task(self._start_udp_in_handler())

#    def start_udp_out(self, host, port=1150):
#        loop = asyncio.get_event_loop()
#        loop.create_task(self._start_udp_out_handler(host, port))

    async def _start_udp_in_handler(self):
        loop = asyncio.get_running_loop()
        self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackProtocol(lambda x: None, self.udp_in_handler), local_addr=(self.host, self.udp_port), reuse_port=True)

#    async def _start_udp_out_handler(self, host, port):
#        loop = asyncio.get_running_loop()
#        self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackProtocol(lambda x: None, self.udp_in_handler), local_addr=(self.host, self.udp_port), reuse_port=True)

    async def tcp_handler(self, reader, writer):
        tcp_logger = self.logger.getChild('TCP')
        tcp_logger.info('New TCP Connection')
        loop = asyncio.get_running_loop()
        incoming_data = None
        while 1:
            if incoming_data is None:
                incoming_data = loop.create_task(reader.readexactly(2))
            if incoming_data.done():
                data = incoming_data.result()
                incoming_data = None

                size = unpack_from('>H', data)[0]
                data = await reader.readexactly(size)

                tag = Tag.from_buffer(data)
                tcp_logger.info(f'< {tag}')
            if not self.sent_versions:
                self.sent_versions = True
                tags = [TagVersionInfo(name=b'roboRIO image', version=b'20.0.1'),  TagVersionInfo(name=b'FRC_Lib_Version', version=b'9.9.9')]
                tcp_logger.info(f'> {tags}')
                data = b''
                for tag in tags:
                    idnum = tag.idnum
                    tcp_logger.info(f'> Foo {idnum:x}')
                    tagdata = bytes([idnum]) + bytes(tag)
                    data += pack('>H', len(tag_data)) + tag_data
                tcp_logger.info(f'> {data}')
                loop.create_task(writer.write(data))


            await asyncio.sleep(0.02)

    def udp_in_handler(self, data, addr):
        udp_logger = self.logger.getChild('UDP')
        seqnum, commversion, control, request, alliance = unpack_from('>HBBBB', data)
        control = DSControlByte.from_byte(control)
        request = DSRequestByte.from_byte(request)
        self.commversion = commversion
        self.alliance = AllianceStation(alliance)

        self.last_control = control
        self.last_request = request

        udp_logger.info(f'< {seqnum} | {commversion} | {data.hex()}')
        udp_logger.info(f'  {str(self.last_control)}')
        udp_logger.info(f'  {str(self.last_request)}')
        udp_logger.info(f'  {self.alliance.name}')

        out_status = RobotStatusByte(control.mode, control.enabled, not self.code_started, False, control.estop, other=0b01000000)
        self.code_started = True
        out_trace = RobotTraceByte(robot_code=True, disabled=not control.enabled,
                                   teleop_mode=control.enabled and control.mode == Mode.TELEOP,
                                   auton_mode=control.enabled and control.mode == Mode.AUTONOMOUS,
                                   test_mode=control.enabled and control.mode == Mode.TEST)
        out = pack('>HBBBHB', seqnum, 1, int(out_status), int(out_trace), int(Battery(42, 98)), int(not self.have_requested_date))
        self.have_requested_date = True
        udp_logger.info(f'> {seqnum} | {commversion} | {out.hex()}')
        udp_logger.info(f'  {str(out_status)}')
        udp_logger.info(f'  {str(out_trace)}')
        #udp_logger.info(f'  {self.}')
        self.udp_out_sock.sendto(out, (addr[0], 1150))


