#!/usr/bin/env python

import asyncio
import logging
import time
from struct import unpack_from

from frcprotocols.common.base import MatchType

from ..common.connection import CallbackerProtocol
from .DS_Handler import DS_Handler

_logger = logging.getLogger(__name__)


class FMS:
    def __init__(self, host: str, /, tcp_port: int, udp_port: int, logger: logging.Logger | None = None) -> None:
        self.logger = logger if logger is not None else _logger
        self.host = '0.0.0.0'
        self.tcp_port = tcp_port
        self.udp_port = udp_port

        self.udp_in_transport = None

        self.match_type = MatchType.PRACTICE
        self.remaining_time = 120
        self.ask_first = False
        self.match_num = 99
        self.play_num = 3

        self.timeout = 5

        self.connections = []
        self.stations = {}

    def start(self) -> None:
        self.logger.info(f'Starting Server at {self.host}:{self.tcp_port}')
        loop = asyncio.get_event_loop()
        loop.create_task(self.watchdog())

        loop.create_task(
            asyncio.start_server(self.new_ds, self.host, self.tcp_port, reuse_address=True, reuse_port=True)
        )

        async def _start_udp_new_data() -> None:
            loop = asyncio.get_running_loop()
            self.udp_in_transport, _ = await loop.create_datagram_endpoint(
                lambda: CallbackerProtocol(datagram_received=self.udp_new_data),  # pyright: ignore[reportArgumentType]
                local_addr=(self.host, self.udp_port),
                reuse_port=True,
            )

        loop.create_task(_start_udp_new_data())

    def add_station(self, ds: DS_Handler) -> None:
        if ds.teamnum in self.stations:
            self.logger.info('Closing previous TCP connection')
            self.stations[ds.teamnum].close()
        self.stations[ds.teamnum] = ds

    async def watchdog(self) -> None:
        watchdog_logger = self.logger.getChild('Watchdog')
        watchdog_logger.info('Started')
        while True:
            for ds in list(self.connections):
                if time.time() - ds.udp_last_received > self.timeout:
                    watchdog_logger.info(f'DS Timed Out: {ds.peer}')
                    ds.close()
                    self.connections.remove(ds)
            await asyncio.sleep(0.5)

    async def new_ds(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info('peername')
        ds = DS_Handler(self, peer)
        self.logger.info(f'New TCP connection: {ds}')

        for conn in list(self.connections):
            if conn.peer == peer:
                self.logger.info(f'Removing Previous DS: {ds}')
                self.connections.remove(conn)

        self.connections.append(ds)

        t1 = asyncio.create_task(ds.tcp_handler(reader, writer))
        ds.task_udp_handler = asyncio.create_task(ds.udp_handler())

        await asyncio.gather(t1, ds.task_udp_handler, return_exceptions=True)

    def udp_new_data(self, data: bytes, addr: tuple[str, int]) -> None:
        udp_logger = self.logger.getChild('UDP.in')
        if not data:
            return
        for ds in self.connections:
            if addr[0] == ds.peer[0]:  # and ds.valid():
                while 1:
                    seqnum = unpack_from('>H', data)[0]
                    try:
                        ds.udp_in_queue.put_nowait(data)
                        break
                    except asyncio.QueueFull:
                        udp_logger.warning(f'{ds} queue {id(ds.udp_in_queue)} full, dropping data: seqnum {seqnum}')
                        if ds.udp_in_queue.full():
                            ds.udp_in_queue.get_nowait()
                break
