#!/usr/bin/env python
# -*- coding: utf-8 -*-

from struct import pack, unpack_from
from typing import Optional, Union, Any, List, TYPE_CHECKING

from scapy.all import Packet, ShortField, ByteField, FlagsField, Field, XByteField, LenField, StrFixedLenField, PacketListField

from .common import BatteryField, FilledPacket, TagPacket, register_tag


class RIOtoDS_UDP(FilledPacket):

    class UDPTagPacket(TagPacket):
        sizefmt = 'B'
        pass

    @register_tag(0x01)
    class TagJoystickOutput(UDPTagPacket):
        name = 'RIOtoDS_UDP_Tag_JoystickOutput'
        fields_desc = [
            StrFixedLenField('data', b'', length_from=lambda pkt: pkt.size)
        ]

    name = 'RIOtoDS_UDP'
    fields_desc = [
        ShortField('seqnum', 0),
        ByteField('commversion', 1),
        FlagsField('status', 0, 8, 
                   {
                       0b10000000: "estop",
                       0b00010000: "brownout",
                       0b00001000: "code_start",
                       0b00000100: "enabled",
                       0b00000010: "autonomous",
                       0b00000001: "test"
                    }
                   ),
        FlagsField('trace', 0, 8, 
                   {
                       0b00100000: "robot_code",
                       0b00010000: "is_roborio",
                       0b00001000: "test_mode",
                       0b00000100: "autonomous_mode",
                       0b00000010: "teleop_mode",
                       0b00000001: "disabled"
                    }
                   ),
        BatteryField('battery', 0.0),
        ByteField('request_date', 0),
        PacketListField('tags', [], next_cls_cb=UDPTagPacket._next_cls_cb)
    ]

    ## Fill fields with defaults
    #def __init__(self, _pkt=None, *args, **kwargs):
    #    super().__init__(_pkt, *args, **kwargs)
    #    for f in self.fields_desc:
    #        self.fields[f.name] = self.getfieldval(f.name)


