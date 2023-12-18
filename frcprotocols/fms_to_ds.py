#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union, Optional

from datetime import datetime

import struct
from struct import pack, unpack_from

import dataclasses
from dataclasses import dataclass, field

from enum import IntEnum

from .common.base import ByteFlag, AllianceStation, MatchType, Packet, create_simple_conv
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker, date_packer, date_unpacker

@create_simple_conv
class Control(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    ESTOP = 128

@create_simple_conv
class StationStatus(IntEnum):
    GOOD = 0
    BAD = 1
    WAITING = 2

@tagclass
class FMStoDS_UDPTag(UDPTag,metaclass=TagMeta):
    pass
@tagclass
class FMStoDS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_EventCode(FMStoDS_TCPTag,idnum=0x14):
    size: Optional[int] = field(init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)})
    data: bytes = field(default=b'', metadata={'length_from': 'size'})

@tagclass
class TCPTag_StationInfo(FMStoDS_TCPTag,idnum=0x19):
    alliance_station: Union[AllianceStation, AllianceStation.convdesc] = field(default=AllianceStation.convdesc(default=AllianceStation()), metadata={'fmt': 'B'})
    status: Union[StationStatus, StationStatus.convdesc] = field(default=StationStatus.convdesc(0), metadata={'fmt': 'B'})

@tagclass
class TCPTag_ChallengeQuestion(FMStoDS_TCPTag,idnum=0x1a):
    question_len: Optional[int] = field(init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.question)})
    question: bytes = field(default=b'Coolest robot EVER!!??', metadata={'length_from': 'question_len'})
    random_value: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class TCPTag_GameData(FMStoDS_TCPTag,idnum=0x1c):
    size: Optional[int] = field(init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)})
    data: bytes = field(default=b'', metadata={'length_from': 'size'})

@dataclass
class FMStoDS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    control: Union[Control, Control.convdesc] = field(default=Control.convdesc(default=0), metadata={'pack': bytes, 'unpack': lambda d: (Control(d[0]), d[1:])})
    request: int = field(default=0, metadata={'fmt': 'B'})
    alliance_station: Union[AllianceStation, AllianceStation.convdesc] = field(default=AllianceStation.convdesc(default=0), metadata={'fmt': 'B'})
    match_type: Union[MatchType, MatchType.convdesc] = field(default=MatchType.convdesc(default=MatchType.PRACTICE), metadata={'fmt': 'B'})
    match_num: int = field(default=0, metadata={'fmt': '>H'})
    play_num: int = field(default=0, metadata={'fmt': 'B'})
    date: datetime = field(default=datetime(1900, 1, 1), metadata={'pack': date_packer, 'unpack': date_unpacker})
    remaining_time: int = field(default=0, metadata={'fmt': '>H'})
    tags: List[FMStoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_UDPTag, d)})

@dataclass
class FMStoDS_TCP(Packet):
    tags: List[FMStoDS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_TCPTag, d)})
