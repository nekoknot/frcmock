#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio

import logging
logging.basicConfig(level='DEBUG', format='%(asctime)s %(name)-30s %(levelname)s\n    %(message)s')

from frcmock.fms.FMS import FMS
from frcmock.ds.Dashboard import Dashboard
from frcmock.ds.DS import DS
from frcmock.robot.Robot import Robot
from robot import CustomRobot

from tui import TUI

logging.getLogger('frcmock.ds.Dashboard.UDP').setLevel('WARNING')
#logging.getLogger('Robot').setLevel('WARNING')
#logging.getLogger('frcmock.robot.Robot.UDP').setLevel('WARNING')
logging.getLogger('frcmock.fms.DS_Handler').setLevel('DEBUG')
logging.getLogger('frcmock.robot.Robot').setLevel('DEBUG')
logging.getLogger('frcmock.robot.Robot.UDP').setLevel('WARNING')
logging.getLogger('frcmock.ds.DS.UDP').setLevel('WARNING')
logging.getLogger('frcmock.ds.DS.TCP').setLevel('DEBUG')
#logging.getLogger('TCP_Tags').setLevel('WARNING')
# logging.getLogger('frcmock').setLevel('WARNING')


def main(stdscr=None):
    HOST = "0.0.0.0"
    fms = FMS(HOST, tcp_port=41750, udp_port=41160)
    #dashboard = Dashboard(HOST, control_port=41164, status_port=41166, tcp_port=41741)
    # robot = CustomRobot(HOST, udp_port=41110, tcp_port=41740)
    #ds = DS(9999, host=HOST)
    fms.start()
    #dashboard.start()
    # robot.start()
    #ds.start()

    loop = asyncio.get_event_loop()
    if stdscr is not None:
        tui = TUI(stdscr)
        tui.robot = robot
        loop.create_task(tui.loop())

    loop.run_forever()

if __name__ == "__main__":
    from curses import wrapper
    main()
    # wrapper(main)
