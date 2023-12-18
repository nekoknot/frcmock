#!/usr/bin/env python
# -*- coding: utf-8 -*-

import dataclasses
from dataclasses import dataclass, field, fields
import struct
from struct import pack, unpack_from, calcsize

from typing import Optional, ClassVar, Union, Type, Any, cast

from .serialization import taglist_unpacker, SerializableDataclass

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

def tagclass(cls=None, /, *, repr=False, **kwargs):
    kwargs['repr'] = repr
    wrap = dataclass(None, **kwargs)
    if cls is None:
        return wrap
    return wrap(cls)


@dataclass
class Tag(SerializableDataclass):
    idnum: Optional[int] = field(kw_only=True, default=None, metadata={'fmt': 'B', 'repr_func': lambda x: f'0x{x:x}'})
    _idnum: ClassVar[int] = 0
    _sizefmt: ClassVar[str] = '>H'
    _tagtypes: ClassVar = None
    _unknowntag: ClassVar[Union['Tag', None]] = None

    def __post_init__(self):
        if self.idnum is None:
            self.idnum = self._idnum
        self.reformat_hex_fields = ['idnum']

    def __bytes__(self):
        d = b''
        for field in dataclasses.fields(self):
            d = d + self._field_pack(self, field)
        return pack(self._sizefmt, len(d)) + d

    def __len__(self):
        return len(bytes(self))

    @classmethod
    def from_bytes(cls: 'Type[Tag]', data, *, truncate=False):
        try:
            sz = unpack_from(cls._sizefmt, data)[0]
            if sz == 0:
                if truncate:
                    return cls()
                return None, data[calcsize(cls._sizefmt):]

            if sz == 0 or len(data) < sz:
                raise ValueError(f'Error Decoding {cls.__name__}: len(data) < size : size: {sz} | data: {data!r}')

            data = data[calcsize(cls._sizefmt):]
            idnum = data[0]

            unknown_tag = cls._unknowntag if cls._unknowntag is not None else cls
            if cls._tagtypes is None:
                cls._tagtypes = {}
            cls = cls._tagtypes.get(idnum, unknown_tag)

            fields: dict[str, Any] = {}

            #if cls == unknown_tag:
            #    fields['idnum'] = idnum

            dc_fields = dataclasses.fields(cls)

            rest = data[sz:]
            data = data[:sz]
            for field in dc_fields:
                fields[field.name], newdata = cls._field_unpack(field, data, prev_fields=fields)
                sz -= len(data) - len(newdata)
                data = newdata
                if len(data) == 0:
                    break
            if sz > 0:
                raise ValueError(f'Error Decoding {cls.__name__!r}: size {sz} incorrect length for tag')
        except struct.error as e:
            raise ValueError(f'Error Decoding {cls.__name__}: {e.args}')

        ret = cls() # pyright: ignore
        if ret is not None:
            for name, value in fields.items():
                setattr(ret, name, value)

        if truncate:
            return ret
        return ret, rest

    def to_bytes(self):
        return bytes(self)

    # https://stackoverflow.com/a/76732697
    def __repr__(self):
        rfields = (
            f'{name}={field.metadata.get("repr_func", repr)(value)}'
            for field in fields(self) if field.repr
            # This just assigns shorter names to code to improve readability above.
            # It's like the new assignment operator.
            for name, value in ((field.name, self.__getattribute__(field.name)),)
            )
        return f'{self.__class__.__name__}({", ".join(rfields)})'

class TagMeta(type):
    @classmethod
    def __prepare__(metacls, name, bases, **kwargs): # pyright: ignore [reportSelfClsParameterName]
        ns = {'_idnum': kwargs.get('idnum', 0)}
        ns.update(super().__prepare__(name, bases, **kwargs))
        return ns

    def __new__(metacls, name, bases, namespace, **kwargs): # pyright: ignore [reportSelfClsParameterName]
        return super().__new__(metacls, name, bases, namespace)

    def __init__(cls, name, bases, namespace, **kwargs):
        if 'notbase' in kwargs:
            default_base = bases[0]
        else:
            default_base = cls

        cls._parentbase = getattr(bases[0], '_parentbase', default_base)

        if 'idnum' in kwargs:
            base = cls._parentbase
            if getattr(base, '_tagtypes', None) is None:
                base._tagtypes = {}

            if base is None:
                raise TypeError('Failed to find base to register Tag {name!r} (0x{kwargs["idnum"]}:x) to')
            base._tagtypes[kwargs['idnum']] = cls
        return super().__init__(name, bases, namespace)


@tagclass
class TCPTag(Tag):
    _sizefmt = '>H'
    _unknowntag: ClassVar[Optional[Type[Tag]]]

@tagclass
class TCPTag_Unknown(TCPTag):
    data: bytes = b''

@tagclass
class UDPTag(Tag):
    _sizefmt = 'B'
    _unknowntag: ClassVar[Optional[Type[Tag]]]

@tagclass
class UDPTag_Unknown(UDPTag):
    data: bytes = b''

UDPTag._unknowntag = UDPTag_Unknown
TCPTag._unknowntag = TCPTag_Unknown
