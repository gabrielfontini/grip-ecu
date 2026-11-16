"""Optional SocketCAN and serial HIL adapters; virtual mode needs no packages."""

from __future__ import annotations

import errno
import socket
import struct
import time
from typing import Any

from . import hil_protocol, j1939


class SocketCanAdapter:
    FRAME_FORMAT = "=IB3x8s"

    def __init__(self, interface: str | None) -> None:
        self.interface = interface
        self.socket: socket.socket | None = None
        self.error: str | None = None
        if not interface:
            return
        try:
            can_socket = socket.socket(socket.PF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
            can_socket.setblocking(False)
            can_socket.bind((interface,))
            self.socket = can_socket
        except OSError as exc:
            self.error = f"SocketCAN {interface}: {exc}"

    @property
    def connected(self) -> bool:
        return self.socket is not None

    def send(self, identifier: int, data: bytes) -> bool:
        if self.socket is None:
            return False
        payload = data[:8].ljust(8, b"\x00")
        frame = struct.pack(self.FRAME_FORMAT,
                            (identifier & 0x1FFFFFFF) | j1939.CAN_EFF_FLAG,
                            min(len(data), 8), payload)
        try:
            self.socket.send(frame)
            return True
        except OSError as exc:
            if exc.errno not in (errno.ENOBUFS, errno.EAGAIN):
                self.error = f"SocketCAN TX: {exc}"
            return False

    def receive(self, limit: int = 20) -> list[tuple[int, bytes]]:
        frames: list[tuple[int, bytes]] = []
        if self.socket is None:
            return frames
        for _ in range(limit):
            try:
                raw = self.socket.recv(struct.calcsize(self.FRAME_FORMAT))
            except BlockingIOError:
                break
            except OSError as exc:
                self.error = f"SocketCAN RX: {exc}"
                break
            can_id, length, data = struct.unpack(self.FRAME_FORMAT, raw)
            if can_id & j1939.CAN_EFF_FLAG:
                frames.append((can_id & 0x1FFFFFFF, data[:length]))
        return frames

    def close(self) -> None:
        if self.socket is not None:
            self.socket.close()
            self.socket = None


class SerialHilAdapter:
    def __init__(self, port: str | None, baudrate: int = 115200) -> None:
        self.port = port
        self.serial: Any = None
        self.parser = hil_protocol.Parser()
        self.error: str | None = None
        self.last_diagnostics: dict[str, object] = {}
        self.last_timing: dict[str, object] = {}
        self.last_runtime: dict[str, object] = {}
        self.last_actuator: dict[str, float | int] = {}
        self.rx_frames = 0
        self.tx_frames = 0
        if not port:
            return
        try:
            import serial  # type: ignore[import-not-found]
            self.serial = serial.Serial(port, baudrate=baudrate, timeout=0,
                                        write_timeout=0.02)
        except (ImportError, OSError, ValueError) as exc:
            self.error = f"HIL serial {port}: {exc}"

    @property
    def connected(self) -> bool:
        return self.serial is not None and bool(self.serial.is_open)

    def send_plant(self, snapshot: dict[str, Any], sequence: int) -> bool:
        if not self.connected:
            return False
        wheels = snapshot["wheels"]
        driven_speed_mps = max(wheel["speed_kph"] for wheel in wheels if wheel["driven"]) / 3.6
        frame = hil_protocol.encode_plant_state(
            snapshot["vehicle_speed_kph"] / 3.6, driven_speed_mps,
            snapshot["throttle_pct"], snapshot["actual_torque_pct"],
            snapshot["road_friction"], snapshot["plant_flags"], sequence)
        try:
            self.serial.write(frame)
            self.tx_frames += 1
            return True
        except (OSError, TimeoutError) as exc:
            self.error = f"HIL serial TX: {exc}"
            return False

    def poll(self) -> None:
        if not self.connected:
            return
        try:
            waiting = int(self.serial.in_waiting)
            data = self.serial.read(min(waiting, 512)) if waiting else b""
        except OSError as exc:
            self.error = f"HIL serial RX: {exc}"
            return
        for message in self.parser.feed(data):
            self.rx_frames += 1
            actuator = hil_protocol.decode_actuator(message)
            diagnostics = hil_protocol.decode_diagnostics(message)
            timing = hil_protocol.decode_timing(message)
            runtime = hil_protocol.decode_runtime(message)
            if runtime is not None:
                self.last_runtime = runtime
            if actuator is not None:
                self.last_actuator = actuator
            if diagnostics is not None:
                diagnostics["received_at"] = time.monotonic()
                self.last_diagnostics = diagnostics
            if timing is not None:
                self.last_timing = timing

    def close(self) -> None:
        if self.serial is not None:
            self.serial.close()
            self.serial = None

