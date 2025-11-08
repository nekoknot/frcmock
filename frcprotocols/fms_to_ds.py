#!/usr/bin/env python

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import IntEnum

from .common.base import AllianceStation, ByteFlag, MatchType, Packet
from .common.serialization import date_packer, date_unpacker, taglist_unpacker
from .common.tags import TagMeta, TCPTag, UDPTag, tagclass


class Control(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    ESTOP = 128


class StationStatus(IntEnum):
    GOOD = 0
    BAD = 1
    WAITING = 2


@tagclass
class FMStoDS_UDPTag(UDPTag, metaclass=TagMeta):
    pass


@tagclass
class FMStoDS_TCPTag(TCPTag, metaclass=TagMeta):
    pass


@tagclass
class TCPTag_EventCode(FMStoDS_TCPTag, idnum=0x14):
    size: int | None = field(
        init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)}
    )
    data: bytes = field(default=b'', metadata={'length_from': 'size'})


@tagclass
class TCPTag_StationInfo(FMStoDS_TCPTag, idnum=0x19):
    alliance_station: AllianceStation = field(default_factory=AllianceStation, metadata={'fmt': 'B'})
    status: StationStatus = field(default_factory=lambda: StationStatus(0), metadata={'fmt': 'B'})


@tagclass
class TCPTag_ChallengeQuestion(FMStoDS_TCPTag, idnum=0x1A):
    question_len: int | None = field(
        init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.question)}
    )
    question: bytes = field(default=b'Coolest robot EVER!!??', metadata={'length_from': 'question_len'})
    random_value: int = field(default=0, metadata={'fmt': '>H'})


@tagclass
class TCPTag_GameData(FMStoDS_TCPTag, idnum=0x1C):
    size: int | None = field(
        init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)}
    )
    data: bytes = field(default=b'', metadata={'length_from': 'size'})


@dataclass
class FMStoDS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    control: Control = field(default=Control(0), metadata={'pack': bytes, 'unpack': lambda d: (Control(d[0]), d[1:])})
    request: int = field(default=0, metadata={'fmt': 'B'})
    alliance_station: AllianceStation = field(default_factory=lambda: AllianceStation(0), metadata={'fmt': 'B'})
    match_type: MatchType = field(default=MatchType.PRACTICE, metadata={'fmt': 'B'})
    match_num: int = field(default=0, metadata={'fmt': '>H'})
    play_num: int = field(default=0, metadata={'fmt': 'B'})
    date: datetime = field(default=datetime(1900, 1, 1), metadata={'pack': date_packer, 'unpack': date_unpacker})
    remaining_time: int = field(default=0, metadata={'fmt': '>H'})
    tags: list[FMStoDS_UDPTag] = field(
        default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_UDPTag, d)}
    )


@dataclass
class FMStoDS_TCP(Packet):
    tags: list[FMStoDS_UDPTag] = field(
        default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(FMStoDS_TCPTag, d)}
    )
