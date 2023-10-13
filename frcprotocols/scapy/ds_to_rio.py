#!/usr/bin/env python
# -*- coding: utf-8 -*-

from struct import pack, unpack_from
from typing import Optional, Union, Any, List, TYPE_CHECKING

from scapy.all import Packet, ShortField, ByteField, FlagsField, Field, XByteField, LenField, StrFixedLenField, PacketListField, ByteEnumField, IntField

from .common import BatteryField, FilledPacket, AllianceStation, TagPacket, register_tag

class DStoRIO_UDP(FilledPacket):
    class UDPTagPacket(TagPacket):
        sizefmt='B'
        pass

    @register_tag(0x07)
    class TagCountdown(UDPTagPacket):
        name = 'DStoRIO_UDP_Tag_Countdown'
        fields_desc = [
            IntField('countdown', 0)
        ]


    name = 'DStoRIO_UDP'
    fields_desc = [
        ShortField('seqnum', 0),
        ByteField('commversion', 1),
        FlagsField('control', 0, 8, 
                   {
                       0b10000000: "estop",
                       0b00001000: "fms_connected",
                       0b00000100: "enabled",
                       0b00000010: "autonomous",
                       0b00000001: "test"
                    }
                   ),
        FlagsField('request', 0, 8, 
                   {
                       0b00001000: "reboot_roborio",
                       0b00000100: "restart_code",
                    }
                   ),
        ByteEnumField('station', 0, {i.name: i.value for i in AllianceStation}),
        PacketListField('tags', [], UDPTagPacket) # next_cls_cb=UDPTagPacket._next_cls_cb)
    ]

def foobar(pkt):
    print(9, pkt)
    print(10, pkt.payload)
    print(11, pkt.fields_desc)
    print(11.5, pkt.underlayer)#, pkt.underlayer.size)
    print(12, dir(pkt))
    return pkt.underlayer.size - 1

class DStoRIO_TCP(FilledPacket):

    class TCPTagPacket(TagPacket):
        sizefmt='>H'

        #@classmethod
        #def _next_cls_cb(cls, *args, **kwargs):
        #    print('Henlo')
        #    return TagPacket._next_cls_cb(*args, **kwargs)

#    @register_tag(-1)
#    class TagUnknown(TCPTagPacket):
#        name = 'Tag_Unknown'
#        fields_desc = [
#            StrFixedLenField('data', b'', length_from=lambda pkt: pkt.underlayer.size - 1)
#        ]


    @register_tag(0x0e)
    class TagGameData(TCPTagPacket):
        name = 'Tag_GameData'
        fields_desc = [
            ByteField('foo', 0),
            StrFixedLenField('gamedata', b'', length_from=foobar)#lambda pkt: pkt.underlayer.size - 1)
            #IntField('countdown', 0)
        ]


    name = 'DStoRIO_TCP'
    fields_desc = [
        ByteField('foo', 0),
        PacketListField('tags', [], next_cls_cb=TCPTagPacket._next_cls_cb)
    ]

    ## Fill fields with defaults
    #def __init__(self, _pkt=None, *args, **kwargs):
    #    super().__init__(_pkt, *args, **kwargs)
    #    for f in self.fields_desc:
    #        self.fields[f.name] = self.getfieldval(f.name)



