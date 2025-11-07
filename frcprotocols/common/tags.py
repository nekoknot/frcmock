#!/usr/bin/env python

import dataclasses
import struct
from dataclasses import dataclass, field, fields
from struct import calcsize, pack, unpack_from
from typing import Callable, ClassVar, Union, Self

from .serialization import SerializableDataclass


def register_tag(idnum):
    def wrapper(tag):
        # Hacky?
        tag._idnum = idnum
        b = None
        for b in tag.__mro__[1:]:
            if not (hasattr(b, 'notbase') and b._notbase == True):
                break
        if b is None:
            raise TypeError('Failed to find base for tag')
        b._tagtypes[idnum] = tag
        return tag

    return wrapper


def tagclass(cls: type | None = None, /, *, repr: bool = False, **kwargs: dict[str, object]) -> Callable | type:
    kwargs['repr'] = repr
    wrap = dataclass(None, **kwargs)
    if cls is None:
        return wrap
    return wrap(cls)


@dataclass
class Tag(SerializableDataclass):
    idnum: int | None = field(kw_only=True, default=None, metadata={'fmt': 'B', 'repr_func': lambda x: f'0x{x:x}'})
    _idnum: ClassVar[int] = 0
    _sizefmt: ClassVar[str] = '>H'
    _tagtypes: ClassVar = None
    _unknowntag: ClassVar[Union['Tag', None]] = None

    def __post_init__(self) -> None:
        if self.idnum is None:
            self.idnum = self._idnum
        self.reformat_hex_fields = ['idnum']

    def __bytes__(self) -> bytes:
        d = b''
        for field_ in dataclasses.fields(self):
            d += self._field_pack(self, field_)
        return pack(self._sizefmt, len(d)) + d

    def __len__(self) -> int:
        return len(bytes(self))

    @classmethod
    def from_bytes(cls: 'type[Tag]', data: bytes, truncate: bool = False) -> 'Tag | tuple[Tag | None, bytes]':
        try:
            sz = unpack_from(cls._sizefmt, data)[0]
            if sz == 0:
                if truncate:
                    return cls()
                return None, data[calcsize(cls._sizefmt) :]

            if sz == 0 or len(data) < sz:
                raise ValueError(f'Error Decoding {cls.__name__}: len(data) < size : size: {sz} | data: {data!r}')

            data = data[calcsize(cls._sizefmt) :]
            idnum = data[0]

            unknown_tag = cls._unknowntag if cls._unknowntag is not None else cls
            if cls._tagtypes is None:
                cls._tagtypes = {}
            cls_ = cls._tagtypes.get(idnum, unknown_tag)

            fields: dict[str, object] = {}

            # if cls == unknown_tag:
            #    fields['idnum'] = idnum

            dc_fields = dataclasses.fields(cls_)

            rest = data[sz:]
            data = data[:sz]
            for field in dc_fields:
                fields[field.name], newdata = cls_._field_unpack(field, data, prev_fields=fields)
                sz -= len(data) - len(newdata)
                data = newdata
                if len(data) == 0:
                    break
            if sz > 0:
                raise ValueError(f'Error Decoding {cls_.__name__!r}: size {sz} incorrect length for tag')
        except struct.error as err:
            raise ValueError(f'Error Decoding {cls.__name__}: {err.args}') from err

        ret = cls()  # pyright: ignore
        if ret is not None:
            for name, value in fields.items():
                setattr(ret, name, value)

        if truncate:
            return ret
        return ret, rest

    def to_bytes(self) -> bytes:
        return bytes(self)

    # https://stackoverflow.com/a/76732697
    def __repr__(self) -> str:
        rfields = (
            f'{name}={field.metadata.get("repr_func", repr)(value)}'
            for field in fields(self)
            if field.repr
            # This just assigns shorter names to code to improve readability above.
            # It's like the new assignment operator.
            for name, value in ((field.name, self.__getattribute__(field.name)),)
        )
        return f'{self.__class__.__name__}({", ".join(rfields)})'


class TagMeta(type):
    @classmethod
    def __prepare__(metacls, name: str, bases: tuple[type], /, **kwargs: dict):  # pyright: ignore [reportSelfClsParameterName]
        ns = {'_idnum': kwargs.get('idnum', 0)}
        ns.update(super().__prepare__(name, bases, **kwargs))
        return ns

    def __new__(metacls, name: str, bases: tuple[type], namespace, /, **kwargs: dict) -> None:  # pyright: ignore [reportSelfClsParameterName]
        return super().__new__(metacls, name, bases, namespace)

    def __init__(cls, name: str, bases: tuple[type], namespace, /, **kwargs: dict):
        default_base = bases[0] if 'notbase' in kwargs else cls

        cls._parentbase = getattr(bases[0], '_parentbase', default_base)

        if 'idnum' in kwargs:
            base = cls._parentbase
            if getattr(base, '_tagtypes', None) is None:
                base._tagtypes = {}

            if base is None:
                raise TypeError('Failed to find base to register Tag {name!r} (0x{kwargs["idnum"]}:x) to')
            base._tagtypes[kwargs['idnum']] = cls
        super().__init__(name, bases, namespace)


@tagclass
class TCPTag(Tag):
    _sizefmt = '>H'
    _unknowntag: ClassVar[Tag | None]


@tagclass
class TCPTag_Unknown(TCPTag):
    data: bytes = b''


@tagclass
class UDPTag(Tag):
    _sizefmt = 'B'
    _unknowntag: ClassVar[Tag | None]


@tagclass
class UDPTag_Unknown(UDPTag):
    data: bytes = b''


UDPTag._unknowntag = UDPTag_Unknown
TCPTag._unknowntag = TCPTag_Unknown
