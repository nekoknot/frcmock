#!/usr/bin/env python
# -*- coding: utf-8 -*-

import asyncio

import logging
logging.basicConfig(level='INFO')#, filename='log')

from frcmock.fms.FMS import FMS
#from frcmock.ds.Dashboard import Dashboard
from frcmock.robot.Robot import Robot

from tui import TUI

logging.getLogger('Dashboard').setLevel('WARNING')
logging.getLogger('Robot').setLevel('WARNING')
#logging.getLogger('Robot.Robot.UDP').setLevel('WARNING')
#logging.getLogger('TCP_Tags').setLevel('WARNING')

def main(stdscr=None):
    HOST, PORT = "0.0.0.0", 41750
    fms = FMS(HOST, tcp_port=41750, udp_port=41160)
    #dashboard = Dashboard(HOST, 41166)
    robot = Robot(HOST, udp_port=41110, tcp_port=41740)
    fms.start()
    #dashboard.start()
    robot.start()

    loop = asyncio.get_event_loop()
    if stdscr is not None:
        tui = TUI(stdscr)
        tui.robot = robot
        loop.create_task(tui.loop())

    loop.run_forever()

if __name__ == "__main__":
    from curses import wrapper
    main()
    #wrapper(main)
