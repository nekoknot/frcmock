#!/usr/bin/env python

import dataclasses
import enum
import struct
from dataclasses import dataclass, field
from enum import IntEnum
from struct import pack, unpack_from
from typing import Literal, Optional, Self, cast

from .serialization import SerializableDataclass


class ByteFlag(enum.IntFlag):
    @classmethod
    def _missing_(cls, value: object) -> None:
        if isinstance(value, bytes):
            endian: Literal['little', 'big'] = getattr(cls, 'endian', 'little')
            value = int.from_bytes(value, endian)
        return super()._missing_(value)

    def __bytes__(self, *args: list, **kwargs: dict) -> bytes:
        length: int = getattr(self, 'length', self.value.bit_length() // 8 + 1)
        endian: Literal['little', 'big'] = getattr(self, 'endian', 'little')
        return int.to_bytes(self.value, length, endian)

    @classmethod
    def from_bytes_ex(
        cls, data: bytes, /, truncate: bool = True, length: int | None = None
    ) -> 'tuple[ByteFlag, bytes] | ByteFlag':
        _length: int = getattr(cls, 'length', 1) if length is None else length
        if len(data) < _length:
            raise ValueError(f'Error Decoding {cls.__name__}: not enough data. Expected {length}. Got {len(data)}')
        ret = cls(data[:_length])

        if truncate:
            return ret

        return ret, data[_length:]


class ControlByte(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    ESTOP = 128


class DSControlByte(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    FMS_CONNECTED = 8
    ESTOP = 128


class DSRequestByte(ByteFlag):
    REBOOT = 4
    RESTART_CODE = 8


class RobotStatusByte(ByteFlag):
    TEST = 1
    AUTONOMOUS = 2
    ENABLED = 4
    CODE_START = 8
    BROWNOUT = 16
    ESTOP = 128


class RobotTraceByte(ByteFlag):
    DISABLED = 1
    TELEOP_MODE = 2
    AUTON_MODE = 4
    TEST_MODE = 8
    IS_ROBORIO = 16
    ROBOT_CODE = 32


class DecimalShort:
    __slots__ = ['value', '_sigfigs']

    def __init__(self, val: 'Self | bytes | float | int', /, sigfigs: int | None = None) -> None:
        self.value = 0
        if not hasattr(self, '_sigfigs') and sigfigs is None:
            self._sigfigs = 2

        if not isinstance(val, (bytes, float, int)):
            val = val.value

        if isinstance(val, bytes):
            val = cast(int, unpack_from('>H', val)[0])

        if isinstance(val, float):
            self.value = round(val * 256)
        elif isinstance(val, int):
            self.value = val
        # else:
        #     raise TypeError(f'{type(val)!r} not a valid type')

    def __int__(self) -> int:
        return self.value

    def __float__(self) -> float:
        return self.value / 256

    def __add__(self, other: float | int) -> Self:
        if isinstance(other, float):
            return self.__class__(float(self) + other)
        elif isinstance(other, int):
            return self.__class__(int(self) + other)
        # raise TypeError(
        #     f'unsupported operand type(s) for +: {self.__class__.__name__!r} and {other.__class__.__name__!r}'
        # )

    def __sub__(self, other: int | float) -> Self:
        return self + -other

    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: bool = True) -> Self | tuple[Self, bytes]:
        try:
            ret = cls(data[:2])
            data = data[2:]
        except struct.error as err:
            raise ValueError(f'Error Decoding {cls.__name__!r}: not enough data') from err

        if truncate:
            return ret
        return ret, data

    def __bytes__(self) -> bytes:
        return pack('>H', int(self))

    def __repr__(self) -> str:
        return f'{self.__class__.__name__}<{self.value} | {round(float(self), self._sigfigs)}>'


class Battery(cast(type, DecimalShort)):
    def __repr__(self) -> str:
        return super().__repr__()[:-1] + 'V>'


@dataclass
class Packet(SerializableDataclass):
    pass
    # tags: list = field(default_factory=list)


#    @classmethod
#    def from_bytes(cls, data: bytes):
#        dc_fields = dataclasses.fields(cls)
#
#        rest = data
#        out = {}
#        for n, field in enumerate(dc_fields):
#            if len(rest) == 0 and n != len(dc_fields) - 1:
#                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}: out of data')
#            try:
#                out[field.name], rest = dataclass_field_unpack(field, rest)
#            except struct.error:
#                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}')
#
#        return cls(**out)
#
#    def __bytes__(self):
#        d = b''
#        for field in dataclasses.fields(self):
#            d = d + dataclass_field_pack(self, field)
#        return d


class Alliance(IntEnum):
    RED = 0
    BLUE = 1
    INVALID = 2


@dataclass
class AllianceStation:
    alliance: Alliance = field(default=Alliance.INVALID, kw_only=True)
    position: int = field(default=0, kw_only=True)
    val: dataclasses.InitVar[Optional[int]] = None

    def __post_init__(self, val: int | str | None) -> None:
        if val is not None:
            a = AllianceStation.from_int(int(val))
            self.alliance = a.alliance
            self.position = a.position

        if self.alliance is None:
            if self.position is not None:
                self.alliance = Alliance.INVALID
            else:
                self.alliance = Alliance.RED
                self.position = 1

    @classmethod
    def from_int(cls, v: int) -> 'AllianceStation':
        if v < 3:
            alliance = Alliance.RED
            position = v + 1
        elif v < 6:
            alliance = Alliance.BLUE
            position = v - 2
        else:
            alliance = Alliance.INVALID
            position = v

        return cls(alliance=alliance, position=position)

    @classmethod
    def from_bytes(cls, data: bytes, *, _truncate: bool = False) -> 'AllianceStation':
        return cls.from_int(data[0])

    def __int__(self) -> int:
        v = self.position
        if self.alliance == Alliance.RED:
            v -= 1
        if self.alliance == Alliance.BLUE:
            v += 2
        return v

    def __bytes__(self) -> bytes:
        return bytes([int(self)])


class MatchType(IntEnum):
    MATCH_TEST = 0
    PRACTICE = 1
    QUALIFICATION = 2
    ELIMINATIONS = 3


# class Mode(IntEnum):
#    TELEOP = 0
#    TEST = 1
#    AUTONOMOUS = 2
