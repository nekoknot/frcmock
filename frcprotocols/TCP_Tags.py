#!/usr/bin/env python
# -*- coding: utf-8 -*-

tags = {}

from enum import Enum
import datetime
from struct import unpack_from, pack
import logging

from frcprotocols.common import AllianceStation, StationStatus

logger = logging.getLogger(__name__)

def register_tag(idnum):
    def wrapper(tag):
        logger.info(f'Registering tag 0x{idnum:0x} | {tag}')
        tag.idnum = idnum
        tags[idnum] = tag
        return tag
    return wrapper

class Tag():
    idnum = None

    def __init__(self, data=None):
        self.data = data

    @classmethod
    def from_bytes(cls, data):
        return cls(data)

    @classmethod
    def tag_str(cls, tag, data=''):
        name = tag.__class__.__name__
        if name == 'Tag':
            name = ''
        else:
            name += ','
        return f'Tag[{name}0x{tag.idnum:x}]({data})'

    def __str__(self):
        return Tag.tag_str(self, self.data)

    def __bytes__(self):
        return self.data

    @classmethod
    def from_buffer(cls, data):
        idnum = data[0]
        data = data[1:]
        if idnum not in tags:
            tag = Tag.from_bytes(data)
            tag.idnum = idnum
        else:
            tag = tags[idnum].from_bytes(data)
        return tag

    @classmethod
    def from_idnum(cls, idnum):
        return tags.get(idnum, Tag)()

    def __repr__(self):
        if hasattr(self, '__str__'):
            return str(self)

@register_tag(0x02)
class TagVersion(Tag):
    def __init__(self, version=''):
        self.version = version

    @classmethod
    def from_bytes(cls, data):
        return cls(data.decode())

    def __bytes__(self):
        return self.version.encode()

    def __str__(self):
        return Tag.tag_str(self, self.version)


@register_tag(0x16)
class TagLogData(Tag):
    def __init__(self, triptime=0, lost=0, voltage=0.0, status=0, can=0, signaldb=0, bandwidth=0.0):
        self.triptime = triptime
        self.lost = lost
        self.voltage = voltage
        self.status = status
        self.can = can
        self.signaldb = signaldb
        self.bandwidth = bandwidth

    @classmethod
    def from_bytes(cls, data):
        triptime, lost, voltage, status, can, signaldb, bandwidth = unpack_from('>BBHBBBH', data)
        #signaldb *= 2
        bandwidth = round(float(bandwidth) / 256, 2)
        return cls(triptime, lost, voltage, status, can, signaldb, bandwidth)

    def __bytes__(self):
        bandwidth = int(self.bandwidth * 256)
        return pack('>BBHBBBH', self.triptime, self.lost, self.voltage, self.status, self.can, self.signaldb, bandwidth)

    def __str__(self):
        return Tag.tag_str(self, f'Trip Time:{self.triptime}, Lost Packets: {self.lost}, Voltage: {self.voltage}, Status: {self.status}, CAN: {self.can}, Signal dB: {self.signaldb}, Bandwidth: {self.bandwidth}')

@register_tag(0x17)
class ErrorAndEventData(Tag):
    def __init__(self, msgcount, timestamp, unknown, size, message):
        self.msgcount = msgcount
        self.timestamp = timestamp
        self.unknown = unknown
        self.size = size
        self.message = message

    @classmethod
    def from_bytes(cls, data):
        msgcount, timestamp, unknown, size = unpack_from('>IQ8sI', data)
        timestamp = datetime.datetime(1904, 1, 1) + datetime.timedelta(seconds=timestamp)
        message = data[24:]
        return cls(msgcount, timestamp, unknown, size, message)

    def __bytes__(self):
        timestamp = int((datetime.datetime.now() - datetime.datetime(1904, 1, 1)).total_seconds())
        return pack('>IQ8sI', self.msgcount, timestamp, self.unknown, self.size) + self.message

    def __str__(self):
        return Tag.tag_str(self, f'Count: {self.msgcount}, Timestamp: {self.timestamp}, Unknown: {self.unknown.hex()}, Size: {self.size}, Message: {self.message}')


@register_tag(0x18)
class TagTeamNumber(Tag):
    def __init__(self, teamnum=0):
        self.teamnum = teamnum

    @classmethod
    def from_bytes(cls, data):
        teamnum = unpack_from('>H', data)[0]
        return cls(teamnum)

    def __bytes__(self):
        self.bytes = pack('>H', self.teamnum)
        return self.bytes

    def __str__(self):
        return Tag.tag_str(self, self.teamnum)

@register_tag(0x19)
class TagStationInfo(Tag):

    #class StationStatus(Enum):
    #    GOOD = 0
    #    BAD = 1
    #    WAITING = 2

    def __init__(self, alliance_station=AllianceStation.RED1, station_status=StationStatus.GOOD):
        self.alliance_station = AllianceStation(alliance_station)
        self.station_status = StationStatus(station_status)

    @classmethod
    def from_bytes(cls, data):
        d = unpack_from('>BB', data)
        return cls(AllianceStation(d[0]), StationStatus(d[1]))

    def __bytes__(self):
        self.data = pack('>BB', self.alliance_station.value, self.station_status.value)
        return self.data

    def __str__(self):
        return Tag.tag_str(self, f'{self.alliance_station.name}, {self.station_status.name}')

@register_tag(0x1a)
class TagChallengeQuestion(Tag):
    def __init__(self, val, question=b'Coolest robot EVER!!??', size=None):
        if size is None:
            size = len(question)
        self.size = size
        self.question = question
        self.val = val

    @classmethod
    def from_bytes(cls, data):
        size = data[0]
        question = data[1:1+size]
        val = unpack_from('>H', data[1+size:])
        return cls(val, question, size)

    def __bytes__(self):
        return pack('>B', self.size) + self.question + pack('>H', self.val)

    def __str__(self):
        return Tag.tag_str(self, f'Size: {self.size}, Question: {self.question}, Value: {self.val}')

@register_tag(0x1d)
class TagPing(Tag):
    def __init__(self, val=0):
        self.val = val

    @classmethod
    def from_bytes(cls, data):
        return cls(data[0])

    def __bytes__(self):
        return bytes([self.val])

    def __str__(self):
        return Tag.tag_str(self, f'{self.val}')

class TypeEnum(Enum):
    SOFTWARE = 0
    CAN_TALON = 2
    PDP = 8
    PCM = 9

@register_tag(0x0b)
class TagVersionInfo(Tag):
    def __init__(self, vtype=TypeEnum.SOFTWARE, unknown=0, vid=0, name=b'', version=b''):
        self.vtype = vtype
        self.unknown = unknown
        self.vid = vid
        self.name = name
        self.version = version

    @classmethod
    def from_bytes(cls, data):
        vtype, unknown, vid = unpack_from('>BHB', data)
        data = data[4:]
        name_len = unpack_from('B', data)[0]
        name = data[1:1+name_len]
        data = data[1+name_len:]
        version_len = unpack_from('B', data)[0]
        version = data[1:1+version_len]
        return cls(vtype, unknown, vid, name, version)

    def __bytes__(self):
        data = pack('>BHB', self.vtype.value, self.unknown, self.vid)
        data += pack('B', len(self.name))
        data += self.name
        data += pack('B', len(self.version))
        data += self.version
        return data

    def __str__(self):
        return Tag.tag_str(self, f'Type: {self.vtype}, Unknown: {self.unknown}, ID: {self.vid}, Name: {self.name}, Version: {self.version}')




