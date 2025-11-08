#!/usr/bin/env python

from __future__ import annotations

import asyncio
import logging
import time

from frcprotocols.common.base import Packet
from frcprotocols.common.tags import Tag
from utils.logging import LoggerAdapter

from frcmock.common.connection import ConnectionState  # , PacketSelect

_logger = logging.getLogger(__name__)


class TCPProtocol(asyncio.Protocol):
    def __init__(self, base: BaseFRCProtocol, pkt_type: type[Packet], logger: logging.Logger | None = None) -> None:
        logger = logger or _logger
        self.logger = logger.getChild('TCP')
        self.base = base
        self.pkt_type = pkt_type
        self.last_timestamp = None
        self.transport: None | asyncio.Transport = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        if not isinstance(transport, asyncio.Transport):
            raise ValueError('Provided transport is not writable?')
        self.transport = transport
        self.base.tcp_state = ConnectionState.CONNECTED
        self.base.tcp_protocol = self
        addr = transport.get_extra_info('peername')
        if addr:
            self.logger = LoggerAdapter(self.logger, extra={'data': f'{addr[0]}:{addr[1]}'})
        self.logger.info('Connection Made')
        self.last_pkt = None

    def data_received(self, data: bytes) -> None:
        logger = self.logger.getChild('in')
        try:
            pkt = self.pkt_type.from_bytes(data)
            self.last_pkt = pkt
            logger.debug(f'< {pkt} | {data}')
            self.last_timestamp = time.time()
            self.base._tcp_packet_received(pkt)
        except ValueError as e:
            logger.error(f'Parse Error: {e}')

    def connection_lost(self, exc: Exception | None) -> None:
        self.logger.info(f'Connection Lost: {exc}')

    def do_send(self, pkt: Packet) -> None:
        logger = self.logger.getChild('out')
        if self.transport is None:
            logger.error('Transport Invalid')
            return

        logger.debug(f'> {pkt} | {bytes(pkt).hex()}')
        self.transport.write(bytes(pkt))


class UDPRecvProtocol(asyncio.DatagramProtocol):
    def __init__(self, base: BaseFRCProtocol, pkt_type: type[Packet], logger: logging.Logger | None = None) -> None:
        logger = logger or _logger
        self.logger = logger.getChild('UDP.in')
        self.base = base
        self.pkt_type = pkt_type
        self.transport = None
        self.last_pkt = None
        self.last_timestamp = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        addr = transport.get_extra_info('peername')
        if addr:
            self.logger = LoggerAdapter(self.logger, extra={'data': f'{addr[0]}:{addr[1]}'})
        self.logger.info('Connection Made')
        self.transport = transport

    def connection_lost(self, exc: Exception | None) -> None:
        self.logger.error(f'Connection Lost: {exc}')
        self.transport = None

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        self.last_timestamp = time.time()
        logger = LoggerAdapter(self.logger, extra={'data': f'{addr[0]}:{addr[1]}'})
        try:
            pkt = self.pkt_type.from_bytes(data, truncate=True)
            self.last_pkt = pkt
            logger.debug(f'< {pkt} | {data.hex()}')
            self.base._udp_packet_received(pkt, addr)
        except ValueError as e:
            logger.error(f'Parse Error: {data.hex()} | {e} | {self.pkt_type!r}')


class UDPSendProtocol(asyncio.DatagramProtocol):
    def __init__(self, base: BaseFRCProtocol, pkt_type: type[Packet], logger: logging.Logger | None = None) -> None:
        logger = logger or _logger
        self.logger = logger.getChild('UDP.out')
        self.logger.info('UDPSendProtocol')
        self.base = base
        self.pkt_type = pkt_type
        self.transport = None
        self.last_pkt = None
        self.last_timestamp = None

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        addr = transport.get_extra_info('peername')
        self.logger = LoggerAdapter(self.logger, extra={'data': f'{addr[0]}:{addr[1]}'})
        self.logger.info('Connection Made')
        self.transport = transport

    def connection_lost(self, exc: Exception | None) -> None:
        self.logger.error(f'Connection Lost: {exc}')
        self.transport = None

    def error_received(self, exc: Exception | None) -> None:
        self.logger.error(f'Error: {exc}')

    def do_send(self, pkt: Packet) -> None:
        if self.transport is None:
            self.logger.error('Transport Invalid')
            return

        self.last_timestamp = time.time()
        self.logger.debug(f'> {pkt} | {bytes(pkt).hex()}')
        self.transport.sendto(bytes(pkt))


