#!/usr/bin/env python
# -*- coding: utf-8 -*-

import re
from typing import List, Union, Optional

import enum
from enum import Enum

import dataclasses
from dataclasses import dataclass, field

from struct import pack, unpack_from
import logging

from .common.base import ByteFlag, Battery, Packet, DecimalShort, create_simple_conv
from .common.tags import UDPTag, TCPTag, TagMeta, tagclass
from .common.serialization import taglist_unpacker, SimpleSerializable

@create_simple_conv
class Status(ByteFlag):
    AUTONOMOUS = 2
    ENABLED = 4
    RIO_PING = 8
    RADIO_PING = 16
    ROBOT_COMMS = 32
    BROWOUT = 64
    ESTOP = 128

@create_simple_conv
class VersionStatus(Enum):
    BAD = 0
    GOOD = 1
    PREFERRED = 2
    INVALID = -1
    _data = enum.nonmember(b'')

    def __bytes__(self):
        if self == self.INVALID:
            return self._data
        return (f'<{self.name.lower()}>').encode()

    @classmethod
    def from_bytes(cls, data, /, truncate=False):
        m = re.match(r'(<(?P<status>\w+)>)', data.decode())
        logger = logging.getLogger(__name__ + '.VersionStatus')
        if m is None:
            #logger.warning(f'Failed to parse {cls.__name__!r}: Data received: {data!r}')
            raise ValueError(f'Failed to parse {cls.__name__!r}: Data received: {data!r}')
            #ret = cls.INVALID
            #rest = data
        else:
            status = m.groupdict()['status']
            if hasattr(cls, status.upper()):
                ret = cls[status.upper()]
            else:
                #logger.warning(f'{cls.__name__!r}: Received weird status: {status!r}')
                raise ValueError(f'{cls.__name__!r}: Received weird status: {status!r}')
                #ret = cls.INVALID
                #ret._data = data[:len(status) + 2]

            rest = data[len(status)+2:]
        if truncate:
            return ret
        return ret, rest

    def __repr__(self):
        ret = super().__repr__()
        if self == self.INVALID:
            ret = ret[:-1] + f' | {self._data!r}>'
        return ret

@tagclass
class DStoFMS_UDPTag(UDPTag,metaclass=TagMeta):
    pass

@tagclass
class UDPTag_FieldRadioMetrics(DStoFMS_UDPTag,idnum=0x00):
    signal_strength: int = field(default=0, metadata={'fmt': 'B'})
    bandwidth_utilization: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class UDPTag_CommsMetric(DStoFMS_UDPTag,idnum=0x01):
    lost_packets: int = field(default=0, metadata={'fmt': '>H'})
    sent_packets: int = field(default=0, metadata={'fmt': '>H'})
    avg_trip_time: int = field(default=0, metadata={'fmt': 'B'})

@tagclass
class UDPTag_LaptopMetric(DStoFMS_UDPTag,idnum=0x02):
    battery_percent: int = field(default=0, metadata={'fmt': 'B'})
    cpu_percent: int = field(default=0, metadata={'fmt': 'B'})

@tagclass
class UDPTag_RobotRadioMetrics(DStoFMS_UDPTag,idnum=0x03):
    signal_strength: int = field(default=0, metadata={'fmt': 'B'})
    bandwidth_utilization: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class DStoFMS_TCPTag(TCPTag,metaclass=TagMeta):
    pass

@tagclass
class TCPTag_BaseVersionTag(DStoFMS_TCPTag, notbase=True):
    status: VersionStatus = field(default=VersionStatus.GOOD)
    #version: str = field(default='', metadata={'pack': str.encode, 'unpack': lambda data: (bytes.decode(data), b'')})
    version: bytes = field(default=b'')

@tagclass
class TCPTag_WPILibVersion(TCPTag_BaseVersionTag, idnum=0x00):
    pass

@tagclass
class TCPTag_RIOVersion(TCPTag_BaseVersionTag, idnum=0x01):
    pass

@tagclass
class TCPTag_DSVersion(TCPTag_BaseVersionTag, idnum=0x02):
    pass

@tagclass
class TCPTag_PDPVersion(TCPTag_BaseVersionTag, idnum=0x03):
    pass

@tagclass
class TCPTag_PCMVersion(TCPTag_BaseVersionTag, idnum=0x04):
    pass

@tagclass
class TCPTag_CANJagVersion(TCPTag_BaseVersionTag, idnum=0x05):
    pass

@tagclass
class TCPTag_CANTalonVersion(TCPTag_BaseVersionTag, idnum=0x06):
    pass

@tagclass
class TCPTag_ThirdPartyVersion(TCPTag_BaseVersionTag, idnum=0x07):
    pass

@tagclass
class TCPTag_LogData(DStoFMS_TCPTag,idnum=0x16):
    trip_time: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])})
    lost_packets: int = field(default=0, metadata={'fmt': 'B'})
    battery: Union[Battery, Battery.convdesc] = field(default=Battery.convdesc(default=0.0))
    cpu: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])})
    status: Union[Status, Status.convdesc] = field(default=Status.convdesc(default=0))
    can: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])})
    signaldb: int = field(default=0, metadata={'pack': lambda v: pack('B', v*2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])})
    bandwidth: Union[DecimalShort, DecimalShort.convdesc] = field(default=DecimalShort.convdesc(default=0.0))
    unknown: bytes = field(default=b'')


@tagclass
class TCPTag_TeamNumber(DStoFMS_TCPTag,idnum=0x18):
    number: int = field(default=0, metadata={'fmt': '>H'})

@tagclass
class TCPTag_ChallengeResponse(DStoFMS_TCPTag,idnum=0x1b):
    size: Optional[int] = field(init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)})
    data: bytes = field(default=b'', metadata={'length_from': 'size'})

@tagclass
class TCPTag_Ping(DStoFMS_TCPTag,idnum=0x1d):
    empty: int = field(default=0, init=False, repr=False, metadata={'fmt': 'B'})

@dataclass
class DStoFMS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    status: Union[Status, Status.convdesc] = field(default=Status.convdesc(default=0))
    team_num: int = field(default=0, metadata={'fmt': '>H'})
    battery: Union[Battery, Battery.convdesc] = field(default=Battery.convdesc(default=0.0))
    tags: List[DStoFMS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_UDPTag, d)})
    tags: List[DStoFMS_UDPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_UDPTag, d)})

@dataclass
class DStoFMS_TCP(Packet):
    tags: List[DStoFMS_TCPTag] = field(default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_TCPTag, d)})


