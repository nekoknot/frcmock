#!/usr/bin/env python
# -*- coding: utf-8 -*-

from datetime import datetime
from typing import Protocol, overload, Union, Any, runtime_checkable, Optional, get_args, get_origin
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

def dataclass_field_pack(dc, field) -> bytes:
    val = dc.__getattribute__(field.name)
    if 'pack' in field.metadata:
        return field.metadata['pack'](val)
    elif isinstance(val, SimpleSerializable) or isinstance(val, bytes):
        return bytes(val)
    elif isinstance(val, str):
        encoding = field.metadata.get('encoding', 'utf-8')
        return val.encode(encoding)
    elif isinstance(val, list):
        return b''.join(map(bytes, val))
    elif 'fmt' in field.metadata:
        return pack(field.metadata['fmt'], val)
    raise TypeError(f'Field {field.name!r} of type {field.type!r} (value type: {type(val)!r}) is missing fmt or pack metadata')

def dataclass_field_unpack(field, data: bytes, prev_fields: Optional[dict[str, Any]]=None) -> tuple[Any, bytes]:
    if 'unpack' in field.metadata:
        ret = field.metadata['unpack'](data)
        if not ((isinstance(ret, tuple) and len(ret) == 2)):
            raise ValueError(f'Field {field.name!r} serializer failed to return valid tuple')
        val, data = ret
    elif 'fmt' in field.metadata:
        val = unpack_from(field.metadata['fmt'], data)[0]
        data = data[calcsize(field.metadata['fmt']):]
    elif field.type == bytes:
        l = len(data)
        if prev_fields is not None and 'len_field' in field.metadata:
            l = prev_fields[field.metadata['len_field']]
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