class BaseFRCProtocol(asyncio.BaseTransport):
    def __init__(self, timeout: int = 5, logger: logging.Logger | None = None) -> None:
        self.logger = logger if logger is not None else _logger

        self.udp_in_transport = None
        self.udp_in_protocol = None
        self.udp_out_transport = None
        self.udp_out_protocol = None
        self.udp_send_tags_lock = asyncio.Lock()
        self.udp_send_tags = []

        self.tcp_protocol: TCPProtocol | None = None
        self.tcp_state = ConnectionState.DISCONNECTED
        self.tcp_send_tags_lock = asyncio.Lock()
        self.tcp_send_tags = []

        self.timeout = timeout
        self.handlers = {}

    def watchdog_expired(self) -> None:
        pass

    async def watchdog(self) -> None:
        watchdog_logger = self.logger.getChild('Watchdog')
        watchdog_logger.info('Started')
        while True:
            if (
                self.udp_in_protocol is not None
                and self.udp_in_protocol.last_timestamp is not None
                and time.time() - self.udp_in_protocol.last_timestamp > self.timeout
            ):
                watchdog_logger.info('Expired')
                self.udp_in_protocol.last_timestamp = None
                self.watchdog_expired()
            await asyncio.sleep(0.1)

    async def send_tcp_tag(self, tag: Tag) -> None:
        async with self.tcp_send_tags_lock:
            if isinstance(tag, list):
                self.tcp_send_tags.extend(tag)
            else:
                self.tcp_send_tags.append(tag)

    def send_tcp_tag_nowait(self, tag: Tag) -> None:
        loop = asyncio.get_event_loop()
        loop.create_task(self.send_tcp_tag(tag))

    async def send_udp_tag(self, tag: Tag | list[Tag]) -> None:
        async with self.udp_send_tags_lock:
            if isinstance(tag, list):
                self.udp_send_tags.extend(tag)
            else:
                self.udp_send_tags.append(tag)

    def send_udp_tag_nowait(self, tag: Tag | list[Tag]) -> None:
        loop = asyncio.get_event_loop()
        loop.create_task(self.send_udp_tag(tag))

    def udp_packet_received(self, _pkt: Packet, _peer: tuple[str, int] | None = None) -> None:
        pass

    def _udp_packet_received(self, pkt: Packet, peer: tuple[str, int] | None = None) -> None:
        self.udp_packet_received(pkt, peer)

        for tag in pkt.tags:
            handlers = self.handlers.get(type(tag), [])
            if not isinstance(handlers, list):
                handlers = [handlers]
            for handler in handlers:
                handler(tag)

    def tcp_packet_received(self, _pkt: Packet) -> None:
        pass

    def _tcp_packet_received(self, pkt: Packet) -> None:
        self.tcp_packet_received(pkt)

        for tag in pkt.tags:
            handlers = self.handlers.get(type(tag), [])
            if not isinstance(handlers, list):
                handlers = [handlers]
            for handler in handlers:
                handler(tag)

    #    def get_packet(self, which: PacketSelect) -> Packet | None:  # noqa: PLR0911
    #        if which == PacketSelect.TCP_RECV:
    #            if self.tcp_protocol is None:
    #                return None
    #            return self.tcp_protocol.last_pkt_recv
    #        elif which == PacketSelect.TCP_SENT:
    #            if self.tcp_protocol is None:
    #                return None
    #            return self.tcp_protocol.last_pkt_sent
    #        if which == PacketSelect.UDP_RECV:
    #            if self.udp_in_protocol is None:
    #                return None
    #            return self.udp_in_protocol.last_pkt
    #        elif which == PacketSelect.UDP_SENT:
    #            if self.udp_out_protocol is None:
    #                return None
    #            return self.udp_out_protocol.last_pkt

    def process(self) -> tuple[Packet | None, Packet | None]:
        return (None, None)

    async def loop(self) -> None:
        loop_logger = self.logger.getChild('Main Loop')
        loop_logger.info('Started')

        while 1:
            await asyncio.sleep(0.01)

            pkts = self.process()
            if pkts is None:
                continue
            udp_pkt, tcp_pkt = pkts

            if self.tcp_protocol is not None and tcp_pkt is not None:
                print(f'{self.tcp_state} | {self.tcp_protocol!r} | {self.tcp_send_tags}')
                if self.tcp_state == ConnectionState.CONNECTED and self.tcp_protocol and len(self.tcp_send_tags) > 0:
                    tags = []
                    async with self.tcp_send_tags_lock:
                        tags = list(self.tcp_send_tags)
                        self.tcp_send_tags = []

                    if len(tags) > 0 and hasattr(tcp_pkt, 'tags'):
                        tcp_pkt.tags = tags  # pyright: ignore
                        self.tcp_protocol.do_send(tcp_pkt)

            if self.udp_out_protocol is not None and udp_pkt is not None:
                tags = []
                async with self.udp_send_tags_lock:
                    tags = list(self.udp_send_tags)
                    self.udp_send_tags = []
                    if len(tags) > 0 and hasattr(udp_pkt, 'tags'):
                        udp_pkt.tags = tags  # pyright: ignore

                self.udp_out_protocol.do_send(udp_pkt)

    @property
    def udp_out_last_pkt(self) -> Packet | None:
        if self.udp_out_protocol is None:
            return None
        return self.udp_out_protocol.last_pkt

    @property
    def udp_in_last_pkt(self) -> Packet | None:
        if self.udp_in_protocol is None:
            return None
        return self.udp_in_protocol.last_pkt

    @property
    def tcp_last_pkt(self) -> Packet | None:
        if self.tcp_protocol is None:
            return None
        return self.tcp_protocol.last_pkt
