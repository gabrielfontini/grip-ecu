"""Small SAE J1939 subset shared by the virtual plant and STM32 firmware."""

from __future__ import annotations

from dataclasses import dataclass
import struct

CAN_EFF_FLAG = 0x80000000
PGN_TSC1 = 0x00000
PGN_EEC1 = 0x0F004
PGN_HRW = 0x0FE6E
PGN_EBC2 = 0x0FEBF
PGN_TC_STATUS = 0x0FF20
SA_ENGINE = 0x00
SA_BRAKE = 0x0B
SA_TRACTION_ECU = 0x21


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def build_identifier(priority: int, pgn: int, destination: int, source: int) -> int:
    identifier = (priority & 0x7) << 26
    pdu_format = (pgn >> 8) & 0xFF
    identifier |= (pgn & 0x3FF00) << 8
    identifier |= ((pgn & 0xFF) if pdu_format >= 240 else destination) << 8
    return (identifier | source) & 0x1FFFFFFF


def get_pgn(identifier: int) -> int:
    pgn = (identifier >> 8) & 0x3FFFF
    if ((identifier >> 16) & 0xFF) < 240:
        pgn &= 0x3FF00
    return pgn


@dataclass(frozen=True)
class CanFrame:
    identifier: int
    data: bytes
    name: str
    direction: str
    timestamp: float

    @property
    def identifier_hex(self) -> str:
        return f"{self.identifier:08X}"

    @property
    def data_hex(self) -> str:
        return " ".join(f"{byte:02X}" for byte in self.data)


def _relative_speed_byte(wheel_kph: float, axle_kph: float) -> int:
    raw = round((wheel_kph - axle_kph + 7.8125) * 16.0)
    return int(clamp(raw, 0, 250))


def encode_ebc2(wheel_speeds_kph: list[float]) -> tuple[int, bytes]:
    """Encode front axle speed plus four relative wheel speeds.

    Positions follow FL, FR, RL, RR. Bytes 7 and 8 (second rear axle) are NA.
    """
    if len(wheel_speeds_kph) != 4:
        raise ValueError("EBC2 requires exactly four wheel speeds")
    axle_kph = (wheel_speeds_kph[0] + wheel_speeds_kph[1]) * 0.5
    raw_axle = int(clamp(round(axle_kph * 256.0), 0, 0xFAFF))
    data = bytearray(8)
    data[0:2] = struct.pack("<H", raw_axle)
    for index, wheel_kph in enumerate(wheel_speeds_kph):
        data[2 + index] = _relative_speed_byte(wheel_kph, axle_kph)
    data[6:8] = b"\xFF\xFF"
    identifier = build_identifier(6, PGN_EBC2, 0xFF, SA_BRAKE)
    return identifier, bytes(data)


def encode_eec1(driver_demand_pct: float, actual_torque_pct: float,
                engine_speed_rpm: float) -> tuple[int, bytes]:
    data = bytearray(b"\xFF" * 8)
    data[1] = int(clamp(round(driver_demand_pct + 125.0), 0, 250))
    data[2] = int(clamp(round(actual_torque_pct + 125.0), 0, 250))
    raw_rpm = int(clamp(round(engine_speed_rpm / 0.125), 0, 0xFAFF))
    data[3:5] = struct.pack("<H", raw_rpm)
    identifier = build_identifier(3, PGN_EEC1, 0xFF, SA_ENGINE)
    return identifier, bytes(data)


def encode_hrw(wheel_speeds_kph: list[float]) -> tuple[int, bytes]:
    """Encode SPNs 1592–1595 at 1/256 km/h with zero offset."""
    if len(wheel_speeds_kph) != 4:
        raise ValueError("HRW requires exactly four wheel speeds")
    raw = [int(clamp(round(speed * 256.0), 0, 0xFAFF))
           for speed in wheel_speeds_kph]
    data = struct.pack("<4H", *raw)
    identifier = build_identifier(2, PGN_HRW, 0xFF, SA_BRAKE)
    return identifier, data


def decode_tsc1(identifier: int, data: bytes) -> tuple[bool, float] | None:
    if get_pgn(identifier) != PGN_TSC1 or len(data) < 4:
        return None
    destination = (identifier >> 8) & 0xFF
    if destination != SA_ENGINE:
        return None
    enabled = (data[0] & 0x03) != 0
    torque_limit = clamp(float(data[3]) - 125.0, 0.0, 100.0) if enabled else 100.0
    return enabled, torque_limit


def decode_tc_status(identifier: int, data: bytes) -> dict[str, float | int] | None:
    if get_pgn(identifier) != PGN_TC_STATUS or len(data) < 8:
        return None
    slip_raw = struct.unpack_from("<h", data, 0)[0]
    speed_raw = struct.unpack_from("<H", data, 4)[0]
    return {
        "slip": slip_raw / 10000.0,
        "torque_limit_pct": data[2],
        "flags": data[3],
        "vehicle_speed_mps": speed_raw / 100.0,
        "sequence": data[6] | (data[7] << 8),
    }
