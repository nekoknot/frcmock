#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging
logging.basicConfig(level='DEBUG', format='%(asctime)s %(name)-30s %(levelname)s\n    %(message)s')

import asyncio
from datetime import datetime
from frcmock.ds.DS import DS
import frcprotocols.ds_to_rio as ds_to_rio
import frcprotocols.rio_to_ds as rio_to_ds

logging.getLogger('frcmock.ds.DS').setLevel('INFO')

from functools import update_wrapper, partial

class register(object):
    def __init__(self, func):
        update_wrapper(self, func)
        self.func = func

    def __get__(self, obj, objtype):
        print(self, obj, objtype)
        return partial(self.__call__, obj)

    def __call__(self, obj, *args, **kwargs):
        print(self, obj, args, kwargs)
        return self.func(obj, *args, **kwargs)

class CustomDS(DS):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.asked_for_versions = False

        self.handlers[rio_to_ds.TCPTag_VersionInfo] = self.received_version

    def received_version(self, tag):
        if tag.name == b'' and tag.version == b'':
            self.asked_for_versions = True

    def process(self):
        if not self.udp_in_protocol:
            return
        pkt = self.udp_in_last_pkt
        if pkt:
            logger = self.logger.getChild('UDP.out')
            self.udp_control = type(self.udp_control)(0)
            self.udp_request = type(self.udp_request)(0)

            if pkt.request & pkt.request.DATE:
                datetime.now().astimezone().tzname()
                tags = []
                tags.append(ds_to_rio.UDPTag_Date(datetime.utcnow()))
                tags.append(ds_to_rio.UDPTag_Timezone(datetime.now().astimezone().tzname()))
                self.send_udp_tag_nowait(tags)
            if not self.asked_for_versions:
                self.udp_request |= self.udp_request.REQUEST_VERSION

            if not (pkt.request & pkt.request.DISABLE):
                self.udp_control |= self.udp_control.ENABLED

        return super().process()


def main():
    HOST = "0.0.0.0"
    ds = CustomDS(9999, host=HOST)
    ds.start()

    loop = asyncio.get_event_loop()
    loop.run_forever()

if __name__ == "__main__":
    main()
