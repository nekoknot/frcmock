#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union

import dataclasses

from dataclasses import dataclass, field

from .common.base import ByteFlag, SimpleConvDesc, Packet, AllianceStation, AllianceStationConvDesc
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker

class Control(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    FMS_CONNECTED = 8
    ESTOP = 128

class ControlConvDesc(SimpleConvDesc, factory=Control):
    pass

class Request(ByteFlag):
    RESTART_CODE = 4
    REBOOT_RIO = 8

class RequestConvDesc(SimpleConvDesc, factory=Request):
    pass

@tagclass
class DStoRIO_UDPTag(UDPTag,metaclass=TagMeta):
    pass

@tagclass
class DStoRIO_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@dataclass
class DStoRIO_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=1, metadata={'fmt': 'B'})
    control: Union[Control, ControlConvDesc] = field(default=ControlConvDesc(default=0))
    request: Union[Request, RequestConvDesc] = field(default=RequestConvDesc(default=0))
    alliance_station: Union[AllianceStation, AllianceStationConvDesc] = field(default=AllianceStationConvDesc(default=0), metadata={'fmt': 'B'})
    tags: List[DStoRIO_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoRIO_UDPTag, d)})

@dataclass
class DStoRIO_TCP(Packet):
    tags: List[DStoRIO_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoRIO_TCPTag, d)})


