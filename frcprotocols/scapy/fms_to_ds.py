#!/usr/bin/env python
# -*- coding: utf-8 -*-

from struct import pack, unpack_from
from typing import Optional, Union, Any, List, TYPE_CHECKING

from scapy.all import Packet, ShortField, ByteField, FlagsField, Field, XByteField, LenField, StrFixedLenField, PacketListField, ByteEnumField, PacketField

from .common import BatteryField, AllianceStation, StationStatus, TournamentLevel, DatePacket, FilledPacket, TagPacket, register_tag

class FMStoDS_UDP(FilledPacket):

    class UDPTagPacket(TagPacket):
        sizefmt='B'

    name = 'FMStoDS_UDP'
    fields_desc = [
        ShortField('seqnum', 0),
        ByteField('commversion', 0),
        FlagsField('control', 0, 8,
                   {
                       0b10000000: "estop",
                       0b00000100: "enabled",
                       0b00000010: "autonomous",
                       0b00000001: "test"
                    }
                   ),
        FlagsField('request', 0, 8,
                   {
                    }
                   ),
        ByteEnumField('alliance_station', 0, {i.name: i.value for i in AllianceStation}),
        ByteEnumField('tournament_level', 0, {i.name: i.value for i in TournamentLevel}),
        ShortField('match_num', 0),
        ByteField('play_num', 0),
        PacketField('date', DatePacket(), pkt_cls=DatePacket),
        ShortField('remaining_time', 0),
        PacketListField('tags', [], next_cls_cb=UDPTagPacket._next_cls_cb)
    ]

class FMStoDS_TCP(FilledPacket):

    class TCPTagPacket(TagPacket):
        sizefmt='>H'

    @register_tag(0x19)
    class TagStationInfo(TCPTagPacket):
        name = 'FMStoDS_TCP_Tag_Station_Info'
        fields_desc = [
            ByteEnumField('station', 0, {i.name: i.value for i in AllianceStation}),
            ByteEnumField('status', 0, {i.name: i.value for i in StationStatus})
        ]


    name = 'FMStoDS_TCP'
    fields_desc = [
        PacketListField('tags', [], next_cls_cb=TCPTagPacket._next_cls_cb)
    ]

