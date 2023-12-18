#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging

class LoggerAdapter(logging.LoggerAdapter):
    def process(self, msg, kwargs):
        extra = f'[{self.extra["data"]}] ' if self.extra is not None and "data" in self.extra else ''
        return f'{extra}{msg}', kwargs

    def getChild(self, suffix):
        return self.__class__(self.logger.getChild(suffix), extra=self.extra)

