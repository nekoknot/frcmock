#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
logging.basicConfig(level='DEBUG', format='%(asctime)s %(name)-30s %(levelname)s\n    %(message)s')

import subprocess

import asyncio
from datetime import datetime
from frcmock.robot.Robot import Robot
import frcprotocols.ds_to_rio as ds_to_rio
import frcprotocols.rio_to_ds as rio_to_ds
from frcprotocols.rio_to_ds import RIOtoDS_UDP

#logging.getLogger('frcmock.robot.Robot.UDP').setLevel('INFO')

class CustomRobot(Robot):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.date_requested = False
        self.versions_sent = False

        self.handlers[ds_to_rio.UDPTag_Date] = self.received_date
        self.sent_count = 0

    def received_date(self, tag):
        self.date_requested = True

    def process(self):
        udp_pkt = None
        tcp_pkt = None
        if self.udp_in_protocol is not None and self.udp_out_protocol is not None and self.udp_in_last_pkt is not None:
            last_udp_pkt = self.udp_in_last_pkt

            seqnum = self.udp_in_last_pkt.seqnum
            if self.last_sent_seqnum != seqnum:
                udp_tags = []

                self.sent_count -= 1
                if self.sent_count == 20:   # Rail Fault Count
                    pass
                elif self.sent_count == 10: # CPU Info
                    ram_free = int([x for x in subprocess.check_output(['free', '-b']).strip().split(b'\n')[1].split(b' ') if x][3]) // 1024
                    udp_tags.append(rio_to_ds.UDPTag_RAMInfo(0, ram_free))
                elif self.sent_count == 5:  # Disk Info
                    disk_free = int([x for x in subprocess.check_output(['df', '/', '-B1']).strip().rsplit(b'\n', 1)[-1].split(b' ') if x][3])
                    udp_tags.append(rio_to_ds.UDPTag_DiskInfo(disk_free))
                    # print('aaaaaaaa', disk_free)
                elif self.sent_count == 0:  # RAM Info
                    pass

                if self.sent_count < 0:
                    self.sent_count = 50
                # print('aaaa', self.sent_count)

                if self.tcp_protocol and last_udp_pkt.request & last_udp_pkt.request.REQUEST_VERSION:

                    tags = [rio_to_ds.TCPTag_VersionInfo(0, name=b'roboRIO image', version=b'FRC_roboRIO_2023_v3.2'),
                            rio_to_ds.TCPTag_VersionInfo(0, name=b'FRC_Lib_Version', version=b'C++ 2023.3.2'),
                            rio_to_ds.TCPTag_VersionInfo(0, name=b'FRC_RIO_Version', version=b'Bonku 2.1'),
                            rio_to_ds.TCPTag_VersionInfo(2 << 0x18 | 5, name=b'Foo', version=b'Bar'),
                            rio_to_ds.TCPTag_VersionInfo(0, name=b'', version=b'')]
                    self.send_tcp_tag_nowait(tags)
                    tcp_pkt = rio_to_ds.RIOtoDS_TCP()

                self.udp_status = type(self.udp_status)(0)
                self.udp_trace = type(self.udp_trace)(0)
                self.udp_request = type(self.udp_request)(0)

                self.udp_trace |= self.udp_trace.IS_ROBORIO | self.udp_trace.ROBOT_CODE 

                if not self.date_requested:
                    self.udp_request |= self.udp_request.DATE

                self.udp_status &= ~self.udp_status.ENABLED
                if last_udp_pkt.control & last_udp_pkt.control.ENABLED:
                    self.udp_status |= self.udp_status.ENABLED
                    self.udp_trace |= self.udp_trace.TELEOP_MODE
                else:
                    self.udp_trace |= self.udp_trace.DISABLED

                if last_udp_pkt.request & last_udp_pkt.request.CODE_START_ACK:
                    self.udp_status |= self.udp_status.CODE_START

                if udp_tags:
                    self.send_udp_tag_nowait(udp_tags)

                udp_pkt = RIOtoDS_UDP(seqnum=seqnum, status=self.udp_status, trace=self.udp_trace, request=self.udp_request, battery=self.udp_battery)
                self.last_sent_seqnum = seqnum
        return (udp_pkt, tcp_pkt)


def main():
    HOST = "0.0.0.0"
    robot = CustomRobot(HOST, udp_port=41110, tcp_port=41740)
    robot.start()

    loop = asyncio.get_event_loop()
    loop.run_forever()

if __name__ == "__main__":
    main()
