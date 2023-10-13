#!/usr/bin/env python
# -*- coding: utf-8 -*-

from dataclasses import dataclass, field
import dataclasses
import enum
from enum import IntEnum, Enum, Flag, KEEP
from struct import pack, unpack_from, calcsize
import struct

from .serialization import dataclass_field_pack, dataclass_field_unpack

from typing import Optional, Union, Any, List, TYPE_CHECKING, cast, ClassVar, assert_type, Type, Protocol, runtime_checkable, overload, Literal
from types import FunctionType
from collections.abc import Callable

class ByteFlag(enum.IntFlag):
    @classmethod
    def _missing_(cls, value):
        if isinstance(value, bytes):
            endian: Literal['little', 'big'] = getattr(cls, 'endian', 'little')
            value = int.from_bytes(value, endian)
        return super()._missing_(value)

    def __bytes__(self, *args, **kwargs):
        length: int = getattr(self, 'length', self.value.bit_length() // 8 + 1)
        endian: Literal['little', 'big'] = getattr(self, 'endian', 'little')
        return int.to_bytes(self.value, length, endian)

    @classmethod
    def from_bytes(cls, data, /, truncate=True, length: Optional[int]=None):
        l: int = getattr(cls, 'length', 1) if length is None else length
        if len(data) < l:
            raise ValueError(f'Error Decoding {cls.__name__}: not enough data. Expected {length}. Got {len(data)}')
        ret = ByteFlag(data[:l])

        if truncate:
            return ret

        return ret, data[l:]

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


class SimpleConvDescMeta(type):
    _factory: FunctionType

    def __new__(metacls, name, bases, namespace, **kwargs): # pyright: ignore [reportSelfClsParameterName]
        if '_factory' not in namespace:
            factory = kwargs.get('factory', lambda x: x)
            if isinstance(factory, FunctionType) or isinstance(factory, type):
                namespace['_factory'] = factory
            else:
                raise TypeError(f'Provided factory is not of type \'function\' or \'type\', got {factory.__class__}')
        return super().__new__(metacls, name, bases, namespace)

class SimpleConvDesc(metaclass=SimpleConvDescMeta):
    def __init__(self, default, literal_default=False):
        self.default = default
        self.literal_default = literal_default

    def __set_name__(self, owner, name):
        self._name = "_" + name

    def __get__(self, obj, objtype=None):
        return getattr(obj, self._name)

    def __set__(self, obj, value):
        if value is self:
            value = self.default
            if self.literal_default:
                setattr(obj, self._name, value)
                return
        setattr(obj, self._name, self.__class__._factory(value))


class Battery():
    def __init__(self, val: Union['Battery', bytes, float, int], dec=None):
        self.value = 0

        if isinstance(val, Battery):
            val = val.value

        if isinstance(val, bytes):
            val = cast(int, unpack_from('>H', val)[0])

        if isinstance(val, float):
            self.i, self.d = Battery._float_to_int(val)
        elif isinstance(val, int):
            if dec is None:
                self.value = val
            else:
                self.i = val
                self.d = dec
        else:
            raise TypeError(f'{type(val)} not a valid type')

    @property
    def i(self) -> int:
        return self.value >> 8

    @i.setter
    def i(self, newval: int) -> None:
        self.value = (newval << 8) | (self.value & 0xff)

    @property
    def d(self) -> int:
        return 100 * (self.value & 0xff) //  256

    @d.setter
    def d(self, newval: int) -> None:
        self.value = (self.value & 0xff00) | (newval * 256 // 100)

    @classmethod
    def _float_to_int(cls, val: float) -> tuple[int, int]:
        i = int(val)
        d = int(100 * (val % 1))
        return i, d

    def __int__(self) -> int:
        return self.value

    def __float__(self):
        r = self.i + self.d / 100
        return r

    def __add__(self, other):
        if isinstance(other, float):
            return Battery(float(self) + other)
        elif isinstance(other, int):
            return Battery(int(self) + other)
        raise TypeError(f"unsupported operand type(s) for +: 'Battery' and '{other.__class__.__name}'")

    def __sub__(self, other):
        return self + -other

    @classmethod
    def from_bytes(cls, data: bytes, *, truncate=True):
        try:
            ret = Battery(data[:2])
            data = data[2:]
        except struct.error:
            raise ValueError(f'Error Decoding {cls.__name__}: not enough data')

        if truncate:
            return ret
        return ret, data

    def __bytes__(self):
        return pack('>H', int(self))

    def __repr__(self, as_tuple=False):
        if as_tuple:
            return f'Battery<{(self.i, self.d)}>'
        return f'Battery<{float(self):.2f}V>'


class BatteryConvDesc(SimpleConvDesc, factory=Battery):
    pass

@dataclass
class Packet:
    @classmethod
    def from_bytes(cls, data: bytes):
        dc_fields = dataclasses.fields(cls)

        rest = data
        out = {}
        for n, field in enumerate(dc_fields):
            if len(rest) == 0 and n != len(dc_fields) - 1:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}: out of data')
            try:
                out[field.name], rest = dataclass_field_unpack(field, rest)
            except struct.error:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}')

        return cls(**out)

    def __bytes__(self):
        d = b''
        for field in dataclasses.fields(self):
            d = d + dataclass_field_pack(self, field)
        return d

class Alliance(IntEnum):
    RED = 0
    BLUE = 1
    INVALID = 2

class AllianceConvDesc(SimpleConvDesc, factory=Alliance):
    pass

@dataclass
class AllianceStation:
    alliance: Union[Alliance, AllianceConvDesc] = field(default=AllianceConvDesc(default=None, literal_default=True), kw_only=True)
    position: int = field(default=0, kw_only=True)
    val: dataclasses.InitVar[Optional[int]] = None

    def __post_init__(self, val):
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
    def from_int(cls, v):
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
    def from_bytes(cls, data, *, truncate=False):
        return cls.from_int(data[0])

    def __int__(self):
        v = self.position
        if self.alliance == Alliance.RED:
            v -= 1
        if self.alliance == Alliance.BLUE:
            v += 2
        return v

    def __bytes__(self):
        return bytes([int(self)])


class TournamentLevel(IntEnum):
    MATCH_TEST = 0
    PRACTICE = 1
    QUALIFICATION = 2
    PLAYOFF = 3

#class Mode(IntEnum):
#    TELEOP = 0
#    TEST = 1
#    AUTONOMOUS = 2

class AllianceStationConvDesc(SimpleConvDesc, factory=AllianceStation):
    pass

class TournamentLevelConvDesc(SimpleConvDesc, factory=TournamentLevel):
    pass

