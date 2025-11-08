#!/usr/bin/env python

import logging
from collections.abc import MutableMapping


class LoggerAdapter(logging.LoggerAdapter):
    def process(self, msg: str, kwargs: MutableMapping[str, object]) -> tuple[str, MutableMapping[str, object]]:
        extra = f'[{self.extra["data"]}] ' if self.extra is not None and 'data' in self.extra else ''
        return f'{extra}{msg}', kwargs

    def getChild(self, suffix: str) -> logging.LoggerAdapter:
        return self.__class__(self.logger.getChild(suffix), extra=self.extra)
