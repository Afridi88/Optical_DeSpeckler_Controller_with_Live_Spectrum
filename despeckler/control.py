"""Firmware commands and frequency readback parsing."""

import re

ENABLE_OZ_MODE = "OZ-shs1"
READ_FREQUENCY = "OF?"
READ_AMPLITUDE = "OAMP?"


def frequency_command(value):
    return f"OF{value}"


def amplitude_command(value):
    return f"OAMP{value}"


def parse_frequency(response):
    match = re.search(r"(\d+(?:\.\d+)?)\s*Hz", response, re.IGNORECASE)
    return match.group(1) if match else None
