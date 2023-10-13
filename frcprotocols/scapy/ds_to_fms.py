#!/usr/bin/env python
# -*- coding: utf-8 -*-

from struct import pack, unpack_from
from typing import Optional, Union, Any, List, TYPE_CHECKING

from scapy.all import Packet, ShortField, ByteField, FlagsField, Field, XByteField, LenField, StrFixedLenField, PacketListField

from .common import BatteryField, FilledPacket, TagPacket, register_tag

class DStoFMS_UDP(FilledPacket):
    class UDPTagPacket(TagPacket):
        sizefmt='B'

    name = 'DStoFMS_UDP'
    fields_desc = [
        ShortField('seqnum', 0),
        ByteField('commversion', 1),
        FlagsField('status', 0, 8, 
                   {
                       0b10000000: "estop",
                       0b00100000: "robot_comms",
                       0b00010000: "radio_ping",
                       0b00001000: "rio_ping",
                       0b00000100: "enabled",
                       0b00000010: "autonomous",
                       0b00000001: "test"
                    }
                   ),
        ShortField('team_num', 0),
        BatteryField('battery', 0.0),
        PacketListField('tags', [], next_cls_cb=UDPTagPacket._next_cls_cb)
    ]

    # Fill fields with defaults
    def __init__(self, _pkt=None, *args, **kwargs):
        super().__init__(_pkt, *args, **kwargs)
        for f in self.fields_desc:
            self.fields[f.name] = self.getfieldval(f.name)

class DStoFMS_TCP(FilledPacket):
    class TCPTagPacket(TagPacket):
        sizefmt='>H'

    @register_tag(0x1d)
    class TagPing(TCPTagPacket):
        name = 'DStoFMS_TCP_Tag_Ping'

    @register_tag(0x02)
    class TagDSVersion(TCPTagPacket):
        name = 'DStoFMS_TCP_Tag_DSVersion'
        fields_desc = [
            StrFixedLenField('data', b'', length_from=lambda pkt: pkt.size - 1)
        ]

    @register_tag(0x18)
    class TagTeamNumber(TCPTagPacket):
        name = 'DStoFMS_TCP_Tag_Team_Number'
        fields_desc = [
            ShortField('num', 0)
        ]

    @register_tag(0x16)
    class TagLogData(TCPTagPacket):
        name = 'DStoFMS_TCP_Tag_Log_data'
        fields_desc = [
            ByteField('trip_time', 0),
            ByteField('lost_packets', 0),
            BatteryField('battery', 0.0),
            FlagsField('status', 0, 8,
                       {
                           0b10000000: "brownout",
                           0b01000000: "watchdog",
                           0b00100000: "ds_teleop",
                           0b00010000: "ds_auto",
                           0b00001000: "ds_disable",
                           0b00000100: "robot_teleop",
                           0b00000010: "robot_auton",
                           0b00000001: "robot_disable",
                       }
                       ),
            ByteField('can', 0),
            ByteField('signaldb', 0),
            ShortField('bandwidth', 0),
        ]

    name = 'DStoFMS_TCP'
    fields_desc = [
        PacketListField('tags', [], next_cls_cb=TCPTagPacket._next_cls_cb)
    ]

