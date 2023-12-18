#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union

import dataclasses

from dataclasses import dataclass, field

from .common.base import ByteFlag, Battery, create_simple_conv, Packet
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker

@create_simple_conv
class Status(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    CODE_START = 8
    BROWNOUT = 16
    ESTOP = 128

@create_simple_conv
class Trace(ByteFlag):
    DISABLED        = 0b00000001
    TELEOP_MODE     = 0b00000010
    AUTONOMOUS_MODE = 0b00000100
    TEST_MODE       = 0b00001000
    IS_ROBORIO      = 0b00010000
    ROBOT_CODE      = 0b00100000

@create_simple_conv
class Request(ByteFlag):
    DATE = 1
    DISABLE = 2

@tagclass
class RIOtoDS_UDPTag(UDPTag,metaclass=TagMeta):
    pass

from struct import unpack_from, pack
@tagclass
class UDPTag_JoystickOutput(RIOtoDS_UDPTag,idnum=0x01):
    outputs: int = field(default=0, metadata={'unpack': lambda d: (0, d) if not len(d) else (unpack_from('>I', d)[0], d[4:]), 'condition': lambda dc: (dc.outputs & dc.left_rumble & dc.right_rumble) != 0})
    left_rumble: int = field(default=0, metadata={'unpack': lambda d: (0, d) if not len(d) else (unpack_from('>H', d)[0], d[2:]), 'condition': lambda dc: (dc.outputs & dc.left_rumble & dc.right_rumble) != 0})
    right_rumble: int = field(default=0, metadata={'unpack': lambda d: (0, d) if not len(d) else (unpack_from('>H', d)[0], d[2:]), 'condition': lambda dc: (dc.outputs & dc.left_rumble & dc.right_rumble) != 0})

@tagclass
class UDPTag_DiskInfo(RIOtoDS_UDPTag,idnum=0x04):
    free_space: int = field(default=0, metadata={'fmt': '>Q'})

@tagclass
class UDPTag_RAMInfo(RIOtoDS_UDPTag,idnum=0x06):
    block: int = field(default=0, metadata={'fmt': '>I'})
    free_space: int = field(default=0, metadata={'fmt': '>I'})

@tagclass
class RIOtoDS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_ErrorData(RIOtoDS_TCPTag,idnum=0x00):
    msg: bytes = field(default=b'')

@tagclass
class TCPTag_VersionInfo(RIOtoDS_TCPTag,idnum=0x0a):
    versiontype: int = field(default=0, metadata={'fmt': '>I'})
    name_len: int  = field(default=0, init=False, repr=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.name)})
    name: bytes = field(default=b'', metadata={'length_from': 'name_len'})
    version_len: int  = field(default=0, init=False, repr=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.version)})
    version: bytes = field(default=b'', metadata={'length_from': 'version_len'})

@tagclass
class TCPTag_ErrorMessage(RIOtoDS_TCPTag,idnum=0x0b):
    timestamp: float = field(default=0.0, metadata={'fmt': '>f'})
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    reserved: int = field(default=1, metadata={'fmt': '>H'})
    errcode: int = field(default=0, metadata={'fmt': '>i'})
    flags: int = field(default=0, metadata={'fmt': 'B'})
    details_len: int = field(default=0, init=False, repr=False, metadata={'fmt': '>H', 'value_from': lambda dc: len(dc.details)})
    details: bytes = field(default=b'', metadata={'length_from': 'details_len'})
    location_len: int = field(default=0, init=False, repr=False, metadata={'fmt': '>H', 'value_from': lambda dc: len(dc.location)})
    location: bytes = field(default=b'', metadata={'length_from': 'location_len'})
    stack_len: int = field(default=0, init=False, repr=False, metadata={'fmt': '>H', 'value_from': lambda dc: len(dc.stack)})
    stack: bytes = field(default=b'', metadata={'length_from': 'stack_len'})

@tagclass
class TCPTag_ConsoleLine(RIOtoDS_TCPTag,idnum=0x0c):
    timestamp: float = field(default=0.0, metadata={'fmt': '>f'})
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    message: bytes = field(default=b'')#, metadata={'length_from': lambda x: })


@dataclass
class RIOtoDS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=1, metadata={'fmt': 'B'})
    status: Union[Status, Status.convdesc] = field(default=Status.convdesc(default=0))
    trace: Union[Trace, Trace.convdesc] = field(default=Trace.convdesc(default=0))
    battery: Union[Battery, Battery.convdesc] = field(default=Battery.convdesc(default=0.0))
    request: Union[Request, Request.convdesc] = field(default=Request.convdesc(default=0))
    tags: List[RIOtoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(RIOtoDS_UDPTag, d)})

@dataclass
class RIOtoDS_TCP(Packet):
    tags: List[RIOtoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(RIOtoDS_TCPTag, d)})


