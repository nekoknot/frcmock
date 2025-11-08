#!/usr/bin/env python

import datetime as dt
from dataclasses import dataclass, field
from struct import pack, unpack_from
from typing import Literal, Self, overload

from .common.base import Battery, ByteFlag, DecimalShort
from .common.serialization import SerializableDataclass


class Trace(ByteFlag):
    ROBOT_DISABLE = 0b00000001
    ROBOT_AUTON = 0b00000010
    ROBOT_TELEOP = 0b00000100
    DS_DISABLE = 0b00001000
    DS_AUTON = 0b00010000
    DS_TELEOP = 0b00100000
    WATCHDOG = 0b01000000
    BROWN_OUT = 0b10000000


# Same as ds_to_fms TCPTag_LogData
@dataclass
class DSLogEntry(SerializableDataclass):
    trip_time: int = field(
        default=0, metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (d[0] // 2, d[1:])}
    )
    lost_packets: int = field(default=0, metadata={'fmt': 'B'})
    battery: Battery = field(default=Battery(0.0))
    cpu: int = field(default=0, metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    trace: Trace = field(
        default=Trace(0),
        metadata={'pack': lambda v: bytes([255 - v]), 'unpack': lambda d: (255 - d[0], d[1:])},
    )
    can: int = field(default=0, metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    signaldb: int = field(
        default=0, metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (d[0] // 2, d[1:])}
    )
    bandwidth: DecimalShort = field(default=DecimalShort(0.0))
    pdp_status_len: int = field(
        default=0, repr=False, init=False, metadata={'fmt': '>I', 'value_from': lambda dc: len(dc.pdp_status)}
    )
    pdp_status: bytes = field(default=b'', metadata={'length_from': 'pdp_status_len'})
    # unknown: bytes = field(
    #     default=b'', metadata={'pack': lambda v: v.ljust(3, b'\0')[3:], 'unpack': lambda d: (d[:3], d[3:])}
    # )


def entry_unpacker(data: bytes, /, max_count: int | None = None) -> tuple[list[DSLogEntry], bytes]:
    entries = []
    count = 0
    while len(data) > 0 and (max_count is None or count < max_count):
        try:
            entry, data = DSLogEntry.from_bytes(data, truncate=False)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            break
            # raise e
        entries.append(entry)
        count += 1
    return entries, data


def date_unpacker(d: bytes) -> tuple[dt.datetime, bytes]:
    ts = unpack_from('>Q', d)[0]
    date = dt.datetime(1904, 1, 1) + dt.timedelta(seconds=ts)
    return date, d[8:]


def date_packer(v: dt.datetime) -> bytes:
    ts = v - dt.datetime(1904, 1, 1)
    return pack('>Q', int(ts.total_seconds()))


@dataclass
class DSLog(SerializableDataclass):
    version: int = field(default=4, metadata={'fmt': '>I'})
    # unknown: bytes = field(
    #     default=b'', metadata={'pack': lambda v: v.ljust(4, b'\0')[4:], 'unpack': lambda d: (d[:4], d[4:])}
    # )
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(
        default=0.0,
        metadata={
            'pack': lambda v: pack('>Q', int(v * 2**64)),
            'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:]),
        },
    )
    # unknown2: bytes = field(
    #     default=b'', metadata={'pack': lambda v: v.ljust(7, b'\0')[7:], 'unpack': lambda d: (d[:7], d[7:])}
    # )
    entries: list[DSLogEntry] = field(default_factory=list, metadata={'unpack': entry_unpacker})

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: Literal[False]) -> tuple[Self | None, bytes]: ...

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: Literal[True] = True) -> Self: ...

    @overload
    @classmethod
    def from_bytes(
        cls,
        data: bytes,
        *,
        truncate: Literal[True] = True,
        max_count: int | None = None,
    ) -> Self: ...

    @classmethod
    def from_bytes(
        cls,
        data: bytes,
        *,
        truncate: bool = True,
        max_count: int | None = None,
    ) -> Self | tuple[Self, bytes]:
        ret, data = DSEvents.from_bytes(data[:20], truncate=False)
        if ret is None:
            raise ValueError('Failed to create DSEvents from bytes')
        entries, data = entry_unpacker(data, max_count=max_count)
        retelentries = entries
        if truncate:
            return ret
        return ret, data


@dataclass
class DSEventEntry(SerializableDataclass):
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(
        default=0.0,
        metadata={
            'pack': lambda v: pack('>Q', int(v * 2**64)),
            'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:]),
        },
    )
    size: int = field(default=0, repr=False, init=False, metadata={'fmt': '>I', 'value_from': lambda dc: len(dc.data)})
    data: bytes = field(default=b'', metadata={'length_from': 'size'})


def event_unpacker(data: bytes, /, max_count: int | None = None) -> tuple[list, bytes]:
    entries = []
    count = 0
    while len(data) > 0 and (max_count is None or count < max_count):
        try:
            entry, data = DSEventEntry.from_bytes(data, truncate=False)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            break
            # raise e
        entries.append(entry)
        count += 1
    return entries, data


@dataclass
class DSEvents(SerializableDataclass):
    version: int = field(default=0, metadata={'fmt': '>I'})
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(
        default=0.0,
        metadata={
            'pack': lambda v: pack('>Q', v * 2**64),
            'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:]),
        },
    )
    events: list[DSEventEntry] = field(default_factory=list, metadata={'unpack': event_unpacker})

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: Literal[False]) -> tuple[Self | None, bytes]: ...

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: Literal[True] = True) -> Self: ...

    @overload
    @classmethod
    def from_bytes(
        cls,
        data: bytes,
        *,
        truncate: Literal[True] = True,
        max_count: int | None = None,
    ) -> Self: ...

    @classmethod
    def from_bytes(
        cls, data: bytes, *, truncate: bool = True, max_count: int | None = None, 
    ) -> Self | tuple[Self, bytes]:
        ret = super().from_bytes(data[:20])
        data = data[20:]
        entries, data = event_unpacker(data, max_count=max_count)
        ret.entries = entries
        if truncate:
            return ret
        return ret, data
