#!/usr/bin/env python

from __future__ import annotations

import dataclasses
import struct
from datetime import datetime, tzinfo
from struct import calcsize, pack, unpack_from
from typing import TYPE_CHECKING, Callable, Literal, Protocol, Self, get_args, overload, runtime_checkable

if TYPE_CHECKING:
    from .tags import Tag


@runtime_checkable
class SimpleSerializable(Protocol):
    @overload
    @classmethod
    def from_bytes(cls, data: bytes, *, truncate: bool) -> Self | tuple[object, bytes]: ...

    @overload
    @classmethod
    def from_bytes(cls, data: bytes) -> tuple[object, bytes]: ...

    def __bytes__(self) -> bytes: ...


@dataclasses.dataclass
class SerializableDataclass:
    def __getattribute__(self, name: str) -> object:
        field = super().__getattribute__('__dataclass_fields__').get(name, None)
        val = super().__getattribute__(name)
        if field is not None and 'value_from' in field.metadata:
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
    def _field_pack(dc: SerializableDataclass, field: dataclasses.Field[object]) -> bytes:  # noqa: PLR0911
        val = getattr(dc, field.name)
        # val = dc.__getattribute__(field.name)
        # len_from = next((x for x in dataclasses.fields(dc) if x.metadata.get('length_from', None) == field.name),
        # None)
        # if len_from is not None:
        #    val = len(dc.__getattribute__(len_from.name))
        if 'condition' in field.metadata and not field.metadata['condition'](dc):
            return b''
        if 'pack' in field.metadata:
            if 'length_from' in field.metadata:
                return field.metadata['pack'](val, getattr(dc, field.metadata['length_from']))
                # return field.metadata['pack'](val, dc.__getattribute__(field.metadata['length_from']))
            return field.metadata['pack'](val)
        elif isinstance(val, bytes) and 'length_from' in field.metadata:
            length_from = field.metadata['length_from']
            len_val = length_from(dc) if isinstance(length_from, Callable) else getattr(dc, length_from)
            # len_val = length_from(dc) if isinstance(length_from, Callable) else dc.__getattribute__(length_from)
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
        raise TypeError(
            f'Field {field.name!r} of type {field.type!r} (value type: {type(val)!r}) is missing fmt or pack metadata'
        )

    @staticmethod
    def _field_unpack(
        field: dataclasses.Field, data: bytes, prev_fields: dict[str, object] | None = None
    ) -> tuple[object, bytes]:
        if 'unpack' in field.metadata:
            if prev_fields is not None and 'length_from' in field.metadata:
                length = prev_fields[field.metadata['length_from']]
                ret = field.metadata['unpack'](data, length)
            else:
                ret = field.metadata['unpack'](data)
            if not (isinstance(ret, tuple) and len(ret) == 2):
                raise ValueError(f'Field {field.name!r} serializer failed to return valid tuple')
            val, data = ret
        elif 'fmt' in field.metadata:
            val = unpack_from(field.metadata['fmt'], data)[0]
            data = data[calcsize(field.metadata['fmt']) :]
        elif field.type is bytes:
            length = len(data)
            if prev_fields is not None and 'length_from' in field.metadata:
                length = prev_fields[field.metadata['length_from']]
            val = data[:length]
            data = data[length:]
        else:
            typ = next((t for t in get_args(field.type) if isinstance(t, SimpleSerializable)), field.type)
            if not isinstance(typ, SimpleSerializable):
                raise TypeError(f'Field {field.name!r} of type {field.type!r} is missing fmt or pack metadata')
            ret = typ.from_bytes(data, truncate=False)
            if not (isinstance(ret, tuple) and len(ret) == 2):
                raise ValueError('Field {field.name!r} serializer failed to return valid tuple')
            val, data = ret
        return val, data

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, truncate: Literal[False]) -> tuple[Self | None, bytes]: ...

    @overload
    @classmethod
    def from_bytes(cls, data: bytes) -> Self: ...

    @overload
    @classmethod
    def from_bytes(cls, data: bytes, truncate: Literal[True]) -> Self: ...

    @classmethod
    def from_bytes(cls, data: bytes, truncate: bool = True) -> Self | tuple[Self | None, bytes]:
        dc_fields = dataclasses.fields(cls)

        rest = data
        out = {}
        for n, field in enumerate(dc_fields):
            if len(rest) == 0 and n != len(dc_fields) - 1:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}: out of data')
            try:
                out[field.name], rest = cls._field_unpack(field, rest, prev_fields=out)
            except struct.error as err:
                raise ValueError(f'Error Decoding field {field.name} of {cls.__name__}') from err

        ret = cls()  # pyright: ignore
        if ret is not None:
            for name, value in out.items():
                setattr(ret, name, value)
        if truncate:
            return ret

        return ret, rest

    def __bytes__(self) -> bytes:
        d = b''
        for field in dataclasses.fields(self):
            d += self._field_pack(self, field)
        return d


# @dataclasses.dataclass
# class Foo(SerializableDataclass):
#     size: Optional[int] = dataclasses.field(
#         init=False, repr=False, default=None, metadata={'value_from': lambda dc: len(dc.bar), 'fmt': '>H'}
#     )
#     bar: bytes = dataclasses.field(default=b'', metadata={'length_from': lambda dc: dc.size})


def taglist_unpacker(tagbase: type[Tag], data: bytes) -> tuple[list[Tag], bytes]:
    tags: list[Tag] = []
    count = 0
    while len(data) > 0:
        try:
            tag, data = tagbase.from_bytes(data, truncate=False)
        except ValueError as e:
            e.add_note(f'Tag #{count} in list')
            raise e
        if tag is not None:
            tags.append(tag)
        count += 1
    return tags, data


def date_packer(dt: datetime) -> bytes:
    if dt.year < 1900 or dt.year >= (1900 + 256):
        raise ValueError('Error Encoding Date: year must be between 1900 and 2155 inclusive')
    return pack('>IBBBBBB', dt.microsecond, dt.second, dt.minute, dt.hour, dt.day, dt.month - 1, dt.year - 1900)


def date_unpacker(data: bytes, tzinfo: tzinfo | None = None) -> tuple[datetime, bytes]:
    if len(data) < 10:
        raise ValueError('Error Decoding Date: not enough data')
    microsecond, second, minute, hour, day, month, year = unpack_from('>IBBBBBB', data)
    return datetime(year + 1900, month + 1, day, hour, minute, second, microsecond, tzinfo), data[10:]
