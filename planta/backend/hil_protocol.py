"""Binary VCP protocol compatible with traction_ecu/Core/Src/hil_protocol.c."""

from __future__ import annotations

from dataclasses import dataclass
import struct

SOF = b"\xA5\x5A"
VERSION = 1
MAX_PAYLOAD = 64
MSG_PLANT_STATE = 0x01
MSG_ACTUATOR_COMMAND = 0x81
MSG_DIAGNOSTICS = 0x82
MSG_TIMING = 0x83
MSG_RUNTIME = 0x84
TASK_NAMES = ("tCanRx", "tEstimator", "tTractionCtrl", "tCanTx", "tSafety",
              "tDiagnostics", "tHilRx", "tHilCtrl", "tHilTx")


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for value in data:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def encode(message_type: int, sequence: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("HIL payload exceeds 64 bytes")
    body = bytes((VERSION, message_type, len(payload), sequence & 0xFF)) + payload
    return SOF + body + struct.pack("<H", crc16(body))


def encode_plant_state(vehicle_speed_mps: float, driven_wheel_speed_mps: float,
                       driver_demand_pct: float, engine_torque_pct: float,
                       road_friction: float, flags: int, sequence: int) -> bytes:
    payload = struct.pack("<5fII", vehicle_speed_mps, driven_wheel_speed_mps,
                          driver_demand_pct, engine_torque_pct, road_friction,
                          flags, sequence)
    return encode(MSG_PLANT_STATE, sequence, payload)


@dataclass
class HilMessage:
    message_type: int
    sequence: int
    payload: bytes


class Parser:
    def __init__(self) -> None:
        self.buffer = bytearray()
        self.crc_errors = 0
        self.length_errors = 0

    def feed(self, data: bytes) -> list[HilMessage]:
        self.buffer.extend(data)
        messages: list[HilMessage] = []
        while True:
            start = self.buffer.find(SOF)
            if start < 0:
                self.buffer[:] = self.buffer[-1:] if self.buffer[-1:] == SOF[:1] else b""
                break
            if start:
                del self.buffer[:start]
            if len(self.buffer) < 8:
                break
            version, message_type, length, sequence = self.buffer[2:6]
            if version != VERSION or length > MAX_PAYLOAD:
                self.length_errors += 1
                del self.buffer[0]
                continue
            frame_length = 8 + length
            if len(self.buffer) < frame_length:
                break
            body = bytes(self.buffer[2:6 + length])
            received_crc = struct.unpack_from("<H", self.buffer, 6 + length)[0]
            if crc16(body) == received_crc:
                messages.append(HilMessage(message_type, sequence, body[4:]))
                del self.buffer[:frame_length]
            else:
                self.crc_errors += 1
                del self.buffer[0]
        return messages


def decode_actuator(message: HilMessage) -> dict[str, float | int] | None:
    if message.message_type != MSG_ACTUATOR_COMMAND or len(message.payload) != 16:
        return None
    torque, slip, flags, control_sequence = struct.unpack("<2fII", message.payload)
    return {"torque_limit_pct": torque, "slip": slip, "flags": flags,
            "control_sequence": control_sequence}


def decode_diagnostics(message: HilMessage) -> dict[str, object] | None:
    if message.message_type != MSG_DIAGNOSTICS or len(message.payload) != 64:
        return None
    values = struct.unpack("<9I2H9H3H", message.payload)
    return {
        "uptime_ms": values[0], "system_flags": values[1],
        "free_heap_bytes": values[2], "minimum_free_heap_bytes": values[3],
        "can_rx_frames": values[4], "can_rx_losses": values[5],
        "can_tx_frames": values[6], "can_tx_timeouts": values[7],
        "button_latency_us_max": values[8], "control_wcet_us": values[9],
        "estimator_wcet_us": values[10], "stack_high_water": list(values[11:20]),
        "hil_message_losses": values[20], "hil_uart_dropped_bytes": values[21],
        "hil_uart_tx_timeouts": values[22],
    }



def decode_timing(message: HilMessage) -> dict[str, object] | None:
    """Per-task WCET/jitter and end-to-end latency (firmware EcuTimingPayload)."""
    if message.message_type != MSG_TIMING or len(message.payload) != 64:
        return None
    values = struct.unpack("<9H9H4I4B2I", message.payload)
    return {
        "tasks": [
            {"name": name, "wcet_us": values[i], "jitter_us": values[9 + i]}
            for i, name in enumerate(TASK_NAMES)
        ],
        "e2e_latency_us_max": values[18],
        "e2e_latency_us_last": values[19],
        "can_bus_off_events": values[20],
        "can_bus_off_recoveries": values[21],
        "can_tec": values[22],
        "can_rec": values[23],
        "can_last_error_code": values[24],
        "can_error_passive": bool(values[25] & 0x01),
        "can_bus_off": bool(values[25] & 0x02),
        "control_activations": values[26],
        "control_deadline_misses": values[27],
    }


def decode_runtime(message: HilMessage) -> dict[str, object] | None:
    """FreeRTOS run-time statistics share (firmware EcuRuntimePayload)."""
    if message.message_type != MSG_RUNTIME or len(message.payload) != 30:
        return None
    values = struct.unpack("<I9H4H", message.payload)
    return {
        "window_us": values[0],
        "task_cpu_pct": {name: values[1 + i] / 10.0 for i, name in enumerate(TASK_NAMES)},
        "idle_pct": values[10] / 10.0,
        "timer_task_pct": values[11] / 10.0,
        "other_pct": values[12] / 10.0,
        "cpu_load_pct": 100.0 - values[10] / 10.0,
        "kernel_task_count": values[13],
    }
