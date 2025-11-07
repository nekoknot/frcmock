#!/usr/bin/env python

import asyncio
import curses
import time
from curses import window


class TUI:
    def __init__(self, stdscr: window | None = None) -> None:
        if stdscr is None:
            self.stdscr = curses.initscr()
        else:
            self.stdscr = stdscr

        if self.stdscr is None:
            raise ValueError('self.stdscr None after initscr()')

        self.stdscr.nodelay(True)
        self.end = False
        self.robot = None

    async def loop(self) -> None:
        win_ds_to_rio = curses.newwin(5, 30, 1, 1)
        # rect = rectangle(self.stdscr, 0, 0, 1 + 5 + 1, 1 + 30 + 1)
        self.stdscr.addstr(0, 2, 'Robot Status')
        while not self.end:
            self.stdscr.refresh()

            if self.robot is not None:
                win_ds_to_rio.clear()
                tcp_connected = self.robot.tcp_writer is not None and not self.robot.tcp_writer.is_closing()
                win_ds_to_rio.addstr(0, 0, f'TCP: {tcp_connected}')

                last_received = 'Never'
                if self.robot.udp_last_received is not None:
                    last_received = f'{(time.time() - self.robot.udp_last_received) * 1000:.2f}ms'

                win_ds_to_rio.addstr(1, 0, f'UDP: {last_received}')

                win_ds_to_rio.refresh()

            c = self.stdscr.getch()
            if c == ord('q'):
                break  # Exit the while loop

            await asyncio.sleep(0.1)

        if self.robot:
            self.robot.stop()
            loop = asyncio.get_running_loop()
            loop.stop()
