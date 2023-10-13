#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio
from typing import Optional, Any
from struct import unpack_from
import struct
from enum import Enum

from scapy.all import Field, Packet, IntField, ByteField, LenField, XByteField, StrFixedLenField

_tag_unknown = None

class CallbackProtocol(asyncio.BaseProtocol):
    def __init__(self, connection_cb, received_cb):
        self.connection_cb = connection_cb
        self.received_cb = received_cb

    def connection_made(self, transport):
        self.connection_cb(transport)

    def datagram_received(self, data, addr):
        self.received_cb(data, addr)



# Fill fields with defaults
class FilledPacket(Packet):
    def __init__(self, _pkt=None, *args, **kwargs):
        super().__init__(_pkt, *args, **kwargs)
        for f in self.fields_desc:
            self.fields[f.name] = self.getfieldval(f.name)

class AllianceStation(Enum):
    RED1 = 0
    RED2 = 1
    RED3 = 2
    BLUE1 = 3
    BLUE2 = 4
    BLUE3 = 5

class TournamentLevel(Enum):
    MATCH_TEST = 0
    PRACTICE = 1
    QUALIFICATION = 2
    PLAYOFF = 3

class StationStatus(Enum):
    GOOD = 0
    BAD = 1
    WAITING = 2

class BatteryField(Field):
    def __init__(self, name, default):
        super().__init__(name, default, '>H')

    def any2i(self, pkt, x):
        # type: (Optional[Packet], Any) -> Any
        if x is None:
            return 0
        elif isinstance(x, tuple):
            i, d = x
            return (i << 8) + (d * 256 // 100)
        elif isinstance(x, bytes):
            return unpack_from('>H', x)
        elif isinstance(x, float):
            i = int(x)
            d = int((x % 1) * 100)
            return (i << 8) + (d * 256 // 100)
        elif isinstance(x, int):
            return x
        elif isinstance(x, list):
            return [self.h2i(pkt, n) for n in x]
        return x

    def i2h(self, pkt, x):
        # type: (Optional[Packet], Optional[int]) -> float
        if x is None: # and pkt is not None:
            return 0.0
        return (x >> 8) + ((x & 0xff) / 256)

    def i2m(self, pkt, x):
          # type: (Optional[Packet], Optional[int]) -> bytes
        if x is None:
            return b'\0\0'
        return x

class DatePacket(FilledPacket):
    def __init__(self, _pkt=b"\0"*10, *args, **kwargs):
        super().__init__(_pkt, *args, **kwargs)

    name = 'DatePacket'
    fields_desc = [
        IntField('ms', 1),
        ByteField('second', 0),
        ByteField('minute', 0),
        ByteField('hour', 0),
        ByteField('day', 0),
        ByteField('month', 0),
        ByteField('year', 0)
    ]

class TagPacketMeta:
    @classmethod
    def __prepare__(cls, bases, **kwargs):
        return cls()

class TagPacket(FilledPacket):
    __slots__ = ['idnum']
    sizefmt = '>H'

    fields_desc = [
        LenField('size', None, sizefmt, adjust=lambda x: x-1),
        XByteField('id', 0x00),
    ]

    def __new__(cls, *args, **kwargs):
        cls._TagTypes.update(TagPacket._TagTypes)
        print('!')
        return super().__new__(cls)#, *args, **kwargs)

    #def pre_dissect(self, s):
    #    print(f'Updating to {self.sizefmt}')
    #    self.fields_desc[0].fmt = self.sizefmt
    #    return s

    def __init_subclass__(cls, /, **kwargs):
        print(7, cls, kwargs, cls.sizefmt)
        super().__init_subclass__(**kwargs)
        cls._TagTypes = cls._TagTypes.copy()
        cls.fields_desc[0].fmt = cls.sizefmt

    def guess_payload_class(self, payload):
        print(0, self, payload)
        return self.__class__._TagTypes.get(self.id, self.__class__._TagTypes[-1])

    def extract_padding(self, s):
        if self.underlayer is None: # Hacky
            return b"", s
        return s, None

    @classmethod
    def _next_cls_cb(cls, lst, pkt, cur, remain):
        print(0, cls, lst, cur, remain)
        try:
            sz, numid = unpack_from(cls.sizefmt + 'B', remain)
            print(1, sz, numid)
        except struct.error:
            return None
            
        if len(remain) < (sz + struct.calcsize(cls.sizefmt + 'B') - 1):
            print('Not enough')
            return None
        c = cls._TagTypes.get(numid, cls._TagTypes[-1])
        print(2, c)
        return c

    _TagTypes = {}

def register_tag(idnum):
    def wrapper(tag):
        tag.idnum = idnum
        # Hacky?
        tag.__mro__[1]._TagTypes[idnum] = tag
        return tag
    return wrapper

@register_tag(-1)
class TagUnknown(TagPacket):
    name = 'Tag_Unknown'
    fields_desc = [
        StrFixedLenField('data', b'', length_from=lambda pkt: pkt.underlayer.size - 1)
    ]

#_tag_unknown = TagUnknown
