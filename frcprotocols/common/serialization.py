#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Protocol, overload, Union, Any, runtime_checkable, Optional, get_args, get_origin, Callable
import dataclasses

import struct
from struct import pack, unpack_from, calcsize

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .tags import Tag

@runtime_checkable
class SimpleSerializable(Protocol):

    #@overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: bool) -> Union[tuple[Any, bytes], 'SimpleSerializable']:
        ...

    #@overload
    #@classmethod
    #def from_bytes(cls, data: bytes) -> tuple[Any, bytes]:
    #    ...

    def __bytes__(self) -> bytes:
        ...

@dataclasses.dataclass
class SerializableDataclass:
    def __getattribute__(self, name):
        field = super().__getattribute__('__dataclass_fields__').get(name, None)
        val = super().__getattribute__(name)
        if field is not None:
            if 'value_from' in field.metadata:
                return field.metadata['value_from'](self)
        return val

    # def __setattr__(self, name, value):
    # #    field = self.__dataclass_fields__.get(name, None)
    # #    if field is not None:
    # #        len_field = field.metadata.get('length_from', None)
    # #        if len_field is not None and self._explicit.get(len_field, False):
    # #            super().__setattr__(len_field, len(value))
    #     super().__setattr__(name, value)

    @staticmethod
    def _field_pack(dc, field) -> bytes:
        val = dc.__getattribute__(field.name)
        #len_from = next((x for x in dataclasses.fields(dc) if x.metadata.get('length_from', None) == field.name), None)
        #if len_from is not None:
        #    val = len(dc.__getattribute__(len_from.name))
        if 'condition' in field.metadata:
            if not field.metadata['condition'](dc):
                return b''
        if 'pack' in field.metadata:
            if 'length_from' in field.metadata:
                return field.metadata['pack'](val, dc.__getattribute__(field.metadata['length_from']))
            return field.metadata['pack'](val)
        elif isinstance(val, bytes) and 'length_from' in field.metadata:
            length_from = field.metadata['length_from']
            if isinstance(length_from, Callable):
                len_val = length_from(dc)
            else:
                len_val = dc.__getattribute__(length_from)
            return val[:len_val]
        elif isinstance(val, SimpleSerializable):
            return bytes(val)
        elif isinstance(val, str):
            encoding = field.metadata.get('encoding', 'utf-8')
            return val.encode(encoding)
        elif isinstance(val, list):
            return b''.join(map(bytes, val))
        elif 'fmt' in field.metadata:
            return pack(field.metadata['fmt'], val)
        raise TypeError(f'Field {field.name!r} of type {field.type!r} (value type: {type(val)!r}) is missing fmt or pack metadata')

    @staticmethod
    def _field_unpack(field, data: bytes, prev_fields: Optional[dict[str, Any]]=None) -> tuple[Any, bytes]:
        if 'unpack' in field.metadata:
            if prev_fields is not None and 'length_from' in field.metadata:
                l = prev_fields[field.metadata['length_from']]
                ret = field.metadata['unpack'](data, l)
            else:
                ret = field.metadata['unpack'](data)
            if not ((isinstance(ret, tuple) and len(ret) == 2)):
                raise ValueError(f'Field {field.name!r} serializer failed to return valid tuple')
            val, data = ret
        elif 'fmt' in field.metadata:
            val = unpack_from(field.metadata['fmt'], data)[0]
            data = data[calcsize(field.metadata['fmt']):]
        elif field.type == bytes:
            l = len(data)
            if prev_fields is not None and 'length_from' in field.metadata:
                l = prev_fields[field.metadata['length_from']]
            val = data[:l]
            data = data[l:]
        else:
            typ = next((t for t in get_args(field.type) if isinstance(t, SimpleSerializable)), field.type)
            if not isinstance(typ, SimpleSerializable):
                raise TypeError(f'Field {field.name!r} of type {field.type!r} is missing fmt or pack metadata')
            ret = typ.from_bytes(data, truncate=False)
            if not ((isinstance(ret, tuple) and len(ret) == 2)):
                raise ValueError('Field {field.name!r} serializer failed to return valid tuple')
            val, data = ret
        return val, data

    @classmethod
    def from_bytes(cls, data: bytes, truncate=True):
        dc_fields = dataclasses.fields(cls)

        rest = data
        out = {}
        for n, field in enumerate(dc_fields):
            if len(rest) == 0 and n != len(dc_fields) - 1:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}: out of data')
            try:
                out[field.name], rest = cls._field_unpack(field, rest, prev_fields=out)
            except struct.error:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}')

        ret = cls() # pyright: ignore
        if ret is not None:
            for name, value in out.items():
                setattr(ret, name, value)
        if truncate:
            return ret

        return ret, rest

    def __bytes__(self):
        d = b''
        for field in dataclasses.fields(self):
            d = d + self._field_pack(self, field)
        return d


#@dataclasses.dataclass
#class Foo(SerializableDataclass):
#    size: Optional[int] = dataclasses.field(init=False, repr=False, default=None, metadata={'value_from': lambda dc: len(dc.bar), 'fmt': '>H'})
#    bar: bytes = dataclasses.field(default=b'', metadata={'length_from': lambda dc: dc.size})


def taglist_unpacker(tagbase, data) -> tuple[list['Tag'], bytes]:
    tags = []
    count = 0
    while len(data) > 0:
        try:
            tag, data = tagbase.from_bytes(data)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            raise e
        tags.append(tag)
        count += 1
    return tags, data

def date_packer(dt: datetime):
    if dt.year < 1900 or dt.year >= (1900 + 256):
        raise ValueError('Error Encoding Date: year must be between 1900 and 2155 inclusive')
    return pack('>IBBBBBB', dt.microsecond, dt.second, dt.minute, dt.hour, dt.day, dt.month - 1, dt.year - 1900)

def date_unpacker(data: bytes, tzinfo=None) -> tuple[datetime, bytes]:
    if len(data) < 10:
        raise ValueError(f'Error Decoding Date: not enough data')
    microsecond, second, minute, hour, day, month, year = unpack_from('>IBBBBBB', data)
    return datetime(year + 1900, month + 1, day, hour, minute, second, microsecond, tzinfo), data[10:]


