#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union
from dataclasses import dataclass, field
from struct import pack, unpack_from

from .common.serialization import SerializableDataclass
from .common.base import Battery, ByteFlag, DecimalShort, create_simple_conv

@create_simple_conv
class Trace(ByteFlag):
    ROBOT_DISABLE   = 0b00000001
    ROBOT_AUTON     = 0b00000010
    ROBOT_TELEOP    = 0b00000100
    DS_DISABLE      = 0b00001000
    DS_AUTON        = 0b00010000
    DS_TELEOP       = 0b00100000
    WATCHDOG        = 0b01000000
    BROWN_OUT       = 0b10000000

# Same as ds_to_fms TCPTag_LogData
@dataclass
class DSLogEntry(SerializableDataclass):
    trip_time: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    lost_packets: int = field(default=0, metadata={'fmt': 'B'})
    battery: Union[Battery, Battery.convdesc] = field(default=Battery.convdesc(default=0.0))
    cpu: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    trace: Union[Trace, Trace.convdesc] = field(default=Trace.convdesc(default=0), metadata={'pack': lambda v: bytes([255 - v]), 'unpack': lambda d: (255 - d[0], d[1:])})
    can: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    signaldb: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (d[0] // 2, d[1:])})
    bandwidth: Union[DecimalShort, DecimalShort.convdesc] = field(default=DecimalShort.convdesc(default=0.0))
    pdp_status_len: int = field(default=0, repr=False, init=False, metadata={'fmt': '>I', 'value_from': lambda dc: len(dc.pdp_status)})
    pdp_status: bytes = field(default=b'', metadata={'length_from': 'pdp_status_len'})
    #unknown: bytes = field(default=b'', metadata={'pack': lambda v: v.ljust(3, b'\0')[3:], 'unpack': lambda d: (d[:3], d[3:])})

def entry_unpacker(data, /, max_count=None):
    entries = []
    count = 0
    while len(data) > 0 and (max_count is None or count < max_count):
        try:
            entry, data = DSLogEntry.from_bytes(data, truncate=False)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            break
            raise e
        entries.append(entry)
        count += 1
    return entries, data

import datetime as dt
def date_unpacker(d):
    ts = unpack_from('>Q', d)[0]
    date = dt.datetime(1904, 1, 1) + dt.timedelta(seconds=ts)
    return date, d[8:]

def date_packer(v):
    ts = v - dt.datetime(1904, 1, 1)
    return pack('>Q', int(ts.total_seconds()))

@dataclass
class DSLog(SerializableDataclass):
    version: int = field(default=4, metadata={'fmt': '>I'})
    #unknown: bytes = field(default=b'', metadata={'pack': lambda v: v.ljust(4, b'\0')[4:], 'unpack': lambda d: (d[:4], d[4:])})
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(default=0.0, metadata={'pack': lambda v: pack('>Q', int(v * 2**64)), 'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:])})
    #unknown2: bytes = field(default=b'', metadata={'pack': lambda v: v.ljust(7, b'\0')[7:], 'unpack': lambda d: (d[:7], d[7:])})
    entries: List[DSLogEntry] = field(default_factory=list, metadata={'unpack': lambda d: entry_unpacker(d)})
    
    @classmethod
    def from_bytes(cls, data: bytes, *, max_count=None, truncate=True):
        ret = super().from_bytes(data[:20])
        data = data[20:]
        entries, data = entry_unpacker(data, max_count=max_count)
        ret.entries = entries
        if truncate:
            return ret
        return ret, data


@dataclass
class DSEventEntry(SerializableDataclass):
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(default=0.0, metadata={'pack': lambda v: pack('>Q', int(v * 2**64)), 'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:])})
    size: int = field(default=0, repr=False, init=False, metadata={'fmt': '>I', 'value_from': lambda dc: len(dc.data)})
    data: bytes = field(default=b'', metadata={'length_from': 'size'})

def event_unpacker(data, /, max_count=None):
    entries = []
    count = 0
    while len(data) > 0 and (max_count is None or count < max_count):
        try:
            entry, data = DSEventEntry.from_bytes(data, truncate=False)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            break
            raise e
        entries.append(entry)
        count += 1
    return entries, data

@dataclass
class DSEvents(SerializableDataclass):
    version: int = field(default=0, metadata={'fmt': '>I'})
    timestamp: dt.datetime = field(default=dt.datetime.now(), metadata={'unpack': date_unpacker, 'pack': date_packer})
    timestamp_fraction: float = field(default=0.0, metadata={'pack': lambda v: pack('>Q', v * 2**64), 'unpack': lambda d: (unpack_from('>Q', d)[0] / 2**64, d[8:])})
    events: List[DSEventEntry] = field(default_factory=list, metadata={'unpack': lambda d: event_unpacker(d)})
    
    @classmethod
    def from_bytes(cls, data: bytes, *, max_count=None, truncate=True):
        ret = super().from_bytes(data[:20])
        data = data[20:]
        entries, data = event_unpacker(data, max_count=max_count)
        ret.entries = entries
        if truncate:
            return ret
        return ret, data
