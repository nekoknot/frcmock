#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio

import logging
logging.basicConfig(level='INFO')

from frcmock.fms.FMS import FMS
from frcmock.ds.Dashboard import Dashboard
from frcmock.robot.Robot import Robot


logging.getLogger('Dashboard').setLevel('WARNING')
#logging.getLogger('Robot.Robot.UDP').setLevel('WARNING')
#logging.getLogger('TCP_Tags').setLevel('WARNING')

if __name__ == "__main__":
    HOST, PORT = "0.0.0.0", 41750
    fms = FMS(HOST, PORT)
    dashboard = Dashboard(HOST, 41166)
    robot = Robot(HOST, udp_port=41110, tcp_port=41740)
    #fms.start()
    dashboard.start()
    robot.start()

    loop = asyncio.get_event_loop()
    loop.run_forever()



