#!/usr/bin/env python

import enum
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum
from struct import pack, unpack_from

from .common.base import Battery, ByteFlag, DecimalShort, Packet
from .common.serialization import taglist_unpacker
from .common.tags import TagMeta, TCPTag, UDPTag, tagclass


class Status(ByteFlag):
    AUTONOMOUS = 2
    ENABLED = 4
    RIO_PING = 8
    RADIO_PING = 16
    ROBOT_COMMS = 32
    BROWOUT = 64
    ESTOP = 128


class VersionStatus(Enum):
    BAD = 0
    GOOD = 1
    PREFERRED = 2
    INVALID = -1
    _data = enum.nonmember(b'')

    def __bytes__(self) -> bytes:
        if self == self.INVALID:
            return self._data
        return (f'<{self.name.lower()}>').encode()

    @classmethod
    def from_bytes(cls, data: bytes, /, truncate: bool = False) -> 'tuple[VersionStatus, bytes] | VersionStatus':
        m = re.match(r'(<(?P<status>\w+)>)', data.decode())
        # logger = logging.getLogger(__name__ + '.VersionStatus')
        if m is None:
            # logger.warning(f'Failed to parse {cls.__name__!r}: Data received: {data!r}')
            raise ValueError(f'Failed to parse {cls.__name__!r}: Data received: {data!r}')
            # ret = cls.INVALID
            # rest = data
        else:
            status = m.groupdict()['status']
            if hasattr(cls, status.upper()):
                ret = cls[status.upper()]
            else:
                # logger.warning(f'{cls.__name__!r}: Received weird status: {status!r}')
                raise ValueError(f'{cls.__name__!r}: Received weird status: {status!r}')
                # ret = cls.INVALID
                # ret._data = data[:len(status) + 2]

            rest = data[len(status) + 2 :]
        if truncate:
            return ret
        return ret, rest

    def __repr__(self) -> str:
        ret = super().__repr__()
        if self == self.INVALID:
            ret = ret[:-1] + f' | {self._data!r}>'
        return ret


@tagclass
class DStoFMS_UDPTag(UDPTag, metaclass=TagMeta):
    pass


@tagclass
class UDPTag_FieldRadioMetrics(DStoFMS_UDPTag, idnum=0x00):
    signal_strength: int = field(default=0, metadata={'fmt': 'B'})
    bandwidth_utilization: int = field(default=0, metadata={'fmt': '>H'})


@tagclass
class UDPTag_CommsMetric(DStoFMS_UDPTag, idnum=0x01):
    lost_packets: int = field(default=0, metadata={'fmt': '>H'})
    sent_packets: int = field(default=0, metadata={'fmt': '>H'})
    avg_trip_time: int = field(default=0, metadata={'fmt': 'B'})


@tagclass
class UDPTag_LaptopMetric(DStoFMS_UDPTag, idnum=0x02):
    battery_percent: int = field(default=0, metadata={'fmt': 'B'})
    cpu_percent: int = field(default=0, metadata={'fmt': 'B'})


@tagclass
class UDPTag_RobotRadioMetrics(DStoFMS_UDPTag, idnum=0x03):
    signal_strength: int = field(default=0, metadata={'fmt': 'B'})
    bandwidth_utilization: int = field(default=0, metadata={'fmt': '>H'})


@tagclass
class DStoFMS_TCPTag(TCPTag, metaclass=TagMeta):
    pass


@tagclass(notbase=True)
class TCPTag_BaseVersionTag(DStoFMS_TCPTag):
    status: VersionStatus = field(default=VersionStatus.GOOD)
    # version: str = field(default='', metadata={'pack': str.encode, 'unpack': lambda data: (bytes.decode(data), b'')})
    version: bytes = field(default=b'')


@tagclass(idnum=0x00)
class TCPTag_WPILibVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x01)
class TCPTag_RIOVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x02)
class TCPTag_DSVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x03)
class TCPTag_PDPVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x04)
class TCPTag_PCMVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x05)
class TCPTag_CANJagVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x06)
class TCPTag_CANTalonVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x07)
class TCPTag_ThirdPartyVersion(TCPTag_BaseVersionTag):
    pass


@tagclass(idnum=0x16)
class TCPTag_LogData(DStoFMS_TCPTag):
    trip_time: int = field(
        default=0,
        metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])},
    )
    lost_packets: int = field(default=0, metadata={'fmt': 'B'})
    battery: Battery = field(default=Battery(0.0))
    cpu: int = field(
        default=0,
        metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])},
    )
    status: Status = field(default=Status(0))
    can: int = field(
        default=0,
        metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])},
    )
    signaldb: int = field(
        default=0,
        metadata={'pack': lambda v: pack('B', v * 2), 'unpack': lambda d: (unpack_from('B', d[0])[0] // 2, d[1:])},
    )
    bandwidth: DecimalShort = field(default=DecimalShort(0.0))
    unknown: bytes = field(default=b'')


@tagclass(idnum=0x18)
class TCPTag_TeamNumber(DStoFMS_TCPTag):
    number: int = field(default=0, metadata={'fmt': '>H'})


@tagclass(idnum=0x1B)
class TCPTag_ChallengeResponse(DStoFMS_TCPTag):
    size: int | None = field(
        init=False, repr=False, default=None, metadata={'fmt': 'B', 'value_from': lambda dc: len(dc.data)}
    )
    data: bytes = field(default=b'', metadata={'length_from': 'size'})


@tagclass(idnum=0x1D)
class TCPTag_Ping(DStoFMS_TCPTag):
    empty: int = field(default=0, init=False, repr=False, metadata={'fmt': 'B'})


@dataclass
class DStoFMS_UDP(Packet):
    seqnum: int = field(default=0, metadata={'fmt': '>H'})
    commversion: int = field(default=0, metadata={'fmt': 'B'})
    status: Status = field(default=Status(0))
    team_num: int = field(default=0, metadata={'fmt': '>H'})
    battery: Battery = field(default=Battery(0.0))
    tags: Sequence[DStoFMS_UDPTag] = field(
        default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_UDPTag, d)}
    )


@dataclass
class DStoFMS_TCP(Packet):
    tags: Sequence[DStoFMS_TCPTag] = field(
        default_factory=list, metadata={'unpack': lambda d: taglist_unpacker(DStoFMS_TCPTag, d)}
    )
