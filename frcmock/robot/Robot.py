#!/usr/bin/env python
# -*- coding: utf-8 -*-

import time
import socket
import asyncio
import logging
from struct import pack, unpack_from, pack
#from ..TCP_Tags import Tag, TagVersionInfo
#from ..Common import DSControlByte, DSRequestByte, RobotStatusByte, RobotTraceByte, Mode, Battery
from ..common import CallbackProtocol
from frcprotocols.common.base import AllianceStation
from frcprotocols.rio_to_ds import RIOtoDS_UDP
from frcprotocols.ds_to_rio import DStoRIO_UDP

logger = logging.getLogger(__name__)

class Robot():
    def __init__(self, host='0.0.0.0', udp_port=1110, tcp_port=1740):
        self.logger = logger.getChild('Robot')
        self.host = host
        self.udp_port = udp_port
        self.tcp_port = tcp_port
        self.udp_out_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        self.abort = False
        self.timeout = 1
        self.tcp_writer = None
        self.udp_last_received = None

        self.have_requested_date = False
        self.code_started = False
        self.sent_versions = False

    def start(self):
        self.logger.info(f'Starting Robot Server at TCP: {self.host}:{self.tcp_port} and UDP: {self.host}:{self.udp_port}')
        loop = asyncio.get_event_loop()
        self.task_tcp = loop.create_task(asyncio.start_server(self.tcp_handler, self.host, self.tcp_port, reuse_address=True, reuse_port=True))
        self.task_udp_in = loop.create_task(self._start_udp_in_handler())
        self.task_watchdog = loop.create_task(self.watchdog())

    def stop(self):
        self.task_tcp.cancel()
        self.task_udp_in.cancel()
        self.task_watchdog.cancel()
        self.abort = True

#    def start_udp_out(self, host, port=1150):
#        loop = asyncio.get_event_loop()
#        loop.create_task(self._start_udp_out_handler(host, port))

    async def _start_udp_in_handler(self):
        loop = asyncio.get_running_loop()
        self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackProtocol(lambda x: None, self.udp_in_handler), local_addr=(self.host, self.udp_port), reuse_port=True)

#    async def _start_udp_out_handler(self, host, port):
#        loop = asyncio.get_running_loop()
#        self.udp_in_transport, _ = await loop.create_datagram_endpoint(lambda: CallbackProtocol(lambda x: None, self.udp_in_handler), local_addr=(self.host, self.udp_port), reuse_port=True)

    async def watchdog(self):
        watchdog_logger = self.logger.getChild('Watchdog')
        watchdog_logger.info('Started')
        while True:
            if self.udp_last_received is not None and time.time() - self.udp_last_received > self.timeout:
                watchdog_logger.info('Expired')
                await self.tcp_close()
                self.udp_last_received = None
            await asyncio.sleep(0.1)

    async def tcp_close(self):
        tcp_logger = self.logger.getChild('TCP')
        if self.tcp_writer is not None:
            tcp_logger.info('Closing previous TCP connection')
            await self.tcp_writer.close()

    async def tcp_handler(self, reader, writer):
        tcp_logger = self.logger.getChild('TCP')
        await self.tcp_close()

        self.tcp_writer = writer

        tcp_logger.info('New TCP connection')
        loop = asyncio.get_running_loop()
        incoming_data = None
        while not writer.is_closing():
            if incoming_data is None:
                incoming_data = loop.create_task(reader.readexactly(2))
            if incoming_data.done():
                data = incoming_data.result()
                incoming_data = None

                size = unpack_from('>H', data)[0]
                data = await reader.readexactly(size)

                tag = ds_to_rio.DStoRIO_TCPTag.from_bytes(data)
                tcp_logger.info(f'< {tag}')

            #if not self.sent_versions:
            #    self.sent_versions = True
            #    tags = [TagVersionInfo(name=b'roboRIO image', version=b'20.0.1'),  TagVersionInfo(name=b'FRC_Lib_Version', version=b'9.9.9')]
            #    tcp_logger.info(f'> {tags}')
            #    data = b''
            #    for tag in tags:
            #        idnum = tag.idnum
            #        tcp_logger.info(f'> Foo {idnum:x}')
            #        tagdata = bytes([idnum]) + bytes(tag)
            #        data += pack('>H', len(tag_data)) + tag_data
            #    tcp_logger.info(f'> {data}')
            #    loop.create_task(writer.write(data))


            await asyncio.sleep(0.02)

    def udp_in_handler(self, data, addr):
        self.udp_last_received = time.time()

        udp_logger = self.logger.getChild('UDP')

        try:
            pkt = DStoRIO_UDP.from_bytes(data)
        except ValueError as e:
            udp_logger.info(f'Error Parsing: {e}')
            pkt = None

        udp_logger.info(f'< {pkt} | {data.hex()}')
        if pkt is None:
            return

        #udp_logger.info(f'< {seqnum} | {commversion} | {data.hex()}')
        #udp_logger.info(f'  {str(self.last_control)}')
        #udp_logger.info(f'  {str(self.last_request)}')
        #udp_logger.info(f'  {self.alliance.name}')


        out = RIOtoDS_UDP(seqnum=pkt.seqnum)
        out.seqnum = pkt.seqnum

        out.status |= out.status.ENABLED if pkt.control & pkt.control.ENABLED else 0
        out.status |= out.status.CODE_START if not self.code_started else 0
        out.status |= out.status.ESTOP if pkt.control & pkt.control.ESTOP else 0

        self.code_started = True
        #out_trace = RobotTraceByte(robot_code=True, disabled=not control.enabled,
        #                           teleop_mode=control.enabled and control.mode == Mode.TELEOP,
        #                           auton_mode=control.enabled and control.mode == Mode.AUTONOMOUS,
        #                           test_mode=control.enabled and control.mode == Mode.TEST)
        #out.trace = int(out_trace)

        # if False and pkt.request.restart_code:
        #     out.trace.robot_code = False
        #     self.code_started = False
        # else:
        #     out.trace.robot_code = True

        out.trace |= out.trace.ROBOT_CODE | out.trace.IS_ROBORIO
        if pkt.control & pkt.control.ENABLED:
            out.trace |= out.trace.TELEOP_MODE if not (pkt.control & (pkt.control.TEST | pkt.control.AUTONOMOUS)) else 0
            out.trace |= out.trace.AUTONOMOUS_MODE if (pkt.control & pkt.control.AUTONOMOUS & ~pkt.control.TEST) else 0
            out.trace |= out.trace.TEST_MODE if (pkt.control & pkt.control.TEST & ~pkt.control.AUTONOMOUS) else 0
        else:
            out.trace |= out.trace.DISABLED if not pkt.control & pkt.control.ENABLED else 0

        out.battery = float(open('/tmp/bat').read())
        out.request_date = not self.have_requested_date
        self.have_requested_date = True
        #udp_logger.info(f'> {seqnum} | {commversion} | {bytes(out).hex()}')
        udp_logger.info(f'> {out} | {bytes(out).hex()}')
        #udp_logger.info(f'  {self.}')
        self.udp_out_sock.sendto(bytes(out), (addr[0], 1150))


