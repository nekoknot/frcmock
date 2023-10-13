#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union

import dataclasses

from dataclasses import dataclass, field

from .common.base import ByteFlag, Battery, BatteryConvDesc, SimpleConvDesc, Packet
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker

class Status(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    RIO_PING = 8
    RADIO_PING = 16
    ROBOT_COMMS = 32
    ESTOP = 128

class StatusConvDesc(SimpleConvDesc, factory=Status):
    pass

@tagclass
class DStoFMS_UDPTag(UDPTag,metaclass=TagMeta):
    pass

@tagclass
class DStoFMS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_TeamNumber(DStoFMS_TCPTag,idnum=0x18):
    number: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class TCPTag_Ping(DStoFMS_TCPTag,idnum=0x1d):
    empty: int = field(default=0, init=False, repr=False, metadata={'fmt': 'B'})

@dataclass
class DStoFMS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    status: Union[Status, StatusConvDesc] = field(default=StatusConvDesc(default=0))
    team_num: int = field(default=0, metadata={'fmt': '>H'})
    battery: Union[Battery, BatteryConvDesc] = field(default=BatteryConvDesc(default=0.0))
    tags: List[DStoFMS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_UDPTag, d)})

@dataclass
class DStoFMS_TCP(Packet):
    tags: List[DStoFMS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_TCPTag, d)})


