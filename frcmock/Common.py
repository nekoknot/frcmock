#!/usr/bin/env python
# -*- coding: utf-8 -*-

from enum import Enum
from struct import pack, unpack_from

class AllianceStation(Enum):
    RED1 = 0
    RED2 = 1
    RED3 = 2
    BLUE1 = 3
    BLUE2 = 4
    BLUE3 = 5

class TournamentLevel(Enum):
    MATCH_TEST = 0
    PRACTICE = 1
    QUALIFICATION = 2
    PLAYOFF = 3

class Mode(Enum):
    TELEOP = 0
    TEST = 1
    AUTONOMOUS = 2

class ControlByte():
    def __init__(self, mode=Mode.TELEOP, enabled=False, estop=False):
        self.mode = mode
        self.enabled = enabled
        self.estop = estop

    @classmethod
    def from_byte(cls, value):
        if isinstance(value, bytes):
            value = value[0]

        estop = bool((value >> 7) & 1)
        enabled = bool((value >> 2) & 1)
        mode = Mode((value >> 0) & 3)
        return cls(mode, enabled, estop)

    def to_byte(self):
        return bytes([(self.estop << 7) | (self.enabled << 2) | self.mode.value])

class DSControlByte():
    def __init__(self, mode=Mode.TELEOP, enabled=False, fms_connected=False, estop=False, other=0):
        self.mode = Mode(mode)
        self.enabled = enabled
        self.fms_connected = fms_connected
        self.estop = estop
        self.other = 0

    @classmethod
    def from_byte(cls, value):
        if isinstance(value, bytes):
            value = value[0]

        estop = bool((value >> 7) & 1)
        fms_connected = bool((value >> 3) & 1)
        enabled = bool((value >> 2) & 1)
        mode = Mode((value >> 0) & 3)
        other = 0b0111000 & value
        return cls(mode, enabled, fms_connected, estop, other)

    def to_byte(self):
        return bytes([(self.estop << 7) | (self.fms_connected << 3) | (self.enabled << 2) | self.mode.value | self.other])

    def __str__(self):
        otherstr = f', {self.other:08b}' if self.other else ''
        return f'DSControlByte[Mode: {self.mode.name}, Enabled: {self.enabled}, FMS: {self.fms_connected}, EStop: {self.estop}{otherstr}]'


class DSRequestByte():
    def __init__(self, reboot=False, restart_code=False, other=0):
        self.reboot = reboot
        self.restart_code = restart_code
        self.other = other

    @classmethod
    def from_byte(cls, value):
        if isinstance(value, bytes):
            value = value[0]

        reboot = bool((value >> 3) & 1)
        restart_code = bool((value >> 2) & 1)
        other = 0b11110011 & value
        return cls(reboot, restart_code, other)

    def to_byte(self):
        return bytes([(self.reboot << 3) | (self.restart_code << 2) | self.other])

    def __str__(self):
        otherstr = f', {self.other:08b}' if self.other else ''
        return f'DSRequestByte[Reboot: {self.reboot}, Restart Code: {self.restart_code}{otherstr}]'

class RobotStatusByte():
    def __init__(self, mode=Mode.TELEOP, enabled=False, code_start=False, brownout=False, estop=False, other=0):
        self.mode = mode
        self.enabled = enabled
        self.code_start = code_start
        self.brownout = brownout
        self.estop = estop
        self.other = other

    @classmethod
    def from_byte(cls, value):
        if isinstance(value, bytes):
            value = value[0]

        estop = bool((value >> 7) & 1)
        brownout = bool((value >> 4) & 1)
        code_start = bool((value >> 3) & 1)
        enabled = bool((value >> 2) & 1)
        mode = Mode((value >> 0) & 3)

        other = 0b01100000 & value
        return cls(mode, enabled, code_start, brownout, estop, other)

    def __int__(self):
        return (self.estop << 7) | (self.brownout << 4) | (self.code_start << 3) | (self.enabled << 3) | self.mode.value | self.other

    def __bytes__(self):
        return bytes([int(self)])

    def __str__(self):
        otherstr = f', {self.other:08b}' if self.other else ''
        return f'DSStatusByte[Mode: {self.mode.name}, Enabled: {self.enabled}, Code Start: {self.code_start}, Brownout: {self.brownout}, EStop: {self.estop}{otherstr}]'

class RobotTraceByte():
    def __init__(self, disabled=False, teleop_mode=False, auton_mode=False, test_mode=False, is_roborio=True, robot_code=False, other=0):
        self.disabled = disabled
        self.teleop_mode = teleop_mode
        self.auton_mode = auton_mode
        self.test_mode = test_mode
        self.is_roborio = is_roborio
        self.robot_code = robot_code
        self.other = other

    @classmethod
    def from_byte(cls, value):
        if isinstance(value, bytes):
            value = value[0]

        robot_code = bool((value >> 5) & 1)
        is_roborio = bool((value >> 4) & 1)
        test_mode = bool((value >> 3) & 1)
        auton_mode = bool((value >> 2) & 1)
        teleop_mode = bool((value >> 1) & 1)
        disabled = bool((value >> 0) & 1)
        other = 0b11000000 & value

        return cls(disabled, teleop_mode, auton_mode, test_mode, is_roborio, robot_code, other)

    def __int__(self):
        return (self.robot_code << 5) | (self.is_roborio << 4) | (self.test_mode << 3) | (self.auton_mode << 2) | (self.teleop_mode << 1) | self.disabled | self.other

    def __bytes__(self):
        return bytes([int(self)])

    def __str__(self):
        otherstr = f', {self.other:08b}' if self.other else ''
        return f'DSTraceByte[Disabled: {self.disabled}, TeleOp: {self.teleop_mode}, Auton: {self.teleop_mode}, Test: {self.test_mode}, Is RoboRIO: {self.is_roborio}, Robot Code: {self.robot_code}{otherstr}]'


class Battery():
    def __init__(self, val, dec=None):
        if isinstance(val, float):
            self.int, self.dec = Battery._float_to_int(val)
        elif isinstance(val, bytes):
            i = unpack_from('>H', val)
        elif isinstance(val, int) and dec is None:
            self.int = val >> 8
            self.dec = 100 * (val & 0xff) // 255 # Might be 256?
        else:
            self.int = val
            self.dec = dec

    @classmethod
    def _float_to_int(cls, val):
        i = int(val)
        d = int(100 * (val % 1))
        return i, d

    def __int__(self):
        return (self.int << 8) + (self.dec * 255 // 100)

    def __float__(self):
        return self.int + self.dec / 100

    def __bytes__(self):
        return pack('>H', int(self))

    def __str__(self):
        #return f'Battery[{self.int}.{self.dec}V]'
        return f'Battery[{float(self):.2f}V]'

