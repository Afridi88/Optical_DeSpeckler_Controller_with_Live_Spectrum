"""Serial framing and synchronized access to the USB/UART connection."""

from threading import Lock
from time import sleep

import serial
from serial.tools.list_ports import comports

from .config import CONNECT_DELAY, RESPONSE_DELAY, SERIAL_TIMEOUT


class SerialTransport:
    def __init__(self):
        self._port = None
        self._lock = Lock()

    @property
    def connected(self):
        with self._lock:
            return self._port is not None and self._port.is_open

    def open(self, port, baud):
        with self._lock:
            self._port = serial.Serial(
                port=port, baudrate=baud, bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE, stopbits=serial.STOPBITS_ONE,
                timeout=SERIAL_TIMEOUT, rtscts=False, dsrdtr=False,
            )
            sleep(CONNECT_DELAY)

    def close(self):
        with self._lock:
            port, self._port = self._port, None
            if port is not None and port.is_open:
                port.close()

    def send(self, command, *, read_response=True):
        with self._lock:
            port = self._port
            if port is None or not port.is_open:
                raise RuntimeError("Serial connection was lost.")
            port.reset_input_buffer()
            port.write((command + "\r\n").encode("ascii"))
            port.flush()
            if read_response:
                sleep(RESPONSE_DELAY)
                return port.read_all().decode("ascii", errors="replace").strip()
