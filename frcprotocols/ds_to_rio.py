#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Union, Optional

import struct
from datetime import datetime
import dataclasses
from dataclasses import dataclass, field
from bitstring import BitArray

from .common.base import ByteFlag, create_simple_conv, Packet, AllianceStation
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker, date_packer, date_unpacker


@create_simple_conv
class Control(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    FMS_CONNECTED = 8
    ESTOP = 128

@create_simple_conv
class MatchType(ByteFlag):
    NONE = 0
    PRACTICE = 1
    QUALIFICATION = 2
    ELIMINATIONS = 3

@create_simple_conv
class Request(ByteFlag):
    REQUEST_VERSION = 1 << 0
    RESTART_CODE = 1 << 2
    REBOOT_RIO = 1 << 3
    CODE_START_ACK = 1 << 4


@tagclass
class DStoRIO_UDPTag(UDPTag,metaclass=TagMeta):
    pass

@tagclass
class UDPTag_Countdown(DStoRIO_UDPTag,idnum=0x07):
    countdown: float = field(default=0, metadata={'fmt': '>f'})

@tagclass
class UDPTag_Joystick(DStoRIO_UDPTag,idnum=0x0c):
    axis_count: int = field(default=0, init=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.axes)})
    axes: list[int] = field(default_factory=list, metadata=
                            {'pack': lambda x, count: b''.join(map(lambda y: struct.pack('b', y), x)),
                             'unpack': lambda data, count: (list(struct.unpack_from('b' * count, data[:count])), data[count:]),
                             'length_from': 'axis_count'})
    button_count: int = field(default=0, init=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.buttons)})
    buttons: list[bool] = field(default_factory=list, metadata=
                                {'pack': lambda x, count: BitArray(x).uint.to_bytes((count + 7) // 8),
                                 'unpack': lambda data, count: (list(BitArray(data[:(count + 7) // 8])[-count:][::-1]), data[(count + 7) // 8:]),
                             'length_from': 'button_count'})
    pov_count: int = field(default=0, init=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.povs)})
    povs: list[int] = field(default_factory=list, metadata=
                            {'pack': lambda x, count: b''.join(map(lambda y: struct.pack('>H', y), x)),
                            'unpack': lambda data, count: (list(struct.unpack_from('>' + ('H' * count), data)), data[2*count:]),
                            'length_from': 'pov_count'})

@tagclass
class UDPTag_Date(DStoRIO_UDPTag,idnum=0x0f):
    date: datetime = field(default=datetime(1900, 1, 1), metadata={'pack': date_packer, 'unpack': date_unpacker})

@tagclass
class UDPTag_Timezone(DStoRIO_UDPTag,idnum=0x10):
    tz: bytes = field(default=b'UTC')

@tagclass
class DStoRIO_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_JoystickDescriptor(DStoRIO_TCPTag,idnum=0x02):
    index: int = field(default=0, metadata={'fmt': 'B'})
    is_xbox: int = field(default=0, metadata={'fmt': 'B'})
    jstype: int = field(default=0, metadata={'fmt': 'b'})
    name_len: int = field(init=False, repr=False, default=0, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.name)})
    name: bytes = field(default=b'', metadata={'length_from': 'name_len'})
    axis_count: int = field(default=0, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.axis_types)})
    axis_types: bytes = field(default=b'', metadata={'length_from': 'axis_count'})
    button_count: int = field(default=0, metadata={'fmt': 'B'})
    pov_count: int = field(default=0, metadata={'fmt': 'B'})

# Unused
@tagclass
class TCPTag_MatchInfoOld(DStoRIO_TCPTag,idnum=0x03):
    competition_len: int = field(default=0, init=False, repr=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.competition)})
    competition: bytes = field(default=b'', metadata={'length_from': 'competition_len'})
    match_types: bytes = field(default=b'', metadata={'unpack': lambda data: (data[0], data[1:])})
    match_num: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class TCPTag_MatchInfo(DStoRIO_TCPTag,idnum=0x07):
    competition_len: int = field(default=0, init=False, repr=False, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.competition)})
    competition: bytes = field(default=b'', metadata={'length_from': 'competition_len'})
    match_type: Union[MatchType, MatchType.convdesc] = field(default=MatchType.convdesc(default=0), metadata={'fmt': 'B'})
    match_num: int = field(default=0, metadata={'fmt': '>H'})
    play_num: int = field(default=0, metadata={'fmt': 'B'})

@tagclass
class TCPTag_GameData(DStoRIO_TCPTag,idnum=0x0e):
    data: bytes = field(default=b'')

@dataclass
class DStoRIO_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=1, metadata={'fmt': 'B'})
    control: Union[Control, Control.convdesc] = field(default=Control.convdesc(default=0))
    request: Union[Request, Request.convdesc] = field(default=Request.convdesc(default=0))
    alliance_station: Union[AllianceStation, AllianceStation.convdesc] = field(default=AllianceStation.convdesc(default=0), metadata={'fmt': 'B'})
    tags: List[DStoRIO_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoRIO_UDPTag, d)})

@dataclass
class DStoRIO_TCP(Packet):
    tags: List[DStoRIO_TCPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoRIO_TCPTag, d)})


