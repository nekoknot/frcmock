#!/usr/bin/env python
import asyncio
import logging
from datetime import datetime, timezone
from functools import partial, update_wrapper
from typing import Callable, TypedDict, Unpack, cast

from frcmock.ds.DS import DS
from frcprotocols import ds_to_rio, rio_to_ds
from frcprotocols.common.tags import Tag
from frcprotocols.rio_to_ds import Request, RIOtoDS_UDP

logging.basicConfig(level='DEBUG', format='%(asctime)s %(name)-30s %(levelname)s\n    %(message)s')

logging.getLogger('frcmock.ds.DS').setLevel('INFO')


class register:
    def __init__(self, func: Callable) -> None:
        update_wrapper(self, func)
        self.func = func

    def __get__(self, obj: object, objtype: type) -> Callable:
        print(self, obj, objtype)
        return partial(self.__call__, obj)

    def __call__(self, obj: object, *args: list, **kwargs: dict[str, object]) -> object:
        print(self, obj, args, kwargs)
        return self.func(obj, *args, **kwargs)


class _ParentKwargs(TypedDict, total=False):
    robot_ip: str
    udp_port: int
    robot_tcp_port: int
    robot_udp_port: int
    timeout: int
    logger: logging.Logger | None


class CustomDS(DS):
    def __init__(self, teamnum: int, host: str, **kwargs: Unpack[_ParentKwargs]) -> None:
        super().__init__(teamnum=teamnum, host=host, **kwargs)
        self.asked_for_versions = False

        self.handlers[rio_to_ds.TCPTag_VersionInfo] = self.received_version

    def received_version(self, tag: Tag) -> None:
        if tag.name == b'' and tag.version == b'':
            self.asked_for_versions = True

    def process(self) -> tuple[ds_to_rio.DStoRIO_UDP | None, None]:
        pkt = cast(RIOtoDS_UDP, self.udp_in_last_pkt)
        if pkt:
            # logger = self.logger.getChild('UDP.out')
            self.udp_control = type(self.udp_control)(0)
            self.udp_request = type(self.udp_request)(0)

            if pkt.request & Request.DATE:
                datetime.now().astimezone().tzname()
                tags: list[Tag] = []
                tags.append(ds_to_rio.UDPTag_Date(datetime.now(timezone.utc)))
                tz = datetime.now().astimezone().tzname()
                if tz is not None:
                    tags.append(ds_to_rio.UDPTag_Timezone(tz.encode()))
                self.send_udp_tag_nowait(tags)
            if not self.asked_for_versions:
                self.udp_request |= self.udp_request.REQUEST_VERSION

            if not (pkt.request & Request.DISABLE):
                self.udp_control |= self.udp_control.ENABLED

        return super().process()


def main() -> None:
    HOST = '0.0.0.0'
    ds = CustomDS(9999, host=HOST)
    ds.start()

    loop = asyncio.get_event_loop()
    loop.run_forever()


if __name__ == '__main__':
    main()
