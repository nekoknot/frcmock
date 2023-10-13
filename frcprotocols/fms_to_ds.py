#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union

from datetime import datetime

import struct
from struct import pack, unpack_from

import dataclasses
from dataclasses import dataclass, field

from enum import IntEnum

from .common.base import ByteFlag, AllianceStation, AllianceStationConvDesc, TournamentLevel, TournamentLevelConvDesc, SimpleConvDesc, Packet
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker, date_packer, date_unpacker

class Control(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    ESTOP = 128

class ControlConvDesc(SimpleConvDesc, factory=Control):
    pass

class StationStatus(IntEnum):
    GOOD = 0
    BAD = 1
    WAITING = 2

class StationStatusConvDesc(SimpleConvDesc, factory=StationStatus):
    pass

@tagclass
class FMStoDS_UDPTag(UDPTag,metaclass=TagMeta):
    pass
@tagclass
class FMStoDS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_StationInfo(FMStoDS_TCPTag,idnum=0x19):
    alliance_station: Union[AllianceStation, AllianceStationConvDesc] = field(default=AllianceStationConvDesc(default=AllianceStation()), metadata={'fmt': 'B'})
    status: Union[StationStatus, StationStatusConvDesc] = field(default=StationStatusConvDesc(0), metadata={'fmt': 'B'})

@dataclass
class FMStoDS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    control: Union[Control, ControlConvDesc] = field(default=ControlConvDesc(default=0), metadata={'pack': bytes, 'unpack': lambda d: (Control(d[0]), d[1:])})
    request: int = field(default=0, metadata={'fmt': 'B'})
    alliance_station: Union[AllianceStation, AllianceStationConvDesc] = field(default=AllianceStationConvDesc(default=0), metadata={'fmt': 'B'})
    tournament_level: Union[TournamentLevel, TournamentLevelConvDesc] = field(default=TournamentLevelConvDesc(default=TournamentLevel.PRACTICE), metadata={'fmt': 'B'})
    match_num: int = field(default=0, metadata={'fmt': '>H'})
    play_num: int = field(default=0, metadata={'fmt': 'B'})
    date: datetime = field(default=datetime(1900, 1, 1), metadata={'pack': date_packer, 'unpack': date_unpacker})
    remaining_time: int = field(default=0, metadata={'fmt': '>H'})
    tags: List[FMStoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_UDPTag, d)})

@dataclass
class FMStoDS_TCP(Packet):
    tags: List[FMStoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_TCPTag, d)})
