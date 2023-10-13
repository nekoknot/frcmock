#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union

import dataclasses

from dataclasses import dataclass, field

from .common.base import ByteFlag, Battery, BatteryConvDesc, SimpleConvDesc, Packet, AllianceStation, AllianceStationConvDesc
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker

class Status(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    CODE_START = 8
    BROWNOUT = 32
    ESTOP = 128

class StatusConvDesc(SimpleConvDesc, factory=Status):
    pass

class Trace(ByteFlag):
    DISABLED        = 0b00000001
    TELEOP_MODE     = 0b00000010
    AUTONOMOUS_MODE = 0b00000100
    TEST_MODE       = 0b00001000
    ROBOT_CODE      = 0b00010000
    IS_ROBORIO      = 0b00100000

class TraceConvDesc(SimpleConvDesc, factory=Trace):
    pass

@tagclass
class RIOtoDS_UDPTag(UDPTag,metaclass=TagMeta):
    pass

@tagclass
class RIOtoDS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@dataclass
class RIOtoDS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=1, metadata={'fmt': 'B'})
    status: Union[Status, StatusConvDesc] = field(default=StatusConvDesc(default=0))
    trace: Union[Trace, TraceConvDesc] = field(default=TraceConvDesc(default=0))
    battery: Union[Battery, BatteryConvDesc] = field(default=BatteryConvDesc(default=0.0))
    request_date: int = field(default=0, metadata={'fmt': 'B'})
    alliance_station: Union[AllianceStation, AllianceStationConvDesc] = field(default=AllianceStationConvDesc(default=0), metadata={'fmt': 'B'})
    tags: List[RIOtoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(RIOtoDS_UDPTag, d)})

@dataclass
class RIOtoDS_TCP(Packet):
    tags: List[RIOtoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(RIOtoDS_TCPTag, d)})


